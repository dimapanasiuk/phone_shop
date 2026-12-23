from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api.v1.schemas.cart import CartItemRead, CartRead
from models.cart import Cart, CartItem
from models.catalog import ProductVariant
from models.enums import PublicationStatus
from utils.exceptions import ConflictError, NotFoundError


class CartService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _get_or_create_cart(self, user_id: UUID, *, lock: bool) -> Cart:
        stmt = select(Cart).where(Cart.user_id == user_id)
        if lock:
            stmt = stmt.with_for_update()
        cart = await self.session.scalar(stmt)
        if cart is not None:
            return cart

        cart = Cart(user_id=user_id)
        self.session.add(cart)
        try:
            await self.session.flush()
        except IntegrityError:
            await self.session.rollback()
            stmt = select(Cart).where(Cart.user_id == user_id)
            if lock:
                stmt = stmt.with_for_update()
            cart = await self.session.scalar(stmt)
            if cart is None:
                raise
        if lock:
            cart = await self.session.scalar(
                select(Cart).where(Cart.id == cart.id).with_for_update()
            )
            if cart is None:
                raise NotFoundError("Resource not found")
        return cart

    async def _load_cart(self, cart_id: UUID) -> Cart:
        cart = await self.session.scalar(
            select(Cart)
            .options(
                selectinload(Cart.items)
                .selectinload(CartItem.variant)
                .selectinload(ProductVariant.product)
            )
            .where(Cart.id == cart_id)
        )
        if cart is None:
            raise NotFoundError("Resource not found")
        return cart

    def _line_available(self, variant: ProductVariant) -> bool:
        return (
            variant.status == PublicationStatus.ON_SALE
            and variant.product.status == PublicationStatus.ON_SALE
        )

    def _to_cart_read(self, cart: Cart) -> CartRead:
        items: list[CartItemRead] = []
        total = Decimal("0.00")
        currency = "RUB"
        for item in cart.items:
            variant = item.variant
            available = self._line_available(variant)
            line_total = (variant.price * item.quantity).quantize(Decimal("0.01"))
            if available:
                total += line_total
            currency = variant.currency
            items.append(
                CartItemRead(
                    variant_id=variant.id,
                    product_id=variant.product_id,
                    product_name=variant.product.name,
                    sku=variant.sku,
                    storage_gb=variant.storage_gb,
                    color=variant.color,
                    quantity=item.quantity,
                    unit_price=variant.price,
                    currency=variant.currency,
                    line_total=line_total,
                    stock=variant.stock,
                    available=available,
                    insufficient_stock=item.quantity > variant.stock,
                )
            )
        return CartRead(items=items, total=total, currency=currency)

    async def get_cart(self, user_id: UUID) -> CartRead:
        cart = await self._get_or_create_cart(user_id, lock=False)
        await self.session.commit()
        loaded = await self._load_cart(cart.id)
        return self._to_cart_read(loaded)

    # REVIEW 5: POST прибавляет количество, поэтому ретрай после таймаута удвоит товар.
    # Проще задавать итоговое количество: PUT /cart/items/{variant_id} идемпотентен сам по себе.
    async def add_item(self, user_id: UUID, variant_id: UUID, quantity: int) -> CartRead:
        variant = await self.session.scalar(
            select(ProductVariant)
            .options(selectinload(ProductVariant.product))
            .where(ProductVariant.id == variant_id)
        )
        if variant is None:
            raise NotFoundError("Resource not found")
        if not self._line_available(variant):
            raise ConflictError("Variant is not available")

        cart = await self._get_or_create_cart(user_id, lock=True)
        stmt = (
            insert(CartItem)
            .values(cart_id=cart.id, variant_id=variant_id, quantity=quantity)
            .on_conflict_do_update(
                constraint="uq_cart_items_cart_variant",
                set_={"quantity": CartItem.quantity + quantity},
            )
        )
        await self.session.execute(stmt)
        await self.session.commit()
        loaded = await self._load_cart(cart.id)
        return self._to_cart_read(loaded)

    async def update_item(self, user_id: UUID, variant_id: UUID, quantity: int) -> CartRead:
        cart = await self._get_or_create_cart(user_id, lock=True)
        item = await self.session.scalar(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.variant_id == variant_id)
        )
        if item is None:
            raise NotFoundError("Resource not found")
        item.quantity = quantity
        await self.session.commit()
        loaded = await self._load_cart(cart.id)
        return self._to_cart_read(loaded)

    async def remove_item(self, user_id: UUID, variant_id: UUID) -> CartRead:
        cart = await self._get_or_create_cart(user_id, lock=True)
        item = await self.session.scalar(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.variant_id == variant_id)
        )
        if item is None:
            raise NotFoundError("Resource not found")
        await self.session.delete(item)
        await self.session.commit()
        loaded = await self._load_cart(cart.id)
        return self._to_cart_read(loaded)
