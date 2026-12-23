import os
from collections.abc import AsyncGenerator
from typing import Any
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# REVIEW 11: тесты делают TRUNCATE в базе app — той же, что у приложения; отличается только порт,
# и README сам предлагает 5435 для dev. Один make test стирает данные. Нужна отдельная база,
# заданная принудительно (не setdefault), и отказ стартовать, если имя не кончается на _test.
# Лучше: одноразовый Postgres на прогон (testcontainers) с миграциями.
os.environ["POSTGRES_PORT"] = os.environ.get("TEST_POSTGRES_PORT", "5435")
os.environ.setdefault("SECRET_KEY", "test-secret-key-32-bytes-minimum")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_USER", "app")
os.environ.setdefault("POSTGRES_PASSWORD", "app")
os.environ.setdefault("POSTGRES_DB", "app")

from config import get_settings
from db.session import get_session_factory
from main import app
from models.enums import UserRole
from models.user import User

get_settings.cache_clear()


@pytest.fixture(autouse=True)
async def reset_database() -> AsyncGenerator[None]:
    factory = get_session_factory()
    async with factory() as session:
        await session.execute(
            text(
                """
                TRUNCATE TABLE
                    idempotency_records,
                    order_items,
                    orders,
                    cart_items,
                    carts,
                    product_variants,
                    products,
                    brands,
                    users
                RESTART IDENTITY CASCADE
                """
            )
        )
        await session.commit()
    yield


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def register_user(
    client: AsyncClient,
    *,
    email: str | None = None,
    password: str = "password123",
    full_name: str = "Test User",
) -> dict[str, Any]:
    payload = {
        "email": email or f"user-{uuid4()}@example.com",
        "password": password,
        "full_name": full_name,
    }
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return {**payload, **response.json()}


async def login(client: AsyncClient, email: str, password: str = "password123") -> str:
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_customer(client: AsyncClient) -> dict[str, Any]:
    user = await register_user(client)
    token = await login(client, user["email"], user["password"])
    return {**user, "token": token, "headers": auth_header(token)}


async def create_admin(client: AsyncClient, db_session: AsyncSession) -> dict[str, Any]:
    user = await create_customer(client)
    db_user = await db_session.get(User, user["id"])
    assert db_user is not None
    db_user.role = UserRole.ADMIN
    await db_session.commit()
    return user


SHIPPING_ADDRESS = {
    "recipient": "Ivan Petrov",
    "phone": "+79001234567",
    "line1": "Tverskaya 1",
    "line2": None,
    "city": "Moscow",
    "postal_code": "125009",
    "country": "RU",
}


async def seed_published_catalog(
    client: AsyncClient,
    admin_headers: dict[str, str],
    *,
    price: str = "79990.00",
    stock: int = 3,
    second_variant: bool = True,
) -> dict[str, Any]:
    brand = await client.post("/api/v1/admin/brands", json={"name": "Apple"}, headers=admin_headers)
    assert brand.status_code == 201, brand.text
    product = await client.post(
        "/api/v1/admin/products",
        json={
            "brand_id": brand.json()["id"],
            "name": "iPhone 16",
            "description": "Flagship phone",
            "specs": {"os": "iOS"},
        },
        headers=admin_headers,
    )
    assert product.status_code == 201, product.text
    variant = await client.post(
        f"/api/v1/admin/products/{product.json()['id']}/variants",
        json={
            "sku": f"IP16-256-BLK-{uuid4().hex[:8]}",
            "storage_gb": 256,
            "color": "black",
            "price": price,
            "stock": stock,
        },
        headers=admin_headers,
    )
    assert variant.status_code == 201, variant.text
    variants = [variant.json()]
    if second_variant:
        other = await client.post(
            f"/api/v1/admin/products/{product.json()['id']}/variants",
            json={
                "sku": f"IP16-512-WHT-{uuid4().hex[:8]}",
                "storage_gb": 512,
                "color": "white",
                "price": "99990.00",
                "stock": stock,
            },
            headers=admin_headers,
        )
        assert other.status_code == 201, other.text
        variants.append(other.json())

    published = await client.patch(
        f"/api/v1/admin/products/{product.json()['id']}",
        json={"status": "on_sale"},
        headers=admin_headers,
    )
    assert published.status_code == 200, published.text
    for item in variants:
        updated = await client.patch(
            f"/api/v1/admin/variants/{item['id']}",
            json={"status": "on_sale"},
            headers=admin_headers,
        )
        assert updated.status_code == 200, updated.text
        item["status"] = "on_sale"

    draft = await client.post(
        "/api/v1/admin/products",
        json={"brand_id": brand.json()["id"], "name": "Draft Phone"},
        headers=admin_headers,
    )
    assert draft.status_code == 201, draft.text
    return {
        "brand": brand.json(),
        "product": published.json(),
        "variants": variants,
        "draft": draft.json(),
    }
