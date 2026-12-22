import asyncio
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import SHIPPING_ADDRESS, create_admin, create_customer, seed_published_catalog


async def _add_and_checkout(
    client: AsyncClient,
    headers: dict[str, str],
    variant_id: str,
    *,
    quantity: int = 1,
    expected_total: str | None = None,
    key: str | None = None,
) -> tuple[int, dict]:
    added = await client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": quantity},
        headers=headers,
    )
    assert added.status_code == 200, added.text
    payload: dict = {"shipping_address": SHIPPING_ADDRESS}
    if expected_total is not None:
        payload["expected_total"] = expected_total
    response = await client.post(
        "/api/v1/orders",
        json=payload,
        headers={**headers, "Idempotency-Key": key or str(uuid4())},
    )
    return response.status_code, response.json()


async def test_checkout_success_snapshot_and_idempotent_replay(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    catalog = await seed_published_catalog(
        client,
        admin["headers"],
        price="79990.00",
        stock=2,
        second_variant=False,
    )
    variant_id = catalog["variants"][0]["id"]
    key = str(uuid4())
    status_code, order = await _add_and_checkout(
        client,
        customer["headers"],
        variant_id,
        expected_total="79990.00",
        key=key,
    )
    assert status_code == 201
    assert order["status"] == "pending"
    assert order["items"][0]["unit_price"] == "79990.00"
    assert order["items"][0]["sku"]
    assert order["shipping_address"]["city"] == "Moscow"

    cart = await client.get("/api/v1/cart", headers=customer["headers"])
    assert cart.json()["items"] == []
    card = await client.get(f"/api/v1/catalog/products/{catalog['product']['id']}")
    assert card.json()["variants"][0]["stock"] == 1

    replay = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS, "expected_total": "79990.00"},
        headers={**customer["headers"], "Idempotency-Key": key},
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == order["id"]
    card_after = await client.get(f"/api/v1/catalog/products/{catalog['product']['id']}")
    assert card_after.json()["variants"][0]["stock"] == 1

    await client.patch(
        f"/api/v1/admin/variants/{variant_id}",
        json={"price": "1.00"},
        headers=admin["headers"],
    )
    detail = await client.get(f"/api/v1/orders/{order['id']}", headers=customer["headers"])
    assert detail.json()["items"][0]["unit_price"] == "79990.00"


async def test_checkout_rejects_empty_cart_off_sale_stock_and_price_change(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    catalog = await seed_published_catalog(
        client,
        admin["headers"],
        stock=1,
        second_variant=False,
    )
    variant_id = catalog["variants"][0]["id"]

    empty = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS},
        headers={**customer["headers"], "Idempotency-Key": str(uuid4())},
    )
    assert empty.status_code == 409

    await client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": 1},
        headers=customer["headers"],
    )
    mismatch = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS, "expected_total": "1.00"},
        headers={**customer["headers"], "Idempotency-Key": str(uuid4())},
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "price_changed"
    assert mismatch.json()["error"]["new_total"] == "79990.00"
    cart = await client.get("/api/v1/cart", headers=customer["headers"])
    assert cart.json()["items"][0]["quantity"] == 1

    await client.patch(
        f"/api/v1/admin/variants/{variant_id}",
        json={"stock": 0},
        headers=admin["headers"],
    )
    stocked_out = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS},
        headers={**customer["headers"], "Idempotency-Key": str(uuid4())},
    )
    assert stocked_out.status_code == 409

    await client.patch(
        f"/api/v1/admin/variants/{variant_id}",
        json={"stock": 1},
        headers=admin["headers"],
    )
    await client.post(
        f"/api/v1/admin/variants/{variant_id}/unpublish",
        headers=admin["headers"],
    )
    off_sale = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS},
        headers={**customer["headers"], "Idempotency-Key": str(uuid4())},
    )
    assert off_sale.status_code == 409


async def test_idempotency_key_conflict_and_last_unit_race(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    first = await create_customer(client)
    second = await create_customer(client)
    catalog = await seed_published_catalog(
        client,
        admin["headers"],
        stock=1,
        second_variant=False,
    )
    variant_id = catalog["variants"][0]["id"]
    key = str(uuid4())
    status_code, _order = await _add_and_checkout(client, first["headers"], variant_id, key=key)
    assert status_code == 201

    conflict = await client.post(
        "/api/v1/orders",
        json={
            "shipping_address": {**SHIPPING_ADDRESS, "city": "Kazan"},
            "expected_total": "79990.00",
        },
        headers={**first["headers"], "Idempotency-Key": key},
    )
    assert conflict.status_code == 409

    brand = await client.post(
        "/api/v1/admin/brands",
        json={"name": "Google"},
        headers=admin["headers"],
    )
    product = await client.post(
        "/api/v1/admin/products",
        json={"brand_id": brand.json()["id"], "name": "Pixel 9", "status": "on_sale"},
        headers=admin["headers"],
    )
    variant = await client.post(
        f"/api/v1/admin/products/{product.json()['id']}/variants",
        json={
            "sku": "PIXEL-128-BLK",
            "storage_gb": 128,
            "color": "black",
            "price": "69990.00",
            "stock": 1,
            "status": "on_sale",
        },
        headers=admin["headers"],
    )
    race_variant = variant.json()["id"]
    await client.post(
        "/api/v1/cart/items",
        json={"variant_id": race_variant, "quantity": 1},
        headers=first["headers"],
    )
    await client.post(
        "/api/v1/cart/items",
        json={"variant_id": race_variant, "quantity": 1},
        headers=second["headers"],
    )

    responses = await asyncio.gather(
        client.post(
            "/api/v1/orders",
            json={"shipping_address": SHIPPING_ADDRESS},
            headers={**first["headers"], "Idempotency-Key": str(uuid4())},
        ),
        client.post(
            "/api/v1/orders",
            json={"shipping_address": SHIPPING_ADDRESS},
            headers={**second["headers"], "Idempotency-Key": str(uuid4())},
        ),
    )
    statuses = sorted(response.status_code for response in responses)
    assert statuses == [201, 409]
    admin_variant = await client.get(
        f"/api/v1/admin/products/{product.json()['id']}",
        headers=admin["headers"],
    )
    assert admin_variant.json()["variants"][0]["stock"] == 0
    orders = await client.get("/api/v1/admin/orders", headers=admin["headers"])
    race_orders = [
        item
        for item in orders.json()
        if any(line["variant_id"] == race_variant for line in item["items"])
    ]
    assert len(race_orders) == 1


async def test_order_history_payment_cancel_and_admin_status(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    other = await create_customer(client)
    catalog = await seed_published_catalog(
        client,
        admin["headers"],
        stock=2,
        second_variant=False,
    )
    status_code, order = await _add_and_checkout(
        client,
        customer["headers"],
        catalog["variants"][0]["id"],
    )
    assert status_code == 201

    history = await client.get("/api/v1/orders", headers=customer["headers"])
    assert history.status_code == 200
    assert [item["id"] for item in history.json()] == [order["id"]]

    foreign = await client.get(f"/api/v1/orders/{order['id']}", headers=other["headers"])
    assert foreign.status_code == 404

    paid = await client.post(
        f"/api/v1/orders/{order['id']}/pay",
        headers={**customer["headers"], "Idempotency-Key": str(uuid4())},
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    forbidden = await client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        json={"status": "shipped"},
        headers=customer["headers"],
    )
    assert forbidden.status_code == 403

    shipped = await client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        json={"status": "shipped"},
        headers=admin["headers"],
    )
    assert shipped.status_code == 200
    delivered = await client.post(
        f"/api/v1/admin/orders/{order['id']}/status",
        json={"status": "delivered"},
        headers=admin["headers"],
    )
    assert delivered.status_code == 200

    cancel_delivered = await client.post(
        f"/api/v1/orders/{order['id']}/cancel",
        headers=customer["headers"],
    )
    assert cancel_delivered.status_code == 409

    status_code, pending = await _add_and_checkout(
        client,
        customer["headers"],
        catalog["variants"][0]["id"],
    )
    assert status_code == 201
    cancelled = await client.post(
        f"/api/v1/orders/{pending['id']}/cancel",
        headers=customer["headers"],
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    card = await client.get(f"/api/v1/catalog/products/{catalog['product']['id']}")
    assert card.json()["variants"][0]["stock"] == 1

    illegal = await client.post(
        f"/api/v1/admin/orders/{pending['id']}/status",
        json={"status": "shipped"},
        headers=admin["headers"],
    )
    assert illegal.status_code == 409
