agent/topwords-fleet
====================

`ase agent fleet` end-to-end test, runner `fleet`: a tiny program with a vague plan
of two points and without any claims, as a cheap check whether the agents bring a vague
plan to its end at all. Generic steps and pass criteria:
[`agent/README.md`](../../README.md).

-   `task.md`: the plan
-   `suite/`: 6 hidden tests, which only expect what each reasonable reading gives
-   `reference/`: a solution, for verifying the suite only

```sh
node agent/ase-agent-test.mts --case topwords-fleet --agents slim --max-cost-usd 3
```
