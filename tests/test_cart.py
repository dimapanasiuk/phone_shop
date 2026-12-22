import asyncio

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import create_admin, create_customer, seed_published_catalog


async def test_guest_cart_is_unauthorized(client: AsyncClient) -> None:
    response = await client.get("/api/v1/cart")
    assert response.status_code == 401


async def test_cart_merges_duplicate_variant_and_reads_live_price(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    catalog = await seed_published_catalog(client, admin["headers"], second_variant=False)
    variant_id = catalog["variants"][0]["id"]

    first = await client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": 1},
        headers=customer["headers"],
    )
    assert first.status_code == 200
    second = await client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": 2},
        headers=customer["headers"],
    )
    assert second.status_code == 200
    assert len(second.json()["items"]) == 1
    assert second.json()["items"][0]["quantity"] == 3

    await client.patch(
        f"/api/v1/admin/variants/{variant_id}",
        json={"price": "75990.00"},
        headers=admin["headers"],
    )
    cart = await client.get("/api/v1/cart", headers=customer["headers"])
    assert cart.json()["items"][0]["unit_price"] == "75990.00"


async def test_off_sale_cart_line_is_unavailable(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    catalog = await seed_published_catalog(client, admin["headers"], second_variant=False)
    variant_id = catalog["variants"][0]["id"]
    added = await client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": 1},
        headers=customer["headers"],
    )
    assert added.status_code == 200
    await client.post(
        f"/api/v1/admin/variants/{variant_id}/unpublish",
        headers=admin["headers"],
    )
    cart = await client.get("/api/v1/cart", headers=customer["headers"])
    assert cart.json()["items"][0]["available"] is False


async def test_concurrent_cart_adds_do_not_lose_quantity(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)
    catalog = await seed_published_catalog(client, admin["headers"], second_variant=False)
    variant_id = catalog["variants"][0]["id"]

    responses = await asyncio.gather(
        client.post(
            "/api/v1/cart/items",
            json={"variant_id": variant_id, "quantity": 1},
            headers=customer["headers"],
        ),
        client.post(
            "/api/v1/cart/items",
            json={"variant_id": variant_id, "quantity": 1},
            headers=customer["headers"],
        ),
    )
    assert all(response.status_code == 200 for response in responses)
    cart = await client.get("/api/v1/cart", headers=customer["headers"])
    assert len(cart.json()["items"]) == 1
    assert cart.json()["items"][0]["quantity"] == 2


async def test_cart_is_scoped_to_current_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    owner = await create_customer(client)
    other = await create_customer(client)
    catalog = await seed_published_catalog(client, admin["headers"], second_variant=False)
    variant_id = catalog["variants"][0]["id"]
    await client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": 1},
        headers=owner["headers"],
    )

    other_cart = await client.get("/api/v1/cart", headers=other["headers"])
    assert other_cart.status_code == 200
    assert other_cart.json()["items"] == []

    missing = await client.patch(
        f"/api/v1/cart/items/{variant_id}",
        json={"quantity": 4},
        headers=other["headers"],
    )
    assert missing.status_code == 404
    assert "owner" not in missing.text.lower()
