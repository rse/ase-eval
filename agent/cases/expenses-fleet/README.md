agent/expenses-fleet
====================

`ase agent fleet` end-to-end test, runner `fleet`: the non-trivial case for
comparing the built-in with the lean agents. The task `expenses` has a plan
with 33 points (a CSV importer with German formats, exchange rates,
duplicates, categories, budgets, and a package of several modules). Generic
steps and pass criteria: [`agent/README.md`](../../README.md).

-   `task.md`: the plan, taken from `uplift/resume/_plan/body.md`
-   `tree/`: the project before the change, taken from `uplift/_expenses`
-   `suite/`: 32 hidden tests of the behavior and of the structure, which
    the agents never see

```sh
node agent/ase-agent-test.mts --case expenses-fleet --agents builtin --max-cost-usd 20
node agent/ase-agent-test.mts --case expenses-fleet --agents lean
```
