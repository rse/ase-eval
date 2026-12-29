"""Tests of the command line, running "jobqueue.py" as a subprocess."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

PROGRAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jobqueue.py")


class TestCli(unittest.TestCase):

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "queue")
        self.log  = os.path.join(self.path, "queue.log")

    def run_cli(self, *args: str, code: int = 0) -> list[dict]:
        result = subprocess.run([ sys.executable, PROGRAM, self.path, *args ], capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        if code >= 2:
            self.assertRegex(result.stderr, r"\Ajobqueue: error: .+\n\Z")
            self.assertEqual(result.stdout, "")
        return [ json.loads(line) for line in result.stdout.split("\n")[:-1] ]

    def test_life(self) -> None:
        self.assertEqual(self.run_cli("list"), [])
        self.assertFalse(os.path.exists(self.path))
        self.run_cli("add", "a\nb", "--now", "5", "--key", "k")
        self.assertEqual(self.run_cli("add", "c", "--now", "5", "--key", "k")[0]["payload"], "a\nb")
        job = self.run_cli("claim", "--now", "6", "--lease", "10")[0]
        self.assertEqual(( job["state"], job["expires"], job["attempts"] ), ( "claimed", 16, 1 ))
        self.run_cli("claim", "--now", "7", code=1)
        self.assertEqual(self.run_cli("fail", job["token"], "--now", "7")[0]["due"], 17)
        token = self.run_cli("claim", "--now", "17")[0]["token"]
        self.assertEqual(self.run_cli("done", token, "--now", "18")[0]["state"], "done")
        self.run_cli("done", token, "--now", "18", code=3)
        self.run_cli("cancel", "1", code=3)
        self.assertEqual(self.run_cli("stats")[0]["done"], 1)
        self.assertEqual(self.run_cli("compact", "--purge")[0]["total"], 0)
        self.assertEqual(self.run_cli("add", "d")[0]["id"], 2)
        self.assertEqual(self.run_cli("cancel", "2")[0]["state"], "cancelled")

    def test_errors(self) -> None:
        for args in ( [], [ "bad" ], [ "add" ], [ "claim", "--lease", "0" ], [ "list", "--state", "open" ] ):
            self.run_cli(*args, code=2)
        self.run_cli("cancel", "1", code=3)
        self.run_cli("add", "x")
        with open(self.log, "r+b") as file:
            file.write(b"?")
        self.run_cli("list", code=4)

    def test_cut_off(self) -> None:
        for payload in "abc":
            self.run_cli("add", payload)
        os.truncate(self.log, os.path.getsize(self.log) - 1)
        self.assertEqual([ job["payload"] for job in self.run_cli("list") ], [ "a", "b" ])
        self.assertEqual(self.run_cli("add", "d")[0]["id"], 3)

    def test_race(self) -> None:
        for number in range(100):
            self.run_cli("add", str(number))
        found: list[str] = []
        def work() -> None:
            while jobs := self.run_worker():
                found.append(jobs)
        threads = [ threading.Thread(target=work) for _ in range(8) ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(found, key=int), [ str(number) for number in range(100) ])
        self.assertEqual(self.run_cli("stats")[0]["done"], 100)

    def run_worker(self) -> str | None:
        command = [ sys.executable, PROGRAM, self.path ]
        result  = subprocess.run([ *command, "claim" ], capture_output=True, text=True)
        if result.returncode != 0:
            return None
        job = json.loads(result.stdout)
        subprocess.run([ *command, "done", job["token"] ], check=True, capture_output=True)
        return job["payload"]


if __name__ == "__main__":
    unittest.main()
