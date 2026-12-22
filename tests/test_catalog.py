from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import create_admin, create_customer, seed_published_catalog


async def test_public_catalog_hides_drafts_and_shows_on_sale_variants(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    catalog = await seed_published_catalog(client, admin["headers"])

    response = await client.get("/api/v1/catalog/products")
    assert response.status_code == 200
    body = response.json()
    names = [item["name"] for item in body["items"]]
    assert names == ["iPhone 16"]
    assert len(body["items"][0]["variants"]) == 2
    assert body["items"][0]["variants"][0]["price"]
    assert body["items"][0]["variants"][0]["currency"] == "RUB"

    card = await client.get(f"/api/v1/catalog/products/{catalog['product']['id']}")
    assert card.status_code == 200
    assert card.json()["name"] == "iPhone 16"
    assert len(card.json()["variants"]) == 2

    hidden = await client.get(f"/api/v1/catalog/products/{catalog['draft']['id']}")
    assert hidden.status_code == 404


async def test_public_catalog_filters_sort_and_pagination(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    catalog = await seed_published_catalog(client, admin["headers"], stock=2)
    await client.patch(
        f"/api/v1/admin/variants/{catalog['variants'][1]['id']}",
        json={"stock": 0},
        headers=admin["headers"],
    )

    filtered = await client.get(
        "/api/v1/catalog/products",
        params={
            "brand_id": catalog["brand"]["id"],
            "min_price": "70000.00",
            "max_price": "80000.00",
            "storage_gb": 256,
            "in_stock": True,
            "sort": "price_asc",
            "page": 1,
            "page_size": 1,
        },
    )
    assert filtered.status_code == 200
    body = filtered.json()
    assert body["total"] == 1
    assert body["page_size"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["variants"][0]["storage_gb"] == 256
    assert body["items"][0]["variants"][0]["available"] is True

    await client.post(
        f"/api/v1/admin/variants/{catalog['variants'][0]['id']}/unpublish",
        headers=admin["headers"],
    )
    card = await client.get(f"/api/v1/catalog/products/{catalog['product']['id']}")
    variant_ids = [item["id"] for item in card.json()["variants"]]
    assert catalog["variants"][0]["id"] not in variant_ids


async def test_admin_catalog_create_publish_unpublish_and_customer_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    admin = await create_admin(client, db_session)
    customer = await create_customer(client)

    forbidden = await client.post(
        "/api/v1/admin/brands",
        json={"name": "Samsung"},
        headers=customer["headers"],
    )
    assert forbidden.status_code == 403

    catalog = await seed_published_catalog(client, admin["headers"], second_variant=True)
    admin_list = await client.get("/api/v1/admin/products", headers=admin["headers"])
    assert admin_list.status_code == 200
    names = {item["name"] for item in admin_list.json()}
    assert "Draft Phone" in names
    assert "iPhone 16" in names

    unpublished = await client.post(
        f"/api/v1/admin/variants/{catalog['variants'][1]['id']}/unpublish",
        headers=admin["headers"],
    )
    assert unpublished.status_code == 200
    public = await client.get("/api/v1/catalog/products")
    public_variant_ids = [
        variant["id"] for item in public.json()["items"] for variant in item["variants"]
    ]
    assert catalog["variants"][1]["id"] not in public_variant_ids

    admin_card = await client.get(
        f"/api/v1/admin/products/{catalog['product']['id']}",
        headers=admin["headers"],
    )
    admin_variant_ids = [item["id"] for item in admin_card.json()["variants"]]
    assert catalog["variants"][1]["id"] in admin_variant_ids

    updated = await client.patch(
        f"/api/v1/admin/variants/{catalog['variants'][0]['id']}",
        json={"price": "74990.00", "stock": 7},
        headers=admin["headers"],
    )
    assert updated.status_code == 200
    card = await client.get(f"/api/v1/catalog/products/{catalog['product']['id']}")
    live = next(
        item for item in card.json()["variants"] if item["id"] == catalog["variants"][0]["id"]
    )
    assert live["price"] == "74990.00"
    assert live["stock"] == 7
