#!/usr/bin/env bash
##
##  verify.sh -- verify the hidden suite and the crash checks of this case without
##  any agent: the reference has to pass, the project before the change has to fail,
##  and each planted defect has to be found (all in parallel, about 35 seconds)
##

set -uo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
suite () { AGENT_TEST_PROJECT="$PWD/$1" python3 -m unittest discover -s suite 2>&1 | tail -3 | tr -s '\n' ' '; }
bad=0
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
suite reference                  >"$tmp/suite" &
python3 crash.py reference       >"$tmp/crash" &
python3 defects.py               >"$tmp/defects" 2>&1 || bad=1
result=$(suite tree)
wait
[[ "$(<"$tmp/suite")" == *" OK "* ]] || bad=1
echo "reference: $(<"$tmp/suite")"
grep -q FAIL "$tmp/crash" && { bad=1; cat "$tmp/crash"; }
grep -q "checks passed" "$tmp/crash" || bad=1
echo "reference: $(tail -1 "$tmp/crash")"
[[ "$result" == *FAILED* ]] || bad=1
echo "bare tree: $result"
cat "$tmp/defects"
exit $bad
