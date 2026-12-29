# Sonnet or Opus for the Slim Agents?

2026-12-29, `claude-sonnet-5-6` against `claude-opus-5-6`, slim agents of ASE `my-ase` (`5174e109`).

## Answer

-   **Small and medium plans: Sonnet.** It costs about half of Opus (43% to 58%), passed every hidden test, and its work
    was rarely returned by the checker.

-   **Large plans: a trade-off.** Sonnet is mostly cheaper there, too (49% to 105% of the price of Opus), and still passed all
    hidden tests, except for one plan. But reviewers who did not know the models preferred the code of Opus in 12 of
    16 verdicts.

-   **One plan was too hard for Sonnet:** `db6-constraints`, an index which must never change a result. All six attempts
    were returned more often than the default limit of 2 allows. Opus needed at most one return.

-   **Cheapest for a large project: Sonnet implements, Opus checks.** `minidb` costs about $9.50 this way, instead of $17.50
    with Opus. The price is weaker code: reviewers preferred pure Opus in 8 of 8 verdicts.

-   **Can the plan alone decide? Partly.** The `Effort:` size finds the plans which are safe for Sonnet. For larger ones, one question
    helps: *must something give the same result as without it?* My more detailed predictions were mostly wrong
    (see [Choosing by the Plan](#choosing-by-the-plan)).

| Your plan | Implementer | Checker | Why |
|---|---|---|---|
| `Effort:` XS, S, or M | Sonnet | Sonnet | half the price, 2 returns in 18 runs (XS was not tested) |
| L or XL, code with a short life | Sonnet | Opus | cheapest, but more defects at the edges |
| L or XL, code to build on | Opus | Opus | better structure, tests, and speed with much data |
| contains "the same result with and without ..." (index, cache, optimization) | Opus | Opus | Sonnet was returned 2 to 5 times |

## What Was Run

-   **66 recorded runs** on this day: the seven existing agent cases, single tasks of `minidb` from the same starting code,
    and three new cases (`logstats`, `agenda`, `jobqueue`). The Opus and Sonnet runs of December 26 and 28 are included below.

-   **Retry limit 5** instead of the default 2, to see how many returns a plan needs. Where 2 would have stopped is stated.

-   **Costs** are the list prices which Claude Code reports. A token of Sonnet costs exactly half of one of Opus in each category, so
    a ratio above 50% means that Sonnet used more tokens, mostly for returned work.

-   **"Return"** means that the checker (`slim-qualifier`) rejected the work, and the implementer had to improve it.

## Price

### Small Cases, 3 Runs per Model

All 36 runs passed.

| Case | Sonnet | Opus | Ratio |
|---|---|---|---|
| `wordcount` | $0.29 | $0.58 | 50% |
| `fibonacci` | $0.25 | $0.45 | 56% |
| `expenses` | $0.50 | $1.02 | 49% |
| `defect` (a planted defect, so 1 return is expected) | $0.61 | $1.06 | 58% |
| `impossible` (has to stop with a question) | $0.10 | $0.18 | 56% |
| `spec` | $0.46 | $0.88 | 53% |
| Handoff (`/ase-plan`, `/ase-fleet --review`), 1 run each | $2.13 | $4.13 | 52% |

### New Cases, 2 Runs per Model

All runs passed all hidden tests.

| Case | Sonnet | Returns | Opus | Returns | Ratio | Sonnet, checked by Opus | Opus, checked by Sonnet (1 run) |
|---|---|---|---|---|---|---|---|
| `logstats` | $2.00 | 3, 1 | $1.91 | 0, 0 | 105% | $1.62 | $3.02 |
| `agenda` | $1.61 | 1, 1 | $2.72 | 1, 0 | 59% | $1.37 | $2.51 |
| `jobqueue` | $2.00 | 2, 1 | $2.46 | 0, 0 | 82% | $1.46 | $2.03 |

### The Tasks of `minidb`

Mean price per task, over all full runs and single tasks. The numbers in brackets are the returns of each run.

| Task | Effort | Sonnet | Opus | Ratio |
|---|---|---|---|---|
| `db1-expressions` | L | $1.14 (0, 1, 2, 1) | $1.43 (0, 0) | 80% |
| `db2-tables` | L | $1.12 (2, 0, 1, 1, 0, 0) | $1.81 (1, 0, 0, 0) | 62% |
| `db3-filter` | M | $0.79 (0, 0, 0, 0) | $1.84 (0, 0) | 43% |
| `db4-joins` | M | $1.40 (0, 0, 0, 1) | $2.70 (0, 0) | 52% |
| `db5-grouping` | M | $1.48 (1, 0, 0, 0) | $3.43 (0, 0) | 43% |
| `db6-constraints` | L | **$5.02** (4, 4, 4), and three times given up (2, 2, 5) | $3.76 (0, 0, 1, 0) | **134%** |
| `db7-transactions` | L | $1.59 (1, 0, 0, 1) | $2.58 (0, 0, 0, 0) | 62% |

For `db6`, the mean of Sonnet covers the four runs with a limit of 5. The two runs which gave up after 2 returns had the default limit.

### The Full `minidb`

| Fleet | Price | Agent time | Returns | Finished without help |
|---|---|---|---|---|
| Opus | $18.33, $16.58 | 52, 51 min | 1, 0 | 2 of 2 |
| Sonnet, limit 5 | $13.22, $12.28 | 55, 50 min | 8, 7 | 2 of 2 |
| Sonnet, limit 2 | $9.52, $8.17 until it stopped at `db6` | | 5, 3 | 0 of 2 |
| Sonnet, checked by Opus | $9.66, $9.60, $9.09 | 35, 30, 29 min | 0, 0, 0 | 2 of 3 |

-   **The mixed fleet which needed help** stopped for a reason other than its logic: Sonnet had committed Python cache files
    (`__pycache__`), and Git refused the merge. I removed them and ran the last task separately. The same happened in one `logstats` run, where
    the files were merged. It never happened with Opus as implementer, and the Opus checker missed it both times.
    **An entry in `.gitignore` prevents it.**

-   **Sonnet is not faster.** Returned work uses up its advantage.

### Where the Default Limit of 2 Returns Would Have Stopped Sonnet

-   In all six attempts at `db6-constraints`, after about $3.

-   In one of two `logstats` runs.

-   Nowhere else, and never with Opus as implementer.

## Quality

### Blind Reviews

Reviewers got pairs of finished projects without knowing who wrote them, and had to run each claimed defect. In the first two columns,
each pair was reviewed twice: by Opus, and by Sonnet with the order swapped. **Both agreed in all 8 pairs.**

| Case | Prefers Sonnet | Prefers Opus | Mixed fleet against Opus |
|---|---|---|---|
| `logstats` | **4** (slight) | 0 | Opus 2 of 2 (1 clear) |
| `agenda` | 0 | **4** (1 clear) | Opus 2 of 2 (2 clear) |
| `jobqueue` | 0 | **4** (1 clear) | Opus 2 of 2 (1 clear) |
| `minidb` and `db6` | 0 | **4** (4 clear) | Opus 2 of 2 (1 clear) |

No reviewer found a defect of high severity in any version. The reviews are in
[`reviews/2026-12-29-sonnet-vs-opus/`](reviews/2026-12-29-sonnet-vs-opus/).

### Where Opus Is Better

-   **Speed with much data, which no plan point demanded in detail.** I measured this on 20,000 resp. 2,000 rows:

    | | Code by Opus | Code by Sonnet |
    |---|---|---|
    | 300 deletes take more than 2 s | 0 of 6 versions | 4 of 10 versions |
    | A constant subquery runs again for each row (over 1 s) | 0 of 2 databases | 4 of 7 databases |

    Opus needs about 0.01 s or less in each case. The hidden tests do not notice the difference.

-   **Own tests.** Opus writes more of them in most cases: `minidb` 140 and 143 against 106 to 116, `expenses` 30 to 31 against 16 to 26,
    `jobqueue` 34 and 46 against 19 and 22. In `logstats`, both are equal.

-   **Structure of large code.** The longest function of `minidb` has 52 and 71 lines with Opus, and 138 to 152 with Sonnet
    (79 to 113 in the mixed fleet). In small programs, there is no such difference.

### Where There Is No Difference

-   **Hidden tests:** each finished run of both models passed all of them.

-   **Crash safety**, against my expectation. In `jobqueue`, all versions passed all 13 crash checks. For `db7-transactions` on the same starting code,
    Sonnet passed 12 and 12 of 13, and Opus 11 and 12. For full databases, the results vary more between runs than between
    models: Opus 7 and 12, Sonnet 6 to 10, mixed 8 to 9.

### Where Sonnet Is Better: as a Strict Checker

I ran three defects from the reviews on all versions. The table shows how many versions have the defect.

| Implementer, checker | Empty file accepted as gzip data | Claim kept although the output failed | Busy time offered as free |
|---|---|---|---|
| Sonnet, Sonnet | 0 of 2 | 0 of 2 | 0 of 2 |
| Opus, Opus | 2 of 2 | 2 of 2 | 0 of 2 |
| Sonnet, Opus | 2 of 2 | 2 of 2 | 2 of 2 |
| Opus, Sonnet | 0 of 1 | 1 of 1 | 0 of 1 |

-   **Few returns do not prove good code.** The mixed fleet is cheap partly because the Opus checker lets more pass.

-   **It is no guarantee:** in the last run of `jobqueue`, the Sonnet checker missed the defect it had found twice before.

-   **Opus with a Sonnet checker** did not save money: $3.78 against $3.76 for `db6`, and $7.56 against $7.09 for the three new cases together.
    It can be the most thorough combination, but five runs without a blind review do not prove that.

## Choosing by the Plan

### What Works

1.  **The `Effort:` size.** A separate agent estimated it from the plans alone.

    | Size | Plans | Returns with Sonnet | Price ratio |
    |---|---|---|---|
    | S, M | `fibonacci`, `wordcount`, `db3`, `db4`, `db5` | 2 in 18 runs | 43% to 56% |
    | L, XL | `expenses`, `db1`, `db2`, `db6`, `db7`, `logstats`, `agenda`, `jobqueue` | 0 to 5 per run | 49% to 134% |

    It is a filter in one direction: S and M are safe, but L is not always a problem. `expenses` is L and had no return.

2.  **One question for L and XL: must something give the same result with and without it?** Such a point (index, cache, fast path) depends on all
    other rules of the program at once. This is what failed in `db6`: nearly each return named another rare expression
    where the index changed a result or was not used.

### What Does Not Work

-   **Counting points, or looking for crash safety, several processes, or stored formats.** `db7` and `jobqueue` are full of
    these, and Sonnet needed 0 to 2 returns.

-   **Predicting the price of large plans.** Before the runs of the new cases, a separate agent and I each wrote down
    [predictions](PREDICTIONS-SONNET-VS-OPUS.md):

    | Case | My ratio | Agent's ratio | Actual | Predicted choice | Cheaper | Better code |
    |---|---|---|---|---|---|---|
    | `logstats` | 50% to 65% | 60% to 100% | 105% | Sonnet | about equal | Sonnet |
    | `agenda` | 70% to 110% | 80% to 140% | 59% | Opus | Sonnet | Opus |
    | `jobqueue` | 90% or more | 80% to 140% | 82% | Opus | Sonnet | Opus |

    Only one of six price ranges was right. The predicted choice matches the better code in all three cases, but not the price. I also expected
    more failed crash checks with Sonnet in `jobqueue`, which was wrong.

### The Setting in ASE

The agents can choose the model by the `Effort:` size, in `.ase/fleet.yaml`:

```yaml
slim-implementer:
    model:    XS=sonnet,S=sonnet,M=sonnet,*=opus
slim-qualifier:
    model:    XS=sonnet,S=sonnet,M=sonnet,*=opus
```

-   **Each plan needs an `Effort:` size** (`/ase-task-estimate`). Without one, it goes to Opus, which is the safe side.

-   **Not tested here:** the option is described in `ase man ase-agent-adhoc`, but my runs set one fixed model per agent.

-   **Keep the limit of 2 returns with Sonnet.** A plan which reaches it is a case for Opus: further returns cost $1.70 to $2.80 more in `db6`,
    and one of the four longer attempts failed anyway.

## Limits of the Data

-   **Few runs:** 2 to 6 per task and model. Prices of the same task vary by up to a factor of 2.

-   **The rule was derived from the same runs it explains.** The sizes were estimated from the plans alone, but I drew the line between M and L
    after seeing the results. The question about "the same result" rests on a single plan.

-   **Only new, small Python projects** with very precise plans. An old, large code base or a vague plan can give another picture.

-   **The review of the mixed fleet** had one reviewer per pair, an Opus model, and no second one with the order swapped.

-   **One Opus run of `db7-transactions` was lost** at the memory limit of 4 GB and repeated. It is not in the tables.

-   **Costs of this comparison:** about $170, of which $141 are the recorded runs, $25 the subagents (computed from their tokens), and about $4 the
    handoff test and the lost run. My own session is not included.

## Reproduce

```sh
node agent/ase-agent-test.mts --agents slim --case agenda-fleet --model claude-sonnet-5-6 \
    --model-of slim-qualifier=claude-opus-5-6 --params slim-qualifier:retries=5
python3 agent/compare-code.py <project>...
python3 agent/cases/minidb-fleet/scale.py <project>
```

All runs with price, time, and returns are listed in [`runs.tsv`](reviews/2026-12-29-sonnet-vs-opus/runs.tsv).
