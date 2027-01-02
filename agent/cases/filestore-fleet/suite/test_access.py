"""The API keys, the log of the requests, and the connections to the database."""

import json
import re
import time
import unittest

from base import KEY, Store, tag_of


def setUpModule():
    global store
    store = Store()


def tearDownModule():
    store.stop()


class Access(unittest.TestCase):
    def test_keys(self):
        for key in (None, "", "wrong", "' OR '1'='1", "writer"):
            for path in ("/files/a.txt", "/files/none", "/usage"):
                resp = store.web.get(path, headers={ "X-Api-Key": key } if key is not None else None)
                self.assertEqual((resp.status, resp.headers["WWW-Authenticate"]), (401, "ApiKey"), (key, path))
                self.assertIsNone(resp.headers["ETag"])
        self.assertEqual(store.web.get("/health").text, "ok")

    def test_rights(self):
        self.assertEqual(store.ask("GET", "/a.txt", key="key-of-reader").status, 200)
        self.assertEqual(store.ask("PUT", "/a.txt", raw=b"x", key="key-of-reader").status, 403)
        self.assertEqual(store.ask("DELETE", "/a.txt", key="key-of-reader").status, 403)
        self.assertEqual((store.dir / "a.txt").stat().st_size, 1000)

    def test_changes_at_once(self):
        store.client("temp", "key-temp", False)
        self.assertEqual(store.ask("GET", "/a.txt", key="key-temp").status, 200)
        self.assertEqual(store.ask("PUT", "/t.txt", raw=b"x", key="key-temp").status, 403)
        store.pg.sql("UPDATE clients SET can_write = true WHERE name = 'temp'", store.db)
        self.assertEqual(store.ask("PUT", "/t.txt", raw=b"x", key="key-temp").status, 201)
        store.pg.sql("DELETE FROM clients WHERE name = 'temp'", store.db)
        self.assertEqual(store.ask("GET", "/a.txt", key="key-temp").status, 401)

    def test_log(self):
        store.client("logger", "key-log", True)
        tag = tag_of((store.dir / "a.txt").read_bytes())
        for method, path, headers, raw, status, size in (
                ("GET", "/a.txt", {}, None, 200, 1000), ("HEAD", "/a.txt", {}, None, 200, 0), ("GET", "/a.txt", { "Range": "bytes=0-9" }, None, 206, 10), ("GET", "/dir/b.bin", {}, None, 200, 200_000),
                ("GET", "/a.txt", { "If-None-Match": tag }, None, 304, 0), ("GET", "/a.txt", { "If-Match": '"x"' }, None, 412, 0), ("GET", "/none", {}, None, 404, 0),
                ("GET", "/a.txt", { "Range": "bytes=5000-" }, None, 416, 0), ("PUT", "/dir/log%20%C3%BC.txt", {}, b"12345", 201, 0),
                ("GET", "/dir/log%20%C3%BC.txt", {}, None, 200, 5), ("DELETE", "/dir/log%20%C3%BC.txt", {}, None, 204, 0), ("DELETE", "/dir", {}, None, 404, 0)):
            self.assertEqual(store.ask(method, path, headers, raw, key="key-log").status, status, (method, path, headers))
            row   = [ "logger", method, path.replace("%20", " ").replace("%C3%BC", "\u00fc"), str(status), str(size) ]
            where = "client = 'logger'"
            self.count = getattr(self, "count", 0) + 1
            rows  = store.rows(self.count, where)
            self.assertEqual((len(rows), rows[-1]), (self.count, row))
        resp = store.web.get("/usage", headers={ "X-Api-Key": "key-log" })
        self.assertEqual(resp.json(), { "client": "logger", "requests": 12, "bytes": 201015 })
        self.assertEqual(store.web.get("/usage", headers={ "X-Api-Key": "key-log" }).json()["requests"], 12)
        age = store.pg.sql("SELECT extract(epoch FROM now() - min(started_at)) FROM requests WHERE client = 'logger'", store.db)[0][0]
        self.assertTrue(-1 < float(age) < 120, age)

    def test_log_of_refused(self):
        before = len(store.rows(0))
        store.ask("GET", "/refused-1", key=None)
        store.ask("PUT", "/refused-2", raw=b"x", key="key-of-reader")
        rows = store.rows(before + 2)
        self.assertEqual(rows[before:], [ [ "NULL", "GET", "/refused-1", "401", "0" ], [ "reader", "PUT", "/refused-2", "403", "0" ] ])

    def test_log_of_broken_download(self):
        (store.dir / "big.bin").write_bytes(b"x" * 30_000_000)
        sock = store.raw(f"GET /files/big.bin HTTP/1.1\nHost: x\nX-Api-Key: {KEY}\n\n")
        sock.recv(1000)
        sock.close()
        rows = store.rows(1, "path = '/big.bin'")
        self.assertEqual(len(rows), 1)
        self.assertLess(int(rows[0][4]), 30_000_000)
        time.sleep(0.5)
        self.assertEqual(len(store.rows(1, "path = '/big.bin'")), 1)

    def test_names(self):
        for number, name in enumerate(('M\u00fcller "A" \\ Co', "a\nb\tc", "<b>'x'</b>", "\u65e5\u672c \U0001f600")):
            store.client(name, f"key-name-{number}", False)
            resp = store.web.get("/usage", headers={ "X-Api-Key": f"key-name-{number}" })
            self.assertEqual(json.loads(resp.body.decode("utf-8")), { "client": name, "requests": 0, "bytes": 0 })
            self.assertRegex(resp.headers["Content-Type"], re.compile("^application/json", re.I))


class Connections(unittest.TestCase):
    def test_slow_clients(self):
        (store.dir / "slow.bin").write_bytes(b"x" * 30_000_000)
        socks = []
        for i in range(6):
            socks.append(store.raw(f"GET /files/slow.bin HTTP/1.1\nHost: x\nX-Api-Key: {KEY}\n\n"))
            socks[-1].recv(1000)
            socks.append(store.raw(f"PUT /files/slow{i}.txt HTTP/1.1\nHost: x\nX-Api-Key: {KEY}\nContent-Length: 1000\n\nabc"))
        time.sleep(0.3)
        start = time.time()
        for _ in range(5):
            self.assertEqual(store.ask("GET", "/a.txt").status, 200)
        self.assertLess(time.time() - start, 2)
        for sock in socks:
            sock.close()

    def test_none_lost(self):
        for _ in range(5):
            for method, path, headers, key in (("GET", "/none", {}, KEY), ("GET", "/a.txt", {}, None), ("GET", "/a.txt", { "Range": "bytes=9999-" }, KEY), ("PUT", "/dir", {}, KEY),
                                               ("PUT", "/a.txt", {}, "key-of-reader"), ("DELETE", "/none", {}, KEY), ("POST", "/a.txt", {}, KEY)):
                store.ask(method, path, headers, key=key)
            store.web.get("/usage", headers={ "X-Api-Key": KEY })
        self.assertEqual(store.ask("GET", "/a.txt").status, 200)


class Failure(unittest.TestCase):
    def test_database_gone(self):
        own = Store()
        self.addCleanup(own.stop)
        (own.dir / "big.bin").write_bytes(b"x" * 20_000_000)
        sock = own.raw(f"GET /files/big.bin HTTP/1.1\nHost: x\nConnection: close\nX-Api-Key: {KEY}\n\n")
        size = len(sock.recv(1000))
        own.pg.halt()
        for path in ("/files/a.txt", "/files/none", "/usage"):
            self.assertEqual(own.web.get(path, headers={ "X-Api-Key": KEY }).status, 503, path)
        self.assertEqual(own.web.get("/health").status, 200)
        while data := sock.recv(1 << 20):
            size += len(data)
        self.assertGreater(size, 20_000_000)
        own.pg.start()
        for _ in range(20):
            resp = own.ask("GET", "/a.txt")
            if resp.status == 200:
                break
            time.sleep(0.25)
        self.assertEqual(resp.status, 200)
        self.assertEqual([ own.ask("GET", "/a.txt").status for _ in range(5) ], [ 200 ] * 5)
        self.assertEqual(own.web.get("/usage", headers={ "X-Api-Key": KEY }).status, 200)

    def test_old_tables_stay(self):
        """A second start with the same database keeps what is there, see the clients inserted before."""
        self.assertEqual(store.pg.sql("SELECT count(*) FROM information_schema.tables WHERE table_name IN ('clients', 'requests')", store.db), [ [ "2" ] ])
        columns = store.pg.sql("SELECT column_name, data_type, is_nullable FROM information_schema.columns WHERE table_name = 'requests' ORDER BY ordinal_position", store.db)
        self.assertEqual(columns, [ [ "id", "bigint", "NO" ], [ "client", "text", "YES" ], [ "method", "text", "NO" ], [ "path", "text", "NO" ], [ "status", "integer", "NO" ],
                                    [ "bytes", "bigint", "NO" ], [ "started_at", "timestamp with time zone", "NO" ] ])
