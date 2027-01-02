"""The common base of the hidden tests: the WAR on a Tomcat, next to the "default" servlet of Tomcat as the oracle."""

import hashlib
import os
import pathlib
import random
import socket
import sys
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "java"))

from javabase import PROJECT, Client, Postgres, Response, TomcatApp, build, parallel, temp_dir  # noqa: E402, F401

STAMP = 1_700_000_000
KEY   = "key-of-writer"
_built = None

ORACLE = """<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee" version="6.1"><servlet><servlet-name>default</servlet-name>
<servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
<init-param><param-name>useStrongETags</param-name><param-value>true</param-value></init-param>
<init-param><param-name>readonly</param-name><param-value>false</param-value></init-param>
<init-param><param-name>listings</param-name><param-value>false</param-value></init-param>
<load-on-startup>1</load-on-startup></servlet></web-app>"""


def built() -> pathlib.Path:
    global _built
    if _built is None:
        _built = build()
    return _built


def tag_of(data: bytes) -> str:
    return f'"{hashlib.sha256(data).hexdigest()}"'


def quote(path: str) -> str:
    return urllib.parse.quote(path)


class Store:
    """An application with a directory and a database of its own."""

    def __init__(self, heap: str = "512m"):
        self.dir, self.oracle = temp_dir() / "files", temp_dir() / "oracle"
        rand = random.Random(1)
        for base in (self.dir, self.oracle):
            (base / "dir/sub").mkdir(parents=True)
        for name, data in { "a.txt": bytes(rand.choices(b"abcdefgh \n", k=1000)), "dir/b.bin": rand.randbytes(200_000), "dir/c.html": b"<p>c</p>",
                            "dir/sub/gr\u00fc\u00dfe & co.txt": "gr\u00fc\u00dfe".encode(), "empty.txt": b"", "noext": b"0123456789", "one.json": b"1" }.items():
            for base in (self.dir, self.oracle):
                (base / name).write_bytes(data)
                os.utime(base / name, (STAMP, STAMP))
        (self.oracle / "WEB-INF").mkdir()
        (self.oracle / "WEB-INF/web.xml").write_text(ORACLE)
        self.pg  = Postgres()
        self.db  = self.pg.database()
        war, = (built() / "target").glob("*.war")
        context  = f"""<Context><Resource name="jdbc/main" auth="Container" type="javax.sql.DataSource" driverClassName="org.postgresql.Driver"
            url="{self.db["DB_URL"]}" username="app" password="app" maxTotal="2" maxWaitMillis="2000" />
            <Environment name="files/dir" type="java.lang.String" value="{self.dir}" override="false" /></Context>"""
        self.app = TomcatApp(war, context, libs=tuple((built() / "target/server-libs").glob("postgresql*.jar")), probe="/health",
                             others={ "oracle": f'<Context docBase="{self.oracle}" />' }, heap=heap)
        self.web = Client(self.app.port)
        self.client("writer", KEY, True)
        self.client("reader", "key-of-reader", False)

    def client(self, name: str, key: str, write: bool) -> None:
        self.pg.sql(f"INSERT INTO clients VALUES ('{name.replace(chr(39), chr(39) * 2)}', '{hashlib.sha256(key.encode()).hexdigest()}', {write})", self.db)

    def stop(self) -> None:
        self.app.stop()
        self.pg.stop()

    def ask(self, method: str, path: str, headers: dict | None = None, raw: bytes | None = None, key: str | None = KEY) -> Response:
        headers = { **(headers or {}), **({ "X-Api-Key": key } if key is not None else {}) }
        return self.web.request(method, "/files" + path, headers=headers, raw=raw)

    def tomcat(self, method: str, path: str, headers: dict | None = None, raw: bytes | None = None) -> Response:
        return self.web.request(method, "/oracle" + path, headers=headers, raw=raw)

    def rows(self, count: int, where: str = "true") -> list[list[str]]:
        """The rows of the log, as soon as there are enough."""
        for _ in range(40):
            rows = self.pg.sql(f"SELECT coalesce(client, 'NULL'), method, path, status, bytes FROM requests WHERE {where} ORDER BY id", self.db)
            if len(rows) >= count:
                break
            time.sleep(0.1)
        return rows

    def raw(self, text: str) -> socket.socket:
        """A connection with the head of a request."""
        sock = socket.socket()
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8192)
        sock.settimeout(20)
        sock.connect(("127.0.0.1", self.app.port))
        sock.sendall(text.replace("\n", "\r\n").encode())
        return sock


def parts(resp: Response) -> list[tuple[str, str, bytes]]:
    """The parts of a multipart answer: type, range, and bytes."""
    kind, _, boundary = resp.headers["Content-Type"].partition("boundary=")
    assert kind.strip().lower() == "multipart/byteranges;", resp.headers["Content-Type"]
    mark   = b"--" + boundary.strip('"').encode()
    pieces = (b"\r\n" + resp.body).split(b"\r\n" + mark)
    assert pieces[-1].startswith(b"--"), pieces[-1]
    found  = []
    for piece in pieces[1:-1]:
        head, _, data = piece.partition(b"\r\n\r\n")
        fields = { line.split(":", 1)[0].strip().lower(): line.split(":", 1)[1].strip() for line in head.decode().split("\r\n") if ":" in line }
        found.append((fields.get("content-type", "").split(";")[0], fields["content-range"], data))
    return found
