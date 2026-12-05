/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

import * as crypto from "node:crypto"
import * as fs     from "node:fs"
import * as os     from "node:os"
import * as path   from "node:path"

import { Command } from "commander"
import picomatch   from "picomatch"
import chalk       from "chalk"
import { execa }   from "execa"

import { caseDiscover }                    from "./ase-test-case.js"
import type { TestCase }                   from "./ase-test-case.js"
import { sandboxCreate, sandboxTeardown, sandboxSpecProbe, FixtureError, harnessRoot, repoRoot, credentialsFile, credentialsExpiry } from "./ase-test-sandbox.js"
import type { Sandbox }                    from "./ase-test-sandbox.js"
import { runSession, liveAborts, sessionInterrupt } from "./ase-test-session.js"
import type { SessionResult }              from "./ase-test-session.js"
import { simulatorCreate }                 from "./ase-test-simulator.js"
import { transcriptOpen, transcriptFinish } from "./ase-test-transcript.js"
import type { StageOutcome }               from "./ase-test-transcript.js"
import { oraclesRun, changesetDiff, skillSpoke } from "./ase-test-oracle.js"
import type { OracleResult }               from "./ase-test-oracle.js"
import { describeCase }                    from "./ase-test-describe.js"
import { reportRun, reportStage, reportSummary, summaryWrite, caseAggregate, GATEWAY_FAILURE, AUTH_FAILURE } from "./ase-test-report.js"
import type { RunOutcome, CaseOutcome, InfraKind } from "./ase-test-report.js"
import { llmSpend }                        from "./ase-test-llm.js"
import { JudgeMalfunction }                from "./ase-test-judge.js"
import { pricingRate }                     from "./ase-test-pricing.js"
import { outageConfigure, outageMark, outageReset, outageWait, pause, slowConfirmed, authMark, authLost } from "./ase-test-outage.js"
import type { CostBasis }                  from "./ase-test-pricing.js"

/*  the CLI of the skill test harness  */
const program = new Command()
program
    .name("ase-test")
    .description("ASE Skill Test Harness")
    .argument("[globs...]", "case name globs to run (default: all cases)")
    .option("-c, --cases <glob...>", "case name globs to run (for \"npm start test\", " +
        "whose positional words stx consumes as task names)")
    .option("-C, --cases-dir <dir>", "cases directory, relative to the harness root " +
        "(e.g. \"uplift\" for the uplift benchmark)", "cases")
    .option("-j, --jobs <n>", "number of parallel runs (default: $ASE_TEST_JOBS, else 4)")
    .option("-l, --list", "list the discovered cases and exit", false)
    .option("-d, --describe", "describe the matched cases (input, fixture, simulator, oracles) and exit", false)
    .option("-k, --keep", "keep the sandboxes of all runs", false)
    .option("-K, --keep-failed", "keep the sandboxes of failed runs", false)
    .option("-m, --max-cost-usd <n>", "global cost ceiling in USD " +
        "(default: the summed budgets of the scheduled cases + 10%)")
    .option("-b, --budget-factor <n>", "factor applied to the per-run budgets of all cases " +
        "(default: $ASE_TEST_BUDGET_FACTOR, else 1)")
    .option("-t, --time-factor <n>", "factor applied to the timeouts of all cases and stages " +
        "(default: $ASE_TEST_TIME_FACTOR, else 1)")
    .option("--allow-stale", "run even if the tool build is older than its sources", false)
    .option("--tool-search <mode>", "\"off\" loads all MCP tool schemas upfront instead of " +
        "deferring them behind \"ToolSearch\" (default: $ASE_TEST_TOOL_SEARCH, else \"on\")")
    .option("-r, --results <dir>", "results directory (default: results/<timestamp>)")
    .option("--resume <dir>", "resume an earlier results directory: re-run only its skipped " +
        "runs and the runs lost to a lost agent tool login, into the same directory")
    .option("--llm <file>", "env-file profile for an Anthropic-compatible " +
        "gateway (default: $ASE_TEST_LLM)")
    .parse(process.argv)
const opts  = program.opts()
const globs = [ ...program.args, ...(opts.cases ?? []) ]

/*  optionally load an LLM gateway profile: an env file routing the harness and its
    sandboxed sessions to an Anthropic-compatible endpoint (e.g. a LiteLLM proxy in
    front of a local model) -- already exported variables take precedence  */
const llmProfile = opts.llm ?? process.env.ASE_TEST_LLM
if (llmProfile !== undefined && llmProfile !== "") {
    const file = path.resolve(llmProfile)
    if (!fs.existsSync(file)) {
        console.error(chalk.red(`LLM gateway profile not found: ${file}`))
        process.exit(2)
    }
    process.loadEnvFile(file)
}

/*  the tool search mode of the sessions (read by the sandbox environment)  */
if (opts.toolSearch !== undefined) {
    if (opts.toolSearch !== "on" && opts.toolSearch !== "off") {
        console.error(chalk.red(`invalid --tool-search value: "${opts.toolSearch}" (expected "on" or "off")`))
        process.exit(2)
    }
    process.env.ASE_TEST_TOOL_SEARCH = opts.toolSearch
}

/*  discover and filter the cases  */
const casesDir = path.join(harnessRoot, opts.casesDir)
let cases = caseDiscover(casesDir)
if (globs.length > 0) {
    const matchers = globs.map((glob) => picomatch(glob))
    cases = cases.filter((caze) => matchers.some((matches) => matches(caze.name)))
}
if (opts.list) {
    for (const caze of cases)
        console.log(`${caze.name} ` + chalk.dim(`(runs: ${caze.runs}, minPass: ${caze.minPass}, ` +
            `${caze.staged ? `staged/${caze.stages.length}` :
                (caze.turns !== null ? `interactive/${caze.turns.simulator}` : "single-shot")})`))
    process.exit(0)
}
if (cases.length === 0) {
    console.error(chalk.red("no test cases matched"))
    process.exit(1)
}
if (opts.describe) {
    console.log(cases.map((caze) => describeCase(caze)).join("\n\n"))
    process.exit(0)
}

/*  preflight: the fully built tool (the "ase" CLI of the plugin MCP server) and credentials,
    where the Vite-built web board client is the artifact of the last build stage (the
    service crash-loops on its absence, so "dst/ase.js" alone proves too little)  */
for (const file of [ "dst/ase.js", "dst/ase-task-board-web-client.html" ])
    if (!fs.existsSync(path.join(repoRoot, "tool", file))) {
        console.error(chalk.red(`tool is not fully built ("tool/${file}" missing) -- run: cd ../tool && npm start build`))
        process.exit(2)
    }

/*  preflight: the tool build must not be older than its sources, as the plugin is
    loaded from the working copy while its MCP server runs the built "dst/" code  */
const newestMtime = (dir: string): number =>
    fs.readdirSync(dir, { withFileTypes: true }).reduce((max, entry) => Math.max(max,
        entry.isDirectory() ? newestMtime(path.join(dir, entry.name)) :
            fs.statSync(path.join(dir, entry.name)).mtimeMs), 0)
const toolBuilt = fs.statSync(path.join(repoRoot, "tool", "dst", "ase.js")).mtime
if (newestMtime(path.join(repoRoot, "tool", "src")) > toolBuilt.getTime() && !(opts.allowStale as boolean)) {
    console.error(chalk.red("tool build is stale (tool/src newer than tool/dst) -- " +
        "run: cd ../tool && npm start build (or pass --allow-stale)"))
    process.exit(2)
}
/*  preflight: the plugin files generated by its build, as the skills include them
    via "@" references, which silently resolve to nothing when they are missing  */
const generated = [ "skills/ase-help-intent/data.md", "meta/ase-format-specbook.md", "meta/ase-format-specbook.yaml" ]
const missing   = generated.filter((file) => !fs.existsSync(path.join(repoRoot, "plugin", file)))
const helpMtime = fs.readdirSync(path.join(repoRoot, "plugin", "skills"))
    .map((name) => path.join(repoRoot, "plugin", "skills", name, "help.md"))
    .filter((file) => fs.existsSync(file))
    .reduce((max, file) => Math.max(max, fs.statSync(file).mtimeMs), 0)
if (missing.length > 0 || fs.statSync(path.join(repoRoot, "plugin", generated[0])).mtimeMs < helpMtime) {
    console.error(chalk.red(`plugin is not built (${missing.length > 0 ? `missing: ${missing.join(", ")}` :
        "\"data.md\" older than the skill manual pages"}) -- run: cd ../plugin && npm start build`))
    process.exit(2)
}

/*  preflight resp. postflight: the ASE working copy under test must be pristine,
    as the sessions load the plugin from it (a modified plugin falsifies all runs)  */
const pluginDirt = async (): Promise<string[]> => {
    const { stdout, exitCode } = await execa("git", [ "status", "--porcelain", "--", "plugin", "tool/plugin" ],
        { cwd: repoRoot, reject: false })
    return exitCode === 0 ? (stdout ?? "").split("\n").filter((line) => line.trim() !== "") : []
}
const pluginDirty = await pluginDirt()
if (pluginDirty.length > 0) {
    console.error(chalk.red("the ASE working copy under test is modified:\n" +
        pluginDirty.map((line) => `    ${line}`).join("\n") + "\n" +
        "-- restore it (e.g. git -C .. checkout -- <files>) and rebuild the plugin and the tool"))
    process.exit(2)
}

/*  preflight: SpecBook must load in a sandbox (its native addon refuses caches with
    an ancestor writable by other users, which fails "ase spec" and all SpecBook tools)  */
const specProbe = await sandboxSpecProbe()
if (specProbe !== "") {
    console.error(chalk.red(`SpecBook does not load in a sandbox: ${specProbe}`))
    process.exit(2)
}

/*  preflight: the expiry of the agent tool login (a gateway token running out
    during the batch fails all later runs, as no sandbox can re-login)  */
const authExpiresAt = credentialsExpiry(credentialsFile)
if (authExpiresAt > 0 && authExpiresAt - Date.now() < 4 * 60 * 60 * 1000)
    console.log(chalk.yellow(`⚠ the agent tool login expires at ${new Date(authExpiresAt).toISOString()} ` +
        "-- a batch running beyond it fails with a lost login (consider a re-login first)"))

if (process.env.ANTHROPIC_API_KEY === undefined
    && process.env.CLAUDE_CODE_OAUTH_TOKEN === undefined
    && !fs.existsSync(path.join(process.env.HOME ?? "", ".claude", ".credentials.json"))) {
    console.error(chalk.red("no agent tool credentials found: set ANTHROPIC_API_KEY or CLAUDE_CODE_OAUTH_TOKEN"))
    process.exit(2)
}
if (cases.some((caze) => caze.oracles.some((oracle) => "suite" in oracle))
    && (await execa("python3", [ "--version" ], { reject: false })).failed) {
    console.error(chalk.red("no \"python3\" found in $PATH, but required by the \"suite\" oracle"))
    process.exit(2)
}

/*  the results directory of this harness invocation  */
type ResumeSummary = {
    meta:     Record<string, string>
    totalUsd: number
    sideUsd:  number
    cases:    { name: string, runs: RunOutcome[] }[]
}
let resumed: ResumeSummary | null = null
if (opts.resume !== undefined) {
    try {
        resumed = JSON.parse(fs.readFileSync(path.join(path.resolve(opts.resume as string), "summary.json"), "utf8")) as ResumeSummary
    }
    catch (err) {
        console.error(chalk.red(`cannot resume "${opts.resume}": ${err instanceof Error ? err.message : String(err)}`))
        process.exit(2)
    }

    /*  a resumed batch keeps all its cases (the summary is rewritten as a whole),
        while the case globs only narrow down which of its runs are run again  */
    const names = new Set(resumed!.cases.map((caze) => caze.name))
    cases = caseDiscover(casesDir).filter((caze) => names.has(caze.name))
    if ((resumed!.meta.model ?? "") !== (process.env.ASE_TEST_MODEL ?? "(account default)")) {
        console.error(chalk.red(`cannot resume "${opts.resume}": it ran model "${resumed!.meta.model}", ` +
            `not "${process.env.ASE_TEST_MODEL ?? "(account default)"}"`))
        process.exit(2)
    }
}
const timestamp  = resumed !== null ? (resumed.meta.timestamp ?? "") :
    new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19)
const resultsDir = resumed !== null ? path.resolve(opts.resume as string) :
    opts.results !== undefined ? path.resolve(opts.results) : path.join(harnessRoot, "results", timestamp)

/*  the global budget state and the parallelism, where the jobs default is resolved
    only here, after the LLM gateway profile could set "ASE_TEST_JOBS" (non-numeric
    values must never silently disable the ceiling or starve the worker pool)  */
const maxCostUsd = opts.maxCostUsd !== undefined ? Number(opts.maxCostUsd) : null
const jobsValue  = opts.jobs ?? process.env.ASE_TEST_JOBS ?? "4"
const jobs       = Number(jobsValue)
if (maxCostUsd !== null && (!Number.isFinite(maxCostUsd) || maxCostUsd <= 0)) {
    console.error(chalk.red(`invalid --max-cost-usd value: "${opts.maxCostUsd}"`))
    process.exit(2)
}
if (!Number.isInteger(jobs) || jobs < 1) {
    console.error(chalk.red(`invalid --jobs resp. $ASE_TEST_JOBS value: "${jobsValue}"`))
    process.exit(2)
}

/*  scale the per-run budgets, e.g. for gateway models without prompt caching,
    whose every turn re-sends the full context at the full input price  */
const budgetValue  = opts.budgetFactor ?? process.env.ASE_TEST_BUDGET_FACTOR ?? "1"
const budgetFactor = Number(budgetValue)
if (!Number.isFinite(budgetFactor) || budgetFactor <= 0) {
    console.error(chalk.red(`invalid --budget-factor resp. $ASE_TEST_BUDGET_FACTOR value: "${budgetValue}"`))
    process.exit(2)
}
const timeValue  = opts.timeFactor ?? process.env.ASE_TEST_TIME_FACTOR ?? "1"
const timeFactor = Number(timeValue)
if (!Number.isFinite(timeFactor) || timeFactor <= 0) {
    console.error(chalk.red(`invalid --time-factor resp. $ASE_TEST_TIME_FACTOR value: "${timeValue}"`))
    process.exit(2)
}

/*  the time factor also scales the ping-only stall limit of the sessions  */
process.env.ASE_TEST_TIME_FACTOR = String(timeFactor)
for (const caze of cases) {
    caze.maxUsd     *= budgetFactor
    caze.timeoutSec  = Math.round(caze.timeoutSec * timeFactor)
    for (const stage of caze.stages) {
        stage.maxUsd     *= budgetFactor
        stage.timeoutSec  = Math.round(stage.timeoutSec * timeFactor)
    }
}

/*  preflight: a gateway model the agent tool cannot price is booked at its
    fallback prices, unless the pricing table knows its real prices  */
const testModel = process.env.ASE_TEST_MODEL ?? ""
if (testModel !== "" && !/anthropic\.claude|^claude-/.test(testModel) && pricingRate(testModel) === null)
    console.log(chalk.yellow(`⚠ model "${testModel}" has no entry in "etc/pricing.yaml" -- ` +
        "its costs may be fallback-priced (\"unpriced\") and the budgets and ceiling unreliable"))

/*  the global ceiling: an explicit --max-cost-usd scales with the per-run budgets,
    so the scaled budgets of a few slow or failed runs cannot alone exhaust an
    unscaled ceiling; the default is the summed (already scaled) budgets of the
    scheduled cases plus 10% headroom for retried attempts, so the ceiling grows
    with the suite and stays a guard against runaway costs only  */
const ceilingUsd = maxCostUsd !== null ? maxCostUsd * budgetFactor :
    Math.ceil(cases.reduce((sum, caze) => sum + caze.maxUsd * caze.runs, 0) * 1.1)
console.log(chalk.dim(`cost ceiling: $${ceilingUsd.toFixed(2)} ` +
    `(${maxCostUsd !== null ? "from --max-cost-usd" : `auto from ${cases.length} case(s)`})`))

/*  the money actually booked against the ceiling, and the reason why scheduling
    stopped ("" while it did not, so the string doubles as the stop flag)  */
let totalUsd = resumed !== null ? Math.max(0, resumed.totalUsd - resumed.sideUsd) : 0
let aborted  = ""

/*  the spend booked against the ceiling: the sessions plus the simulator and judge completions  */
const spentUsd = (): number => totalUsd + llmSpend.usd

/*  the booking of a session cost against the ceiling: an accurate cost as-is, a
    session which never produced an assistant message (e.g. a crash while loading
    the gateway settings) at its (zero) lower bound, and any other inaccurate cost
    (timeout, stall, or crash mid-session) at the mean accurate cost so far, which
    is capped by the budget and falls back to it as long as no mean exists  */
let accurateUsd   = 0
let accurateCount = 0
const bookCost = (result: SessionResult, maxUsd: number): number => {
    if (result.costAccurate) {
        accurateUsd   += result.costUsd
        accurateCount += 1
        return result.costUsd
    }
    if (!result.messages.some((msg) => msg.type === "assistant"))
        return result.costUsd
    const estimate = accurateCount > 0 ? accurateUsd / accurateCount : maxUsd
    return Math.min(maxUsd, Math.max(result.costUsd, estimate))
}

/*  the consecutive infrastructure errors (e.g. during a gateway outage), which
    make the workers back off before scheduling further runs  */
let infraStreak = 0

/*  the number of existing attempt directories per resumed run ("<case>#<run>"),
    so the attempts of a resumed run never overwrite the earlier artifacts  */
const attemptBase = new Map<string, number>()

/*  the gateway outage state, shared through a file by all runners of a launcher
    (and else private to this runner), with pauses ending early on an abort  */
const outageFile   = process.env.ASE_TEST_OUTAGE_FILE ?? path.join(resultsDir, ".outage")
const outageShared = process.env.ASE_TEST_OUTAGE_FILE !== undefined
if (!outageShared)
    fs.rmSync(outageFile, { force: true })
outageConfigure(outageFile, () => aborted !== "")

/*  whether a session ended (timeout, stall, or turn cap) while the agent tool
    itself was retrying failed API calls (e.g. HTTP 504 of the gateway): such
    an end says nothing about the model, unlike an end long after a retry  */
const GATEWAY_RETRY_WINDOW_MS = 180 * 1000
const endedInApiRetries = (r: SessionResult): boolean =>
    (r.timedOut || r.stalled || r.stopReason === "error_max_turns") && r.lastApiRetryAt > 0
    && Date.now() - r.lastApiRetryAt <= GATEWAY_RETRY_WINDOW_MS

/*  the gateway cause of a session end, if any: the agent tool's own API retries,
    resp. a slow stream confirmed by other sessions as a gateway slowdown, resp.
    a sub-agent silent for minutes while other sessions are slow, too (a timeout
    or stall then says nothing about the model either, as the SDK streams nothing
    of a sub-agent, whose hanging request looks exactly like this)  */
const SUB_SILENT_SEC = 120
const gatewayEnd = (r: SessionResult): string | null =>
    endedInApiRetries(r) ? `ended amid API retries (${r.apiRetries}x, last: ${r.apiRetryText})` :
        (r.timedOut || r.stalled) && r.slowStream ? `ended in a gateway slowdown (${r.slowCps.toFixed(1)} chars/s)` :
            (r.timedOut || r.stalled) && r.subSilentSec >= SUB_SILENT_SEC && slowConfirmed(Date.now() - 10 * 60 * 1000) ?
                `ended in a gateway slowdown (sub-agent silent ${r.subSilentSec}s)` :
                null

/*  the number of "ase_task_save" calls of one session beyond which it is
    considered a save loop (diagnostic only)  */
const SAVE_LOOP_MAX = 5

/*  the last message of a stage as the argument text of a later stage: without
    the ASE status lines (skill started/finished, options, hints) and the frame
    lines of dialog boxes, which only blow up the arguments and differ per model  */
const stageText = (text: string): string =>
    text.split("\n")
        .filter((line) => !/^\s*(?:⧉ \*\*ASE\*\*|[╭╰])/.test(line))
        .join("\n")
        .replace(/\n{3,}/g, "\n\n")
        .trim()

/*  the cases whose fixture setup failed (with the failure), whose remaining runs are skipped  */
const fixtureFailed = new Map<string, string>()

/*  execute one attempt of one run of a case, containing every failure (a throw
    escaping here would reject the whole worker pool and lose all results)  */
const executeAttempt = async (caze: TestCase, run: number, attempt: number):
Promise<{ outcome: RunOutcome, retry: boolean }> => {
    const started = Date.now()
    const outcome: RunOutcome = {
        run, outcome: "fail", costUsd: 0, bookedUsd: 0, costBasis: "", durationMs: 0,
        failure: "", infraKind: "", artifacts: "", model: "", oracles: []
    }
    let retry   = false
    let sandbox: Sandbox | null = null
    let keep    = opts.keep as boolean
    let session: SessionResult[] = []
    try {
        const transcript  = transcriptOpen(resultsDir, caze, run, attempt + (attemptBase.get(`${caze.name}#${run}`) ?? 0))
        outcome.artifacts = transcript.dir
        sandbox           = await sandboxCreate(caze, run)

        /*  run the stages one after the other in the shared sandbox (a single-skill
            case is the degenerate one-stage case), where the arguments of a stage
            receive the last messages of the earlier stages, the diagnostic oracles of
            a stage are evaluated right after it, and an errored stage of a staged case
            skips all remaining stages  */
        const results:     SessionResult[] = []
        session = results
        const stages:      StageOutcome[]  = []
        const diagnostics: OracleResult[]  = []
        const label = `${caze.name} run ${run}${attempt === 2 ? " (retry)" : attempt > 2 ? ` (retry ${attempt - 1})` : ""}`
        for (const [ index, stage ] of caze.stages.entries()) {
            const args      = !caze.staged ? stage.args :
                stage.args.replace(/\{\{stage(\d+)\.lastMessage\}\}/g, (_m, n: string) => stageText(results[Number(n) - 1].lastText))
            const simulator = simulatorCreate(stage, sandbox)
            const begin     = Date.now()
            if (caze.staged)
                reportStage(label, index + 1, caze.stages.length, stage.skill)
            const result    = await runSession({ ...stage, args }, sandbox, simulator, transcript.record(index + 1))
            results.push(result)

            /*  an inaccurate cost (timeout, stall, or crash before the final result
                message) is only a lower bound, so book a plausible estimate globally  */
            const booked = bookCost(result, stage.maxUsd)
            totalUsd          += booked
            outcome.bookedUsd += booked
            if (!caze.staged)
                continue

            /*  an evaluation failure of a diagnostic oracle is diagnostic itself  */
            let oracles: OracleResult[]
            try {
                const diff = stage.oracles.length > 0 ? await changesetDiff(sandbox) : ""
                oracles = await oraclesRun(stage.oracles, caze, sandbox, result, diff)
            }
            catch (err) {
                oracles = [ { kind: "evaluation", pass: false, detail: err instanceof Error ? err.message : String(err) } ]
            }
            oracles = oracles.map((oracle) => ({ ...oracle, kind: `stage${index + 1}/${oracle.kind}`, diagnostic: true }))
            diagnostics.push(...oracles)
            reportStage(label, index + 1, caze.stages.length, stage.skill, {
                durationMs: Date.now() - begin, costUsd: result.costUsd, errored: result.errored,
                timedOut: result.timedOut, failure: result.failure, oracles
            })
            stages.push({
                stage: index + 1, skill: stage.skill, sessionId: result.sessionId, model: result.model,
                costUsd: result.costUsd, turns: result.turns, errored: result.errored,
                timedOut: result.timedOut, failure: result.failure, oracles
            })
            if (result.errored)
                break
        }

        /*  the overall session result: the one of a single-skill case, resp. the
            merged results of the stages of a staged case, of which only the last
            one can have errored  */
        const last   = results[results.length - 1]
        const where  = `stage ${results.length} (${caze.stages[results.length - 1].skill})`
        const result: SessionResult = !caze.staged ? last : {
            messages:     results.flatMap((r) => r.messages),
            output:       results.flatMap((r) => r.output),
            mainBlocks:   results.flatMap((r) => r.mainBlocks),
            stageOutputs: results.map((r) => r.output),
            lastText:     last.lastText,
            dialog:       results.flatMap((r) => r.dialog),
            sessionId:    last.sessionId,
            model:        [ ...new Set(results.map((r) => r.model)) ].join(", "),
            costUsd:      results.reduce((sum, r) => sum + r.costUsd, 0),
            costAccurate: results.every((r) => r.costAccurate),
            turns:        results.reduce((sum, r) => sum + r.turns, 0),
            errored:      last.errored,
            crashed:      last.crashed,
            timedOut:     last.timedOut,
            failure:      last.failure !== "" ? `${where}: ${last.failure}` : "",
            stopReason:   last.stopReason,
            apiStatus:    last.apiStatus,
            mcpFailed:    results.some((r) => r.mcpFailed),
            pluginLeak:   results.find((r) => r.pluginLeak !== "")?.pluginLeak ?? "",
            stalled:      last.stalled,
            simFailed:    last.simFailed,
            budgetHit:    last.budgetHit,
            apiFlaky:     results.map((r) => r.apiFlaky).find((text) => text !== "") ?? "",
            apiRetries:   results.reduce((sum, r) => sum + r.apiRetries, 0),
            apiRetryText: last.apiRetryText,
            lastApiRetryAt: last.lastApiRetryAt,
            stallAt:      last.stallAt,
            abortAt:      last.abortAt,
            sdkHung:      last.sdkHung,
            looped:       last.looped,
            unparsedInputs: results.reduce((sum, r) => sum + r.unparsedInputs, 0),
            slowStream:   last.slowStream,
            slowCps:      last.slowCps,
            costLowerBound: results.some((r) => r.costLowerBound),
            costBasis:    ([ "unpriced", "table", "sdk" ] as CostBasis[])
                .find((basis) => results.some((r) => r.costBasis === basis)) ?? "sdk",
            agentTurns:   last.agentTurns,
            agentTurnsMax: last.agentTurnsMax,
            toolCalls:    last.toolCalls,
            toolCallsMax: last.toolCallsMax,
            subSilentSec: last.subSilentSec,
            confinedDenials: results.reduce((sum, r) => sum + r.confinedDenials, 0)
        }
        outcome.costUsd   = result.costUsd
        outcome.costBasis = result.costBasis
        outcome.costLowerBound = result.costLowerBound
        outcome.model     = result.model

        /*  an infrastructure failure is a crash without any skill output -- a
            timeout is never one, as retrying the most expensive failure mode
            would double the spend of a merely too slow case  */
        const infra = (last.crashed && !last.timedOut && !skillSpoke(last.output)) || result.mcpFailed || result.pluginLeak !== "" || last.stalled
            || last.simFailed
        const api   = last.apiStatus !== null
        if (sessionInterrupt.on) {
            /*  an interrupted run was never evaluated, so it counts as skipped  */
            outcome.outcome = "skipped"
            outcome.failure = "interrupted"
            outcome.oracles = diagnostics
            await transcriptFinish(transcript, caze, sandbox, result, "", diagnostics, false, stages)
        }
        else if (infra || api) {
            /*  an API refusal (e.g. HTTP 403 for an inaccessible model) is an
                infrastructure error, too, but only a rate limit or a server
                error is transient enough to be worth a paid retry  */
            outcome.outcome = "error"
            outcome.failure = result.mcpFailed && result.failure === "" ?
                "MCP server plugin:ase:ase failed to connect" : result.failure
            outcome.infraKind = GATEWAY_FAILURE.test(outcome.failure) ? "gateway" :
                result.pluginLeak !== "" ? "plugin" : result.mcpFailed ? "mcp" : last.simFailed ? "sim" : last.stalled ? "stall" : api ? "api" : "crash"

            /*  a stall (or a crash) amid the agent tool's own API retries or in a
                gateway slowdown is a gateway error, which pauses all workers before
                the retry  */
            const cause = gatewayEnd(last)
            if (outcome.infraKind !== "gateway" && cause !== null) {
                outcome.infraKind = "gateway"
                outcome.failure   = `${caze.staged ? `${where} ` : "session "}${cause}: ${last.failure}`
            }
            outcome.oracles = diagnostics
            retry = !api || last.apiStatus === 429 || last.apiStatus! >= 500
            await transcriptFinish(transcript, caze, sandbox, result, "", diagnostics, false, stages)
        }
        else if (caze.staged && last.errored) {
            /*  an errored stage of a staged case fails the run without evaluating
                the top-level oracles, as the remaining stages were skipped, unless
                it ended amid the agent tool's own API retries or in a gateway
                slowdown (a gateway error)  */
            outcome.outcome = "fail"
            outcome.failure = `${where} errored: ${last.failure}`
            outcome.oracles = diagnostics
            const cause = gatewayEnd(last)
            if (cause !== null) {
                outcome.outcome   = "error"
                outcome.infraKind = "gateway"
                outcome.failure   = `${where} ${cause}: ${last.failure}`
                retry             = true
            }
            await transcriptFinish(transcript, caze, sandbox, result, "", diagnostics, false, stages)
        }
        else {
            /*  an evaluation failure after the (expensive) session (e.g. a judge
                timeout) is a harness-side error: the oracles alone are retried on
                the still existing sandbox, and the session is never re-run  */
            let diff = ""
            try {
                diff = await changesetDiff(sandbox)
                let oracles: OracleResult[] | null = null
                for (let attempt = 1; oracles === null; attempt++) {
                    try {
                        oracles = await oraclesRun(caze.oracles, caze, sandbox, result, diff)
                    }
                    catch (err) {
                        /*  a safeguard refusal is deterministic for the prompt (the
                            fallback reference model was already tried), so retrying is futile  */
                        if (attempt >= 3 || /safeguards flagged/.test(err instanceof Error ? err.message : String(err)))
                            throw err
                        console.log(chalk.yellow(`⚠ ${label}: evaluation failed ` +
                            `(${err instanceof Error ? err.message : String(err)}) -- retrying the oracles`))
                    }
                }
                outcome.oracles = [ ...diagnostics, ...oracles ]

                /*  a skill re-invoking itself through the "Skill" tool (instead of
                    following its already loaded workflow) is diagnostic only  */
                if (!caze.staged && caze.skill !== "") {
                    const names  = [ caze.skill, `ase:${caze.skill}` ]
                    const reruns = result.messages
                        .filter((msg) => msg.type === "assistant")
                        .flatMap((msg) => ((msg.message?.content ?? []) as { type: string, name?: string, input?: { skill?: string } }[]))
                        .filter((block) => block.type === "tool_use" && block.name === "Skill"
                            && names.includes(block.input?.skill ?? "")).length
                    if (reruns > 0)
                        outcome.oracles.push({
                            kind: "selfInvoke", pass: false, diagnostic: true,
                            detail: `skill re-invoked itself ${reruns} time(s)`
                        })
                }

                /*  a session saving a task plan again and again (e.g. after refusals)
                    runs into a save loop, which is diagnostic only  */
                const saves = result.messages
                    .filter((msg) => msg.type === "assistant")
                    .flatMap((msg) => ((msg.message?.content ?? []) as { type: string, name?: string }[]))
                    .filter((block) => block.type === "tool_use" && /ase_task_save$/.test(block.name ?? "")).length
                if (saves > SAVE_LOOP_MAX)
                    outcome.oracles.push({
                        kind: "saveLoop", pass: false, diagnostic: true,
                        detail: `"ase_task_save" called ${saves} times (more than ${SAVE_LOOP_MAX})`
                    })

                /*  tool calls whose input was no valid JSON (e.g. tool-call markup of the
                    model leaking through the gateway's translation) are diagnostic only  */
                if (result.unparsedInputs >= 3)
                    outcome.oracles.push({
                        kind: "toolInputUnparsed", pass: false, diagnostic: true,
                        detail: `${result.unparsedInputs} tool call(s) with unparsable input`
                    })
                /*  tool calls denied by the sandbox confinement are diagnostic only  */
                if (result.confinedDenials > 0)
                    outcome.oracles.push({
                        kind: "confinement", pass: false, diagnostic: true,
                        detail: `${result.confinedDenials} tool call(s) on the ASE working copy denied`
                    })
                for (const [ index, r ] of results.entries())
                    if (r.costUsd > caze.stages[index].maxUsd)
                        outcome.oracles.push({
                            kind: "budget", pass: false,
                            detail: `${caze.staged ? `stage ${index + 1}` : "run"} cost $${r.costUsd.toFixed(2)} ` +
                                `exceeds budget $${caze.stages[index].maxUsd.toFixed(2)}`
                        })
                outcome.outcome = outcome.oracles.every((oracle) => oracle.pass || oracle.diagnostic === true) ?
                    "pass" : "fail"
                outcome.failure = result.failure

                /*  a passed run close to its agent turn or tool call cap hints at a cap
                    too tight for weaker (more verbose) models (the reported "num_turns"
                    may also count turns the cap does not, so beyond the cap it says nothing)  */
                if (outcome.outcome === "pass")
                    for (const [ index, r ] of results.entries())
                        for (const [ what, used, max ] of [
                            [ "agent turns", r.agentTurns, r.agentTurnsMax ],
                            [ "tool calls",  r.toolCalls,  r.toolCallsMax  ] ] as [ string, number, number ][])
                            if (max > 0 && used >= 0.8 * max && used <= max)
                                console.log(chalk.yellow(`⚠ ${label}${caze.staged ? ` stage ${index + 1}` : ""}: ` +
                                    `used ${used}/${max} ${what} (≥ 80% of the cap)`))

                /*  a failed run whose session saw a gateway or server error (e.g. a
                    sub-agent hit by an HTTP 503, or a timeout in a gateway slowdown) says
                    nothing about the model, so it is an infrastructure error and
                    retried, while a passed run stays passed  */
                const cause = gatewayEnd(last)
                if (outcome.outcome === "fail" && cause !== null) {
                    outcome.outcome   = "error"
                    outcome.infraKind = "gateway"
                    outcome.failure   = `session ${cause}: ${result.failure}`
                    retry             = true
                }
                else if (outcome.outcome === "fail" && result.apiFlaky !== "") {
                    outcome.outcome   = "error"
                    outcome.infraKind = "api"
                    outcome.failure   = `API error inside the session: ${result.apiFlaky}`
                    retry             = true
                }
                await transcriptFinish(transcript, caze, sandbox, result, diff,
                    outcome.oracles, outcome.outcome === "pass", stages)
            }
            catch (err) {
                if (err instanceof JudgeMalfunction)
                    await fs.promises.writeFile(path.join(transcript.dir, "judge-raw.log"), err.log, "utf8")
                        .catch(() => { /*  the raw votes are a mere diagnostic  */ })
                outcome.outcome   = "error"
                outcome.failure   = `evaluation failed: ${err instanceof Error ? err.message : String(err)}`
                outcome.infraKind = AUTH_FAILURE.test(outcome.failure) ? "auth" :
                    GATEWAY_FAILURE.test(outcome.failure) ? "gateway" : "eval"
                outcome.oracles   = diagnostics
                await transcriptFinish(transcript, caze, sandbox, result, diff, diagnostics, false, stages)
                    .catch(() => { /*  keep the evaluation failure as the reported cause  */ })
            }
        }
    }
    catch (err) {
        outcome.outcome   = "error"
        outcome.failure   = err instanceof Error ? err.message : String(err)
        outcome.infraKind = err instanceof FixtureError ? "fixture" : AUTH_FAILURE.test(outcome.failure) ? "auth" :
            GATEWAY_FAILURE.test(outcome.failure) ? "gateway" : "crash"
        retry = !(err instanceof FixtureError)
        if (err instanceof FixtureError)
            fixtureFailed.set(caze.name, outcome.failure)
    }
    finally {
        /*  a lost agent tool login (in a crash, a session error, the reply text of a
            refused session, or an evaluation) says nothing about the model and no
            retry can heal it before a re-login, so it stops the scheduling of all runners  */
        if (outcome.outcome !== "skipped") {
            const texts = [ outcome.failure, ...outcome.oracles.map((oracle) => String(oracle.detail ?? "")) ]
            for (const r of session) {
                texts.push(r.failure, ...r.output)
                for (const msg of r.messages)
                    if (msg.type === "assistant" || msg.type === "result")
                        texts.push(JSON.stringify(msg.message?.content ?? msg.result ?? ""))
            }
            const hit = texts.find((text) => AUTH_FAILURE.test(text))
            if (hit !== undefined) {
                outcome.outcome   = "error"
                outcome.infraKind = "auth"
                if (!AUTH_FAILURE.test(outcome.failure))
                    outcome.failure = `agent tool login lost: ${(AUTH_FAILURE.exec(hit) ?? [ "" ])[0]}` +
                        (outcome.failure !== "" ? ` (${outcome.failure})` : "")
                retry = false
                authMark()
            }
        }
        outcome.durationMs = Date.now() - started
        keep = keep || (outcome.outcome !== "pass" && (opts.keepFailed as boolean))
        if (sandbox !== null) {
            try {
                await sandboxTeardown(sandbox, keep)
                if (keep && outcome.artifacts !== "")
                    await fs.promises.writeFile(path.join(outcome.artifacts, "sandbox.txt"),
                        `${sandbox.root}\n`, "utf8")
            }
            catch (err) {
                console.log(chalk.yellow(`⚠ ${caze.name} run ${run}: sandbox teardown failed: ` +
                    `${err instanceof Error ? err.message : String(err)}`))
            }
        }

        /*  postflight: a run which modified the ASE working copy under test falsifies
            all later runs, so it stops the scheduling (restoring is left to the user)  */
        const dirt = await pluginDirt()
        if (dirt.length > 0) {
            outcome.outcome   = "error"
            outcome.infraKind = "contaminated"
            outcome.failure   = `ASE working copy modified: ${dirt.join(", ")}`
            retry             = false
            if (aborted === "")
                aborted = `plugin contaminated: ${dirt.join(", ")}`
            console.log(chalk.red(`✘ ${caze.name} run ${run}: the ASE working copy under test was modified ` +
                `(${dirt.join(", ")}) -- stopping, restore it before any further run`))
        }
    }
    return { outcome, retry }
}

/*  execute one run of a case, where an infrastructure error gets one retry (two,
    once a gateway error occurred, as an outage can hit both the first attempt and
    its retry) in its own artifact directory, started only after the previous
    attempt is fully torn down and only while the global ceiling still allows it  */
const outageNote = (outcome: RunOutcome): void => {
    if (outcome.infraKind === "gateway")
        outageMark()
    else if (outcome.outcome !== "error" && outcome.outcome !== "skipped")
        outageReset()
}
/*  a startup crash: an attempt failing within its first seconds, before any model
    call, because the agent tool could not load its settings from the gateway, which
    costs nothing and says nothing, so it gets up to "STARTUP_FREE_MAX" retries of
    its own (after a longer delay), which do not count against the regular ones  */
const STARTUP_FREE_MAX = 5
const startupCrash = (outcome: RunOutcome): boolean =>
    outcome.outcome === "error" && outcome.durationMs < 30 * 1000
    && /Couldn't load settings from Cloud gateway/.test(outcome.failure)
const executeRun = async (caze: TestCase, run: number): Promise<RunOutcome> => {
    const fixture = fixtureFailed.get(caze.name)
    if (fixture !== undefined)
        return pendingOutcome(run, `fixture of the case failed in an earlier run: ${fixture}`)
    await outageWait()
    let attempt   = 1
    let counted   = 1
    let free      = 0
    let current   = await executeAttempt(caze, run, attempt)
    let gateway   = current.outcome.infraKind === "gateway"
    let costUsd   = 0
    let bookedUsd = 0
    outageNote(current.outcome)
    while (current.retry
        && (counted < (gateway ? 3 : 2) || (startupCrash(current.outcome) && free < STARTUP_FREE_MAX))) {
        if (aborted !== "" || spentUsd() > ceilingUsd || authLost())
            break

        /*  a transient error (incl. a stall) is retried only after a delay (at least
            30 s plus a jitter, resp. 60-120 s after a startup crash, and the end of a
            gateway outage pause), never immediately  */
        const startup = startupCrash(current.outcome) && free < STARTUP_FREE_MAX
        if (startup)
            free += 1
        else
            counted += 1
        const delay = startup ? 60 * 1000 + Math.random() * 60 * 1000 :
            ([ "gateway", "api", "sim", "stall" ] as InfraKind[]).includes(current.outcome.infraKind) ?
                30 * 1000 + Math.random() * 15 * 1000 : 0
        console.log(chalk.yellow(`⚠ ${caze.name} run ${run}: ${current.outcome.failure} -- ` +
            (startup ? `startup crash -- retrying (free ${free}/${STARTUP_FREE_MAX})` :
                `retrying (attempt ${counted}/${gateway ? 3 : 2})`) +
            (delay > 0 ? ` (in ≥${Math.round(delay / 1000)}s)` : "")))
        await pause(delay)
        await outageWait()
        if (aborted !== "" || authLost())
            break

        /*  carry the earlier attempts' spend into the reported outcome (the per-run
            costs report the measured spend, a lower bound after a timeout or crash,
            while the global total books such runs pessimistically at their full
            budget, so both sums agree only when every cost was accurate)  */
        costUsd   += current.outcome.costUsd
        bookedUsd += current.outcome.bookedUsd
        attempt   += 1
        current    = await executeAttempt(caze, run, attempt)
        gateway    = gateway || current.outcome.infraKind === "gateway"
        outageNote(current.outcome)
    }
    current.outcome.costUsd   += costUsd
    current.outcome.bookedUsd += bookedUsd
    return current.outcome
}

/*  the endpoint of the sessions: an explicit Anthropic-compatible base URL, else
    the login gateway of the user's agent tool settings, else the Anthropic API  */
const endpointResolve = (): string => {
    if (process.env.ANTHROPIC_BASE_URL !== undefined)
        return process.env.ANTHROPIC_BASE_URL
    try {
        const settings = JSON.parse(fs.readFileSync(path.join(os.homedir(), ".claude", "settings.json"), "utf8")) as
            { forceLoginMethod?: string, forceLoginGatewayUrl?: string }
        if (settings.forceLoginMethod === "gateway" && typeof settings.forceLoginGatewayUrl === "string")
            return settings.forceLoginGatewayUrl
    }
    catch (_err) {
        /*  no (readable) user settings: no gateway  */
    }
    return "https://api.anthropic.com"
}
const endpoint = endpointResolve()

/*  the run provenance (models, endpoint, versions) as the comparison key of future summaries  */
const pluginCommit = await execa("git", [ "rev-parse", "HEAD" ], { cwd: repoRoot, reject: false })
    .then(({ stdout }) => (stdout ?? "").trim())
const sdkVersion = await fs.promises.readFile(
    path.join(harnessRoot, "node_modules", "@anthropic-ai", "claude-agent-sdk", "package.json"), "utf8")
    .then((text) => (JSON.parse(text) as { version?: string }).version ?? "").catch(() => "")
const pluginVersion = await fs.promises.readFile(
    path.join(repoRoot, "plugin", "package.json"), "utf8")
    .then((text) => (JSON.parse(text) as { version?: string }).version ?? "").catch(() => "")
const meta: Record<string, string> = {
    ...(resumed !== null ? resumed.meta : {}),
    timestamp,
    endpoint,
    model:        process.env.ASE_TEST_MODEL ?? "(account default)",
    judgeModel:   process.env.ASE_TEST_JUDGE_MODEL ?? "claude-haiku-5-5",
    simModel:     process.env.ASE_TEST_SIM_FORCE ?? "(per case)",
    refFallback:  process.env.ASE_TEST_REF_FALLBACK ?? "",
    refFallbacks: "0",
    pluginCommit,
    pluginVersion,
    toolBuilt:    toolBuilt.toISOString(),
    budgetFactor: String(budgetFactor),
    timeFactor:   String(timeFactor),
    toolSearch:   process.env.ASE_TEST_TOOL_SEARCH ?? "on",
    sdkVersion,
    nodeVersion:  process.version,
    authExpiresAt: authExpiresAt > 0 ? new Date(authExpiresAt).toISOString() : "",
    ...(resumed !== null ? { resumedAt: new Date().toISOString() } : {})
}

/*  the run pool: all runs of all cases, executed with bounded concurrency,
    where the global cost ceiling stops the scheduling of further runs, and
    the runs are scheduled coverage-first (every first run before any second
    one, each round cheapest case first), so a ceiling hit still leaves at
    least one evaluated run for as many cases as possible  */
const work: { caze: TestCase, run: number, outcome: RunOutcome | null }[] = []
const rounds = Math.max(...cases.map((caze) => caze.runs))
const cheapestFirst = [ ...cases ].sort((a, b) => a.maxUsd - b.maxUsd)
for (let run = 1; run <= rounds; run++)
    for (const caze of cheapestFirst)
        if (run <= caze.runs)
            work.push({ caze, run, outcome: null })

/*  a resumed results directory: its decided runs are taken over as-is, and only
    its skipped runs and the runs lost to a lost login are scheduled again, with
    their attempts numbered after the existing artifact directories of the run  */
if (resumed !== null) {
    let again = 0
    for (const item of work) {
        const prior  = resumed.cases.find((caze) => caze.name === item.caze.name)?.runs.find((r) => r.run === item.run)
        const wanted = globs.length === 0 || globs.some((glob) => picomatch(glob)(item.caze.name))
        if (prior !== undefined && (!wanted
            || (prior.outcome !== "skipped" && !(prior.outcome === "error" && prior.infraKind === "auth"))))
            item.outcome = prior
        else {
            again += 1
            const dir = path.join(resultsDir, ...item.caze.name.split("/"))
            const existing = fs.existsSync(dir) ?
                fs.readdirSync(dir).filter((name) => name === `run-${item.run}` || name.startsWith(`run-${item.run}-retry`)).length : 0
            attemptBase.set(`${item.caze.name}#${item.run}`, existing)
        }
    }
    console.log(chalk.dim(`resuming ${resultsDir}: ${again} of ${work.length} run(s) to run again`))
}

/*  the aggregation of the outcomes per case (pass@k), where a run without an
    outcome yet (still running or never scheduled) counts as skipped  */
const pendingOutcome = (run: number, why: string): RunOutcome => ({
    run, outcome: "skipped", costUsd: 0, bookedUsd: 0, costBasis: "", durationMs: 0,
    failure: `skipped (${why})`, infraKind: "", artifacts: "", model: "", oracles: []
})
const aggregate = (why: string): CaseOutcome[] => cases.map((caze) => {
    const runs = work.filter((item) => item.caze === caze)
        .sort((a, b) => a.run - b.run)
        .map((item) => item.outcome ?? pendingOutcome(item.run, why))
    return caseAggregate(caze.name, caze.skill, runs, caze.minPass)
})

/*  the run lock: a warning about another live harness run on the same endpoint
    (outside of this launcher, i.e. with another outage file), as parallel runs
    compete for the gateway without sharing its outage state  */
const lockDir  = path.join(harnessRoot, "results")
const lockKey  = crypto.createHash("sha1").update(endpoint).digest("hex").slice(0, 8)
const lockFile = path.join(lockDir, `.running-${lockKey}-${process.pid}`)
const lockAlive = (pid: number): boolean => {
    try {
        process.kill(pid, 0)
        return true
    }
    catch (_err) {
        return false
    }
}
fs.mkdirSync(lockDir, { recursive: true })
for (const entry of fs.readdirSync(lockDir).filter((name) => name.startsWith(`.running-${lockKey}-`))) {
    const pid = Number(entry.split("-").at(-1))
    if (!Number.isInteger(pid) || pid === process.pid)
        continue
    if (!lockAlive(pid)) {
        fs.rmSync(path.join(lockDir, entry), { force: true })
        continue
    }
    const other = fs.readFileSync(path.join(lockDir, entry), "utf8").trim()
    if (other !== outageFile)
        console.log(chalk.yellow(`⚠ another harness run uses the same endpoint (pid ${pid}) without sharing ` +
            "its gateway outage state -- results may suffer from the competition"))
}
fs.writeFileSync(lockFile, outageFile, "utf8")
const lockRelease = (): void => { fs.rmSync(lockFile, { force: true }) }

/*  an interrupt (SIGINT/SIGTERM) stops the scheduling, aborts all live sessions,
    and lets the workers tear down their sandboxes and the final summary be
    written, while a second interrupt exits immediately  */
let interrupts = 0
const onInterrupt = (signal: string) => {
    interrupts += 1
    if (interrupts > 1) {
        summaryWrite(resultsDir, aggregate("interrupted"), spentUsd(), llmSpend.usd, "interrupted", meta)
        lockRelease()
        process.exit(130)
    }
    console.log(chalk.yellow(`⚠ ${signal} received -- aborting all live sessions ` +
        "and tearing down (interrupt again to exit immediately)"))
    aborted = "interrupted"
    sessionInterrupt.on = true
    for (const abort of liveAborts)
        abort.abort()
}
process.on("SIGINT",  () => { onInterrupt("SIGINT") })
process.on("SIGTERM", () => { onInterrupt("SIGTERM") })

/*  a vanished reader of the console output (e.g. a crashed launcher) must never
    crash the runner mid-run, so the runs complete and the summary gets written  */
for (const stream of [ process.stdout, process.stderr ])
    stream.on("error", (err: NodeJS.ErrnoException) => {
        if (err.code !== "EPIPE")
            throw err
    })

/*  the staggered start: the whole pool waits "$ASE_TEST_START_DELAY" seconds (set
    per runner by the launcher), and worker i "i * $ASE_TEST_STAGGER_SEC" seconds
    more, so a batch does not open all its sessions at the same instant  */
const startDelaySec = Number(process.env.ASE_TEST_START_DELAY ?? "0")
const staggerSec    = Number(process.env.ASE_TEST_STAGGER_SEC ?? "10")
let next = 0
const worker = async (index: number): Promise<void> => {
    const delay = (Number.isFinite(startDelaySec) ? startDelaySec : 0) +
        index * (Number.isFinite(staggerSec) ? staggerSec : 0)
    if (delay > 0)
        await pause(delay * 1000)
    while (next < work.length) {
        const item = work[next++]
        if (item.outcome !== null)
            continue
        if (aborted === "" && authLost())
            aborted = "auth lost"
        if (aborted !== "") {
            item.outcome = pendingOutcome(item.run, aborted)
            continue
        }
        if (infraStreak >= 3) {
            const pauseSec = Math.min(60 * 2 ** (infraStreak - 3), 300)
            console.log(chalk.yellow(`⏸ ${infraStreak} consecutive infrastructure errors -- pausing ${pauseSec}s`))
            await new Promise<void>((resolve) => setTimeout(resolve, pauseSec * 1000))
        }
        item.outcome = await executeRun(item.caze, item.run)
        infraStreak = item.outcome.outcome === "error" && item.outcome.infraKind !== "gateway" ? infraStreak + 1 : 0
        if (spentUsd() > ceilingUsd && aborted === "")
            aborted = `cost ceiling $${ceilingUsd.toFixed(2)} exceeded`

        /*  the incremental summary (before the console report, so even a failing
            console write or a killed harness leaves the finished run behind)  */
        meta.refFallbacks = String(llmSpend.fallbacks)
        summaryWrite(resultsDir, aggregate("not yet run"), spentUsd(), llmSpend.usd, aborted !== "" ? aborted : "incomplete", meta)
        reportRun(item.caze.name, item.outcome, item.caze.failHint)
    }
}
console.log(`running ${work.length} run(s) of ${cases.length} case(s) ` +
    chalk.dim(`(jobs: ${jobs}, budget: $${ceilingUsd.toFixed(2)}` +
        (timeFactor !== 1 ? `, time factor: ${timeFactor}` : "") +
        (endpoint !== "https://api.anthropic.com" ? `, endpoint: ${endpoint}` : "") +
        `, results: ${resultsDir})`))
await Promise.all(Array.from({ length: Math.min(jobs, work.length) }, (_v, index) => worker(index)))
if (!outageShared) {
    fs.rmSync(outageFile, { force: true })
    fs.rmSync(`${outageFile}.slow`, { force: true })
}
lockRelease()

/*  aggregate the outcomes per case (pass@k) and report  */
const outcomes = aggregate(aborted !== "" ? aborted : "not run")
meta.refFallbacks = String(llmSpend.fallbacks)
const exitCode = reportSummary(resultsDir, outcomes, spentUsd(), llmSpend.usd, aborted, meta)
process.exit(sessionInterrupt.on ? 130 : exitCode)
