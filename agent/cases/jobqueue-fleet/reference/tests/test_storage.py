"""Tests of the files with failing, partial, and interrupted system calls."""

import errno
import os
import signal
import tempfile
import unittest
from unittest import mock

from jobq.errors import StorageError
from jobq.queue import Queue

CALLS = ( "write", "fsync", "replace" )


class TestStorage(unittest.TestCase):

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "a", "queue")

    def add(self, payload: str) -> int:
        return Queue(self.path, 0).add(payload, 0, 0, [], None, 3, 10)["id"]

    def payloads(self) -> list[str]:
        return [ job["payload"] for job in Queue(self.path, 0).list(None) ]

    def test_partial_write(self) -> None:
        write = os.write
        with mock.patch("os.write", lambda fd, data: write(fd, data[:3])):
            self.add("one")
            Queue(self.path, 0).compact(False)
        self.assertEqual(self.payloads(), [ "one" ])

    def test_failed_call(self) -> None:
        self.add("one")
        for call in CALLS:
            with mock.patch(f"os.{call}", side_effect=OSError(errno.ENOSPC, "No space left on device")):
                if call != "replace":
                    self.assertRaises(StorageError, self.add, "lost")
                self.assertRaises(StorageError, Queue(self.path, 0).compact, False)
            self.assertEqual(self.payloads(), [ "one" ])
            self.assertEqual(sorted(os.listdir(self.path)), [ "queue.lock", "queue.log" ])
        self.assertEqual(self.add("two"), 2)

    def test_torn_write(self) -> None:
        self.add("one")
        write = os.write
        def fail(fd: int, data: bytes) -> int:
            if len(data) < 20:
                raise OSError(errno.ENOSPC, "No space left on device")
            return write(fd, data[:-10])
        with mock.patch("os.write", fail):
            self.assertRaises(StorageError, self.add, "lost")
        self.assertEqual(self.add("two"), 2)

    def killed(self, call: str, number: int, action: object) -> bool:
        """Run an action in a child, which is killed before a certain call."""
        pid = os.fork()
        if pid == 0:
            original = getattr(os, call)
            count    = 0
            def kill(*args: object) -> object:
                nonlocal count
                count += 1
                if count == number:
                    os.kill(os.getpid(), signal.SIGKILL)
                return original(*args)
            setattr(os, call, kill)
            action()
            os._exit(0)
        return os.waitpid(pid, 0)[1] != 0

    def test_kill(self) -> None:
        for call in CALLS:
            number = 1
            while self.killed(call, number, lambda: self.add("x")):
                self.assertTrue(set(self.payloads()) <= { "x" })
                number += 1
            before = self.payloads()
            number = 1
            while self.killed(call, number, lambda: Queue(self.path, 0).compact(False)):
                self.assertEqual(self.payloads(), before)
                number += 1
            self.assertGreater(number, 1)


if __name__ == "__main__":
    unittest.main()
