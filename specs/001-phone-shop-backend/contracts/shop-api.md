# Shop API Contract

Base path: `/api/v1`

Error envelope for application errors:

```json
{ "error": { "code": "not_found", "message": "Resource not found" } }
```

Common codes: `validation_error` 422, `unauthorized` 401, `forbidden` 403,
`not_found` 404, `conflict` 409, `database_unavailable` 503,
`internal_error` 500.

Auth: existing `POST /auth/register`, `POST /auth/login`, `GET /auth/me`.
Registration creates a customer. `GET /auth/me` includes `role`.

## Public catalog

### `GET /catalog/products`

Auth: none.

Query: `brand_id`, `min_price`, `max_price`, `storage_gb`, `in_stock`,
`sort` (`price_asc` \| `price_desc` \| `name_asc`), `page`, `page_size`.

Returns only `on_sale` products that have at least one `on_sale` variant.
Each item includes brand, name, and on-sale variants with live price,
currency, storage, color, and availability.

### `GET /catalog/products/{product_id}`

Auth: none.

`404` if the product is missing or not `on_sale`. Variants listed are only
`on_sale`.

## Admin catalog

All routes require admin. Customers receive `403`.

- `POST /admin/brands`
- `GET /admin/brands`
- `POST /admin/products`
- `GET /admin/products` includes draft and off-sale
- `GET /admin/products/{product_id}`
- `PATCH /admin/products/{product_id}` may change publication, text, specs
- `POST /admin/products/{product_id}/variants`
- `PATCH /admin/variants/{variant_id}` may change price, stock, publication
- `POST /admin/products/{product_id}/unpublish` sets product `off_sale`
- `POST /admin/variants/{variant_id}/unpublish` sets variant `off_sale`

Hard delete of a referenced product or variant is not offered.

## Cart

Auth: customer or admin acting as themselves. Guest: `401`.

The server always uses the current user's cart. No cart id in the path.

- `GET /cart` returns lines with live price, stock, and `available`
- `POST /cart/items` body: `variant_id`, `quantity`. If the variant is
  already present, quantity increases.
- `PATCH /cart/items/{variant_id}` body: `quantity`
- `DELETE /cart/items/{variant_id}`

A missing line returns `404`. Another user's cart is never addressable.

## Checkout and orders

### `POST /orders`

Auth: signed-in user. Header `Idempotency-Key` required.

Body:

```json
{
  "expected_total": "79990.00",
  "shipping_address": {
    "recipient": "Ivan Petrov",
    "phone": "+79001234567",
    "line1": "Tverskaya 1",
    "line2": null,
    "city": "Moscow",
    "postal_code": "125009",
    "country": "RU"
  }
}
```

`expected_total` is optional. Success `201` with the created order.
Empty cart, unavailable line, or insufficient stock: `409`.
Expected-total mismatch: `409` with code `price_changed` and the new total.
Replay of the same key and body: original status and body.
Same key, different body: `409`.

### `GET /orders`

Auth: signed-in user. Returns only that user's orders.

### `GET /orders/{order_id}`

Auth: owner. Missing or foreign order: `404`.

### `POST /orders/{order_id}/pay`

Auth: owner. Header `Idempotency-Key` required. Stub payment.
`pending` → `paid`. Other statuses: `409`.

### `POST /orders/{order_id}/cancel`

Auth: owner may cancel own `pending` order. Admin may cancel `pending` or
`paid`. Success returns stock. `shipped` or `delivered`: `409`.

## Admin orders

- `GET /admin/orders`
- `GET /admin/orders/{order_id}`
- `POST /admin/orders/{order_id}/status` body: `{ "status": "shipped" }`
  applies only allowed transitions.

## Health

- `GET /health` process liveness
- `GET /health/ready` `200` when Postgres answers, otherwise `503`
