from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from api.v1.schemas.catalog import BrandRead
from api.v1.schemas.money import Money
from models.enums import PublicationStatus


class BrandCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class AdminBrandRead(BrandRead):
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    brand_id: UUID
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    specs: dict[str, Any] | None = None
    status: PublicationStatus = PublicationStatus.DRAFT


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    specs: dict[str, Any] | None = None
    status: PublicationStatus | None = None
    brand_id: UUID | None = None


class VariantCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    storage_gb: int = Field(gt=0)
    color: str = Field(min_length=1, max_length=64)
    price: Money = Field(ge=0)
    stock: int = Field(ge=0)
    currency: str = Field(default="RUB", min_length=3, max_length=3)
    specs: dict[str, Any] | None = None
    status: PublicationStatus = PublicationStatus.DRAFT


class VariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    storage_gb: int | None = Field(default=None, gt=0)
    color: str | None = Field(default=None, min_length=1, max_length=64)
    price: Money | None = Field(default=None, ge=0)
    stock: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    specs: dict[str, Any] | None = None
    status: PublicationStatus | None = None


class AdminVariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    sku: str
    storage_gb: int
    color: str
    price: Money
    currency: str
    stock: int
    status: PublicationStatus
    specs: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class AdminProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    brand: BrandRead
    name: str
    description: str | None
    status: PublicationStatus
    specs: dict[str, Any] | None
    variants: list[AdminVariantRead]
    created_at: datetime
    updated_at: datetime
