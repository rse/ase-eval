# Core Commands: Test Results

Log of the full runs of all `core/*` cases, newest first. The errors found
earlier are described in `CORE-COMMANDS-FINDINGS.md`.

## 2026-12-23, 12:56 to 13:27

**Result: 35 of 35 cases and 63 of 63 runs passed on the first run.** Nothing had to be fixed.

- **Model:** `claude-opus-5-6`, also as judge and simulated user
- **`ase`:** `b1baada5` (`core-commands`, including `master` of `rse/ase` up to `b70ac4ce`)
- **`ase-eval`:** `e928d82`
- **Cost:** $94.87, including $0.11 for the simulated user, which the table leaves out
- **Fleet agents:** the harness does not count the two agents in `tutorial-fleet`; one reported
  $0.62, the other no cost (about $1 in earlier runs)
- **Runs:** 28 cases twice, seven expensive ones once; 3 runs in parallel
- **Raw results:** `results/core-full` (local only, ignored by Git)

| Case | Passed | Duration per run | Cost per run |
|---|---|---|---|
| `bogus-option` | 2/2 | 41s, 42s | $0.64, $0.61 |
| `build-branch` | 1/1 | 3m 36s | $4.31 |
| `build-refusals` | 2/2 | 28s, 29s | $0.87, $0.87 |
| `check-branch` | 2/2 | 1m 40s, 2m 00s | $1.49, $1.50 |
| `check-bug` | 2/2 | 1m 53s, 1m 48s | $1.49, $1.46 |
| `check-fix` | 2/2 | 56s, 1m 01s | $0.73, $0.78 |
| `errors` | 2/2 | 49s, 52s | $2.06, $1.98 |
| `help` | 2/2 | 1m 00s, 1m 01s | $0.81, $0.76 |
| `nothing-ase-only` | 2/2 | 20s, 17s | $0.52, $0.53 |
| `nothing-clean` | 2/2 | 19s, 19s | $0.54, $0.53 |
| `plan-finished` | 2/2 | 42s, 52s | $0.85, $0.87 |
| `plan-fleet-solo` | 2/2 | 10s, 10s | $0.26, $0.26 |
| `plan-in-work` | 2/2 | 12s, 12s | $0.28, $0.28 |
| `plan-quotes` | 2/2 | 49s, 55s | $0.90, $0.88 |
| `plan-refine` | 2/2 | 1m 41s, 1m 16s | $1.07, $1.06 |
| `plan-reopen` | 2/2 | 49s, 49s | $0.89, $0.91 |
| `session-loop` | 1/1 | 5m 24s | $5.02 |
| `ship-cancel` | 2/2 | 23s, 26s | $0.40, $0.42 |
| `ship-conflict` | 2/2 | 1m 02s, 1m 01s | $1.19, $1.19 |
| `ship-headless` | 2/2 | 24s, 18s | $0.38, $0.37 |
| `ship-staged` | 2/2 | 24s, 29s | $0.39, $0.40 |
| `team-build-branch` | 1/1 | 3m 43s | $4.28 |
| `team-check-reject` | 2/2 | 1m 46s, 1m 39s | $1.34, $1.28 |
| `team-finished` | 2/2 | 55s, 55s | $1.32, $1.31 |
| `team-fix-after-ship` | 2/2 | 2m 29s, 1m 48s | $2.06, $2.11 |
| `team-plan-fleet` | 2/2 | 10s, 11s | $0.26, $0.26 |
| `team-plan-in-work` | 2/2 | 13s, 12s | $0.28, $0.28 |
| `team-plan-stalled` | 2/2 | 45s, 43s | $0.86, $0.85 |
| `team-session-loop` | 1/1 | 5m 05s | $4.89 |
| `team-shipped` | 2/2 | 1m 46s, 1m 52s | $3.10, $3.08 |
| `tutorial-fix` | 2/2 | 1m 39s, 1m 37s | $1.86, $1.83 |
| `tutorial-fleet` | 1/1 | 7m 53s | $5.81 |
| `tutorial-look` | 2/2 | 1m 38s, 1m 40s | $2.20, $2.20 |
| `tutorial-loop` | 1/1 | 6m 11s | $6.04 |
| `tutorial-spec` | 1/1 | 5m 10s | $6.51 |

### Observations

Seen when reading the output of the `/ase-check` and `/ase-ship` cases. They did
not fail a test and were not fixed:

- **Literal placeholder:** in both `check-bug` runs, the hint of `/ase-check` says
  `/ase-fix <finding>` instead of naming the finding (known).
- **Improvised hint:** in run 2 of `ship-conflict`, `/ase-ship` recommended adding
  missing tests with `/ase-fix <what>` before the `git push`, instead of giving its
  fixed hint. The advice fits, as this test project lacks these tests.
