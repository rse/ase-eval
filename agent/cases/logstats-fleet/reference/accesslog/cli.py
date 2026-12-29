"""The command-line interface: options, error output, and exit codes."""

import argparse
import re
import sys
from collections.abc import Callable
from typing import NoReturn

from . import filters, parse, render, reports
from .errors import LogStatsError, UsageError

KINDS = [ "summary", "paths", "status", "hours", "sizes" ]


class Parser(argparse.ArgumentParser):
    """a parser which raises its errors instead of exiting"""

    def error(self, message: str) -> NoReturn:
        raise UsageError(" ".join(message.split()))


#   turn a ValueError of a value parser into an error naming the option
def value(convert: Callable) -> Callable:
    def wrapped(text: str) -> object:
        try:
            return convert(text)
        except ValueError as error:
            raise argparse.ArgumentTypeError(str(error)) from error
    return wrapped


#   parse a positive integer
def positive(text: str) -> int:
    if not re.fullmatch(r"[0-9]+", text) or int(text) == 0:
        raise ValueError(f"not a positive integer: {text!r}")
    return int(text)


#   parse the list of percentiles
def percentiles(text: str) -> list[int]:
    numbers = [ positive(part) for part in filters.split_list(text) ]
    if max(numbers) > 99:
        raise ValueError(f"not from 1 to 99: {max(numbers)}")
    return numbers


#   define the options
def create_parser() -> Parser:
    parser = Parser(prog="logstats", allow_abbrev=False, description="Print statistics about web server access logs.")
    option = parser.add_argument
    option("logs",          metavar="<log>",     nargs="*",  help="log to read (\"-\": standard input, *.gz: compressed)")
    option("--report",      choices=KINDS,       default="summary",               help="kind of the report")
    option("--format",      choices=[ *render.FORMATS ], default="table",         help="output format")
    option("--since",       metavar="<time>",    type=value(filters.parse_time),  help="only entries at or after the time")
    option("--until",       metavar="<time>",    type=value(filters.parse_time),  help="only entries before the time")
    option("--status",      metavar="<list>",    type=value(filters.parse_status), help="like 404,5xx,300-303")
    option("--path",        metavar="<pattern>", type=filters.parse_path,         help="like /api/*")
    option("--method",      metavar="<list>",    type=value(filters.parse_methods), help="like GET,HEAD")
    option("--top",         metavar="<n>",       type=value(positive), default=10, help="maximum number of paths")
    option("--sort",        choices=[ "requests", "bytes" ], default="requests",  help="order of the paths")
    option("--depth",       metavar="<n>",       type=value(positive),            help="group the paths by <n> levels")
    option("--percentiles", metavar="<list>",    type=value(percentiles), default=reports.PERCENTILES, help="like 25,50,75")
    option("--strict",      action="store_true",             help="fail on a malformed line")
    option("--no-header",   action="store_true",             help="leave out the column names")
    option("--output",      metavar="<file>",                help="write the report to a file")
    return parser


#   create the report selected by the options
def create_report(options: argparse.Namespace, entries: list[parse.Entry]) -> reports.Report:
    if options.report == "paths":
        return reports.paths(entries, options.top, options.sort, options.depth)
    if options.report == "sizes":
        return reports.sizes(entries, options.percentiles)
    return getattr(reports, options.report)(entries)


#   write the report to the output file or to stdout
def write(text: str, output: str | None) -> None:
    data = text.encode("utf-8", errors="replace")
    if output is None:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return
    try:
        with open(output, "wb") as file:
            file.write(data)
    except OSError as error:
        raise UsageError(f"cannot write {output}: {error.strerror}") from error


#   run the program with its arguments
def run(args: list[str]) -> None:
    options = create_parser().parse_intermixed_args(args)
    if not options.logs:
        raise UsageError("missing log")
    if options.since and options.until and options.since > options.until:
        raise UsageError("--since is later than --until")
    entries, malformed = parse.read_logs(options.logs, options.strict)
    selection = filters.Filters(options.since, options.until, options.status, options.path, options.method)
    report    = create_report(options, selection.select(entries))
    write(render.render(report, options.format, not options.no_header), options.output)
    if malformed > 0:
        lines = "line" if malformed == 1 else "lines"
        print(f"logstats: warning: {malformed} malformed {lines} skipped", file=sys.stderr)


def main() -> None:
    try:
        run(sys.argv[1:])
    except LogStatsError as error:
        print(f"logstats: error: {error}", file=sys.stderr)
        sys.exit(error.exit_code)
