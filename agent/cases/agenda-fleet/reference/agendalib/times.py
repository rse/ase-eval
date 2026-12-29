"""Local times, time zones, and durations. The parsers raise a ValueError."""

import re
from datetime import date, datetime, time, timedelta, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo

WEEKDAYS = [ "MO", "TU", "WE", "TH", "FR", "SA", "SU" ]


class Duration(NamedTuple):
    days:    int
    minutes: int


def match(pattern: str, text: object, what: str) -> re.Match:
    found = re.fullmatch(pattern, text, re.ASCII) if isinstance(text, str) else None
    if found is None:
        raise ValueError(f"invalid {what}: {text!r}")
    return found


def parse_date(text: object) -> date:
    found = match(r"(\d{4})-(\d\d)-(\d\d)", text, "date")
    try:
        return date(*map(int, found.groups()))
    except ValueError:
        raise ValueError(f"invalid date: {text!r}") from None


def parse_time(text: object) -> time:
    found = match(r"([01]\d|2[0-3]):([0-5]\d)", text, "time")
    return time(int(found[1]), int(found[2]))


def parse_start(text: object, all_day: bool) -> datetime:
    """Parse a start, where the one of an all-day event is the 00:00 of its day."""
    if all_day:
        return datetime.combine(parse_date(text), time())
    found = match(r"([^T]*)T([^T]*)", text, "start")
    return datetime.combine(parse_date(found[1]), parse_time(found[2]))


def parse_duration(text: object, days: bool = True, clock: bool = True) -> Duration:
    """Parse a duration, optionally without a part for the days resp. for the time."""
    found = match(r"(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?", text, "duration")
    if (found[1] is not None and not days) or ((found[2] or found[3]) is not None and not clock):
        raise ValueError(f"duration not allowed here: {text!r}")
    duration = Duration(int(found[1] or 0), int(found[2] or 0) * 60 + int(found[3] or 0))
    if duration == (0, 0):
        raise ValueError(f"invalid duration: {text!r}")
    return duration


def parse_weekdays(names: object) -> set[int]:
    if not isinstance(names, list) or names == [] or any(name not in WEEKDAYS for name in names):
        raise ValueError(f"invalid weekdays: {names!r}")
    return { WEEKDAYS.index(name) for name in names }


def parse_zone(name: object) -> ZoneInfo:
    try:
        if isinstance(name, str) and name != "":
            return ZoneInfo(name)
    except (OSError, ValueError, LookupError):
        pass
    raise ValueError(f"unknown time zone: {name!r}")


def resolve(local: datetime, zone: ZoneInfo) -> datetime:
    """Turn a local time into a point in time (in UTC). With "fold=0", zoneinfo takes the
    first of two times, and the offset before the gap for a time which does not exist."""
    return local.replace(tzinfo=zone, fold=0).astimezone(timezone.utc)


def midnight(day: date, zone: ZoneInfo) -> datetime:
    return resolve(datetime.combine(day, time()), zone)


def end_of(start: datetime, duration: Duration, zone: ZoneInfo) -> datetime:
    """Add a duration to a point in time: first calendar days, then elapsed time."""
    if duration.days > 0:
        local = start.astimezone(zone).replace(tzinfo=None)
        start = resolve(local + timedelta(days=duration.days), zone)
    return start + timedelta(minutes=duration.minutes)


def format_point(point: datetime, zone: ZoneInfo) -> str:
    return point.astimezone(zone).isoformat(timespec="minutes")
