source "$CASE_DIR/../_base/init.sh"
hello_built
echo "Licensed under MIT." >> README.md
git add README.md
echo "/*  work in progress  */" >> src/hello.js
echo "notes" > notes.txt
git status --porcelain > "$TMPDIR/status"
