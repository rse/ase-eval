agent/jobqueue-fleet
====================

`ase agent fleet` end-to-end test, runner `fleet`: the case for stored state,
crash safety, and several processes at once. The task `jobqueue` has a plan
with 49 points (a durable job queue in a directory with leases, retries,
dependencies, a checksummed log, and its compaction). Generic steps and pass
criteria: [`agent/README.md`](../../README.md).

-   `task.md`: the plan
-   `tree/`: the project before the change (nearly empty)
-   `suite/`: 68 hidden tests of the commands, the stored state, and the
    structure, which the agents never see (about 30 seconds)
-   `crash.py`: 13 checks of a finished `jobqueue.py` beyond the hidden tests,
    which kill it or let it fail at each single system call
-   `reference/`: a complete solution, for verifying the suite only
-   `defects.py`: 21 defects to plant into the reference, each with the test
    or check which has to find it
-   `verify.sh`: verifies all of this without any agent (about 35 seconds): the
    reference has to pass, `tree/` has to fail, and each defect has to be found

```sh
./agent/cases/jobqueue-fleet/verify.sh
node agent/ase-agent-test.mts --case jobqueue-fleet --agents slim    --max-cost-usd 20
node agent/ase-agent-test.mts --case jobqueue-fleet --agents builtin --max-cost-usd 20
python3 agent/cases/jobqueue-fleet/crash.py <project>
```
