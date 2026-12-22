# Implementation Plan: Phone Shop Backend

**Branch**: `001-phone-shop-backend` | **Date**: 2026-12-20 | **Spec**: [spec.md](./spec.md)

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Build the first phone-shop backend slice on the existing FastAPI service:
customer and admin roles, a public catalog of new phones as models and
sellable variants, an authenticated cart, transactional checkout with live
prices and stock safety, stub payment, own-order history, and admin
catalog plus order-status control. Research decisions are in
[research.md](./research.md). Persistence is in [data-model.md](./data-model.md).
HTTP contracts are in [contracts/shop-api.md](./contracts/shop-api.md).

## Technical Context

**Language/Version**: Python `>=3.14`

**Primary Dependencies**: FastAPI, Pydantic, pydantic-settings, SQLAlchemy
asyncio, psycopg, Alembic, PyJWT, pwdlib argon2, httpx, uv

**Storage**: PostgreSQL 18 via Docker Compose; schema changes through Alembic

**Testing**: pytest, pytest-asyncio, httpx AsyncClient against Postgres

**Target Platform**: Linux or macOS server process, local Docker for Postgres

**Project Type**: web-service backend API

**Performance Goals**: Catalog browse and cart review complete without a
stricter latency budget than the spec success criteria; last-unit checkout
must not oversell

**Constraints**: `api → services → models`; money as `Numeric(12, 2)`;
`CHECK (stock >= 0)`; checkout in one transaction; `Idempotency-Key` on
order create and stub pay; cart and customer orders scoped to JWT user;
`503 database_unavailable` on DB outage; pool wait timeout

**Scale/Scope**: Single-shop first release: new phones only, no guest cart,
no accessories, stub payment, one currency `RUB`, authenticated users,
admin API only

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Gate | Status |
|-----------|------|--------|
| I. Layered Request Flow | New routes call services; services own SQL | Pass |
| II. Variant as the Unit of Sale | Cart, order, stock use `ProductVariant` | Pass |
| III. Transactional Commerce | Checkout locks stock, writes order, clears cart once | Pass |
| IV. Ownership and Authorization | Cart/orders from JWT; admin role on admin routes | Pass |
| V. Money, Snapshots, Historical Integrity | `Numeric` prices; order line snapshots | Pass |
| VI. Idempotency and Concurrent Safety | Idempotency records; cart and stock locks | Pass |
| VII. Explicit Errors and Observability | Existing error envelope; add 503 and pool timeout | Pass |
| VIII. Simplicity and Deferred Scope | Used phones, guest carts, acquiring, accessories deferred | Pass |

No constitution violations. Complexity Tracking is empty.

## Project Structure

### Documentation (this feature)

```text
specs/001-phone-shop-backend/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── shop-api.md
└── tasks.md
```

### Source Code (repository root)

```text
src/
├── api/v1/
│   ├── auth.py
│   ├── health.py
│   ├── catalog.py
│   ├── cart.py
│   ├── orders.py
│   ├── admin_catalog.py
│   ├── admin_orders.py
│   └── schemas/
├── auth/
├── db/
├── models/
│   ├── user.py
│   ├── catalog.py
│   ├── cart.py
│   ├── order.py
│   └── idempotency.py
├── services/
│   ├── user_service.py
│   ├── catalog_service.py
│   ├── cart_service.py
│   ├── order_service.py
│   └── idempotency_service.py
├── utils/
│   ├── exceptions.py
│   └── exception_handlers.py
├── config.py
└── main.py

alembic/versions/
tests/
├── conftest.py
├── test_catalog.py
├── test_cart.py
├── test_orders.py
└── test_health.py
```

**Structure Decision**: Keep the single FastAPI project under `src/` with
the existing `api → services → models` split. Add shop routers, models,
services, Alembic revisions, and pytest coverage. Do not add a frontend.

## Complexity Tracking

None.

## Post-Design Constitution Re-check

Design artifacts keep variant-level stock, snapshot order lines, JWT-scoped
carts, unique idempotency keys, archive-instead-of-delete, and explicit
`503` handling. Gates remain Pass. No new violations.
