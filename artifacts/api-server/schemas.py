from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime


class MerchantCreate(BaseModel):
    phone_number_id: str
    business_name: str
    upi_vpa: str
    whatsapp_business_account_id: Optional[str] = None


class MerchantOut(BaseModel):
    phone_number_id: str
    business_name: str
    upi_vpa: str
    whatsapp_business_account_id: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    name: str
    price: float
    stock: int
    merchant_id: str


class ProductOut(BaseModel):
    id: int
    name: str
    price: float
    stock: int
    merchant_id: str
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class OrderUpdate(BaseModel):
    status: Optional[str] = None           # payment_status: pending | paid
    order_status: Optional[str] = None     # new | processing | shipped | delivered | refund_initiated
    carrier_name: Optional[str] = None
    tracking_number: Optional[str] = None


class OrderOut(BaseModel):
    id: int
    order_id: str
    user_phone: str
    items: Any
    total_amount: float
    payment_status: str
    merchant_id: str
    delivery_address: Optional[str] = None
    order_status: Optional[str] = "new"
    carrier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
