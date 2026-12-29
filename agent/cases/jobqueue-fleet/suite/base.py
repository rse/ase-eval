"""The common parts of the hidden suite: each test runs "jobqueue.py" as a subprocess on its own directory."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib

PROJECT = os.path.abspath(os.environ.get("AGENT_TEST_PROJECT", "."))
PROGRAM = os.path.join(PROJECT, "jobqueue.py")
KEYS    = { "id", "state", "payload", "priority", "key", "after", "attempts", "retries", "backoff", "due", "token", "expires" }
STATES  = [ "waiting", "delayed", "ready", "claimed", "done", "failed", "cancelled" ]
ERROR   = r"\Ajobqueue: error: [^\n]+\n\Z"
WARNING = "jobqueue: warning: incomplete last line ignored\n"


class Case(unittest.TestCase):

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.use("queue")

    #   switch to another queue
    def use(self, name: str) -> None:
        self.dir = os.path.join(self.tmp, name)
        self.log = os.path.join(self.dir, "queue.log")

    def start(self, *args: object, now: int | None = 1000) -> subprocess.Popen:
        extra = [] if now is None else [ "--now", str(now) ]
        return subprocess.Popen([ sys.executable, PROGRAM, self.dir, *map(str, args), *extra ],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    #   run a command, and return its exit code, stdout, and stderr
    def call(self, *args: object, now: int | None = 1000) -> tuple[int, str, str]:
        process = self.start(*args, now=now)
        try:
            out, err = process.communicate(timeout=30)
        finally:
            process.kill()
        return process.returncode, out.decode("utf-8"), err.decode("utf-8")

    #   run a successful command, and return the printed objects
    def ok(self, *args: object, now: int | None = 1000, stderr: str = "") -> list[dict]:
        code, out, err = self.call(*args, now=now)
        self.assertEqual((code, err), (0, stderr), args)
        self.assertTrue(out == "" or out.endswith("\n"), out)
        return [ json.loads(line) for line in out.split("\n")[:-1] ]

    #   run a successful command which prints exactly one object
    def one(self, *args: object, now: int | None = 1000, stderr: str = "") -> dict:
        result = self.ok(*args, now=now, stderr=stderr)
        self.assertEqual(len(result), 1, args)
        return result[0]

    #   run a failing command
    def fails(self, code: int, message: str | None, *args: object, now: int | None = 1000) -> None:
        found, out, err = self.call(*args, now=now)
        self.assertEqual((found, out), (code, ""), (args, err))
        self.assertRegex(err, ERROR)
        if message is not None:
            self.assertEqual(err, f"jobqueue: error: {message}\n")

    def nothing(self, now: int = 1000) -> None:
        self.assertEqual(self.call("claim", now=now), (1, "", ""))

    def add(self, *payloads: str) -> None:
        for payload in payloads:
            self.one("add", payload)

    def states(self, now: int = 1000) -> list[str]:
        return [ job["state"] for job in self.ok("list", now=now) ]

    def payloads(self, now: int = 1000, stderr: str = "") -> list[str]:
        return [ job["payload"] for job in self.ok("list", now=now, stderr=stderr) ]

    def read(self) -> bytes:
        with open(self.log, "rb") as file:
            return file.read()

    def write(self, data: bytes) -> None:
        os.makedirs(self.dir, exist_ok=True)
        with open(self.log, "wb") as file:
            file.write(data)

    #   run a function several times at once
    def parallel(self, count: int, work: object) -> None:
        errors: list[BaseException] = []
        def run(number: int) -> None:
            try:
                work(number)
            except BaseException as error:
                errors.append(error)
        threads = [ threading.Thread(target=run, args=(number,)) for number in range(count) ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if errors:
            raise errors[0]


#   a line of the log with a correct checksum
def line(record: dict) -> bytes:
    data = json.dumps(record).encode("utf-8")
    return b"%08x %s\n" % (zlib.crc32(data), data)
