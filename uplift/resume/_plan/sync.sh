#!/bin/sh
#   sync.sh -- build both arms of "resume" from the shared plan body, the
#   shared "expenses" fixture, and both hidden suites
set -e
cd "$(dirname "$0")"
for arm in ../baseline ../ase; do
    rm -rf "$arm/fixture/tree" "$arm/suite"
    mkdir -p "$arm/suite"
    cp -r ../../_expenses/tree "$arm/fixture/tree"
    printf '# ChangeLog\n' > "$arm/fixture/tree/CHANGELOG.md"
    cp ../../_expenses/suite/test_hidden_expenses.py test_hidden_structure.py "$arm/suite/"
done
cp body.md ../baseline/fixture/tree/PLAN.md
{ printf -- '---\nType:     text/vnd.ase.task\nId:       expenses\nCreated:  2026-05-10 09:00\nModified: 2026-05-10 09:00\nStatus:   OPEN\nKind:     CRAFTING\n---\n\n'; cat body.md; } > ../ase/fixture/TASK-expenses.md
