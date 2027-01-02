agent/filestore-fleet
=====================

`ase agent fleet` end-to-end test, runner `fleet`: a classic web application
(WAR, servlets and a filter, no framework) on a standalone Tomcat 11 with JNDI
resources and PostgreSQL. It offers files with entity tags, preconditions,
ranges, atomic uploads, API keys, and a log in the database. Generic steps and pass
criteria: [`agent/README.md`](../../README.md).

The oracle is the `default` servlet of Tomcat itself: 400 random requests with
preconditions and ranges must get the same answer from both. The plan
forbids to use it in the solution.

-   `task.md`: the plan with 23 points
-   `tree/`: the nearly empty project, with `run.sh` for running it on a Tomcat
-   `suite/`: 36 hidden tests
-   `reference/`: the solution, as an overlay on `tree/`
-   `defects.json`: 32 defects to plant into the reference, each of which
    the suite has to find
-   `verify.sh`: verifies all of this without any agent

```sh
./agent/cases/filestore-fleet/verify.sh --jobs 4
node agent/ase-agent-test.mts --case filestore-fleet --agents slim --max-cost-usd 12
```

It needs the package `tomcat11-user` (or another Tomcat 11 in `ASE_TEST_TOMCAT`).
