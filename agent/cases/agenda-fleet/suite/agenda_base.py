"""The common parts of the hidden suite: "agenda.py" is run as a black box."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

PROJECT = os.path.abspath(os.environ.get("AGENT_TEST_PROJECT", "."))
PROGRAM = os.path.join(PROJECT, "agenda.py")
BERLIN  = "Europe/Berlin"


def run(calendar: object, command: str, *args: str) -> subprocess.CompletedProcess:
    """Run a command on a calendar, given as an object or as the raw text of the file."""
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "cal.json"), "w", encoding="utf-8") as file:
            file.write(calendar if isinstance(calendar, str) else json.dumps(calendar))
        return subprocess.run([ sys.executable, PROGRAM, command, "cal.json", *args ], cwd=tmp,
                              capture_output=True, text=True, timeout=30)


class Case(unittest.TestCase):
    maxDiff = None

    def lines(self, command: str, events: list, first: str, last: str, *args: str, zone: str | None = BERLIN) -> list[str]:
        calendar = { "events": events } if zone is None else { "timezone": zone, "events": events }
        result   = run(calendar, command, "--from", first, "--to", last, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    #   the complete lines of a command
    def check(self, command: str, events: list, first: str, last: str, expected: list[str], *args: str,
              zone: str | None = BERLIN) -> None:
        self.assertEqual(self.lines(command, events, first, last, *args, zone=zone), expected)

    #   the starts of the list only, without the offset
    def starts(self, event: dict, first: str, last: str, expected: list[str], *args: str) -> None:
        lines = self.lines("list", [ event ], first, last, *args)
        found = [ line.split("  ")[0][:16] for line in lines if line != "no occurrences" ]
        self.assertEqual(found, expected)

    #   an error with its exit code, and a part of its message
    def error(self, result: subprocess.CompletedProcess, code: int, part: str = "") -> None:
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertRegex(result.stderr, r"\Aagenda: error: [^\n]+\n?\Z")
        self.assertIn(part, result.stderr)


def event(start: str, rule: dict | None = None, **keys: object) -> dict:
    """An event "e", where the key "except" is given as "removed"."""
    result = { "id": "e", "start": start, **keys }
    if "removed" in result:
        result["except"] = result.pop("removed")
    if rule is not None:
        result["rule"] = rule
    return result


def at(time: str, *days: str) -> list[str]:
    return [ f"{day}T{time}" for day in days ]
