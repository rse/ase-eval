"""Articles, tags, and the feed."""

import time
import unittest

from base import TIME, Conduit, parallel
from test_c1 import Base as Errors


def setUpModule():
    global api
    api = Conduit()


def tearDownModule():
    api.stop()


class Official(unittest.TestCase):
    def test_hurl_articles(self):
        self.assertEqual(api.hurl("articles"), "")

    def test_hurl_feed(self):
        self.assertEqual(api.hurl("feed"), "")

    def test_hurl_pagination(self):
        self.assertEqual(api.hurl("pagination"), "")

    def test_hurl_tags(self):
        self.assertEqual(api.hurl("tags"), "")


class Articles(Errors):
    def test_slugs(self):
        _, token = api.user()
        for title, slug in (("  Hello,   World! ", "hello-world"), ("\u00dcber 100% -- Gr\u00fc\u00dfe", "\u00fcber-100-gr\u00fc\u00dfe"), ("\u65e5\u672c\u8a9e 1", "\u65e5\u672c\u8a9e-1"), ("a_b/c", "a-b-c")):
            self.assertEqual(api.article(token, title)["slug"], slug)
        for title, start in (("hello world", "hello-world-"), ("!?", ""), ("Feed", "feed-")):
            slug = api.article(token, title)["slug"]
            self.assertRegex(slug, rf"^{start}-?[0-9a-f]{{8}}$")
            self.assertEqual(api.ask("GET", f"/articles/{slug}").json()["article"]["title"], title)

    def test_slugs_at_the_same_time(self):
        _, token = api.user()
        for number in range(6):
            found = parallel([ lambda: api.article(token, f"Same Title {number}")["slug"] ] * 8)
            self.assertEqual({ type(slug) for slug in found }, { str }, found)
            self.assertEqual(len(set(found)), 8, found)
            self.assertIn(f"same-title-{number}", found)

    def test_errors(self):
        _, token = api.user()
        blank    = "can't be blank"
        self.failed(api.ask("POST", "/articles", { "article": {} }, token), 422, title=blank, description=blank, body=blank)
        self.failed(api.ask("POST", "/articles", { "article": { "title": "x", "description": " ", "body": "x", "tagList": [ "a", " " ] } }, token), 422, description=blank, tagList=blank)
        slug = api.article(token)["slug"]
        self.failed(api.ask("PUT", f"/articles/{slug}", { "article": { "title": None, "body": "" } }, token), 422, title=blank, body=blank)
        self.failed(api.ask("PUT", f"/articles/{slug}", { "article": { "tagList": None } }, token), 422, tagList=blank)

    def test_change(self):
        _, token = api.user()
        old      = api.article(token, "First Title", tagList=[ "z", "a", "z", "m" ])
        self.assertEqual(old["tagList"], [ "z", "a", "m" ])
        for key in ("createdAt", "updatedAt"):
            self.assertRegex(old[key], TIME)
        new = api.ask("PUT", "/articles/first-title", { "article": { "title": "Second Title", "tagList": [ "b", "a" ] } }, token).json()["article"]
        self.assertEqual(new, { **old, "title": "Second Title", "slug": "second-title", "tagList": [ "b", "a" ], "updatedAt": new["updatedAt"] })
        self.assertGreater(new["updatedAt"], old["updatedAt"])
        self.assertEqual(api.ask("GET", "/articles/first-title").status, 404)
        self.assertEqual(api.ask("GET", "/articles/second-title").json()["article"], new)
        last = new["updatedAt"]
        for _ in range(5):
            now = api.ask("PUT", "/articles/second-title", { "article": { "body": "x" } }, token).json()["article"]["updatedAt"]
            self.assertGreater(now, last)
            last = now

    def test_slug_stays(self):
        _, token = api.user()
        api.article(token, "Kept Title")
        slug = api.article(token, "Kept Title")["slug"]
        self.assertNotEqual(slug, "kept-title")
        self.assertEqual(api.ask("PUT", f"/articles/{slug}", { "article": { "title": "Kept title!" } }, token).json()["article"]["slug"], slug)
        other = api.article(token, "Other Title")["slug"]
        self.assertRegex(api.ask("PUT", f"/articles/{other}", { "article": { "title": "Kept Title" } }, token).json()["article"]["slug"], r"^kept-title-[0-9a-f]{8}$")

    def test_rights(self):
        (_, token), (_, other) = api.user(), api.user()
        path = f"/articles/{api.article(token)['slug']}"
        self.failed(api.ask("PUT", path, { "article": { "title": "" } }, other), 403, article="forbidden")
        self.failed(api.ask("DELETE", path, None, other), 403, article="forbidden")
        self.failed(api.ask("DELETE", "/articles/none", None, other), 404, article="not found")
        self.failed(api.ask("GET", path, None, "x"), 401, token="is invalid")
        self.assertEqual(api.ask("GET", path).status, 200)
        self.assertEqual(api.ask("DELETE", path, None, token).status, 204)


class Lists(Errors):
    def test_filters(self):
        (ann, a), (bob, b) = api.user(), api.user()
        for i in range(25):
            api.article(a, f"Of Ann {i}", tagList=[ "filter", "even" if i % 2 == 0 else "odd" ])
        api.article(b, "Of Bob", tagList=[ "filter" ])
        get    = lambda query: api.ask("GET", f"/articles?{query}").json()  # noqa: E731
        titles = lambda page: [ item["title"] for item in page["articles"] ]  # noqa: E731
        page   = get(f"author={ann}")
        self.assertEqual((titles(page), page["articlesCount"]), ([ f"Of Ann {i}" for i in range(24, 4, -1) ], 25))
        page   = get(f"author={ann}&tag=even&limit=3&offset=2")
        self.assertEqual((titles(page), page["articlesCount"]), ([ "Of Ann 20", "Of Ann 18", "Of Ann 16" ], 13))
        self.assertEqual(page["articles"][0]["tagList"], [ "filter", "even" ])
        self.assertEqual(get("tag=filter&limit=100")["articlesCount"], 26)
        for query in (f"author={bob}&tag=even", "tag=filte", "tag=Filter", "author=nobody"):
            self.assertEqual(get(query), { "articles": [], "articlesCount": 0 })
        page = get(f"author={ann}&offset=100")
        self.assertEqual((page["articles"], page["articlesCount"]), ([], 25))

    def test_invalid_numbers(self):
        _, token = api.user()
        for path in ("/articles", "/articles/feed"):
            for name, value in (("limit", "0"), ("limit", "101"), ("limit", "x"), ("offset", "-1"), ("offset", "1.5")):
                with self.subTest(path, name=name, value=value):
                    self.failed(api.ask("GET", f"{path}?{name}={value}", None, token), 422, **{ name: "is invalid" })

    def test_feed(self):
        (_, a), (bob, b), (cid, c), (_, d) = (api.user() for _ in range(4))
        for name in (bob, cid):
            api.ask("POST", f"/profiles/{name}/follow", None, a)
        for token in (b, c, d, b):
            api.article(token)
        page = api.ask("GET", "/articles/feed", None, a).json()
        self.assertEqual(([ item["author"]["username"] for item in page["articles"] ], page["articlesCount"]), ([ bob, cid, bob ], 3))
        self.assertEqual({ item["author"]["following"] for item in page["articles"] }, { True })
        api.ask("DELETE", f"/profiles/{bob}/follow", None, a)
        self.assertEqual(api.ask("GET", "/articles/feed", None, a).json()["articlesCount"], 1)
        following = { item["author"]["username"]: item["author"]["following"] for item in api.ask("GET", "/articles", None, a).json()["articles"] }
        self.assertEqual((following[bob], following[cid]), (False, True))
        self.assertEqual({ item["author"]["following"] for item in api.ask("GET", "/articles").json()["articles"] }, { False })

    def test_tags(self):
        _, token = api.user()
        slug     = api.article(token, tagList=[ "t-c", "t-a" ])["slug"]
        api.article(token, tagList=[ "t-b", "t-a" ])
        tags     = lambda: [ tag for tag in api.ask("GET", "/tags").json()["tags"] if tag.startswith("t-") ]  # noqa: E731
        self.assertEqual(tags(), [ "t-a", "t-b", "t-c" ])
        api.ask("DELETE", f"/articles/{slug}", None, token)
        self.assertEqual(tags(), [ "t-a", "t-b" ])

    def test_number_of_queries(self):
        (_, reader), authors = api.user(), [ api.user() for _ in range(12) ]
        for name, _ in authors:
            api.ask("POST", f"/profiles/{name}/follow", None, reader)
        for i in range(60):
            api.article(authors[i % 12][1], tagList=[ f"q{i}", f"q{i + 1}" ])
        for path in ("/articles", "/articles/feed"):
            few, _     = api.statements(lambda: api.ask("GET", f"{path}?limit=2", None, reader))
            many, resp = api.statements(lambda: api.ask("GET", f"{path}?limit=60", None, reader))
            self.assertEqual(len(resp.json()["articles"]), 60)
            self.assertGreater(few, 0)

            #   fetching in groups is fine
            self.assertLessEqual(many, few + 8, path)

    def test_time_order(self):
        """The newest first also holds after a change of an older article."""
        name, token = api.user()
        first       = api.article(token)["slug"]
        time.sleep(0.01)
        second      = api.article(token)["slug"]
        api.ask("PUT", f"/articles/{first}", { "article": { "body": "new" } }, token)
        self.assertEqual([ item["slug"] for item in api.ask("GET", f"/articles?author={name}").json()["articles"] ], [ second, first ])
