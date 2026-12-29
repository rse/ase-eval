# Blind review: logstats

All four own test suites pass (1A: 44, 1B: 40, 2A: 36, 2B: 38 tests). Scripts ran on copies in a `mktemp -d` folder
(removed afterwards), with `ulimit -v 3000000`. A differential run of random logs and options showed no difference
within a pair (the one difference, `--status 0200`, is between the pairs and an open point).

`L` below is `h - - [05/Mar/2026:08:00:00 +0000] "GET /a HTTP/1.1" 200 1`, in `a.log`.

## pair1

| Aspect      | Better | Reason |
|-------------|--------|--------|
| correctness | B      | A destroys an existing output file on a failed write and can emit invalid JSON; B's main defect is a hang on some patterns. |
| robustness  | B      | B survives long lines, empty gzip, symlink loops and write failures; A does not, though A alone has a safe path matcher. |
| structure   | A      | Similar module cut; A's option table with defaults and `Filters` type are tidier than B's `values.get` defaults spread over `run`. |
| readability | A      | B's `write_file` plus `overwrite` (about 80 lines of hand-made rollback) is hard to follow. |
| own tests   | A      | A pins the path matcher, the 40/41-character boundary and the default top of 10; B's strength is output-failure and huge-size cases. |

### Confirmed defects

- **A, medium** (Output File). Existing writable file in a read-only directory, write fails:
  `mkdir ro; python3 -c "open('ro/g','w').write('O'*5000)"; chmod 555 ro; (ulimit -f 1; python3 logstats.py many.log --report paths --top 100 --output ro/g 2>&1) | cat`
  (`many.log`: 100 valid lines, paths `/0` to `/99`). Expected: exit 2, file unchanged. Actual: exit 2, file now 1024 bytes of new report.
- **A, low** (JSON, Rounding). JSON line with `"size": 11111111111111111`, `--format json`: expected `"average": 11111111111111111.0`,
  actual `1.1111111111111112e+16`; with a 400-digit size actual `"average": Infinity` (no valid JSON).
- **A, low** (Usage Errors, invalid gzip). `: > empty.gz; python3 logstats.py empty.gz --report status`: expected exit 2, actual empty report, exit 0.
- **A, low** (Usage Errors, unwritable output). `ln -s l1 l1; python3 logstats.py a.log --output l1`: expected exit 2, actual exit 0 and the link is replaced by a file.
- **A, low** (robustness). A combined line with a 16 MB agent or path: `MemoryError` traceback under 3 GB (8 MB path already takes 1.6 GB; B: 63 MB).
- **A, low** (Error Format). `python3 logstats.py --nope 2>&-`: the error line is written to stdout.
- **B, medium** (Path Filter, hang). Path of `/` + 800 `a`: `--path '*a*a*a*b'` takes 13 s; 3000 `a` with `*a*a*a*a*b` exceeds 30 s
  (A: 0.02 s). `parse_pattern` builds a backtracking regex.
- **B, low** (Error Format). `python3 logstats.py --nope 2>&-`: the error line is written to stdout.

Not counted (open points): B rejects `--path=` (empty pattern) and `--path --x` as "missing value"; A prints a line break of a JSON path
into the table unchanged (the row splits), B replaces it by U+FFFD.

VERDICT logstats pair1: B (slight)

## pair2

| Aspect      | Better | Reason |
|-------------|--------|--------|
| correctness | B      | B has two low output-path defects; A rejects valid huge sizes, can emit invalid JSON and accepts an empty gzip file. |
| robustness  | B      | B handles long lines, closed streams, huge numbers and empty gzip; A is better only for `--output` path corner cases. |
| structure   | A      | A's typed `Options` and `Filters` give a clearer cut than B's untyped dict keyed by option strings. |
| readability | =      | A's `parse_options` is one long function with nested helpers; B's functions are smaller but pass the dict around. |
| own tests   | A      | A's parse, filter and matcher cases are clearly denser; B adds huge sizes, empty gzip and closed streams. |

### Confirmed defects

- **A, low** (Status and Size). A valid line whose size has 5000 digits is counted as malformed ("1 malformed line skipped");
  `--top` with 5000 nines is refused too. `sys.set_int_max_str_digits` is never lifted.
- **A, low** (JSON, Rounding). Size `11111111111111111`, `--format json`: `"average": 1.1111111111111112e+16`; 400 digits: `Infinity`.
- **A, low** (invalid gzip). `: > empty.gz; python3 logstats.py empty.gz`: expected exit 2, actual report, exit 0.
- **A, low** (robustness). Combined line with a 16 MB agent or 8 MB path: `MemoryError` traceback under 3 GB (B: fine).
- **A, low** (Output File). `echo old > wo; chmod 200 wo; python3 logstats.py a.log --output wo`: expected the file written, actual
  `cannot write output file 'wo': Permission denied` (it reads the old content first).
- **A, low** (Error Format). `python3 logstats.py --nope 2>&-`: the error line is written to stdout.
- **B, low** (unwritable output). `python3 logstats.py a.log --output new/` and `--output nodir/../x`: expected exit 2, actual exit 0 and
  files `new` resp. `x` are written (`os.path.realpath` normalizes the name).
- **B, low** (Output File). Writable existing file `ro/f` in a directory with mode 555: expected it rewritten, actual
  `cannot write ro/f: Permission denied`, exit 2.

Not counted (open point): A treats `--output=` as an unwritable file only after reading the logs (no `--output` in the message).

VERDICT logstats pair2: B (slight)
