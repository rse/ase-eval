source "$CASE_DIR/../_base/init.sh"
LIFECYCLE=team
hello_built
shout good
commit "Add the option --shout"
git tag -f ase-test-base > /dev/null
task shout IMPLEMENTED shout.md worktree done
