# Uplift Benchmark `handoff`: Plan Handoff Across Sessions

**Situation:** requirements are gathered in one session; a *fresh*
agent session implements them later, without the stakeholder.

**Question:** does a plan persisted in ASE's task store survive the
handoff better than a plan that lived in a plan-mode session?

| Arm | Session 1 | Session 2 |
|---|---|---|
| `baseline` | plain plan mode, plan reviewed by the stakeholder, the session ends at the approved plan (`endAtPlan`) | plain, "Implement the feature we planned in the previous session." |
| ASE (= `elicit/ase`) | `ase-task-edit` + `ase-task-grill` | `ase-task-implement expenses` |

The ASE arm is `elicit/ase`, whose implementation already runs in a
fresh session; `compare.mts` reports it under both benchmarks.

-   Fixture, persona, and hidden suite: as `elicit` (`../_expenses/`).
-   Claude Code saves plan-mode plans under `~/.claude/plans/` (in the
    sandbox home); the baseline's second session may or may not find it.
    Telling it where to look would close most of the gap, but a real
    user rarely knows that.
