"""The common base of the hidden tests: two instances of the service on one PostgreSQL database."""

import itertools
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "java"))

from javabase import PROJECT, Client, Postgres, Response, SpringApp, build, parallel, temp_dir  # noqa: E402, F401

TREE   = pathlib.Path(__file__).resolve().parents[1] / "tree"
_built = None
_keys  = itertools.count(1)


def built() -> pathlib.Path:
    global _built
    if _built is None:
        _built = build()
    return _built


class Shop:
    """Instances of the service with a common database."""

    def __init__(self, instances: int = 1, db: dict | None = None, **env):
        self.pg   = None if db else Postgres()
        self.db   = db or self.pg.database()
        self.apps = []
        for i in range(instances):
            self.apps.append(SpringApp(built(), { **self.db, **env }, probe="/products", heap="384m"))
        self.webs = [ Client(app.port) for app in self.apps ]
        self.web  = self.webs[0]

    def stop(self) -> None:
        for app in self.apps:
            app.stop()
        if self.pg:
            self.pg.stop()

    def product(self, stock: int, price: int = 100, name: str = "Thing") -> str:
        sku  = f"P{next(_keys):05}"
        resp = self.web.post("/products", { "sku": sku, "name": name, "priceCents": price, "stock": stock })
        assert resp.status == 201, resp
        return sku

    def place(self, items: dict | list, key: str | None = None, customer: str = "Ann", web: Client | None = None) -> Response:
        if isinstance(items, dict):
            items = [ { "sku": sku, "quantity": quantity } for sku, quantity in items.items() ]
        return (web or self.web).post("/orders", { "customer": customer, "items": items }, headers={ "Idempotency-Key": key or f"key-{next(_keys)}" })

    def stock(self, sku: str) -> int:
        return self.web.get(f"/products/{sku}").json()["stock"]

    def movements(self, sku: str) -> list:
        return [ (item["delta"], item["reason"], item["orderId"]) for item in self.web.get(f"/products/{sku}/movements").json() ]


def wait_for(call, seconds: float = 6):
    """The first true result of a call, or its last one."""
    end = time.time() + seconds
    while True:
        result = call()
        if result or time.time() > end:
            return result
        time.sleep(0.1)


UTC = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?Z$")
