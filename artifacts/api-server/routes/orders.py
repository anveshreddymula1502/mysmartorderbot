from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from database import get_db
import models
import schemas

router = APIRouter()


@router.get("/", response_model=List[schemas.OrderOut])
def list_orders(merchant_id: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.Order)
    if merchant_id is not None:
        query = query.filter(models.Order.merchant_id == merchant_id)
    return query.order_by(models.Order.id.desc()).all()


@router.patch("/{order_id}/status", response_model=schemas.OrderOut)
def update_order_status(
    order_id: str,
    update: schemas.OrderUpdate,
    db: Session = Depends(get_db),
):
    order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found.")

    # ── Payment status transition ────────────────────────────────────────
    if update.status is not None:
        old_payment = order.payment_status

        if update.status == "paid" and old_payment != "paid":
            # Deduct stock when transitioning to paid
            for item in order.items:
                product = db.query(models.Product).filter(
                    models.Product.id == item["product_id"]
                ).first()
                if product:
                    if product.stock < item["qty"]:
                        raise HTTPException(
                            status_code=409,
                            detail=(
                                f"Insufficient stock for '{product.name}' "
                                f"(available: {product.stock}, ordered: {item['qty']}). "
                                "Cannot mark as paid."
                            ),
                        )
                    product.stock -= item["qty"]

        elif old_payment == "paid" and update.status != "paid":
            # Restore stock when reverting from paid
            for item in order.items:
                product = db.query(models.Product).filter(
                    models.Product.id == item["product_id"]
                ).first()
                if product:
                    product.stock += item["qty"]

        order.payment_status = update.status

        # Auto-advance order_status to 'processing' when payment confirmed
        if update.status == "paid" and order.order_status in ("new", None):
            order.order_status = "processing"

    # ── Order lifecycle status ───────────────────────────────────────────
    if update.order_status is not None:
        order.order_status = update.order_status

    # ── Shipping details ────────────────────────────────────────────────
    if update.carrier_name is not None:
        order.carrier_name = update.carrier_name
    if update.tracking_number is not None:
        order.tracking_number = update.tracking_number

    db.commit()
    db.refresh(order)
    return order
