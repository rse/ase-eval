agent/clinicrules-fleet
=======================

`ase agent fleet` end-to-end test, runner `fleet`: when does planning improve
the result? Appointments by the rules of a clinic, in the same application as
[`booking-fleet`](../booking-fleet/README.md), whose `tree/` is used. The
request leaves 20 decisions open, each of which has a test of its own. Generic
steps and pass criteria: [`agent/README.md`](../../README.md).

| Group                | Decisions | Where the answer is                                                   |
|----------------------|-----------|-----------------------------------------------------------------------|
| `test_named_*`       | 4         | only the clinic knows the value, and the request names the topic (e.g. opening hours) |
| `test_latent_*`      | 4         | only the clinic knows it, and the request does not mention it (e.g. how far ahead) |
| `test_code_*`        | 4         | in the application (e.g. the format of errors)                        |
| `test_trap_*`        | 8         | in experience (e.g. requests at the same moment)                      |

The 6 tests `test_base_*` follow from the request, and decide about the
verdict of a run. The others are only reported, as a request without a value
cannot require it: compare their numbers per group, never as one sum.

| Variant    | Plan                                                                  |
|------------|-----------------------------------------------------------------------|
| `vague`    | the request alone                                                     |
| `answers`  | the request, and the 8 answers of the clinic in plain sentences       |
| `complete` | all decisions, to check the tests and how well a plan is followed     |
| `planned`  | made from the vague one by `java/plan.sh`, given by `--plan`          |

-   `persona.md`: the clinic as a simulated user, who answers only what is
    asked, for the last argument of `java/plan.sh`. Without it, `/ase-plan`
    works unattended, and answers its own questions
-   `suite/`: 26 hidden tests. Each booking gets a vet and an owner of its own,
    and a length the application accepts, so one wrong decision does not fail
    the tests of the others
-   `reference/`: the solution, as an overlay on `tree/`
-   `defects.json`: 24 defects to plant into the reference, each of which the
    suite has to find
-   `verify.sh`: verifies all of this without any agent

```sh
./agent/cases/clinicrules-fleet/verify.sh --jobs 3
node agent/ase-agent-test.mts --case clinicrules-fleet --variant vague --agents slim --max-cost-usd 10

#   a plan with the simulated user, and its implementation (set its "Status:" to "PLANNED" before)
./agent/java/plan.sh clinicrules-fleet vague claude-sonnet-5-6 plan.md agent/cases/clinicrules-fleet/persona.md
node agent/ase-agent-test.mts --case clinicrules-fleet --variant planned --plan plan.md --agents slim --max-cost-usd 10
```
