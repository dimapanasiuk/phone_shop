# Quickstart: Phone Shop Backend

Validate the first shop slice against a local API. Field rules live in
[data-model.md](./data-model.md). HTTP shapes live in
[contracts/shop-api.md](./contracts/shop-api.md).

## Prerequisites

- Docker
- uv
- Python 3.14
- `.env` copied from `.env.example`

## Setup

```bash
cp .env.example .env
uv sync
docker compose up -d postgres
PYTHONPATH=src uv run alembic upgrade head
PYTHONPATH=src uv run fastapi dev src/main.py
```

API docs: http://localhost:8000/docs

Create an admin outside public registration, for example by updating one
user's role in Postgres after that user has registered.

## Scenario 1: Public catalog hides drafts

1. Register a customer and an admin.
2. As admin, create a brand, a draft product, and a variant with stock.
3. `GET /api/v1/catalog/products` does not show the draft.
4. Publish the product and variant.
5. The public list and product card now show the live price and stock.

## Scenario 2: Signed-in cart uses live prices

1. Sign in as the customer.
2. `POST /api/v1/cart/items` with the published variant.
3. Add the same variant again and confirm one line with a higher quantity.
4. As admin, change the variant price.
5. `GET /api/v1/cart` shows the new price.
6. Call cart routes without a token and confirm `401`.

## Scenario 3: Checkout copies price and decrements stock

1. Put an in-stock variant in the cart.
2. `POST /api/v1/orders` with `Idempotency-Key` and a shipping address.
3. Confirm `201`, empty cart, lower stock, and order lines with copied
   name, SKU, and price.
4. Repeat the same request with the same key and body. Confirm the same
   order and no second stock decrement.
5. Change the catalog price. `GET /api/v1/orders/{id}` still shows the
   purchase price.

## Scenario 4: Last unit and price change

1. Set variant stock to 1.
2. Run two customer checkouts at the same time. Exactly one succeeds and
   stock ends at 0.
3. In a separate cart, check out with a wrong `expected_total`. Confirm
   `409`, unchanged stock, and the new total in the error payload.

## Scenario 5: Ownership and stub payment

1. Customer A cannot read customer B's order; the response is `404`.
2. Customer A pays a pending order with stub payment and the order becomes
   `paid`.
3. Admin moves the order to `shipped`, then `delivered`.
4. Cancel after `shipped` is refused.

## Scenario 6: Readiness and outage

1. `GET /health/ready` returns ready while Postgres is up.
2. Stop Postgres. Readiness returns `503`.
3. A catalog request returns `database_unavailable` without a DSN or SQL.
4. Start Postgres again and confirm readiness recovers.

## Automated checks

```bash
make lint
make typecheck
PYTHONPATH=src uv run pytest
```

Race, ownership, and idempotency cases belong in the automated suite, not
only in this manual guide.
