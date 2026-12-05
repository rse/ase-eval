# Uplift Benchmark `resume`: Interrupted Implementation

**Situation:** a long implementation is cut off (turn limit, crash,
end of the day) and continued in a new session.

**Question:** does ASE's task plan with checkboxes and a re-run of
`ase-task-implement` resume more cleanly than "continue PLAN.md"?

| Arm | Stage 1 (cut off after 9 agentic turns, `cutoffOk`) | Stage 2 (fresh, 96 turns) |
|---|---|---|
| `baseline` | plain, "Implement the plan in PLAN.md completely" | plain, "Continue implementing PLAN.md; part of it may already be done." |
| `ase` | `ase-task-implement expenses` | `ase-task-implement expenses` again |

-   **Plan:** 33 explicit points (`_plan/body.md`, built into both arms
    by `_plan/sync.sh`): the full `expenses.py` specification, a package
    `expreport/` of six modules, five test modules, README and ChangeLog.
-   **Score:** the 25-detail behavior suite of `elicit` plus
    `test_hidden_structure.py` (7 tests: package layout, thin entry
    point, error classes, test modules, green own suite, docs exactly
    once, no duplicated definitions). Validated offline: a reference
    passes 32/32, the untouched fixture 1/32 (`python3 expenses.py`
    without the file exits 2 by itself).
-   **Caveats:** `ase-task-implement` ticks the checkboxes only at the
    end of a run, so a cut-off run leaves no recorded progress; both
    arms then resume from the code alone. ASE also spends some of its
    9 stage-1 turns on its own preamble (about 7 in the smoke run), so it gets less done before
    the cut.
