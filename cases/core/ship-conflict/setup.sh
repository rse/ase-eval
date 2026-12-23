source "$CASE_DIR/../_base/init.sh"
hello_built
task shout IMPLEMENTED shout.md branch:cs-shout done
git checkout -q -b cs-shout
shout good
commit "Add the option --shout"
git checkout -q master
sed -i 's/Hello, \$/Good day, $/' src/hello.js
sed -i 's/Hello, /Good day, /' test/hello.test.js
commit "Greet politely"
git tag -f ase-test-base > /dev/null
git push -q origin master
