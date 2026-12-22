# Research: Phone Shop Backend

## 1. Application stack

- **Decision**: Keep the existing FastAPI boilerplate: Python `>=3.14`,
  FastAPI, Pydantic, SQLAlchemy asyncio, psycopg, Alembic, PyJWT, uv,
  Postgres 18 in Docker, layers `api → services → models`.
- **Rationale**: The repo is already this service. The feature adds shop
  domain resources on the same layers.
- **Alternatives considered**: A new service layout or sync SQLAlchemy.
  Rejected because it would discard the working auth and error envelope.

## 2. Testing stack

- **Decision**: Add `pytest`, `pytest-asyncio`, and use the existing
  `httpx` dependency for API tests against Postgres.
- **Rationale**: The constitution requires automated coverage for checkout,
  stock, cart ownership, and idempotency. The project currently has no
  test runner.
- **Alternatives considered**: Manual `/docs` checks only. Rejected because
  last-unit races and idempotent replay cannot be proven by hand.

## 3. Money representation

- **Decision**: Store money as `Numeric(12, 2)` and currency as a 3-letter
  code. First-release default currency is `RUB`.
- **Rationale**: Spec forbids float and requires an explicit currency.
  Two decimal places match ruble prices in this shop.
- **Alternatives considered**: Integer minor units. Acceptable, but
  `Numeric` is already the constitution's first option and is easier to
  inspect in Postgres.

## 4. Publication and deletion

- **Decision**: Use a publication status of `draft`, `on_sale`, or
  `off_sale` on products and variants. Admin remove means `off_sale`.
  Hard delete is refused while a cart or order still references the row.
- **Rationale**: Spec FR-004 and FR-009 require draft hiding and no
  physical delete of referenced catalog rows.
- **Alternatives considered**: Boolean `is_active` only. Rejected because
  draft and off-sale are different admin states.

## 5. Stock concurrency

- **Decision**: Checkout opens one transaction, locks variant rows with
  `SELECT ... FOR UPDATE` ordered by `variant_id`, checks publication and
  `stock >= quantity`, decrements stock, writes the order, clears the
  cart, then commits. Add `CHECK (stock >= 0)`.
- **Rationale**: Postgres default isolation is `READ COMMITTED`. Unlocked
  reads can oversell the last unit.
- **Alternatives considered**: Optimistic version columns only. Useful
  later, but row locks plus the check constraint are the constitution
  baseline.

## 6. Cart concurrency

- **Decision**: One cart per user (`carts.user_id` unique). One line per
  variant (`cart_id`, `variant_id` unique). Mutate a cart only after
  locking that cart row. Change quantity with an atomic SQL update.
- **Rationale**: Two tabs of the same customer must not lose updates or
  insert duplicate lines.
- **Alternatives considered**: Read quantity in Python, then write.
  Rejected because that is the lost-update bug from `DISCUSSION.md`.

## 7. Checkout idempotency

- **Decision**: Require header `Idempotency-Key` on `POST /api/v1/orders`
  and on stub payment. Persist `(user_id, key)` uniquely with method,
  body hash, and stored response. Same key and body replays the original
  response. Same key and different body returns `409`.
- **Rationale**: Spec FR-021 and FR-024. Payment is a second mutating
  call and must not double-apply either.
- **Alternatives considered**: Deduplicate only by cart emptiness.
  Rejected because a retry after a lost response must return the original
  order, not a cart error.

## 8. Expected total mismatch

- **Decision**: Checkout body MAY include `expected_total`. If present and
  different from the live total, return `409` with the new total and
  create no order.
- **Rationale**: Spec FR-018. Optional expected total keeps simple clients
  working while protecting clients that showed a previous price.
- **Alternatives considered**: Always require expected total. Rejected as
  extra friction for the first API slice.

## 9. Authorization model

- **Decision**: Add `users.role` with values `customer` and `admin`.
  Public registration always creates `customer`. An operator creates the
  first admin outside public registration. Cart and customer order routes
  resolve resources from the JWT user. Admin routes require `admin`.
  Foreign or missing cart/order both return `404`.
- **Rationale**: Constitution Principle IV and spec FR-001, FR-008,
  FR-011, FR-031.
- **Alternatives considered**: Separate admin table. Rejected as extra
  identity machinery for two roles.

## 10. Database unavailability

- **Decision**: Map connection failures, pool timeouts, and
  `OperationalError` to `503` / `database_unavailable`. Keep `/health` as
  process liveness. Keep `/health/ready` as `SELECT 1`. Set a pool wait
  timeout so requests cannot hang forever. Do not return DSN, SQL, or
  driver text.
- **Rationale**: Spec FR-028 to FR-030 and constitution Principle VII.
  `/health/ready` already exists; pool timeout does not.
- **Alternatives considered**: Keep the current generic `500`. Rejected
  because clients cannot tell an outage from a bug.

## 11. Transaction ownership

- **Decision**: Multi-step writes own the commit in the service that
  starts the use case. Helper methods used by checkout MUST NOT commit.
  Existing `UserService.create` may keep its own commit because it is a
  single-step write.
- **Rationale**: Constitution Principle III. Nested commits would split
  checkout.
- **Alternatives considered**: Autocommit per repository call. Rejected
  because stock decrement and order insert must succeed or fail together.

## 12. Deferred items confirmed out of this plan

- Used phones, guest carts, accessories, photos, real acquiring,
  unpaid-order auto-expiry, address book, refresh tokens.
- **Rationale**: Clarifications and spec assumptions.
- **Alternatives considered**: Include unpaid-order TTL now. Deferred
  because the spec keeps pending orders until explicit cancel.
