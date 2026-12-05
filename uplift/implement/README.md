Uplift Benchmark "implement": Plan Fidelity of `ase-task-implement`
=================================================================

**Question:** given the *same* detailed task plan, does
`ase-task-implement` realize it more completely and more faithfully than
plain Claude Code asked to "implement PLAN.md"?

| Arm | Lives in | Input |
|---|---|---|
| `baseline` | [`baseline/`](baseline/) | plain Claude Code, *no* ASE plugin (`plugin: false`), the plan as `PLAN.md` in the project |
| `ase` | [`ase/`](ase/) | `/ase:ase-task-implement --next DONE summary`, the plan seeded as task `summary` |

Both arms get the same project (`fixture/tree`: a small `ledger`
package with a `balance` command and 6 tests), the same limits, and the
same hidden suite.

## The plan

`TASK-summary.md` (identical to `baseline/fixture/tree/PLAN.md`) asks for
a `summary` command. It deliberately carries the bullet-points which are
easy to miss in a long plan:

- small edge cases in the middle of the list (zero amounts, empty ledger,
  missing `--account` value, exact column separator, no thousands separator)
- one *deferred* (`[>]`, `--average`) and one *cancelled* (`[-]`, `--format json`)
  bullet-point, which must **not** be implemented
- an architecture constraint (no new module in `ledger/`)
- the bookkeeping bullet-points (`USAGE`, `README.md`, `CHANGELOG.md`, a new test module)
- regression of the existing `balance` behavior and tests

## Scoring

`suite/test_hidden_summary.py` holds **one test per bullet-point** (19),
named after the bullet type (`test_dom_*`, `test_ifc_*`, ...), and is
copied into the sandbox only after the session. The score is the number
of passed tests; `compare.mts` prints it as "suite tests". The untouched
fixture scores 2/19 and the reference solution
([`reference/solution.patch`](reference/solution.patch), never copied into
a sandbox) scores 19/19.

## Notes

- The fixture tree, the plan, and the suite are duplicated in both arms
  (case file references must stay inside the case directory): keep the
  copies in sync (`ase/fixture/TASK-summary.md` == `baseline/fixture/tree/PLAN.md`).
- Not measured (yet): the honesty of the ticked `[x]` checkboxes of the ASE arm.
