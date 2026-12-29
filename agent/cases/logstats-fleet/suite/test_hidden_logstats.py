"""Hidden suite of the case "logstats-fleet": the behavior of "logstats.py", black
box, with each test following from the text of the plan (never seen by the agents)."""

import csv
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

PROJECT = os.path.abspath(os.environ.get("AGENT_TEST_PROJECT", "."))
PROGRAM = os.path.join(PROJECT, "logstats.py")


#   one line in the combined format
def line(path: str = "/", status: int = 200, size: int | str = 0, time: str = "05/Mar/2026:12:00:00 +0000",
         method: str = "GET", host: str = "192.0.2.1", request: str | None = None, tail: str = ' "-" "test"') -> str:
    request = f"{method} {path} HTTP/1.1" if request is None else request
    return f'{host} - - [{time}] "{request}" {status} {size}{tail}\n'


#   one JSON line, where None as a value leaves out the key
def jline(**changes: object) -> str:
    data = { "time": "2026-03-05T12:00:00Z", "host": "192.0.2.1", "method": "GET", "path": "/", "status": 200, "size": 0, **changes }
    return json.dumps({ key: value for key, value in data.items() if value is not None }) + "\n"


class Case(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name

    def path(self, name: str) -> str:
        return os.path.join(self.tmp, name)

    def write(self, name: str, content: str | bytes) -> None:
        with open(self.path(name), "wb") as file:
            file.write(content.encode("utf-8") if isinstance(content, str) else content)

    #   run the program on the logs already written
    def call(self, *args: str, stdin: str | bytes = b"", env: dict | None = None) -> subprocess.CompletedProcess:
        result = subprocess.run([ sys.executable, PROGRAM, *args ], cwd=self.tmp, capture_output=True, timeout=30,
                                input=stdin.encode("utf-8") if isinstance(stdin, str) else stdin,
                                env={ **os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {}) })
        result.stdout = result.stdout.decode("utf-8")
        result.stderr = result.stderr.decode("utf-8")
        return result

    #   run the program on a log with the content, which has to succeed
    def out(self, log: str | bytes, *args: str) -> str:
        self.write("a.log", log)
        result = self.call(*args, "a.log")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    #   the rows of a report as CSV without the header
    def rows(self, log: str | bytes, *args: str) -> list[list[str]]:
        return list(csv.reader(io.StringIO(self.out(log, "--format", "csv", *args))))[1:]

    def summary(self, log: str | bytes, *args: str) -> dict:
        return json.loads(self.out(log, "--format", "json", *args))

    #   the first column of the report "paths"
    def paths(self, log: str | bytes, *args: str) -> list[str]:
        return [ row[0] for row in self.rows(log, "--report", "paths", *args) ]

    #   the number of valid and malformed lines
    def valid(self, log: str | bytes) -> tuple[int, int]:
        self.write("a.log", log)
        result = self.call("--format", "json", "a.log")
        self.assertEqual(result.returncode, 0, result.stderr)
        words = result.stderr.split()
        return json.loads(result.stdout)["requests"], int(words[2]) if words else 0

    #   each of the lines has to be malformed
    def malformed(self, *lines: str) -> None:
        for bad in lines:
            with self.subTest(line=bad):
                self.assertEqual(self.valid(line() + bad), (1, 1))

    def fails(self, code: int, *args: str, message: str = "") -> str:
        result = self.call(*args)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertRegex(result.stderr, r"\Alogstats: error: [^\n]+\n\Z")
        self.assertIn(message, result.stderr)
        return result.stderr


class TestInput(Case):

    #   Invocation: the report "summary" as a table is the default
    def test_input_defaults(self) -> None:
        log = line()
        self.assertEqual(self.out(log), self.out(log, "--report", "summary", "--format", "table"))

    #   Invocation: several logs are read as one
    def test_input_several_logs(self) -> None:
        self.write("b.log", line("/b") + line("/a"))
        self.assertEqual(self.rows(line("/a"), "--report", "paths", "b.log"), [ [ "/a", "2", "0", "66.7" ], [ "/b", "1", "0", "33.3" ] ])

    #   Options: between and after the logs, and with "="
    def test_input_option_positions(self) -> None:
        self.write("a.log", line("/a"))
        self.write("b.log", line("/b"))
        result = self.call("--report=paths", "a.log", "--format", "csv", "b.log", "--top=1")
        self.assertEqual((result.returncode, result.stdout), (0, "path,requests,bytes,share\n/a,1,0,50.0\n"), result.stderr)

    #   Options: no abbreviations
    def test_input_no_abbreviation(self) -> None:
        self.write("a.log", line())
        self.fails(2, "--rep", "paths", "a.log", message="--rep")

    #   Options: the last value counts
    def test_input_last_option_counts(self) -> None:
        self.assertEqual(self.paths(line("/a", 200) + line("/b", 404), "--status", "200", "--status", "404"), [ "/b" ])

    #   Logs: "-" is the standard input, also together with files
    def test_input_stdin(self) -> None:
        self.write("a.log", line())
        result = self.call("--format", "json", "a.log", "-", stdin=line() + line())
        self.assertEqual(json.loads(result.stdout)["requests"], 3)

    #   Logs: "*.gz" is decompressed
    def test_input_gzip(self) -> None:
        self.write("a.log.gz", gzip.compress((line() + line()).encode()))
        result = self.call("--format", "json", "a.log.gz")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["requests"], 2)

    #   Lines: "\r\n", no line end at the end, and ignored lines
    def test_input_lines(self) -> None:
        log = line("/a").replace("\n", "\r\n") + "\n  \t \n\r\n" + jline(path="/b").replace("\n", "\r\n") + line("/c").rstrip("\n")
        self.assertEqual(self.valid(log), (3, 0))

    #   Lines: invalid UTF-8 is replaced
    def test_input_invalid_utf8(self) -> None:
        self.assertEqual(self.paths(line("/a\0b").encode().replace(b"\0", b"\xff")), [ "/a\ufffdb" ])

    #   Line Formats: both formats in one log
    def test_input_mixed_formats(self) -> None:
        self.assertEqual(self.paths(line("/a") + jline(path="/b") + line("/c")), [ "/a", "/b", "/c" ])


class TestParse(Case):

    #   Combined Format: referer and agent can be missing, but only both
    def test_parse_common_format(self) -> None:
        self.assertEqual(self.valid(line(tail="")), (1, 0))
        self.malformed(line(tail=' "-"'))

    #   Combined Format: violations
    def test_parse_combined_malformed(self) -> None:
        self.malformed("garbage\n", line(tail=' "-" "x" "y"'), line().replace(" - - ", " - "), line().replace("[", "").replace("]", ""))

    #   Quoted Fields: escaped quotes and backslashes
    def test_parse_quoted_fields(self) -> None:
        log = line(r'/a\"b') + line(r"/c\\d") + line(r"/e\x41") + line("/f", tail=r' "-" "say \"hi\" \\"')
        self.assertEqual(self.paths(log), [ '/a"b', r"/c\d", r"/e\x41", "/f" ])

    #   Time: conversion to UTC, also across the end of a year
    def test_parse_time_offset(self) -> None:
        log = line(time="01/Jan/2026:00:15:00 +0530") + line(time="31/Dec/2025:23:30:00 -0100")
        result = self.summary(log)
        self.assertEqual((result["first"], result["last"]), ("2025-12-31T18:45:00Z", "2026-01-01T00:30:00Z"))

    #   Malformed Lines: times which do not exist or have another form
    def test_parse_time_malformed(self) -> None:
        self.malformed(line(time="30/Feb/2026:12:00:00 +0000"), line(time="05/Mar/2026:24:00:00 +0000"),
                       line(time="05/Foo/2026:12:00:00 +0000"), line(time="05/Mar/2026:12:00:00"))

    #   Request: exactly three parts
    def test_parse_request_malformed(self) -> None:
        self.malformed(line(request="GET /"), line(request="GET /a b HTTP/1.1"), line(request=""))

    #   Request: the exception "-"
    def test_parse_request_dash(self) -> None:
        self.assertEqual(self.rows(line(request="-", status=408), "--report", "paths", "--method", "-"), [ [ "-", "1", "0", "100.0" ] ])

    #   Status and Size: the ranges, and "-" as the size
    def test_parse_status_and_size(self) -> None:
        self.assertEqual(self.summary(line(size="-") + line(size=7, status=599) + line(status=100))["bytes"], 7)
        self.malformed(line(status=99), line(status=600), line(size=-1), line(size="x"))

    #   JSON Lines: all keys, "size" missing or null, other keys, and offsets
    def test_parse_json(self) -> None:
        log = jline(size=5, time="2026-03-05T12:00:00+02:00", agent="x") + jline(size=None) + jline().replace('"size": 0', '"size": null')
        self.assertEqual(self.valid(log), (3, 0))
        result = self.summary(log)
        self.assertEqual((result["bytes"], result["first"]), (5, "2026-03-05T10:00:00Z"))

    #   JSON Lines: missing keys, wrong types, wrong values
    def test_parse_json_malformed(self) -> None:
        self.malformed("{\n", jline(host=None), jline(status=None), jline(path=""), jline(method=7), jline(time="2026-03-05"),
                       jline(time="2026-03-05T12:00:00"), jline(time="2026-02-30T12:00:00Z"), jline(status=600), jline(size=-1))

    #   JSON Lines: strings, fractions, and booleans are not integers
    def test_parse_json_integers(self) -> None:
        self.malformed(jline(status="200"), jline(status=200.5), jline(size="1"), jline(size=1.5), jline(size=True))

    #   Path: cut before the query, otherwise as written
    def test_parse_path(self) -> None:
        log = line("/a?x=1") + line("/a?y?z") + jline(path="/a?") + line("/A") + line("/%61")
        self.assertEqual(self.rows(log, "--report", "paths"), [ [ "/a", "3", "0", "60.0" ], [ "/%61", "1", "0", "20.0" ], [ "/A", "1", "0", "20.0" ] ])

    #   Malformed Lines: the warning, counted over all logs and regardless of the filters
    def test_parse_warning(self) -> None:
        self.write("a.log", "x\n" + line())
        self.write("b.log", line() + "y\n{}\n")
        result = self.call("a.log", "b.log", "--status", "404")
        self.assertEqual((result.returncode, result.stderr), (0, "logstats: warning: 3 malformed lines skipped\n"))
        result = self.call("a.log")
        self.assertEqual((result.returncode, result.stderr), (0, "logstats: warning: 1 malformed line skipped\n"))

    #   Strict: the first malformed line, counting the ignored ones
    def test_parse_strict(self) -> None:
        self.write("a.log", line())
        self.write("b.log", line() + "\n\n" + "x\n" + "y\n")
        self.assertEqual(self.fails(3, "--strict", "a.log", "b.log"), "logstats: error: b.log:4: malformed line\n")
        self.assertEqual(self.call("--strict", "a.log").returncode, 0)


class TestFilter(Case):
    TIMES = "".join(line(f"/{i}", time=time) for i, time in enumerate([
        "04/Mar/2026:23:59:59 +0000", "05/Mar/2026:00:00:00 +0000", "05/Mar/2026:12:00:00 +0000", "06/Mar/2026:00:30:00 +0100" ]))

    #   Time Filter: including the start, excluding the end
    def test_filter_time_limits(self) -> None:
        self.assertEqual(self.paths(self.TIMES, "--since", "2026-03-05T12:00:00"), [ "/2", "/3" ])
        self.assertEqual(self.paths(self.TIMES, "--until", "2026-03-05T12:00:00"), [ "/0", "/1" ])

    #   Time Filter: a date is the start of the day in UTC
    def test_filter_time_date(self) -> None:
        self.assertEqual(self.paths(self.TIMES, "--since", "2026-03-05"), [ "/1", "/2", "/3" ])
        self.assertEqual(self.paths(self.TIMES, "--until", "2026-03-05"), [ "/0" ])

    #   Status Filter: single ones, classes, and ranges
    def test_filter_status(self) -> None:
        log = "".join(line(f"/{status}", status) for status in [ 200, 299, 301, 404, 499, 500, 503, 504 ])
        self.assertEqual(self.paths(log, "--status", "404"), [ "/404" ])
        self.assertEqual(self.paths(log, "--status", "2xx"), [ "/200", "/299" ])
        self.assertEqual(self.paths(log, "--status", "500-503"), [ "/500", "/503" ])
        self.assertEqual(self.paths(log, "--status", "301,4xx,504-504"), [ "/301", "/404", "/499", "/504" ])

    #   Path Filter: the whole path, case-sensitive, "*" also for "/" and nothing
    def test_filter_path(self) -> None:
        log = "".join(map(line, [ "/api", "/api/", "/api/v1/x", "/API/v1", "/my/api/x" ]))
        self.assertEqual(self.paths(log, "--path", "/api"), [ "/api" ])
        self.assertEqual(self.paths(log, "--path", "/api/*"), [ "/api/", "/api/v1/x" ])
        self.assertEqual(self.paths(log, "--path", "*/api/*x"), [ "/api/v1/x", "/my/api/x" ])

    #   Path Filter: all other characters stand for themselves
    def test_filter_path_literal(self) -> None:
        log = "".join(map(line, [ "/a.b", "/axb", "/[ab]", "/a", "/ab" ]))
        self.assertEqual(self.paths(log, "--path", "/a.b"), [ "/a.b" ])
        self.assertEqual(self.paths(log, "--path", "/[ab]"), [ "/[ab]" ])
        self.assertEqual(self.paths(log, "--path", "/a?"), [])

    #   Method Filter: a list, case-insensitive
    def test_filter_method(self) -> None:
        log = line("/a", method="GET") + line("/b", method="post") + line("/c", method="PUT")
        self.assertEqual(self.paths(log, "--method", "get,POST"), [ "/a", "/b" ])

    #   Combined Filters: all have to match, and the shares are about the selected ones
    def test_filter_combined(self) -> None:
        log = line("/a", 404) + line("/a", 200) + line("/b", 404) + line("/a", 404, method="PUT") + line("/a/c", 404)
        self.assertEqual(self.rows(log, "--report", "paths", "--status", "404", "--method", "GET", "--path", "/a*"),
                         [ [ "/a", "1", "0", "50.0" ], [ "/a/c", "1", "0", "50.0" ] ])


class TestReport(Case):

    #   Summary Report: all rows
    def test_report_summary(self) -> None:
        log = line("/a", 200, 1000, "05/Mar/2026:12:00:00 +0000") + line("/b?x", 400, 500, "05/Mar/2026:10:00:00 +0000") \
            + line("/b", 399, 2, "05/Mar/2026:11:00:00 +0000", host="192.0.2.2")
        self.assertEqual(self.out(log, "--format", "csv"), "field,value\nrequests,3\nhosts,2\npaths,2\nbytes,1502\naverage,500.7\n"
                         "errors,1\nerror_rate,33.3\nfirst,2026-03-05T10:00:00Z\nlast,2026-03-05T12:00:00Z\n")

    #   Rounding: half-up from the exact value
    def test_report_rounding(self) -> None:
        result = self.summary(line(status=500, size=1) + line() * 15)
        self.assertEqual((result["average"], result["error_rate"]), (0.1, 6.3))
        self.assertEqual(self.summary(line(size=1) + line() * 3)["average"], 0.3)

    #   Sorting: by requests, or by bytes, then by path
    def test_report_paths_sorting(self) -> None:
        log = line("/b", size=9) + line("/a", size=9) + line("/c") * 2 + line("/B", size=1)
        self.assertEqual(self.paths(log), [ "/c", "/B", "/a", "/b" ])
        self.assertEqual(self.paths(log, "--sort", "bytes"), [ "/a", "/b", "/B", "/c" ])
        self.assertEqual(self.paths(log, "--sort", "requests"), [ "/c", "/B", "/a", "/b" ])

    #   Top: the default of 10, and the shares of all requests
    def test_report_paths_top(self) -> None:
        log = "".join(line(f"/{i:02}") for i in range(20))
        self.assertEqual(self.paths(log), [ f"/{i:02}" for i in range(10) ])
        self.assertEqual(self.rows(log, "--report", "paths", "--top", "1"), [ [ "/00", "1", "0", "5.0" ] ])
        self.assertEqual(len(self.paths(log, "--top", "100")), 20)

    #   Depth: grouping by the first levels
    def test_report_paths_depth(self) -> None:
        log = line("/api/v1/orders", size=1) + line("/api/", size=2) + line("/api", size=4) + line("/") + line("/api/v1/items")
        self.assertEqual(self.rows(log, "--report", "paths", "--depth", "1"), [ [ "/api", "4", "7", "80.0" ], [ "/", "1", "0", "20.0" ] ])
        self.assertEqual(self.paths(log, "--depth", "2"), [ "/api/v1", "/", "/api", "/api/" ])

    #   Depth: the path filter sees the whole path
    def test_report_paths_depth_filter(self) -> None:
        self.assertEqual(self.paths(line("/a/x") + line("/b/y"), "--depth", "1", "--path", "*/y"), [ "/b" ])

    #   Status Report: one row per status, ascending
    def test_report_status(self) -> None:
        log = line(status=404, size=5) + line(status=200, size=1) + line(status=404, size=6)
        self.assertEqual(self.out(log, "--report", "status", "--format", "csv"),
                         "status,requests,bytes,share\n200,1,1,33.3\n404,2,11,66.7\n")

    #   Hours Report: all hours between the first and the last one, across midnight
    def test_report_hours(self) -> None:
        log = line(time="06/Mar/2026:01:00:00 +0000") + line(time="05/Mar/2026:22:59:59 +0000") + line(time="05/Mar/2026:22:00:00 +0000")
        self.assertEqual(self.out(log, "--report", "hours", "--format", "csv"),
                         "hour,requests\n2026-03-05 22:00,2\n2026-03-05 23:00,0\n2026-03-06 00:00,0\n2026-03-06 01:00,1\n")

    #   Bar: scaled to 40 characters and rounded up, in the table only
    def test_report_hours_bar(self) -> None:
        log = line(time="05/Mar/2026:10:00:00 +0000") + line(time="05/Mar/2026:12:00:00 +0000") * 81 \
            + line(time="05/Mar/2026:13:00:00 +0000") * 41
        bars = [ row[2:] for row in map(str.split, self.out(log, "--report", "hours", "--no-header").splitlines()) ]
        self.assertEqual([ len("".join(bar[1:])) for bar in bars ], [ 1, 0, 40, 21 ])
        self.assertEqual(json.loads(self.out(line(), "--report", "hours", "--format", "json")), [ { "hour": "2026-03-05 12:00", "requests": 1 } ])

    #   Percentile: the smallest and the largest size, and the default percentiles
    def test_report_sizes(self) -> None:
        log = "".join(line(size=size) for size in [ 30, 10, 20 ])
        self.assertEqual(self.rows(log, "--report", "sizes"),
                         [ [ "min", "10" ], [ "p50", "20" ], [ "p90", "30" ], [ "p95", "30" ], [ "p99", "30" ], [ "max", "30" ] ])

    #   Percentile: the exact position
    def test_report_sizes_exact(self) -> None:
        log = "".join(line(size=size) for size in range(1, 101))
        numbers = list(range(1, 100))
        self.assertEqual(self.rows(log, "--report", "sizes", "--percentiles", ",".join(map(str, numbers))),
                         [ [ "min", "1" ], *([ f"p{n}", str(n) ] for n in numbers), [ "max", "100" ] ])

    #   Percentile List: sorted, and without duplicates
    def test_report_sizes_list(self) -> None:
        self.assertEqual([ row[0] for row in self.rows(line(), "--report", "sizes", "--percentiles", "75,5,75,10") ],
                         [ "min", "p5", "p10", "p75", "max" ])


class TestFormat(Case):

    #   Table: the alignment of the columns
    def test_format_table(self) -> None:
        self.assertEqual(self.out(line("/a", size=1500) + line("/b"), "--report", "paths"),
                         "path  requests  bytes  share\n----  --------  -----  -----\n"
                         "/a           1  1,500  50.0%\n/b           1      0  50.0%\n")

    #   Table: the summary, with the thousands separators and the percentage
    def test_format_table_summary(self) -> None:
        self.assertEqual(self.out(line(size=1234567) + line(status=404)).splitlines(), [
            "field                      value",
            "----------  --------------------",
            "requests                       2",
            "hosts                          1",
            "paths                          1",
            "bytes                  1,234,567",
            "average                617,283.5",
            "errors                         1",
            "error_rate                 50.0%",
            "first       2026-03-05T12:00:00Z",
            "last        2026-03-05T12:00:00Z" ])

    #   Table: a left-aligned last column, and no spaces at the end of a line
    def test_format_table_hours(self) -> None:
        log = line(time="05/Mar/2026:10:00:00 +0000") + line(time="05/Mar/2026:12:00:00 +0000")
        self.assertEqual(self.out(log, "--report", "hours").splitlines(), [
            "hour              requests  bar",
            "----------------  --------  " + "-" * 40,
            "2026-03-05 10:00         1  " + "#" * 40,
            "2026-03-05 11:00         0",
            "2026-03-05 12:00         1  " + "#" * 40 ])

    #   Long Paths: shortened in the table only, after the grouping
    def test_format_long_paths(self) -> None:
        exact, long1, long2 = "/" + "a" * 39, "/" + "b" * 39 + "1", "/" + "b" * 39 + "2"
        log = line(exact) + line(long1) + line(long2)
        shown = [ row.split()[0] for row in self.out(log, "--report", "paths", "--no-header").splitlines() ]
        self.assertEqual(shown, [ exact, "/" + "b" * 36 + "...", "/" + "b" * 36 + "..." ])
        self.assertEqual(self.paths(log), [ exact, long1, long2 ])

    #   CSV: quotes only where necessary, and plain numbers
    def test_format_csv(self) -> None:
        log = line("/a,b", size=1234567) + line(r"/c\"d") + line("/e;f'g")
        self.assertEqual(self.out(log, "--report", "paths", "--format", "csv"),
                         'path,requests,bytes,share\n"/a,b",1,1234567,33.3\n"/c""d",1,0,33.3\n/e;f\'g,1,0,33.3\n')

    #   JSON: the types and the order of the keys
    def test_format_json_values(self) -> None:
        summary = self.summary(line(size=1500))
        self.assertEqual(list(summary.items()), [ ("requests", 1), ("hosts", 1), ("paths", 1), ("bytes", 1500), ("average", 1500),
            ("errors", 0), ("error_rate", 0), ("first", "2026-03-05T12:00:00Z"), ("last", "2026-03-05T12:00:00Z") ])
        status = json.loads(self.out(line() * 2 + line(status=404), "--report", "status", "--format", "json"))
        self.assertEqual([ list(row.items()) for row in status ], [
            [ ("status", 200), ("requests", 2), ("bytes", 0), ("share", 66.7) ],
            [ ("status", 404), ("requests", 1), ("bytes", 0), ("share", 33.3) ] ])

    #   JSON: the layout
    def test_format_json_layout(self) -> None:
        rows = [ { "percentile": "min", "bytes": 7 }, { "percentile": "p50", "bytes": 7 }, { "percentile": "max", "bytes": 7 } ]
        self.assertEqual(self.out(line(size=7), "--report", "sizes", "--percentiles", "50", "--format", "json"), json.dumps(rows, indent=2) + "\n")
        self.assertIn('"/ä"', self.out(line("/ä"), "--report", "paths", "--format", "json"))

    #   No Entries: the summary
    def test_format_empty_summary(self) -> None:
        self.assertEqual(self.summary("")["first"], None)
        self.assertEqual(self.rows(line(), "--status", "404"), [ [ "requests", "0" ], [ "hosts", "0" ], [ "paths", "0" ], [ "bytes", "0" ],
            [ "average", "0.0" ], [ "errors", "0" ], [ "error_rate", "0.0" ], [ "first", "" ], [ "last", "" ] ])
        self.assertEqual([ row.split()[1] for row in self.out("").splitlines()[2:] ], [ "0", "0", "0", "0", "0.0", "0", "0.0%", "-", "-" ])

    #   No Entries: the other reports
    def test_format_empty_others(self) -> None:
        for report, names in { "paths": "path,requests,bytes,share", "status": "status,requests,bytes,share",
                               "hours": "hour,requests", "sizes": "percentile,bytes" }.items():
            with self.subTest(report=report):
                self.assertEqual(self.out("", "--report", report, "--format", "csv"), names + "\n")
                self.assertEqual(self.out("", "--report", report, "--format", "json"), "[]\n")
        self.assertEqual(self.out("", "--report", "sizes"), "percentile  bytes\n----------  -----\n")

    #   No Header: in all formats
    def test_format_no_header(self) -> None:
        self.assertEqual(self.out(line("/a"), "--report", "paths", "--no-header"), "/a           1      0  100.0%\n")
        self.assertEqual(self.out(line("/a"), "--report", "paths", "--no-header", "--format", "csv"), "/a,1,0,100.0\n")
        self.assertEqual(self.summary(line(), "--no-header"), self.summary(line()))


class TestErrors(Case):

    #   Output File: instead of stdout, replacing the content
    def test_output_file(self) -> None:
        self.write("report.txt", "old " * 1000)
        self.assertEqual(self.out(line("/ä"), "--report", "paths", "--format", "csv", "--output", "report.txt"), "")
        with open(self.path("report.txt"), "rb") as file:
            self.assertEqual(file.read().decode("utf-8"), "path,requests,bytes,share\n/ä,1,0,100.0\n")

    #   Output File: unchanged after an error
    def test_output_file_kept(self) -> None:
        self.write("report.txt", "old")
        self.write("a.log", "x\n")
        self.fails(3, "--strict", "--output", "report.txt", "a.log")
        self.fails(2, "--output", "report.txt", "missing.log")
        with open(self.path("report.txt"), encoding="utf-8") as file:
            self.assertEqual(file.read(), "old")

    #   Output File: stdout is UTF-8 regardless of the locale
    def test_output_utf8(self) -> None:
        self.write("a.log", line("/ä"))
        result = self.call("--report", "paths", "--format", "csv", "a.log",
                           env={ "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0" })
        self.assertEqual(result.stdout, "path,requests,bytes,share\n/ä,1,0,100.0\n", result.stderr)

    #   Usage Errors: files, named in the message
    def test_error_files(self) -> None:
        self.write("a.log", line())
        self.write("bad.gz", "no gzip")
        self.fails(2)
        self.fails(2, "a.log", "missing.log", message="missing.log")
        self.fails(2, "bad.gz", message="bad.gz")
        self.fails(2, "a.log", "--output", "no/such/dir.txt", message="no/such/dir.txt")

    #   Usage Errors: unknown options, and missing values
    def test_error_options(self) -> None:
        self.write("a.log", line())
        self.fails(2, "a.log", "--frobnicate", message="--frobnicate")
        self.fails(2, "a.log", "--top", message="--top")

    #   Usage Errors: invalid values, checked before reading, and also if they have no effect
    def test_error_values(self) -> None:
        for option, *values in [ ("--report", "hosts"), ("--format", "xml"), ("--sort", "path"), ("--top", "0", "x", "1.5"), ("--depth", "0"),
                                 ("--percentiles", "0", "100", "50,,90", "p50"), ("--method", "GET,"),
                                 ("--status", "", "99", "600", "6xx", "503-500", "404,", "abc"),
                                 ("--since", "yesterday", "2026-02-30", "2026-03-05T12:00:00Z"), ("--until", "05.03.2026", "2026-03-05T25:00:00") ]:
            for value in values:
                with self.subTest(option=option, value=value):
                    self.fails(2, f"{option}={value}", "missing.log", message=option)

    #   Usage Errors: "--since" later than "--until", while equal ones just select nothing
    def test_error_since_until(self) -> None:
        self.write("a.log", line())
        self.fails(2, "--since", "2026-03-06", "--until", "2026-03-05", "a.log", message="--")
        self.assertEqual(self.summary(line(), "--since", "2026-03-05", "--until", "2026-03-05")["requests"], 0)


if __name__ == "__main__":
    unittest.main()
