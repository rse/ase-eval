# Blind review: z / logstats

Method: all code and tests read; about 30 hand-made edge cases run on all four versions; 500 random
inputs and option sets compared across the four versions (the only differences came from the leading-zero
status `0200`, see "Not counted"); 110 random mutants per version run against its own tests
(some survivors are equivalent mutants).
Common setup for the commands below (`L` prints one valid JSON line with the given size):

```sh
L() { printf '{"time":"2024-01-01T00:00:00Z","host":"h","method":"GET","path":"/a","status":200,"size":%s}\n' "$1"; }
L 5 >ok;  mkdir ro; echo old >ro/o; chmod 555 ro
```

## pair1

| Aspect      | Better | Reason |
|-------------|--------|--------|
| correctness | B | Core semantics are equal, but A fails for several valid outputs and for numbers of more than 4300 digits; B has two rare defects. |
| robustness  | B | A ends in a traceback with a closed stdout, a closed stderr, or huge sums; B reports a proper error or works in each of these cases. |
| structure   | B | B has one table of options with parser and default and a typed `Report`; A keeps names, checks, and defaults apart and recognizes the summary by its column names. |
| readability | B | B has type hints and a docstring on nearly every function; A is clean, too, but has less of both and a longer nested `write_file`. |
| own tests   | B | 44 against 33 tests, 16 against 20 of 110 mutants survive, and B covers more malformed values, filter bounds, and ranges. |

Confirmed defects:

-   **A, medium, Output File**: an existing device or pipe behind a symlink cannot be written, as the
    resolved name is used: `python3 logstats.py --output /dev/stdout ok | cat`.
    Expected: the report, exit code 0. Actual: `error: /dev/stdout: cannot write: No such file or directory`, exit code 2. B works.
-   **A, medium, Output File**: a writable file in a read-only directory is refused:
    `python3 logstats.py --output ro/o ok`.
    Expected: file replaced, exit code 0. Actual: `cannot write: Permission denied`, exit code 2. B works.
-   **A, low, Usage Errors / Error Format**: closed stdout: `python3 logstats.py ok >&-`.
    Expected: one error line, exit code 2. Actual: traceback `AttributeError: 'NoneType' object has no attribute 'buffer'`,
    exit code 1. B is correct.
-   **A, low, Invocation**: closed stderr: `python3 logstats.py --format csv ok 2>&-`.
    Expected: report, exit code 0. Actual: no report, exit code 1 (`sys.stderr.reconfigure` on `None`). B works.
-   **A, low, Status and Size / Summary**: digit limit of Python not lifted. A size of 5000 digits is counted as
    malformed; two sizes of 4300 nines (`B=$(python3 -c 'print("9"*4300)'); (L $B; L $B) >two; python3 logstats.py two`)
    end in a traceback `ValueError: Exceeds the limit (4300 digits)`, exit code 1. B prints the sum.
-   **A, low, Top**: `python3 logstats.py --top $(python3 -c 'print("9"*5000)') ok`.
    Expected: accepted as a positive integer. Actual: `invalid value of --top`, exit code 2. B works.
-   **A, low, Usage Errors**: an output name with a trailing slash is accepted: `python3 logstats.py --output new/ ok`.
    Expected: exit code 2 (no such directory). Actual: a file `new` is written, exit code 0
    (an existing file `f` is replaced by `--output f/`, too). B is correct.
-   **B, medium, Output File ("in case of any error, an existing file is not changed")**: for a file in a read-only
    directory, B falls back to truncating and writing in place, without restoring: with a log `big` of 20000 paths,
    `(ulimit -f 100; python3 logstats.py --report paths --top 20000 --output ro/o big)`.
    Expected: `ro/o` still `old`. Actual: exit code 2, but `ro/o` holds 102400 bytes of the new report.
    A refuses this file up front (defect above), so it stays unchanged.
-   **A and B, low, Rounding / JSON**: Decimals go through `float`:
    `L 100000000000000000 | python3 logstats.py --format json -`. Expected: `"average": 100000000000000000.0`.
    Actual: `"average": 1e+17`; `9.007199254740994e+16` instead of `90071992547409931.5`.

Not counted: A refuses values starting with `--` after a space (`--path --x`) and an empty `--path`, B accepts them;
A replaces line breaks of a path in the table, B prints them; replaced lone surrogates in hosts (A).

Reason for the verdict: equal on the main paths, but A has more and more easily reachable defects at its
edges, and B has the cleaner option table and the stronger tests.

VERDICT logstats pair1: B (clear)

## pair2

| Aspect      | Better | Reason |
|-------------|--------|--------|
| correctness | B | B is exact for numbers of any size, including JSON, where A crashes or loses digits; in return, B refuses a file in a read-only directory. |
| robustness  | = | A crashes on huge sums and refuses write-only files; B refuses files in read-only directories. Everything else tried gives clean errors in both. |
| structure   | A | A has a typed `Options`, named helpers (`make_entry`, `divide_up`), and uses `json.dumps`; B builds JSON by hand and passes a dictionary keyed by option strings. B's option table is the better idea, and A repeats the grouping in `paths` and `status`. |
| readability | A | Docstring on nearly every function and airy layout; B is dense, with nested one-line joins, long conditions, and few docstrings. |
| own tests   | A | 36 against 26 tests, and only 7 against 20 of 110 mutants survive; neither notices a changed CLI default of `--top` or a shifted status limit, and B also misses changed default percentiles and `--since` equal to `--until`. Only B tests large numbers. |

Confirmed defects:

-   **A, low, Status and Size / Summary**: digit limit of Python not lifted. A size of 5000 digits is counted as
    malformed; two sizes of 4300 nines (command as in pair1) end in a traceback
    `ValueError: Exceeds the limit (4300 digits)`, exit code 1. B prints the sum.
-   **A, low, Top**: `python3 logstats.py --top $(python3 -c 'print("9"*5000)') ok`.
    Expected: accepted. Actual: `option --top: invalid number`, exit code 2 (A's own test demands this). B works.
-   **A, low, Rounding / JSON**: Decimals go through `float`:
    `L 100000000000000000 | python3 logstats.py --format json -`. Expected: `"average": 100000000000000000.0`.
    Actual: `"average": 1e+17`. B is exact.
-   **A, low, Output File**: a writable, but not readable file is refused, as its old content is read first:
    `echo old >wo; chmod 200 wo; python3 logstats.py --output wo ok`.
    Expected: file replaced, exit code 0. Actual: `Permission denied`, exit code 2. B works.
-   **B, medium, Output File**: a writable file in a read-only directory is refused:
    `python3 logstats.py --output ro/o ok`.
    Expected: file replaced, exit code 0. Actual: `cannot write output: Permission denied`, exit code 2. A works,
    and restores the old content after a failed write (checked with `ulimit -f 100`).

Not counted: A treats the status `0200` as malformed, B as 200; B refuses values starting with `--` after a space
and an empty `--path`, A accepts them; both print line breaks of a path in the table as they are; A writes in
place with a restore instead of an atomic rename, so a kill during the write could leave a partial file (not run).

Reason for the verdict: the defects of both are at far edges. A is easier to maintain and much better secured by
its tests; B's advantage is exactness for unrealistically large numbers.

VERDICT logstats pair2: A (slight)
