# Feature Specification: Phone Shop Backend

**Feature Branch**: `001-phone-shop-backend`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "Backend for a phone shop from DISCUSSION.md: catalog of new phones as models and sellable variants, customer and admin roles, authenticated cart, checkout with live prices and safe stock decrement, own-order history, admin catalog and order-status control, plus the seven system scenarios around races, deleted items, price changes, duplicate submits, last-item contention, foreign-cart access, and database unavailability."

## Clarifications

### Session 2026-12-20

- Q: В первой версии магазин продаёт только новые телефоны, или ещё и б/у аппараты? → A: Только новые телефоны. Б/у откладываем.
- Q: Корзина в первой версии доступна только после входа, или гость тоже может складывать товары до регистрации? → A: Корзина только после входа. Гость может смотреть каталог, но не класть товары.
- Q: Оплата в первой версии — это учебная заглушка, которая просто переводит заказ в «оплачен», или сразу нужна настоящая платёжная система? → A: Заглушка: отдельное действие «оплатить» переводит заказ из ожидания в оплачен.
- Q: В первой версии в каталоге только телефоны, или ещё и аксессуары вроде чехлов и зарядок? → A: Только телефоны. Аксессуары откладываем.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Browse the published catalog (Priority: P1)

A shopper, signed in or not, opens the store catalog and inspects a phone
model. They see only items currently on sale. Each model shows its brand and
description. Each configuration they can buy shows storage, color, current
price, currency, and whether it is in stock. They can narrow the list by
brand, price, storage, and availability, then sort and page through results.

**Why this priority**: Without a public catalog there is nothing to sell.
This story is independently useful even before cart and checkout exist.

**Independent Test**: Publish one model with two configurations, leave
another model as a draft, then confirm a visitor sees only the published
model, both configurations, live prices, and working filters.

**Acceptance Scenarios**:

1. **Given** a published model with two in-stock configurations and a draft
   model, **When** a visitor lists the catalog, **Then** only the published
   model and its configurations appear.
2. **Given** published configurations that differ by brand, price, storage,
   and stock, **When** the visitor filters by brand, price range, storage,
   and in-stock only, **Then** the list contains only matching configurations
   or models, with a stable page size and a way to request the next page.
3. **Given** a published model, **When** the visitor opens its card, **Then**
   they see model details and every on-sale configuration with current price
   and availability.
4. **Given** a configuration that was taken off sale, **When** a visitor
   opens the catalog or the model card, **Then** that configuration is not
   offered for purchase.

---

### User Story 2 - Manage catalog and stock as an admin (Priority: P1)

An admin signs in and maintains brands, phone models, sellable
configurations, publication state, prices, and stock. They can keep drafts
hidden from shoppers, put items on sale, and take items off sale. Taking an
item off sale replaces physical deletion whenever carts or past orders may
still refer to it.

**Why this priority**: The catalog in User Story 1 cannot exist without an
admin way to create and publish it. Stock must be editable before checkout
can be honest.

**Independent Test**: As an admin, create a brand, a draft model, two
configurations with prices and stock, publish the model, then unpublish one
configuration and confirm a visitor no longer sees it while the admin still
does.

**Acceptance Scenarios**:

1. **Given** an admin account, **When** the admin creates a brand, a model,
   and a configuration with SKU, storage, color, price, and stock, **Then**
   the records are stored and the admin can read them back.
2. **Given** a draft model, **When** a visitor lists the catalog, **Then**
   the draft is absent; **When** the admin lists catalog items, **Then** the
   draft is visible.
3. **Given** a published configuration, **When** the admin takes it off sale,
   **Then** shoppers no longer see it as purchasable and the record remains
   available to the admin.
4. **Given** a signed-in customer without admin rights, **When** they try to
   create or change catalog items or stock, **Then** the action is refused.
5. **Given** a configuration whose price or stock the admin changes, **When**
   a shopper later views that configuration, **Then** they see the new price
   and the new availability.

---

### User Story 3 - Keep a personal cart (Priority: P1)

A signed-in customer adds configurations to a personal cart, changes
quantities, and removes items. The cart always belongs to the current
customer. Opening the cart re-reads current prices and stock. If a
configuration was taken off sale, the cart still shows the line but marks it
unavailable, and that line cannot be purchased.

**Why this priority**: Checkout is defined as buying the current customer's
cart. The cart is also where concurrent edits, stale prices, and off-sale
items first appear.

**Independent Test**: Sign in as a customer, add the same configuration
twice, change quantity, open the cart after a price change, and confirm
quantity, live price, and ownership.

**Acceptance Scenarios**:

1. **Given** a signed-in customer with an empty cart, **When** they add a
   published in-stock configuration, **Then** the cart contains that
   configuration with the requested quantity and the current price.
2. **Given** a cart that already contains a configuration, **When** the
   customer adds the same configuration again, **Then** the cart still has
   one line for it and the quantity increases.
3. **Given** a cart with items, **When** the customer opens it after an
   admin changes a price, **Then** the cart shows the new live price, not a
   stored historical price.
4. **Given** a cart that contains a configuration later taken off sale,
   **When** the customer opens the cart, **Then** the line is marked
   unavailable and cannot be used to place an order.
5. **Given** two signed-in customers, **When** one customer tries to read or
   change the other customer's cart, **Then** the system answers as if that
   cart does not exist.
6. **Given** a visitor who is not signed in, **When** they try to use a
   cart, **Then** the action is refused until they sign in.

---

### User Story 4 - Place an order from the cart (Priority: P1)

A signed-in customer checks out their own cart. The shop confirms that every
line is still for sale, re-reads live prices, optionally compares them with
the total the customer expected, decrements stock only if enough remains,
saves the order with a copy of names, SKUs, prices, quantities, currency,
and shipping address, then empties the cart. A repeated submit of the same
checkout does not create a second order.

**Why this priority**: This is the business transaction. It is the only
place where money, stock, cart ownership, and duplicate submits meet.

**Independent Test**: Put one in-stock configuration in a cart, check out
with a shipping address, then confirm one order exists, stock dropped by the
purchased quantity, the cart is empty, and a repeat of the same checkout
request returns the same order.

**Acceptance Scenarios**:

1. **Given** a signed-in customer whose cart has only available in-stock
   lines, **When** they check out with a shipping address, **Then** one
   pending order is created, stock decreases by the ordered quantities, line
   names, SKUs, prices, and quantities are copied onto the order, the
   shipping address is copied onto the order, and the cart is empty.
2. **Given** a checkout request that includes an expected total, **When**
   live prices no longer match that total, **Then** no order is created,
   stock is unchanged, the cart is unchanged, and the customer is told the
   new total.
3. **Given** a cart line whose configuration is off sale or short of stock,
   **When** the customer checks out, **Then** no order is created and stock
   is unchanged.
4. **Given** a successful checkout, **When** the same customer repeats the
   same checkout with the same idempotency key and the same body, **Then**
   they receive the original order and stock is not decreased again.
5. **Given** an idempotency key already used for one checkout body, **When**
   the customer reuses that key with a different body, **Then** the request
   is refused and no second order is created.
6. **Given** two customers who both try to buy the last unit of the same
   configuration, **When** both checkouts run at the same time, **Then**
   exactly one order succeeds, stock ends at zero, and stock never becomes
   negative.
7. **Given** an empty cart, **When** the customer checks out, **Then** no
   order is created.

---

### User Story 5 - Review own orders and advance fulfillment (Priority: P2)

A customer lists only their own orders and opens one order to see copied
line details and status. An admin lists orders and moves an order forward
through the allowed statuses, or cancels a pending unpaid order and returns
its stock.

**Why this priority**: After checkout, buyers need history and the shop
needs a controlled way to mark payment and shipment. This can follow once
orders exist.

**Independent Test**: Place one order as a customer, confirm the customer
can open it and cannot open another customer's order, then as an admin mark
it paid and confirm the status changed.

**Acceptance Scenarios**:

1. **Given** a customer with past orders, **When** they list orders, **Then**
   they see only their own orders with status, totals, and copied lines.
2. **Given** an order that belongs to another customer, **When** a customer
   opens it by identifier, **Then** the system answers as if the order does
   not exist.
3. **Given** a pending order, **When** the customer confirms stub payment,
   **Then** the order becomes paid and a later catalog price change does not
   change the order total.
4. **Given** a paid order, **When** an admin marks it shipped and later
   delivered, **Then** the status moves only along the allowed path.
5. **Given** a pending unpaid order, **When** the customer or an admin
   cancels it, **Then** the order becomes cancelled and the reserved
   quantities return to stock.
6. **Given** a shipped or delivered order, **When** anyone tries to cancel
   it through this first release, **Then** the action is refused.
7. **Given** a customer without admin rights, **When** they try to change
   another customer's order status as an admin would, **Then** the action
   is refused.

---

### User Story 6 - Distinguish outages from ordinary mistakes (Priority: P2)

A client that cannot complete a request because the shop's data store is
temporarily unavailable receives a clear temporary-failure result, not a
generic crash. Health readiness reports that the shop cannot serve traffic
until the data store answers again. After a failed checkout caused by an
outage, the customer can retry with the same idempotency key.

**Why this priority**: Shoppers and operators must not treat a temporary
outage as a permanent error or blindly create a second order.

**Independent Test**: With the data store stopped, confirm readiness fails
and a catalog or checkout request returns a temporary failure without
internal connection details. Restore the data store and confirm readiness
succeeds.

**Acceptance Scenarios**:

1. **Given** the data store is reachable, **When** an operator checks
   readiness, **Then** the shop reports ready.
2. **Given** the data store is unreachable, **When** an operator checks
   readiness, **Then** the shop reports not ready.
3. **Given** the data store is unreachable, **When** a client requests
   catalog, cart, or checkout, **Then** the client receives a temporary
   failure and the response does not include connection strings, query
   text, or driver internals.
4. **Given** a checkout that failed because the data store was unavailable
   before the order was saved, **When** the customer retries with the same
   idempotency key after recovery, **Then** at most one order exists for
   that key.
5. **Given** the data store does not answer, **When** a client sends a
   catalog, cart, or checkout request, **Then** the client receives a
   temporary failure within a bounded wait and the request does not hang
   indefinitely.

---

### Edge Cases

- Two tabs of the same signed-in customer add the same configuration at the
  same time: the cart keeps one line and the final quantity equals the sum
  of both successful additions.
- A customer sets a cart quantity above current stock: the cart may warn
  that stock is insufficient, but stock is not reserved until checkout.
- A customer checks out while an admin changes price: either the order uses
  the price locked at checkout, or checkout fails with the new total if the
  customer supplied an expected total that no longer matches.
- A customer checks out while an admin takes a line off sale: checkout
  fails and no stock is taken.
- Checkout is submitted with a missing or blank shipping address: no order
  is created.
- A repeated cart add is less dangerous than a repeated checkout, but a
  repeated checkout without a matching idempotency key must not be treated
  as safe; checkout requires the key.
- An admin tries to physically delete a configuration that a cart or order
  still references: the configuration is taken off sale instead, and the
  cart or order remains readable.
- A customer account is inactive: they cannot use cart, checkout, or order
  history.
- The data store fails in the middle of checkout: neither a partial order
  nor a stock decrement remains.
- Readiness can fail while a simple process-liveness check still succeeds.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST keep the existing account registration, sign-in,
  and current-user profile behavior, and MUST add distinct customer and
  admin roles.
- **FR-002**: The system MUST treat a phone model and a sellable
  configuration as different records. Shoppers buy a configuration
  identified by SKU, storage, color, price, and stock.
- **FR-003**: A model MUST belong to a brand and MUST carry name,
  description, publication state, and shared characteristics. A
  configuration MUST belong to one model.
- **FR-004**: Publication state MUST distinguish draft, on sale, and off
  sale. The public catalog MUST show only on-sale models and on-sale
  configurations.
- **FR-005**: Public catalog listing MUST support filter by brand, price
  range, storage, and availability, plus sort and pagination.
- **FR-006**: Shoppers MUST be able to filter on-sale catalog items by
  brand, price, storage, and availability. Other descriptive
  characteristics, such as screen, camera, battery, and OS, MUST still be
  visible on the model or configuration card.
- **FR-007**: Admins MUST be able to create, read, update, publish, and
  take off sale brands, models, and configurations, and MUST be able to
  set price and stock.
- **FR-008**: Customers MUST NOT be able to perform admin catalog, stock,
  or order-status actions.
- **FR-009**: The system MUST NOT physically delete a model or
  configuration that a cart or order still references. The admin "remove"
  action MUST take the item off sale.
- **FR-010**: Money MUST be stored without floating-point rounding, and
  every price and order total MUST carry an explicit currency. The first
  release uses one shop currency.
- **FR-011**: Each signed-in customer MUST have at most one active cart.
  Cart operations MUST use the signed-in identity as the owner. The
  system MUST NOT select a cart from a client-supplied owner identifier.
  A visitor who is not signed in MUST be able to browse the catalog and
  MUST NOT create or change a cart.
- **FR-012**: A cart MUST contain at most one line per configuration.
  Adding a configuration that is already present MUST increase quantity.
- **FR-013**: Cart quantity changes for one customer MUST apply
  completely, even if the same customer submits two changes at once. One
  change MUST NOT silently overwrite the other.
- **FR-014**: Opening a cart MUST show current configuration prices and
  availability. A cart line MUST NOT be the source of truth for money.
- **FR-015**: A cart line whose configuration is off sale MUST remain
  visible as unavailable and MUST block checkout.
- **FR-016**: Adding an item to a cart MUST NOT reserve or decrement
  stock. A cart MAY warn when requested quantity exceeds current stock.
- **FR-017**: Checkout MUST create an order only from the current
  customer's cart, only when the cart is non-empty, every line is on
  sale, and stock is sufficient for every line.
- **FR-018**: Checkout MUST re-read live prices. If the customer supplies
  an expected total that does not match the live total, the system MUST
  refuse the order, leave stock and cart unchanged, and return the new
  total.
- **FR-019**: A successful checkout MUST copy model or configuration name,
  SKU, unit price, quantity, and currency onto each order line, copy the
  shipping address onto the order, decrement stock, and empty the cart as
  one all-or-nothing action.
- **FR-020**: Stock MUST never become negative. If two checkouts compete
  for the last units, at most the available quantity can be sold.
- **FR-021**: Checkout MUST require an idempotency key. The same customer,
  key, and body MUST replay the original result. The same key with a
  different body MUST be refused.
- **FR-022**: A customer MUST be able to list and open only their own
  orders. Another customer's order MUST look like a missing order.
- **FR-023**: Order status MUST be one of `pending`, `paid`, `shipped`,
  `delivered`, or `cancelled`, and MUST change only along allowed
  transitions: `pending` to `paid` or `cancelled`; `paid` to `shipped` or
  `cancelled`; `shipped` to `delivered`.
- **FR-024**: A pending order MUST be payable by a stub payment action
  that marks it paid. The first release MUST NOT integrate a real card
  processor, payment webhook, or external acquiring confirmation.
- **FR-025**: Cancelling a `pending` or `paid` order MUST return its
  quantities to stock. Cancelling a `shipped` or `delivered` order MUST
  be refused in this release.
- **FR-026**: Admins MUST be able to list orders and apply allowed status
  transitions. Customers MUST be able to cancel only their own `pending`
  unpaid order.
- **FR-027**: Later catalog edits MUST NOT change names, SKUs, prices, or
  address already copied onto an order.
- **FR-028**: Temporary data-store unavailability MUST produce a distinct
  temporary-failure result. Client responses MUST NOT include connection
  strings, query text, or driver internals.
- **FR-029**: Readiness MUST succeed only when the data store answers a
  trivial connectivity check. Process liveness MAY succeed independently.
- **FR-030**: Requests that need the data store MUST fail within a bounded
  wait rather than hang indefinitely.
- **FR-031**: Missing resources and another user's cart or order MUST use
  the same not-found outcome, with no message that reveals ownership.
- **FR-032**: The first release MUST sell new phones only. The catalog
  MUST NOT include accessories such as cases or chargers. Used devices
  with condition grades, IMEI tracking, or one-off stock units are out of
  scope, as are guest carts, product photos, real payment providers,
  multi-warehouse stock, marketplace sellers, promotions, dedicated
  search engines, reviews, returns after shipment, and carrier
  integration.

### Key Entities

- **User**: A registered person with email, credentials, active flag, and
  role (`customer` or `admin`).
- **Brand**: A phone maker used to group and filter models.
- **Product**: A phone model with brand, name, description, publication
  state, and shared characteristics.
- **Product Variant**: A sellable configuration of a product: SKU,
  storage, color, price, currency, stock, and publication state.
- **Cart**: The single active basket of one signed-in customer.
- **Cart Item**: One configuration in a cart, with quantity. Price is
  read live from the variant, not stored as historical money.
- **Order**: A purchase owned by one customer, with status, currency,
  totals, copied shipping address, and timestamps.
- **Order Item**: A purchased line that stores copied name, SKU, unit
  price, quantity, and currency from checkout time.
- **Idempotency Record**: A stored checkout key for one customer, bound
  to the request body and the original result.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A visitor can find an on-sale phone and open its
  configurations in under 1 minute using brand, price, storage, or
  availability filters.
- **SC-002**: 100% of public catalog views hide draft and off-sale items
  in acceptance checks.
- **SC-003**: A signed-in customer can add a configuration, review the
  cart, and place an order in under 3 minutes when stock is available.
- **SC-004**: In a last-unit race with two simultaneous checkouts, exactly
  one order is created and remaining stock is zero in 100% of trials.
- **SC-005**: Repeating a successful checkout with the same idempotency
  key creates zero additional orders and decreases stock zero extra
  times.
- **SC-006**: After a catalog price or name change, 100% of previously
  placed orders still show the copied purchase name, SKU, and price.
- **SC-007**: Attempts to read another customer's cart or order fail as
  not-found in 100% of acceptance checks, with no ownership disclosure.
- **SC-008**: When the data store is down, readiness fails and shop
  requests return a temporary failure within the bounded wait, with no
  internal connection details in the client result.
- **SC-009**: An admin can publish a new sellable configuration and a
  visitor can see it on sale in under 2 minutes.
- **SC-010**: 95% of catalog browse and cart review actions complete
  without the shopper needing support to understand price, availability,
  or order status.

## Assumptions

- The existing account registration and sign-in flow is reused. Refresh
  tokens are not required for this release.
- Only new phones are sold in this release. Used devices with condition
  or IMEI tracking are deferred by explicit decision.
- Cart and checkout require a signed-in customer. Guest carts are
  deferred by explicit decision. Visitors may browse the catalog without
  signing in.
- Payment is a stub action that marks a pending order as paid. Card
  processors, webhooks, and payment idempotency beyond the stub are
  deferred by explicit decision.
- The catalog contains phones only. Accessories are deferred by explicit
  decision.
- Administration is through the shop backend only. No separate admin front
  end is in scope.
- Product photos are deferred.
- Automatic expiry of unpaid orders is deferred. Unpaid pending orders
  stay pending until the customer or an admin cancels them, and
  cancellation returns stock.
- The shop uses one explicit currency for the first release. The default
  currency code is `RUB` unless a later decision changes it.
- Shipping address is collected at checkout as a copied snapshot. A
  reusable address book is deferred.
- Characteristic fields needed for storefront filters are brand, price,
  storage, and availability. Other specs such as screen, camera, battery,
  and OS may live in a flexible attribute set.
- Customers may browse the catalog without signing in.
- An initial admin account can be created by an operator outside the
  public registration flow.
- Standard web response times are acceptable; this release does not set
  a stricter latency budget than the success criteria above.
