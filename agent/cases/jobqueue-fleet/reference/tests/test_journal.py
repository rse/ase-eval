"""Tests of the lines of the log."""

import unittest
import zlib

from jobq import journal
from jobq.errors import DamageError

BASE = journal.encode([ { "op": "base", "lines": 2 }, { "op": "job" } ])
DATA = BASE + journal.encode([ { "op": "add", "text": "ä\n" }, { "op": "done" } ], 3)


class TestJournal(unittest.TestCase):

    def damaged(self, data: bytes, line: int) -> None:
        with self.assertRaises(DamageError) as caught:
            journal.decode(data)
        self.assertEqual(caught.exception.line, line)

    def test_format(self) -> None:
        for line in DATA.splitlines():
            self.assertEqual(int(line[:8], 16), zlib.crc32(line[9:]))
        log = journal.decode(DATA)
        self.assertEqual([ record["seq"] for record in log.records ], [ 1, 2, 3, 4 ])
        self.assertEqual((log.length, log.torn), (len(DATA), False))

    def test_torn(self) -> None:
        start = len(DATA) - len(DATA.splitlines(True)[-1])
        for end in range(start + 1, len(DATA)):
            for data in ( DATA[:end], DATA[:end] + bytes(len(DATA) - end), DATA[:end - 1] + b"?\n" ):
                log = journal.decode(data)
                self.assertEqual((len(log.records), log.length, log.torn), (3, start, True))

    def test_damaged(self) -> None:
        lines = DATA.splitlines(True)
        for number in range(1, 4):
            bad = lines[number - 1].replace(b"op", b"oq")
            self.damaged(b"".join([ *lines[:number - 1], bad, *lines[number:] ]), number)
            self.damaged(b"".join([ *lines[:number - 1], *lines[number:] ]), number)
        self.damaged(DATA + lines[-1], 5)

    def test_initial(self) -> None:
        lines = DATA.splitlines(True)
        self.damaged(b"", 1)
        self.damaged(BASE[:-1], 2)
        self.damaged(lines[0], 2)
        self.damaged(lines[0][:-1], 1)


if __name__ == "__main__":
    unittest.main()
