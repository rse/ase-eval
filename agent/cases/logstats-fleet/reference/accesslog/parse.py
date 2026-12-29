"""Reading logs: the lines of the logs, and the entries in the lines."""

import gzip
import json
import re
import sys
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import BinaryIO

from .errors import DataError, UsageError

MONTHS = [ "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" ]

#   a field in double quotes, where a backslash protects the next character
QUOTED = r'"((?:[^"\\]|\\.)*)"'

COMBINED = re.compile(
    r"([^ ]+) [^ ]+ [^ ]+ \[([^\]]*)\] " + QUOTED + r" ([0-9]{3}) ([0-9]+|-)(?: " + QUOTED + " " + QUOTED + ")?",
    re.DOTALL)

COMBINED_TIME = re.compile(
    r"([0-9]{2})/([A-Z][a-z]{2})/([0-9]{4}):([0-9]{2}):([0-9]{2}):([0-9]{2}) ([+-])([0-9]{2})([0-9]{2})")

JSON_TIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:Z|([+-])([0-9]{2}):([0-9]{2}))")


@dataclass(frozen=True)
class Entry:
    """one request, with its time in UTC"""
    time:   datetime
    host:   str
    method: str
    path:   str
    status: int
    size:   int


class Malformed(ValueError):
    """a line which is no valid entry"""


#   convert a local time and its offset to UTC
def to_utc(parts: list[int], sign: str | None, hours: str | None, minutes: str | None) -> datetime:
    offset = timedelta(hours=int(hours or 0), minutes=int(minutes or 0))
    if int(hours or 0) > 23 or int(minutes or 0) > 59:
        raise Malformed("invalid offset")
    try:
        local = datetime(*parts, tzinfo=timezone.utc)
        return local + offset if sign == "-" else local - offset
    except (ValueError, OverflowError) as error:
        raise Malformed("invalid time") from error


#   parse the time of the combined format, like "05/Mar/2026:08:12:01 +0100"
def parse_combined_time(text: str) -> datetime:
    match = COMBINED_TIME.fullmatch(text)
    if match is None or match[2] not in MONTHS:
        raise Malformed("invalid time")
    parts = [ int(match[3]), MONTHS.index(match[2]) + 1, int(match[1]), int(match[4]), int(match[5]), int(match[6]) ]
    return to_utc(parts, match[7], match[8], match[9])


#   parse the time of a JSON line, like "2026-03-05T08:12:01+01:00"
def parse_json_time(text: str) -> datetime:
    match = JSON_TIME.fullmatch(text)
    if match is None:
        raise Malformed("invalid time")
    return to_utc([ int(match[i]) for i in range(1, 7) ], match[7], match[8], match[9])


#   resolve the two escape sequences of a field in double quotes
def unescape(text: str) -> str:
    return re.sub(r'\\(["\\])', r"\1", text)


#   cut a path before its query
def strip_query(path: str) -> str:
    return path.split("?", 1)[0]


#   check the range of a status
def check_status(status: int) -> int:
    if not 100 <= status <= 599:
        raise Malformed("invalid status")
    return status


#   parse a line in the combined format
def parse_combined(line: str) -> Entry:
    match = COMBINED.fullmatch(line)
    if match is None:
        raise Malformed("invalid line")
    request = unescape(match[3])
    if request == "-":
        method, path = "-", "-"
    else:
        parts = request.split(" ")
        if len(parts) != 3 or "" in parts:
            raise Malformed("invalid request")
        method, path = parts[0], strip_query(parts[1])
    return Entry(
        time   = parse_combined_time(match[2]),
        host   = match[1],
        method = method,
        path   = path,
        status = check_status(int(match[4])),
        size   = 0 if match[5] == "-" else int(match[5])
    )


#   fetch a non-empty string of a JSON line
def json_string(data: dict, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or value == "":
        raise Malformed(f"invalid {key}")
    return value


#   check an integer of a JSON line, where "true" is none, although it is one in Python
def json_integer(value: object, key: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise Malformed(f"invalid {key}")
    return value


#   parse a JSON line
def parse_json(line: str) -> Entry:
    try:
        data = json.loads(line)
    except (ValueError, RecursionError) as error:
        raise Malformed("invalid JSON") from error
    size = data.get("size")
    size = 0 if size is None else json_integer(size, "size")
    if size < 0:
        raise Malformed("invalid size")
    return Entry(
        time   = parse_json_time(json_string(data, "time")),
        host   = json_string(data, "host"),
        method = json_string(data, "method"),
        path   = strip_query(json_string(data, "path")),
        status = check_status(json_integer(data.get("status"), "status")),
        size   = size
    )


#   parse a line in the format determined by its first character
def parse_line(line: str) -> Entry:
    return parse_json(line) if line.startswith("{") else parse_combined(line)


#   open a log for reading its bytes
def open_log(log: str) -> BinaryIO:
    if log == "-":
        return sys.stdin.buffer
    if log.endswith(".gz"):
        return gzip.open(log, "rb")
    return open(log, "rb")


#   iterate over the lines of a log, with their numbers, but without the ignored ones
def read_lines(log: str) -> Iterator[tuple[int, str]]:
    try:
        with open_log(log) as file:
            for number, raw in enumerate(file, 1):
                line = raw.decode("utf-8", errors="replace").removesuffix("\n").removesuffix("\r")
                if line.strip() != "":
                    yield number, line
    except (OSError, EOFError, zlib.error) as error:
        raise UsageError(f"cannot read {log}: {getattr(error, 'strerror', None) or 'invalid content'}") from error


#   read all logs, and return the entries and the number of the malformed lines
def read_logs(logs: list[str], strict: bool = False) -> tuple[list[Entry], int]:
    entries:   list[Entry] = []
    malformed: int         = 0
    for log in logs:
        for number, line in read_lines(log):
            try:
                entries.append(parse_line(line))
            except Malformed as error:
                if strict:
                    raise DataError(f"{log}:{number}: malformed line") from error
                malformed += 1
    return entries, malformed
