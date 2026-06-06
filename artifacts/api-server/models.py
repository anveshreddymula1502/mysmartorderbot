from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Numeric, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from database import Base


class Merchant(Base):
    __tablename__ = "merchants"

    phone_number_id = Column(String(50), primary_key=True, index=True)
    business_name = Column(String(255), nullable=False)
    upi_vpa = Column(String(255), nullable=False)
    whatsapp_business_account_id = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    products = relationship("Product", back_populates="merchant", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="merchant", cascade="all, delete-orphan")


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
    order_id = Column(String(50), unique=True, nullable=False)
    user_phone = Column(String(20), nullable=False)
    items = Column(JSONB, nullable=False)
    total_amount = Column(Numeric(10, 2), nullable=False)
    payment_status = Column(String(20), default="pending")
    merchant_id = Column(String(50), ForeignKey("merchants.phone_number_id", ondelete="CASCADE"), nullable=False)
    delivery_address = Column(String(500), nullable=True)
    order_status = Column(String(50), default="new", server_default="new")
    carrier_name = Column(String(200), nullable=True)
    tracking_number = Column(String(200), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    merchant = relationship("Merchant", back_populates="orders")
