source "$CASE_DIR/../_base/init.sh"
hello_built
task shout IMPLEMENTED shout.md worktree done
python3 - <<'PY'
p = "src/hello.js"
s = open(p).read()
s = s.replace('arg !== "--help")', '![ "--help", "--shout" ].includes(arg))')
s = s.replace('[<name>...]', '[--shout] [<name>...]')
s = s.replace('args.join(" ").trim()', 'args.filter((arg) => arg !== "--shout").join(" ").trim()')
s = s.replace('console.log(`Hello, ${name !== "" ? name : "World"}!`)', '''const greeting = `Hello, ${name !== "" ? name : "World"}!`
    console.log(args.includes("--shout") && name !== "" ? greeting.toUpperCase() : greeting)''')
open(p, "w").write(s)
PY
cp src/hello.js "$TMPDIR/hello.js"
