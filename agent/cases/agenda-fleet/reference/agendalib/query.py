"""The queries: occurrences in a range, conflicts, and free slots."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

from agendalib.model import Calendar
from agendalib.series import Occurrence, occurrences
from agendalib.times import end_of, midnight, resolve


@dataclass
class Range:
    first: date
    last:  date
    zone:  ZoneInfo

    @property
    def start(self) -> datetime:
        return midnight(self.first, self.zone)

    @property
    def end(self) -> datetime:
        return midnight(self.last + timedelta(days=1), self.zone)


class Item(NamedTuple):
    """An occurrence with its actual points in time."""
    start:      datetime
    end:        datetime
    occurrence: Occurrence


class Conflict(NamedTuple):
    start:  datetime
    end:    datetime
    first:  str
    second: str


def item_of(occurrence: Occurrence, zone: ZoneInfo) -> Item:
    """Determine the points in time, where all-day occurrences follow the output zone."""
    zone  = occurrence.event.zone or zone
    start = resolve(occurrence.start, zone)
    if occurrence.event.all_day:
        end = midnight(occurrence.start.date() + timedelta(days=occurrence.duration.days), zone)
    else:
        end = end_of(start, occurrence.duration, zone)
    return Item(start, end, occurrence)


def find_items(calendar: Calendar, span: Range, only: str | None = None) -> list[Item]:
    """Find all occurrences in the range. A split moves an occurrence by less than a day, and
    two zones differ by at most about a day, hence the three days added to the horizon."""
    horizon = span.last + timedelta(days=3)
    items   = [ item_of(occurrence, span.zone)
                for event in calendar.events if only is None or event.id == only
                for occurrence in occurrences(event, horizon) ]
    items   = [ item for item in items if item.start < span.end and item.end > span.start ]
    return sorted(items, key=lambda item: (item.start, item.end, item.occurrence.event.id, item.occurrence.original))


def find_conflicts(calendar: Calendar, span: Range, only: str | None = None) -> list[Conflict]:
    items = [ item for item in find_items(calendar, span) if item.occurrence.busy ]
    found = []
    for number, one in enumerate(items):
        for two in items[number + 1:]:
            if two.start >= one.end:
                break
            names    = (one.occurrence.event.id, two.occurrence.event.id)
            conflict = Conflict(two.start, min(one.end, two.end), *names)
            if (only is None or only in names) and conflict.start < span.end and conflict.end > span.start:
                found.append(conflict)
    return sorted(found)


def find_free(calendar: Calendar, span: Range, hours: tuple[timedelta, timedelta],
              weekdays: set[int], minimum: timedelta) -> list[tuple[datetime, datetime]]:
    """Find the free slots, where the hours are the distances from 00:00."""
    items = [ item for item in find_items(calendar, span) if item.occurrence.busy ]
    slots = []
    day   = datetime.combine(span.first, datetime.min.time())
    while day.date() <= span.last:
        if day.weekday() in weekdays:
            position, end = (resolve(day + hour, span.zone) for hour in hours)
            for item in items:
                if item.start >= end:
                    break
                if item.start - position >= minimum:
                    slots.append((position, item.start))
                position = max(position, item.end)
            if end - position >= minimum:
                slots.append((position, end))
        day += timedelta(days=1)
    return slots
