#!/usr/bin/env bash
##
##  run_uplift_test.sh -- run the ASE uplift benchmarks (see "uplift/README.md"):
##  "csvq" (the plain-Claude baseline arms one-shot and plan-mode of uplift/ plus
##  the ASE arm "flow/csvq-grill" of the regular cases) and the per-skill
##  benchmarks "implement", "dissect", "lint", "elicit", "handoff" (whose ASE arm
##  is the one of "elicit"), and "resume" (a baseline and an ASE arm each,
##  both in uplift/), under the same conditions, and print the comparison tables
##
##  Usage: ./run_uplift_test.sh [--bench csvq|implement|dissect|lint|elicit|handoff|resume|all[,...]]
##             [--force-model <model>] [harness options, e.g. --jobs=3]
##
##  A failing arm is an expected *result* of a benchmark, so the exit code is
##  the one of the csvq ASE arm (the regression) if it ran, else 0, except that
##  an infrastructure error resp. cost-ceiling stop (exit code 2 or above) of
##  any phase is propagated.
##

set -euo pipefail

#   operate from the directory of this script (the harness directory)
cd "$(dirname "$0")"

#   take options "--bench" and "--force-model" out of the passed-through harness options
forceModel=""
bench="all"
args=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --force-model )   forceModel="${2:?--force-model needs a model name}"; shift 2; continue ;;
        --force-model=* ) forceModel="${1#--force-model=}"; shift; continue ;;
        --bench )         bench="${2:?--bench needs a benchmark name}"; shift 2; continue ;;
        --bench=* )       bench="${1#--bench=}"; shift; continue ;;
    esac
    args+=("$1")
    shift
done
set -- ${args[@]+"${args[@]}"}
if [[ "$bench" == "all" ]]; then
    bench="csvq,implement,dissect,lint,elicit,handoff,resume"
fi
IFS=, read -r -a benches <<< "$bench"
for b in "${benches[@]}"; do
    case "$b" in
        csvq | implement | dissect | lint | elicit | handoff | resume ) ;;
        * ) echo "unknown benchmark \"$b\" (expected csvq, implement, dissect, lint, elicit, handoff, resume, or all)"; exit 2 ;;
    esac
done

#   force all models onto the given one
if [[ -n "$forceModel" ]]; then
    for var in ASE_TEST_SIM_FORCE ASE_TEST_MODEL ASE_TEST_JUDGE_MODEL ASE_TEST_SIM_MODEL \
        ANTHROPIC_MODEL ANTHROPIC_DEFAULT_OPUS_MODEL ANTHROPIC_DEFAULT_SONNET_MODEL ANTHROPIC_DEFAULT_HAIKU_MODEL; do
        export "$var=$forceModel"
    done
    echo "forcing all models to: $forceModel"
fi

#   warn about the costs and ask for confirmation
cat <<EOF
This runs the ASE uplift benchmark(s): ${benches[*]}

-   csvq:      a vague CSV-tool request, solved by one-shot Claude Code, by
               Claude Code plan mode, and by the ASE workflow (edit, grill,
               implement); 6 runs, roughly \$15-25
-   implement: a detailed task plan, implemented by plain Claude Code vs.
               ase-task-implement; 6 runs, roughly \$10-30
-   dissect:   a mixed change set, split into worktrees by plain Claude Code
               vs. ase-repo-dissect (worktree and sequential mode); 9 runs,
               roughly \$15-40
-   lint:      a module with seeded defects and decoys, linted and fixed by
               plain Claude Code vs. ase-code-lint; 6 runs, roughly \$10-30

All arms of a benchmark are judged black-box by the same hidden oracles.
The baseline arms run *without* the ASE plugin.

WARNING: the benchmarks run real agent sessions against the Anthropic API
(or the configured gateway). Failing arms are *expected* -- that is the
measurement.

EOF
read -r -p "Run the uplift benchmark(s) now? [y/N] " answer
if [[ "$answer" != "y" && "$answer" != "Y" ]]; then
    echo "aborted -- no tests were run"
    exit 0
fi

#   one results base, so all arms run under the same conditions and the
#   comparison references one invocation
results="results/uplift-$(date -u +%Y-%m-%dT%H-%M-%S)"
harness=( node --import tsx src/ase-test.ts )
rcAse=0
for b in "${benches[@]}"; do
    echo ""
    if [[ "$b" == "csvq" ]]; then
        #   the plain-Claude baseline arms (an exit code 1 is an expected benchmark
        #   result and must not stop the ASE arm), then the ASE arm (the regular
        #   regression case)
        echo "benchmark csvq: baseline arms (uplift: one-shot, plan-mode)"
        rc=0
        "${harness[@]}" --cases-dir uplift --results "$results/csvq/baseline" "$@" one-shot plan-mode || rc=$?
        if [[ $rc -ge 2 ]]; then
            echo "baseline arms stopped with an infrastructure error (exit code $rc) -- aborting"
            exit $rc
        fi
        echo ""
        echo "benchmark csvq: ASE arm (cases: flow/csvq-grill)"
        "${harness[@]}" --cases flow/csvq-grill --results "$results/csvq/ase" "$@" || rcAse=$?
        if [[ $rcAse -ge 2 ]]; then
            echo "ASE arm stopped with an infrastructure error (exit code $rcAse) -- aborting"
            exit $rcAse
        fi
    else
        #   both arms of a per-skill benchmark in one invocation
        echo "benchmark $b: baseline and ASE arm (uplift: $b/*)"
        rc=0
        "${harness[@]}" --cases-dir uplift --results "$results/$b" "$@" "$b/*" || rc=$?
        if [[ $rc -ge 2 ]]; then
            echo "benchmark $b stopped with an infrastructure error (exit code $rc) -- aborting"
            exit $rc
        fi
    fi
done

#   the comparison tables
echo ""
echo "comparison"
node --import tsx uplift/compare.mts "$results"
exit $rcAse
