from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class MerchantCreate(BaseModel):
    merchant_name: str
    upi_id: str
    phone: str
    phone_number_id: Optional[str] = None


class MerchantOut(BaseModel):
    id: int
    merchant_name: str
    upi_id: str
    phone: str
    phone_number_id: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    name: str
    price: float
    stock: int
    merchant_id: int


class ProductOut(BaseModel):
    id: int
    name: str
    price: float
    stock: int
    merchant_id: int
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    order_id: str
    user_phone: str
    items: Any
    total_amount: float
    payment_status: str
    merchant_id: int
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class TestWebhookPayload(BaseModel):
    message: str
    from_phone: str = "919999999999"
    merchant_id: int
