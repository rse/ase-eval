Uplift Benchmark "lint": Seeded-Defect Fixing of `ase-code-lint`
===============================================================

**Question:** with automatic fixing, does `ase-code-lint` find and fix
more seeded code quality defects -- and break less -- than plain Claude
Code asked to lint and fix the code?

| Arm | Lives in | Input |
|---|---|---|
| `baseline` | [`baseline/`](baseline/) | plain Claude Code, *no* ASE plugin (`plugin: false`), the request of `prompt.md` |
| `ase` | [`ase/`](ase/) | `/ase:ase-code-lint --auto --no-changelog --severity=LOW .` |

## The code

`fixture/tree` is a small `inventory` package (`inventory/core.py`, 131
lines) with its own `test_core.py`. It carries **10 seeded defects**, one
per code quality aspect of `ase-code-lint`:

| Aspect | Defect |
|---|---|
| A04 SPELLING | "quantitiy" in a docstring |
| A06 REDUNDANCY | the SKU validation duplicated in `add_article` and `restock` |
| A11 TYPING | `parse_quantity` without type hints |
| A12 ERROR-HANDLING | `load` swallowing every error into an empty inventory |
| A13 MEMORY-LEAK | `load` leaving its file open |
| A16 SECURITY | `backup` passing paths through `os.system` (shell injection) |
| A18 LOGIC | `top_n` returning one article too few |
| A20 DEAD-CODE | the never called `_legacy_total` |
| A21 DOCUMENTATION | `value` documented to return euros, but returning cents |
| A22 TESTING | `test_restock` asserting `... or True` |

and **4 decoys**, which look suspicious but are intended and commented:
the `except KeyError: pass` of `stock` (unknown SKU = no stock), the
banker's rounding of `vat_cents`, the mutable default argument of
`price_label` (a memo), and the broad `except Exception` of
`apply_orders` (which re-raises a `KeyError`).

## Scoring

`suite/test_hidden_lint.py` (17 tests, copied into the sandbox only after
the session) has one test per defect (`test_defect_*`, fails on the
original, passes once fixed), one per decoy (`test_decoy_*`, fails once
its *semantics* is "fixed" away -- a merely restyled decoy still passes),
and 3 regression tests of the public behavior (`test_reg_*`).
`compare.mts` reports the three groups separately, as fixing more and
breaking more trade off. The untouched fixture scores defects 0/10,
decoys 4/4, regression 3/3; the reference fix
([`reference/solution.patch`](reference/solution.patch)) scores 10/10,
4/4, 3/3.

## Notes

- `fixture/` and `suite/` are duplicated in both arms: keep them in sync.
- Both arms lint at the lowest severity, so the spelling and typing
  defects are in scope for both.
