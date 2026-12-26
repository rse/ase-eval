# core/tutorial-fleet

Step 6 of the tutorial: `/ase-plan` plans the change as for `/ase-build`, `/ase-fleet`
releases the plan (status `PLANNED`, own branch), a real fleet with the implementer
agent builds it (`fleet.sh`), and `/ase-check` and `/ase-ship --squash` deliver it.
