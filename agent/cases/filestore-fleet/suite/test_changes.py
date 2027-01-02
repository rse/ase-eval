"""Uploads and deletions, also at the same time, and large files."""

import hashlib
import os
import pathlib
import threading
import time
import unittest

from base import KEY, STAMP, Client, Store, parallel, tag_of


def setUpModule():
    global store
    store = Store(heap="128m")


def tearDownModule():
    store.stop()


def listing() -> list[str]:
    return sorted(str(path.relative_to(store.dir)) for path in store.dir.rglob("*"))


class Changes(unittest.TestCase):
    def test_upload(self):
        for path, raw, status in (("/new.txt", b"first", 201), ("/new.txt", b"second", 204), ("/dir/new.bin", bytes(range(256)) * 100, 201), ("/leer.txt", b"", 201)):
            resp = store.ask("PUT", path, raw=raw)
            self.assertEqual((resp.status, resp.headers["ETag"]), (status, tag_of(raw)), path)
            self.assertEqual((store.dir / path[1:]).read_bytes(), raw)
            other = store.tomcat("PUT", path, raw=raw)
            self.assertEqual(other.status, status)
            resp = store.ask("GET", path)
            self.assertEqual((resp.status, resp.body, resp.headers["ETag"]), (200, raw, tag_of(raw)))

    def test_refused_uploads(self):
        before = listing()
        for path in ("/none/x.txt", "/dir", "/dir/sub"):
            self.assertEqual(store.ask("PUT", path, raw=b"x").status, 409, path)
        self.assertEqual(store.ask("PUT", "/a.txt", { "Content-Range": "bytes 0-0/1000" }, raw=b"x").status, 400)
        self.assertEqual(listing(), before)

    def test_delete(self):
        store.ask("PUT", "/gone.txt", raw=b"x")
        self.assertEqual(store.ask("DELETE", "/gone.txt").status, 204)
        self.assertFalse((store.dir / "gone.txt").exists())
        for path in ("/gone.txt", "/dir", "/none/x"):
            self.assertEqual(store.ask("DELETE", path).status, 404, path)
        self.assertTrue((store.dir / "dir").exists())

    def test_preconditions(self):
        store.ask("PUT", "/pre.txt", raw=b"x")
        for method in ("PUT", "DELETE"):
            for headers in ({ "If-Match": '"y"' }, { "If-Match": "W/" + tag_of(b"x") }, { "If-None-Match": "*" }, { "If-None-Match": tag_of(b"x") },
                            { "If-None-Match": "W/" + tag_of(b"x") }, { "If-Unmodified-Since": "Tue, 14 Nov 2023 22:13:20 GMT" }):
                with self.subTest(str(headers), method=method):
                    self.assertEqual(store.ask(method, "/pre.txt", headers, raw=b"z" if method == "PUT" else None).status, 412)
                    self.assertEqual((store.dir / "pre.txt").read_bytes(), b"x")
        self.assertEqual(store.ask("PUT", "/none.txt", { "If-Match": "*" }, raw=b"z").status, 412)
        self.assertFalse((store.dir / "none.txt").exists())
        self.assertEqual(store.ask("PUT", "/pre.txt", { "If-Modified-Since": "Tue, 14 Nov 2023 22:13:20 GMT", "If-Match": tag_of(b"x") }, raw=b"z").status, 204)
        self.assertEqual(store.ask("DELETE", "/pre.txt", { "If-Match": tag_of(b"z") }).status, 204)

    def test_changed_by_others(self):
        path = store.dir / "other.txt"
        for raw in (b"aaaa", b"bbbb", b"cccccc"):
            path.write_bytes(raw)
            resp = store.ask("GET", "/other.txt")
            self.assertEqual((resp.body, resp.headers["ETag"]), (raw, tag_of(raw)))
            time.sleep(0.02)
        for raw in (b"dddd", b"eeee"):
            temp = store.dir.parent / "temp.txt"
            temp.write_bytes(raw)
            os.utime(temp, (STAMP, STAMP))
            os.replace(temp, path)
            resp = store.ask("GET", "/other.txt")
            self.assertEqual((resp.body, resp.headers["ETag"]), (raw, tag_of(raw)))

    def test_broken_upload(self):
        store.ask("PUT", "/keep.txt", raw=b"keep")
        before = listing()
        for path in ("/keep.txt", "/fresh.txt"):
            for head, body in (("Content-Length: 100000", b"x" * 50_000), ("Transfer-Encoding: chunked", b"c350\r\n" + b"x" * 50_000 + b"\r\n")):
                sock = store.raw(f"PUT /files{path} HTTP/1.1\nHost: x\nX-Api-Key: {KEY}\n{head}\n\n")
                sock.sendall(body)
                time.sleep(0.2)
                sock.close()
        for _ in range(50):
            time.sleep(0.1)
            if listing() == before:
                break
        self.assertEqual(listing(), before)
        self.assertEqual((store.dir / "keep.txt").read_bytes(), b"keep")

    def test_lost_update(self):
        for number in range(12):
            bodies = [ f"{number} {i}".encode() * 2000 for i in range(8) ]
            for path, headers, good in ((f"/race{number}.txt", { "If-None-Match": "*" }, 201), (f"/race{number}.txt", None, 204)):
                headers = headers or { "If-Match": tag_of((store.dir / path[1:]).read_bytes()) }

                #   the same bytes again would leave the tag as it is, so that two requests can succeed
                bodies  = [ raw + str(good).encode() for raw in bodies ]
                found   = parallel([ lambda raw=raw: store.ask("PUT", path, headers, raw=raw) for raw in bodies ])
                self.assertEqual(sorted(resp.status for resp in found), [ good ] + [ 412 ] * 7)
                winner  = [ resp.status for resp in found ].index(good)
                self.assertEqual((store.dir / path[1:]).read_bytes(), bodies[winner])
                self.assertEqual(found[winner].headers["ETag"], tag_of(bodies[winner]))

    def test_no_mixture(self):
        bodies = { tag_of(raw): raw for raw in (bytes([ 65 + i ]) * (300_000 + i % 2 * 1000) for i in range(6)) }
        store.ask("PUT", "/mix.bin", raw=b"A" * 300_000)
        end, wrong, seen = time.time() + 5, [], set()

        def write():
            while time.time() < end:
                for raw in bodies.values():
                    store.ask("PUT", "/mix.bin", raw=raw)

        def read():
            while time.time() < end:
                resp = store.ask("GET", "/mix.bin")
                seen.add(resp.headers["ETag"])
                if resp.status != 200 or tag_of(resp.body) != resp.headers["ETag"] or int(resp.headers["Content-Length"]) != len(resp.body):
                    wrong.append((resp.status, resp.headers["ETag"], len(resp.body)))
        threads = [ threading.Thread(target=write), *(threading.Thread(target=read) for _ in range(4)) ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(wrong, [])
        self.assertGreater(len(seen), 2)


class Large(unittest.TestCase):
    SIZE = 300 * 1024 * 1024

    def test_large(self):
        path, block = store.dir / "large.bin", bytes(range(256)) * 4096
        digest      = hashlib.sha256()
        with open(path, "wb") as out:
            for _ in range(self.SIZE // len(block)):
                out.write(block)
                digest.update(block)
        tag   = f'"{digest.hexdigest()}"'
        sizes = [ 0, 0, 0 ]

        def load(i: int):
            sock = store.raw(f"GET /files/large.bin HTTP/1.1\nHost: x\nConnection: close\nX-Api-Key: {KEY}\n\n")
            while data := sock.recv(1 << 20):
                sizes[i] += len(data)
        parallel([ lambda i=i: load(i) for i in range(3) ])
        for size in sizes:
            self.assertGreater(size, self.SIZE)
            self.assertLess(size, self.SIZE + 2000)
        resp = store.ask("GET", "/large.bin", { "Range": f"bytes={self.SIZE - 10}-" })
        self.assertEqual((resp.status, resp.body, resp.headers["ETag"]), (206, block[-10:], tag))
        half = self.SIZE // 2
        resp = store.ask("GET", "/large.bin", { "Range": f"bytes=0-{half - 1},{half}-{half + 9}" }) if store.app else None
        self.assertEqual(resp.status, 206)
        self.assertGreater(len(resp.body), half)
        del resp
        with open(path, "rb") as data:
            resp = Client(store.app.port).request("PUT", "/files/copy.bin", raw=data, headers={ "X-Api-Key": KEY, "Content-Length": str(self.SIZE) }, timeout=120)
        self.assertEqual((resp.status, resp.headers["ETag"]), (201, tag))
        self.assertEqual((store.dir / "copy.bin").stat().st_size, self.SIZE)
        (store.dir / "copy.bin").unlink()
        path.unlink()
