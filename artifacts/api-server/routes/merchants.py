from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from database import get_db
import models
import schemas

router = APIRouter()


@router.get("/", response_model=List[schemas.MerchantOut])
def list_merchants(db: Session = Depends(get_db)):
    return db.query(models.Merchant).order_by(models.Merchant.business_name).all()


@router.post("/", response_model=schemas.MerchantOut, status_code=201)
def create_merchant(merchant: schemas.MerchantCreate, db: Session = Depends(get_db)):
    existing = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant.phone_number_id
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Merchant with phone_number_id '{merchant.phone_number_id}' already exists.")
    db_merchant = models.Merchant(**merchant.model_dump())
    db.add(db_merchant)
    db.commit()
    db.refresh(db_merchant)
    return db_merchant


@router.patch("/{phone_number_id}", response_model=schemas.MerchantOut)
def update_merchant(phone_number_id: str, merchant: schemas.MerchantCreate, db: Session = Depends(get_db)):
    db_merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == phone_number_id
    ).first()
    if not db_merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")
    for field, value in merchant.model_dump(exclude={"phone_number_id"}).items():
        setattr(db_merchant, field, value)
    db.commit()
    db.refresh(db_merchant)
    return db_merchant


@router.delete("/{phone_number_id}", status_code=204)
def delete_merchant(phone_number_id: str, db: Session = Depends(get_db)):
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == phone_number_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")
    db.delete(merchant)
    db.commit()
