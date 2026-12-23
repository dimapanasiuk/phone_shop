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
from utils.exceptions import ConflictError, NotFoundError, PriceChangedError, ForbiddenError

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
    # REVIEW 9: зависимости создаются внутри, SQL и commit тут же — фейки не подставить,
    # расчёт суммы и проверки тестируются только через HTTP и Postgres. Передавай репозитории
    # снаружи: сценарий проверяется unit-тестом. Блокировки всё равно проверять на Postgres.
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.carts = CartService(session)
        self.idempotency = IdempotencyService(session)

    async def _load_order(self, order_id: UUID) -> Order | None:
        return await self.session.scalar(
            select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
        )

    # REVIEW 6: корзина, склад и заказ меняются одним commit. Для монолита это верно,
    # но это цена будущего разделения: у сервисов с разными базами общей транзакции нет.
    # Понадобятся резерв склада с TTL, компенсации (saga) и outbox — сейчас это избыточно.
    # Шов можно сделать уже сейчас: inventory.reserve() и carts.clear() вместо прямой
    # работы с чужими таблицами, в той же сессии и с тем же commit.


    command: create_order : rollback delete_order (created)
    command: reserver_produce: rollback: release_product
    command: paymanet: rollback: refund_payment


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

        # REVIEW 7: OrderService сам ходит в таблицы корзины и склада. Нужны репозитории с методами
        # намерения (reserve, clear): без commit, сессию получают снаружи. Сервис только
        # оркеструет сценарий — появятся границы модулей.

        # try:
        #     transaction.create()
        order_repository.create(order, transaction)
        cart_repository.clear(cart, transaction)
        store_repository.reserve(variant, quantity, transaction)
        # except IntegrityError:
        #     transaction.rollback()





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
        # REVIEW 16: with_for_update() здесь очень к месту: «проверил остаток → списал» неделимо,
        # а order_by(id) защищает от deadlock. Но подозреваю, что ты не до конца понимаешь, что он
        # делает, — объясни своими словами: что блокируется, до каких пор, что будет без него?
        # И закрепи тестом, который падает без with_for_update(): текущий gather этого не гарантирует.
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
            # REVIEW 17: stock уже списан — это резерв, но без TTL: неоплаченный PENDING держит товар
            # вечно. Нужен срок жизни заказа и фоновая отмена с возвратом на склад.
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
        # REVIEW 14: тут смешаны доступ (чей заказ, какая роль) и правило «из какого статуса можно
        # отменить». Дизайн-вопрос: какой слой за что отвечает. Пример: два метода API —
        # cancel_by_customer (только свой и PENDING) и cancel_by_admin (PENDING или PAID), а в сервисе
        # один cancel(order_id, allowed_from): кто и из каких статусов — решено до вызова, без ролей.
        # Кстати, админ уже отменяет через update_status — сейчас у отмены два пути.
        is_owner = order.user_id == user.id
        is_admin = user.role == UserRole.ADMIN
        # REVIEW 15 (лирическое): чужой заказ — 404 вместо 403. Приём законный и очень частый
        # (не раскрывает, что заказ есть), но при отладке не понять: заказа нет или нельзя.
        # Я бы отдавал 403. Если прятать — писать настоящую причину в лог.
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

    # REVIEW 8: клиент не узнаёт о смене статуса — уведомлений нет. Слать прямо отсюда нельзя:
    # до commit можно сообщить о том, чего не будет, после — потерять сообщение при падении.
    # Outbox: событие пишется в таблицу в той же транзакции, отдельный процесс доставляет его
    # с повторами. Доставка «минимум один раз», получатель должен быть идемпотентным.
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
