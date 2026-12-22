from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from api.v1.schemas.money import Money


class BrandRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class CatalogVariantRead(BaseModel):
    id: UUID
    sku: str
    storage_gb: int
    color: str
    price: Money
    currency: str
    stock: int
    available: bool
    specs: dict[str, Any] | None = None


class CatalogProductListItem(BaseModel):
    id: UUID
    brand: BrandRead
    name: str
    description: str | None
    specs: dict[str, Any] | None = None
    variants: list[CatalogVariantRead]


class CatalogProductDetail(CatalogProductListItem):
    pass


class CatalogListResponse(BaseModel):
    items: list[CatalogProductListItem]
    page: int
    page_size: int
    total: int


class CatalogListQuery(BaseModel):
    brand_id: UUID | None = None
    min_price: Money | None = Field(default=None, ge=0)
    max_price: Money | None = Field(default=None, ge=0)
    storage_gb: int | None = Field(default=None, gt=0)
    in_stock: bool | None = None
    sort: Literal["price_asc", "price_desc", "name_asc"] = "name_asc"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
