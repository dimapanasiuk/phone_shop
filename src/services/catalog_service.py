from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api.v1.schemas.admin_catalog import (
    AdminProductRead,
    AdminVariantRead,
    BrandCreate,
    ProductCreate,
    ProductUpdate,
    VariantCreate,
    VariantUpdate,
)
from api.v1.schemas.catalog import (
    BrandRead,
    CatalogListQuery,
    CatalogListResponse,
    CatalogProductDetail,
    CatalogProductListItem,
    CatalogVariantRead,
)
from models.catalog import Brand, Product, ProductVariant
from models.enums import PublicationStatus
from utils.exceptions import ConflictError, NotFoundError


def _variant_available(variant: ProductVariant) -> bool:
    return variant.stock > 0


def _public_variant(variant: ProductVariant) -> CatalogVariantRead:
    return CatalogVariantRead(
        id=variant.id,
        sku=variant.sku,
        storage_gb=variant.storage_gb,
        color=variant.color,
        price=variant.price,
        currency=variant.currency,
        stock=variant.stock,
        available=_variant_available(variant),
        specs=variant.specs,
    )


def _admin_variant(variant: ProductVariant) -> AdminVariantRead:
    return AdminVariantRead.model_validate(variant)


def _admin_product(product: Product) -> AdminProductRead:
    return AdminProductRead(
        id=product.id,
        brand=BrandRead.model_validate(product.brand),
        name=product.name,
        description=product.description,
        status=product.status,
        specs=product.specs,
        variants=[_admin_variant(variant) for variant in product.variants],
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


class CatalogService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _public_variant_filters(self, query: CatalogListQuery) -> list[Any]:
        filters: list[Any] = [
            Product.status == PublicationStatus.ON_SALE,
            ProductVariant.status == PublicationStatus.ON_SALE,
        ]
        if query.brand_id is not None:
            filters.append(Product.brand_id == query.brand_id)
        if query.min_price is not None:
            filters.append(ProductVariant.price >= query.min_price)
        if query.max_price is not None:
            filters.append(ProductVariant.price <= query.max_price)
        if query.storage_gb is not None:
            filters.append(ProductVariant.storage_gb == query.storage_gb)
        if query.in_stock is True:
            filters.append(ProductVariant.stock > 0)
        elif query.in_stock is False:
            filters.append(ProductVariant.stock == 0)
        return filters

    async def list_public_products(self, query: CatalogListQuery) -> CatalogListResponse:
        filters = self._public_variant_filters(query)
        matching_ids = select(Product.id).join(ProductVariant).where(*filters).distinct().subquery()
        total = await self.session.scalar(select(func.count()).select_from(matching_ids)) or 0

        min_price = func.min(ProductVariant.price)
        order_by: list[Any]
        if query.sort == "price_asc":
            order_by = [min_price.asc(), Product.name.asc()]
        elif query.sort == "price_desc":
            order_by = [min_price.desc(), Product.name.asc()]
        else:
            order_by = [Product.name.asc()]

        product_ids_stmt = (
            select(Product.id)
            .join(ProductVariant)
            .where(*filters)
            .group_by(Product.id, Product.name)
            .order_by(*order_by)
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        )
        product_ids = list((await self.session.scalars(product_ids_stmt)).all())
        if not product_ids:
            return CatalogListResponse(
                items=[],
                page=query.page,
                page_size=query.page_size,
                total=total,
            )

        products = (
            await self.session.scalars(
                select(Product)
                .options(selectinload(Product.brand), selectinload(Product.variants))
                .where(Product.id.in_(product_ids))
            )
        ).all()
        products_by_id = {product.id: product for product in products}

        items: list[CatalogProductListItem] = []
        for product_id in product_ids:
            product = products_by_id[product_id]
            variants = [
                variant
                for variant in product.variants
                if variant.status == PublicationStatus.ON_SALE
                and self._variant_matches_query(variant, query)
            ]
            items.append(
                CatalogProductListItem(
                    id=product.id,
                    brand=BrandRead.model_validate(product.brand),
                    name=product.name,
                    description=product.description,
                    specs=product.specs,
                    variants=[_public_variant(variant) for variant in variants],
                )
            )
        return CatalogListResponse(
            items=items,
            page=query.page,
            page_size=query.page_size,
            total=total,
        )

    def _variant_matches_query(self, variant: ProductVariant, query: CatalogListQuery) -> bool:
        if query.min_price is not None and variant.price < query.min_price:
            return False
        if query.max_price is not None and variant.price > query.max_price:
            return False
        if query.storage_gb is not None and variant.storage_gb != query.storage_gb:
            return False
        if query.in_stock is True and variant.stock <= 0:
            return False
        return not (query.in_stock is False and variant.stock != 0)

    async def get_public_product(self, product_id: UUID) -> CatalogProductDetail:
        product = await self.session.scalar(
            select(Product)
            .options(selectinload(Product.brand), selectinload(Product.variants))
            .where(Product.id == product_id)
        )
        if product is None or product.status != PublicationStatus.ON_SALE:
            raise NotFoundError("Resource not found")
        variants = [
            variant for variant in product.variants if variant.status == PublicationStatus.ON_SALE
        ]
        if not variants:
            raise NotFoundError("Resource not found")
        return CatalogProductDetail(
            id=product.id,
            brand=BrandRead.model_validate(product.brand),
            name=product.name,
            description=product.description,
            specs=product.specs,
            variants=[_public_variant(variant) for variant in variants],
        )

    async def create_brand(self, payload: BrandCreate) -> Brand:
        brand = Brand(name=payload.name.strip())
        self.session.add(brand)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Brand name already exists") from exc
        await self.session.refresh(brand)
        return brand

    async def list_brands(self) -> list[Brand]:
        result = await self.session.scalars(select(Brand).order_by(Brand.name.asc()))
        return list(result.all())

    async def create_product(self, payload: ProductCreate) -> AdminProductRead:
        brand = await self.session.get(Brand, payload.brand_id)
        if brand is None:
            raise NotFoundError("Resource not found")
        product = Product(
            brand_id=payload.brand_id,
            name=payload.name.strip(),
            description=payload.description,
            specs=payload.specs,
            status=payload.status,
        )
        self.session.add(product)
        await self.session.commit()
        return await self.get_admin_product(product.id)

    async def list_admin_products(self) -> list[AdminProductRead]:
        products = (
            await self.session.scalars(
                select(Product)
                .options(selectinload(Product.brand), selectinload(Product.variants))
                .order_by(Product.created_at.desc())
            )
        ).all()
        return [_admin_product(product) for product in products]

    async def get_admin_product(self, product_id: UUID) -> AdminProductRead:
        product = await self.session.scalar(
            select(Product)
            .options(selectinload(Product.brand), selectinload(Product.variants))
            .where(Product.id == product_id)
        )
        if product is None:
            raise NotFoundError("Resource not found")
        return _admin_product(product)

    async def update_product(self, product_id: UUID, payload: ProductUpdate) -> AdminProductRead:
        product = await self.session.get(Product, product_id)
        if product is None:
            raise NotFoundError("Resource not found")
        if payload.brand_id is not None:
            brand = await self.session.get(Brand, payload.brand_id)
            if brand is None:
                raise NotFoundError("Resource not found")
            product.brand_id = payload.brand_id
        if payload.name is not None:
            product.name = payload.name.strip()
        if payload.description is not None:
            product.description = payload.description
        if payload.specs is not None:
            product.specs = payload.specs
        if payload.status is not None:
            product.status = payload.status
        await self.session.commit()
        return await self.get_admin_product(product_id)

    async def unpublish_product(self, product_id: UUID) -> AdminProductRead:
        product = await self.session.get(Product, product_id)
        if product is None:
            raise NotFoundError("Resource not found")
        product.status = PublicationStatus.OFF_SALE
        await self.session.commit()
        return await self.get_admin_product(product_id)

    async def create_variant(self, product_id: UUID, payload: VariantCreate) -> AdminVariantRead:
        product = await self.session.get(Product, product_id)
        if product is None:
            raise NotFoundError("Resource not found")
        variant = ProductVariant(
            product_id=product_id,
            sku=payload.sku.strip(),
            storage_gb=payload.storage_gb,
            color=payload.color.strip(),
            price=Decimal(payload.price),
            currency=payload.currency.upper(),
            stock=payload.stock,
            specs=payload.specs,
            status=payload.status,
        )
        self.session.add(variant)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("SKU already exists") from exc
        await self.session.refresh(variant)
        return _admin_variant(variant)

    async def update_variant(self, variant_id: UUID, payload: VariantUpdate) -> AdminVariantRead:
        variant = await self.session.get(ProductVariant, variant_id)
        if variant is None:
            raise NotFoundError("Resource not found")
        if payload.sku is not None:
            variant.sku = payload.sku.strip()
        if payload.storage_gb is not None:
            variant.storage_gb = payload.storage_gb
        if payload.color is not None:
            variant.color = payload.color.strip()
        if payload.price is not None:
            variant.price = Decimal(payload.price)
        if payload.stock is not None:
            variant.stock = payload.stock
        if payload.currency is not None:
            variant.currency = payload.currency.upper()
        if payload.specs is not None:
            variant.specs = payload.specs
        if payload.status is not None:
            variant.status = payload.status
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("SKU already exists") from exc
        await self.session.refresh(variant)
        return _admin_variant(variant)

    async def unpublish_variant(self, variant_id: UUID) -> AdminVariantRead:
        variant = await self.session.get(ProductVariant, variant_id)
        if variant is None:
            raise NotFoundError("Resource not found")
        variant.status = PublicationStatus.OFF_SALE
        await self.session.commit()
        await self.session.refresh(variant)
        return _admin_variant(variant)

    async def get_sellable_variant(self, variant_id: UUID) -> ProductVariant:
        variant = await self.session.scalar(
            select(ProductVariant)
            .options(selectinload(ProductVariant.product))
            .where(ProductVariant.id == variant_id)
        )
        if variant is None:
            raise NotFoundError("Resource not found")
        return variant
