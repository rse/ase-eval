# core/team-fix-after-ship

Under the task lifecycle `team`, a shipped task keeps its status
`IMPLEMENTED`. In the same session, the user ships it, makes a small
`/ase-fix`, and follows the hints: `/ase-check` and `/ase-ship` have to handle
only the fix, not the old task again.
