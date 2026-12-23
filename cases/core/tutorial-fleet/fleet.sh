#   run the fleet of the tutorial until the task "shout" is implemented (at most 15
#   minutes), in a HOME of its own with the plugin of the working copy installed,
#   as the agents spawn the plain agent tool CLI, which sees installed plugins only
set -uo pipefail
ase_root="$(cd "$CASE_DIR/../../../.." && pwd)"
sandbox_home="$HOME"
export HOME="$TMPDIR/fleet-home" ASE_SETUP_DEV_BASEDIR="$ase_root"
export XDG_CONFIG_HOME="$HOME/.config" XDG_STATE_HOME="$HOME/.local/state"
unset ASE_HEADLESS
status () { sed -n 's/^Status: *//p' .ase/task/TASK-shout.md; }
mkdir -p "$HOME/.claude"
[[ ! -e "$sandbox_home/.claude/.credentials.json" ]] || ln -s "$(readlink -f "$sandbox_home/.claude/.credentials.json")" "$HOME/.claude/.credentials.json"
echo '{ "disableClaudeAiConnectors": true }' > "$HOME/.claude/settings.json"
git config --global user.name  "ASE Test"
git config --global user.email "ase-test@localhost"
ase setup install --dev --tool claude || exit 1
cat > .ase/fleet.yaml <<'EOF'
default:
    tool:     claude
    parallel: 1
    timeout:  15m

estimator:
    kind:     estimator
    mode:     phase

implementer:
    kind:     implementer
    mode:     implement
EOF
ase agent fleet start || { status > "$TMPDIR/fleet.status"; exit 1; }
for (( i = 0; i < 180; i++ )); do
    [[ "$(status)" != PLANNED && "$(status)" != IMPLEMENTING ]] && break
    sleep 5
done
ase agent fleet stop
status > "$TMPDIR/fleet.status"
cp .ase/agent/fleet.log "$TMPDIR/fleet.log"
tail -5 .ase/agent/fleet.log
[[ "$(status)" == IMPLEMENTED ]]
