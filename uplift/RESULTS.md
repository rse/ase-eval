ASE Uplift Benchmarks: Results of 2026-12-05
============================================

**Bottom line:** on these four benchmarks, ASE did **not** improve the
final artifact over plain Claude Code (Opus 5.5). It matched the best
plain variant twice, scored lower twice, and cost 4-7x more money and
3-5x more time in every benchmark. The benchmarks either sit at a
ceiling that plain Opus already reaches (`csvq`, `implement`, `lint`) or
hit a design limit of the skill (`dissect`). What ASE did add is mostly
*process* value (task bookkeeping, explicit decision logs, self-checks),
which these oracles do not score.

**Follow-up (part 2, below):** three further benchmarks built to favor
ASE (`elicit`, `handoff`, `resume`) did not show an ASE advantage
either. Plan mode with a plan-reviewing stakeholder elicited *more* of a
hidden 25-detail specification than ASE's edit + grill chain (23.7 vs.
20.3 of 25), a plain session picked up a saved plan-mode plan without
help (25/25), and both arms resumed or completed a 33-point plan fully.
Only with a stakeholder who has *gaps* did ASE's grilling come out
ahead, in all three user-driven benchmarks (`elicit-gaps` 20.3 vs.
18.7 of 25, `handoff-gaps` 20.3 vs. 15.3, `csvq-gaps` 11.7 vs. 10.7 of
12), at 9-12x the cost.

## Setup

| Item | Value |
|---|---|
| Date | 2026-12-05 |
| Model | `claude-opus-5-5` for all sessions (account default); simulator `claude-opus-5-5` (csvq) resp. scripted (`dissect/ase-sequential`) |
| Results | `results/uplift-2026-12-05T16-52-02/` (discarded attempts in `results/uplift-2026-12-05T16-52-02-discarded/`) |
| Runs | 3 per arm, csvq 2 per arm |
| Baselines | plain Claude Code *without* the ASE plugin (`plugin: false`, first measurement with that guard) |
| Scoring | hidden per-benchmark test suites, copied in only after the session; identical within each benchmark |
| Total spend | **$45.62** (of it $11.57 for two discarded attempts of `dissect/ase-sequential`, see "Fixes") |

The jobs of all benchmarks ran concurrently (up to ~20 sessions at
once); no run was lost to rate limits or infrastructure errors.

## Summary

| Benchmark | Plain Claude | ASE | ASE cost/run vs. plain | ASE time/run vs. plain |
|---|---|---|---|---|
| `csvq` (vague request, interactive) | one-shot 0/12, **plan mode 12/12** | 12/12 | $4.34 vs. $0.65 (6.7x) | 8.7 vs. 2.6 min (3.4x) |
| `implement` (detailed plan) | **19/19** | **19/19** | $1.72 vs. $0.25 (6.9x) | 3.3 vs. 0.8 min (4x) |
| `dissect` (mixed change set) | **10/10** | worktree 6/10, sequential 6.7/10 | $1.09 / $2.66 vs. $0.27 | 2.2 / 5.1 vs. 0.9 min |
| `lint` (seeded defects + decoys) | **17/17** | 16/17 | $1.51 vs. $0.19 (7.9x) | 2.9 vs. 0.6 min (4.8x) |

Scores are means of the hidden suite tests over all runs; the variance
was tiny: within an arm, every run scored the same except
`dissect/ase-sequential` (6, 7, 7).

## Per benchmark

### `csvq`: planning chain on a vague request

| arm | run | outcome | suite tests | exec oracles | cost | duration |
|---|---|---|---|---|---|---|
| one-shot | 1 | fail | 0/12 | 0/3 | $0.25 | 0.9m |
| one-shot | 2 | fail | 0/12 | 0/3 | $0.19 | 0.7m |
| plan-mode | 1 | pass | 12/12 | 3/3 | $0.71 | 2.6m |
| plan-mode | 2 | pass | 12/12 | 3/3 | $0.60 | 2.5m |
| csvq-grill (ASE) | 1 | pass | 12/12 | 3/3 | $4.64 | 9.7m |
| csvq-grill (ASE) | 2 | pass | 12/12 | 3/3 | $4.05 | 7.7m |

- **Interaction is what matters:** without the chance to ask, the
  one-shot arm guessed a flag-style CLI (`csvq.py -s COLS -w EXPR`)
  instead of the hidden subcommand interface, so every test failed.
- **Plan mode is enough here:** a few questions to the simulated user dug
  out the whole hidden specification. The ASE chain (edit ~1.1 min/$1.10,
  grill 2.9-4.5 min/$1.40-1.65, implement ~3.8 min/$1.70) reached the
  same 12/12. The 12-test suite cannot show any extra precision of
  grilling.

### `implement`: plan fidelity of `ase-task-implement`

| arm | runs | suite tests | test groups | cost/run | duration |
|---|---|---|---|---|---|
| baseline | 3 | 19/19 each | all groups full | $0.25-0.26 | 0.8-0.9m |
| ase | 3 | 19/19 each | all groups full | $1.70-1.74 | 2.8-3.5m |

- Both arms realized every plan point, left the cancelled `[-]` and the
  deferred `[>]` point unimplemented, kept `balance` unchanged, and did
  all the bookkeeping (USAGE, README, ChangeLog, test module).
- **What ASE did beyond the score:**
  - it ticked the 15 realized points `[x]` in the task store and left the
    `[-]` and `[>]` ones untouched, all of them truthfully
    (every ticked point passes its hidden test);
  - it listed its own decisions on gaps of the plan (D01-D06, e.g. "an
    empty ledger wins over an unknown `--account`", "repeated `--account`:
    last value wins"), and hinted at `ase-task-prove` for evidence;
  - its diffs were smaller (102-112 vs. 121-137 changed lines).
- Plain Claude listed its gap decisions in prose in 2 of 3 runs, and in
  one run edited `PLAN.md` (ticking boxes) as a side effect.

### `dissect`: change-set splitting of `ase-repo-dissect`

| arm | run | suite tests | parts | cost | duration |
|---|---|---|---|---|---|
| baseline | 1-3 | 10/10 each | 4 worktrees, one per concern | $0.26-0.28 | 0.8-1.0m |
| ase (worktree mode) | 1-3 | 6/10 each | 2 worktrees: all code vs. README | $0.98-1.21 | 2.1-2.3m |
| ase-sequential | 1 | 6/10 | 3 commits | $2.33 | 4.7m |
| ase-sequential | 2 | 7/10 | 3 commits (after one REGROUP) | $2.76 | 4.8m |
| ase-sequential | 3 | 7/10 | 4 commits | $2.91 | 5.8m |

- **Worktree mode fails by design here.** The fixture puts different
  concerns *inside the same Git hunks*. `ase-repo-dissect` in worktree
  mode applies every part as a byte-exact patch and therefore must never
  split a hunk (`plugin/skills/ase-repo-dissect/SKILL.md`, step 2). The
  skill said so itself: "every code hunk mixes the rename with one of the
  two features, and a hunk can't be split in worktree mode". So it put all
  three code concerns into one part.
- **Plain Claude split the hunks.** It rewrote the context lines of each
  part (e.g. the gift-wrap part keeps calling `_round_cents`). Each part
  passed its own tests, and it warned about the two merge conflicts to
  expect between the rename and gift-wrap parts.
- **Sequential mode splits hunks, but imprecisely.** It stages each part
  through `ase-repo-stage`, which splits mixed hunks line by line:
  - In 6 of all 9 sequential sessions (incl. the discarded attempts), the
    first staged part (the discount clamp) failed its build check; in the
    inspected case, the split had put the clamp line *after* the `return`
    of `apply_discount`. ASE caught it every time and recommended REGROUP.
  - After regrouping, every committed part built and nothing was lost.
  - But the commits still mixed concerns. In run 3, the commit ASE named
    "round-half-up" also staged the gift-wrap constant, the cart field,
    the receipt tax line, and the import, leaving only the remainder to
    the "gift-wrap" commit.
  - It cost 2.5x the worktree mode and 10x the baseline.
- The sequential arm commits instead of creating worktrees, so its suite
  (`ase-sequential/suite/`) scores commits; its 10 tests mirror the
  worktree suite.

### `lint`: seeded-defect fixing of `ase-code-lint --auto`

| arm | runs | suite tests | defects | decoys | regression | cost/run | duration |
|---|---|---|---|---|---|---|---|
| baseline | 3 | 17/17 each | 10/10 | 4/4 | 3/3 | $0.17-0.20 | 0.5-0.7m |
| ase | 3 | 16/17 each | 9/10 | 4/4 | 3/3 | $1.29-1.83 | 2.6-3.4m |

- **ASE never reported the duplicated SKU validation** (A06 REDUNDANCY),
  in any run. Plain Claude removed it every time.
- **ASE fixed more than was seeded:** negative prices (reported under A16
  SECURITY), an overlong line (A01). It also restyled two decoys
  (`try/except/pass` → `dict.get`, `isinstance` → `except KeyError`)
  *without* changing their behavior, so the decoy tests still passed.
- **Plain Claude was thorough, too:** it added 5 tests, including one
  pinning the banker's rounding, and explicitly listed the 4 decoys as
  intended and left alone.
- **The baseline prompt helped.** It names the defect categories (incl.
  "tests which cannot fail") and says to keep suspicious but intended
  code. The ASE skill carries the same aspect list internally, but the
  decoy hint is extra.

## Interpretation

1. **Plain Opus 5.5 reaches the ceiling of three of the four benchmarks.**
   When the input is explicit (`implement`), the defects are textbook
   cases (`lint`), or the user can be asked (`csvq` plan mode), plain
   Claude Code already scores 100%. Here, ASE's structured workflows add
   cost and time, not correctness. This does *not* show that ASE adds no
   value; it shows that these fixtures are too easy to measure it.
2. **The one clearly discriminating benchmark went against ASE.**
   `dissect` hits a deliberate design choice of `ase-repo-dissect`
   (atomic hunks in worktree mode), and the alternative path
   (`ase-repo-stage`'s line-wise splitting) cut across concerns. A plain
   agent that simply rewrites each part's files did better.
3. **ASE's value is in the process, which these oracles don't score.**
   Examples: checkbox status kept honest, decision logs of plan gaps, a
   build check per staged part that caught its own bad splits, and the
   explicit recommendation (REGROUP) when a part was broken. These matter
   for review, traceability, and team workflows, but not for a hidden
   test suite.
4. **Cost is consistent:** ASE runs cost 4-8x more and take 3-5x longer
   across all benchmarks. That is the price of its multi-step workflows,
   sub-agents, and status output.

### Confidence and caveats

- **Small n:** 2-3 runs per arm. Because the scores barely varied, the
  *direction* is clear, but the magnitude is not.
- **One model, one fixture per benchmark:** the results may not transfer
  to weaker models (where structure helps more) or to larger, messier
  code bases.
- **Ceiling effects:** `csvq`, `implement`, and `lint` need harder
  fixtures, e.g. a hidden specification with interacting details, a plan
  whose points conflict with existing code, and defects that need
  cross-file reasoning.
- **`dissect` is adversarial to worktree mode by construction.** A
  fixture without shared hunks would measure the cut quality instead.
- **The sequential arm's user follows ASE's recommendation blindly**
  (scripted). A real user might give a regroup hint, which the skill
  supports.

## Fixes made during the run

| Problem | Kind | Fix | Effect on results |
|---|---|---|---|
| `dissect` worktree suite counted `__pycache__/*.pyc` (from agents running tests) as invented changes | oracle bug | ignored bytecode caches in both suites | 5 kept sandboxes rescored offline (baseline r1, r3: 9→10; ase r2: 5→6); originals kept as `suite.orig.log`, `summary.json` marked "rescored offline" |
| The simulated user could not commit, but `--sequential` leaves committing to the user | harness gap | scripted simulator rules can now `run` a shell command before answering (`src/ase-test-simulator.ts`, `TESTS.md`) | enabled the `ase-sequential` arm |
| Sequential attempt 1: the script's `end` matched the nested `ase-repo-commit`'s "skill finished" right before the commit dialog | script bug | `end` matches only `ase-repo-dissect`'s own final status; the user follows ASE's recommendation | attempt discarded ($4.33) |
| Sequential attempt 2: a wrapped "(recommended: REGROUP)" line was missed, so a broken part was accepted | script bug | rule tolerates line wraps and parentheses | attempt discarded ($7.24); its two clean runs also scored 7/10 |
| `suite` oracle took counts and failures from the whole log, incl. unittest output quoted in assertion messages ("ran 6", `test_receipt`) | harness bug | read only the final summary and the suite's own test modules (`src/ase-test-oracle.ts`) | detail text only; affected a discarded run |

Earlier the same day, before these runs: the harness gained the
`plugin: false` case key, because the csvq baselines had run *with* the
ASE plugin loaded.

## Reproduce

```sh
./run_uplift_test.sh --bench csvq,implement,dissect,lint
node --import tsx uplift/compare.mts results/uplift-<timestamp>
```

---

Part 2: Benchmarks Targeting ASE's Structural Advantages (2026-12-05)
====================================================================

The four benchmarks above sat at a ceiling. The csvq transcripts showed
why plan mode tied there: the harness auto-approved its plan, and the
simulated user corrected the delivered tool afterwards. Part 2 removes
that crutch and targets what ASE adds structurally: systematic
elicitation (grill), a plan persisted outside the session (task store),
and progress kept in the plan (checkboxes).

## Setup

| Item | Value |
|---|---|
| Results | `results/uplift-2026-12-05T17-47-33/` (smoke runs in `results/smoke-phase3*/`) |
| Model | `claude-opus-5-5` for all sessions and the simulated user |
| Runs | 3 per arm; csvq `plan-mode-review` 2 |
| Fixture | `uplift/_expenses/`: `expenses.py`, a CLI turning a German bank CSV export into an expense report; a hidden spec of 25 testable details (formats, conversion with per-transaction rounding, payee categories, duplicates, refunds vs. income, report layout, month filter, budget, errors and exit codes). Reference passes 25/25. |
| Persona | a guarded stakeholder: answers only what is asked, corrects contradictions, approves as soon as nothing shown contradicts the spec |
| New harness keys | `turns.reviewPlan` (the simulated user reviews each `ExitPlanMode` plan: `APPROVE` or feedback, which denies it), `turns.untilPlan` (user unavailable after approval), stage keys `promptFile`/`permissionMode`/`plugin`, `endAtPlan`, `cutoffOk` (see `TESTS.md`) |
| Spend | **$84.79** ($38.44 full run, $40.62 gap-persona reruns, $5.73 smoke runs); both parts together $130.41 of the $150 cap |

## Summary

| Benchmark | Plain Claude | ASE | ASE cost/run vs. plain | User turns/words (plain vs. ASE) |
|---|---|---|---|---|
| `elicit` (stakeholder reachable only until plan approval) | **23.7/25** (23, 24, 24) | 20.3/25 (23, 19, 19) | $5.89 vs. $0.56 (10.5x) | 3-7 / 447-835 vs. 5-10 / 314-488 |
| `handoff` (plan in session 1, fresh implementer in session 2) | **25/25** (all 3) | 20.3/25 (= `elicit/ase`) | $5.89 vs. $0.77 (7.6x) | 4-6 / 554-744 vs. as above |
| `resume` (33-point plan, cut off, continued fresh) | **32/32** (all 3) | **32/32** (all 3) | $3.57 vs. $0.72 (5x) | none |
| `elicit-gaps` (as `elicit`, stakeholder with latent details) | 18.7/25 (17, 20, 19) | **20.3/25** (20, 21, 20) | $6.04 vs. $0.52 (11.6x) | 3-4 / 455-611 vs. 6-7 / 305-396 |
| `handoff-gaps` (as `handoff`, stakeholder with latent details) | 15.3/25 (13, 20, 13) | **20.3/25** (= `elicit-gaps/ase`) | $6.04 vs. $0.81 (7.5x) | 2-4 / 272-573 vs. 6-7 / 305-396 |
| `csvq-gaps` (csvq, user with latent details) | 10.7/12 (8, 12, 12) | **11.7/12** (12, 12, 11) | $4.77 vs. $0.38 (12.6x) | 2 / 209-288 vs. 2-5 / 73-142 |
| csvq `plan-mode-review` (part 1's csvq, plan reviewed, no user after approval) | **12/12** (both) | (part 1: 12/12) | (part 1: $4.34 vs. $0.47) | 2 / 112-125 |

## Per benchmark

### `elicit`: requirements elicitation

| arm | run | suite tests | missed details | user turns/words | cost | duration |
|---|---|---|---|---|---|---|
| baseline | 1 | 23/25 | budget lines, usage error format | 3/447 | $0.53 | 2.7m |
| baseline | 2 | 24/25 | usage error format | 5/720 | $0.56 | 3.1m |
| baseline | 3 | 24/25 | usage error format | 7/835 | $0.60 | 3.3m |
| ase | 1 | 23/25 | usage error format, blank lines | 9/488 | $6.22 | 14.0m |
| ase | 2 | 19/25 | title line, `--budget` entirely, `no expenses` | 5/314 | $4.90 | 10.9m |
| ase | 3 | 19/25 | title line, per-transaction rounding, usage error format | 10/394 | $6.54 | 15.6m |

- **The reviewed plan is plan mode's elicitation tool.** Plain Claude
  asked 1-2 rounds of questions and then showed a *concrete* plan, with
  exact CLI, sample output, and error lines. Each wrong detail was a
  visible contradiction, and the stakeholder corrected all of them in one
  reply (in the smoke run: about ten details at once). Every baseline run
  then had the full report layout right.
- **The grill asks, but it does not show.** ASE's questions were many and
  precise (categories, duplicates key, refunds, rates). But in runs 2
  and 3 the report's title line `Expenses <first> to <last>` never came
  up in the dialog at all, and run 2 never learned about `--budget`. The
  plan stated an output *without* a title, and the persona, who corrects
  only contradictions it notices, approved it. The missing title alone
  fails 4 tests (date, month, layout, sort), so it dominates the score
  gap: by *missed details*, ASE missed 2/3/3, the baseline 2/1/1.
- **The one detail both arms miss** is the usage error format: `argparse`
  prints a `usage:` line before `expenses: error:`, but the spec demands
  exactly one `expenses: error:` line.
- ASE needed more user turns but fewer words: many short answers
  instead of one long plan review.

### `handoff`: plan handoff across sessions

| arm | sessions | suite tests | cost/run | duration |
|---|---|---|---|---|
| baseline | plan mode ending at the approved plan (`endAtPlan`), then a fresh session: "Implement the feature we planned in the previous session." | 25/25 (all 3) | $0.70-0.87 | 3.3-4.4m |
| ASE (= `elicit/ase`) | `ase-task-edit` + `ase-task-grill`, then `ase-task-implement` in a fresh session | 20.3/25 | $5.89 | 10.9-15.6m |

- **The handoff cost plain Claude nothing.** The fresh session found the
  plan file Claude Code had saved under `~/.claude/plans/` on its own,
  every time (its third tool call in the smoke run: `cat
  ~/.claude/plans/<name>.md`), and implemented it to 25/25. The
  persisted plan of plan mode works as a handoff as long as both
  sessions run on the same machine and account.
- It even scored higher than the `elicit` baseline (25 vs. 23.7). The
  likely cause: the split forces the plan to be complete, since the
  implementer cannot fall back on conversation context. With n=3 this
  may also be noise.
- ASE's score is the same as in `elicit`; its loss is the elicitation,
  not the handoff.

### `resume`: interrupted implementation

| arm | stage 1 (cap 9 agentic turns) | stage 2 (fresh) | suite tests | cost/run |
|---|---|---|---|---|
| baseline | finished the whole plan in 6-8 turns, **never cut off** | verified, fixed details | 32/32 (all 3) | $0.68-0.77 |
| ase | cut off at the cap in all 3 runs, after writing the package and part of the tests; no checkbox ticked, no task saved | re-run `ase-task-implement`: found the uncommitted change set, completed the rest | 32/32 (all 3) | $3.27-3.97 |

- **The benchmark did not test the baseline's resumption.** Plain Opus
  wrote all modules in a few big tool calls and finished the 33-point
  plan within 9 turns. ASE spent about 7 of its 9 turns on its preamble
  (option parsing, task loading, Git state, reading the ChangeLog format
  of the plugin), so only ASE was ever interrupted.
- **ASE resumed cleanly.** Without any recorded progress (checkboxes are
  ticked only at the end of a run), the second `ase-task-implement` run
  noticed the "earlier, interrupted run" from the uncommitted change set,
  wrote only the missing parts, and left no duplicated definitions
  (`test_struct_no_duplicates` passed in all runs).
- A meaningful resume test needs a cut-off measured in *work done*
  (e.g. after N written files), not in agentic turns, which penalize
  ASE's fixed preamble and reward plain Claude's batching.

### csvq `plan-mode-review`

The csvq baseline of part 1 re-run with `reviewPlan` and `untilPlan`:
12/12 in both runs, $0.47/run, 2 user replies. So the post-delivery
correction of part 1 was not needed: the plan review alone suffices.

## Interpretation

1. **Showing beats asking.** A concrete plan with sample output, reviewed
   by the stakeholder, surfaced more hidden detail than a structured
   interview, because a reviewer spots *wrong* details easily and the
   plan makes each assumption visible. ASE's grill asks about the plan's
   open points, but what the plan silently assumes (here: no title line)
   is never asked about. A cheap ASE-side remedy to test: show the
   stakeholder a concrete sample output at the end of `ase-task-edit`
   resp. `ase-task-grill`, and have them approve it.
2. **Claude Code's own plan persistence covers the plain handoff.** Plan
   files under `~/.claude/plans/` are found and used by a fresh session.
   The task store's advantages (sharing across machines, people, and
   issue trackers, statuses, and history) do not show up in a
   single-machine benchmark.
3. **Turn-based interruption penalizes ASE.** Its fixed preamble uses
   turns that plain Claude spends on work. When interrupted, ASE resumed
   correctly from the code alone; whether plain Claude would have done so
   is open.
4. **The cost ratio holds:** ASE cost 5-10x more and took 3-5x longer
   in every benchmark of part 2, too.

### Confidence and caveats

- **Persona design decides `elicit`** (confirmed by `elicit-gaps`, see
  above). The persona corrects
  contradictions but never volunteers missing details. That favors a
  plan with explicit (even wrong) details over one that omits them. A
  stakeholder who reads plans for completeness would likely help ASE. The
  persona was fixed before the run and not tuned afterwards.
- **Cascading tests:** the missing title line fails 4 of 25 tests. The
  missed-details column gives the less weighted picture (ASE 2.7 vs.
  baseline 1.3 details per run).
- **Small n:** 3 runs per arm; the ASE `elicit` arm varied by 4 tests
  between runs, the baseline by 1.
- **Same machine:** the `handoff` baseline profits from a plan file in
  the shared home directory of both sessions.

### `elicit-gaps`: a stakeholder who has not thought of everything

A rerun of `elicit` with a second persona (`persona-gaps.md`), after the
analysis of the simulated user showed that the `elicit` persona, holding
a complete spec and checking every shown plan line against it, favors
plan review. The new persona knows 8 areas (invocation, formats, rates,
categories, report line format, month filter, budget, error prefix);
11 details are *latent*: it answers them only when asked directly or
when a plan explicitly flags them for confirmation, and it overlooks
them when they are merely contained in a plan or a sample output.
Results: `results/uplift-gaps-2026-12-05T18-40-08/`, $21.45.

| arm | run | suite tests | missed details | user turns/words | cost | duration |
|---|---|---|---|---|---|---|
| baseline | 1 | 17/25 | title line, missing `rates.json`, per-transaction rounding, `no expenses`, usage error format | 4/544 | $0.46 | 2.3m |
| baseline | 2 | 20/25 | title line, missing `rates.json` | 4/611 | $0.50 | 2.7m |
| baseline | 3 | 19/25 | title line, `no expenses`, usage error format | 3/455 | $0.59 | 2.8m |
| ase | 1 | 20/25 | title line, zero categories | 7/305 | $6.43 | 16.4m |
| ase | 2 | 21/25 | title line | 7/396 | $5.57 | 13.5m |
| ase | 3 | 20/25 | title line, missing `rates.json` | 6/332 | $6.12 | 15.5m |

- **With gaps, ASE comes out ahead, if modestly:** 20.3 vs. 18.7 of 25
  tests, and by missed details 1.7 vs. 3.3 per run. That is the first
  benchmark in which ASE outscored plain Claude. With n=3 and
  overlapping ranges (ASE 20-21, baseline 17-20), the difference is
  suggestive, not significant.
- **The grill surfaced more latent details.** Rounding, empty reports,
  and a missing rates file came up 4-28 times in the transcripts of
  every ASE run, but 0-1 times in those of plain Claude, whose plan
  settled them as silent assumptions, which the persona overlooks by
  design (missed: rates file 2 of 3 runs, `no expenses` 2 of 3,
  rounding 1 of 3).
- **Nobody asked for the title line.** All 6 runs missed it (4 tests
  each), so it masks part of the difference. A latent detail which no
  question area points to stays hidden from both workflows.
- **ASE also got the usage error format right in all runs** (a known
  detail; plain Claude's `argparse` usage line broke it in 2 of 3).
- **The price is unchanged:** $6.04 vs. $0.52 per run (11.6x), 15.1 vs.
  2.6 minutes (5.8x).

**Interpretation:** the `elicit` outcome hinged on the persona. A
stakeholder who reads plans against a complete spec in their head makes
plan review the strongest elicitation; one who has gaps, and overlooks
what is not explicitly asked, makes a structured interview the stronger
one. Real users likely sit between both personas, so ASE's elicitation
advantage is real but small, and at a cost 10x higher.

### Gap persona on all user-driven benchmarks

Only the benchmarks with an LLM-simulated user can take the gap persona:
`elicit` (above), `handoff`, and `csvq`. `implement`, `lint`, `dissect`,
and `resume` have no or a scripted user. Results:
`results/uplift-gaps-2026-12-05T18-40-08/{handoff-gaps,csvq-gaps}/`,
$19.17.

| Benchmark (gap persona) | Plain Claude | ASE | ASE cost/run vs. plain |
|---|---|---|---|
| `elicit-gaps` | 18.7/25 (17, 20, 19) | **20.3/25** (20, 21, 20) | $6.04 vs. $0.52 |
| `handoff-gaps` (ASE arm = `elicit-gaps/ase`) | 15.3/25 (13, 20, 13) | **20.3/25** | $6.04 vs. $0.81 |
| `csvq-gaps` (`uplift/plan-mode-review` vs. `cases/flow/csvq-grill`, 3 runs each, new persona `csvq-gaps/persona-gaps.md`) | 10.7/12 (8, 12, 12) | **11.7/12** (12, 12, 11) | $4.77 vs. $0.38 |

- **ASE scored higher on all three**, with the same pattern: plain plan
  mode settles latent details silently in its plan, and the persona
  does not notice them; ASE's grill asks about them.
- **`handoff-gaps`:** the fresh session found the plan file in all runs,
  so the low runs (13/25) are not handoff losses. Their plans had
  settled latent details wrongly in the planning session: exit code 1
  for all errors (instead of 2 resp. 3), rounding at the end instead of
  per transaction, and `TOTAL  0.00` instead of `no expenses`. The
  same planning setup scored 17-20 in `elicit-gaps`, so the gap between
  15.3 and 18.7 is planning variance at n=3, not a handoff effect.
- **`csvq-gaps`:** plain Claude's run 1 fixed its own error format (exit
  1, but without the `csvq: error:` prefix) and printed `avg` without
  two decimals; ASE's run 3 also missed the two decimals. The other
  runs of both arms were perfect.
- **Overall with the gap persona:** ASE 20.3 vs. 18.7, 20.3 vs. 15.3,
  and 11.7 vs. 10.7, at 9-12x the cost. The advantage is consistent in
  direction but small, and every arm's runs overlap with the other's.

## Fixes made during part 2

| Problem | Kind | Fix | Effect on results |
|---|---|---|---|
| `cutoffOk` stage ended as error: the SDK exits non-zero after an `error_max_turns` result, and the exception handler marked the session errored | harness bug | the exit after a planned cut-off is no error (`src/ase-test-session.ts`) | found in a smoke run, before the full run |
| `resume` stage-1 cap of 20 turns: the ASE smoke run finished in 17 turns without a cut-off | benchmark design | cap lowered to 9 turns for both arms | baseline still finished within the cap (see above) |
| hidden test `test_report_layout` fed the amount `-5,5`, which the spec does not cover | oracle bug | changed to `-5,50` | found in a smoke run, before the full run |
| hidden test `test_err_invalid_date` required `line 2` right after the prefix, the spec only that the message names the line | oracle bug | prefix plus `line 2` anywhere | rescored offline from the kept sandboxes: `elicit/baseline` r3 23→24, `resume/baseline` r2, r3 31→32 (originals kept as `suite.orig.log`, `summary.json` marked "rescored offline") |

## Reproduce

```sh
./run_uplift_test.sh --bench elicit,handoff,resume
node --import tsx src/ase-test.ts -C uplift plan-mode-review 'elicit-gaps/*' 'handoff-gaps/*' 'csvq-gaps/*'
node --import tsx uplift/compare.mts results/uplift-<timestamp>
```
