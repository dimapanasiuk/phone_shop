# Tasks: Phone Shop Backend

**Input**: Design documents from `/specs/001-phone-shop-backend/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Included because the constitution requires automated coverage for checkout, stock, cart ownership, and idempotency.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Single project: `src/`, `tests/` at repository root

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Add the test runner and empty shop module files on the existing service

- [X] T001 Add `pytest` and `pytest-asyncio` to the `dev` dependency group in `pyproject.toml` and sync with `uv`
- [X] T002 Create `tests/conftest.py` with an async HTTP client fixture and Postgres session fixture
- [X] T003 [P] Create empty router modules `src/api/v1/catalog.py`, `src/api/v1/cart.py`, `src/api/v1/orders.py`, `src/api/v1/admin_catalog.py`, and `src/api/v1/admin_orders.py`
- [X] T004 [P] Create empty service modules `src/services/catalog_service.py`, `src/services/cart_service.py`, `src/services/order_service.py`, and `src/services/idempotency_service.py`
- [X] T005 [P] Create model modules `src/models/catalog.py`, `src/models/cart.py`, `src/models/order.py`, and `src/models/idempotency.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Roles, catalog schema, error mapping, and routing that every story needs

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T006 Extend `src/models/user.py` with `data-model.md` fields `User.id`, `User.email`, `User.hashed_password`, `User.full_name`, `User.is_active`, `User.role`, `User.created_at`, and `User.updated_at`
- [X] T007 Create Alembic revision in `alembic/versions/` that adds `users.role` with default `customer`
- [X] T008 Keep public registration in `src/services/user_service.py` creating `User.role` as `customer`
- [X] T009 Include `User.role` in `src/api/v1/schemas/user.py` and `GET /api/v1/auth/me`
- [X] T010 Add admin-role dependency in `src/auth/dependencies.py` that returns `403` for non-admin users
- [X] T011 Implement `Brand` in `src/models/catalog.py` using `data-model.md` fields `Brand.id`, `Brand.name`, `Brand.created_at`, and `Brand.updated_at`
- [X] T012 Implement `Product` in `src/models/catalog.py` using `data-model.md` fields `Product.id`, `Product.brand_id`, `Product.name`, `Product.description`, `Product.status`, `Product.specs`, `Product.created_at`, and `Product.updated_at`
- [X] T013 Implement `ProductVariant` in `src/models/catalog.py` using `data-model.md` fields `ProductVariant.id`, `ProductVariant.product_id`, `ProductVariant.sku`, `ProductVariant.storage_gb`, `ProductVariant.color`, `ProductVariant.price`, `ProductVariant.currency`, `ProductVariant.stock`, `ProductVariant.status`, `ProductVariant.specs`, `ProductVariant.created_at`, and `ProductVariant.updated_at`
- [X] T014 Create Alembic revision in `alembic/versions/` for `brands`, `products`, and `product_variants`, including unique `Brand.name`, unique `ProductVariant.sku`, and `CHECK (stock >= 0)` on `ProductVariant.stock`
- [X] T015 Implement `Cart` in `src/models/cart.py` using `data-model.md` fields `Cart.id`, `Cart.user_id`, `Cart.created_at`, and `Cart.updated_at`
- [X] T016 Implement `CartItem` in `src/models/cart.py` using `data-model.md` fields `CartItem.id`, `CartItem.cart_id`, `CartItem.variant_id`, `CartItem.quantity`, `CartItem.created_at`, and `CartItem.updated_at`
- [X] T017 Implement `Order` in `src/models/order.py` using `data-model.md` fields `Order.id`, `Order.user_id`, `Order.status`, `Order.currency`, `Order.total`, `Order.ship_recipient`, `Order.ship_phone`, `Order.ship_line1`, `Order.ship_line2`, `Order.ship_city`, `Order.ship_postal_code`, `Order.ship_country`, `Order.created_at`, and `Order.updated_at`
- [X] T018 Implement `OrderItem` in `src/models/order.py` using `data-model.md` fields `OrderItem.id`, `OrderItem.order_id`, `OrderItem.variant_id`, `OrderItem.product_name`, `OrderItem.sku`, `OrderItem.unit_price`, `OrderItem.quantity`, `OrderItem.currency`, and `OrderItem.line_total`
- [X] T019 Implement `IdempotencyRecord` in `src/models/idempotency.py` using `data-model.md` fields `IdempotencyRecord.id`, `IdempotencyRecord.user_id`, `IdempotencyRecord.key`, `IdempotencyRecord.method`, `IdempotencyRecord.path`, `IdempotencyRecord.body_hash`, `IdempotencyRecord.response_code`, `IdempotencyRecord.response_body`, and `IdempotencyRecord.created_at`
- [X] T020 Create Alembic revision in `alembic/versions/` for `carts`, `cart_items`, `orders`, `order_items`, and `idempotency_records`, including unique `Cart.user_id`, unique `(CartItem.cart_id, CartItem.variant_id)`, and unique `(IdempotencyRecord.user_id, IdempotencyRecord.key)`
- [X] T021 Add `database_unavailable` mapping for connection failures, pool timeouts, and `OperationalError` in `src/utils/exceptions.py` and `src/utils/exception_handlers.py`
- [X] T022 Add pool wait timeout in `src/config.py` and `src/db/session.py`
- [X] T023 Register shop routers from `src/api/v1/catalog.py`, `src/api/v1/cart.py`, `src/api/v1/orders.py`, `src/api/v1/admin_catalog.py`, and `src/api/v1/admin_orders.py` in `src/api/v1/__init__.py`

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Browse the published catalog (Priority: P1) 🎯 MVP

**Goal**: A visitor can list and open on-sale phones with filters, sort, and pagination

**Independent Test**: Publish one model with two configurations, leave another model as a draft, then confirm a visitor sees only the published model, both configurations, live prices, and working filters

### Tests for User Story 1

- [X] T024 [P] [US1] Add public catalog tests for draft hiding, filters, sort, pagination, and product card in `tests/test_catalog.py`

### Implementation for User Story 1

- [X] T025 [US1] Implement public catalog read methods in `src/services/catalog_service.py` that return only `Product.status=on_sale` and `ProductVariant.status=on_sale`
- [X] T026 [US1] Add public catalog schemas in `src/api/v1/schemas/catalog.py` for list filters, pagination, live `ProductVariant.price`, `ProductVariant.currency`, `ProductVariant.storage_gb`, `ProductVariant.color`, and availability from `ProductVariant.stock`
- [X] T027 [US1] Implement `GET /api/v1/catalog/products` and `GET /api/v1/catalog/products/{product_id}` in `src/api/v1/catalog.py`

**Checkpoint**: User Story 1 is independently testable with seeded or admin-created published data

---

## Phase 4: User Story 2 - Manage catalog and stock as an admin (Priority: P1)

**Goal**: An admin can create, publish, unpublish, price, and stock phone models and variants

**Independent Test**: As an admin, create a brand, a draft model, two configurations with prices and stock, publish the model, then unpublish one configuration and confirm a visitor no longer sees it while the admin still does

### Tests for User Story 2

- [X] T028 [P] [US2] Add admin catalog tests for create, publish, unpublish, customer `403`, and live price/stock updates in `tests/test_catalog.py`

### Implementation for User Story 2

- [X] T029 [US2] Implement admin catalog write methods in `src/services/catalog_service.py` for brands, products, variants, publication, `ProductVariant.price`, and `ProductVariant.stock`, refusing hard delete of referenced rows
- [X] T030 [US2] Add admin catalog request/response schemas in `src/api/v1/schemas/admin_catalog.py`
- [X] T031 [US2] Implement admin brand, product, variant, publish, and unpublish routes in `src/api/v1/admin_catalog.py` using the admin dependency from `src/auth/dependencies.py`

**Checkpoint**: User Stories 1 and 2 both work; public catalog can be populated through the admin API

---

## Phase 5: User Story 3 - Keep a personal cart (Priority: P1)

**Goal**: A signed-in customer can manage one personal cart with live prices and unavailable off-sale lines

**Independent Test**: Sign in as a customer, add the same configuration twice, change quantity, open the cart after a price change, and confirm quantity, live price, and ownership

### Tests for User Story 3

- [X] T032 [P] [US3] Add cart tests for guest `401`, duplicate-variant merge, live price, off-sale unavailable lines, concurrent quantity updates, and foreign-cart isolation in `tests/test_cart.py`

### Implementation for User Story 3

- [X] T033 [US3] Implement cart ownership, locking, atomic quantity updates, and live price reads in `src/services/cart_service.py` using `Cart.user_id` from the JWT user and unique `(CartItem.cart_id, CartItem.variant_id)`
- [X] T034 [US3] Add cart schemas in `src/api/v1/schemas/cart.py` including `CartItem.quantity` and live availability
- [X] T035 [US3] Implement `GET /api/v1/cart`, `POST /api/v1/cart/items`, `PATCH /api/v1/cart/items/{variant_id}`, and `DELETE /api/v1/cart/items/{variant_id}` in `src/api/v1/cart.py`

**Checkpoint**: Signed-in cart works without checkout

---

## Phase 6: User Story 4 - Place an order from the cart (Priority: P1)

**Goal**: Checkout creates one snapshot order, decrements stock safely, and replays idempotent retries

**Independent Test**: Put one in-stock configuration in a cart, check out with a shipping address, then confirm one order exists, stock dropped by the purchased quantity, the cart is empty, and a repeat of the same checkout request returns the same order

### Tests for User Story 4

- [X] T036 [P] [US4] Add checkout tests for success, empty cart, off-sale line, insufficient stock, expected-total mismatch, last-unit race, idempotent replay, and key/body conflict in `tests/test_orders.py`

### Implementation for User Story 4

- [X] T037 [US4] Implement idempotency lookup, body hash, replay, and conflict handling in `src/services/idempotency_service.py` using `IdempotencyRecord.user_id`, `IdempotencyRecord.key`, `IdempotencyRecord.body_hash`, `IdempotencyRecord.response_code`, and `IdempotencyRecord.response_body`
- [X] T038 [US4] Implement transactional checkout in `src/services/order_service.py`: lock variants by `ProductVariant.id`, check `ProductVariant.status` and `ProductVariant.stock`, re-read `ProductVariant.price`, copy snapshots into `OrderItem.product_name`, `OrderItem.sku`, `OrderItem.unit_price`, `OrderItem.quantity`, and `OrderItem.currency`, copy `Order.ship_recipient`, `Order.ship_phone`, `Order.ship_line1`, `Order.ship_line2`, `Order.ship_city`, `Order.ship_postal_code`, and `Order.ship_country`, set `Order.status=pending`, decrement stock, and clear the cart in one commit
- [X] T039 [US4] Add checkout and order schemas in `src/api/v1/schemas/order.py`, including optional expected total and required shipping address fields
- [X] T040 [US4] Implement `POST /api/v1/orders` in `src/api/v1/orders.py` requiring `Idempotency-Key`

**Checkpoint**: A signed-in customer can buy from the cart without overselling

---

## Phase 7: User Story 5 - Review own orders and advance fulfillment (Priority: P2)

**Goal**: Customers see only their orders; stub payment, cancel, and admin status changes follow the allowed transitions

**Independent Test**: Place one order as a customer, confirm the customer can open it and cannot open another customer's order, then as an admin mark it paid and confirm the status changed

### Tests for User Story 5

- [X] T041 [P] [US5] Add order-history, ownership `404`, stub payment, cancel stock return, illegal transition, and admin status tests in `tests/test_orders.py`

### Implementation for User Story 5

- [X] T042 [US5] Implement customer order list/detail, stub payment, and cancel-with-stock-return in `src/services/order_service.py` using `Order.user_id`, `Order.status`, and snapshot `OrderItem` fields
- [X] T043 [US5] Implement admin order list/detail and allowed `Order.status` transitions in `src/services/order_service.py`
- [X] T044 [US5] Implement `GET /api/v1/orders`, `GET /api/v1/orders/{order_id}`, `POST /api/v1/orders/{order_id}/pay`, and `POST /api/v1/orders/{order_id}/cancel` in `src/api/v1/orders.py`
- [X] T045 [US5] Implement `GET /api/v1/admin/orders`, `GET /api/v1/admin/orders/{order_id}`, and `POST /api/v1/admin/orders/{order_id}/status` in `src/api/v1/admin_orders.py`

**Checkpoint**: Order history and fulfillment status work after checkout

---

## Phase 8: User Story 6 - Distinguish outages from ordinary mistakes (Priority: P2)

**Goal**: DB outages return a distinct temporary failure, readiness fails, and checkout retries stay idempotent

**Independent Test**: With the data store stopped, confirm readiness fails and a catalog or checkout request returns a temporary failure without internal connection details. Restore the data store and confirm readiness succeeds

### Tests for User Story 6

- [X] T046 [P] [US6] Add readiness and `database_unavailable` tests in `tests/test_health.py`

### Implementation for User Story 6

- [X] T047 [US6] Confirm `/health` stays process liveness and `/health/ready` still runs `SELECT 1` in `src/api/v1/health.py`
- [X] T048 [US6] Confirm catalog, cart, and checkout paths surface `503 database_unavailable` through `src/utils/exception_handlers.py` without DSN, SQL, or driver text
- [X] T049 [US6] Confirm a retried `POST /api/v1/orders` after recovery uses the same `IdempotencyRecord.key` path in `src/services/order_service.py`

**Checkpoint**: Outage behavior is distinguishable from ordinary shop errors

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Docs, quality gates, and quickstart validation

- [X] T050 [P] Update `README.md` with catalog, cart, order, and admin route summary
- [X] T051 Run `make lint` and `make typecheck`
- [X] T052 Run `PYTHONPATH=src uv run pytest`
- [X] T053 Run the manual scenarios in `specs/001-phone-shop-backend/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup; blocks all user stories
- **User Story 1 (Phase 3)**: Depends on Foundational; public reads need catalog tables
- **User Story 2 (Phase 4)**: Depends on Foundational; independently testable admin writes; makes US1 easier to seed through the API
- **User Story 3 (Phase 5)**: Depends on Foundational and published variants from US1/US2
- **User Story 4 (Phase 6)**: Depends on US3 cart and catalog stock
- **User Story 5 (Phase 7)**: Depends on US4 orders
- **User Story 6 (Phase 8)**: Depends on Foundational error mapping; full checkout retry check depends on US4
- **Polish (Phase 9)**: Depends on all desired stories

### User Story Dependencies

- **US1**: After Phase 2; can use fixture-published catalog rows
- **US2**: After Phase 2; no dependency on US1 for admin writes
- **US3**: After Phase 2; needs at least one on-sale variant
- **US4**: After US3
- **US5**: After US4
- **US6**: After Phase 2 for health; after US4 for idempotent checkout retry

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Models before services
- Services before endpoints
- Story complete before moving to the next dependent story

### Parallel Opportunities

- T003, T004, and T005 can run in parallel after T001
- T011, T012, and T013 share `src/models/catalog.py` and should stay sequential
- T024, T028, T032, T036, T041, and T046 can be drafted in parallel after fixtures exist, but failing-test runs still follow story order
- US1 and US2 can proceed in parallel after Phase 2 if catalog models are done

---

## Parallel Example: User Story 1

```bash
# After Phase 2, start the failing public catalog tests:
Task: "Add public catalog tests for draft hiding, filters, sort, pagination, and product card in tests/test_catalog.py"

# Then implement read path:
Task: "Implement public catalog read methods in src/services/catalog_service.py"
Task: "Add public catalog schemas in src/api/v1/schemas/catalog.py"
Task: "Implement GET /api/v1/catalog/products and GET /api/v1/catalog/products/{product_id} in src/api/v1/catalog.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. Stop and validate public catalog independently
5. Continue with admin catalog so the MVP can be populated without SQL fixtures

### Incremental Delivery

1. Setup + Foundational → schema, roles, error mapping
2. US1 → public catalog MVP
3. US2 → admin can publish stock
4. US3 → signed-in cart
5. US4 → safe checkout
6. US5 → orders, stub payment, fulfillment
7. US6 → outage behavior
8. Polish → lint, types, pytest, quickstart

### Parallel Team Strategy

1. Team completes Setup + Foundational together
2. Then:
   - Developer A: US1 public catalog
   - Developer B: US2 admin catalog
3. Cart, checkout, and orders stay sequential because they share stock and ownership rules

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Constrained fields are cited from `data-model.md` in the model and checkout tasks
- Do not start `/speckit-implement` from this kickoff
