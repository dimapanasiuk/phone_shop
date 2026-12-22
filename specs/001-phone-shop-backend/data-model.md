# Data Model: Phone Shop Backend

## User

Existing account row, extended with role.

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK, default generated |
| email | string(255) | required, unique, indexed |
| hashed_password | string(255) | required |
| full_name | string(255) | optional |
| is_active | boolean | required, default true |
| role | enum | required, `customer` \| `admin`, default `customer` |
| created_at | timestamptz | required, server default now |
| updated_at | timestamptz | required, server default now |

Rules:
- Public registration MUST create `role=customer`.
- Inactive users MUST NOT use cart, checkout, or order history.

## Brand

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| name | string(120) | required, unique |
| created_at | timestamptz | required |
| updated_at | timestamptz | required |

## Product

Phone model. Not the sellable unit.

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| brand_id | UUID | required, FK → Brand.id, restrict delete |
| name | string(200) | required |
| description | text | optional |
| status | enum | required, `draft` \| `on_sale` \| `off_sale` |
| specs | JSON | optional shared characteristics |
| created_at | timestamptz | required |
| updated_at | timestamptz | required |

Rules:
- Public catalog shows a product only when `status=on_sale`.
- Hard delete is refused while any variant is referenced by a cart or order.

## ProductVariant

Sellable configuration.

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| product_id | UUID | required, FK → Product.id, restrict delete |
| sku | string(64) | required, unique |
| storage_gb | integer | required, `> 0` |
| color | string(64) | required |
| price | numeric(12,2) | required, `>= 0` |
| currency | string(3) | required, default `RUB` |
| stock | integer | required, `>= 0`, DB check `stock >= 0` |
| status | enum | required, `draft` \| `on_sale` \| `off_sale` |
| specs | JSON | optional variant characteristics |
| created_at | timestamptz | required |
| updated_at | timestamptz | required |

Rules:
- Cart, order, and stock operations MUST reference `ProductVariant.id`.
- Public catalog shows a variant only when both product and variant are
  `on_sale`.
- Admin remove sets `status=off_sale`.

## Cart

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| user_id | UUID | required, unique, FK → User.id |
| created_at | timestamptz | required |
| updated_at | timestamptz | required |

Rules:
- At most one cart per signed-in user.
- Cart lookup MUST use the JWT user id, never a client-supplied owner id.

## CartItem

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| cart_id | UUID | required, FK → Cart.id, cascade delete |
| variant_id | UUID | required, FK → ProductVariant.id, restrict delete |
| quantity | integer | required, `> 0` |
| created_at | timestamptz | required |
| updated_at | timestamptz | required |

Rules:
- Unique `(cart_id, variant_id)`.
- Price is not stored; cart reads live `ProductVariant.price`.
- If the variant or product is not `on_sale`, the line is unavailable.

## Order

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| user_id | UUID | required, FK → User.id, restrict delete |
| status | enum | required, `pending` \| `paid` \| `shipped` \| `delivered` \| `cancelled` |
| currency | string(3) | required |
| total | numeric(12,2) | required, `>= 0` |
| ship_recipient | string(200) | required |
| ship_phone | string(32) | required |
| ship_line1 | string(200) | required |
| ship_line2 | string(200) | optional |
| ship_city | string(120) | required |
| ship_postal_code | string(32) | required |
| ship_country | string(2) | required |
| created_at | timestamptz | required |
| updated_at | timestamptz | required |

Allowed status transitions:
- `pending` → `paid` \| `cancelled`
- `paid` → `shipped` \| `cancelled`
- `shipped` → `delivered`
- `delivered` and `cancelled` are terminal in this release

## OrderItem

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| order_id | UUID | required, FK → Order.id, cascade delete |
| variant_id | UUID | required, FK → ProductVariant.id, restrict delete |
| product_name | string(200) | required snapshot |
| sku | string(64) | required snapshot |
| unit_price | numeric(12,2) | required snapshot, `>= 0` |
| quantity | integer | required snapshot, `> 0` |
| currency | string(3) | required snapshot |
| line_total | numeric(12,2) | required, `>= 0` |

Rules:
- Later catalog edits MUST NOT rewrite snapshot fields.

## IdempotencyRecord

| Field | Type | Constraints |
|-------|------|-------------|
| id | UUID | PK |
| user_id | UUID | required, FK → User.id |
| key | string(128) | required |
| method | string(16) | required |
| path | string(200) | required |
| body_hash | string(64) | required |
| response_code | integer | required |
| response_body | JSON | required |
| created_at | timestamptz | required |

Rules:
- Unique `(user_id, key)`.
- Same key and same body hash replay `response_code` and `response_body`.
- Same key and different body hash return conflict.

## Relationships

- Brand 1—* Product
- Product 1—* ProductVariant
- User 1—1 Cart
- Cart 1—* CartItem *—1 ProductVariant
- User 1—* Order 1—* OrderItem *—1 ProductVariant
- User 1—* IdempotencyRecord
