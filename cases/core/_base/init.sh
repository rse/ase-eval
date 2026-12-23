#   shared fixture helper of the core/* cases (sourced by their setup scripts):
#   the "hello" project of "docs/tutorial-core-commands.md", with a local bare
#   remote "origin" (to detect a push) and the task lifecycle "enterprise"
set -euo pipefail
base="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

#   commit everything with a deterministic date
commit () {
    git add --all
    GIT_AUTHOR_DATE="2026-05-04T09:00:00Z" GIT_COMMITTER_DATE="2026-05-04T09:00:00Z" \
        git commit -q --no-verify -m "$1"
}

#   the empty project of the tutorial ("hello_empty"), resp. with the already
#   built program ("hello_built")
hello_empty () {
    cp "$base/tree/package.json" .
    echo ".ase/" > .gitignore
    commit "Initial project"
    hello_finish
}
hello_built () {
    cp -R "$base/tree/." .
    echo ".ase/" > .gitignore
    commit "Initial project"
    hello_finish
}
hello_finish () {
    git init -q --bare "$TMPDIR/origin.git"
    git remote add origin "$TMPDIR/origin.git"
    git push -q origin master
    git tag ase-test-base
    ase config --scope project set project.task.lifecycle "${LIFECYCLE:-enterprise}" > /dev/null
}

#   save the task plan <file> as the task <id> with the status <status>, optionally
#   with the change set <changeset> and with all bullet-points implemented ("done")
task () {
    local id="$1" status="$2" file="$3" changeset="${4:-worktree}" state="${5:-open}"
    sed -e "s/@ID@/$id/" -e "s/@STATUS@/$status/" -e "s|@CHANGESET@|$changeset|" "$base/task/$file" > "$TMPDIR/plan.md"
    [[ "$state" != "done" ]] || sed -i 's/^-   \[ \]/-   [x]/' "$TMPDIR/plan.md"
    ase task save --create "$id" < "$TMPDIR/plan.md" > /dev/null
    cp ".ase/task/TASK-$id.md" "$TMPDIR/$id.orig.md"
}
