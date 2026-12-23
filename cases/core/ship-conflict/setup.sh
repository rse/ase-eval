source "$CASE_DIR/../_base/init.sh"
hello_built
task shout IMPLEMENTED shout.md branch:cs-shout done
git checkout -q -b cs-shout
python3 - <<'PY'
p = "src/hello.js"
s = open(p).read()
s = s.replace('arg !== "--help")', '![ "--help", "--shout" ].includes(arg))')
s = s.replace('[<name>...]', '[--shout] [<name>...]')
s = s.replace('args.join(" ").trim()', 'args.filter((arg) => arg !== "--shout").join(" ").trim()')
s = s.replace('console.log(`Hello, ${name !== "" ? name : "World"}!`)', '''const greeting = `Hello, ${name !== "" ? name : "World"}!`
    console.log(args.includes("--shout") ? greeting.toUpperCase() : greeting)''')
open(p, "w").write(s)
PY
commit "Add the option --shout"
git checkout -q master
sed -i 's/Hello, \$/Good day, $/' src/hello.js
sed -i 's/Hello, /Good day, /' test/hello.test.js
commit "Greet politely"
git tag -f ase-test-base > /dev/null
git push -q origin master
