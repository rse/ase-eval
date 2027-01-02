"""The common base of the hidden suites for Java projects: build a project by Maven, run it as a
Spring Boot application or as a WAR on Tomcat, with a database of its own, and talk to it by HTTP.
Only the standard library of Python is used. Each suite adds this directory to its path."""

import atexit
import http.client
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
import urllib.parse

CACHE   = pathlib.Path(os.environ.get("ASE_TEST_JAVA_CACHE", "/var/tmp/ase-java"))
PGBIN   = pathlib.Path(os.environ.get("ASE_TEST_PGBIN", "/usr/lib/postgresql/18/bin"))
TOMCAT  = pathlib.Path(os.environ.get("ASE_TEST_TOMCAT", "/usr/share/tomcat11"))
PROJECT = pathlib.Path(os.environ.get("AGENT_TEST_PROJECT", "."))

_temp: list[pathlib.Path] = []
_running: list = []


def temp_dir() -> pathlib.Path:
    """A directory below /var/tmp, as /tmp can be held in memory."""
    path = pathlib.Path(tempfile.mkdtemp(prefix="ase-java-suite-", dir=os.environ.get("ASE_TEST_TMPDIR", "/var/tmp")))
    _temp.append(path)
    return path


@atexit.register
def _cleanup() -> None:
    for item in reversed(_running[:]):
        item.stop()
    for path in _temp:
        shutil.rmtree(path, ignore_errors=True)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _environment(extra: dict | None = None) -> dict:
    env = { key: value for key, value in os.environ.items()
            if not key.startswith(("SPRING_", "SERVER_", "DB_", "JWT_", "MANAGEMENT_")) }
    env.setdefault("MAVEN_ARGS", f"-B -ntp -Dmaven.repo.local={CACHE / 'm2'}")
    env.setdefault("MAVEN_OPTS", "-Xmx768m")
    return { **env, **(extra or {}) }


def build(project: pathlib.Path = PROJECT, goal: str = "package", options: tuple = ("-DskipTests",)) -> pathlib.Path:
    """Build a copy of the project, offline if possible, and return the copy."""
    copy = temp_dir() / "project"
    shutil.copytree(project, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
    result = None
    for offline in (("-o",), ()):
        result = subprocess.run([ "mvn", "-q", *offline, *options, "clean", goal ], cwd=copy, env=_environment(),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
        if result.returncode == 0:
            return copy
    raise RuntimeError("Maven build failed:\n" + "\n".join(result.stdout.splitlines()[-40:]))


class Response:
    def __init__(self, status: int, headers: http.client.HTTPMessage, body: bytes):
        self.status, self.headers, self.body = status, headers, body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.body)

    def __repr__(self) -> str:
        return f"<{self.status} {self.text[:600]}>"


class Client:
    """A client of an HTTP server, which never follows redirects."""

    def __init__(self, port: int, base: str = ""):
        self.port, self.base = port, base

    def request(self, method: str, path: str, data=None, headers: dict | None = None, form: dict | None = None,
                raw: bytes | None = None, timeout: float = 60) -> Response:
        headers = dict(headers or {})
        body    = raw
        if form is not None:
            body = urllib.parse.urlencode(form).encode()
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif data is not None:
            body = json.dumps(data).encode()
            headers.setdefault("Content-Type", "application/json")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            conn.request(method, self.base + path, body=body, headers=headers)
            resp = conn.getresponse()
            return Response(resp.status, resp.headers, resp.read())
        finally:
            conn.close()

    def get(self, path: str, **options) -> Response:
        return self.request("GET", path, **options)

    def post(self, path: str, data=None, **options) -> Response:
        return self.request("POST", path, data, **options)

    def put(self, path: str, data=None, **options) -> Response:
        return self.request("PUT", path, data, **options)

    def delete(self, path: str, **options) -> Response:
        return self.request("DELETE", path, **options)


class Process:
    """A server process in a process group of its own, with its output in a file."""

    def start(self, command: list, cwd: pathlib.Path, env: dict, port: int, probe: str, timeout: float = 120) -> None:
        self.log     = temp_dir() / "server.log"
        self.port    = port
        with open(self.log, "wb") as out:
            self.process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out,
                                            stderr=subprocess.STDOUT, start_new_session=True)
        _running.append(self)
        end = time.time() + timeout
        while time.time() < end:
            if self.process.poll() is not None:
                raise RuntimeError("server ended while starting:\n" + self.output()[-6000:])
            try:
                Client(port).get(probe, timeout=10)
                return
            except (OSError, http.client.HTTPException):
                time.sleep(0.2)
        self.stop()
        raise RuntimeError("server does not answer:\n" + self.output()[-6000:])

    def output(self) -> str:
        return self.log.read_text("utf-8", "replace")

    def kill(self) -> None:
        """End the server at once, like a crash."""
        os.killpg(self.process.pid, signal.SIGKILL)
        self.process.wait()

    def stop(self) -> None:
        if self in _running:
            _running.remove(self)
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(20)
            except subprocess.TimeoutExpired:
                self.kill()


class SpringApp(Process):
    """A Spring Boot application, run by its executable JAR."""

    def __init__(self, built: pathlib.Path, env: dict | None = None, args: tuple = (), probe: str = "/", heap: str = "512m"):
        jars = [ jar for jar in (built / "target").glob("*.jar") if not jar.name.endswith(("-sources.jar", "-javadoc.jar", "-plain.jar")) ]
        if len(jars) != 1:
            raise RuntimeError(f"expected exactly one executable JAR in target/, found {[ jar.name for jar in jars ]}")
        port = free_port()
        self.start([ "java", f"-Xmx{heap}", "-jar", str(jars[0]), *args ], built,
                   _environment({ "SERVER_PORT": str(port), **(env or {}) }), port, probe)


class TomcatApp(Process):
    """A Tomcat of its own with one WAR as the root context, an optional context file, and other contexts by name."""

    def __init__(self, war: pathlib.Path, context: str = "", env: dict | None = None, libs: tuple = (), probe: str = "/", props: dict | None = None,
                 others: dict | None = None, heap: str = "512m"):
        base, port = temp_dir() / "tomcat", free_port()
        for name in ("conf/Catalina/localhost", "webapps", "logs", "temp", "work", "lib"):
            (base / name).mkdir(parents=True)
        (base / "conf/web.xml").write_text((TOMCAT / "skel/conf/web.xml").read_text()
                                           if (TOMCAT / "skel/conf/web.xml").exists() else pathlib.Path("/etc/tomcat11/web.xml").read_text())
        (base / "conf/server.xml").write_text(f"""<Server port="-1"><Service name="Catalina">
            <Connector port="{port}" address="127.0.0.1" protocol="HTTP/1.1" />
            <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps" autoDeploy="false" deployXML="true" /></Engine></Service></Server>""")
        shutil.copy(war, base / "webapps/ROOT.war")
        if context:
            (base / "conf/Catalina/localhost/ROOT.xml").write_text(context)
        for name, text in (others or {}).items():
            (base / f"conf/Catalina/localhost/{name}.xml").write_text(text)
        for lib in libs:
            shutil.copy(lib, base / "lib")
        self.base = base
        self.start([ "java", f"-Xmx{heap}", *(f"-D{key}={value}" for key, value in (props or {}).items()),
                     f"-Dcatalina.home={TOMCAT}", f"-Dcatalina.base={base}",
                     f"-Dcommon.loader={base}/lib/*.jar,{TOMCAT}/lib/*.jar", f"-Djava.io.tmpdir={base}/temp",
                     "-cp", ":".join(str(jar) for jar in [ TOMCAT / "bin/bootstrap.jar", TOMCAT / "bin/tomcat-juli.jar" ]),
                     "org.apache.catalina.startup.Bootstrap", "start" ], base, _environment(env), port, probe)


class Postgres:
    """A PostgreSQL server of its own, which gives each caller a new database."""

    def __init__(self, options: str = ""):
        self.data, self.port, self.count = temp_dir() / "pg", free_port(), 0
        subprocess.run([ PGBIN / "initdb", "-D", self.data, "-U", "app", "-A", "trust", "--no-sync", "-E", "UTF8", "--locale=C" ],
                       check=True, capture_output=True)
        self.options = options
        self.start()
        _running.append(self)

    def start(self) -> None:
        subprocess.run([ PGBIN / "pg_ctl", "-D", self.data, "-w", "-l", self.data / "log", "-o",
                         f"-p {self.port} -h 127.0.0.1 -k '' -c fsync=off {self.options}", "start" ], check=True, stdout=subprocess.DEVNULL)

    def halt(self) -> None:
        """Stop the server until the next "start"."""
        subprocess.run([ PGBIN / "pg_ctl", "-D", self.data, "-w", "-m", "fast", "stop" ], check=True, stdout=subprocess.DEVNULL)

    def database(self) -> dict:
        """A new, empty database, as the environment of an application."""
        self.count += 1
        name = f"app{self.count}"
        self.sql(f"CREATE DATABASE {name}", "postgres")
        return { "DB_URL": f"jdbc:postgresql://127.0.0.1:{self.port}/{name}", "DB_USER": "app", "DB_PASSWORD": "app" }

    def sql(self, statement: str, database: str | dict) -> list[list[str]]:
        name = database if isinstance(database, str) else database["DB_URL"].rsplit("/", 1)[1]
        out  = subprocess.run([ "psql", "-h", "127.0.0.1", "-p", str(self.port), "-U", "app", "-d", name, "-X", "-A", "-t",
                                "-v", "ON_ERROR_STOP=1", "-F", "\t", "-c", statement ], check=True, capture_output=True, text=True).stdout
        return [ line.split("\t") for line in out.splitlines() if line != "" ]

    def stop(self) -> None:
        if self in _running:
            _running.remove(self)
        subprocess.run([ PGBIN / "pg_ctl", "-D", self.data, "-m", "immediate", "stop" ], capture_output=True)


def parallel(calls: list) -> list:
    """Run all calls at the same time, and return their results in the same order."""
    results = [ None ] * len(calls)
    barrier = threading.Barrier(len(calls))

    def run(i: int) -> None:
        barrier.wait()
        try:
            results[i] = calls[i]()
        except Exception as err:
            results[i] = err

    threads = [ threading.Thread(target=run, args=(i,)) for i in range(len(calls)) ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results
