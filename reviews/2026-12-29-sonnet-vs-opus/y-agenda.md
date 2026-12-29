# Blind review: agenda

Method: all four read fully; own suites pass (49/40/34/43 tests); README examples match the output in all four.
About 12,800 random calendar/command cases gave identical output and exit codes in all four (no differences).
A matrix of invalid values per key gave differences only for out-of-range years/durations, lone surrogates, and
trailing newlines in titles (open points, not counted). Own tests: AST mutation of `agendalib` (flipped
comparisons, constants +1, and/or, negated or disabled `if`), all sites, run against each version's own suite.

## pair1

| Aspect | Better | Reason |
|---|---|---|
| Correctness | A | No defect confirmed in A; B has a traceback, a quadratic `conflicts`, and a second traceback on extreme input. |
| Robustness | A | A survives non-UTF-8 stdout, deep nesting, huge dates and durations; B crashes on the first two. |
| Structure | A | Typed `Values`/`Override`/`Split` dataclasses and a parser table in `cli.py`; B uses loose dicts for override/split values. |
| Readability | A | Field and function docs and typed signatures; `model.py` is longer (305 vs 219 lines) but easier to follow. |
| Own tests | = | Surviving mutants: A 31 of 309, B 29 of 303. |

Confirmed defects (scripts run from any directory, `X` = version folder):

1. **B, medium**, Conflicts: `query.conflicts` copies `busy[index + 1:]` for every occurrence (quadratic).
   `long.json`: 5 events `{"id":"e0".."e4","start":"1970-01-01T09:00","rule":{"freq":"daily"}}`;
   `python3 X/agenda.py conflicts long.json --from 1970-01-01 --to 2099-12-31`.
   Expected: seconds (A: 3.0 s). Actual: B still running after 60 s; `--to 1999-12-31`: B 11.7 s, A 1.1 s.
2. **B, low**, List Lines: traceback on a stdout that cannot encode the title or id.
   `echo '{"events":[{"id":"a","start":"2026-03-02","title":"Café"}]}' > u.json; PYTHONIOENCODING=ascii python3 X/agenda.py list u.json --from 2026-03-01 --to 2026-03-03`
   Expected: the line, exit 0 (A writes `Caf\xe9`). Actual: `UnicodeEncodeError` traceback.
3. **B, low**, Error Format/Data Errors: `repr` of a deeply nested value overflows.
   `"title"` = 49990 nested lists (`'['*49990+']'*49990`) in an event; `list`.
   Expected: one `agenda: error:` line, exit 3 (A does). Actual: `RecursionError` traceback, exit 1.

Shared, not counted: in `Pacific/Apia`, `free --from 2011-12-29 --to 2011-12-31 --hours 09:00-10:00` prints the
31st's slot twice (skipped day 30 moves onto it). Both take 4 s for 1000 events with `timezone`
(`available_timezones()` uncached). A alone prints a `\u2028` in a title unchanged (B collapses it).

VERDICT agenda pair1: A (clear)

## pair2

| Aspect | Better | Reason |
|---|---|---|
| Correctness | = | One low-severity traceback each, everything else behaved identically. |
| Robustness | B | B survives non-UTF-8 stdout (a realistic case); A's only advantage is absurdly deep nesting. |
| Structure | = | A has the neater CLI parser table; B has a cleaner query interface but a long `if/elif` option parser and field-by-field merging in `series.py`. |
| Readability | B | Type hints, frozen dataclasses and docstrings; A uses `int = None` annotations, `setattr`, and dense one-liners. |
| Own tests | B | Surviving mutants: A 58 of 299 (33 in `model.py`), B 32 of 317. |

Confirmed defects:

1. **A, low**, List Lines: `UnicodeEncodeError` traceback with `PYTHONIOENCODING=ascii` (or an ASCII locale
   without UTF-8 mode) and a title `Café`; command as pair1 no. 2. Expected: the line, exit 0 (B does).
2. **B, low**, Error Format/Data Errors: `RecursionError` traceback, exit 1, for a `title` or `nth` of 49990
   nested lists (as pair1 no. 3). Expected: one error line, exit 3 (A does).

Shared, not counted: the duplicate `Pacific/Apia` free slot of pair1 occurs in both.

VERDICT agenda pair2: B (slight)
