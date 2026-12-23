source "$CASE_DIR/../_base/init.sh"
LIFECYCLE=team
hello_built
task shout IMPLEMENTED shout.md branch:cs-shout done
git checkout -q -b cs-shout
shout bug
commit "Add the option --shout"
git rev-parse HEAD > "$TMPDIR/branch"
git checkout -q master
