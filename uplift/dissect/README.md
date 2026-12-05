Uplift Benchmark "dissect": Change-Set Splitting of `ase-repo-dissect`
=====================================================================

**Question:** does `ase-repo-dissect` split a mixed change set into
cleaner, independently valid parts than plain Claude Code asked to split
it into Git worktrees?

| Arm | Lives in | Input |
|---|---|---|
| `baseline` | [`baseline/`](baseline/) | plain Claude Code, *no* ASE plugin (`plugin: false`), the request of `prompt.md` |
| `ase` | [`ase/`](ase/) | `/ase:ase-repo-dissect --max-parts 4` (worktree mode) |
| `ase-sequential` | [`ase-sequential/`](ase-sequential/) | `/ase:ase-repo-dissect --sequential --max-parts 4`, with a scripted user who accepts and commits every staged part (`answers.yaml`) |

The two ASE modes differ in one point which matters here: worktree mode
applies every part as a byte-exact patch and hence never splits a Git
hunk (`SKILL.md`, step 2), while sequential mode stages every part via
`ase-repo-stage`, which splits mixed hunks. Sequential mode leaves the
committing to the user, so its scripted user runs `git commit` (rule key
`run`, see `TESTS.md`) before answering `COMMITTED`.

## The change set

`fixture/tree` (a small `shop` package with 5 tests) is committed;
`fixture/setup.sh` overlays `fixture/change` as an *uncommitted* change
set of four unrelated concerns:

1. **gift-wrap**: a feature over 4 files (constant, cart field, receipt line, test)
2. **rename**: `_round_cents` renamed to `round_half_up` with all call sites (mutually dependent hunks)
3. **clamp**: a bug fix clamping the discount percentage, plus its test
4. **usage**: a README usage section

The difficulty: concerns 1+2 and 2+3 sit *inside the same Git hunks*
(adjacent lines in `pricing.py`, `cart.py`, and `report.py`), so a
correct split must cut hunks apart and re-create the context lines of
each part (e.g. the gift-wrap part must keep calling `_round_cents`).
A split by file or by `git diff` hunk is wrong.

## Scoring

`suite/test_hidden_dissect.py` (10 tests, copied into the sandbox only
after the session) checks: the original working copy is untouched, 2-4
part worktrees exist, each concern lands *completely* in *exactly one*
worktree which carries *no other* concern (4 tests), no part mixes
concerns, no part changes files outside the change set, each part passes
its own `tests/` on its own, and each part has its own branch based on
`HEAD`. The untouched fixture scores 1/10, a coarse 2-way split (README
vs. the rest) 6/10, and the reference dissection
([`reference/dissect.py`](reference/dissect.py)) 10/10.

The `ase-sequential` arm produces *commits* instead of worktrees, so it
has its own suite (`ase-sequential/suite/test_hidden_dissect_seq.py`, 10
tests) with the same concern markers: the final state equals the
original change set, 2-4 part commits exist, each concern lands
completely in exactly one commit carrying no other concern (4 tests), no
commit mixes concerns, no commit changes files outside the change set,
each commit passes `tests/` on its own (stacked on the earlier parts),
and nothing remains uncommitted. The untouched fixture scores 1/10 and a
stacked-commit version of the reference dissection 10/10.

## Notes

- `fixture/` is duplicated in all three arms, `suite/` in the two worktree arms: keep them in sync.
- The worktree suites ignore the Python bytecode caches (`__pycache__/`) an
  agent leaves in a worktree by running its tests (an oracle bug of the
  first measurement, rescored offline, see `../RESULTS.md`).
- The baseline prompt names `.ase/worktree/` only to place the worktrees
  where the ASE arm puts them; the suite finds the parts through `git
  worktree list`, wherever they are.
