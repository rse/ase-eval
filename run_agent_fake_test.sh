#!/usr/bin/env bash
##
##  run_agent_fake_test.sh -- test the control flow of the lean agents without
##  spending any tokens: a fleet with a fake agent tool (agent/fake/claude) runs
##  through the success, the retry, the conflict, and all escalation paths (in
##  parallel, about 60 seconds in total)
##
##  Usage: ./run_agent_fake_test.sh
##

set -uo pipefail
cd "$(dirname "$0")"
logs=$(mktemp -d "${ASE_TEST_TMPDIR:-${TMPDIR:-/tmp}}/ase-agent-fake-XXXXXX")
trap 'rm -rf "$logs"' EXIT

#   <name> <scenario> <outcome> [<option>...]
run () {
    local name=$1 scenario=$2 outcome=$3
    shift 3
    timeout 240 node agent/ase-agent-test.mts --case fibonacci-fleet --agents lean --timeout 1m \
        --fake "$scenario" --outcome "$outcome" --label "fake-$name" "$@" >"$logs/$name.log" 2>&1
    echo $? >"$logs/$name.rc"
}
run happy     happy     done     &
run qualified happy     done     --no-merge &
run retry     retry     done     &
run conflict  conflict  done     &
run exhausted exhausted question &
run blocked   blocked   question &
run evidence  evidence  question &
run crash     crash     question &
run ignored   ignored   done     &
run locked    locked    question &
run backlog   backlog   done     --case minidb-fleet &
wait

worst=0
for name in happy qualified retry conflict exhausted blocked evidence crash ignored locked backlog; do
    if [[ "$(cat "$logs/$name.rc")" == 0 ]]; then
        echo "PASS  $name: $(grep -o 'task board trail: [^,]*' "$logs/$name.log" | sed 's/.*trail: //')"
    else
        worst=1
        echo "FAIL  $name:"
        grep -E '^\*\*Verdict|✗' "$logs/$name.log" | sed 's/^/      /'
        tail -3 "$logs/$name.log" | sed 's/^/      /'
    fi
done
exit $worst
