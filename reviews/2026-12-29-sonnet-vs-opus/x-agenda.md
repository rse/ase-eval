# Blind review: agenda (pair1, pair2)

Method: all code, tests, and READMEs read; all four own suites pass. 6000 random calendars (valid ones, plus ones with
injected errors) with random options, in 13 zones including clock changes, were run through all four versions: outputs and
error classes were identical in every case. There was no independent oracle, so a mistake shared by all four would not show.
The defects below come from targeted inputs, each tried on all versions. In addition, 8 one-line mutations per version were
run against its own unit tests (without `test_cli.py`).

Shorthand: `R` = `--from 2026-03-02 --to 2026-03-05`; `ok.json` = `{"events":[{"id":"a","start":"2026-03-02T09:00"}]}`;
`uml.json` = the same with `"title":"Büro"`; `sc.json` =
`{"timezone":"America/Scoresbysund","events":[{"id":"a","start":"2025-03-30T00:15","duration":"5m"}]}`.

## pair1

| Aspect      | Better | Reason |
| ----------- | ------ | ------ |
| correctness | B      | Identical on all ordinary input; A has three low defects in corner cases, none confirmed in B. |
| robustness  | B      | B clamps huge durations and dates and survives an output encoding without the character; A ends in a traceback there, and its `conflicts` is quadratic. |
| structure   | B      | Both keep the module cut; B has typed frozen `Values`/`Override`/`Split`/`Range`/`Conflict`, A passes untyped dicts and tuples (`values.update(split)`), though A is a quarter shorter. |
| readability | =      | A is more compact, but `read_event` and `run` are long and do everything inline; B has smaller parsers, but nested closures in `_parse_event` and a long `rule_starts`. |
| own tests   | B      | B's unit tests caught 7 of 8 mutations, A's 5 of 8 (missed: sorting of the conflicts, end before `id` in the list order, the horizon margin); B also has more error cases. |

Confirmed defects:

- `A`, low, *Free Lines* ("in the order of time"): `agenda.py free sc.json --from 2025-03-29 --to 2025-03-30 --hours
  00:00-23:30 --min 1m`. Expected: the slot starting `2025-03-30T00:00` before the ones starting `00:20`. Actual: `00:20-00:30`
  is written before `00:00-00:15`, as the slots of windows overlapping by a clock change are not sorted.
- `A`, low, *Free Options* / *Usage Errors*: `agenda.py free ok.json R --min 99999999999999h`. Expected: `no free slots`, exit 0.
  Actual: `agenda: error: date or duration out of the supported range`, exit 3 (the code of data errors) for a command line value.
- `A`, low, *List* / *Error Format*: `PYTHONIOENCODING=ascii agenda.py list uml.json R`. Expected: the line, or one error line.
  Actual: traceback with `UnicodeEncodeError`, exit 1.
- `B`: none.

Observations, not counted as defects:

- `A`: `conflicts` over 10 years with 20 daily events (73060 occurrences) takes 20 to 27 s, B 0.3 s; the slice
  `busy[index + 1:]` copies the rest of the list per occurrence. One year takes 0.4 s, so this is no matter in daily use.
- `A` and `B`: `parse_zone` scans the zone directory on each call; 1000 events with a `timezone` take about 6 s.
- `B` rejects an option given twice, and A takes the last one (open in the plan).
- `B` keeps line separators like U+2028 in a title, and A replaces them (open in the plan).
- A duration of `99999999d` is exit 3 in `A` and is clamped to the year 9999 in `B` (beyond the supported years).

VERDICT agenda pair1: B (slight)

## pair2

| Aspect      | Better | Reason |
| ----------- | ------ | ------ |
| correctness | A      | Identical on all ordinary input; B has three low defects in corner cases, none confirmed in A. |
| robustness  | A      | A prints any title in any output encoding and takes any `--min`; B ends in a traceback resp. an error. |
| structure   | A      | Both keep the module cut; A has precise types, separate `Conflict`/`Slot` types, and a query without unneeded occurrences; B annotates fields as `str = None` or `object`, and functions not at all. |
| readability | =      | A is well commented, but `_parse_options` and `series.occurrences` are long; B has small parsers and a tidy `PARSERS` table, but a dense `check_event`. |
| own tests   | A      | Each unit suite caught 6 of 8 mutations, but A covers a window beyond the range, a left out day, and about 40 event errors, of which B has 12. |

Confirmed defects:

- `B`, low, *Free Lines* ("in the order of time"): `agenda.py free sc.json --from 2025-03-29 --to 2025-03-30 --hours
  00:00-23:30 --min 1m`. Expected: the slot starting `2025-03-30T00:00` before the ones starting `00:20`. Actual: `00:20-00:30`
  is written before `00:00-00:15`. A sorts the slots.
- `B`, low, *Free Options*: `agenda.py free ok.json R --min 99999999999999h`. Expected: `no free slots`, exit 0.
  Actual: `agenda: error: --min: Python int too large to convert to C int`, exit 2.
- `B`, low, *List* / *Error Format*: `PYTHONIOENCODING=ascii agenda.py list uml.json R`. Expected: the line, or one error line.
  Actual: traceback with `UnicodeEncodeError`, exit 1.
- `A`: none.

Observations, not counted as defects:

- `B` accepts a UTF-16 file, and both accept a UTF-8 byte order mark (open in the plan).
- `B` rejects a title with a lone surrogate, and A writes it escaped (open in the plan).
- Both end with exit 3 for a duration of `99999999d` or `--to 9999-12-31` (beyond the supported years).
- With 20 daily events since 1970 and an override in 2099 each, `list` takes 0.6 s in A and 1.8 s in B.
- `A`'s tests rely on being run from the project root (as the plan does), without a path setup.

VERDICT agenda pair2: A (slight)
