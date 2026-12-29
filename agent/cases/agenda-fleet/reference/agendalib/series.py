"""The occurrences of an event: its rules with splits, exceptions, and overrides."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime

from agendalib.model import Event
from agendalib.rules import rule_days
from agendalib.times import Duration


@dataclass
class Occurrence:
    event:    Event
    original: datetime
    start:    datetime
    duration: Duration
    title:    str
    busy:     bool


def original_starts(event: Event, horizon: date) -> Iterator[datetime]:
    """Generate the original starts up to the horizon, one rule after the other."""
    if event.rule is None:
        yield event.start
        return
    parts = [ (event.start, event.rule) ]
    parts.extend((split.start, split.rule) for split in event.splits if split.rule is not None)
    for number, (start, rule) in enumerate(parts):
        limit = parts[number + 1][0] if number + 1 < len(parts) else None
        for day in rule_days(rule, start.date(), horizon):
            original = datetime.combine(day, start.time())
            if limit is not None and original >= limit:
                break
            yield original


def occurrences(event: Event, horizon: date) -> Iterator[Occurrence]:
    """Generate all occurrences with an original start up to the horizon, and the ones
    after it which are moved by an override."""
    horizon = max([ horizon, *(original.date() for original in event.overrides) ])
    for original in original_starts(event, horizon):
        if original in event.removed:
            continue
        values = dict(event.values)
        for split in event.splits:
            if split.start <= original:
                values.update(split.values)
        start = original
        if "time" in values:
            start = datetime.combine(original.date(), values.pop("time"))
        values = { "start": start, **values, **event.overrides.get(original, {}) }
        yield Occurrence(event, original, **values)
