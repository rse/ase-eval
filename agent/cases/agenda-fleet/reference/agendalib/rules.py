"""Recurrence rules: from a rule and its first day to the days of its occurrences."""

import calendar
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass
class Rule:
    freq:      str
    interval:  int                    = 1
    count:     int | None             = None
    until:     date | None            = None
    weekdays:  set[int] | None        = None
    nth:       tuple[int, int] | None = None
    month_end: str                    = "skip"


def nth_weekday(year: int, month: int, nth: int, weekday: int) -> date | None:
    """Find the nth (or with -1 the last) weekday of a month."""
    length = calendar.monthrange(year, month)[1]
    if nth == -1:
        last = date(year, month, length)
        return last - timedelta(days=(last.weekday() - weekday) % 7)
    first = date(year, month, 1)
    day   = 1 + (weekday - first.weekday()) % 7 + 7 * (nth - 1)
    return date(year, month, day) if day <= length else None


def day_in_month(rule: Rule, start: date, year: int, month: int) -> date | None:
    if rule.nth is not None:
        return nth_weekday(year, month, *rule.nth)
    length = calendar.monthrange(year, month)[1]
    if start.day <= length:
        return date(year, month, start.day)
    return date(year, month, length) if rule.month_end == "last" else None


def candidates(rule: Rule, start: date, horizon: date) -> Iterator[date]:
    """Generate all days fulfilling the rule in ascending order, up to about the horizon,
    regardless of the start within the first period, the count, and the until."""
    if rule.freq == "daily":
        day = start
        while day <= horizon:
            if rule.weekdays is None or day.weekday() in rule.weekdays:
                yield day
            day += timedelta(days=rule.interval)
    elif rule.freq == "weekly":
        monday   = start - timedelta(days=start.weekday())
        weekdays = sorted(rule.weekdays or { start.weekday() })
        while monday <= horizon:
            for weekday in weekdays:
                yield monday + timedelta(days=weekday)
            monday += timedelta(weeks=rule.interval)
    else:
        step  = rule.interval * (12 if rule.freq == "yearly" else 1)
        month = start.year * 12 + start.month - 1
        while month <= horizon.year * 12 + horizon.month - 1:
            day = day_in_month(rule, start, month // 12, month % 12 + 1)
            if day is not None:
                yield day
            month += step


def rule_days(rule: Rule, start: date, horizon: date) -> Iterator[date]:
    """Generate the days of all occurrences of the rule up to the horizon."""
    number = 0
    for day in candidates(rule, start, horizon):
        if day < start:
            continue
        if day > horizon or (rule.until is not None and day > rule.until):
            return
        yield day
        number += 1
        if number == rule.count:
            return
