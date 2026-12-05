# Uplift Benchmark `elicit`: Requirements Elicitation

**Situation:** a stakeholder asks for a tool in two sentences, answers
questions *before* the work starts, reviews the plan, and then is gone:
they see only the delivery.

**Question:** does ASE's planning chain (`ase-task-edit`, `ase-task-grill`)
elicit more of a hidden specification than plain Claude Code in plan
mode, when nobody corrects the result afterwards?

| Arm | Session(s) | User |
|---|---|---|
| `baseline` | plain Claude Code (`plugin: false`), plan mode | answers questions, reviews each plan (`reviewPlan`), unavailable after approval (`untilPlan`) |
| `ase` | `ase-task-edit` → `ase-task-grill --rounds 3` → `ase-task-implement` (fresh session) | answers in edit and grill, none in implement |

-   **Fixture** (`../_expenses/`, copied in by `../_expenses/sync.sh`):
    `expenses.py`, a CLI turning a German bank CSV export into an expense
    report. The hidden specification has 25 testable details (date and
    amount formats, currency conversion with per-transaction rounding,
    payee categories, duplicates, refunds vs. income, report layout and
    sorting, month filter, budget, error lines and exit codes).
-   **Persona:** a guarded stakeholder (`persona.md`), who answers only
    what is asked, corrects contradictions, and approves as soon as
    nothing shown contradicts the specification.
-   **Score:** the hidden suite `suite/test_hidden_expenses.py`, one test
    per detail, grouped `test_<area>_*`. Validated offline: the reference
    `../_expenses/oracle.py` passes 25/25.
