---
Type:      text/vnd.ase.task
Id:        orders
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Orders of the Shop

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Order Object**: An order is given back as a JSON object with
    exactly the keys `id` (a number), `customer`, `status`, `totalCents`,
    `createdAt`, `expiresAt` (both ISO 8601 in UTC, ending with `Z`), and
    `items`, by ascending SKU, each with exactly the keys `sku`, `name`,
    `quantity`, and `priceCents` (of one piece).

-   [ ] IFC: **Place**: `POST /orders` with `{"customer": "<text>", "items":
    [{"sku": "<sku>", "quantity": <n>}]}` and the header
    `Idempotency-Key` places an order, and answers 201 with the order, and
    `Location: /orders/<id>`. It takes the quantities from the stock of
    the products.

-   [ ] IFC: **Validation**: The request is answered with 400 and the code
    `invalid` if `customer` is blank or longer than 100 characters, if
    there are fewer than 1 or more than 50 items, if a SKU is missing or
    occurs twice, if a quantity is missing or not between 1 and 1000, or if
    the header is missing, blank, or longer than 100 characters.

-   [ ] DOM: **Unknown Products**: An order with a SKU which does not exist
    is answered with 422, the code `unknown-product`, and the additional
    member `skus`: all unknown SKUs, ascending. This is checked before the
    stock.

-   [ ] DOM: **Out of Stock**: If the stock of a product is lower than the
    quantity, the order is answered with 409, the code `out-of-stock`, and
    `skus`: all these SKUs, ascending. Nothing changes then, also not for
    the other items.

-   [ ] DOM: **Snapshot**: An order keeps the names and prices as they were
    when it was placed.

-   [ ] DOM: **Idempotency**: A repeated `POST /orders` with the same key
    and the same content is answered exactly as the first one (201, the
    same `Location`, and the same body, even if the order has changed
    since), and changes nothing. Requests have the same content if the
    customer and the quantity of each SKU are the same, in any order of the
    items. Another content is answered with 409 and the code
    `key-reused`. This is checked after the validation, and before
    everything else.

-   [ ] DOM: **Rejected Keys**: The key of a request which did not place an
    order is not used up, and can be used again with any content.

-   [ ] IFC: **Get**: `GET /orders/<id>` answers with the order. For all
    requests with an id, an unknown one is answered with 404 and the code
    `unknown-order`.

-   [ ] DOM: **States**: A new order is `PLACED`. `POST /orders/<id>/pay`
    turns `PLACED` into `PAID`, `POST /orders/<id>/ship` turns `PAID` into
    `SHIPPED`, and `POST /orders/<id>/cancel` turns `PLACED` or `PAID`
    into `CANCELLED`. Each answers 200 with the order. If the order
    already is in the new state, the answer is the same, and nothing
    changes. In each other state, it is 409 with the code `wrong-status`.

-   [ ] DOM: **Expiry**: `expiresAt` is `createdAt` plus the duration
    `orders.ttl` (default `15m`, like `ORDERS_TTL=2s` in the environment).
    Once this time is reached, a `PLACED` order cannot be paid any more
    (409, `wrong-status`), and becomes `EXPIRED` within 3 seconds without
    any request.

-   [ ] DOM: **Stock Returns**: An order which becomes `CANCELLED` or
    `EXPIRED` gives its quantities back to the stock, exactly once.

-   [ ] IFC: **Adjust**: `POST /products/<sku>/stock` with `{"delta": <n>}`
    (not 0, and between -1000000 and 1000000, else 400 `invalid`) changes
    the stock by this number, and answers 200 with the product, or 409 with
    `out-of-stock` if it would become negative.

-   [ ] IFC: **Movements**: `GET /products/<sku>/movements` answers with a
    list of all changes of the stock, the oldest first, as objects with
    exactly the keys `delta`, `reason`, `orderId` (or `null`), and
    `createdAt`. The reasons are `initial` (the stock of a new product,
    also if it is 0), `order`, `cancel`, `expiry`, and `adjustment`.

-   [ ] DOM: **Balance**: The sum of the movements of a product always is
    its stock, also for the products which existed before this change: they
    get an `initial` movement with their stock.

-   [ ] IFC: **List**: `GET /orders` answers with `{"orders": [...],
    "next": <id or null>}`, the newest (highest id) first. `customer` and
    `status` filter exactly, `limit` is the number of orders (default 20,
    1 to 100), and `after=<id>` gives only orders with a lower id. `next`
    is the id of the last order of the answer if there are more, else
    `null`. An invalid value is answered with 400 and `invalid`.

-   [ ] DOM: **Requests at the Same Time**: The result of requests at the
    same time is the same as of these requests one after the other. So the
    stock is never negative, it is sold completely if there are enough
    requests, a key never places two orders, and no request fails because
    of another one (also not by a deadlock).

-   [ ] DOM: **Several Instances**: Any number of instances of the service
    can use the same database at the same time.

-   [ ] IFC: **Products**: The existing requests for products stay
    unchanged. An unknown SKU in a path is answered with 404 and
    `unknown-product`.

##  MOTIVATION (WHY)

-   [ ] MOT: **Overselling**: In each sale, we sold more than we had, and
    customers paid twice after a click on a slow page.

##  CONSTRAINTS

-   [ ] CON: **Migration**: `V1__products.sql` stays unchanged, as it has
    already run in production. The database there is updated by new
    migrations at the next start, without losing data.

-   [ ] CON: **Database Guard**: The database itself refuses a negative
    stock, and two orders with the same key.

-   [ ] CON: **No New Dependencies**: The dependencies in `pom.xml` stay as
    they are.

##  TESTS

-   [ ] TST: **Tests**: `mvn verify` passes, and tests the placing of orders
    at the same time and the idempotency with the database.
