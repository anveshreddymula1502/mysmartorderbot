from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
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
    """Update order status and automatically create finance ledger entries."""
    order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found.")

    # ── Payment status transition with ledger entry ──────────────────────────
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

            # Update order payment status and timestamp
            order.payment_status = "paid"
            order.paid_at = datetime.utcnow()

            # Create revenue entry in finance ledger
            ledger_entry = models.FinanceLedger(
                merchant_id=order.merchant_id,
                order_id=order.order_id,
                transaction_type="payment",
                description=f"Payment received for order {order.order_id}",
                amount=order.total_amount,
                payment_mode=order.payment_mode,
                status="completed",
                processed_at=datetime.utcnow(),
            )
            db.add(ledger_entry)

        elif old_payment == "paid" and update.status != "paid":
            # Restore stock when reverting from paid
            for item in order.items:
                product = db.query(models.Product).filter(
                    models.Product.id == item["product_id"]
                ).first()
                if product:
                    product.stock += item["qty"]

            order.payment_status = update.status

        else:
            order.payment_status = update.status

        # Auto-advance order_status to 'processing' when payment confirmed
        if update.status == "paid" and order.order_status in ("new", None):
            order.order_status = "processing"

    # ── Return acknowledgment workflow ───────────────────────────────────────
    # NEW: Merchant acknowledges that the returned product was received
    if update.return_received is True:
        if order.order_status not in ("return_requested",):
            raise HTTPException(
                status_code=400,
                detail="Return can only be acknowledged when status is 'return_requested'",
            )
        order.order_status = "return_received"
        order.return_received_at = datetime.utcnow()

    # ── Order lifecycle status ───────────────────────────────────────────────
    if update.order_status is not None:
        # Prevent refund initiation without return acknowledgment
        if update.order_status == "refund_initiated":
            # Check if this order went through return workflow
            if order.order_status != "return_received":
                raise HTTPException(
                    status_code=400,
                    detail="Refund can only be initiated after return is acknowledged. "
                           "Please mark 'Return Received' first.",
                )

            refund_amt = order.total_amount
            order.refund_amount = refund_amt
            order.refund_reason = getattr(update, 'refund_reason', None) or "Customer requested refund"
            order.refund_initiated_at = datetime.utcnow()

            # Create refund entry in ledger
            refund_entry = models.FinanceLedger(
                merchant_id=order.merchant_id,
                order_id=order.order_id,
                transaction_type="refund",
                description=f"Refund initiated for order {order.order_id}: {order.refund_reason}",
                amount=refund_amt,
                payment_mode=order.payment_mode,
                status="pending",
            )
            db.add(refund_entry)
            order.order_status = update.order_status

        # If refund completed
        elif update.order_status == "refund_completed":
            order.payment_status = "refunded"
            order.refund_completed_at = datetime.utcnow()

            refund_entry = db.query(models.FinanceLedger).filter(
                models.FinanceLedger.order_id == order.order_id,
                models.FinanceLedger.transaction_type == "refund",
            ).first()
            if refund_entry:
                refund_entry.status = "completed"
                refund_entry.processed_at = datetime.utcnow()

            order.order_status = update.order_status

        else:
            order.order_status = update.order_status

    # ── Shipping details ────────────────────────────────────────────────
    if update.carrier_name is not None:
        order.carrier_name = update.carrier_name
    if update.tracking_number is not None:
        order.tracking_number = update.tracking_number

    db.commit()
    db.refresh(order)
    return order

