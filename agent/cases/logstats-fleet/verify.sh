#!/usr/bin/env bash
##
##  verify.sh -- verify the hidden suite of this case without any agent: the
##  reference has to pass, the bare tree has to fail, and each defect planted
##  into a copy of the reference has to be found by the tests of the behavior
##  (all in parallel, about 30 seconds)
##

set -uo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export CASE="$PWD"
tmp=$(mktemp -d)
export tmp
trap 'rm -rf "$tmp"' EXIT
suite () { AGENT_TEST_PROJECT="$1" python3 -m unittest discover -s "$CASE/suite" -p "$2" 2>&1; }
export -f suite
bad=0
result=$(suite "$PWD/reference" "test_*.py" | tail -1)
[[ "$result" == OK* ]] || bad=1
echo "reference: $result"
result=$(suite "$PWD/tree" "test_*.py" | tail -1)
[[ "$result" == FAILED* ]] || bad=1
echo "bare tree: $result"

##  the defects: name, module, text to be replaced (occurring exactly once), and replacement
cat >"$tmp/defects" <<'EOF'
offset-sign @ parse @ if sign == "-" @ if sign == "+"
query-kept @ parse @ path.split("?", 1)[0] @ path
escapes-kept @ parse @ return re.sub(r'\\(["\\])', r"\1", text) @ return text
json-true @ parse @  or isinstance(value, bool) @ 
strict-line @ parse @ enumerate(file, 1) @ enumerate(file, 0)
blank-malformed @ parse @ if line.strip() != "" @ if line != ""
until-inclusive @ filters @ entry.time < self.until @ entry.time <= self.until
range-exclusive @ filters @ <= entry.status <= high @ <= entry.status < high
path-prefix @ filters @ self.path.fullmatch @ self.path.match
path-as-regex @ filters @ re.escape(part) @ part
method-case @ filters @ entry.method.upper() in @ entry.method in
half-even @ reports @ return (20 * numerator + denominator) // (2 * denominator) / 10 @ return round(numerator / denominator, 1)
error-limit @ reports @ entry.status >= 400 @ entry.status > 400
depth-off @ reports @ [:depth + 1] @ [:depth]
ties-reversed @ reports @ rows.sort(key=lambda row: (-row[column], row[0])) @ rows.sort(key=lambda row: (row[column], row[0]), reverse=True)
share-of-groups @ reports @ percent(count, len(entries)) @ percent(count, len(requests))
hours-gaps @ reports @ report.rows.append([ name, count, @ count and report.rows.append([ name, count,
bar-down @ reports @ "#" * divide_up(count * BAR_WIDTH, highest) @ "#" * (count * BAR_WIDTH // highest)
percentile-float @ reports @ divide_up(number * len(ordered), 100) @ __import__("math").ceil(number / 100 * len(ordered))
trailing-space @ render @ ).rstrip(" ") @ )
no-thousands @ render @ {value:,} @ {value}
long-path @ render @ <= PATH_WIDTH @ < PATH_WIDTH
json-escaped @ render @ ensure_ascii=False @ ensure_ascii=True
bar-in-csv @ render @ if "bar" not in report.columns @ if True
abbreviations @ cli @ allow_abbrev=False @ allow_abbrev=True
locale @ cli @ sys.stdout.buffer.write(data) @ print(text, end="")
warning-plural @ cli @ if malformed == 1 @ if malformed == 0
since-until @ cli @ if options.since and options.until and @ if False and
EOF

defect () {
    python3 - "$1" <<'EOF' || { echo "defect $1: NOT PLANTED"; return; }
import os, shutil, sys
rows = [ line.rstrip("\n").split(" @ ") for line in open(os.environ["tmp"] + "/defects", encoding="utf-8") ]
name, module, old, new = next(row for row in rows if row[0] == sys.argv[1])
project = f"{os.environ['tmp']}/{name}"
shutil.copytree(os.environ["CASE"] + "/reference", project)
path = f"{project}/accesslog/{module}.py"
text = open(path, encoding="utf-8").read()
assert text.count(old) == 1, f"{name}: {text.count(old)} occurrences"
open(path, "w", encoding="utf-8").write(text.replace(old, new))
EOF
    out=$(suite "$tmp/$1" "test_hidden_logstats.py")
    found=$(sed -n 's/^\(FAIL\|ERROR\): \([a-z0-9_]*\).*/\2/p' <<<"$out" | sort -u | paste -sd' ')
    if [[ "$(tail -1 <<<"$out")" == FAILED* ]]; then echo "defect $1: found by $found"; else echo "defect $1: NOT FOUND"; fi
}
export -f defect
out=$(cut -d' ' -f1 "$tmp/defects" | xargs -P 4 -I{} bash -c 'defect {}')
sort <<<"$out"
found=$(grep -c ": found by " <<<"$out")
total=$(wc -l <"$tmp/defects")
echo "defects: $found of $total found"
[[ "$found" == "$total" ]] || bad=1
exit $bad
