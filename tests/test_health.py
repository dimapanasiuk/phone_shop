from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from db.session import get_db
from main import app
from tests.conftest import SHIPPING_ADDRESS, create_admin, create_customer, seed_published_catalog


async def test_liveness_and_readiness(client: AsyncClient) -> None:
    health = await client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] is True


async def test_database_unavailable_is_distinct_and_safe(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    catalog = await seed_published_catalog(
        client,
        admin["headers"],
        second_variant=False,
    )
    await client.post(
        "/api/v1/cart/items",
        json={"variant_id": catalog["variants"][0]["id"], "quantity": 1},
        headers=customer["headers"],
    )

    async def broken_db() -> AsyncGenerator[Any]:
        raise OperationalError("SELECT 1", {}, Exception("connection refused to db.internal:5432"))
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken_db
    try:
        responses = [
            await client.get("/api/v1/catalog/products"),
            await client.get("/api/v1/cart", headers=customer["headers"]),
            await client.post(
                "/api/v1/orders",
                json={"shipping_address": SHIPPING_ADDRESS},
                headers={**customer["headers"], "Idempotency-Key": str(uuid4())},
            ),
        ]
        for response in responses:
            assert response.status_code == 503
            body = response.json()
            assert body["error"]["code"] == "database_unavailable"
            serialized = response.text.lower()
            assert "db.internal" not in serialized
            assert "select 1" not in serialized
            assert "password" not in serialized
    finally:
        app.dependency_overrides.clear()

    key = str(uuid4())
    recovered = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS},
        headers={**customer["headers"], "Idempotency-Key": key},
    )
    assert recovered.status_code == 201
    replay = await client.post(
        "/api/v1/orders",
        json={"shipping_address": SHIPPING_ADDRESS},
        headers={**customer["headers"], "Idempotency-Key": key},
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == recovered.json()["id"]
