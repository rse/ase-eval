"""The common base of the hidden tests: the service, its users, and the official tests of RealWorld."""

import itertools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "java"))

from javabase import PROJECT, Client, Response, SpringApp, _environment, build, parallel, temp_dir  # noqa: E402, F401

HERE   = pathlib.Path(__file__).resolve().parent
TREE   = HERE.parent / "tree"
SECRET = "the-secret-of-the-tests-0123456789abcdef"
TIME   = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")
_built = None
_ids   = itertools.count(1)


class Conduit:
    def __init__(self):
        global _built
        if _built is None:
            _built = build()

        #   the names of loggers are case-sensitive, so they cannot be given as environment variables
        config    = { "spring.jpa.show-sql": True, "logging.level.org.springframework.jdbc.core": "DEBUG" }
        self.app  = SpringApp(_built, { "JWT_SECRET": SECRET, "SPRING_APPLICATION_JSON": json.dumps(config) }, probe="/health")
        self.web  = Client(self.app.port)
        self.stop = self.app.stop

    def ask(self, method: str, path: str, data=None, token: str | None = None) -> Response:
        return self.web.request(method, "/api" + path, data, headers={ "Authorization": f"Token {token}" } if token else None)

    def user(self, name: str | None = None) -> tuple[str, str]:
        """A new user: its name and token."""
        name = name or f"user{next(_ids)}"
        resp = self.ask("POST", "/users", { "user": { "username": name, "email": f"{name}@test.org", "password": "password123" } })
        assert resp.status == 201, resp
        return name, resp.json()["user"]["token"]

    def article(self, token: str, title: str | None = None, **fields) -> dict:
        resp = self.ask("POST", "/articles", { "article": { "title": title or f"Article {next(_ids)}", "description": "About", "body": "Text", **fields } }, token)
        assert resp.status == 201, resp
        return resp.json()["article"]

    def statements(self, call) -> tuple[int, Response]:
        """The number of SQL statements during a call, by Hibernate or JDBC."""
        mark   = re.compile(r"^Hibernate: |Executing (?:prepared )?SQL", re.M)
        before = len(mark.findall(self.app.output()))
        resp   = call()
        return len(mark.findall(self.app.output())) - before, resp

    def hurl(self, name: str) -> str:
        """Run a file of the official tests, and return its errors."""

        #   Hurl before 8.0 does not know "count" in a JSONPath, so this check of the number of keys is written in another way
        file = temp_dir() / f"{name}.hurl"
        file.write_text((HERE / "hurl" / file.name).read_text().replace('"$[?count($.*) == 1]" exists', '"$.*" count == 1'))
        result = subprocess.run([ "hurl", "--test", "--variable", f"host=http://127.0.0.1:{self.app.port}", "--variable", f"uid=h{next(_ids)}", str(file) ],
                                capture_output=True, text=True, timeout=120)
        return "" if result.returncode == 0 else result.stderr[-3000:] or f"exit {result.returncode}"


def dependencies(path: pathlib.Path) -> list[str]:
    return sorted(re.findall(r"<artifactId>([^<]+)</artifactId>", "".join(re.findall(r"<dependency>.*?</dependency>", path.read_text(), re.S))))


def maven_verify() -> tuple[int, str, int]:
    """The exit code, the errors, and the number of tests of the build of the project itself."""
    copy   = temp_dir() / "project"
    shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
    result = subprocess.run([ "mvn", "-q", "-o", "verify" ], cwd=copy, env=_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    tests  = sum(int(re.search(r'<testsuite[^>]*\btests="(\d+)"', file.read_text())[1]) for file in (copy / "target/surefire-reports").glob("*.xml"))
    return result.returncode, "\n".join(line for line in result.stdout.splitlines() if "ERROR" in line)[-4000:], tests


FAST = bool(os.environ.get("AGENT_TEST_FAST"))
