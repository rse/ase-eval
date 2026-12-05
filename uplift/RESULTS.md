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
