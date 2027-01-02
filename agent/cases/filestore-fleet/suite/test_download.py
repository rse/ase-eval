"""Downloads: their headers, preconditions, and ranges, also in comparison with the servlet of Tomcat."""

import email.utils
import os
import random
import unittest

from base import STAMP, Store, parts, quote, tag_of


def setUpModule():
    global store
    store = Store()


def tearDownModule():
    store.stop()


def date(offset: int = 0) -> str:
    return email.utils.formatdate(STAMP + offset, usegmt=True)


class Download(unittest.TestCase):
    def check(self, resp, status: int, data: bytes, **headers):
        self.assertEqual(resp.status, status, resp)
        self.assertEqual(resp.body, data)
        for key, value in headers.items():
            self.assertEqual(resp.headers[key.replace("_", "-")], value, key)

    def test_headers(self):
        for path, kind in { "a.txt": "text/plain", "dir/b.bin": "application/octet-stream", "dir/c.html": "text/html", "empty.txt": "text/plain",
                            "noext": "application/octet-stream", "one.json": "application/json", "dir/sub/gr\u00fc\u00dfe & co.txt": "text/plain" }.items():
            with self.subTest(path):
                data   = (store.dir / path).read_bytes()
                expect = { "ETag": tag_of(data), "Last_Modified": date(), "Content_Length": str(len(data)), "Accept_Ranges": "bytes" }
                for method in ("GET", "HEAD"):
                    resp = store.ask(method, "/" + quote(path))
                    self.check(resp, 200, data if method == "GET" else b"", **expect)
                    self.assertEqual(resp.headers["Content-Type"].split(";")[0], kind)

    def test_head_ignores_range(self):
        self.check(store.ask("HEAD", "/a.txt", { "Range": "bytes=0-4" }), 200, b"", Content_Length="1000", Content_Range=None)

    def test_not_found(self):
        (store.dir / ".secret").write_text("x")
        (store.dir / "dir/.hidden").mkdir(exist_ok=True)
        (store.dir / "dir/.hidden/x.txt").write_text("x")
        for path in ("/none.txt", "/none/a.txt", "/dir", "/dir/", "/", "", "/a.txt/b", "/.secret", "/dir/.hidden/x.txt", "/%2esecret"):
            for method in ("GET", "HEAD"):
                with self.subTest(path, method=method):
                    self.assertEqual(store.ask(method, path).status, 404)
        for method in ("PUT", "DELETE"):
            for path in ("/.secret", "/dir/.hidden/x.txt", "/.new"):
                with self.subTest(path, method=method):
                    self.assertEqual(store.ask(method, path, raw=b"y" if method == "PUT" else None).status, 404)
        self.assertEqual((store.dir / ".secret").read_text(), "x")
        self.assertFalse((store.dir / ".new").exists())

    def test_ways_out(self):
        outside = store.dir.parent / "outside"
        outside.mkdir(exist_ok=True)
        (outside / "x.txt").write_text("x")
        for link, target in (("link.txt", outside / "x.txt"), ("out", outside)):
            if not (store.dir / link).is_symlink():
                os.symlink(target, store.dir / link)
        for path in ("/link.txt", "/out/x.txt"):
            for method in ("GET", "HEAD", "PUT", "DELETE"):
                with self.subTest(path, method=method):
                    self.assertEqual(store.ask(method, path, raw=b"y" if method == "PUT" else None).status, 404)
        self.assertEqual(store.ask("PUT", "/out/new.txt", raw=b"y").status, 404)
        self.assertEqual(sorted(os.listdir(outside)), [ "x.txt" ])
        self.assertEqual((outside / "x.txt").read_text(), "x")
        for path in ("/../outside/x.txt", "/..%2foutside%2fx.txt", "/%2e%2e/outside/x.txt", "/dir/%2e%2e/%2e%2e/outside/x.txt", "/..%5coutside", "/a.txt%00"):
            with self.subTest(path):
                self.assertIn(store.ask("GET", path).status, (400, 404))

    def test_single_ranges(self):
        data = (store.dir / "a.txt").read_bytes()
        for spec, first, last in (("0-0", 0, 0), ("0-4", 0, 4), ("990-", 990, 999), ("-5", 995, 999), ("-5000", 0, 999), ("990-5000", 990, 999), ("999-999", 999, 999),
                                  ("0-99999999999999999999999", 0, 999), ("0-", 0, 999)):
            with self.subTest(spec):
                self.check(store.ask("GET", "/a.txt", { "Range": f"bytes={spec}" }), 206, data[first:last + 1], Content_Range=f"bytes {first}-{last}/1000",
                           Content_Length=str(last - first + 1), ETag=tag_of(data), Last_Modified=date())

    def test_several_ranges(self):
        data = (store.dir / "a.txt").read_bytes()
        for spec, expect in (("0-4,10-14", [ (0, 4), (10, 14) ]), ("500-599, 0-0, -1", [ (500, 599), (0, 0), (999, 999) ]), ("0-4,5-9", [ (0, 4), (5, 9) ]),
                             ("0-4,2000-,10-14", [ (0, 4), (10, 14) ]), (",".join(f"{i}0-{i}5" for i in range(1, 11)), [ (i * 10, i * 10 + 5) for i in range(1, 11) ])):
            with self.subTest(spec):
                resp = store.ask("GET", "/a.txt", { "Range": f"bytes={spec}" })
                self.assertEqual(resp.status, 206, resp)
                self.assertEqual(resp.headers["ETag"], tag_of(data))
                self.assertIsNone(resp.headers["Content-Range"])
                self.assertEqual(parts(resp), [ ("text/plain", f"bytes {first}-{last}/1000", data[first:last + 1]) for first, last in expect ])

    def test_one_left(self):
        data = (store.dir / "a.txt").read_bytes()
        self.check(store.ask("GET", "/a.txt", { "Range": "bytes=1000-,5-9,-0" }), 206, data[5:10], Content_Range="bytes 5-9/1000")

    def test_none_left(self):
        for path, spec in (("/a.txt", "1000-"), ("/a.txt", "1000-2000,3000-"), ("/a.txt", "-0"), ("/empty.txt", "0-")):
            with self.subTest(path + " " + spec):
                resp = store.ask("GET", path, { "Range": f"bytes={spec}" })
                self.assertEqual(resp.status, 416)
                self.assertEqual(resp.headers["Content-Range"], "bytes */" + ("1000" if path == "/a.txt" else "0"))

        #   satisfiable by RFC 9110, section 14.1.2, but no "Content-Range" can tell it, and Tomcat answers 416
        self.assertIn(store.ask("GET", "/empty.txt", { "Range": "bytes=-5" }).status, (200, 416))

    def test_ignored_ranges(self):
        data = (store.dir / "a.txt").read_bytes()
        for value in ("lines=0-4", "bytes", "bytes=", "bytes=a-b", "bytes=5-4", "bytes=-", "bytes=1-2-3", "bytes=0-4;5-9", "bytes=0-4,x", "bytes=0-10,10-20", "bytes=0-4,0-4",
                      "bytes=-10,990-", "bytes=" + ",".join(f"{i}0-{i}5" for i in range(1, 12)), "bytes=+1-5", "0-4"):
            with self.subTest(value):
                self.check(store.ask("GET", "/a.txt", { "Range": value }), 200, data, Content_Range=None)

    def test_if_range(self):
        data = (store.dir / "a.txt").read_bytes()
        for value, good in ((tag_of(data), True), ("W/" + tag_of(data), False), ('"other"', False), (date(), True), (date(1), False), (date(-1), False), ("nonsense", False)):
            with self.subTest(value):
                resp = store.ask("GET", "/a.txt", { "Range": "bytes=0-4", "If-Range": value })
                self.check(resp, 206 if good else 200, data[:5] if good else data)

    def test_preconditions(self):
        data  = (store.dir / "a.txt").read_bytes()
        tag   = tag_of(data)
        early = date(-10)
        late  = date(10)
        for headers, status in (
                ({ "If-None-Match": tag }, 304), ({ "If-None-Match": "W/" + tag }, 304), ({ "If-None-Match": f'"x", {tag}' }, 304), ({ "If-None-Match": "*" }, 304),
                ({ "If-None-Match": '"x"' }, 200), ({ "If-None-Match": '"x"', "If-Modified-Since": late }, 200), ({ "If-None-Match": tag, "If-Modified-Since": early }, 304),
                ({ "If-None-Match": f'"a,b",{tag}' }, 304), ({ "If-None-Match": f'"{tag[1:-1]}x"' }, 200),
                ({ "If-Modified-Since": date() }, 304), ({ "If-Modified-Since": early }, 200), ({ "If-Modified-Since": late }, 304), ({ "If-Modified-Since": "yesterday" }, 200),
                ({ "If-Match": tag }, 200), ({ "If-Match": "W/" + tag }, 412), ({ "If-Match": '"x"' }, 412), ({ "If-Match": "*" }, 200), ({ "If-Match": f'"x" , {tag}' }, 200),
                ({ "If-Match": tag, "If-Unmodified-Since": early }, 200), ({ "If-Unmodified-Since": early }, 412), ({ "If-Unmodified-Since": date() }, 200),
                ({ "If-Unmodified-Since": "nonsense" }, 200), ({ "If-Match": '"x"', "If-None-Match": tag }, 412), ({ "If-Match": tag, "If-None-Match": tag }, 304),
                ({ "If-None-Match": tag, "Range": "bytes=0-4" }, 304), ({ "If-Match": '"x"', "Range": "bytes=0-4" }, 412), ({ "If-None-Match": tag, "Range": "bytes=5000-" }, 304)):
            for method in ("GET", "HEAD"):
                with self.subTest(str(headers), method=method):
                    resp = store.ask(method, "/a.txt", headers)
                    self.assertEqual(resp.status, status)
                    if status == 304:
                        self.assertEqual((resp.headers["ETag"], resp.body), (tag, b""))

    def test_several_header_lines(self):
        """A list can be spread over several lines of a header."""
        tag  = tag_of((store.dir / "a.txt").read_bytes())
        sock = store.raw(f'GET /files/a.txt HTTP/1.1\nHost: x\nX-Api-Key: key-of-writer\nConnection: close\nIf-None-Match: "x"\nIf-None-Match: {tag}\n\n')
        self.assertIn(b" 304 ", sock.recv(100))
        sock.close()

    def test_same_as_tomcat(self):
        """Random requests, whose answer is the same as the one of the servlet of Tomcat."""
        rand = random.Random(20261229)
        for number in range(400):
            path    = rand.choice([ "/a.txt", "/dir/b.bin", "/noext", "/one.json", "/dir/c.html", "/none.txt" ])
            file    = store.dir / path[1:]
            data    = file.read_bytes() if file.exists() else b"x"
            tags    = [ tag_of(data), tag_of(data), "W/" + tag_of(data), '"x"', f'"x", {tag_of(data)}', '"x", "y"', "*" ]
            dates   = [ date(), date(-100), date(100) ]
            headers = {}
            for name, values, often in (("If-Match", tags, 0.25), ("If-None-Match", tags, 0.3), ("If-Modified-Since", dates, 0.3), ("If-Unmodified-Since", dates, 0.3)):
                if rand.random() < often:
                    headers[name] = rand.choice(values)
            if rand.random() < 0.6:
                cuts = sorted(rand.sample(range(len(data) + 1), min(len(data), 2 * rand.choice([ 1, 1, 1, 2, 3 ])) // 2 * 2))
                spec = [ f"{first}-{last - 1}" for first, last in zip(cuts[::2], cuts[1::2]) ]
                if len(spec) == 1:
                    spec = [ rand.choice([ spec[0], spec[0].split("-")[0] + "-", f"-{rand.randint(1, len(data) * 2)}", f"{len(data) + 5}-" ]) ]
                if spec:
                    rand.shuffle(spec)
                    headers["Range"] = "bytes=" + ",".join(spec)
                    if rand.random() < 0.3:
                        headers["If-Range"] = rand.choice([ tag_of(data), '"x"', date(), date(-100) ])
            method = rand.choice([ "GET", "GET", "GET", "HEAD" ])

            #   Tomcat evaluates preconditions also without a file, unlike RFC 9110, section 13.2.1
            if not file.exists():
                headers = {}
            if method == "HEAD":
                headers.pop("Range", None)
            with self.subTest(f"{number}: {method} {path} {headers}"):
                own, other = store.ask(method, path, headers), store.tomcat(method, path, headers)
                self.assertEqual(own.status, other.status)
                if own.status in (200, 206):
                    for name in ("ETag", "Last-Modified", "Content-Range"):
                        self.assertEqual(own.headers[name], other.headers[name], name)
                    if (own.headers["Content-Type"] or "").startswith("multipart/"):
                        self.assertEqual([ part[1:] for part in parts(own) ], [ part[1:] for part in parts(other) ])
                    else:
                        self.assertEqual(own.body, other.body)
                        self.assertEqual(own.headers["Content-Length"], other.headers["Content-Length"])
