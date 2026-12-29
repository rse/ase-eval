"""The command line: options, output, and exit codes."""

import argparse
import sys
from datetime import timedelta
from typing import NoReturn

from agendalib.errors import DataError, UsageError
from agendalib.model import load_calendar
from agendalib.query import Item, Range, find_conflicts, find_free, find_items
from agendalib.times import (format_point, match, parse_date, parse_duration, parse_time,
                             parse_weekdays, parse_zone)


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise UsageError(" ".join(message.split()))


def parse_hours(text: str) -> tuple[timedelta, timedelta]:
    found  = match(r"(\d\d:\d\d)-(\d\d:\d\d)", text, "hours")
    points = []
    for part in found.groups():
        if part == "24:00" and len(points) == 1:
            points.append(timedelta(days=1))
        else:
            clock = parse_time(part)
            points.append(timedelta(hours=clock.hour, minutes=clock.minute))
    if points[1] <= points[0]:
        raise ValueError(f"invalid hours: {text!r}")
    return points[0], points[1]


def parse_options(argv: list[str]) -> argparse.Namespace:
    parser   = Parser(prog="agenda", allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in [ "list", "conflicts", "free" ]:
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument("file")
        command.add_argument("--from", dest="first", required=True)
        command.add_argument("--to", dest="last", required=True)
        command.add_argument("--timezone")
        if name == "free":
            command.add_argument("--hours", default="00:00-24:00")
            command.add_argument("--weekdays", default="MO,TU,WE,TH,FR,SA,SU")
            command.add_argument("--min", dest="minimum", default="30m")
        else:
            command.add_argument("--event")
    options = parser.parse_args(argv)
    try:
        options.first = parse_date(options.first)
        options.last  = parse_date(options.last)
        if options.last < options.first:
            raise ValueError("--to is before --from")
        if options.timezone is not None:
            options.timezone = parse_zone(options.timezone)
        if options.command == "free":
            options.hours    = parse_hours(options.hours)
            options.weekdays = parse_weekdays(options.weekdays.split(","))
            options.minimum  = timedelta(minutes=parse_duration(options.minimum, days=False).minutes)
    except ValueError as error:
        raise UsageError(str(error)) from None
    return options


def list_line(item: Item, span: Range) -> str:
    occurrence = item.occurrence
    if occurrence.event.all_day:
        first = occurrence.start.date()
        start = first.isoformat()
        end   = (first + timedelta(days=occurrence.duration.days - 1)).isoformat()
    else:
        start = format_point(item.start, span.zone)
        end   = format_point(item.end, span.zone)
    return f"{start}  {end}  {occurrence.event.id}  {occurrence.title}"


def run(argv: list[str]) -> list[str]:
    """Run a command and return the lines of its output."""
    options  = parse_options(argv)
    calendar = load_calendar(options.file)
    span     = Range(options.first, options.last, options.timezone or calendar.zone)
    if options.command == "free":
        slots = find_free(calendar, span, options.hours, options.weekdays, options.minimum)
        return [ f"{format_point(start, span.zone)}  {format_point(end, span.zone)}  "
                 f"{(end - start) // timedelta(minutes=1)}m" for start, end in slots ] or [ "no free slots" ]
    if options.event is not None and all(event.id != options.event for event in calendar.events):
        raise UsageError(f"unknown event: {options.event}")
    if options.command == "conflicts":
        return [ f"{format_point(conflict.start, span.zone)}  {format_point(conflict.end, span.zone)}  "
                 f"{conflict.first}  {conflict.second}"
                 for conflict in find_conflicts(calendar, span, options.event) ] or [ "no conflicts" ]
    return [ list_line(item, span) for item in find_items(calendar, span, options.event) ] or [ "no occurrences" ]


def main() -> NoReturn:
    try:
        lines = run(sys.argv[1:])
    except (UsageError, DataError) as error:
        print(f"agenda: error: {' '.join(str(error).split())}", file=sys.stderr)
        sys.exit(2 if isinstance(error, UsageError) else 3)
    print("\n".join(lines))
    sys.exit(0)
