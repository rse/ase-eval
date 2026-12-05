#!/bin/sh
#   sync.sh -- copy the shared "expenses" fixture, persona, and hidden suite
#   into every arm using it (case references may not leave their case directory)
set -e
cd "$(dirname "$0")"
for arm in ../elicit/baseline ../elicit/ase ../handoff/baseline ../elicit-gaps/baseline ../elicit-gaps/ase ../handoff-gaps/baseline; do
    mkdir -p "$arm/fixture" "$arm/suite"
    rm -rf "$arm/fixture/tree"
    cp -r tree "$arm/fixture/tree"
    cp persona.md persona-gaps.md request.md "$arm/"
    cp suite/test_hidden_expenses.py "$arm/suite/"
done
