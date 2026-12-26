source "$CASE_DIR/../_base/init.sh"
hello_built
task shout DRAFTED shout.md
python3 - <<'PY'
p = ".ase/task/TASK-shout.md"
s = open(p).read()
s = s.replace("##  DESIGN (HOW)", """-   [?] IFC: **Price List**: The customer has not decided yet whether `--shout` is
    offered to all users, or to the paying ones only. Only the customer can tell.

##  DESIGN (HOW)""")
open(p, "w").write(s)
PY
