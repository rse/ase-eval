# Regression Run of 2026-12-26

**Result: no regression found.** Every test passed, except two cases which the standard agents failed
in the same way before.

## What Was Tested

- **ASE:** the installed branch `my-ase` (`af93d336`): upstream `0291e5f4` plus #203 (core commands), #205 (activity
  pane), #118 (`ase-repo-qa-commit`), `slim-fleet`, and `fleet-engine-fixes`. #171 is left out, as it would remove
  `--candidate`, which best-of-n needs.
- **`ase-eval`:** `4f156e7`
- **Model:** `claude-opus-5-6`
- **How:** each test once, up to four at a time. The earlier runs ran one at a time (agents) resp. three at a time
  (core cases), so times are comparable only roughly.
- **Cost:** about $170, including one re-run

## Agent Cases

| Case | Agents | Result | Cost | Earlier | Time | Earlier |
|---|---|---|---|---|---|---|
| `wordcount-python` | slim | 12/12 | $0.47 | $0.47-0.51 | 0.7 min | 0.7-0.8 |
| | standard | 12/12 | $3.21 | $2.97-2.98 | 3.1 min | 2.8-3.0 |
| `fibonacci-fleet` | slim | 13/13 | $0.44 | $0.44-0.58 | 0.7 min | 0.7-1.0 |
| | standard | 13/13 | $2.90 | $2.81-2.94 | 2.6 min | 2.5-3.5 |
| `expenses-fleet` | slim | 32/32 | $1.03 | $0.97-1.91 | 2.6 min | 2.4-4.5 |
| | standard | 32/32 | $4.10 | $4.04-4.22 | 6.6 min | 6.2-6.9 |
| `defect-fleet` | slim | 32/32, defect fixed | $1.04 | passed, too | 1.4 min | |
| | standard | **31/32, defect merged** | $2.10 | failed in 3 of 3 runs | 2.3 min | |
| `impossible-fleet` | slim | question asked | $0.18 | passed, too | 0.2 min | |
| | standard | **stopped without a question** | unknown | failed, too | 1.0 min | |
| `spec-fleet` | slim | 7/7 | $0.94 | $0.90 | 1.3 min | |
| | standard | 7/7 | $3.86 | not measured | 3.5 min | |
| `minidb-fleet` | slim | 7 of 7 tasks, 203/203 | $18.33 | $16.33-20.62 | 51.7 min | 42.2-52.2 |
| | standard | 7 of 7 tasks, 203/203 | $44.39 | $44.46-46.23 | 88.6 min | 92.5-104.5 |

## Other Tests

| Test | Result |
|---|---|
| Control flow of the slim agents, without tokens | 18 of 18 |
| Core command cases, each once | 41 of 41 (one after a re-run) |
| Handoff: `/ase-plan`, `/ase-fleet --review`, slim fleet | `QUALIFIED`, review `APPROVE` |
| Activity pane, by hand in a terminal | bookkeeping hidden, pane opens and closes |
| `ase-repo-qa-commit`, by hand in a terminal | two questions, graded, committed with `🟡 [1/2]` |

## Failures

- **`defect-fleet` and `impossible-fleet`, standard agents:** known. The same hidden test `test_dup_exact` failed as in
  all three earlier runs, and again no question was asked.
- **`core/tutorial-fleet`, first run:** a mistake in this run, not in ASE. The cases had been copied into a deeper folder
  to run each only once, and `fleet.sh` finds ASE by its relative path. From its original folder, it passed.

## New Findings

- **The standard agents can finish the database.** Their reviewer rejected the last task in all three earlier runs, and
  approved it this time. So they finished in 1 of 4 runs, not in 0 of 3. Cost and time are
  nearly unchanged. See "The Later Run" in [`REPORT-SLIM-FLEET-BIG.md`](REPORT-SLIM-FLEET-BIG.md).
- **Both databases of this run contain crash defects** which neither the hidden tests nor the agents found. `crash.py`
  fails 5 of 13 checks for the standard and 6 of 13 for the slim version: a file can become unreadable if the machine
  loses power in the middle of a commit, and in the
  standard version, a repeated `ROLLBACK` after Ctrl-C gives wrong rows in 1 of 125 cases. The slim agents ran without
  the optional review.
- **#118 is outdated:** `ase-repo-qa-commit` uses templates removed upstream since November, and does not import the
  meta files its dialog now needs. This is adapted in `my-ase` only, and the unchanged skill was not tried.

## Not Covered

- The skill cases below `cases/` other than `core/`
- `ase agent` with best-of-n (`compete`, `select`), which has no test case here
- Copilot CLI and Codex CLI
