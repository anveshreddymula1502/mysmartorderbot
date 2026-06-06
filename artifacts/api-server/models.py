from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Numeric, func, Enum, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from database import Base
import enum


class PaymentModeEnum(str, enum.Enum):
    """Payment modes supported"""
    UPI = "upi"
    CARD = "card"
    NET_BANKING = "net_banking"
    WALLET = "wallet"
    COD = "cod"  # Cash on Delivery
    BANK_TRANSFER = "bank_transfer"


class OrderStatusEnum(str, enum.Enum):
    """Order lifecycle statuses"""
    NEW = "new"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    RETURN_REQUESTED = "return_requested"  # NEW: Customer requested return
    RETURN_RECEIVED = "return_received"    # NEW: Merchant confirmed return received
    REFUND_INITIATED = "refund_initiated"
    REFUND_COMPLETED = "refund_completed"
    CANCELLED = "cancelled"


class PaymentStatusEnum(str, enum.Enum):
    """Payment status"""
    PENDING = "pending"
    PAID = "paid"
    REFUNDED = "refunded"
    FAILED = "failed"


class Merchant(Base):
    __tablename__ = "merchants"

    phone_number_id = Column(String(50), primary_key=True, index=True)
    business_name = Column(String(255), nullable=False)
    upi_vpa = Column(String(255), nullable=False)
    whatsapp_business_account_id = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    products = relationship("Product", back_populates="merchant", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="merchant", cascade="all, delete-orphan")
    ledger_entries = relationship("FinanceLedger", back_populates="merchant", cascade="all, delete-orphan")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    price = Column(Numeric(10, 2), nullable=False)
    stock = Column(Integer, default=0)
    merchant_id = Column(String(50), ForeignKey("merchants.phone_number_id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    merchant = relationship("Merchant", back_populates="products")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(50), unique=True, nullable=False, index=True)
    user_phone = Column(String(20), nullable=False)
    items = Column(JSONB, nullable=False)
    total_amount = Column(Numeric(10, 2), nullable=False)
    payment_status = Column(String(20), default="pending", nullable=False)
    payment_mode = Column(String(30), default="upi", nullable=False)
    merchant_id = Column(String(50), ForeignKey("merchants.phone_number_id", ondelete="CASCADE"), nullable=False)
    delivery_address = Column(String(500), nullable=True)
    order_status = Column(String(50), default="new", nullable=False)
    carrier_name = Column(String(200), nullable=True)
    tracking_number = Column(String(200), nullable=True)
    paid_at = Column(DateTime, nullable=True)
    
    # Return/Refund tracking
    return_requested_at = Column(DateTime, nullable=True)  # NEW: When customer requested return
    return_received_at = Column(DateTime, nullable=True)   # NEW: When merchant confirmed return received
    refund_amount = Column(Numeric(10, 2), nullable=True)
    refund_reason = Column(String(500), nullable=True)
    refund_initiated_at = Column(DateTime, nullable=True)  # NEW: When refund was initiated
    refund_completed_at = Column(DateTime, nullable=True)  # NEW: When refund was completed
    
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    merchant = relationship("Merchant", back_populates="orders")
    ledger_entries = relationship("FinanceLedger", back_populates="order", cascade="all, delete-orphan")


class FinanceLedger(Base):
    """
    Finance Ledger tracks all monetary transactions for each merchant.
    Used for accounting, reconciliation, and financial reporting.
    """
    __tablename__ = "finance_ledger"

    id = Column(Integer, primary_key=True, index=True)
    merchant_id = Column(String(50), ForeignKey("merchants.phone_number_id", ondelete="CASCADE"), nullable=False, index=True)
    order_id = Column(String(50), ForeignKey("orders.order_id", ondelete="CASCADE"), nullable=True, index=True)
    
    # Transaction details
    transaction_type = Column(String(50), nullable=False)  # "payment", "refund", "fee", "adjustment"
    description = Column(String(255), nullable=False)
    
    # Amount & payment info
    amount = Column(Numeric(10, 2), nullable=False)
    payment_mode = Column(String(30), nullable=True)  # "upi", "card", "wallet", etc.
    
    # Status tracking
    status = Column(String(20), default="completed")  # "pending", "completed", "failed"
    reference_id = Column(String(100), nullable=True)  # Payment gateway reference
    
    # Timestamps
    created_at = Column(DateTime, server_default=func.now(), index=True)
    processed_at = Column(DateTime, nullable=True)
    
    # Relationships
    merchant = relationship("Merchant", back_populates="ledger_entries")
    order = relationship("Order", back_populates="ledger_entries")

