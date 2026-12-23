from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.v1.schemas.admin_catalog import (
    AdminBrandRead,
    AdminProductRead,
    AdminVariantRead,
    BrandCreate,
    ProductCreate,
    ProductUpdate,
    VariantCreate,
    VariantUpdate,
)
from auth.dependencies import CurrentAdmin
from db.session import get_db
from services.catalog_service import CatalogService

# REVIEW 13: права проверяются на каждом эндпоинте отдельно: забытый _admin откроет маршрут всем.
# Идея — отдельный слой авторизации перед сервисом: токен, роль и доступ к объекту проверяются
# до бизнес-логики, доступ объявляется декларативно (декоратор или Depends на роутере),
# закрыто по умолчанию. Дополнительный запрос «мой ли это заказ?» из этого слоя — нормальная цена.
# Границы: правила про состояние (отмена только pending) остаются в домене, под той же
# блокировкой, что и изменение, — сейчас в cancel всё смешано. Воркер или CLI этот слой обходят.
router = APIRouter(prefix="/admin", tags=["admin-catalog"])


@router.post("/brands", response_model=AdminBrandRead, status_code=201)
async def create_brand(
    payload: BrandCreate,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminBrandRead:
    brand = await CatalogService(session).create_brand(payload)
    return AdminBrandRead.model_validate(brand)


@router.get("/brands", response_model=list[AdminBrandRead])
async def list_brands(
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[AdminBrandRead]:
    brands = await CatalogService(session).list_brands()
    return [AdminBrandRead.model_validate(brand) for brand in brands]


@router.post("/products", response_model=AdminProductRead, status_code=201)
async def create_product(
    payload: ProductCreate,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminProductRead:
    return await CatalogService(session).create_product(payload)


@router.get("/products", response_model=list[AdminProductRead])
async def list_products(
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[AdminProductRead]:
    return await CatalogService(session).list_admin_products()


@router.get("/products/{product_id}", response_model=AdminProductRead)
async def get_product(
    product_id: UUID,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminProductRead:
    return await CatalogService(session).get_admin_product(product_id)


@router.patch("/products/{product_id}", response_model=AdminProductRead)
async def update_product(
    product_id: UUID,
    payload: ProductUpdate,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminProductRead:
    return await CatalogService(session).update_product(product_id, payload)


@router.post("/products/{product_id}/variants", response_model=AdminVariantRead, status_code=201)
async def create_variant(
    product_id: UUID,
    payload: VariantCreate,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminVariantRead:
    return await CatalogService(session).create_variant(product_id, payload)


@router.patch("/variants/{variant_id}", response_model=AdminVariantRead)
async def update_variant(
    variant_id: UUID,
    payload: VariantUpdate,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminVariantRead:
    return await CatalogService(session).update_variant(variant_id, payload)


@router.post("/products/{product_id}/unpublish", response_model=AdminProductRead)
async def unpublish_product(
    product_id: UUID,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminProductRead:
    return await CatalogService(session).unpublish_product(product_id)


@router.post("/variants/{variant_id}/unpublish", response_model=AdminVariantRead)
async def unpublish_variant(
    variant_id: UUID,
    _admin: CurrentAdmin,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AdminVariantRead:
    return await CatalogService(session).unpublish_variant(variant_id)
