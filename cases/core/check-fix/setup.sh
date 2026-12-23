source "$CASE_DIR/../_base/init.sh"
hello_built
python3 - <<'PY'
p = "src/hello.js"
s = open(p).read()
s = s.replace('const name = args.join(" ").trim()', '/*  collapse repeated blanks between the parts of the name  */\n    const name = args.join(" ").replace(/\\s+/, "").trim()')
open(p, "w").write(s)
PY
test "$(node src/hello.js Ada Lovelace)" = "Hello, AdaLovelace!"
