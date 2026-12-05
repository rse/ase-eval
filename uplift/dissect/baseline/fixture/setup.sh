#   uplift benchmark "dissect": overlay the uncommitted 4-concern change set onto
#   the committed "shop" project and keep a copy of its diff (inside ".git", so
#   it is invisible to the session) for the hidden suite
set -euo pipefail
cp -R "$CASE_DIR/fixture/change/." .
git diff HEAD > .git/uplift-original.diff
git rev-parse HEAD > .git/uplift-base
