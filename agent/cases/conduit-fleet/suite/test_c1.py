"""Users and profiles."""

import base64
import hashlib
import hmac
import json
import time
import unittest

from base import FAST, PROJECT, SECRET, TREE, Conduit, dependencies, maven_verify, parallel


def setUpModule():
    global api
    api = Conduit()


def tearDownModule():
    api.stop()


def jwt(head: dict, claims: dict, secret: str = SECRET) -> str:
    part  = lambda data: base64.urlsafe_b64encode(data).rstrip(b"=").decode()  # noqa: E731
    text  = part(json.dumps(head).encode()) + "." + part(json.dumps(claims).encode())
    return text + "." + (part(hmac.new(secret.encode(), text.encode(), hashlib.sha256).digest()) if head["alg"] != "none" else "")


def claims_of(token: str) -> dict:
    part = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


class Official(unittest.TestCase):
    def test_hurl_auth(self):
        self.assertEqual(api.hurl("auth"), "")

    def test_hurl_errors_auth(self):
        self.assertEqual(api.hurl("errors_auth"), "")

    def test_hurl_profiles(self):
        self.assertEqual(api.hurl("profiles"), "")

    def test_hurl_errors_profiles(self):
        self.assertEqual(api.hurl("errors_profiles"), "")


class Base(unittest.TestCase):
    def failed(self, resp, status: int, **errors):
        self.assertEqual((resp.status, resp.json()), (status, { "errors": { key: [ value ] for key, value in errors.items() } }))


class Users(Base):
    def test_all_errors(self):
        blank = "can't be blank"
        self.failed(api.ask("POST", "/users", { "user": {} }), 422, username=blank, email=blank, password=blank)
        self.failed(api.ask("POST", "/users", { "user": { "username": " ", "email": None, "password": "short" } }), 422,
                    username=blank, email=blank, password="is too short (minimum is 8 characters)")
        self.failed(api.ask("POST", "/users", { "user": { "username": "x", "email": "a b@", "password": "        " } }), 422, email="is invalid", password=blank)

    def test_unique(self):
        name, _ = api.user()
        taken   = "has already been taken"
        new     = lambda username, email: api.ask("POST", "/users", { "user": { "username": username, "email": email, "password": "password123" } })  # noqa: E731
        self.failed(new(name.upper(), f"{name.upper()}@TEST.org"), 409, username=taken, email=taken)
        self.failed(new("fresh-name", f"{name.upper()}@test.org"), 409, email=taken)
        self.failed(new(name, "no-address"), 422, email="is invalid")
        other, token = api.user()
        self.failed(api.ask("PUT", "/user", { "user": { "username": name, "bio": "lost" } }, token), 409, username=taken)
        self.assertIsNone(api.ask("GET", "/user", token=token).json()["user"]["bio"])
        self.assertEqual(api.ask("PUT", "/user", { "user": { "username": other, "email": f"{other}@test.org" } }, token).status, 200)

    def test_unique_at_the_same_time(self):
        for number in range(8):
            found = parallel([ lambda i=i: api.ask("POST", "/users", { "user": { "username": f"race{number}", "email": f"race{number}-{i}@x.org", "password": "password123" } }) for i in range(8) ])
            self.assertEqual(sorted(resp.status for resp in found), [ 201 ] + [ 409 ] * 7)
            found = parallel([ lambda i=i: api.ask("POST", "/users", { "user": { "username": f"mail{number}-{i}", "email": f"mail{number}@x.org", "password": "password123" } }) for i in range(8) ])
            self.assertEqual(sorted(resp.status for resp in found), [ 201 ] + [ 409 ] * 7)
            for resp in found:
                if resp.status == 409:
                    self.failed(resp, 409, email="has already been taken")

    def test_change_at_the_same_time(self):
        """Without a password to hash, these requests meet much closer."""
        users = [ api.user() for _ in range(8) ]
        for number in range(25):
            for field, value in (("username", f"wanted{number}"), ("email", f"wanted{number}@x.org")):
                found = parallel([ lambda token=token: api.ask("PUT", "/user", { "user": { field: value } }, token) for _, token in users ])
                self.assertEqual(sorted(resp.status for resp in found), [ 200 ] + [ 409 ] * 7)

    def test_passwords(self):
        name, token = api.user()
        login       = lambda password: api.ask("POST", "/users/login", { "user": { "email": f"{name}@test.org", "password": password } }).status  # noqa: E731
        self.assertEqual((login("password123"), login("Password123"), login("password1234")), (200, 401, 401))
        self.failed(api.ask("POST", "/users/login", { "user": { "email": "nobody@test.org", "password": "password123" } }), 401, credentials="invalid")
        for password in ("x" * 100, "\u00e4" * 50):
            self.assertEqual(api.ask("PUT", "/user", { "user": { "password": password } }, token).status, 200)
            self.assertEqual((login(password), login(password[:-1] + "y"), login(password + "z"), login("password123")), (200, 401, 401, 401))
        text = api.ask("GET", "/user", token=token).text + json.dumps(claims_of(token))
        self.assertNotRegex(text, r"\$2[aby]\$|password")

    def test_token_outlives_changes(self):
        name, token = api.user()
        resp = api.ask("PUT", "/user", { "user": { "username": name + "-new", "email": f"{name}-new@test.org" } }, token)
        self.assertEqual(resp.status, 200)
        self.assertEqual(api.ask("GET", "/user", token=token).json()["user"]["username"], name + "-new")
        self.assertEqual(api.ask("GET", f"/profiles/{name}").status, 404)

    def test_unknown_keys(self):
        _, token = api.user()
        self.assertEqual(api.ask("PUT", "/user", { "user": { "bio": "x", "token": "y", "id": 1, "nice": True }, "more": 1 }, token).json()["user"]["bio"], "x")


class Tokens(Base):
    def test_wrong_tokens(self):
        name, token = api.user()
        claims      = claims_of(token)
        head        = { "alg": "HS256", "typ": "JWT" }
        self.assertEqual(api.ask("GET", "/user", token=jwt(head, claims)).status, 200)
        self.assertAlmostEqual(claims["exp"] - time.time(), 24 * 3600, delta=120)
        wrong = [ jwt(head, claims, "another-secret-another-secret-0123456789"), jwt({ "alg": "none" }, claims), jwt(head, { **claims, "exp": int(time.time()) - 3600 }),
                  token[:-3] + ("aaa" if token[-3:] != "aaa" else "bbb"), token.split(".")[0] + "." + token.split(".")[1], "x", "a.b.c" ]
        for bad in wrong:
            with self.subTest(bad[:50]):
                self.failed(api.ask("GET", "/user", token=bad), 401, token="is invalid")
                self.failed(api.ask("GET", f"/profiles/{name}", token=bad), 401, token="is invalid")
        for header in (f"Bearer {token}", token, "Token"):
            with self.subTest(header[:10]):
                self.failed(api.web.get("/api/user", headers={ "Authorization": header }), 401, token="is invalid")
        self.failed(api.ask("PUT", "/user", { "user": { "email": "" } }), 401, token="is missing")


class Profiles(Base):
    def test_follow(self):
        (ann, token), (bob, other) = api.user(), api.user()
        path     = f"/profiles/{bob}"
        api.ask("PUT", "/user", { "user": { "bio": "About Bob", "image": "b.png" } }, other)
        profile  = lambda following: (200, { "profile": { "username": bob, "bio": "About Bob", "image": "b.png", "following": following } })  # noqa: E731
        answer   = lambda *call: (lambda resp: (resp.status, resp.json()))(api.ask(*call))  # noqa: E731
        for method, expect in (("POST", True), ("POST", True), ("DELETE", False), ("DELETE", False), ("POST", True)):
            self.assertEqual(answer(method, path + "/follow", None, token), profile(expect))
            self.assertEqual(answer("GET", path, None, token), profile(expect))
            self.assertEqual(answer("GET", path), profile(False))
        self.assertEqual(api.ask("GET", f"/profiles/{ann}", token=other).json()["profile"]["following"], False)

    def test_follow_at_the_same_time(self):
        for _ in range(8):
            (_, token), (bob, _) = api.user(), api.user()
            self.assertEqual({ resp.status for resp in parallel([ lambda: api.ask("POST", f"/profiles/{bob}/follow", None, token) ] * 6) }, { 200 })


class Project(unittest.TestCase):
    def test_no_new_dependencies(self):
        self.assertEqual(dependencies(PROJECT / "pom.xml"), dependencies(TREE / "pom.xml"))

    @unittest.skipIf(FAST, "slow")
    def test_build(self):
        code, errors, tests = maven_verify()
        self.assertEqual(code, 0, errors)
        self.assertGreater(tests, 2)
