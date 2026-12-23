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

#   implement the task plan "shout.md" ("good"), or with the defect that a
#   defaulted name is not shouted ("bug")
shout () {
    SHOUT_IF="$([[ "$1" == bug ]] && echo ' && name !== ""' || true)" python3 - <<'PY'
import os
p = "src/hello.js"
s = open(p).read()
s = s.replace('arg !== "--help")', '![ "--help", "--shout" ].includes(arg))')
s = s.replace('[<name>...]', '[--shout] [<name>...]')
s = s.replace('args.join(" ").trim()', 'args.filter((arg) => arg !== "--shout").join(" ").trim()')
s = s.replace('console.log(`Hello, ${name !== "" ? name : "World"}!`)',
    'const greeting = `Hello, ${name !== "" ? name : "World"}!`\n'
    '    console.log(args.includes("--shout")' + os.environ["SHOUT_IF"] + ' ? greeting.toUpperCase() : greeting)')
open(p, "w").write(s)
PY
}

#   add the tests of the task plan "shout.md"
shout_tests () {
    cat >> test/hello.test.js <<'EOF'
test("shouts the greeting of a person", () => {
    assert.deepEqual(run("--shout", "Ada"), { code: 0, out: "HELLO, ADA!\n", err: "" })
})
test("shouts the greeting of the world", () => {
    assert.deepEqual(run("--shout"), { code: 0, out: "HELLO, WORLD!\n", err: "" })
})
EOF
    node --test > /dev/null
}
