from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List, Any


class MerchantOut(BaseModel):
    phone_number_id: str
    business_name: str
    upi_vpa: str
    whatsapp_business_account_id: Optional[str] = None

    class Config:
        from_attributes = True


class ProductOut(BaseModel):
    id: int
    name: str
    price: str
    stock: int
    merchant_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class OrderOut(BaseModel):
    id: int
    order_id: str
    user_phone: str
    items: List[Any]
    total_amount: str
    payment_status: str
    payment_mode: str
    merchant_id: str
    delivery_address: Optional[str] = None
    order_status: str
    carrier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    paid_at: Optional[datetime] = None
    return_requested_at: Optional[datetime] = None
    return_received_at: Optional[datetime] = None
    refund_amount: Optional[str] = None
    refund_reason: Optional[str] = None
    refund_initiated_at: Optional[datetime] = None
    refund_completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class OrderUpdate(BaseModel):
    status: Optional[str] = None
    order_status: Optional[str] = None
    payment_mode: Optional[str] = None
    carrier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    refund_reason: Optional[str] = None
    return_received: Optional[bool] = None  # NEW: Merchant acknowledges return received

    class Config:
        from_attributes = True


class MerchantCreate(BaseModel):
    phone_number_id: str
    business_name: str
    upi_vpa: str
    whatsapp_business_account_id: Optional[str] = None

    class Config:
        from_attributes = True


class ProductCreate(BaseModel):
    name: str
    price: float
    stock: int
    merchant_id: str

    class Config:
        from_attributes = True

