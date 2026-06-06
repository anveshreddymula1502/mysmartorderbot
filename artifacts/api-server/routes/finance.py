from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from decimal import Decimal
from datetime import datetime
from database import get_db
import models
from pydantic import BaseModel

router = APIRouter(prefix="/api/admin", tags=["finance"])


# ============================================================================
# Pydantic Schemas
# ============================================================================

class FinanceLedgerEntry(BaseModel):
    id: int
    merchant_id: str
    order_id: str | None
    transaction_type: str
    description: str
    amount: str
    payment_mode: str | None
    status: str
    reference_id: str | None
    created_at: datetime
    processed_at: datetime | None

    class Config:
        from_attributes = True


class FinanceLedgerSummary(BaseModel):
    total_revenue: str
    total_refunded: str
    pending_payments: str
    net_settlement: str
    transaction_count: int
    refund_count: int
    payment_modes: dict  # {"upi": 50, "card": 30, ...}


class FinanceLedgerResponse(BaseModel):
    summary: FinanceLedgerSummary
    entries: list[FinanceLedgerEntry]
    period: str


# ============================================================================
# Helper Functions
# ============================================================================

def _create_ledger_entry(
    db: Session,
    merchant_id: str,
    transaction_type: str,
    description: str,
    amount: Decimal,
    order_id: str | None = None,
    payment_mode: str | None = None,
    status: str = "completed",
    reference_id: str | None = None,
):
    """Helper to create finance ledger entries"""
    entry = models.FinanceLedger(
        merchant_id=merchant_id,
        order_id=order_id,
        transaction_type=transaction_type,
        description=description,
        amount=amount,
        payment_mode=payment_mode,
        status=status,
        reference_id=reference_id,
        processed_at=datetime.utcnow() if status == "completed" else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


# ============================================================================
# Finance Ledger Endpoints
# ============================================================================

@router.get("/finance/ledger/{merchant_id}", response_model=FinanceLedgerResponse)
def get_finance_ledger(
    merchant_id: str,
    db: Session = Depends(get_db),
    transaction_type: str | None = Query(None, description="Filter by type: payment, refund, fee"),
    payment_mode: str | None = Query(None, description="Filter by mode: upi, card, wallet, cod"),
    status: str | None = Query(None, description="Filter by status: pending, completed, failed"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """
    Get complete finance ledger for a merchant.
    Includes all transactions: payments, refunds, fees, adjustments.
    """
    # Verify merchant exists
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found")

    # Build query
    query = db.query(models.FinanceLedger).filter(
        models.FinanceLedger.merchant_id == merchant_id
    )

    # Apply filters
    if transaction_type:
        query = query.filter(models.FinanceLedger.transaction_type == transaction_type)
    if payment_mode:
        query = query.filter(models.FinanceLedger.payment_mode == payment_mode)
    if status:
        query = query.filter(models.FinanceLedger.status == status)

    # Get total count
    total_count = query.count()

    # Get entries (sorted by newest first)
    entries = query.order_by(models.FinanceLedger.created_at.desc()).offset(offset).limit(limit).all()

    # Calculate summary
    all_entries = db.query(models.FinanceLedger).filter(
        models.FinanceLedger.merchant_id == merchant_id
    ).all()

    total_revenue = sum(
        float(e.amount) for e in all_entries 
        if e.transaction_type == "payment" and e.status == "completed"
    )
    total_refunded = sum(
        float(e.amount) for e in all_entries 
        if e.transaction_type == "refund" and e.status == "completed"
    )
    pending_payments = sum(
        float(e.amount) for e in all_entries 
        if e.transaction_type == "payment" and e.status == "pending"
    )
    
    # Payment mode breakdown
    payment_modes = {}
    for entry in all_entries:
        if entry.payment_mode and entry.transaction_type == "payment" and entry.status == "completed":
            payment_modes[entry.payment_mode] = payment_modes.get(entry.payment_mode, 0) + float(entry.amount)

    refund_count = len([e for e in all_entries if e.transaction_type == "refund"])

    summary = FinanceLedgerSummary(
        total_revenue=f"{total_revenue:.2f}",
        total_refunded=f"{total_refunded:.2f}",
        pending_payments=f"{pending_payments:.2f}",
        net_settlement=f"{total_revenue - total_refunded:.2f}",
        transaction_count=total_count,
        refund_count=refund_count,
        payment_modes=payment_modes,
    )

    return FinanceLedgerResponse(
        summary=summary,
        entries=[FinanceLedgerEntry.from_orm(e) for e in entries],
        period="all-time",
    )


@router.get("/finance/summary/{merchant_id}")
def get_finance_summary(
    merchant_id: str,
    db: Session = Depends(get_db),
):
    """Quick summary of merchant finances"""
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found")

    entries = db.query(models.FinanceLedger).filter(
        models.FinanceLedger.merchant_id == merchant_id
    ).all()

    total_revenue = sum(
        float(e.amount) for e in entries 
        if e.transaction_type == "payment" and e.status == "completed"
    )
    total_refunded = sum(
        float(e.amount) for e in entries 
        if e.transaction_type == "refund" and e.status == "completed"
    )
    pending_orders = db.query(models.Order).filter(
        models.Order.merchant_id == merchant_id,
        models.Order.payment_status == "pending"
    ).count()

    return {
        "merchant_id": merchant_id,
        "business_name": merchant.business_name,
        "total_revenue": f"{total_revenue:.2f}",
        "total_refunded": f"{total_refunded:.2f}",
        "net_settlement": f"{total_revenue - total_refunded:.2f}",
        "pending_orders": pending_orders,
        "total_transactions": len(entries),
    }


@router.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: str,
    db: Session = Depends(get_db),
    status: str | None = None,
    order_status: str | None = None,
    payment_mode: str | None = None,
    carrier_name: str | None = None,
    tracking_number: str | None = None,
    refund_reason: str | None = None,
):
    """
    Update order status and automatically create finance ledger entries.
    Handles payment confirmations, refunds, and status transitions.
    """
    order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found")

    # Update payment status and create ledger entry if marked as paid
    if status == "paid":
        order.payment_status = "paid"
        order.paid_at = datetime.utcnow()
        
        # Create revenue entry in ledger
        _create_ledger_entry(
            db=db,
            merchant_id=order.merchant_id,
            order_id=order.order_id,
            transaction_type="payment",
            description=f"Payment received for order {order.order_id}",
            amount=order.total_amount,
            payment_mode=order.payment_mode,
            status="completed",
        )

    # Update order status
    if order_status:
        order.order_status = order_status

        # If refund initiated, create ledger entry
        if order_status == "refund_initiated":
            refund_amt = order.total_amount
            order.refund_amount = refund_amt
            order.refund_reason = refund_reason or "Customer requested refund"
            
            _create_ledger_entry(
                db=db,
                merchant_id=order.merchant_id,
                order_id=order.order_id,
                transaction_type="refund",
                description=f"Refund initiated for order {order.order_id}: {order.refund_reason}",
                amount=refund_amt,
                payment_mode=order.payment_mode,
                status="pending",  # Refunds are usually pending until processed
            )

        # If refund completed
        if order_status == "refund_completed":
            order.payment_status = "refunded"
            
            # Update existing refund entry to completed
            refund_entry = db.query(models.FinanceLedger).filter(
                models.FinanceLedger.order_id == order.order_id,
                models.FinanceLedger.transaction_type == "refund",
            ).first()
            if refund_entry:
                refund_entry.status = "completed"
                refund_entry.processed_at = datetime.utcnow()

    # Update shipping info
    if carrier_name:
        order.carrier_name = carrier_name
    if tracking_number:
        order.tracking_number = tracking_number

    # Save changes
    db.commit()
    db.refresh(order)

    return {
        "order_id": order.order_id,
        "payment_status": order.payment_status,
        "order_status": order.order_status,
        "carrier_name": order.carrier_name,
        "tracking_number": order.tracking_number,
        "total_amount": str(order.total_amount),
    }


@router.get("/finance/orders/{merchant_id}")
def get_merchant_orders_with_payments(
    merchant_id: str,
    db: Session = Depends(get_db),
    payment_status: str | None = Query(None),
    order_status: str | None = Query(None),
):
    """
    Get all orders for a merchant with payment mode and financial status.
    Useful for the Orders Panel with payment info visible.
    """
    merchant = db.query(models.Merchant).filter(
        models.Merchant.phone_number_id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found")

    query = db.query(models.Order).filter(models.Order.merchant_id == merchant_id)

    if payment_status:
        query = query.filter(models.Order.payment_status == payment_status)
    if order_status:
        query = query.filter(models.Order.order_status == order_status)

    orders = query.order_by(models.Order.created_at.desc()).all()

    return [
        {
            "id": o.id,
            "order_id": o.order_id,
            "user_phone": o.user_phone,
            "items": o.items,
            "total_amount": str(o.total_amount),
            "payment_status": o.payment_status,
            "payment_mode": o.payment_mode,  # NEW
            "order_status": o.order_status,
            "delivery_address": o.delivery_address,
            "carrier_name": o.carrier_name,
            "tracking_number": o.tracking_number,
            "paid_at": o.paid_at,
            "created_at": o.created_at,
        }
        for o in orders
    ]
