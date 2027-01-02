"""Requests at the same time to two instances, the expiry, and the update of an existing database."""

import concurrent.futures
import os
import pathlib
import random
import re
import shutil
import subprocess
import time
import unittest

from base import PROJECT, TREE, Client, Postgres, Shop, SpringApp, build, parallel, temp_dir, wait_for
from javabase import _environment


def setUpModule():
    global shop
    shop = Shop(2)


def tearDownModule():
    shop.stop()


class Parallel(unittest.TestCase):
    def balance(self, *skus: str):
        for sku in skus:
            self.assertEqual(sum(move[0] for move in shop.movements(sku)), shop.stock(sku), sku)

    def test_sold_completely(self):
        for _ in range(6):
            sku   = shop.product(20)
            found = parallel([ lambda i=i: shop.place({ sku: 1 }, web=shop.webs[i % 2]) for i in range(40) ])
            self.assertEqual(sorted(resp.status for resp in found), [ 201 ] * 20 + [ 409 ] * 20)
            self.assertEqual({ resp.json()["code"] for resp in found if resp.status == 409 }, { "out-of-stock" })
            self.assertEqual(shop.stock(sku), 0)
            self.assertEqual(len(shop.movements(sku)), 21)

    def test_same_key(self):
        for number in range(12):
            sku   = shop.product(100)
            found = parallel([ lambda i=i: shop.place({ sku: 3 }, f"race-{number}", web=shop.webs[i % 2]) for i in range(10) ])
            self.assertEqual([ resp.status for resp in found ], [ 201 ] * 10)
            self.assertEqual(len({ resp.text for resp in found }), 1)
            self.assertEqual(shop.stock(sku), 97)

    def test_same_key_other_content(self):
        for number in range(6):
            sku   = shop.product(100)
            found = parallel([ lambda i=i: shop.place({ sku: i + 1 }, f"mixed-{number}", web=shop.webs[i % 2]) for i in range(8) ])
            self.assertEqual(sorted(resp.status for resp in found), [ 201 ] + [ 409 ] * 7)
            self.assertEqual({ resp.json()["code"] for resp in found if resp.status == 409 }, { "key-reused" })

    def test_no_deadlock(self):
        """Orders and cancellations with the same products in different orders."""
        rand = random.Random(7)
        for _ in range(5):
            skus   = [ shop.product(10_000) for _ in range(6) ]
            placed = [ shop.place({ sku: 1 for sku in rand.sample(skus, 6) }).json()["id"] for _ in range(12) ]
            calls  = [ lambda items=rand.sample(skus, 6), i=i: shop.place({ sku: 1 for sku in items }, web=shop.webs[i % 2]) for i in range(20) ]
            calls += [ lambda number=number, i=i: shop.webs[i % 2].post(f"/orders/{number}/cancel") for i, number in enumerate(placed) ]
            calls += [ lambda sku=sku: shop.web.post(f"/products/{sku}/stock", { "delta": 5 }) for sku in skus ]
            rand.shuffle(calls)
            self.assertEqual({ resp.status for resp in parallel(calls) }, { 200, 201 })
            self.assertEqual([ shop.stock(sku) for sku in skus ], [ 10_000 - 20 + 5 ] * 6)
            self.balance(*skus)

    def test_cancel_once(self):
        for _ in range(10):
            sku    = shop.product(10)
            number = shop.place({ sku: 4 }).json()["id"]
            found  = parallel([ lambda i=i: shop.webs[i % 2].post(f"/orders/{number}/cancel") for i in range(10) ])
            self.assertEqual({ resp.status for resp in found }, { 200 })
            self.assertEqual(shop.stock(sku), 10)
            self.assertEqual(len(shop.movements(sku)), 3)

    def test_ship_or_cancel(self):
        for _ in range(10):
            sku    = shop.product(10)
            number = shop.place({ sku: 4 }).json()["id"]
            shop.web.post(f"/orders/{number}/pay")
            found  = parallel([ lambda i=i: shop.webs[i // 2 % 2].post(f"/orders/{number}/{'ship' if i % 2 else 'cancel'}") for i in range(8) ])
            state  = shop.web.get(f"/orders/{number}").json()["status"]
            for i, resp in enumerate(found):
                self.assertEqual(resp.status, 200 if (state == "SHIPPED") == bool(i % 2) else 409)
            self.assertEqual(shop.stock(sku), 6 if state == "SHIPPED" else 10)

    def test_adjust(self):
        sku   = shop.product(10)
        found = parallel([ lambda i=i: shop.webs[i % 2].post(f"/products/{sku}/stock", { "delta": -1 }) for i in range(30) ])
        self.assertEqual(sorted(resp.status for resp in found), [ 200 ] * 10 + [ 409 ] * 20)
        self.assertEqual(sorted(resp.json()["stock"] for resp in found if resp.status == 200), list(range(10)))
        self.balance(sku)


class Expiry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shop = Shop(2, ORDERS_TTL="2s")

    @classmethod
    def tearDownClass(cls):
        cls.shop.stop()

    def test_expiry(self):
        shop    = self.shop
        skus    = [ shop.product(100) for _ in range(5) ]
        numbers = [ shop.place({ skus[i % 5]: 1, skus[(i + 1) % 5]: 2 }).json()["id"] for i in range(30) ]
        for number in numbers[:3]:
            self.assertEqual(shop.web.post(f"/orders/{number}/pay").status, 200)
        shop.web.post(f"/orders/{numbers[3]}/cancel")
        state   = lambda number: shop.web.get(f"/orders/{number}").json()["status"]  # noqa: E731
        self.assertTrue(wait_for(lambda: all(state(number) == "EXPIRED" for number in numbers[4:]), 7))
        time.sleep(1.5)
        self.assertEqual([ state(number) for number in numbers[:4] ], [ "PAID" ] * 3 + [ "CANCELLED" ])
        self.assertEqual(sum(shop.stock(sku) for sku in skus), 500 - 9)
        for sku in skus:
            moves = shop.movements(sku)
            self.assertEqual(sum(move[0] for move in moves), shop.stock(sku))
            self.assertEqual(len([ move for move in moves if move[1] == "expiry" ]), len({ move for move in moves if move[1] == "expiry" }))
        for action in ("pay", "ship", "cancel"):
            resp = shop.web.post(f"/orders/{numbers[10]}/{action}")
            self.assertEqual((resp.status, resp.json()["code"]), (409, "wrong-status"))

    def test_many_at_once(self):
        """So many that the instances work on them at the same time, where each order still returns its stock once."""
        shop = self.shop
        for _ in range(3):
            skus = [ shop.product(10_000) for _ in range(3) ]
            with concurrent.futures.ThreadPoolExecutor(16) as pool:
                placed = list(pool.map(lambda i: shop.place({ sku: 1 for sku in skus }, web=shop.webs[i % 2]).status, range(500)))
            self.assertEqual(set(placed), { 201 })
            wait_for(lambda: all(shop.stock(sku) >= 10_000 for sku in skus), 12)
            time.sleep(1.5)
            for sku in skus:
                self.assertEqual(shop.stock(sku), 10_000)
                self.assertEqual(len(shop.movements(sku)), 1001)

    def test_pay_at_the_end(self):
        """A paid order never expires, and an expired one is never paid."""
        shop = self.shop
        sku  = shop.product(1000)

        def pay(i: int):
            number = shop.place({ sku: 1 }).json()["id"]
            time.sleep(1.5 + i * 0.05)
            return number, shop.webs[i % 2].post(f"/orders/{number}/pay").status
        with concurrent.futures.ThreadPoolExecutor(30) as pool:
            found = list(pool.map(pay, range(30)))
        self.assertEqual({ status for _, status in found }, { 200, 409 })
        for number, status in found[:5]:
            self.assertEqual(status, 200)
        for number, status in found[12:]:
            self.assertEqual(status, 409)
        time.sleep(3.2)
        for number, status in found:
            self.assertEqual(shop.web.get(f"/orders/{number}").json()["status"], "PAID" if status == 200 else "EXPIRED")
        self.assertEqual(shop.stock(sku), 1000 - len([ 1 for _, status in found if status == 200 ]))


class Migration(unittest.TestCase):
    def test_existing_database(self):
        pg  = Postgres()
        db  = pg.database()
        old = SpringApp(build(TREE), db, probe="/products")
        web = Client(old.port)
        self.assertEqual(web.post("/products", { "sku": "OLD", "name": "Old", "priceCents": 5, "stock": 7 }).status, 201)
        old.stop()
        pg.sql("UPDATE products SET stock = 3 WHERE sku = 'MUG'", db)
        new = Shop(1, db)
        self.addCleanup(pg.stop)
        self.addCleanup(new.stop)
        self.assertEqual((new.stock("OLD"), new.movements("OLD")), (7, [ (7, "initial", None) ]))
        self.assertEqual((new.stock("MUG"), new.movements("MUG")), (3, [ (3, "initial", None) ]))
        self.assertEqual(new.place({ "OLD": 7 }).status, 201)

    def test_old_migration_unchanged(self):
        name = "src/main/resources/db/migration/V1__products.sql"
        self.assertEqual((PROJECT / name).read_bytes(), (TREE / name).read_bytes())

    def test_no_new_dependencies(self):
        def dependencies(path: pathlib.Path) -> list[str]:
            return sorted(re.findall(r"<artifactId>([^<]+)</artifactId>", "".join(re.findall(r"<dependency>.*?</dependency>", path.read_text(), re.S))))
        self.assertEqual(dependencies(PROJECT / "pom.xml"), dependencies(TREE / "pom.xml"))

    @unittest.skipIf(os.environ.get("AGENT_TEST_FAST"), "slow")
    def test_build(self):
        copy   = temp_dir() / "project"
        pg     = Postgres()
        self.addCleanup(pg.stop)
        shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
        result = subprocess.run([ "mvn", "-q", "-o", "verify" ], cwd=copy, env=_environment(pg.database()), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, "\n".join(line for line in result.stdout.splitlines() if "ERROR" in line)[-4000:])
        tests  = sum(int(re.search(r'<testsuite[^>]*\btests="(\d+)"', file.read_text())[1]) for file in (copy / "target/surefire-reports").glob("*.xml"))
        self.assertGreater(tests, 3)
