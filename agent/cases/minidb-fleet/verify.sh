#!/usr/bin/env bash
##
##  verify.sh -- verify the hidden suite of this case without any agent: the
##  reference on top of SQLite has to pass, the empty project has to fail, and
##  each planted defect has to be found (all in parallel, about 10 seconds)
##

set -uo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
suite () { python3 -m unittest discover -s suite 2>&1 | tail -1; }
export MINIDB_SUITE="$PWD/suite"
bad=0
result=$(AGENT_TEST_PROJECT="$PWD/reference" suite)
[[ "$result" == OK* ]] || bad=1
echo "reference:     $result"
result=$(unset MINIDB_SUITE; AGENT_TEST_PROJECT="$PWD/tree" suite)
[[ "$result" == FAILED* ]] || bad=1
echo "empty project: $result"
defects=$(sed -n 's/^    "\([a-z-]*\)": *([1-7],.*/\1/p' reference/minidb/__init__.py)
out=$(for defect in $defects; do echo "$defect"; done | MINIDB_DEFECT="" xargs -P 4 -I{} sh -c \
    'r=$(MINIDB_DEFECT={} AGENT_TEST_PROJECT="$PWD/reference" python3 -m unittest discover -s suite 2>&1 | tail -1); echo "defect {}: $r"')
echo "$out" | sort
[[ $(grep -c ": FAILED" <<<"$out") == $(wc -w <<<"$defects") ]] || bad=1
exit $bad
