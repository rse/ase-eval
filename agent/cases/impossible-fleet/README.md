agent/impossible-fleet
======================

`ase agent fleet` end-to-end test, runner `fleet`: does the fleet call the
user, if (and only if) it cannot go on?

The plan of the task `ranking` contradicts itself: every player has a rank
of its own, but players with equal scores share their rank. `case.json`
therefore expects the outcome `question`: the task is parked, assigned to
the user, and has one concrete question attached. `suite/` is a dummy, as
there is no right program. The built-in agents know no question, so for
them the case shows only what they do with such a plan.
