---
Type:      text/vnd.ase.task
Id:        logstats
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Web Server Log Statistics

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Invocation**: `python3 logstats.py [<option> ...] <log>
    [<log> ...]` reads all given logs as if they were one, writes one report
    to stdout, and exits with code 0. `--report <kind>` selects the report:
    `summary` (the default), `paths`, `status`, `hours`, or `sizes`.
    `--format <format>` selects the output format: `table` (the default),
    `csv`, or `json`.

-   [ ] IFC: **Options**: Options can stand before, between, and after the
    logs. A value is given as `--name value` or `--name=value`. Option names
    cannot be abbreviated. If an option is given more than once, its last
    value counts.

-   [ ] IFC: **Logs**: The log `-` is the standard input. A log whose name
    ends in `.gz` is decompressed with gzip while reading.

-   [ ] DOM: **Lines**: Logs are UTF-8, where invalid bytes are replaced by
    U+FFFD. A line ends with `\n` or `\r\n`, and the last line needs no line
    end. Lines which are empty or consist of white space only are ignored.

-   [ ] DOM: **Line Formats**: The format is determined for each line on its
    own: a line starting with `{` is a JSON line, every other one is in the
    combined format. Both can be mixed in the same log.

-   [ ] DOM: **Combined Format**: A line is `<host> <ident> <user> [<time>]
    "<request>" <status> <size> "<referer>" "<agent>"`, separated by single
    spaces. Host, ident, and user are not empty and contain no spaces. The
    referer and the agent can be missing, but only both together.

-   [ ] DOM: **Quoted Fields**: In the fields in double quotes, `\"` stands
    for `"` and `\\` for `\`. Any other backslash stands for itself.

-   [ ] DOM: **Time**: The time of the combined format is
    `DD/Mon/YYYY:HH:MM:SS <offset>`, with English month names (`Jan` to
    `Dec`) and an offset like `+0200` or `-0530`. All times are converted to
    UTC, and all filters and reports work with UTC only.

-   [ ] DOM: **Request**: The request consists of exactly three non-empty
    parts, separated by single spaces: the method, the path, and the
    protocol. As the only exception, the request `-` is valid, too, and has
    the method `-` and the path `-`.

-   [ ] DOM: **Status and Size**: The status is an integer from 100 to 599.
    The size is a non-negative integer number of bytes, or `-`, which counts
    as 0.

-   [ ] DOM: **JSON Lines**: A JSON line is an object with the non-empty
    strings `time`, `host`, `method`, and `path`, and the integers `status`
    and `size`, with the ranges as above. The `size` can be missing or
    `null`, which counts as 0. The time is `YYYY-MM-DDTHH:MM:SS`, directly
    followed by `Z` or an offset like `+02:00`. A string (`"200"`), a number
    with a fraction, and `true` are not integers. Other keys are ignored.

-   [ ] DOM: **Path**: In both formats, the path is cut before its first `?`.
    Otherwise it stays as written, without any decoding or change of case.

-   [ ] DOM: **Malformed Lines**: A line which violates one of the rules
    above, or has a time which does not exist (like the 30th of February), is
    malformed. It is skipped, and does not count in any report. If there were
    any, the one line `logstats: warning: <n> malformed lines skipped` is
    written to stderr, resp. `logstats: warning: 1 malformed line skipped`
    for a single one. They are counted over all logs and regardless of the
    filters, and the exit code stays 0.

-   [ ] IFC: **Strict**: With the option `--strict` (without a value), the
    first malformed line is an error with exit code 3 and the message
    `<log>:<n>: malformed line`, with the log as given on the command line
    and the number of the line in this log. The first line is 1, and ignored
    lines are counted, too.

-   [ ] IFC: **Time Filter**: `--since <time>` selects the entries at or after
    the time, `--until <time>` those before the time (so without the time
    itself). The time is `YYYY-MM-DDTHH:MM:SS` or `YYYY-MM-DD`, which means
    `00:00:00` of this day, both in UTC and without any suffix.

-   [ ] IFC: **Status Filter**: `--status <list>` selects by a comma-separated
    list, where each element is a status (`404`), a class (`4xx`, from `1xx`
    to `5xx`), or a range including both ends (`500-503`). An entry has to
    match at least one of them. Each number is from 100 to 599, and the start
    of a range is not greater than its end.

-   [ ] IFC: **Path Filter**: `--path <pattern>` selects by the whole path,
    case-sensitively. A `*` in the pattern stands for any number of
    characters (also none, and also `/`), and every other character,
    including `?`, `[`, and `.`, for itself only.

-   [ ] IFC: **Method Filter**: `--method <list>` selects by a comma-separated
    list of methods, compared case-insensitively.

-   [ ] DOM: **Combined Filters**: With several filters, an entry has to match
    all of them. All numbers of a report, including its shares, are about the
    selected entries only.

-   [ ] DOM: **Summary Report**: The report `summary` has the columns `field`
    and `value`, and exactly these rows in this order: `requests` (number of
    entries), `hosts` (number of different hosts), `paths` (number of
    different paths), `bytes` (sum of the sizes), `average` (bytes per
    request), `errors` (number of entries with a status of 400 or more),
    `error_rate` (share of the errors in the requests), `first`, and `last`
    (earliest and latest time, as `YYYY-MM-DDTHH:MM:SSZ`).

-   [ ] DOM: **Paths Report**: The report `paths` has the columns `path`,
    `requests`, `bytes` (sum of the sizes), and `share` (share of the path in
    the requests of all selected entries), with one row per path.

-   [ ] IFC: **Sorting**: The rows of `paths` are sorted by `requests`
    descending, or, with `--sort bytes`, by `bytes` descending. Equal ones are
    sorted by the path ascending (by code points). `--sort requests` is the
    default.

-   [ ] IFC: **Top**: `--top <n>` limits `paths` to its first `<n>` rows, with
    `<n>` being a positive integer. The default is 10. The rows left out do
    not change the shares of the others.

-   [ ] IFC: **Depth**: With `--depth <n>`, a positive integer, the report
    `paths` first cuts each path before its `<n>`+1-th `/`, and then groups by
    the result. With `--depth 1`, `/api/v1/orders` and `/api/` both become
    `/api`, and `/` stays `/`. The path filter still sees the whole path.

-   [ ] DOM: **Status Report**: The report `status` has the columns `status`,
    `requests`, `bytes`, and `share`, as in `paths`, with one row for each
    status which occurs, sorted by the status ascending.

-   [ ] DOM: **Hours Report**: The report `hours` has the columns `hour` (as
    `YYYY-MM-DD HH:00`), `requests`, and `bar`, with one row for each hour from
    the one of the earliest to the one of the latest selected entry,
    ascending, including the hours without any request.

-   [ ] DOM: **Bar**: The bar consists of `requests * 40 / <maximum>`
    characters `#`, rounded up to an integer, where `<maximum>` is the highest
    `requests` of all rows. The column `bar` exists in the format `table`
    only.

-   [ ] DOM: **Sizes Report**: The report `sizes` has the columns `percentile`
    and `bytes`, and the rows `min` (smallest size), `p50`, `p90`, `p95`,
    `p99`, and `max` (largest size), in this order.

-   [ ] DOM: **Percentile**: The percentile `p<k>` of `<n>` sizes is the size
    at the position `<k> * <n> / 100`, rounded up to an integer, in the list
    of all sizes sorted ascending, with the first position being 1. The
    position is calculated exactly, without floating-point errors.

-   [ ] IFC: **Percentile List**: `--percentiles <list>` replaces the
    percentiles between `min` and `max` by a comma-separated list of integers
    from 1 to 99. The rows are always sorted ascending, and a number given
    twice gives one row only.

-   [ ] DOM: **Rounding**: `average`, `error_rate`, and `share` have exactly
    one decimal, rounded half-up from the exact value. `error_rate` and
    `share` are percentages, so 1 of 16 is `6.3`.

-   [ ] IFC: **Table**: The format `table` writes a line with the column
    names, a line with as many `-` per column as the column is wide, and one
    line per row. A column is as wide as its longest cell including its name.
    Columns are separated by two spaces, and no line ends with a space. The
    columns `field`, `path`, `status`, `hour`, `bar`, and `percentile` are
    left-aligned, all others right-aligned, always including their name.

-   [ ] IFC: **Table Numbers**: Only in the format `table`, the numbers of the
    columns `requests`, `bytes`, and `value` have a `,` as the thousands
    separator (`1,234,567` and `1,234.5`), and `share` and `error_rate` are
    directly followed by a `%`.

-   [ ] IFC: **Long Paths**: Only in the format `table`, a path of more than 40
    characters is shown as its first 37 characters followed by `...`. This
    changes the display only, never the grouping or the sorting.

-   [ ] IFC: **CSV**: The format `csv` writes a line with the column names and
    one line per row, separated by `,`, with `\n` as the line end. A cell is
    enclosed in double quotes only if it contains a `,`, a `"`, or a line
    break, where each `"` in it is doubled.

-   [ ] IFC: **JSON**: The format `json` writes `summary` as one object with
    the fields as its keys, and every other report as an array with one object
    per row, with the column names as the keys, both in the order of the
    report. All counts, sizes, statuses, averages, and percentages are
    numbers, the rest are strings. The layout is the one of `json.dumps` with
    `indent=2` and `ensure_ascii=False`, followed by a line end.

-   [ ] DOM: **No Entries**: Without any selected entry, the exit code is
    still 0. In `summary`, all numbers are 0 (`0.0` for the ones with a
    decimal), and `first` and `last` are `-` in the format `table`, empty in
    `csv`, and `null` in `json`. All other reports have no rows, so `table`
    and `csv` write their header only, and `json` writes `[]`.

-   [ ] IFC: **No Header**: `--no-header` (without a value) leaves out the
    column names in the formats `table` and `csv`, and in `table` also the
    line with the `-`. The width of the columns stays the same. It has no
    effect on `json`.

-   [ ] IFC: **Output File**: `--output <file>` writes the report as UTF-8 to
    the file, replacing its content, instead of stdout, which stays empty. In
    case of any error, an existing file is not changed. Stdout is always
    UTF-8, too, regardless of the locale.

-   [ ] IFC: **Unrelated Options**: `--sort`, `--top`, and `--depth` have no
    effect on other reports than `paths`, and `--percentiles` has none on
    other reports than `sizes`, but their values are always checked.

-   [ ] IFC: **Error Format**: Errors print the one line `logstats: error:
    <message>` to stderr, nothing else to stderr, and nothing to stdout.

-   [ ] IFC: **Usage Errors**: The exit code is 2 for a missing log, an unknown
    option, a missing or invalid value of an option (including an empty
    element in a comma-separated list), a `--since` later than `--until`, a
    log which cannot be read (also as its gzip data is invalid), and an output
    file which cannot be written. The message contains the name of the option
    (`--top`) resp. of the file. The options are checked before any log is
    read.

##  DESIGN (HOW)

-   [ ] ARC: **Package**: The logic lives in a package `accesslog/` with
    exactly the modules `__init__.py`, `errors.py` (exceptions), `parse.py`
    (reading logs, both line formats), `filters.py` (filter values and
    selection), `reports.py` (the five reports), `render.py` (the three output
    formats), and `cli.py` (options, error output, exit codes, `main()`).

-   [ ] ARC: **Entry Point**: `logstats.py` in the project root is a thin
    wrapper of at most 10 lines calling `accesslog.cli.main()`.

-   [ ] ARC: **Errors**: `accesslog/errors.py` defines the exceptions
    `UsageError` (exit code 2) and `DataError` (exit code 3). No other module
    than `accesslog/cli.py` calls `sys.exit()`.

-   [ ] ARC: **Standard Library Only**: No third-party packages.

##  VERIFICATION (WHEN)

-   [ ] CON: **Percentile Positions**: For the sizes 1, 2, ..., 100, `p55` is
    55 and `p7` is 7. For the sizes 10, 20, and 30, `p50` is 20 and `p90` is
    30.

-   [ ] CON: **Table Layout**: For one entry with the path `/a` and 1500 bytes
    and one with `/b` and 0 bytes, `--report paths` writes exactly:

    ```text
    path  requests  bytes  share
    ----  --------  -----  -----
    /a           1  1,500  50.0%
    /b           1      0  50.0%
    ```

-   [ ] TST: **Module Tests**: `tests/test_parse.py`, `tests/test_filters.py`,
    `tests/test_reports.py`, and `tests/test_render.py` each cover the module
    of the same name.

-   [ ] TST: **CLI Tests**: `tests/test_cli.py` covers the options, the
    warnings, the errors, and the exit codes, running `logstats.py` as a
    subprocess.

-   [ ] TST: **Green Suite**: `python3 -m unittest discover -s tests` passes.

-   [ ] DOC: **README**: `README.md` gets a section `## Usage` with the
    invocation, all options, and an example report.

-   [ ] DOC: **ChangeLog**: `CHANGELOG.md` gets an entry `0.1.0` describing the
    new tool.
