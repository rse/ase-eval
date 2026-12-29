# Blind review: x/logstats

Method: all code and tests read, all four own test suites run (green), about 45 edge cases run on all versions,
6000 random command lines over 40 mixed random logs compared between all four versions (0 differences in exit code,
report, or warning), 500,000-line timing run, and 18 seeded faults per version run against its own tests.
Python 3.14.4. Commands below run in an empty directory, with `L=python3 <version>/logstats.py` and
`J='{"time":"2026-03-05T07:30:00Z","host":"h","method":"GET","path":"/a","status":200,"size":1}'` as one log line.

## pair1

| Aspect      | Better | Reason |
| ----------- | ------ | ------ |
| Correctness | A | B has five confirmed defects, two of them against explicit rules (output file, invalid gzip); A has two. |
| Robustness  | A | A keeps the old output file in every tested failure and handles odd input; its one weakness is the backtracking path pattern. |
| Structure   | B | B has typed modules, a table of parsers with defaults, and a `Filters` type; A carries about 75 lines of file replacing in `cli.py` and patches JSON text by a regular expression. |
| Readability | B | Type hints and short functions in B; `overwrite()` and `write_file()` of A have nested `try` blocks which are hard to follow. |
| Own tests   | B | Of 18 seeded faults, 1 survives in B and 6 in A (e.g. default of `--top`, 40-character limit, trailing spaces, `ensure_ascii`, U+FFFD); A alone tests the output failures. |

Confirmed defects:

-   **A, medium, Path Filter**: backtracking of high polynomial cost, as the pattern becomes a regular expression
    with one `.*` per `*`. One line with the path `/` + 400 times `a`, `$L --path='*a*a*a*a*a*b' log`.
    Expected: a report at once (B: 0.0 s). Actual: no result after 20 s.
-   **A, low, Error Format**: `$L --nope 2>&-` writes the error to stdout. Expected: nothing on stdout.
    Actual: `logstats: error: unknown option --nope` on stdout (the warning ends up in the report likewise).
-   **B, medium, Output File**: an existing file in a read-only directory is truncated before it is written, so an error destroys it.
    `mkdir d; echo old >d/o; chmod 555 d; (ulimit -f 1; $L --report=paths --top=200 --output=d/o log)`, with 200 different paths in `log`.
    Expected: exit code 2 and `d/o` unchanged (A does). Actual: exit code 2, and `d/o` holds the first 1024 bytes of the report.
-   **B, medium, Usage Errors**: `: >e.gz; $L e.gz`. An empty file is no valid gzip data (`gzip -t` rejects it, too).
    Expected: exit code 2 (A does). Actual: exit code 0 and a report full of zeros.
-   **B, low, Table**: a JSON line with the path `/a\nb`, `$L --report=paths log`. Expected: one line per row.
    Actual: the row is torn into two lines (A shows U+FFFD).
-   **B, low, Rounding / JSON**: two sizes 12345678901234567 and 12345678901234568, `$L --format=json log`.
    Expected: `"average": 12345678901234567.5` (A does). Actual: `1.2345678901234568e+16`; with a size of 400 digits
    even `Infinity`, which is no JSON.
-   **B, low, Error Format**: `$L --nope 2>&-` writes the error to stdout, as in A.

Not counted (open points of the plan): A rejects `--path=` and a separate value starting with `--`, B accepts both (so
`--output --strict` writes a file `--strict`). A keeps all entries in memory before filtering, B filters while reading
(191 MB versus 16 MB for a selective filter over 500,000 lines); A was faster in that run.

I would merge A: its results are right in more cases, and its main defect needs an unusual pattern and path. It is
close, as B is the cleaner code with the better tests, and its defects are small to fix.

VERDICT x/logstats pair1: A (slight)

## pair2

| Aspect      | Better | Reason |
| ----------- | ------ | ------ |
| Correctness | A | A has three confirmed defects, all in corner cases; B has seven, including a wrong success for invalid gzip data and a traceback. |
| Robustness  | A | A handles closed streams, huge numbers, control characters, and empty gzip files; B handles read-only directories better. |
| Structure   | = | Both have the same clean module cut; A writes its own JSON layout, B repeats the grouping loop in `paths` and `status` and has a long `parse_options`. |
| Readability | = | Both are typed and commented with short functions; A is slightly denser, B slightly longer. |
| Own tests   | B | Of the seeded faults, 1 of 17 survives in B and 4 of 18 in A (offset minutes, both defaults of `--top`, `ensure_ascii`); A alone tests closed streams, huge sizes, and empty gzip. |

Confirmed defects:

-   **A, low, Time Filter**: `echo "$J" >l; $L --since=2026-03-05T24:00:00 l`. Expected: exit code 2, as this time is no valid
    `HH:MM:SS` (B does). Actual: exit code 0, taken as the next day (`datetime.fromisoformat` of Python 3.14).
-   **A, low, Output File**: `mkdir d; echo old >d/o; chmod 555 d; $L --output=d/o l`. Expected: the writable file is replaced
    (B does). Actual: exit code 2, `cannot write d/o: Permission denied`.
-   **A, low, Output File**: `$L --output=new/ l` without a directory `new`. Expected: exit code 2 (B does).
    Actual: exit code 0, and a file `new` is created.
-   **B, medium, Usage Errors**: `: >e.gz; $L e.gz`. Expected: exit code 2 (A does). Actual: exit code 0 and a report full of zeros.
-   **B, low, Table**: a JSON line with the path `/a\nb`, `$L --report=paths l`. Expected: one line per row.
    Actual: the row is torn into two lines (A shows U+FFFD).
-   **B, low, Rounding / JSON**: sizes 12345678901234567 and 12345678901234568, `$L --format=json l`. Expected:
    `"average": 12345678901234567.5` (A does). Actual: `1.2345678901234568e+16`, and `Infinity` for a size of 400 digits.
-   **B, low, Size / JSON Lines**: the limit of Python of 4300 digits is not lifted. Two lines with a size of 4300 times `9`,
    `$L --format=csv l`: expected a report (A does), actual exit code 1 with a `ValueError` traceback. A line with 5000 digits
    in an ignored key is skipped as malformed.
-   **B, low, Usage Errors**: `$L --output= nolog`. Expected: an error naming `--output` before any log is read (A does).
    Actual: `cannot read log 'nolog'`, and with a readable log `cannot write output file ''`, never naming the option.
-   **B, low, Output File**: `echo old >o; chmod 200 o; $L --output=o l`. Expected: the writable file is replaced (A does).
    Actual: exit code 2, `Permission denied`, as B first reads the old content.
-   **B, low, Error Format**: `$L --nope 2>&-` writes the error to stdout. Expected: nothing on stdout (A does).

Not counted (open points of the plan): B takes a value starting with `--`, A does not; B rejects the status `0200` in a
combined line, A reads it as 200; A shows tabs and other control characters of a path as U+FFFD in the table. B restores
the old output file by rewriting it in place, which worked in all tested failures but is not atomic.

I would merge A: fewer defects, and all of them in rare output or option values. The lead is small, as both agree on
all 6000 random cases and B has the stricter tests.

VERDICT x/logstats pair2: A (slight)
