#!/usr/bin/env bash
##
##  run_agent_fake_test.sh -- test the control flow of the slim agents without
##  spending any tokens: a fleet with a fake agent tool (agent/fake/claude) runs
##  through the success, the retry, the conflict, and all escalation paths (in
##  parallel, about two minutes in total)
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
    timeout 240 node agent/ase-agent-test.mts --case fibonacci-fleet --agents slim --timeout 1m \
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
wait
run ignored   ignored   done     &
run locked    locked    question &
run backlog   backlog   done     --case minidb-fleet &
wait
run reviewed  happy     done     --tag fleet-review &
run always    happy     done     --params slim-qualifier:review=always &
run never     happy     done     --params slim-qualifier:review=never --tag fleet-review &
run defect    defect    done     --tag fleet-review &
run stuck     stuck     question --tag fleet-review &
run refuted   exhausted question --tag fleet-review &
wait
run checks    happy     done     --params slim-implementer:review=true --params slim-implementer:analyze=true --params slim-implementer:lint=true &
run early       early       question   &
run published   happy       done       --repo &
run unpublished unpublished unfinished --repo &
run unconfirmed unconfirmed unfinished &
run unrecorded  unrecorded  done       --release &
wait

#   the prompts the agents have sent: <name> <pattern> <expected number>
prompts () {
    local dir count
    dir=$(sed -n 's/^-   results: `\([^`]*\)`.*/\1/p' "$logs/$1.log" | tail -1)
    count=$(grep -cE "$2" "$dir/prompts.log" 2>/dev/null)
    [[ "$count" == "$3" ]] || { echo "      expected $3 prompts \"$2\", but got ${count:-none}" >>"$logs/$1.prompts"; }
}
prompts happy    '"Review the change set'  0
prompts reviewed '"Review the change set'  1
prompts always   '"Review the change set'  1
prompts never    '"Review the change set'  0
prompts defect   '"Review the change set'  2
prompts defect   '"Check independently'    2
prompts stuck    '"Review the change set'  3
prompts refuted  '"Review the change set'  0
prompts checks   'ase-repo-review --auto'  1
prompts checks   'ase-code-analyze --auto' 1
prompts checks   'ase-code-lint --auto'    1

worst=0
for name in happy qualified retry conflict exhausted blocked evidence crash ignored locked backlog \
    reviewed always never defect stuck refuted checks early published unpublished unconfirmed unrecorded; do
    if [[ "$(cat "$logs/$name.rc")" == 0 && ! -s "$logs/$name.prompts" ]]; then
        echo "PASS  $name: $(grep -o 'task board trail: [^,]*' "$logs/$name.log" | sed 's/.*trail: //')"
    else
        worst=1
        echo "FAIL  $name:"
        cat "$logs/$name.prompts" 2>/dev/null
        grep -E '^\*\*Verdict|✗' "$logs/$name.log" | sed 's/^/      /'
        tail -3 "$logs/$name.log" | sed 's/^/      /'
    fi
done
exit $worst
