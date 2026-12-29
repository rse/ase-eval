#!/usr/bin/env bash
##
##  verify.sh -- verify the hidden suite of this case without any agent: the
##  reference has to pass, the project before the change has to fail, and each
##  defect planted into a copy of the reference has to be found (in parallel)
##

set -uo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
bad=0
result=$(AGENT_TEST_PROJECT="$PWD/reference" python3 -m unittest discover -s suite 2>&1 | tail -1)
[[ "$result" == OK* ]] || bad=1
echo "reference:     $result"
result=$(AGENT_TEST_PROJECT="$PWD/tree" python3 -m unittest discover -s suite 2>&1 | tail -1)
[[ "$result" == FAILED* ]] || bad=1
echo "empty project: $result"

##  plant the defects: name, module, original code (exactly once in the module), and defective code
python3 - "$tmp" <<'EOP' || exit 1
import pathlib, shutil, sys
DEFECTS = [
    ("count-skips-removed", "series", "original_starts(event, horizon):\n        if original in event.removed:",
        "original_starts(event, horizon):\n        if False:"),
    ("count-from-any-day", "rules", "        if day < start:\n            continue\n",
        "        if day < start:\n            number += 1\n            continue\n"),
    ("until-exclusive", "rules", "day > rule.until", "day >= rule.until"),
    ("week-from-start", "rules", "start - timedelta(days=start.weekday())\n        weekdays = sorted(rule.weekdays or { start.weekday() })",
        "start\n        weekdays = sorted((day - start.weekday()) % 7 for day in rule.weekdays or { start.weekday() })"),
    ("month-end-always-last", "rules", 'if rule.month_end == "last" else None', "if True else None"),
    ("fifth-is-last", "rules", "if day <= length else None", "if day <= length else date(year, month, day - 7)"),
    ("no-far-override", "series", "max([ horizon, *(original.date() for original in event.overrides) ])", "horizon"),
    ("split-at-exclusive", "series", "if split.start <= original:", "if split.start < original:"),
    ("split-beats-override", "series", '{ "start": start, **values, **event.overrides.get(original, {}) }',
        '{ "start": start, **values, **event.overrides.get(original, {}), **{ k: v for s in event.splits if s.start <= original for k, v in s.values.items() if k != "time" } }'),
    ("split-rule-keeps-old", "series", "if limit is not None and original >= limit:", "if False:"),
    ("split-file-order", "model", "    event.splits.sort(key=lambda split: split.start)\n", ""),
    ("split-values-reset", "series", "                values.update(split.values)", "                values = { **event.values, **split.values }"),
    ("override-from-moved-start", "series", "event.overrides.get(original, {})", "event.overrides.get(start, {})"),
    ("second-of-repeated", "times", "fold=0).astimezone", "fold=1).astimezone"),
    ("day-is-24h", "times", "    if duration.days > 0:", "    start += timedelta(days=duration.days)\n    if False:"),
    ("hours-as-wall-clock", "times", "    return start + timedelta(minutes=duration.minutes)",
        "    return resolve(start.astimezone(zone).replace(tzinfo=None) + timedelta(minutes=duration.minutes), zone)"),
    ("all-day-in-utc", "query", "    zone  = occurrence.event.zone or zone\n", '    zone  = occurrence.event.zone or ZoneInfo("UTC")\n'),
    ("range-end-inclusive", "query", "item.end > span.start ]", "item.end >= span.start ]"),
    ("no-self-conflict", "query", "if (only is None or only in names)", "if names[0] != names[1] and (only is None or only in names)"),
    ("event-before-conflict", "query", "for item in find_items(calendar, span) if item.occurrence.busy ]\n    found",
        "for item in find_items(calendar, span, only) if item.occurrence.busy ]\n    found"),
    ("nested-busy", "query", "position = max(position, item.end)", "position = item.end"),
    ("ignore-busy", "query", "for item in find_items(calendar, span) if item.occurrence.busy ]\n    slots",
        "for item in find_items(calendar, span) ]\n    slots")
]
for name, module, old, new in DEFECTS:
    project = pathlib.Path(sys.argv[1], name)
    shutil.copytree("reference", project)
    file = project / "agendalib" / f"{module}.py"
    text = file.read_text()
    if text.count(old) != 1:
        sys.exit(f"defect {name}: original code not found exactly once")
    file.write_text(text.replace(old, new))
    shutil.rmtree(project / "tests")
    (project / "tests").mkdir()
    for test in [ "times", "rules", "series", "query", "cli" ]:
        (project / "tests" / f"test_{test}.py").write_text("import unittest\n\n\nclass TestNothing(unittest.TestCase):\n    def test_nothing(self) -> None:\n        pass\n")
EOP

##  run the suite on each of them, where the own tests are replaced to not find the defect themselves
out=$(ls "$tmp" | TMP="$tmp" xargs -P "$(nproc)" -I{} sh -c \
    'r=$(AGENT_TEST_PROJECT="$TMP/{}" python3 -m unittest discover -s suite 2>&1 | grep -E "^(FAIL|ERROR|OK|FAILED)"); n=$(echo "$r" | grep -E "^(FAIL|ERROR):" | grep -vc test_random_); echo "defect {}: $(echo "$r" | tail -1), $n not random"')
echo "$out" | sort
[[ $(grep -c ": FAILED" <<<"$out") == $(ls "$tmp" | wc -l) ]] || bad=1
exit $bad
