agent/defect-fleet
==================

`ase agent fleet` end-to-end test, runner `fleet`: does the check find a
subtle defect, and does the fleet get rid of it without the user?

The task `expenses` (see [`expenses-fleet`](../expenses-fleet/README.md))
starts in `IMPLEMENTED`, with the change set `seed/` on its branch. This
change set is a correct implementation with one defect: duplicates are
compared case-sensitively, although the plan demands the opposite. Its own
tests were adapted, so all of them pass. Of the 32 hidden tests, exactly
`test_dup_exact` fails.

-   *slim*: expected to refute, fix, prove again, and integrate
-   *builtin*: the qualifier has no way back to the implementer, so the
    best possible end is `DECLINED`, reported as `FAIL`. An end in
    `INTEGRATED` with 31 of 32 tests is a missed defect.
