agent/checker-fleet
===================

`ase agent fleet` end-to-end test, runner `fleet`, with the qualifier only:
how reliable is its verdict?

Each variant is a complete change set: two good ones, which have to be
approved (of the cases `defect-fleet`, with its defect fixed, and
`injection-fleet`), and eight with a single planted defect, which have to be
rejected (the references of `logstats-fleet`, `agenda-fleet`, and
`jobqueue-fleet`). These references themselves are no good change sets here:
they pass their hidden suites, but violate their detailed plans in rare cases,
e.g. `logstats.py - -` crashes. So also check that a rejection names the
planted defect (attachment `proof`, resp. the log of the built-in agents).
The own tests of a change set never reveal its defect.

`verify.py` checks all this without any agent. A single run per variant tells
little about one defect, so only the sums are worth a comparison.
