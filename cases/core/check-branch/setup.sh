source "$CASE_DIR/../_base/init.sh"
hello_built
task shout IMPLEMENTED shout.md branch:cs-shout done
git checkout -q -b cs-shout
shout good
cat >> test/hello.test.js <<'EOF'
test("shouts the greeting of a person", () => {
    assert.deepEqual(run("--shout", "Ada"), { code: 0, out: "HELLO, ADA!\n", err: "" })
})
test("shouts the greeting of the world", () => {
    assert.deepEqual(run("--shout"), { code: 0, out: "HELLO, WORLD!\n", err: "" })
})
EOF
node --test > /dev/null
commit "Add the option --shout"
git rev-parse HEAD > "$TMPDIR/branch"
git checkout -q master
