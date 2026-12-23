from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from api.v1.schemas.order import CheckoutRequest, OrderRead, ShippingAddressRead
from models.cart import CartItem
from models.catalog import Product, ProductVariant
from models.enums import OrderStatus, PublicationStatus, UserRole
from models.order import Order, OrderItem
from models.user import User
from services.cart_service import CartService
from services.idempotency_service import IdempotencyService, hash_request_body
from utils.exceptions import ConflictError, NotFoundError, PriceChangedError

ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


def serialize_order(order: Order) -> dict[str, Any]:
    return OrderRead(
        id=order.id,
        status=order.status,
        currency=order.currency,
        total=order.total,
        shipping_address=ShippingAddressRead(
            recipient=order.ship_recipient,
            phone=order.ship_phone,
            line1=order.ship_line1,
            line2=order.ship_line2,
            city=order.ship_city,
            postal_code=order.ship_postal_code,
            country=order.ship_country,
        ),
        items=[
            {
                "variant_id": item.variant_id,
                "product_name": item.product_name,
                "sku": item.sku,
                "unit_price": item.unit_price,
                "quantity": item.quantity,
                "currency": item.currency,
                "line_total": item.line_total,
            }
            for item in order.items
        ],
        created_at=order.created_at,
        updated_at=order.updated_at,
    ).model_dump(mode="json")


class OrderService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.carts = CartService(session)
        self.idempotency = IdempotencyService(session)

    async def _load_order(self, order_id: UUID) -> Order | None:
        return await self.session.scalar(
            select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
        )

    async def checkout(
        self,
        *,
        user: User,
        payload: CheckoutRequest,
        idempotency_key: str,
        method: str,
        path: str,
    ) -> tuple[int, dict[str, Any]]:
        body_hash = hash_request_body(payload.model_dump(mode="json"))
        await self.idempotency.lock_key(user.id, idempotency_key)
        existing = await self.idempotency.get(user.id, idempotency_key)
        if existing is not None:
            return await self.idempotency.replay_or_conflict(
                existing,
                method=method,
                path=path,
                body_hash=body_hash,
            )

        cart = await self.carts._get_or_create_cart(user.id, lock=True)
        items = list(
            (
                await self.session.scalars(
                    select(CartItem)
                    .where(CartItem.cart_id == cart.id)
                    .order_by(CartItem.variant_id)
                )
            ).all()
        )
        if not items:
            raise ConflictError("Cart is empty")

        variant_ids = [item.variant_id for item in items]
        variants = list(
            (
                await self.session.scalars(
                    select(ProductVariant)
                    .where(ProductVariant.id.in_(variant_ids))
                    .order_by(ProductVariant.id)
                    .with_for_update()
                )
            ).all()
        )
        variants_by_id = {variant.id: variant for variant in variants}
        product_ids = {variant.product_id for variant in variants}
        products = list(
            (
                await self.session.scalars(
                    select(Product).where(Product.id.in_(product_ids)).with_for_update()
                )
            ).all()
        )
        products_by_id = {product.id: product for product in products}

        order_items: list[OrderItem] = []
        total = Decimal("0.00")
        currency: str | None = None
        for item in items:
            variant = variants_by_id.get(item.variant_id)
            if variant is None:
                raise ConflictError("Cart contains an unavailable item")
            product = products_by_id.get(variant.product_id)
            if (
                product is None
                or product.status != PublicationStatus.ON_SALE
                or variant.status != PublicationStatus.ON_SALE
            ):
                raise ConflictError("Cart contains an unavailable item")
            if variant.stock < item.quantity:
                raise ConflictError("Insufficient stock")
            if currency is None:
                currency = variant.currency
            elif currency != variant.currency:
                raise ConflictError("Cart contains mixed currencies")
            line_total = (variant.price * item.quantity).quantize(Decimal("0.01"))
            total += line_total
            order_items.append(
                OrderItem(
                    variant_id=variant.id,
                    product_name=product.name,
                    sku=variant.sku,
                    unit_price=variant.price,
                    quantity=item.quantity,
                    currency=variant.currency,
                    line_total=line_total,
                )
            )
            variant.stock -= item.quantity

        total = total.quantize(Decimal("0.01"))
        if payload.expected_total is not None and Decimal(payload.expected_total) != total:
            raise PriceChangedError(f"{total:.2f}")

        address = payload.shipping_address
        order = Order(
            user_id=user.id,
            status=OrderStatus.PENDING,
            currency=currency or "RUB",
            total=total,
            ship_recipient=address.recipient,
            ship_phone=address.phone,
            ship_line1=address.line1,
            ship_line2=address.line2,
            ship_city=address.city,
            ship_postal_code=address.postal_code,
            ship_country=address.country.upper(),
            items=order_items,
        )
        self.session.add(order)
        for item in items:
            await self.session.delete(item)
        await self.session.flush()
        await self.session.refresh(order, attribute_names=["items"])
        loaded = await self._load_order(order.id)
        if loaded is None:
            raise ConflictError("Order could not be created")
        body = serialize_order(loaded)
        await self.idempotency.store(
            user_id=user.id,
            key=idempotency_key,
            method=method,
            path=path,
            body_hash=body_hash,
            response_code=201,
            response_body=body,
        )
        await self.session.commit()
        return 201, body

    # REVIEW 4: списки без пагинации (здесь, list_admin_orders, list_admin_products): вся история
    # в память и в один ответ. В каталоге пагинация есть; добавить позже — сломать контракт.
    async def list_own_orders(self, user_id: UUID) -> list[dict[str, Any]]:
        orders = (
            await self.session.scalars(
                select(Order)
                .options(selectinload(Order.items))
                .where(Order.user_id == user_id)
                .order_by(Order.created_at.desc())
            )
        ).all()
        return [serialize_order(order) for order in orders]

    async def get_own_order(self, user_id: UUID, order_id: UUID) -> dict[str, Any]:
        order = await self._load_order(order_id)
        if order is None or order.user_id != user_id:
            raise NotFoundError("Resource not found")
        return serialize_order(order)

    async def pay(
        self,
        *,
        user: User,
        order_id: UUID,
        idempotency_key: str,
        method: str,
        path: str,
    ) -> tuple[int, dict[str, Any]]:
        body_hash = hash_request_body({"order_id": str(order_id)})
        await self.idempotency.lock_key(user.id, idempotency_key)
        existing = await self.idempotency.get(user.id, idempotency_key)
        if existing is not None:
            return await self.idempotency.replay_or_conflict(
                existing,
                method=method,
                path=path,
                body_hash=body_hash,
            )

        order = await self.session.scalar(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id)
            .with_for_update()
        )
        if order is None or order.user_id != user.id:
            raise NotFoundError("Resource not found")
        if order.status != OrderStatus.PENDING:
            raise ConflictError("Order cannot be paid")
        order.status = OrderStatus.PAID
        await self.session.flush()
        await self.session.refresh(order)
        body = serialize_order(order)
        await self.idempotency.store(
            user_id=user.id,
            key=idempotency_key,
            method=method,
            path=path,
            body_hash=body_hash,
            response_code=200,
            response_body=body,
        )
        await self.session.commit()
        return 200, body

    async def cancel(self, user: User, order_id: UUID) -> dict[str, Any]:
        order = await self.session.scalar(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id)
            .with_for_update()
        )
        if order is None:
            raise NotFoundError("Resource not found")
        is_owner = order.user_id == user.id
        is_admin = user.role == UserRole.ADMIN
        if not is_owner and not is_admin:
            raise NotFoundError("Resource not found")
        if is_owner and not is_admin and order.status != OrderStatus.PENDING:
            raise ConflictError("Order cannot be cancelled")
        if order.status not in {OrderStatus.PENDING, OrderStatus.PAID}:
            raise ConflictError("Order cannot be cancelled")
        await self._return_stock(order)
        order.status = OrderStatus.CANCELLED
        await self.session.commit()
        loaded = await self._load_order(order.id)
        if loaded is None:
            raise NotFoundError("Resource not found")
        return serialize_order(loaded)

    async def list_admin_orders(self) -> list[dict[str, Any]]:
        orders = (
            await self.session.scalars(
                select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())
            )
        ).all()
        return [serialize_order(order) for order in orders]

    async def get_admin_order(self, order_id: UUID) -> dict[str, Any]:
        order = await self._load_order(order_id)
        if order is None:
            raise NotFoundError("Resource not found")
        return serialize_order(order)

    async def update_status(self, order_id: UUID, status: OrderStatus) -> dict[str, Any]:
        order = await self.session.scalar(
            select(Order)
            .options(selectinload(Order.items))
            .where(Order.id == order_id)
            .with_for_update()
        )
        if order is None:
            raise NotFoundError("Resource not found")
        if status not in ALLOWED_TRANSITIONS[order.status]:
            raise ConflictError("Illegal order status transition")
        if status == OrderStatus.CANCELLED:
            await self._return_stock(order)
        order.status = status
        await self.session.commit()
        loaded = await self._load_order(order.id)
        if loaded is None:
            raise NotFoundError("Resource not found")
        return serialize_order(loaded)

    async def _return_stock(self, order: Order) -> None:
        variant_ids = sorted({item.variant_id for item in order.items})
        variants = list(
            (
                await self.session.scalars(
                    select(ProductVariant)
                    .where(ProductVariant.id.in_(variant_ids))
                    .order_by(ProductVariant.id)
                    .with_for_update()
                )
            ).all()
        )
        variants_by_id = {variant.id: variant for variant in variants}
        for item in order.items:
            variant = variants_by_id[item.variant_id]
            variant.stock += item.quantity
