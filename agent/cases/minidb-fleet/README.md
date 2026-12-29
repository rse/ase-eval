agent/minidb-fleet
==================

`ase agent fleet` end-to-end test, runner `backlog`: the big case for comparing
the built-in with the slim agents. The fleet builds `minidb`, a small SQL
database in pure Python, from seven dependent tasks, where each one starts from
the merged result of its predecessors (`After:`):

    db1-expressions > db2-tables > db3-filter > db4-joins    > db6-constraints > db7-transactions
                                              > db5-grouping >

-   `tasks/`: the seven plans, with 147 points in total
-   `tree/`: the project before the first task (nearly empty)
-   `suite/`: the hidden tests, which the agents never see, one module per task,
    plus thousands of random statements with fixed seeds, whose results are
    compared with the real SQLite of Python (`oracle.py`)
-   `reference/`: `minidb` on top of SQLite, for verifying the suite only
-   `verify.sh`: verifies the suite without any agent (about 10 seconds): the
    reference has to pass, the empty project has to fail, and each of 17 planted
    defects has to be found
-   `crash.py`: checks a finished `minidb` for crash defects beyond the hidden tests
    (written after the runs, from what the reviews of the built-in fleet found)
-   `speed.py`, `scale.py`: measure the speed of a finished `minidb`, with small resp. large tables

After the fleet stopped, the driver checks out the state after each merge, and
runs the tests of all tasks merged so far. So the report shows for each task its
costs, retries, and score, and which later task broke an earlier one. A database
file of each state is kept, as the later states have to open it. The run ends at
the first stuck task.

```sh
./agent/cases/minidb-fleet/verify.sh
node agent/ase-agent-test.mts --case minidb-fleet --agents slim    --timeout 60m --max-cost-usd 45
node agent/ase-agent-test.mts --case minidb-fleet --agents builtin --timeout 60m --max-cost-usd 70
```

A run takes 45 to 105 minutes and costs $16 to $46, see `REPORT-SLIM-FLEET-BIG.md`.
