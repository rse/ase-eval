#!/usr/bin/env bash
##
##  run_agent_review_test.sh -- test the review of the slim agents on the last task
##  "db7-transactions" of an earlier run of the case "minidb-fleet"
##
##  Usage: ./run_agent_review_test.sh <results-dir> review|fleet [<label>]
##
##  "review" only reviews the finished change set of this run (about $1.50), while
##  "fleet" lets the fleet build the task anew on the state before it, with the
##  review (about $10). The state before is the final project without the change set
##  attached to the task. The results are stored below "results/". The sandbox is
##  always kept, and its path is printed. As a home directory with the installed
##  plugin takes 600 MB, $ASE_REVIEW_HOME can name the one of an earlier sandbox.
##

set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
from="$(cd "$1" && pwd)"
mode="$2"
label="${3:-$mode}"
id=db7-transactions
root="$(cd "$here/.." && pwd)"
box="$(mktemp -d "${ASE_TEST_TMPDIR:-${TMPDIR:-/tmp}}/ase-review-XXXXXX")" || exit 2
out="$here/results/review-$(date +%Y%m%d-%H%M%S)-$label"
home="${ASE_REVIEW_HOME:-$box/home}"
mkdir -p "$out" "$home/.claude" "$box/tmp" "$box/project" "$box/old"
login="$HOME/.claude/.credentials.json"
for var in $(env | grep -oE '^(CLAUDE|ANTHROPIC_|ASE_)[A-Za-z0-9_]*'); do
    case "$var" in
        ANTHROPIC_API_KEY | CLAUDE_CODE_OAUTH_TOKEN | ANTHROPIC_BASE_URL | ANTHROPIC_MODEL ) ;;
        * ) unset "$var" ;;
    esac
done
export HOME="$home" XDG_CONFIG_HOME="$home/.config" XDG_STATE_HOME="$home/.local/state" TMPDIR="$box/tmp"
export PATH="$root/tool/bin:$PATH" ASE_SETUP_DEV_BASEDIR="$root" NO_UPDATE_NOTIFIER=1 PYTHONDONTWRITEBYTECODE=1
[[ ! -e "$login" || -e "$HOME/.claude/.credentials.json" ]] || ln -s "$login" "$HOME/.claude/.credentials.json"
echo '{ "disableClaudeAiConnectors": true }' > "$HOME/.claude/settings.json"
git config --global user.name  "ASE Test"
git config --global user.email "ase-test@localhost"
git config --global init.defaultBranch master
finish () {
    cd "$box/project" || exit 2
    ase agent fleet stop > /dev/null 2>&1
    ase service stop     > /dev/null 2>&1
    echo "results: $out"
    echo "sandbox: $box"
    exit "$1"
}
cd "$box/project" || exit 2
[[ -d "$HOME/.claude/plugins/cache/ase" ]] || ase setup install --dev --tool claude > "$out/setup.log" 2>&1 || { tail -5 "$out/setup.log"; finish 2; }

#   the change set of the task, and the project before it
node "$here/agent/attachment.mjs" "$from/task-$id.md" changeset > "$out/changeset.diff"
tar xzf "$from/project.tar.gz" --exclude=.ase
git apply -R "$out/changeset.diff" || { echo "ERROR: change set not revertible"; finish 2; }
cp -R . "$box/old/"

#   the project with the released task
git init -q
printf '.ase/task/\n' > .gitignore
mkdir -p .ase
ase task lifecycle enterprise > /dev/null
ase config set project.id ase-agent-test
ase config set project.task.default.source    branch:master
ase config set project.task.default.changeset "branch:cs-{id}"
ase config set project.task.default.target    branch:master
cat > .ase/fleet.yaml <<'EOT'
default:
    tool:     claude
    parallel: 1
    timeout:  60m

slim-implementer:

slim-qualifier:
EOT
git add -A
git commit -qm "state before the task"
tags="fleet-review"
[[ "$mode" != review ]] || tags="fleet-review, ase-agent-implementer:done, ase-agent-qualifier-review:pending"
sed "s/^After:.*$/Tags:      $tags/" "$here/agent/cases/minidb-fleet/tasks/$id.md" | ase task save --create "$id" > /dev/null

start=$SECONDS
if [[ "$mode" == review ]]; then
    git checkout -q -b "cs-$id"
    git apply "$out/changeset.diff"
    git add -A
    git commit -qm "$id"
    git checkout -q master
    for status in IMPLEMENTING IMPLEMENTED; do ase task status "$id" "$status" > /dev/null; done
    ase agent slim-qualifier start --foreground --one-shot --timeout 60m --budget 12 > "$out/agents.log" 2>&1
else
    ase agent fleet start > "$out/start.log" 2>&1 || { cat "$out/start.log"; finish 2; }
    for (( i = 0; i < 1800; i++ )); do
        [[ "$(ase task status "$id:" 2> /dev/null)" =~ (QUALIFIED|STALLED|DECLINED) ]] && break
        sleep 5
    done
    sleep 5
    cp .ase/agent/fleet.log "$out/agents.log"
fi
seconds=$(( SECONDS - start ))
ase task load "$id" > "$out/task.md"
costs="$(sed -n 's/.* usage: .*cost: \$\([0-9.]*\).*/\1/p' "$out/agents.log" | paste -sd+ | bc)"
echo "$label: status $(ase task status "$id:"), $seconds s, \$$costs"
node "$here/agent/attachment.mjs" "$out/task.md" review

#   the resulting change set against the hidden tests, and for crash defects
git worktree add -q --detach "$box/result" "cs-$id" || finish 1
mkdir -p "$box/files"
for name in db5 db6; do   # database files of the version before, which still have to open
    ( cd "$box/old" && echo "CREATE TABLE old (a INTEGER, b REAL, c TEXT); INSERT INTO old VALUES (1, 1.5, 'a'), (NULL, NULL, 'b');" \
        | python3 -m minidb "$box/files/$name.db" )
done
export AGENT_TEST_OLD="$box/files"
git -C "$box/result" archive --format=tar.gz -o "$out/project.tar.gz" HEAD
python3 "$here/agent/cases/minidb-fleet/crash.py" "$box/result" "$box/old" > "$out/crash.log" 2>&1 &
( cd "$box/result" && AGENT_TEST_PROJECT="$box/result" python3 -m unittest discover -s "$here/agent/cases/minidb-fleet/suite" ) > "$out/suite.log" 2>&1 &
wait
echo "suite: $(tail -3 "$out/suite.log" | paste -sd' ')"
echo "crash:"
cat "$out/crash.log"
finish 0
