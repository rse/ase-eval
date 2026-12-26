agent/spec-fleet
================

`ase agent fleet` end-to-end test, runner `fleet`: a small task which changes the
SpecBook specification and the code. The plan states *what* to specify, but not
how, so the agents have to know the SpecBook format. Generic steps and pass
criteria: [`agent/README.md`](../../README.md).

-   `tree/`: a tiny program, and four still empty specification files
-   `suite/`: 7 hidden tests, among them `ase spec lint`

```sh
node agent/ase-agent-test.mts --case spec-fleet --agents slim
```
