agent/logstats-fleet
====================

`ase agent fleet` end-to-end test, runner `fleet`: the case with many
independent rules for comparing agents and models. The task `logstats` has a
plan with 53 points (a parser of web server access logs in two line formats,
filters, five reports, three output formats, errors, and a package of several
modules), where each rule can be understood on its own. In size, it is between
`expenses-fleet` and `minidb-fleet`. Generic steps and pass criteria:
[`agent/README.md`](../../README.md).

-   `task.md`: the plan
-   `tree/`: the project before the change (two small logs, nearly empty
    documents)
-   `suite/`: 66 hidden tests of the behavior and of the structure, which the
    agents never see
-   `reference/`: a complete solution, for verifying the suite only
-   `verify.sh`: verifies the suite without any agent (about 30 seconds): the
    reference has to pass, the bare tree has to fail, and each of 28 planted
    defects has to be found

```sh
./agent/cases/logstats-fleet/verify.sh
node agent/ase-agent-test.mts --case logstats-fleet --agents slim    --max-cost-usd 20
node agent/ase-agent-test.mts --case logstats-fleet --agents builtin --max-cost-usd 20
```
