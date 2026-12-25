Lean Agents on a Big Project: an SQL Database
=============================================

Date: 2026-12-26. Model of all runs: `claude-opus-5-6`, Claude Code 2.1.358.
ASE: 2.2.2 (`7bc66e75`) plus the branch `lean-fleet`. Case: `agent/cases/minidb-fleet`.

This continues [`REPORT-LEAN-FLEET.md`](REPORT-LEAN-FLEET.md), which used small programs.

## Result

The fleet gets seven released plans which depend on each other, and has to build
`minidb` from them: an SQL database in pure Python with joins, grouping,
constraints, indexes, transactions, and crash recovery (about 2,700 lines, without
tests). Nobody helps. 203 hidden tests, most of them compared with real SQLite,
check the result.

| | Built-in agents | Lean agents |
|---|---|---|
| Database finished | **0 of 3 runs** (stopped at task 7 of 7) | **3 of 4 runs** (one failed on a bug of mine, now fixed) |
| Hidden tests of a finished run | - | 203 of 203, each time |
| Mean cost of a run | $45.23, for 6 merged tasks | **$18.08**, for 7 merged tasks |
| Mean time of a run | 97 min | **47 min** |
| Same work only (tasks 1 to 6) | $39.06, 80 min | **$15.48, 38 min** |
| Tests broken by a later task | none | none |

-   **On the same work, the lean agents cost 60% less and need 52% less time.**
-   **The built-in agents did not fail on their code.** Their last task passes all 203
    tests, too. Their reviewer rejected it for real crash defects, and the
    built-in fleet has no way back from a rejection to the implementer.
-   **The lean prover does not find everything that reviewer finds.** One lean run
    merged a defect for which a built-in run was stopped. See "The Last Task".

## Numbers

One run at a time, alternating, auto-merge on, a stop limit of $70 (built-in) and
$45 (lean) per run, which no run reached. "Time" is the work of the fleet, without
the setup of the sandbox.

| Run | Agents | End | Tasks merged | Hidden tests | Cost | Time | Retries |
|---|---|---|---|---|---|---|---|
| 1 | built-in | db7 `DECLINED` | 6 of 7 | 182/182 | $45.01 | 92.5 min | - |
| 2 | lean | finished | 7 of 7 | 203/203 | $20.62 | 52.2 min | 3 |
| 3 | built-in | db7 `DECLINED` | 6 of 7 | 182/182 | $46.23 | 104.5 min | - |
| 4 | lean | finished | 7 of 7 | 203/203 | $17.30 | 46.0 min | 1 |
| 5 | built-in | db7 `DECLINED` | 6 of 7 | 182/182 | $44.46 | 93.5 min | - |
| 6 | lean | **db1 `DECLINED`** | 0 of 7 | not run | $1.31 | 4.0 min | 0 |
| 6b | lean, fixed | finished | 7 of 7 | 203/203 | $16.33 | 42.2 min | 0 |

The tests of a task run only once it is merged, hence 182 for the runs without
db7. The means above are those of the runs 2, 4, and 6b. Run 6 is explained in
"The Failed Lean Run".

### Cost per Task (Means)

| Task | Built-in | Lean |
|---|---|---|
| db1 expressions, command line | $4.91 | $1.39 |
| db2 tables, storage | $5.15 | $1.84 |
| db3 filter, update, sort | $5.82 | $2.13 |
| db4 joins, subqueries | $6.74 | $2.47 |
| db5 grouping, set operations | $8.10 | $3.83 |
| db6 constraints, indexes | $8.36 | $3.82 |
| db7 transactions, recovery | $6.17 (rejected) | $2.61 |

db5 includes a merge conflict with db4 in both fleets, as both tasks are done in
parallel from the same state on purpose. Both fleets resolved it in every run.

### Where the Saving Comes From (Means of a Run)

| Step | Built-in | Lean |
|---|---|---|
| Implement | $27.62 | $10.49 |
| Check | $8.53 | $6.18 |
| Merge | $9.08 (6 merges) | $1.42 (7 merges) |
| Turns | 371 | 147 |
| Output tokens | 677k | 340k |

-   **Implement:** the plan is in the prompt, and nothing is spent on skills, option
    parsing, or status output. Fewer turns re-read the context less often.
-   **Merge:** a merge without a conflict needs no model. Only db5 costs something.
-   **Check:** the smallest saving, as the lean prover executes the claims of the
    plan, while the built-in qualifier reviews the change set.

## What the Prover Sent Back

4 of the 21 tasks in the finished lean runs were refused once, and fixed at the
first retry. Each refusal had a reproducible counterexample:

| Run | Task | Found |
|---|---|---|
| 2 | db2 | a damaged file ends in a Python traceback instead of `file is not a database` |
| 2 | db5 | `SUM` accepts texts after the values infinity and minus infinity |
| 2 | db6 | a query fails without an index, but gives a row with one |
| 4 | db3 | `ORDER BY -1` is silently ignored instead of refused |

No hidden test covers these cases in particular. They are violations of the plans, but
rare ones. A retry with its second proof costs about $1 to $2, and explains most of the
difference between the lean runs. The finished runs asked the user nothing.

## The Last Task

All three built-in runs ended with a rejection of db7. The versions were restored from the
change sets attached to the tasks, and checked afterwards:

-   **They pass all 203 hidden tests.** So the built-in agents had a complete database
    in every run, but it was not merged.
-   **The rejections are justified.** `agent/cases/minidb-fleet/crash.py`, written
    after the runs, reproduces the most severe finding of each review.

The same script on all versions, where a cell gives the failed kinds of checks:

| Defect | Built-in 1, 3, 5 | Lean 2, 4, 6b | Lean pilot |
|---|---|---|---|
| Crash at the first commit to a file of the earlier version (blocks left as zeros) | 3, 3, 3 of 5 | 0, 0, **3** of 5 | 1 of 5 |
| The same at a later commit | 0, 1, 1 of 5 | 0, 0, 0 of 5 | 0 of 5 |
| Repeated write after a full disk | 0, 1, 0 of 2 | 0, 0, 0 of 2 | 0 of 2 |
| Repeated `ROLLBACK` after Ctrl-C | 0, 1, 1 of 1 | 1, 0, 0 of 1 | 0 of 1 |
| **Named by the check of the fleet** | the most severe one, each time | **none** | none |

-   **Lean run 6b merged the defect for which built-in run 1 was stopped:** a crash
    in the middle of the first commit can make a file of the earlier version unreadable.
    The prover checked cut-off files, as the plan says, but not zeroed blocks.
-   **The comparison favors the lean agents less than it looks:** the script looks for
    what the built-in reviewers had found. Defects only the lean versions have are
    not in it.
-   **Both checks answer different questions.** The prover asks "is the plan fulfilled?",
    the reviewer asks "is this good code?". The reviewer also approved tasks
    while it noted real, less severe defects (for example rows
    evaluated which `OFFSET` skips, run 5, db5), and these were merged.

A user of the built-in fleet would reopen db7 with the findings, and probably get a
finished database for a few dollars more. This was not measured, as the rule was
not to help. The numbers therefore say "unattended", not "impossible".

## The Failed Lean Run

In run 6, the prover confirmed every claim of db1, but wrote `POINT CON Precedence:
PASS` instead of `POINT Precedence: PASS`. The hook, which refuses a proof without
evidence for every claim, did not recognize the titles, and asked the user. That is
exactly the kind of question the lean fleet must not ask.

-   **Fixed** in the commit "Lean Prover: Accept Points Reported with Their Kind". The
    fake agent tool now reports the points this way: the old code fails the
    test, the new one passes.
-   **Repeated** as run 6b. The runs 2 and 4 remain valid, as the fix only accepts more.
-   **What remains:** a proof in an unusable form still leads to a question. One automatic
    repetition of the proof would be better, and is not implemented.

## Test and Pilots

-   **The tests were verified first** (`verify.sh`): a reference on top of SQLite passes,
    the empty project fails, and each of 17 planted defects is found.
-   **Two lean pilots** ($4.24 and $16.26) found mistakes in the test, not in the agents: predecessors
    in a wrong notation, two unclear points in the plans, and three
    tests which demanded more than the plans. All were fixed before the counted runs.
-   In the first pilot, the prover asked the user about a harmless
    change to an existing test, which the plan did not allow literally. The plans
    now allow it. A strict plan is taken literally.

## Meaning for Upstream

1.  **The way back is worth more than the savings.** A `DECLINED` task with a good
    review is a repair order. Letting the built-in qualifier send it back would
    probably have finished these runs.
2.  **The prover and the reviewer complement each other.** For risky tasks (storage,
    security), a review after the proof would have found the defect of run 6b. At
    $1.22 per review it is affordable. A parameter for it is a possible next step.
3.  **Two gaps of the engine are closed on this branch,** as they affect any agent: change
    sets of projects which ignore `.ase/`, and failures of the engine itself, on
    which the hook `settle` now decides, too.
4.  The other proposals of the first report are unchanged.

## Limits

-   **Three full runs per fleet, one project, one model.** The direction is clear, as the
    most expensive lean run costs less than half of the cheapest built-in one. The
    exact percentages are not.
-   **Given plans.** All runs start from the same, very precise plans (147 points).
    With vague plans, both fleets have to guess.
-   **A new project,** not a change in a large existing code base.
-   **The combination of two merged tasks is not proven again.** The conflict of db4 and
    db5 is resolved, and only the later tasks and the hidden tests check the result.
-   **The lean agents were developed by the author of this test,** and one of their bugs was fixed
    during the series.

## Repeat It

```sh
./agent/cases/minidb-fleet/verify.sh                                                            # no tokens
./run_agent_fake_test.sh                                                                        # no tokens
node agent/ase-agent-test.mts --case minidb-fleet --agents builtin --timeout 60m --max-cost-usd 70
node agent/ase-agent-test.mts --case minidb-fleet --agents lean    --timeout 60m --max-cost-usd 45
python3 agent/cases/minidb-fleet/crash.py <project after db7> <project before db7>
```

The raw data is in `results/agent-2026-12-25T*-minidb-fleet/`, with the labels `big-pilot`,
`big-pilot2`, `big-main`, and `big-repeat` in `result.json`. The directory is
not part of the repository.

Cost of all runs of this case, with the pilots and the repeated run: $211.76. The recorded
examples in the README of the lean agents (`.ase/agents/lean/README.md`) cost another $6.13.
