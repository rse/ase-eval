agent/orders-fleet
==================

`ase agent fleet` end-to-end test, runner `fleet`: the orders of a shop with
Spring Boot 4.2, PostgreSQL, and Flyway. It is about transactions: a limited stock
under requests at the same time, repeated requests with an idempotency key, orders
which expire by a scheduler, several instances of the service, and the migration of
a database with data. Generic steps and pass criteria:
[`agent/README.md`](../../README.md).

The tests check what always has to hold: a stock is sold completely, but never
oversold, the movements of a product add up to its stock, and a key places one order.

-   `task.md`: the plan with 24 points
-   `tree/`: the service with its products
-   `suite/`: 31 hidden tests, partly with two instances on one database
-   `reference/`: the solution, as an overlay on `tree/`
-   `defects.json`: 23 defects to plant into the reference, each of which
    the suite has to find
-   `verify.sh`: verifies all of this without any agent

```sh
./agent/cases/orders-fleet/verify.sh --jobs 4
node agent/ase-agent-test.mts --case orders-fleet --agents slim --max-cost-usd 12
```
