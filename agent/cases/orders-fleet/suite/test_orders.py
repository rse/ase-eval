"""The requests, one after the other."""

import datetime
import unittest

from base import UTC, Shop


def setUpModule():
    global shop
    shop = Shop()


def tearDownModule():
    shop.stop()


class Base(unittest.TestCase):
    def problem(self, resp, status: int, code: str, skus: list | None = None):
        self.assertEqual(resp.status, status, resp)
        self.assertTrue(resp.headers["Content-Type"].startswith("application/problem+json"), resp.headers["Content-Type"])
        self.assertEqual(resp.json()["code"], code)
        self.assertEqual(resp.json()["status"], status)
        if skus is not None:
            self.assertEqual(resp.json()["skus"], skus)


class Place(Base):
    def test_order(self):
        a, b = shop.product(10, 250, "B\u00fcrste"), shop.product(5, 3_000_000_000, "Gold")
        resp = shop.place({ b: 2, a: 3 }, customer="J\u00f6rg")
        self.assertEqual(resp.status, 201, resp)
        order = resp.json()
        self.assertEqual(sorted(order), [ "createdAt", "customer", "expiresAt", "id", "items", "status", "totalCents" ])
        self.assertEqual((order["customer"], order["status"], order["totalCents"]), ("J\u00f6rg", "PLACED", 6_000_000_750))
        self.assertEqual(order["items"], [ { "sku": a, "name": "B\u00fcrste", "quantity": 3, "priceCents": 250 }, { "sku": b, "name": "Gold", "quantity": 2, "priceCents": 3_000_000_000 } ])
        self.assertTrue(resp.headers["Location"].endswith(f"/orders/{order['id']}"))
        self.assertRegex(order["createdAt"], UTC)
        self.assertRegex(order["expiresAt"], UTC)
        created, expires = (datetime.datetime.fromisoformat(order[key]) for key in ("createdAt", "expiresAt"))
        self.assertAlmostEqual((expires - created).total_seconds(), 900, delta=0.01)
        self.assertLess(abs((datetime.datetime.now(datetime.timezone.utc) - created).total_seconds()), 60)
        self.assertEqual(shop.web.get(f"/orders/{order['id']}").json(), order)
        self.assertEqual((shop.stock(a), shop.stock(b)), (7, 3))

    def test_validation(self):
        a    = shop.product(10)
        good = [ { "sku": a, "quantity": 1 } ]
        for customer, items in (("", good), (" ", good), (None, good), ("x" * 101, good), ("Ann", []), ("Ann", None), ("Ann", [ { "sku": f"X{i}", "quantity": 1 } for i in range(51) ]),
                                ("Ann", good * 2), ("Ann", [ { "sku": a } ]), ("Ann", [ { "sku": a, "quantity": 0 } ]), ("Ann", [ { "sku": a, "quantity": -1 } ]),
                                ("Ann", [ { "sku": a, "quantity": 1001 } ]), ("Ann", [ { "quantity": 1 } ]), ("Ann", [ { "sku": None, "quantity": 1 } ])):
            with self.subTest(str(items)[:60], customer=str(customer)[:10]):
                self.problem(shop.place(items, customer=customer), 400, "invalid")
        body = { "customer": "Ann", "items": good }
        self.problem(shop.web.post("/orders", body), 400, "invalid")
        for key in (" ", "", "k" * 101):
            self.problem(shop.web.post("/orders", body, headers={ "Idempotency-Key": key }), 400, "invalid")
        self.problem(shop.web.request("POST", "/orders", raw=b"{", headers={ "Content-Type": "application/json", "Idempotency-Key": "x" }), 400, "invalid")
        self.assertEqual(shop.stock(a), 10)
        self.assertEqual(shop.place(good, customer="x" * 100, key="k" * 100).status, 201)

    def test_unknown_products(self):
        a = shop.product(1)
        self.problem(shop.place({ "ZZ": 1, a: 5, "AA": 1 }), 422, "unknown-product", [ "AA", "ZZ" ])
        self.assertEqual(shop.stock(a), 1)

    def test_out_of_stock(self):
        a, b, c = shop.product(2), shop.product(5), shop.product(0)
        self.problem(shop.place({ c: 1, b: 5, a: 3 }), 409, "out-of-stock", [ a, c ])
        self.assertEqual([ shop.stock(sku) for sku in (a, b, c) ], [ 2, 5, 0 ])
        self.assertEqual(shop.movements(b), [ (5, "initial", None) ])
        self.assertEqual(shop.place({ a: 2, b: 5 }).status, 201)

    def test_snapshot(self):
        """There is no request to change a product, so its row is changed."""
        a     = shop.product(5, 100, "Old")
        order = shop.place({ a: 1 }).json()
        shop.pg.sql(f"UPDATE products SET name = 'New', price_cents = 999 WHERE sku = '{a}'", shop.db)
        self.assertEqual(shop.web.get(f"/orders/{order['id']}").json(), order)
        self.assertEqual(shop.place({ a: 1 }).json()["totalCents"], 999)


class Idempotency(Base):
    def test_same_answer(self):
        a, b  = shop.product(10), shop.product(10)
        first = shop.place({ a: 1, b: 2 }, "same-1")
        for items in ({ a: 1, b: 2 }, { b: 2, a: 1 }):
            again = shop.place(items, "same-1")
            self.assertEqual((again.status, again.headers["Location"], again.json()), (201, first.headers["Location"], first.json()))
        number = first.json()["id"]
        shop.web.post(f"/orders/{number}/pay")
        self.assertEqual(shop.place({ a: 1, b: 2 }, "same-1").json(), first.json())
        shop.web.post(f"/orders/{number}/cancel")
        self.assertEqual(shop.place({ a: 1, b: 2 }, "same-1").json(), first.json())
        self.assertEqual(shop.web.get(f"/orders/{number}").json()["status"], "CANCELLED")
        self.assertEqual((shop.stock(a), shop.stock(b)), (10, 10))

    def test_other_content(self):
        a, b = shop.product(10), shop.product(10)
        self.assertEqual(shop.place({ a: 1 }, "other-1").status, 201)
        self.problem(shop.place({ a: 2 }, "other-1"), 409, "key-reused")
        self.problem(shop.place({ b: 1 }, "other-1"), 409, "key-reused")
        self.problem(shop.place({ a: 1, b: 1 }, "other-1"), 409, "key-reused")
        self.problem(shop.place({ a: 1 }, "other-1", customer="Bob"), 409, "key-reused")
        self.problem(shop.place({ "NONE": 1 }, "other-1"), 409, "key-reused")
        self.problem(shop.place({ a: 1000 }, "other-1"), 409, "key-reused")
        self.problem(shop.place({ a: 0 }, "other-1"), 400, "invalid")
        self.assertEqual((shop.stock(a), shop.stock(b)), (9, 10))

    def test_same_when_sold_out(self):
        a     = shop.product(1)
        first = shop.place({ a: 1 }, "sold-1")
        self.assertEqual(shop.place({ a: 1 }, "sold-1").json(), first.json())
        self.assertEqual(shop.place({ a: 1 }, "sold-1").status, 201)

    def test_rejected_key(self):
        a = shop.product(1)
        self.problem(shop.place({ a: 2 }, "rejected-1"), 409, "out-of-stock")
        self.problem(shop.place({ "NONE": 2 }, "rejected-1"), 422, "unknown-product")
        self.assertEqual(shop.place({ a: 1 }, "rejected-1").status, 201)


class States(Base):
    def order(self, *actions: str) -> tuple[str, int]:
        sku = shop.product(10)
        number = shop.place({ sku: 4 }).json()["id"]
        for action in actions:
            self.assertEqual(shop.web.post(f"/orders/{number}/{action}").status, 200)
        return sku, number

    def test_all_transitions(self):
        states = { (): "PLACED", ("pay",): "PAID", ("pay", "ship"): "SHIPPED", ("cancel",): "CANCELLED", ("pay", "cancel"): "CANCELLED" }
        target = { "pay": "PAID", "ship": "SHIPPED", "cancel": "CANCELLED" }
        good   = { ("PLACED", "pay"), ("PAID", "ship"), ("PLACED", "cancel"), ("PAID", "cancel") }
        for path, state in states.items():
            for action in target:
                with self.subTest(f"{state} {action}"):
                    sku, number = self.order(*path)
                    before      = shop.web.get(f"/orders/{number}").json()
                    self.assertEqual(before["status"], state)
                    resp        = shop.web.post(f"/orders/{number}/{action}")
                    if (state, action) in good or target[action] == state:
                        self.assertEqual((resp.status, resp.json()), (200, { **before, "status": target[action] }))
                    else:
                        self.problem(resp, 409, "wrong-status")
                    after = shop.web.get(f"/orders/{number}").json()["status"]
                    self.assertEqual(shop.stock(sku), 10 if after == "CANCELLED" else 6)

    def test_unknown(self):
        self.problem(shop.web.get("/orders/999999999"), 404, "unknown-order")
        for action in ("pay", "ship", "cancel"):
            self.problem(shop.web.post(f"/orders/999999999/{action}"), 404, "unknown-order")


class Stock(Base):
    def test_adjust(self):
        a    = shop.product(5)
        resp = shop.web.post(f"/products/{a}/stock", { "delta": -5 })
        self.assertEqual((resp.status, resp.json()), (200, { "sku": a, "name": "Thing", "priceCents": 100, "stock": 0 }))
        self.problem(shop.web.post(f"/products/{a}/stock", { "delta": -1 }), 409, "out-of-stock")
        self.assertEqual(shop.web.post(f"/products/{a}/stock", { "delta": 1_000_000 }).json()["stock"], 1_000_000)
        for body in ({ "delta": 0 }, {}, { "delta": None }, { "delta": 1_000_001 }, { "delta": -1_000_001 }, { "delta": "many" }):
            with self.subTest(str(body)):
                self.problem(shop.web.post(f"/products/{a}/stock", body), 400, "invalid")
        self.problem(shop.web.post("/products/NONE/stock", { "delta": 1 }), 404, "unknown-product")
        self.problem(shop.web.get("/products/NONE/movements"), 404, "unknown-product")

    def test_movements(self):
        a, b   = shop.product(5), shop.product(0)
        number = shop.place({ a: 2 }).json()["id"]
        shop.web.post(f"/products/{a}/stock", { "delta": 7 })
        shop.web.post(f"/orders/{number}/cancel")
        shop.web.post(f"/orders/{number}/cancel")
        self.assertEqual(shop.movements(a), [ (5, "initial", None), (-2, "order", number), (7, "adjustment", None), (2, "cancel", number) ])
        self.assertEqual(shop.movements(b), [ (0, "initial", None) ])
        item = shop.web.get(f"/products/{a}/movements").json()[0]
        self.assertEqual(sorted(item), [ "createdAt", "delta", "orderId", "reason" ])
        self.assertRegex(item["createdAt"], UTC)

    def test_existing_products(self):
        self.assertEqual(shop.web.get("/products/SHIRT").json(), { "sku": "SHIRT", "name": "Shirt, blue", "priceCents": 2495, "stock": 12 })
        self.assertEqual(shop.movements("SHIRT"), [ (12, "initial", None) ])
        self.assertEqual(shop.movements("STICK"), [ (0, "initial", None) ])
        self.problem(shop.web.post("/products", { "sku": "MUG", "name": "x", "priceCents": 1, "stock": 1 }), 409, "duplicate-sku")
        self.problem(shop.web.post("/products", { "sku": "" }), 400, "invalid")
        self.problem(shop.web.get("/products/NONE"), 404, "unknown-product")
        skus = [ item["sku"] for item in shop.web.get("/products").json() ]
        self.assertEqual(skus, sorted(skus))

    def test_database_guard(self):
        with self.assertRaises(Exception):
            shop.pg.sql("UPDATE products SET stock = -1 WHERE sku = 'MUG'", shop.db)


class List(Base):
    def test_pages(self):
        a       = shop.product(1000)
        numbers = [ shop.place({ a: 1 }, customer="Lister").json()["id"] for _ in range(25) ][::-1]
        for number in numbers[:3]:
            shop.web.post(f"/orders/{number}/pay")
        page = shop.web.get("/orders?customer=Lister").json()
        self.assertEqual(sorted(page), [ "next", "orders" ])
        self.assertEqual([ order["id"] for order in page["orders"] ], numbers[:20])
        self.assertEqual(page["orders"][5], shop.web.get(f"/orders/{numbers[5]}").json())
        self.assertEqual(page["next"], numbers[19])
        page = shop.web.get(f"/orders?customer=Lister&after={page['next']}").json()
        self.assertEqual(([ order["id"] for order in page["orders"] ], page["next"]), (numbers[20:], None))
        page = shop.web.get("/orders?customer=Lister&limit=25").json()
        self.assertEqual((len(page["orders"]), page["next"]), (25, None))
        page = shop.web.get("/orders?customer=Lister&status=PAID&limit=2").json()
        self.assertEqual(([ order["id"] for order in page["orders"] ], page["next"]), (numbers[:2], numbers[1]))
        self.assertEqual(shop.web.get("/orders?customer=lister").json(), { "orders": [], "next": None })
        self.assertEqual(shop.web.get("/orders?customer=Lister&status=SHIPPED").json()["orders"], [])
        everything = [ order["id"] for order in shop.web.get("/orders?limit=100").json()["orders"] ]
        self.assertEqual(everything, sorted(everything, reverse=True))

    def test_invalid(self):
        for query in ("limit=0", "limit=101", "limit=x", "after=x", "status=NONE"):
            with self.subTest(query):
                self.problem(shop.web.get(f"/orders?{query}"), 400, "invalid")
