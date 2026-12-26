Slim Agents for `ase agent fleet`
=================================

Date: 2026-12-25. Model of all runs: `claude-opus-5-6`, Claude Code 2.1.358.
ASE: 2.2.2 (`7bc66e75`) plus the branch `lean-fleet`.

> **Names:** During the measurements, the slim agents were called *lean*, and were definition
> files in `.ase/agents/` (`lean-implementer`, `lean-prover`, `lean-integrator`). Since then
> they are part of ASE as `slim-implementer`, `slim-qualifier`, and `slim-integrator` (branch
> `slim-fleet`), with the same prompts plus one safety rule. "Built-in" means the agents
> `implementer`, `qualifier`, and `integrator` here. The raw data keeps the old names.

> **Update of 2026-12-26:** A much larger test, an SQL database from seven tasks, is in
> [`REPORT-SLIM-FLEET-BIG.md`](REPORT-SLIM-FLEET-BIG.md). The proposals 1 and 2 below are
> implemented on the branch `fleet-engine-fixes` since then. The numbers here were measured
> before, without any change of `tool/`.

## Result

The fleet can take a released plan, implement it, **prove** it, and call the
user only with a concrete question. Compared with the built-in agents on the
same tasks:

-   **Cost:** 68% less on the large task ($4.15 to $1.31), 83% and 84% less on the two small ones.
-   **Time:** 53% less on the large task (6.6 to 3.1 minutes), 70% and 74% less on the small ones.
-   **Quality:** no hidden test lost (all 9 slim and all 9 built-in runs passed every test).
-   **Defects:** a seeded defect was found and fixed in 3 of 3 slim runs. The
    built-in agents merged it in 2 of 3 runs, and stopped in the other one.
-   **Upstream:** nothing in `tool/` or `plugin/` had to change for these results.
    The agents were 510 lines of agent definitions in `.ase/agents/` when measured. But one gap of
    the engine had to be closed before relying on "it calls the user if needed":
    see proposals 1 and 2, which are implemented by now.

Without the merge step (the default end), the saving on the large task is
smaller: 65% of the cost and 57% of the time (one run each). The built-in
integrator alone costs about $1.20 per task, and the slim one next to nothing.

## What an Agent Needs After the Plan

| Need | Built-in fleet | Slim fleet |
|---|---|---|
| Claim a task, own branch, commit, change set on the task | yes (engine) | same engine, unchanged |
| Implement the plan | skill `ase-task-implement` | short prompt with the plan in it |
| Prove the result | no, `qualifier` only reviews the diff | every claim executed in a fresh session, with evidence |
| Repair after a failed check | no, task ends in `DECLINED` | back to the implementer with the evidence, at most 2 times |
| Call the user | no, task stops in a failure state | one question attached, task assigned to the user, optional `notify` command |
| Progress on the task board | status, tags, log | the same, plus ticked plan points, proof, and question |
| Merge | skill `ase-task-integrate` | optional, plain Git, model only for conflicts |

What was left out: the dialog, the option parsing, the output templates, and
the imported meta files of the skills. They serve a user in a session, and an
agent has none.

## How It Works

```
PLANNED -> IMPLEMENTING -> IMPLEMENTED -> QUALIFYING -> QUALIFIED [-> INTEGRATING -> INTEGRATED]
   ^            |                             |                            |
   |            v                             |                            v
   |         STALLED (question)               |                        DEFERRED (question)
   +---------------- refuted, up to 2 times --+
                                              +--> DECLINED (question)
```

-   **`slim-implementer`** gets the plan in its prompt, and on a retry also the
    evidence. It ends with `BLOCKED: <question>` only if the plan contradicts
    itself, or something is missing. The engine sets the status from its verdict.
-   **`slim-qualifier`** works in a detached worktree. The engine hook refuses the
    verdict `PROVEN` if a point failed, or if any claim has no evidence, so the
    model cannot simply assert success.
-   **`slim-integrator`** is the switch for auto-merge: with its section in
    `fleet.yaml` the task ends in `INTEGRATED`, without it in `QUALIFIED`.

Only agents are affected. The skills of an interactive session are unchanged.
Usage and a sample `fleet.yaml`: `docs/slim-fleet.md` of `ase`.

## Numbers

Three runs each, one at a time, auto-merge on. The slim agents were changed after
the first comparison (see "Two Versions"), so their numbers come from a second
round about an hour after the built-in ones, on the same machine and model. Mean, and in
brackets the lowest and highest run. "Time" is the work of the fleet, without the
setup of the sandbox.

| Case | Agents | Tests passed | Cost | Time (min) |
|---|---|---|---|---|
| `expenses-fleet` (33 points) | built-in | 32/32, 3 of 3 runs | $4.15 [4.04-4.22] | 6.6 [6.2-6.9] |
| | slim | 32/32, 3 of 3 runs | **$1.31** [0.97-1.91] | **3.1** [2.4-4.5] |
| `fibonacci-fleet` | built-in | 13/13, 3 of 3 runs | $2.87 [2.81-2.94] | 3.0 [2.5-3.5] |
| | slim | 13/13, 3 of 3 runs | **$0.49** [0.44-0.58] | **0.9** [0.7-1.0] |
| `wordcount-python` | built-in | 12/12, 3 of 3 runs | $2.98 [2.97-2.98] | 2.9 [2.8-3.0] |
| | slim | 12/12, 3 of 3 runs | **$0.49** [0.47-0.51] | **0.8** [0.7-0.8] |

The most expensive slim run is always far below the cheapest built-in one. The run
for $1.91 is one with a retry: the prover found that absurdly large budget numbers
(like `1e99999999999999999999`) ended in a traceback instead of the error line the
plan demands. That is a real violation, but a rare one, and no hidden test covers
it. The repair and the second proof cost about $0.83. Without a retry, the slim
runs cost $0.97 and $1.06.

### Where the Saving Comes From (`expenses-fleet`, Means)

| Step | Built-in | Slim |
|---|---|---|
| Implement | $1.97, 281 s, 17.3 turns, 35.6k tokens | $0.76, 124 s, 4.7 turns, 15.6k tokens |
| Check | $0.89, 57 s, 7.0 turns, 5.9k tokens | $0.55, 54 s, 3.7 turns, 5.0k tokens |
| Merge | $1.29, 54 s, 15.3 turns, 5.5k tokens | below $0.01, 3 s, 1 turn |

The slim means include the retry.

-   Fewer turns: the plan is in the prompt, so no turn is spent on loading,
    option parsing, and status output, and each turn re-reads the context.
-   Less output: no templates, and only a short final answer.
-   The merge needs no model as long as there is no conflict.

### Default End Without a Merge (`expenses-fleet`, One Run Each)

| Agents | End | Cost | Time |
|---|---|---|---|
| built-in | `QUALIFIED`, 32/32 | $2.80 | 5.5 min |
| slim | `QUALIFIED`, 32/32 | $0.98 | 2.3 min |

### A Defect in the Change Set (`defect-fleet`, Three Runs Each)

The task starts with a finished change set that has one defect: duplicates are
compared case-sensitively, against the plan. The tests of the change set pass.

| Agents | Run 1 | Run 2 | Run 3 | Mean cost |
|---|---|---|---|---|
| built-in | stopped (`DECLINED`) | **defect merged** (31/32) | **defect merged** (31/32) | $1.73 |
| slim | fixed, merged (32/32) | fixed, merged (32/32) | fixed, merged (32/32) | $1.05 |

In built-in run 3, the review even looked at the defective line, and
reported it as a cosmetic redundancy (severity LOW). The slim prover executed
the point and saw `20.00` instead of `10.00`. The mean cost of the built-in
agents includes the run that stopped early ($0.92).

### A Plan Nobody Can Implement (`impossible-fleet`, Three Runs Each)

| Agents | End | Question to the user | Cost |
|---|---|---|---|
| built-in | 2 times `STALLED`, 1 time implemented and then `DECLINED` | never | $1.84 (run 3; unknown for the others) |
| slim | 3 times `STALLED` | 3 of 3 | $0.18 each, 13 s |

The question of a slim run: *"Should players with equal scores share a rank (as in
CON "Ties"), or should every player get a unique rank (as in DOM "Unique Ranks")?"*

The test driver ends the fleet once the task is parked. So built-in runs 1 and 2
were cut off in their last turn: their cost is unknown, and an explanation in
their final answer would only be in the log.

### The Whole Way of the User

`run_agent_handoff_test.sh` runs `/ase-plan --fleet <change>` in a session, and then
only the fleet. It uses an ASE with the core commands of pull request #203.

| Step | Cost | Time |
|---|---|---|
| `/ase-plan --fleet` | $2.88 | 102 s |
| slim fleet, to `QUALIFIED` | $0.47 | 30 s |

This was measured before `/ase-plan --fleet` was replaced by two commands, `/ase-plan` and `/ase-fleet`.
The script now runs these two: $2.12 and 96 s for the plan, $1.33 and 64 s for the handover, and 87 s for the fleet,
including a review.

This is one successful run of the final version. The plan is now the expensive
part. Two earlier attempts did not count: in the first, my test configuration was
wrong. The second ended in `STALLED`, and led to the change described next.

### Two Versions of the Slim Agents

In the first version, the implementer set its status itself by calling `ase`. In
the handoff test it did so inside its worktree, which created an `.ase` directory
there. The project ignores `.ase/`, so the `git add` of the engine failed, and the
change was never committed. The prover noticed the missing change and refused it,
but the task was then parked without a question. Now the implementer does not call
`ase` at all, and the engine sets the status from its verdict.

The first version had passed all 9 comparison runs as well, with mean costs of $1.04,
$0.49, and $0.51 and times of 2.7, 1.1, and 0.8 minutes, none with a retry. So the
difference on `expenses-fleet` comes from the one retry, not from the new version.

### Without Tokens

`run_agent_fake_test.sh` runs eleven paths of the control flow with a stand-in for
the agent tool in about 60 seconds: success, no merge, retry, merge conflict,
retries used up, question, proof without evidence, crash, an ignored `.ase`
directory, a failed commit, and a backlog of seven tasks. All pass.

## Changes Proposed for Upstream

The first two close real gaps. The others are improvements.

1.  **Done: fix `git add` in projects which ignore `.ase/`.** The engine runs
    `git add --all -- . ':(exclude).ase'` (`tool/src/ase-agent-runtime-workspace.ts:469`
    and `:591`, and the paths in `ase-agent-runtime-exec.ts:340`). If the worktree
    contains an `.ase` directory, and `.gitignore` lists `.ase/`, Git exits with 1,
    and the change set is not committed. From the code, this also affects the
    built-in agents, but it was not reproduced with them. Fix: add the exclusion only
    if `git check-ignore -q .ase` says it is not ignored. The scenario
    `--case fibonacci-fleet --agents slim --fake ignored` failed before, and passes now.
2.  **Done: let the engine ask the user, also if it fails itself.** If the claim, the
    preparation, or the commit fails in the engine, the hook `settle` does not run.
    The task is parked, but nobody gets a question. The slim agents cannot fix this
    from outside. Proposal: always run `settle`, with the reason of the failure.
3.  **Done: ship the slim agents with ASE** (branch `slim-fleet`), selected by their names in
    `.ase/fleet.yaml`. Before, every project had to copy the definition files.
4.  **Make "back to the implementer" and "ask the user" settings of a definition**
    (`retries`, `escalate-to`, `notify`). Then the built-in agents profit as well.
5.  **Allow a step without the agent tool.** The engine refuses an empty fan-out
    (`tool/src/ase-agent-runtime-defined.ts:103`), so a finished merge still has
    to start a tiny Haiku session.
6.  **Do not log the whole prompt.** The line `running: ...`
    (`tool/src/ase-agent-runtime.ts:365`) contains the prompt, and lands in the
    `agent` attachment of the task. The task file of `expenses` has 77-81 KB (133 KB
    with a retry), against 60-64 KB with the built-in agents.
7.  **Allow an effort level per agent.** The call of the agent tool
    (`tool/src/ase-agent-runtime-tool.ts:44`) passes a model, but no `--effort`.
    The gain is not measured.
8.  **Load less of ASE into agent sessions.** A session that only answers "OK" has
    19k tokens of context without the ASE plugin, and 37k with it. Turning all
    skills off saves only 5k, so most of it has other sources, presumably the hooks
    and the MCP tools. One measurement each.

Relation to pull request #171 (minimal `ase-code-edit` and `ase-task-implement`):
it stays useful for interactive sessions, and the slim agents do not depend on it.
A fleet with the built-in agents on top of #171 was not measured.

## Limits

-   **Few runs, small programs.** Three runs per case, one model, Python tasks of up
    to 33 points. One retry already moves a mean by 25%. A large existing code base was not tested.
-   **The task `expenses` is known to the project:** it comes from the `uplift`
    benchmark, where the minimal skills of #171 were compared before.
-   **One kind of defect.** The seeded case shows that execution finds what a review
    missed. It does not say how many defects are found in general.
-   **Setup:** task lifecycle `enterprise`, and a `branch:` changeset. With a
    `worktree` changeset, only `parallel: 1` works, and without automatic retry.
    Only `branch:` was tested.
-   **A failure of the engine itself** parked the task without a question (proposal 2, fixed since).
-   **Harmless findings cost money:** the prover can send a task back for an exotic
    edge case. The parameter `retries` limits this.
-   **A target that moved on:** if other work was merged since the proof, the
    combination is not proven again.
-   **Problems on the way:** the pilot of `expenses-fleet` was wrongly parked, as a
    claim titled "CLI Tests" was not recognized in the proof. This was fixed before
    the comparison, and the pilot is not in the numbers.

## Repeat It

```sh
./run_agent_fake_test.sh                                                          # no tokens
node agent/ase-agent-test.mts --case expenses-fleet --agents builtin --max-cost-usd 20
node agent/ase-agent-test.mts --case expenses-fleet --agents slim
node agent/ase-agent-test.mts --case expenses-fleet --agents slim --no-merge
node agent/ase-agent-test.mts --case defect-fleet     --agents slim
node agent/ase-agent-test.mts --case impossible-fleet --agents slim
./run_agent_handoff_test.sh <ase-root with the core commands>
```

The raw data is in `results/agent-2026-12-25T*/` (`result.json`, `fleet.log`,
`task.md`), with a label in
`result.json`: `main` and `second` for the built-in agents and the first version of
the slim ones, and `final` for the numbers above. The directory
is not part of the repository.

Cost of all runs for this report, including the pilots and repeated runs: about $75
of the $200 budget. The unknown cost of the two cut-off built-in runs is not included.
