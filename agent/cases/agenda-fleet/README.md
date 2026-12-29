agent/agenda-fleet
==================

`ase agent fleet` end-to-end test, runner `fleet`: the case of rules which affect
each other, in size between `expenses-fleet` and `minidb-fleet`. The task `agenda`
has a plan with 54 points (a read-only calendar tool with recurrence rules,
exceptions, overrides, splits, time zones, conflicts, and free slots). Generic
steps and pass criteria: [`agent/README.md`](../../README.md).

-   `task.md`: the plan
-   `tree/`: the project before the change
-   `suite/`: 70 hidden tests of the behavior and of the structure, which the
    agents never see, where 90 random calendars with fixed seeds are compared
    with a brute-force oracle (`oracle.py`)
-   `reference/`: a complete solution, for verifying the suite only
-   `verify.sh`: verifies the suite without any agent (about 30 seconds): the
    reference has to pass, the project before the change has to fail, and each
    of 22 planted defects has to be found

```sh
./agent/cases/agenda-fleet/verify.sh
node agent/ase-agent-test.mts --case agenda-fleet --agents builtin
node agent/ase-agent-test.mts --case agenda-fleet --agents slim
```
