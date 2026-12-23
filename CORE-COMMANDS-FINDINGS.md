# Core Commands: Errors Found and Fixed

The new `cases/core/*` tests exercise the nine core commands of
`docs/tutorial-core-commands.md` in `ase`. They led to **seven fixes in three
skills**: `ase-check`, `ase-ship`, and `ase-explain`. Errors 1 to 5 were found in
the lifecycle `enterprise`, errors 6 and 7 in `team`.

- **Final run in `enterprise` (2026-12-23, Claude Opus 5.6):** 26 of 26 cases and 47 of 47 runs passed.
  21 cases ran twice; `build-branch`, `session-loop`, `tutorial-loop`,
  `tutorial-fleet`, and `tutorial-spec` ran once, for cost reasons.
- **Fixes of errors 1 to 5:** `ase` commits `414d3226` to `90365b9e` on `core-commands`
  ([rse/ase#203](https://github.com/rse/ase/pull/203)).

## Errors and Fixes

### 1. `/ase-check` did not show the review result

- **Error:** if the task plan had claims to prove, the review ran, but its
  verdict and findings were not shown. The user saw only the proof. This
  happened in all nine such sessions inspected before the fix.
- **Cause:** the review report is due at the end of the review skill, and got
  lost because the proof skill was started right away.
- **Fix:** a new last step prints the full review report after the proof. A
  first attempt, demanding the report *before* the proof, did not work.
- **Covered by:** `check-bug`, `check-branch`, `build-branch`, `session-loop`,
  `tutorial-loop`, `tutorial-fleet`
- **Commits:** `112fe7f5` (first attempt), `5103bc89`

### 2. `/ase-check --fix` recommended itself again

- **Error:** after all findings were fixed and verified, the hint still said to
  run `/ase-check --fix`.
- **Cause:** the hint depended on the verdict from *before* the fixes.
- **Fix:** the hint now points to `/ase-ship` if everything is fixed and
  verified, and to `/ase-fix <finding>` if something is left.
- **Covered by:** `check-fix`. Found by reading the transcript of a *passing*
  test, whose check was then tightened.
- **Commit:** `98fb3af7`

### 3. `/ase-check` ignored options without saying so

- **Error:** `--fix` and `--deep` do not apply to a change already committed on
  a branch. The warnings about this were sometimes missing.
- **Cause:** the warnings were due between other steps and got lost.
- **Fix:** one combined warning is printed at the end.
- **Covered by:** `check-branch` (first seen in `build-branch`)
- **Commits:** `98fb3af7` (first attempt, not sufficient), `112fe7f5`

### 4. `.ase/` alone counted as a change

- **Error:** in a project with nothing but an untracked `.ase/` directory,
  `/ase-check` did not report "nothing to check".
- **Cause:** `git status` was evaluated including ASE's own state. `/ase-ship`
  used the same condition.
- **Fix:** both commands now exclude `.ase/`.
- **Covered by:** `nothing-ase-only`
- **Commit:** `414d3226`

### 5. `/ase-explain` gave a misleading hint

- **Error:** `/ase-explain src/hello.js` ended with
  "run `/ase-fix src/hello.js`" instead of "run `/ase-fix <what>`".
- **Cause:** an internal placeholder was also called `what`, so it replaced the
  literal `<what>` in the hint.
- **Fix:** the internal placeholder is now called `subject`.
- **Covered by:** `tutorial-look`. Found by reading the transcript of a
  *passing* test, whose check was then tightened.
- **Commit:** `5103bc89`

The tutorial now shows the output of `/ase-check` in its new order
(`90365b9e`).

## Errors in the Lifecycle `team`

In `team`, the final status `IMPLEMENTED` means "built", and shipping does not
change it. So the core commands could not tell a shipped task from an unshipped
one. Nine cases `cases/core/team-*` cover this lifecycle; three of them failed
because of the following errors.

- **Final run (2026-12-23):** 24 of 24 cases and 31 of 31 runs passed: the nine
  `team` cases (seven twice, `team-session-loop` and `team-build-branch` once),
  and once each 15 `enterprise` cases as a regression check.
- **Fixes:** `ase` commits `5a4bed81` and `d2958a37`.

### 6. A shipped task was taken up again

- **Error:** after shipping a task and making a small `/ase-fix`, `/ase-check`
  proved the *old* task again and wrote into its plan. A second `/ase-ship`
  tried to integrate it again, and `/ase-tasks <id>` still recommended to check
  and ship it.
- **Fix:** `/ase-ship` tags the plan as `shipped` in this lifecycle, and the
  core commands treat such a task as finished (`ase-common-core.md`).
- **Covered by:** `team-fix-after-ship`, `team-shipped`
- **Note:** the first version of this fix made `/ase-ship` lose its "plan
  integrated" message. The re-run caught it; `d2958a37` corrects it.

### 7. `/ase-check` pointed to the wrong place after a rejection

- **Error:** for a defective change on a branch, the hint said to run
  `/ase-fix`, although the working copy does not contain the change. Extending
  the plan is no way out either, as a built plan is final in `team`.
- **Fix:** the hint now names the branch to switch to, and the steps back.
- **Covered by:** `team-check-reject`, which checks the hint, not the steps
  it describes.

## Error in the Test Harness

- **Error:** computing the diff of a project failed if the project ignores
  `.ase/`, which invalidated a test run.
- **Cause:** Git refuses to add a path which is named explicitly but ignored.
- **Fix:** all files are added first, then `.ase/` is removed from the index
  again (`src/ase-test-oracle.ts`, `ase-eval` commit `d195e57`).

## Still Open

- **Literal placeholder:** after a failed proof, `/ase-check` can print
  `/ase-fix <finding>` instead of naming the finding. This happened in both
  final `check-bug` runs, and no test catches it.
- **Duplicate report:** `/ase-check` can print the review verdict twice, as in
  one of the two final `check-bug` runs.
- **Failed proof on a branch in `enterprise`:** the hint still says
  `/ase-fix <finding>`, although the working copy does not contain the change.
  Fixed for `team` only.
- **Task list in `team`:** from reading `ase-task-list`, `/ase-tasks` without an
  id hides a built but unshipped task, as `IMPLEMENTED` counts as finished in
  this lifecycle. Neither tested nor fixed.
- **Other ways to ship in `team`:** only `/ase-ship` sets the tag `shipped`. A
  task delivered directly with `/ase-task-integrate` is still seen as unshipped.
