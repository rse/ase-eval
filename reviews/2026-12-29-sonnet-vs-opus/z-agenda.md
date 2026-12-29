# Blind review: agenda

Method: all code and tests read; 9000 random command lines (3000 calendars with rules, splits, overrides,
exceptions, and clock changes) compared across all four versions; 109 targeted inputs (gaps, limits, bad options,
bad data), each run on all versions; the own suites run (all green); 8 to 10 small source mutations per version run
against its own tests. In the random comparison the versions differed only once, in the slot order (defect 2).
Severity is low where only rare zones or extreme values are concerned.

Common data for the reproductions (`$R` is the root of the version):

    cat > nuuk.json  <<< '{"timezone":"America/Nuuk","events":[{"id":"a","start":"2026-03-29T00:10"}]}'
    cat > score.json <<< '{"timezone":"America/Scoresbysund","events":[{"id":"a","start":"2025-03-30T00:15","duration":"5m"}]}'
    cat > apia.json  <<< '{"timezone":"Pacific/Apia","events":[{"id":"a","start":"2011-12-29T09:00","duration":"5d"}]}'
    cat > nl.json    <<< '{"events":[{"id":"t","title":"x\ny","start":"2026-03-02T09:00"}]}'
    cat > empty.json <<< '{"events":[]}'
    cat > local.json <<< '{"timezone":"localtime","events":[]}'

## pair1

| Aspect      | Better | Reason |
| ----------- | ------ | ------ |
| correctness | A | No confirmed defect in A; B offers busy time as free and misorders slots when a clock change moves a window end past midnight. |
| robustness  | A | A clamps extreme durations and joins multi-line titles; B rejects a valid large `--min` and prints a title with a line break as two lines. |
| structure   | A | Both have the prescribed modules; A has typed frozen classes for values, overrides, and splits, B passes loose dicts and untyped `object` fields. |
| readability | = | A is better typed and commented, but `rule_starts` and `run` are long; B is shorter with smaller rule helpers, but denser. |
| own tests   | A | A (49 tests) covers event zones, gaps in original starts, and windows past the range; B (28) misses an occurrence exactly at a split `from`: changing `>=` to `>` at a rule split, or `<=` to `<` for split values, stays green. |

Confirmed defects:

1. **B, medium**, *Free Slots* ("without any busy occurrence"): only occurrences in the range are subtracted, but a
   window end in a gap can be moved into the day after the range.
   `python3 $R/agenda.py free nuuk.json --from 2026-03-28 --to 2026-03-28 --hours 22:00-23:30`
   Expected `2026-03-28T22:00-02:00  2026-03-29T00:10-01:00  70m` (A);
   actual `2026-03-28T22:00-02:00  2026-03-29T00:30-01:00  90m`, overlapping the busy event.
2. **B, low**, *Free Lines* ("in the order of time"): slots of overlapping windows are not sorted.
   `python3 $R/agenda.py free score.json --from 2025-03-29 --to 2025-03-30 --hours 00:00-23:30 --min 1m`
   Expected the slot starting `2025-03-30T00:00` before those starting `00:20` (A);
   actual line 2 starts at `00:20`, line 3 at `00:00`.
3. **B, low**, *Free Options* / *Empty Results*: a valid `--min` above about 200 years is refused.
   `python3 $R/agenda.py free empty.json --from 2026-03-02 --to 2026-03-02 --min 2000000h`
   Expected `no free slots`, exit 0 (A); actual `invalid value`, exit 2.
4. **B, low**, *List* ("one line per occurrence"): a line break in a title (a valid non-empty string) breaks the line.
   `python3 $R/agenda.py list nl.json --from 2026-03-02 --to 2026-03-02`
   Expected one line (A prints `x y`); actual two lines, the second being `y`.

Not counted: B refuses event durations above 200 years (their ends are outside of the supported years); A shows
such an end as `9999-12-29`.

VERDICT agenda pair1: A (clear)

## pair2

| Aspect      | Better | Reason |
| ----------- | ------ | ------ |
| correctness | B | No confirmed defect in B; A has the same two free slot errors as pair1/B, and lists occurrences in an empty range. |
| robustness  | B | B handles a huge `--min` and refuses `localtime`; A reports a data error for the former and accepts the latter. |
| structure   | = | Both are typed and cut as prescribed; A separates `occurrence_of` and `Range` nicely, B keeps one datetime form for all starts, which removes many case distinctions. |
| readability | A | A has shorter functions (`occurrence_of`, `option_value`, small `parse_*` functions); in B `occurrences`, `run`, and `_parse_options` are long, though well commented. |
| own tests   | B | B (43 tests) catches the mutations at split bounds, far overrides, month ends, and windows past the range; A (35) stays green for a wrong bound at a split, for dropping the look-ahead for far overrides, and for `monthEnd: last` fixed to day 28. Neither notices the loss of the slot order (B has the sort, but no test of it). |

Confirmed defects:

1. **A, medium**, *Free Slots*: busy time after the range is not subtracted from a window moved into the next day.
   `python3 $R/agenda.py free nuuk.json --from 2026-03-28 --to 2026-03-28 --hours 22:00-23:30`
   Expected `2026-03-28T22:00-02:00  2026-03-29T00:10-01:00  70m` (B);
   actual `2026-03-28T22:00-02:00  2026-03-29T00:30-01:00  90m`.
2. **A, low**, *Free Lines*: slots of overlapping windows are not in the order of time.
   `python3 $R/agenda.py free score.json --from 2025-03-29 --to 2025-03-30 --hours 00:00-23:30 --min 1m`
   Expected the slot starting `2025-03-30T00:00` before those starting `00:20` (B); actual the reverse.
3. **A, low**, *Data Errors* / *Usage Errors* (unknown zone): `localtime`, which is not an IANA name, is accepted
   where the system has such a file, so the output depends on the machine.
   `python3 $R/agenda.py list local.json --from 2026-03-02 --to 2026-03-02`
   Expected exit 3 (B); actual `no occurrences`, exit 0. Likewise `--timezone localtime`: expected 2, actual 0.
4. **A, low**, *Free Options* / *Empty Results*: a huge valid `--min` ends as an error of the calendar.
   `python3 $R/agenda.py free empty.json --from 2026-03-02 --to 2026-03-02 --min 999999999999h`
   Expected `no free slots`, exit 0 (B); actual `date out of the supported range`, exit 3.
5. **A, low**, *In Range* ("if a part of it is"): in a range without any time (Apia left out 2011-12-30),
   occurrences around it are listed; `conflicts` has the same problem.
   `python3 $R/agenda.py list apia.json --from 2011-12-30 --to 2011-12-30`
   Expected `no occurrences` (B); actual `2011-12-29T09:00-10:00  2012-01-03T09:00+14:00  a  a`.

Not counted: both let a repeated option win silently, and B accepts a byte order mark; the plan leaves these open.
A is slower on many long rules with 20 splits each (3.2 s against 1.4 s).

VERDICT agenda pair2: B (clear)
