from uuid import UUID

from pydantic import BaseModel, Field

from api.v1.schemas.money import Money


class CartItemWrite(BaseModel):
    variant_id: UUID
    quantity: int = Field(gt=0)


class CartItemQuantityUpdate(BaseModel):
    quantity: int = Field(gt=0)


class CartItemRead(BaseModel):
    variant_id: UUID
    product_id: UUID
    product_name: str
    sku: str
    storage_gb: int
    color: str
    quantity: int
    unit_price: Money
    currency: str
    line_total: Money
    stock: int
    available: bool
    insufficient_stock: bool


class CartRead(BaseModel):
    items: list[CartItemRead]
    total: Money
    currency: str
