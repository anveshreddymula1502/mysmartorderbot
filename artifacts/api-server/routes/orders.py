from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List, Optional
from database import get_db
import models
import schemas

router = APIRouter()


@router.get("/", response_model=List[schemas.OrderOut])
def list_orders(merchant_id: Optional[int] = None, db: Session = Depends(get_db)):
    query = db.query(models.Order)
    if merchant_id is not None:
        query = query.filter(models.Order.merchant_id == merchant_id)
    return query.order_by(models.Order.id.desc()).all()


@router.patch("/{order_id}/status")
def update_order_status(order_id: str, status: str, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    if not order:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Order not found")
    order.payment_status = status
    db.commit()
    return {"order_id": order_id, "payment_status": status}
