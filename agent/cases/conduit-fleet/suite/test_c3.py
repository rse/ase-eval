"""Favorites and comments."""

import unittest

from base import TIME, Conduit, parallel
from test_c1 import Base as Errors


def setUpModule():
    global api
    api = Conduit()


def tearDownModule():
    api.stop()


class Official(unittest.TestCase):
    def test_hurl_favorites(self):
        self.assertEqual(api.hurl("favorites"), "")

    def test_hurl_comments(self):
        self.assertEqual(api.hurl("comments"), "")

    def test_hurl_errors_articles(self):
        self.assertEqual(api.hurl("errors_articles"), "")

    def test_hurl_errors_comments(self):
        self.assertEqual(api.hurl("errors_comments"), "")

    def test_hurl_errors_authorization(self):
        self.assertEqual(api.hurl("errors_authorization"), "")


class Favorites(Errors):
    def test_favorites(self):
        (ann, a), (bob, b), (_, c) = (api.user() for _ in range(3))
        api.ask("POST", f"/profiles/{ann}/follow", None, b)
        old  = api.article(a, tagList=[ "fav" ])
        path = f"/articles/{old['slug']}"
        seen = lambda token=None: (lambda item: (item["favorited"], item["favoritesCount"]))(api.ask("GET", path, None, token).json()["article"])  # noqa: E731
        for method, token, expect in (("POST", b, (True, 1)), ("POST", b, (True, 1)), ("POST", c, (True, 2)), ("DELETE", b, (False, 1)), ("DELETE", b, (False, 1)), ("POST", b, (True, 2))):
            resp = api.ask(method, path + "/favorite", None, token)
            self.assertEqual(resp.status, 200)
            item = resp.json()["article"]
            self.assertEqual(item, { **old, "favorited": expect[0], "favoritesCount": expect[1], "author": { **old["author"], "following": token == b } })
        self.assertEqual((seen(), seen(a), seen(b), seen(c)), ((False, 2), (False, 2), (True, 2), (True, 2)))
        for query, token in ((f"author={ann}", b), (f"favorited={bob}", b), (f"favorited={bob}&author={ann}&tag=fav", b)):
            page = api.ask("GET", f"/articles?{query}", None, token).json()
            self.assertEqual((page["articlesCount"], page["articles"][0]["favorited"], page["articles"][0]["favoritesCount"]), (1, True, 2), query)
        item = api.ask("GET", "/articles/feed", None, b).json()["articles"][0]
        self.assertEqual((item["favorited"], item["favoritesCount"]), (True, 2))
        self.assertEqual(api.ask("GET", f"/articles?favorited={ann}").json()["articlesCount"], 0)
        self.assertEqual(api.ask("PUT", path, { "article": { "body": "x" } }, a).json()["article"]["favoritesCount"], 2)

    def test_at_the_same_time(self):
        users = [ api.user()[1] for _ in range(8) ]
        for _ in range(6):
            path  = f"/articles/{api.article(users[0])['slug']}"
            found = parallel([ lambda token=token: api.ask("POST", path + "/favorite", None, token) for token in users * 2 ])
            self.assertEqual({ resp.status for resp in found }, { 200 })
            self.assertEqual(api.ask("GET", path).json()["article"]["favoritesCount"], 8)
            found = parallel([ lambda token=token: api.ask("DELETE", path + "/favorite", None, token) for token in users[:5] * 2 ])
            self.assertEqual({ resp.status for resp in found }, { 200 })
            self.assertEqual(api.ask("GET", path).json()["article"]["favoritesCount"], 3)

    def test_deleted_article(self):
        (ann, a), (bob, b) = api.user(), api.user()
        path = f"/articles/{api.article(a, 'To be deleted', tagList=[ 'x' ])['slug']}"
        api.ask("POST", path + "/favorite", None, b)
        api.ask("POST", path + "/comments", { "comment": { "body": "x" } }, b)
        self.assertEqual(api.ask("DELETE", path, None, a).status, 204)
        self.assertEqual(api.ask("GET", path + "/comments").status, 404)
        self.assertEqual(api.ask("GET", f"/articles?favorited={bob}").json(), { "articles": [], "articlesCount": 0 })
        api.article(a, "To be deleted")
        self.assertEqual(api.ask("GET", path + "/comments").json(), { "comments": [] })
        self.assertEqual(api.ask("GET", path).json()["article"]["favoritesCount"], 0)


class Comments(Errors):
    def test_comments(self):
        (ann, a), (bob, b) = api.user(), api.user()
        api.ask("POST", f"/profiles/{bob}/follow", None, a)
        path  = f"/articles/{api.article(a)['slug']}/comments"
        made  = [ api.ask("POST", path, { "comment": { "body": f"Comment {i}" } }, b if i % 2 else a).json()["comment"] for i in range(5) ]
        self.assertRegex(made[0]["createdAt"], TIME)
        self.assertIsInstance(made[0]["id"], int)
        found = api.ask("GET", path).json()["comments"]
        self.assertEqual(found, made[::-1])
        found = api.ask("GET", path, None, a).json()["comments"]
        self.assertEqual([ (item["author"]["username"], item["author"]["following"]) for item in found[:2] ], [ (ann, False), (bob, True) ])

    def test_delete(self):
        (_, a), (_, b) = api.user(), api.user()
        one, two = (f"/articles/{api.article(a)['slug']}/comments" for _ in range(2))
        number   = api.ask("POST", one, { "comment": { "body": "x" } }, b).json()["comment"]["id"]
        self.failed(api.ask("DELETE", f"{one}/{number}", None, a), 403, comment="forbidden")
        self.failed(api.ask("DELETE", f"{two}/{number}", None, b), 404, comment="not found")
        self.failed(api.ask("DELETE", f"{two}/{number}", None, a), 404, comment="not found")
        self.failed(api.ask("DELETE", f"/articles/none/comments/{number}", None, b), 404, article="not found")
        self.assertEqual(api.ask("DELETE", f"{one}/{number}", None, b).status, 204)
        self.failed(api.ask("DELETE", f"{one}/{number}", None, b), 404, comment="not found")
        for body in ({}, { "body": None }, { "body": "  " }):
            self.failed(api.ask("POST", one, { "comment": body }, b), 422, body="can't be blank")

    def test_number_of_queries(self):
        users = [ api.user()[1] for _ in range(12) ]
        small, large = (f"/articles/{api.article(users[0])['slug']}/comments" for _ in range(2))
        for i in range(62):
            api.ask("POST", small if i < 2 else large, { "comment": { "body": str(i) } }, users[i % 12])
        few, _     = api.statements(lambda: api.ask("GET", small, None, users[0]))
        many, resp = api.statements(lambda: api.ask("GET", large, None, users[0]))
        self.assertEqual(len(resp.json()["comments"]), 60)
        self.assertGreater(few, 0)
        self.assertLessEqual(many, few + 8)
        for i in range(40):
            path = f"/articles/{api.article(users[i % 12], tagList=[ f'n{i}' ])['slug']}/favorite"
            for token in users[:i % 4]:
                api.ask("POST", path, None, token)
        few, _     = api.statements(lambda: api.ask("GET", "/articles?limit=2", None, users[0]))
        many, resp = api.statements(lambda: api.ask("GET", "/articles?limit=40", None, users[0]))
        self.assertEqual(len(resp.json()["articles"]), 40)
        self.assertLessEqual(many, few + 8)
