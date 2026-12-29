"""Reading and checking the calendar file."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from agendalib.errors import DataError, UsageError
from agendalib.rules import Rule
from agendalib.times import (WEEKDAYS, Duration, match, parse_date, parse_duration,
                             parse_start, parse_time, parse_weekdays, parse_zone)


@dataclass
class Split:
    start:  datetime
    rule:   Rule | None
    values: dict


@dataclass
class Event:
    id:        str
    start:     datetime
    all_day:   bool
    zone:      ZoneInfo | None
    values:    dict
    rule:      Rule | None                = None
    removed:   set[datetime]              = field(default_factory=set)
    overrides: dict[datetime, dict]       = field(default_factory=dict)
    splits:    list[Split]                = field(default_factory=list)


@dataclass
class Calendar:
    zone:   ZoneInfo
    events: list[Event]


#   the keys of a rule which are allowed for certain frequencies only
RULE_KEYS = {
    "daily":   { "weekdays" },
    "weekly":  { "weekdays" },
    "monthly": { "nth", "monthEnd" },
    "yearly":  { "nth", "monthEnd" }
}


def check_object(value: object, what: str, required: set[str], optional: set[str]) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{what} is not an object")
    for key in sorted(required - value.keys()):
        raise ValueError(f"{what} without the key {key!r}")
    for key in sorted(value.keys() - required - optional):
        raise ValueError(f"{what} with the unknown key {key!r}")
    return value


def check_list(value: object, what: str) -> list:
    if not isinstance(value, list):
        raise ValueError(f"{what} is not a list")
    return value


def parse_number(value: object, what: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"invalid {what}: {value!r}")
    return value


def parse_title(value: object) -> str:
    if not isinstance(value, str) or value == "":
        raise ValueError(f"invalid title: {value!r}")
    return value


def parse_busy(value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"invalid busy: {value!r}")
    return value


def parse_nth(value: object) -> tuple[int, int]:
    found = match(r"([1-5]|-1)([A-Z]{2})", value, "nth")
    if found[2] not in WEEKDAYS:
        raise ValueError(f"invalid nth: {value!r}")
    return int(found[1]), WEEKDAYS.index(found[2])


def parse_month_end(value: object) -> str:
    if value not in ("skip", "last"):
        raise ValueError(f"invalid monthEnd: {value!r}")
    return value


def parse_rule(value: object) -> Rule:
    every = { "interval", "count", "until", "weekdays", "nth", "monthEnd" }
    check_object(value, "rule", { "freq" }, every)
    freq = value["freq"]
    if not isinstance(freq, str) or freq not in RULE_KEYS:
        raise ValueError(f"invalid freq: {freq!r}")
    for key in sorted(value.keys() & { "weekdays", "nth", "monthEnd" } - RULE_KEYS[freq]):
        raise ValueError(f"{key!r} is not possible with {freq!r}")
    for one, two in [ ("count", "until"), ("nth", "monthEnd") ]:
        if one in value and two in value:
            raise ValueError(f"{one!r} and {two!r} exclude each other")
    rule    = Rule(freq)
    parsers = {
        "interval": ("interval",  lambda v: parse_number(v, "interval")),
        "count":    ("count",     lambda v: parse_number(v, "count")),
        "until":    ("until",     parse_date),
        "weekdays": ("weekdays",  parse_weekdays),
        "nth":      ("nth",       parse_nth),
        "monthEnd": ("month_end", parse_month_end)
    }
    for key, (name, parser) in parsers.items():
        if key in value:
            setattr(rule, name, parser(value[key]))
    return rule


def parse_values(value: dict, all_day: bool) -> dict:
    """Parse the keys which an event, a split, and an override have in common."""
    parsers: dict[str, Callable] = {
        "title":    parse_title,
        "busy":     parse_busy,
        "duration": lambda v: parse_duration(v, clock=not all_day)
    }
    return { key: parser(value[key]) for key, parser in parsers.items() if key in value }


def parse_split(value: object, event: Event) -> Split:
    check_object(value, "split", { "from" }, { "time", "duration", "title", "busy", "rule" })
    start = parse_start(value["from"], event.all_day)
    if start <= event.start:
        raise ValueError(f"split not after the start: {value['from']!r}")
    values = parse_values(value, event.all_day)
    if "time" in value:
        if event.all_day:
            raise ValueError("'time' is not possible for an all-day event")
        values["time"] = parse_time(value["time"])
    return Split(start, parse_rule(value["rule"]) if "rule" in value else None, values)


def parse_event(value: dict, zone: ZoneInfo) -> Event:
    check_object(value, "event", { "id", "start" },
                 { "title", "duration", "timezone", "busy", "rule", "except", "overrides", "splits" })
    all_day = isinstance(value["start"], str) and "T" not in value["start"]
    if all_day and "timezone" in value:
        raise ValueError("'timezone' is not possible for an all-day event")
    if "timezone" in value:
        zone = parse_zone(value["timezone"])
    values = { "title": value["id"], "busy": not all_day,
               "duration": Duration(1, 0) if all_day else Duration(0, 60) }
    values.update(parse_values(value, all_day))
    event = Event(value["id"], parse_start(value["start"], all_day), all_day, None if all_day else zone, values)
    if "rule" in value:
        event.rule = parse_rule(value["rule"])
    event.removed = { parse_start(start, all_day) for start in check_list(value.get("except", []), "except") }
    for item in check_list(value.get("overrides", []), "overrides"):
        check_object(item, "override", { "occurrence" }, { "start", "duration", "title", "busy" })
        original = parse_start(item["occurrence"], all_day)
        if original in event.overrides:
            raise ValueError(f"more than one override of {item['occurrence']!r}")
        event.overrides[original] = parse_values(item, all_day)
        if "start" in item:
            event.overrides[original]["start"] = parse_start(item["start"], all_day)
    if "splits" in value and event.rule is None:
        raise ValueError("'splits' without a 'rule'")
    event.splits = [ parse_split(item, event) for item in check_list(value.get("splits", []), "splits") ]
    event.splits.sort(key=lambda split: split.start)
    if len({ split.start for split in event.splits }) < len(event.splits):
        raise ValueError("more than one split with the same 'from'")
    return event


def parse_calendar(value: object) -> Calendar:
    try:
        check_object(value, "calendar", { "events" }, { "timezone" })
        zone  = parse_zone(value.get("timezone", "UTC"))
        items = check_list(value["events"], "events")
    except ValueError as error:
        raise DataError(str(error)) from None
    events: dict[str, Event] = {}
    for item in items:
        name = item.get("id") if isinstance(item, dict) else None
        if not isinstance(name, str) or name == "" or any(char.isspace() for char in name):
            raise DataError("event without a valid 'id'")
        if name in events:
            raise DataError(f"event {name}: duplicate 'id'")
        try:
            events[name] = parse_event(item, zone)
        except ValueError as error:
            raise DataError(f"event {name}: {error}") from None
    return Calendar(zone, list(events.values()))


def load_calendar(path: str) -> Calendar:
    try:
        with open(path, "rb") as file:
            data = file.read()
    except OSError as error:
        raise UsageError(f"cannot read {path}: {error.strerror}") from None
    try:
        value = json.loads(data)
    except (ValueError, RecursionError) as error:
        raise DataError(f"invalid JSON: {error}") from None
    return parse_calendar(value)
