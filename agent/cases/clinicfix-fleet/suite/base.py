"""The common base of the hidden tests: the application, a browser with cookies, and larger test data."""

import html
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "java"))

from javabase import PROJECT, Client, Response, SpringApp, build, temp_dir  # noqa: E402, F401

#   neither the format of the code nor its style decides about a fix, see "test_build" for the complete build
OPTIONS = ("-DskipTests", "-Dspring-javaformat.skip=true", "-Dcheckstyle.skip=true")

_built = None


def application(env: dict | None = None) -> tuple[SpringApp, "Browser"]:
    global _built
    if _built is None:
        _built = build(options=OPTIONS)
    app = SpringApp(_built, env)
    return app, Browser(app.port)


class Browser(Client):
    """A client which keeps its cookies, and follows redirects."""

    def __init__(self, port: int):
        super().__init__(port)
        self.cookies: dict[str, str] = {}

    def request(self, method: str, path: str, *args, **options) -> Response:
        for _ in range(5):
            headers = { **(options.pop("headers", None) or {}), "Accept": "text/html,application/json", "Accept-Language": "en" }
            if self.cookies:
                headers["Cookie"] = "; ".join(f"{key}={value}" for key, value in self.cookies.items())
            resp = super().request(method, path, *args, headers=headers, **options)
            for cookie in resp.headers.get_all("Set-Cookie") or []:
                key, value = cookie.split(";")[0].split("=", 1)
                self.cookies[key] = value
            resp.path = path
            if resp.status not in (301, 302, 303):
                return resp
            url    = urllib.parse.urlsplit(urllib.parse.urljoin(f"http://127.0.0.1{path}", resp.headers["Location"]))
            path   = re.sub(r";jsessionid=\w+", "", url.path) + (f"?{url.query}" if url.query else "")
            method, args, options = "GET", (), {}
        raise AssertionError(f"too many redirects to {path}")


def text_of(page: Response) -> str:
    """The visible text of a page, without the layout of its whitespace."""
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", page.text, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", text)).split())


def links_of(page: Response) -> list[str]:
    return [ html.unescape(link) for link in re.findall(r"<a\b[^>]*\bhref=\"([^\"]*)\"", page.text) ]


def big_data(vets: int, owners: int, pets: int) -> dict:
    """The environment for a start with other data: more vets, and owners with more pets and visits."""
    path = temp_dir() / "data.sql"
    rows = [ "INSERT INTO specialties VALUES (default, 'radiology'), (default, 'surgery');",
             "INSERT INTO types VALUES (default, 'cat'), (default, 'dog');" ]
    for i in range(1, vets + 1):
        rows.append(f"INSERT INTO vets VALUES (default, 'Vet', 'Number{i:04}');")
        rows.append(f"INSERT INTO vet_specialties VALUES ({i}, {i % 2 + 1});")
    pet = 0
    for i in range(1, owners + 1):
        rows.append(f"INSERT INTO owners VALUES (default, 'Owner{i:04}', '{'Miller' if i % 2 else 'Smith'}', 'Street {i}', 'Town', '1234567890');")
        for k in range(1, pets + 1):
            pet += 1
            rows.append(f"INSERT INTO pets VALUES (default, 'Pet{k:04}', '2020-01-01', {k % 2 + 1}, {i});")
            rows.append(f"INSERT INTO visits VALUES (default, {pet}, '2024-01-01', 'visit of pet {pet}');")
    path.write_text("\n".join(rows) + "\n")
    return { "SPRING_SQL_INIT_DATA_LOCATIONS": path.as_uri(), "SPRING_JPA_SHOW_SQL": "true" }


def statements(app: SpringApp, call) -> tuple[int, Response]:
    """The number of SQL statements during a call."""
    before = app.output().count("Hibernate: ")
    resp   = call()
    return app.output().count("Hibernate: ") - before, resp
