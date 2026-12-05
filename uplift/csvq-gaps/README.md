# Uplift Benchmark `csvq-gaps`: csvq with a User of Latent Details

The csvq benchmark (vague CSV-tool request, hidden 12-test suite plus 3
exec oracles) with the persona `persona-gaps.md`: the user knows the
invocation and the five commands, while the operators, the numeric
comparison rule, the number formats, the CSV quoting details, and the
error handling are *latent* (answered only when asked directly or when
explicitly flagged; overlooked inside a plan), as in `elicit-gaps`.

| Arm | Copied from | User |
|---|---|---|
| `baseline` | `uplift/plan-mode-review` (plain plan mode, `reviewPlan`, `untilPlan`) | answers, reviews the plan, then unavailable |
| `ase` | `cases/flow/csvq-grill` (edit, grill, implement) | answers in edit and grill |
