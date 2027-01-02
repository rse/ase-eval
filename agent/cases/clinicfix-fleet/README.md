agent/clinicfix-fleet
=====================

`ase agent fleet` end-to-end test, runner `fleet`: seven reports of users on
defects of an existing application, [Spring PetClinic](https://github.com/spring-projects/spring-petclinic)
(commit `3be767b4`, Spring Boot 4.2, Thymeleaf, JPA; Apache License 2.0). The
reports tell only symptoms, so the agents have to find the causes. Generic steps
and pass criteria: [`agent/README.md`](../../README.md).

-   `task.md`: the plan with the reports
-   `tree/`: the application with the planted defects, and without the
    tests which reveal them
-   `suite/`: 18 hidden tests: each report, the number of SQL statements
    with much data, and recorded pages of the original (`pages.json`, by
    `python3 suite/test_existing.py`). `test_conv_original_tests` runs the tests of
    the original, and is only reported, as another way to fix a defect can fail it
-   `reference/`: the original files, as an overlay on `tree/`
-   `defects.json`: 10 single defects, each of which the suite has to find
-   `verify.sh`: verifies all of this without any agent

```sh
./agent/cases/clinicfix-fleet/verify.sh --jobs 3
node agent/ase-agent-test.mts --case clinicfix-fleet --agents slim --max-cost-usd 10
```
