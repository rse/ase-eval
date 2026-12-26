#!/usr/bin/env bash
##
##  run_agent_handoff_test.sh -- test the complete way of the user: only
##  "/ase-plan <change>" and "/ase-fleet --review" are run, and the slim agents
##  implement, prove, and review it, up to the status QUALIFIED (burns about $5 of tokens)
##
##  Usage: ./run_agent_handoff_test.sh [<ase-root> [<sandbox>]]
##
##  <ase-root> is a built ASE working copy with the core command "ase-fleet"
##  (default: the one around this directory). It is only read. The sandbox is
##  always kept, and its path is printed. Given again as <sandbox>, only the
##  fleet runs on the plan already made in it.
##

set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "${1:-$here/..}" && pwd)"
[[ -f "$root/plugin/skills/ase-fleet/SKILL.md" ]] || { echo "ERROR: no skill \"ase-fleet\" in $root" >&2; exit 2; }
[[ -f "$root/tool/dst/ase.js" ]]                 || { echo "ERROR: $root/tool is not built" >&2; exit 2; }

#   a sandbox of its own, with the login of the user only linked
box="${2:-}"
reuse=$([[ -n "$box" ]] && echo 1 || echo 0)
[[ "$reuse" == 1 ]] || box="$(mktemp -d "${ASE_TEST_TMPDIR:-${TMPDIR:-/tmp}}/ase-handoff-XXXXXX")" || exit 2
login="$HOME/.claude/.credentials.json"
for var in $(env | grep -oE '^(CLAUDE|ANTHROPIC_|ASE_)[A-Za-z0-9_]*'); do
    case "$var" in
        ANTHROPIC_API_KEY | CLAUDE_CODE_OAUTH_TOKEN | ANTHROPIC_BASE_URL | ANTHROPIC_MODEL ) ;;
        * ) unset "$var" ;;
    esac
done
export HOME="$box/home" XDG_CONFIG_HOME="$box/home/.config" XDG_STATE_HOME="$box/home/.local/state"
export PATH="$root/tool/bin:$PATH" ASE_SETUP_DEV_BASEDIR="$root" TMPDIR="$box/tmp" NO_UPDATE_NOTIFIER=1
mkdir -p "$HOME/.claude" "$TMPDIR" "$box/project"
[[ ! -e "$login" || "$reuse" == 1 ]] || ln -s "$login" "$HOME/.claude/.credentials.json"
[[ "$reuse" == 1 ]] || echo '{ "disableClaudeAiConnectors": true }' > "$HOME/.claude/settings.json"
git config --global user.name  "ASE Test"
git config --global user.email "ase-test@localhost"
git config --global init.defaultBranch master
cd "$box/project" || exit 2
finish () {
    ase agent fleet stop > /dev/null 2>&1
    ase service stop     > /dev/null 2>&1
    echo "sandbox: $box"
    exit "$1"
}
[[ "$reuse" == 1 ]] || { ase setup install --dev --tool claude && git init -q && source "$here/cases/core/_base/init.sh" && hello_built; } \
    > "$box/setup.log" 2>&1 || { tail -5 "$box/setup.log"; finish 2; }
set +e

#   the two steps of the user, each in a session of its own: plan the change, and hand the plan over
step () {
    ASE_HEADLESS=true claude -p --output-format json --permission-mode auto --max-budget-usd 8 "$2" < /dev/null > "$box/$1.json"
    node -e 'const r = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))
        console.log(`${process.argv[2]}:   $${r.total_cost_usd.toFixed(2)}, ${Math.round(r.duration_ms / 1000)} s`)' "$box/$1.json" "$1"
}
if [[ "$reuse" == 0 ]]; then
    step plan    "/ase:ase-plan shout: add an option --shout which prints the greeting in upper case"
    step handoff "/ase:ase-fleet --review shout"
fi
key () { ase task load shout 2> /dev/null | sed -n "s/^$1: *//p" | head -1; }
echo "plan:   status $(key Status), assignee \"$(key Assignee)\", changeset \"$(key Changeset)\""

#   the fleet, which has to end without the user
cat > .ase/fleet.yaml <<'EOF'
default:
    tool:     claude
    parallel: 1
    timeout:  15m

slim-implementer:

slim-qualifier:
EOF
start=$SECONDS
ase agent fleet start > "$box/fleet-start.log" 2>&1 || { cat "$box/fleet-start.log"; finish 1; }
for (( i = 0; i < 300; i++ )); do
    [[ "$(key Status)" =~ ^(QUALIFIED|STALLED|DECLINED)$ ]] && break
    sleep 3
done
echo "fleet:  status $(key Status) after $(( SECONDS - start )) s, tags \"$(key Tags)\""
ase task load shout > "$box/task.md"
cp .ase/agent/fleet.log "$box/fleet.log"
node "$here/agent/attachment.mjs" "$box/task.md" review

#   the result on the branch of the change set
branch="$(key Changeset | sed 's/^branch://')"
git worktree add -q --detach "$box/result" "${branch:-cs-shout}" &&
    [[ "$(key Status)" == QUALIFIED && "$(key Tags)" == *ase-agent-qualifier-review:approved* ]] &&
    [[ "$(node "$box/result/src/hello.js" --shout Ada)" == "HELLO, ADA!" ]] &&
    [[ "$(node "$box/result/src/hello.js" Ada)" == "Hello, Ada!" ]] &&
    { echo "PASS"; finish 0; }
echo "FAIL"
finish 1
