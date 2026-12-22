from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from api.v1.schemas.catalog import CatalogListQuery, CatalogListResponse, CatalogProductDetail
from db.session import get_db
from services.catalog_service import CatalogService

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/products", response_model=CatalogListResponse)
async def list_products(
    session: Annotated[AsyncSession, Depends(get_db)],
    query: Annotated[CatalogListQuery, Query()],
) -> CatalogListResponse:
    return await CatalogService(session).list_public_products(query)


@router.get("/products/{product_id}", response_model=CatalogProductDetail)
async def get_product(
    product_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CatalogProductDetail:
    return await CatalogService(session).get_public_product(product_id)
