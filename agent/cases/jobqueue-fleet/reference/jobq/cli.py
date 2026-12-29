"""The command line: options, output, and exit codes."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable
from typing import NoReturn

from .errors import JobQueueError, UsageError
from .model import STATES
from .queue import Queue


class Parser(argparse.ArgumentParser):
    """A parser which reports a wrong usage as an exception."""

    def error(self, message: str) -> NoReturn:
        raise UsageError(" ".join(message.split()))


def integer(minimum: int | None) -> Callable[[str], int]:
    """Provide the converter of a decimal number."""
    def convert(text: str) -> int:
        if re.fullmatch(r"-?[0-9]+", text) is None or (minimum is not None and int(text) < minimum):
            raise argparse.ArgumentTypeError(f"invalid number: {text}")
        return int(text)
    return convert


def parser() -> Parser:
    """Provide the parser of the whole command line."""
    result = Parser(prog="jobqueue", allow_abbrev=False)
    result.add_argument("dir")
    commands = result.add_subparsers(dest="command", required=True, metavar="command")

    def command(name: str) -> argparse.ArgumentParser:
        sub = commands.add_parser(name, allow_abbrev=False)
        sub.add_argument("--now", type=integer(0))
        return sub

    sub = command("add")
    sub.add_argument("payload")
    sub.add_argument("--priority", type=integer(None), default=0)
    sub.add_argument("--delay",    type=integer(0),    default=0)
    sub.add_argument("--after",    type=integer(1),    default=[], action="append")
    sub.add_argument("--key")
    sub.add_argument("--retries",  type=integer(0),    default=3)
    sub.add_argument("--backoff",  type=integer(0),    default=10)
    command("claim").add_argument("--lease", type=integer(1), default=60)
    command("done").add_argument("token")
    command("fail").add_argument("token")
    command("cancel").add_argument("id", type=integer(1))
    command("list").add_argument("--state", choices=STATES)
    command("stats")
    command("compact").add_argument("--purge", action="store_true")
    return result


def run(queue: Queue, args: argparse.Namespace) -> list[dict]:
    """Run the command, and return the objects to print."""
    match args.command:
        case "add":
            return [ queue.add(args.payload, args.priority, args.delay, args.after, args.key, args.retries, args.backoff) ]
        case "claim":
            job = queue.claim(args.lease)
            return [] if job is None else [ job ]
        case "done" | "fail":
            return [ queue.finish(args.command, args.token) ]
        case "cancel":
            return [ queue.cancel(args.id) ]
        case "list":
            return queue.list(args.state)
        case "stats":
            return [ queue.stats() ]
        case _:
            return [ queue.compact(args.purge) ]


def main() -> None:
    """Run the command line of the process."""
    queue = None
    try:
        args   = parser().parse_args()
        queue  = Queue(args.dir, args.now)
        result = run(queue, args)
        code   = 1 if args.command == "claim" and not result else 0
    except JobQueueError as error:
        result = []
        code   = error.code
        print(f"jobqueue: error: {' '.join(str(error).split())}", file=sys.stderr)
    if queue is not None and queue.torn:
        print("jobqueue: warning: incomplete last line ignored", file=sys.stderr)
    sys.stdout.write("".join(json.dumps(item) + "\n" for item in result))
    sys.stdout.flush()
    sys.exit(code)
