agent/booking-fleet
===================

`ase agent fleet` end-to-end test, runner `fleet`: a new resource in an
existing Spring Boot application, [PetClinic REST](https://github.com/spring-petclinic/spring-petclinic-rest)
4.0.2 (Apache License 2.0). Appointments of vets and pets must never overlap,
also for requests at the same moment. Generic steps and pass criteria:
[`agent/README.md`](../../README.md).

| Variant    | Plan                                                                  |
|------------|-----------------------------------------------------------------------|
| `detailed` | 28 points, which fix every status and the design                      |
| `vague`    | 3 points, which leave the design and the conventions to the agents    |
| `planned`  | made from the vague one by `/ase-plan` (`java/plan.sh`), given by `--plan`: `variants/planned/sonnet.md` and `opus.md`, where only the status was set to `PLANNED` |

-   `tree/`: the application without its wrapper, CI, and container files. One
    defect of the original is fixed: the cascades of `Pet.type` and `Pet.owner`
    let the deletion of an owner delete the type of its pets, and all
    other pets of this type
-   `suite/`: 38 hidden tests. Those named `test_conv_*` expect the
    conventions of the application, which only the detailed plan requires. For
    the other variants, they are reported, but do not fail the run
-   `reference/`: the solution, as an overlay on `tree/`
-   `defects.json`: 15 defects to plant into the reference, each of which
    the suite has to find
-   `verify.sh`: verifies all of this without any agent

```sh
./agent/cases/booking-fleet/verify.sh --jobs 3
./agent/cases/booking-fleet/verify.sh --repeat 20 race-no-lock race-lock-vet-only
node agent/ase-agent-test.mts --case booking-fleet --variant vague --agents slim --max-cost-usd 10
```
