from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from database import get_db
import models
import schemas

router = APIRouter()


@router.get("/", response_model=List[schemas.ProductOut])
def list_products(merchant_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.Product)
    if merchant_id is not None:
        query = query.filter(models.Product.merchant_id == merchant_id)
    return query.order_by(models.Product.id).all()


@router.post("/", response_model=schemas.ProductOut, status_code=201)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == product.merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{product.merchant_id}' not found")
    db_product = models.Product(**product.model_dump())
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product


@router.patch("/{product_id}/stock")
def adjust_stock(
    product_id: int,
    delta: Optional[int] = None,
    value: Optional[int] = None,
    db: Session = Depends(get_db),
):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if delta is not None:
        product.stock = max(0, product.stock + delta)
    elif value is not None:
        if value < 0:
            raise HTTPException(status_code=400, detail="Stock cannot be negative.")
        product.stock = value
    else:
        raise HTTPException(status_code=400, detail="Provide either 'delta' or 'value' query param.")
    db.commit()
    return {"id": product_id, "name": product.name, "stock": product.stock}


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
