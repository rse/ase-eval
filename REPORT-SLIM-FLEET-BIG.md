Slim Agents on a Big Project: an SQL Database
=============================================

Date: 2026-12-26. Model of all runs: `claude-opus-5-6`, Claude Code 2.1.358.
ASE: 2.2.2 (`7bc66e75`) plus the branch `lean-fleet`. Case: `agent/cases/minidb-fleet`.

> **Names:** During the measurements, the slim agents were called *lean*, and were definition
> files in `.ase/agents/` (`lean-implementer`, `lean-prover`, `lean-integrator`). Since then
> they are part of ASE as `slim-implementer`, `slim-qualifier`, and `slim-integrator` (branch
> `slim-fleet`), with the same prompts plus one safety rule. "Built-in" means the agents
> `implementer`, `qualifier`, and `integrator` here. The raw data keeps the old names.

This continues [`REPORT-SLIM-FLEET.md`](REPORT-SLIM-FLEET.md), which used small programs.

> **Update:** Both fleets were run once more later that day, on a newer ASE. This time, the built-in agents finished,
> too. So they finished 1 of 4 runs, and the slim agents 4 of 5. The numbers below are those of the
> first series, see "The Later Run" for the new ones.

## Result

The fleet gets seven released plans which depend on each other, and has to build
`minidb` from them: an SQL database in pure Python with joins, grouping,
constraints, indexes, transactions, and crash recovery (about 2,700 lines, without
tests). Nobody helps. 203 hidden tests, most of them compared with real SQLite,
check the result.

| | Built-in agents | Slim agents |
|---|---|---|
| Database finished | **0 of 3 runs** (stopped at task 7 of 7) | **3 of 4 runs** (one failed on a bug of mine, now fixed) |
| Hidden tests of a finished run | - | 203 of 203, each time |
| Mean cost of a run | $45.23, for 6 merged tasks | **$18.08**, for 7 merged tasks |
| Mean time of a run | 97 min | **47 min** |
| Same work only (tasks 1 to 6) | $39.06, 80 min | **$15.48, 38 min** |
| Tests broken by a later task | none | none |

-   **On the same work, the slim agents cost 60% less and need 52% less time.**
-   **The built-in agents did not fail on their code.** Their last task passes all 203
    tests, too. Their reviewer rejected it for real crash defects, and the
    built-in fleet has no way back from a rejection to the implementer.
-   **The slim prover does not find everything that reviewer finds.** One slim run
    merged a defect for which a built-in run was stopped. See "The Last Task".
-   **An optional review after the proof closes most of this gap,** for about $1 per review plus the repairs.
    It is no guarantee either. See "The Review After the Proof".

## Numbers

One run at a time, alternating, auto-merge on, a stop limit of $70 (built-in) and
$45 (slim) per run, which no run reached. "Time" is the work of the fleet, without
the setup of the sandbox.

| Run | Agents | End | Tasks merged | Hidden tests | Cost | Time | Retries |
|---|---|---|---|---|---|---|---|
| 1 | built-in | db7 `DECLINED` | 6 of 7 | 182/182 | $45.01 | 92.5 min | - |
| 2 | slim | finished | 7 of 7 | 203/203 | $20.62 | 52.2 min | 3 |
| 3 | built-in | db7 `DECLINED` | 6 of 7 | 182/182 | $46.23 | 104.5 min | - |
| 4 | slim | finished | 7 of 7 | 203/203 | $17.30 | 46.0 min | 1 |
| 5 | built-in | db7 `DECLINED` | 6 of 7 | 182/182 | $44.46 | 93.5 min | - |
| 6 | slim | **db1 `DECLINED`** | 0 of 7 | not run | $1.31 | 4.0 min | 0 |
| 6b | slim, fixed | finished | 7 of 7 | 203/203 | $16.33 | 42.2 min | 0 |

The tests of a task run only once it is merged, hence 182 for the runs without
db7. The means above are those of the runs 2, 4, and 6b. Run 6 is explained in
"The Failed Slim Run".

### Cost per Task (Means)

| Task | Built-in | Slim |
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

| Step | Built-in | Slim |
|---|---|---|
| Implement | $27.62 | $10.49 |
| Check | $8.53 | $6.18 |
| Merge | $9.08 (6 merges) | $1.42 (7 merges) |
| Turns | 371 | 147 |
| Output tokens | 677k | 340k |

-   **Implement:** the plan is in the prompt, and nothing is spent on skills, option
    parsing, or status output. Fewer turns re-read the context less often.
-   **Merge:** a merge without a conflict needs no model. Only db5 costs something.
-   **Check:** the smallest saving, as the slim prover executes the claims of the
    plan, while the built-in qualifier reviews the change set.

## What the Prover Sent Back

4 of the 21 tasks in the finished slim runs were refused once, and fixed at the
first retry. Each refusal had a reproducible counterexample:

| Run | Task | Found |
|---|---|---|
| 2 | db2 | a damaged file ends in a Python traceback instead of `file is not a database` |
| 2 | db5 | `SUM` accepts texts after the values infinity and minus infinity |
| 2 | db6 | a query fails without an index, but gives a row with one |
| 4 | db3 | `ORDER BY -1` is silently ignored instead of refused |

No hidden test covers these cases in particular. They are violations of the plans, but
rare ones. A retry with its second proof costs about $1 to $2, and explains most of the
difference between the slim runs. The finished runs asked the user nothing.

## The Last Task

All three built-in runs ended with a rejection of db7. The versions were restored from the
change sets attached to the tasks, and checked afterwards:

-   **They pass all 203 hidden tests.** So the built-in agents had a complete database
    in every run, but it was not merged.
-   **The rejections are justified.** `agent/cases/minidb-fleet/crash.py`, written
    after the runs, reproduces the most severe finding of each review.

The same script on all versions, where a cell gives the failed kinds of checks:

| Defect | Built-in 1, 3, 5 | Slim 2, 4, 6b | Slim pilot |
|---|---|---|---|
| Crash at the first commit to a file of the earlier version (blocks left as zeros) | 3, 3, 3 of 5 | 0, 0, **3** of 5 | 1 of 5 |
| The same at a later commit | 0, 1, 1 of 5 | 0, 0, 0 of 5 | 0 of 5 |
| Repeated write after a full disk | 0, 1, 0 of 2 | 0, 0, 0 of 2 | 0 of 2 |
| Repeated `ROLLBACK` after Ctrl-C | 0, 1, 1 of 1 | 1, 0, 0 of 1 | 0 of 1 |
| **Named by the check of the fleet** | the most severe one, each time | **none** | none |

-   **Slim run 6b merged the defect for which built-in run 1 was stopped:** a crash
    in the middle of the first commit can make a file of the earlier version unreadable.
    The prover checked cut-off files, as the plan says, but not zeroed blocks.
-   **The comparison favors the slim agents less than it looks:** the script looks for
    what the built-in reviewers had found. Defects only the slim versions have are
    not in it.
-   **Both checks answer different questions.** The prover asks "is the plan fulfilled?",
    the reviewer asks "is this good code?". The reviewer also approved tasks
    while it noted real, less severe defects (for example rows
    evaluated which `OFFSET` skips, run 5, db5), and these were merged.

A user of the built-in fleet would reopen db7 with the findings, and probably get a
finished database for a few dollars more. This was not measured, as the rule was
not to help. The numbers therefore say "unattended", not "impossible".

## The Later Run

One more run of each fleet, as part of the [regression run](REPORT-REGRESSION-2026-12-26.md), with the installed ASE
`af93d336`, the same model, and without the review. Both ran at the same time, next to other tests, so the times are
less exact.

| | Built-in | Slim |
|---|---|---|
| End | **finished** | finished |
| Tasks merged | 7 of 7 | 7 of 7 |
| Hidden tests | 203/203 | 203/203 |
| Cost | $44.39 | **$18.33** |
| Time | 88.6 min | **51.7 min** |
| Same work only (tasks 1 to 6) | $36.71, 70.6 min | **$15.52, 43.0 min** |
| Retries | - | 1 (db2) |
| Failed checks of `crash.py` | 5 of 13 | 6 of 13 |

-   **The built-in agents can finish.** Their reviewer approved db7 this time, so whether they
    finish depends on that one verdict.
-   **The approval was no proof of quality.** The approved version has the kind of defect for which the earlier ones were
    rejected: a crash in the middle of a commit can make the file unreadable. So the built-in reviewer is no guarantee either.
-   **The slim agents merged this kind of defect again,** as in run 6b.
-   **The saving is confirmed:** 59% of the cost and 42% of the time for the entire database.

Over both series, a run costs $45.02 and 95 min with the built-in agents (4 runs), and $18.15 and 48 min
with the slim ones (4 finished runs).

## The Review After the Proof

Added after the runs above, because of the defect in run 6b. With the parameter `review` of
`slim-qualifier`, or the tag `fleet-review` of a task, a proven task is reviewed in one more session for
severe defects its plan does not mention. A severe one sends the task back. The following runs were
partly done three at a time, so their times are less exact.

### Does It Help? The Last Task, Built Anew With a Review (One Run)

`./run_agent_review_test.sh <run 6b> fleet` starts from the state before db7:

| Step | Result | Time | Cost |
|---|---|---|---|
| Implement, prove | proven | 8.7 min | $2.73 |
| Review 1 | **5 severe defects**, among them the kind of crash merged in run 6b | 8.5 min | $1.15 |
| Repair, prove | proven | 10.4 min | $2.56 |
| Review 2 | **1 severe defect**: a commit is erased by another connection after a recovery | 6.8 min | $1.24 |
| Repair, prove | proven | 4.4 min | $1.32 |
| Review 3 | approved, 5 minor findings | 7.8 min | $1.15 |

-   **The result is the best version of all runs:** 203 of 203 hidden tests, and all 13 checks of `crash.py`
    pass, as in run 4. In further checks, no interruption of
    an `INSERT`, a `CREATE TABLE`, or a `ROLLBACK` damaged it, while the merged versions of the runs 4 and 6b fail there.
-   **It is not cheap:** $10.15 and 47 minutes, against $2.61 for this task without a review. Both retries were
    used up, so one more severe finding would have ended in a question to the user.

### How Reliable Is It? 12 Reviews of Finished Versions

The versions of db7 merged in the runs 6b and 4 were reviewed three times each. Then the prompt was
improved once (list each step which changes lasting data, and examine what a failure right there
leaves behind), without naming the defect, and all was repeated:

| | Run 6b, first prompt | Run 6b, final prompt | Run 4, first prompt | Run 4, final prompt |
|---|---|---|---|---|
| Rejected | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| **Known crash defect found** | **0 of 3** | **1 of 3** | (not in it) | (not in it) |
| Mean cost | $1.12 | $1.08 | $1.05 | $1.48 |
| Mean time | 6.5 min | 4.9 min | 7.8 min | 9.9 min |

-   **Every review found severe defects the proof and all 203 tests had missed,** but not always the same ones.
    A single review is no guarantee.
-   **Three kinds were reproduced by independent scripts:** Ctrl-C right after a commit makes the database
    unopenable (both versions), a repeated `ROLLBACK` after Ctrl-C lets later inserts replace committed rows (run 4), and
    closing overwrites a foreign file through a planted link (run 6b). The version before has neither the first nor the last.
    The other findings were not checked one by one.
-   **Run 4 was meant to show false alarms, but its defects are real.** So these runs do not tell how often a
    good version is rejected. The review approved the two small tasks it was tried on (the first step of the
    walkthrough, and an option `--shout`).
-   **Some ratings are too strict,** e.g. "severe" for a new database in a directory without read permission.
-   The final prompt was written knowing what the first one had missed, so its 1 of 3 is no unbiased number.

Cost of all runs of this section and of the walkthrough: $39.01.

## The Failed Slim Run

In run 6, the prover confirmed every claim of db1, but wrote `POINT CON Precedence:
PASS` instead of `POINT Precedence: PASS`. The hook, which refuses a proof without
evidence for every claim, did not recognize the titles, and asked the user. That is
exactly the kind of question the slim fleet must not ask.

-   **Fixed** in the commit "Slim Prover: Accept Points Reported with Their Kind". The
    fake agent tool now reports the points this way: the old code fails the
    test, the new one passes.
-   **Repeated** as run 6b. The runs 2 and 4 remain valid, as the fix only accepts more.
-   **What remains:** a proof in an unusable form still leads to a question. One automatic
    repetition of the proof would be better, and is not implemented.

## Test and Pilots

-   **The tests were verified first** (`verify.sh`): a reference on top of SQLite passes,
    the empty project fails, and each of 17 planted defects is found.
-   **Two slim pilots** ($4.24 and $16.26) found mistakes in the test, not in the agents: predecessors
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
    $1.22 per review it is affordable. It exists by now, see "The Review After the Proof".
3.  **Two gaps of the engine are closed on the branch `fleet-engine-fixes`,** as they affect any agent: change
    sets of projects which ignore `.ase/`, and failures of the engine itself, on
    which the hook `settle` now decides, too.
4.  The other proposals of the first report are unchanged.

## Limits

-   **Four full runs per fleet, one project, one model.** The direction is clear, as the
    most expensive slim run costs less than half of the cheapest built-in one. The
    exact percentages are not.
-   **Given plans.** All runs start from the same, very precise plans (147 points).
    With vague plans, both fleets have to guess.
-   **A new project,** not a change in a large existing code base.
-   **The combination of two merged tasks is not proven again.** The conflict of db4 and
    db5 is resolved, and only the later tasks and the hidden tests check the result.
-   **The slim agents were developed by the author of this test,** and one of their bugs was fixed
    during the series.

## Repeat It

```sh
./agent/cases/minidb-fleet/verify.sh                                                            # no tokens
./run_agent_fake_test.sh                                                                        # no tokens
node agent/ase-agent-test.mts --case minidb-fleet --agents builtin --timeout 60m --max-cost-usd 70
node agent/ase-agent-test.mts --case minidb-fleet --agents slim    --timeout 60m --max-cost-usd 45
python3 agent/cases/minidb-fleet/crash.py <project after db7> <project before db7>
```

The raw data is in `results/agent-2026-12-25T*-minidb-fleet/`, with the labels `big-pilot`,
`big-pilot2`, `big-main`, and `big-repeat` in `result.json`. The directory is
not part of the repository.

Cost of all runs of this case, with the pilots and the repeated run: $211.76. The recorded
examples in the first README of the slim agents cost another $6.13.
