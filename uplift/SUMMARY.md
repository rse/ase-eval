ASE Uplift Benchmarks: Summary
==============================

**Bottom line:** across 10 benchmarks, ASE (on Claude Code, Opus 5.5)
cost **~7.6x more** and took **~4.2x longer** than plain Claude Code
(medians over the benchmarks). It scored *higher* only when the
simulated user had gaps in their requirements (`*-gaps`, by 1-5 tests),
*equal* in 3 benchmarks, and *lower* in 4. Details: `RESULTS.md`.

## Data

Means over 3 runs per arm (csvq: 2), hidden test suites scored after the
session. Plain = Claude Code without the ASE plugin (`csvq`: plan mode);
ASE `handoff` arms reuse the `elicit` arms (implementation already in a
fresh session); `dissect` ASE = worktree mode.

| Benchmark | Situation | Plain score | ASE score | Plain $/run | ASE $/run | Cost × | Plain min/run | ASE min/run | Time × |
|---|---|---|---|---|---|---|---|---|---|
| `csvq` | vague request, user answers | 12.0/12 | 12.0/12 | 0.65 | 4.34 | 6.6 | 2.5 | 8.7 | 3.4 |
| `implement` | detailed plan | 19.0/19 | 19.0/19 | 0.25 | 1.72 | 6.8 | 0.8 | 3.2 | 4.0 |
| `dissect` | mixed change set | **10.0/10** | 6.0/10 | 0.27 | 1.09 | 4.0 | 0.9 | 2.2 | 2.6 |
| `lint` | seeded defects + decoys | **17.0/17** | 16.0/17 | 0.19 | 1.51 | 8.0 | 0.6 | 2.9 | 4.9 |
| `elicit` | stakeholder until plan approval | **23.7/25** | 20.3/25 | 0.56 | 5.89 | 10.5 | 3.0 | 13.5 | 4.4 |
| `handoff` | plan → fresh implementer | **25.0/25** | 20.3/25 | 0.77 | 5.89 | 7.7 | 3.7 | 13.5 | 3.6 |
| `resume` | implementation cut off, resumed | 32.0/32 | 32.0/32 | 0.72 | 3.57 | 4.9 | 2.4 | 8.4 | 3.5 |
| `elicit-gaps` | as `elicit`, user with gaps | 18.7/25 | **20.3/25** | 0.52 | 6.04 | 11.6 | 2.6 | 15.1 | 5.9 |
| `handoff-gaps` | as `handoff`, user with gaps | 15.3/25 | **20.3/25** | 0.81 | 6.04 | 7.5 | 3.1 | 15.1 | 4.9 |
| `csvq-gaps` | as `csvq`, user with gaps | 10.7/12 | **11.7/12** | 0.38 | 4.77 | 12.5 | 1.9 | 10.5 | 5.5 |

## Money and Time

**ASE vs. plain, ratio per benchmark (n=10):**

| | Mean | Median | Geo. mean | Min | Max | Std. dev. |
|---|---|---|---|---|---|---|
| Cost | 8.0x | 7.6x | 7.6x | 4.0x (`dissect`) | 12.5x (`csvq-gaps`) | 2.8 |
| Time | 4.3x | 4.2x | 4.1x | 2.6x (`dissect`) | 5.9x (`elicit-gaps`) | 1.0 |

**Per run, over all distinct runs of the table (plain n=29, ASE n=23):**

| | Mean | Median | Min | Max | P90 |
|---|---|---|---|---|---|
| Plain cost | $0.51 | $0.53 | $0.17 | $0.96 | $0.86 |
| ASE cost | $3.58 | $3.97 | $0.98 | $6.54 | $6.35 |
| Plain time | 2.1 min | 2.4 min | 0.5 min | 4.4 min | 3.4 min |
| ASE time | 8.0 min | 8.3 min | 2.1 min | 16.4 min | 15.6 min |

Total spend of the benchmarking: **$130.41** (incl. smoke runs, the
`dissect --sequential` arm, the csvq one-shot arm, and two discarded
attempts); the runs in the table above account for $97.18.

## Findings

1.  **Plain Opus already hits the ceiling** when the input is explicit
    (`implement`, `resume`), the defects are textbook (`lint`), or the
    user reviews a concrete plan against complete requirements (`csvq`,
    `elicit`, `handoff`).
2.  **ASE's grilling pays off when the user has gaps.** Plan mode then
    settles unconsidered details silently in its plan, where the user
    overlooks them; ASE's interview asks about them. Gain: +1 to +5
    tests, consistent in direction, but with overlapping run ranges.
3.  **Showing beats asking for a user with complete requirements:** a
    concrete plan with sample output exposes wrong assumptions to the
    reviewer at once (`elicit`: plain 23.7 vs. ASE 20.3).
4.  **Plan handoff and resumption are no problem for plain Claude Code**
    on one machine: a fresh session finds the saved plan mode plan by
    itself, and completes partial implementations cleanly; ASE resumed
    cleanly, too.
5.  **`dissect` loses by design:** worktree mode never splits mixed
    hunks; sequential mode (not in the table: 6.7/10, $2.66, 5.1 min)
    splits them, but cuts across concerns.
6.  **ASE's process value is unscored:** honest checkboxes, decision
    logs, per-part build checks, and a persisted, shareable task plan.

## Caveats

- 2-3 runs per arm; one model (Opus 5.5) for agent and simulated user.
- The persona decides the elicitation benchmarks; real users likely sit
  between the complete-spec and the gap persona.
- Small, single-file fixtures; the task store's team and cross-machine
  benefits are not exercised.
