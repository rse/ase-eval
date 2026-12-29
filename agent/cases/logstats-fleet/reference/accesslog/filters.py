"""The filters: parsing the values of their options, and selecting entries. An invalid
value is a ValueError, as only the command-line interface knows the name of the option."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from .parse import Entry

TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(T[0-9]{2}:[0-9]{2}:[0-9]{2})?")


#   split a comma-separated list, which has no empty elements
def split_list(text: str) -> list[str]:
    parts = text.split(",")
    if "" in parts:
        raise ValueError("empty element in list")
    return parts


#   parse "YYYY-MM-DD" or "YYYY-MM-DDTHH:MM:SS" as a time in UTC
def parse_time(text: str) -> datetime:
    match = TIME.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid time {text!r}")
    layout = "%Y-%m-%dT%H:%M:%S" if match[1] else "%Y-%m-%d"
    try:
        return datetime.strptime(text, layout).replace(tzinfo=timezone.utc)
    except ValueError as error:
        raise ValueError(f"invalid time {text!r}") from error


#   parse a list of statuses ("404"), classes ("4xx"), and ranges ("500-503") into inclusive ranges
def parse_status(text: str) -> list[tuple[int, int]]:
    ranges = []
    for part in split_list(text):
        if re.fullmatch(r"[1-5]xx", part):
            low  = int(part[0]) * 100
            high = low + 99
        elif re.fullmatch(r"[0-9]{3}(-[0-9]{3})?", part):
            low  = int(part[:3])
            high = int(part[-3:])
        else:
            raise ValueError(f"invalid status {part!r}")
        if not 100 <= low <= high <= 599:
            raise ValueError(f"invalid status {part!r}")
        ranges.append((low, high))
    return ranges


#   parse a pattern, where only "*" is special
def parse_path(text: str) -> re.Pattern:
    return re.compile(".*".join(re.escape(part) for part in text.split("*")), re.DOTALL)


#   parse a list of methods
def parse_methods(text: str) -> set[str]:
    return { method.upper() for method in split_list(text) }


@dataclass
class Filters:
    """the given filters, where None selects everything"""
    since:   datetime | None               = None
    until:   datetime | None               = None
    status:  list[tuple[int, int]] | None  = None
    path:    re.Pattern | None             = None
    methods: set[str] | None               = None

    #   determine the checks which are necessary at all
    def checks(self) -> list[Callable[[Entry], bool]]:
        checks: list[Callable[[Entry], bool]] = []
        if self.since is not None:
            checks.append(lambda entry: entry.time >= self.since)
        if self.until is not None:
            checks.append(lambda entry: entry.time < self.until)
        if self.status is not None:
            checks.append(lambda entry: any(low <= entry.status <= high for low, high in self.status))
        if self.path is not None:
            checks.append(lambda entry: self.path.fullmatch(entry.path) is not None)
        if self.methods is not None:
            checks.append(lambda entry: entry.method.upper() in self.methods)
        return checks

    #   select the entries which match all filters
    def select(self, entries: list[Entry]) -> list[Entry]:
        checks = self.checks()
        return [ entry for entry in entries if all(check(entry) for check in checks) ]
