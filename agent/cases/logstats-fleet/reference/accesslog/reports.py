"""The five reports. Each one turns the selected entries into a report of plain values,
and knows nothing about the output formats."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta

from .parse import Entry

BAR_WIDTH   = 40
PERCENTILES = [ 50, 90, 95, 99 ]


@dataclass
class Report:
    """a table of values, where a single one is a list of fields instead of rows of the same kind"""
    columns: list[str]
    rows:    list[list] = field(default_factory=list)
    single:  bool       = False


#   divide and round half-up to one decimal, with integers only to be exact
def ratio(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return (20 * numerator + denominator) // (2 * denominator) / 10


#   the share in percent
def percent(part: int, total: int) -> float:
    return ratio(100 * part, total)


#   divide and round up to an integer
def divide_up(numerator: int, denominator: int) -> int:
    return -(-numerator // denominator)


#   the key figures of all entries
def summary(entries: list[Entry]) -> Report:
    size   = sum(entry.size for entry in entries)
    errors = sum(1 for entry in entries if entry.status >= 400)
    times  = [ entry.time for entry in entries ]
    stamp  = lambda time: time.replace(tzinfo=None).isoformat() + "Z"
    return Report([ "field", "value" ], [
        [ "requests",   len(entries) ],
        [ "hosts",      len({ entry.host for entry in entries }) ],
        [ "paths",      len({ entry.path for entry in entries }) ],
        [ "bytes",      size ],
        [ "average",    ratio(size, len(entries)) ],
        [ "errors",     errors ],
        [ "error_rate", percent(errors, len(entries)) ],
        [ "first",      stamp(min(times)) if times else None ],
        [ "last",       stamp(max(times)) if times else None ]
    ], single=True)


#   count the requests and sum up the sizes per key
def group(entries: list[Entry], key) -> list[list]:
    requests: Counter = Counter()
    size:     Counter = Counter()
    for entry in entries:
        requests[key(entry)] += 1
        size[key(entry)]     += entry.size
    return [ [ name, count, size[name], percent(count, len(entries)) ] for name, count in requests.items() ]


#   cut a path before its slash number depth + 1
def cut_path(path: str, depth: int | None) -> str:
    return path if depth is None else "/".join(path.split("/")[:depth + 1])


#   the most requested (or largest) paths
def paths(entries: list[Entry], top: int = 10, sort: str = "requests", depth: int | None = None) -> Report:
    rows   = group(entries, lambda entry: cut_path(entry.path, depth))
    column = 2 if sort == "bytes" else 1
    rows.sort(key=lambda row: (-row[column], row[0]))
    return Report([ "path", "requests", "bytes", "share" ], rows[:top])


#   the statuses which occur
def status(entries: list[Entry]) -> Report:
    return Report([ "status", "requests", "bytes", "share" ], sorted(group(entries, lambda entry: entry.status)))


#   the histogram over all hours, including the ones without requests
def hours(entries: list[Entry]) -> Report:
    report = Report([ "hour", "requests", "bar" ])
    counts = Counter(entry.time.replace(minute=0, second=0) for entry in entries)
    if counts:
        hour, last, highest = min(counts), max(counts), max(counts.values())
        while True:
            count = counts[hour]
            name  = hour.replace(tzinfo=None).isoformat(" ", "minutes")
            report.rows.append([ name, count, "#" * divide_up(count * BAR_WIDTH, highest) ])
            if hour >= last:
                break
            hour += timedelta(hours=1)
    return report


#   the percentiles of the sizes, by the nearest rank
def sizes(entries: list[Entry], percentiles: list[int] = PERCENTILES) -> Report:
    report = Report([ "percentile", "bytes" ])
    if entries:
        ordered = sorted(entry.size for entry in entries)
        report.rows.append([ "min", ordered[0] ])
        for number in sorted(set(percentiles)):
            report.rows.append([ f"p{number}", ordered[divide_up(number * len(ordered), 100) - 1] ])
        report.rows.append([ "max", ordered[-1] ])
    return report
