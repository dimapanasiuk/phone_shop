<!--
Sync Impact Report
- Version change: unratified template → 1.0.0
- List of modified principles: placeholders replaced with:
  - I. Layered Request Flow
  - II. Variant as the Unit of Sale
  - III. Transactional Commerce
  - IV. Ownership and Authorization
  - V. Money, Snapshots, and Historical Integrity
  - VI. Idempotency and Concurrent Safety
  - VII. Explicit Errors and Observability
  - VIII. Simplicity and Deferred Scope
- Added sections: Technology and Domain Constraints; Development Workflow
- Removed sections: template placeholder sections SECTION_2_NAME and SECTION_3_NAME
- Follow-up TODOs: none
-->

# Phone Shop Constitution

## Core Principles

### I. Layered Request Flow
Every HTTP request MUST follow `api → services → models`. Routes MUST validate
input, call a service, and return a response; they MUST NOT execute SQL.
Business rules MUST live in services. Persistence MUST live in SQLAlchemy models
and Alembic migrations. Imports MUST remain rooted at `src`.

Rationale: The FastAPI boilerplate already defines this boundary. Mixing HTTP,
SQL, and commerce rules in one place makes race conditions and authorization
bugs harder to see and test.

### II. Variant as the Unit of Sale
A phone model MUST be a `Product`. The sellable, cartable, and stock-tracked
item MUST be a `ProductVariant` (SKU, storage, color, price, stock). Cart,
order, and stock operations MUST reference the variant, never the parent model.
Catalog hard-delete of a product or variant that carts or orders can still
reference MUST NOT happen; unpublish or archive instead.

Rationale: Memory and color are different goods with different prices. Physical
deletion breaks referential integrity for carts and order history.

### III. Transactional Commerce
Checkout MUST run as one database transaction: lock stock rows in a stable
order, verify the variant is still sellable, check `stock >= quantity`,
decrement stock, persist the order and line snapshots, and clear the cart.
Partial checkout MUST NOT remain after a failure. Database constraints MUST
include `CHECK (stock >= 0)`. Stock MUST be taken at order creation, not when
an item is added to a cart. A service that owns a multi-step write MUST control
the transaction; a nested `commit` inside a helper MUST NOT split that write.

Rationale: Two buyers of the last phone, or a crash mid-checkout, MUST NOT
leave negative stock or a half-created order.

### IV. Ownership and Authorization
Authenticated cart and order APIs MUST resolve the resource from the current
user in the JWT, not from a client-supplied owner or cart id. A missing
resource and another user's resource MUST both return `404` with no ownership
leak. Public catalog MUST expose only published items. Admin catalog, stock,
and order-status operations MUST require an admin role. Buyer and admin
capabilities MUST be distinct.

Rationale: Identifiers in a URL are attacker-controlled. The boilerplate already
authenticates the caller; shop endpoints MUST use that identity as the only
source of ownership.

### V. Money, Snapshots, and Historical Integrity
Money MUST be stored as `Numeric` or integer minor units, never `float`.
Currency MUST be explicit even when only one currency is supported. Cart
display MUST re-read the live variant price. Order lines MUST snapshot name,
SKU, unit price, and quantity at purchase time. Later catalog edits MUST NOT
change an existing order. If checkout receives an expected total that does not
match live prices, the API MUST reject the order with `409` and the new total.

Rationale: Catalog prices are live; order prices are historical. A user MUST
NOT silently pay a stale cart total, and a renamed phone MUST NOT rewrite
history.

### VI. Idempotency and Concurrent Safety
`POST` checkout, and later payment, MUST accept `Idempotency-Key`. The server
MUST persist `(user_id, key)` uniquely with the method and body hash. The same
key and body MUST replay the original response. The same key with a different
body MUST return `409`. Cart mutations for one user MUST be serialized, and
cart quantity MUST change atomically in the database. Adding the same variant
twice MUST increase quantity on the unique `(cart_id, variant_id)` row.
Concurrent stock updates MUST use row locks or an atomic
`UPDATE ... WHERE stock >= :qty`.

Rationale: Double submit, two tabs, and retries after timeout are normal
client behavior. Without idempotency and locking they create duplicate orders
and lost cart updates.

### VII. Explicit Errors and Observability
Application errors MUST keep the JSON shape `{ "error": { "code", "message" } }`.
Database connection failures, pool timeouts, and `OperationalError` MUST return
`503` with a stable code such as `database_unavailable`. Connection strings,
SQL, and driver text MUST NOT appear in client responses; they MUST appear in
logs. `/health/ready` MUST verify Postgres with `SELECT 1`. The connection pool
MUST have a wait timeout so a request cannot hang forever.

Rationale: Clients MUST distinguish a bug from a temporary outage. Safe retry
of checkout depends on both `503` and `Idempotency-Key`.

### VIII. Simplicity and Deferred Scope
The first delivery MUST stay a backend API on the existing boilerplate.
Used-device inventory, guest carts, real acquiring, accessories, photos,
multi-warehouse stock, marketplace sellers, promo engines, search clusters,
reviews, returns, and carrier integration MUST stay out of the first slice
unless a later ratified spec adds them. Schema choices MUST still leave room
for those later features: order as its own entity, price snapshots, and
variant as the unit of sale.

Rationale: The agreed first slice is roles, catalog, authenticated cart,
checkout with stock safety, and order status. Extra commerce machinery can
wait if the core model is not painted into a corner.

## Technology and Domain Constraints

- Runtime: Python `>=3.14`, FastAPI, Pydantic, pydantic-settings, SQLAlchemy
  asyncio, psycopg, Alembic, PyJWT, pwdlib argon2, uv.
- Data store: PostgreSQL. Schema changes MUST go through Alembic.
- API version prefix: `/api/v1`. New shop resources MUST follow that prefix.
- Auth: JWT access tokens as already implemented; shop features MUST reuse
  the existing current-user dependency.
- Roles: at least `customer` and `admin`.
- Catalog filters that the storefront needs (brand, price, storage,
  availability) MUST be queryable columns, not JSON-only fields.
- Filterable specs MAY be columns; remaining specs MAY be JSON.
- Public catalog listing MUST support filter, sort, and pagination.
- Order statuses MUST be an explicit set such as `pending`, `paid`,
  `shipped`, `delivered`, `cancelled`, with allowed transitions only.
- Shipping address MUST be copied onto the order at checkout.
- Local commands that import from `src` MUST set `PYTHONPATH=src`.
- Lint and types: Ruff and ty, as configured in `pyproject.toml`.

## Development Workflow

- Feature work MUST follow Spec Kit artifacts for the active feature:
  `spec.md`, then `plan.md`, then `tasks.md`, then implementation.
- Implementation MUST NOT start from chat notes alone when a Spec Kit
  feature is active.
- Each completed change MUST keep `make lint` and `make typecheck` passing.
- New tables and constraints MUST ship with an Alembic revision.
- Checkout, stock, cart ownership, and idempotency behavior MUST be covered
  by automated tests before the feature is treated as done.
- Complexity beyond the current spec MUST be justified against Principle VIII.

## Governance

This constitution supersedes informal chat notes and boilerplate defaults
when they conflict. `DISCUSSION.md` is historical context, not a substitute
for `spec.md`.

Amendments MUST update this file, bump `CONSTITUTION_VERSION`, and set
`LAST_AMENDED_DATE`. Versioning follows semantic versioning: MAJOR for
incompatible principle removals or redefinitions, MINOR for a new principle
or materially expanded guidance, PATCH for clarifications and wording.

Every Spec Kit plan and every implementation review MUST check compliance
with these principles. A plan that violates a MUST rule MUST record the
violation and get an explicit constitution amendment before implementation.

**Version**: 1.0.0 | **Ratified**: 2026-12-20 | **Last Amended**: 2026-12-20
