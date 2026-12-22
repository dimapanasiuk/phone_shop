from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from api.v1.schemas.money import Money
from models.enums import OrderStatus


class ShippingAddress(BaseModel):
    recipient: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=1, max_length=32)
    line1: str = Field(min_length=1, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=1, max_length=120)
    postal_code: str = Field(min_length=1, max_length=32)
    country: str = Field(min_length=2, max_length=2)

    @field_validator("recipient", "phone", "line1", "city", "postal_code", "country")
    @classmethod
    def not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped

    @field_validator("line2")
    @classmethod
    def optional_line2(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class CheckoutRequest(BaseModel):
    expected_total: Money | None = Field(default=None, ge=0)
    shipping_address: ShippingAddress


class OrderItemRead(BaseModel):
    variant_id: UUID
    product_name: str
    sku: str
    unit_price: Money
    quantity: int
    currency: str
    line_total: Money


class ShippingAddressRead(BaseModel):
    recipient: str
    phone: str
    line1: str
    line2: str | None
    city: str
    postal_code: str
    country: str


class OrderRead(BaseModel):
    id: UUID
    status: OrderStatus
    currency: str
    total: Money
    shipping_address: ShippingAddressRead
    items: list[OrderItemRead]
    created_at: datetime
    updated_at: datetime


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
