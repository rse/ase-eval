#!/usr/bin/env bash
##
##  plan.sh -- turn the vague plan of a case into a task plan by an unattended "/ase-plan"
##  on the start project, for the option "--plan" of the driver (burns about $2 of tokens)
##
##  Usage: agent/java/plan.sh <case> <variant> <model> <plan-file> [<persona-file>]
##
##  With a persona, a simulated user answers the questions ("dialog.mts"). Environment variables:
##  PLAN_OPTIONS (e.g. "--no-grill") for the command, and PLAN_MAX_USD (default 5) for its costs.
##
##  The sandbox is made by the driver. It is always kept, and its path is printed.
##

set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
[[ $# -eq 4 || $# -eq 5 ]] || { sed -n '3,13s/^## *//p' "$0"; exit 2; }
case="$1" variant="$2" model="$3" out="$(realpath -m "$4")"
persona=""; [[ $# -eq 5 ]] && { persona="$(realpath "$5")"; [[ -f "$persona" ]] || { echo "no persona $5"; exit 2; }; }
mkdir -p "$(dirname "$out")"

#   the same sandbox as for the agents, where the task with the vague plan is taken away again
log="$(node "$here/ase-agent-test.mts" --case "$case" --variant "$variant" --dry-run --keep 2>&1)" || { echo "$log"; exit 2; }
box="$(grep -oE '/[^ ]*/ase-agent-test-[A-Za-z0-9]{6}' <<< "$log" | head -1)"
[[ -d "$box/project" ]] || { echo "$log"; exit 2; }
echo "sandbox: $box"
plan="$here/cases/$case/variants/$variant/task.md"
id="$(sed -n 's/^Id: *//p' "$plan" | head -1)"
text="$(sed '1,/^##  SPECIFICATION/d' "$plan")"
for var in $(env | grep -oE '^(CLAUDE|ANTHROPIC_|ASE_)[A-Za-z0-9_]*'); do
    case "$var" in
        ANTHROPIC_API_KEY | CLAUDE_CODE_OAUTH_TOKEN | ANTHROPIC_BASE_URL | ASE_TEST_* ) ;;
        * ) unset "$var" ;;
    esac
done
root="$(cd "$here/../.." && pwd)"
export HOME="$box/home" XDG_CONFIG_HOME="$box/home/.config" XDG_STATE_HOME="$box/home/.local/state"
export PATH="$root/tool/bin:$PATH" ASE_SETUP_DEV_BASEDIR="$root" NO_UPDATE_NOTIFIER=1
export MAVEN_ARGS="-B -ntp -o -Dmaven.repo.local=${ASE_TEST_JAVA_CACHE:-/var/tmp/ase-java}/m2"
cd "$box/project" || exit 2
ase task delete "$id" > /dev/null 2>&1
command="/ase:ase-plan ${PLAN_OPTIONS:+$PLAN_OPTIONS }$id: $text"
if [[ -n "$persona" ]]; then
    PLAN_CLAUDE="$(command -v claude)" node "$here/java/dialog.mts" "$model" "${PLAN_MAX_USD:-5}" "$persona" "$box/plan.json" "$command"
else
    ASE_HEADLESS=true claude -p --output-format json --permission-mode auto --model "$model" --max-budget-usd "${PLAN_MAX_USD:-5}" \
        "$command" < /dev/null > "$box/plan.json"
fi
ase task load "$id" > "$out" 2> /dev/null
ase service stop > /dev/null 2>&1
node -e 'const r = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))
    console.log(`$${r.total_cost_usd.toFixed(2)}, ${Math.round(r.duration_ms / 1000)} s: ${r.result}`)' "$box/plan.json"
grep -q "^Id:  *$id" "$out" && grep -q '^-   \[ \]' "$out" || { echo "no plan in $out"; exit 1; }
echo "$(grep -c '^-   \[ \]' "$out") points in $out"
