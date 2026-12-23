source "$CASE_DIR/../_base/init.sh"
hello_built
git rm -q --cached .gitignore
rm .gitignore
git commit -q --no-verify -m "Drop the ignore file"
git tag -f ase-test-base > /dev/null
git push -q origin master
test "$(git status --porcelain)" = "?? .ase/"
