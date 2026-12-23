/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

import * as fs       from "node:fs"
import * as path     from "node:path"
import * as readline from "node:readline"
import * as util     from "node:util"

import { execa }     from "execa"
import chalk         from "chalk"
import picomatch     from "picomatch"

import { caseDiscover }  from "./ase-test-case.js"
import { harnessRoot }   from "./ase-test-sandbox.js"
import { summaryLoadAll, stableCases } from "./ase-test-history.js"

/*  one entry of the checkbox picker ("value" is the id behind the label)  */
export type PickItem = { label: string, hint: string, value: string }

/*  render the checkbox picker: one line per item, with cursor and check marks,
    where at most "height" item lines are shown as a window scrolled to the cursor
    (exported pure, so the rendering and toggling logic is testable offline)  */
export const pickerRender = (title: string, items: PickItem[], cursor: number, selected: boolean[],
    height = Infinity): string[] => {
    let top = 0
    let end = items.length
    if (items.length > height) {
        const visible = Math.max(1, height - 2)
        top = Math.min(Math.max(0, cursor - Math.floor(visible / 2)), items.length - visible)
        end = top + visible
    }
    return [
        chalk.blue.bold(title) + chalk.dim("  (↑/↓ move, SPACE toggle, RETURN confirm, q abort)"),
        ...(end < items.length || top > 0 ? [ chalk.dim(`  ↑ ${top} more`) ] : []),
        ...items.slice(top, end).map((item, j) => {
            const i = top + j
            return `${i === cursor ? chalk.blue("❯") : " "} ${selected[i] ? chalk.green("◉") : "◯"} ` +
                `${i === cursor ? chalk.bold(item.label) : item.label}` +
                (item.hint !== "" ? ` ${chalk.dim(item.hint)}` : "")
        }),
        ...(end < items.length || top > 0 ? [ chalk.dim(`  ↓ ${items.length - end} more`) ] : [])
    ]
}

/*  toggle one picker entry, where entry 0 of a picker with a "select all"
    pseudo entry toggles every real entry (exported pure for testing)  */
export const pickerToggle = (selected: boolean[], cursor: number, selectAll: boolean): boolean[] => {
    const next = [ ...selected ]
    if (selectAll && cursor === 0) {
        const all = !selected.slice(1).every((on) => on)
        for (let i = 1; i < next.length; i++)
            next[i] = all
    }
    else
        next[cursor] = !next[cursor]
    if (selectAll)
        next[0] = next.slice(1).every((on) => on)
    return next
}

/*  run the interactive checkbox picker and resolve to the selected real-item
    indices (without the optional "select all" pseudo entry), or null on abort,
    where a "single" picker behaves like radio buttons (SPACE checks only one)  */
const pick = (title: string, items: PickItem[], selectAll: boolean, initial: boolean[] = [],
    single = false): Promise<number[] | null> => {
    const list = selectAll ? [ { label: "select all tests", hint: "", value: "" }, ...items ] : items
    let cursor   = 0
    let selected = list.map((_item, i) => initial[i] ?? false)
    let lines    = 0
    const draw = (): void => {
        if (lines > 0)
            process.stdout.write(`\x1b[${lines}A\x1b[J`)

        /*  fit the picker into the terminal (title plus the trailing cursor line),
            and count the physical lines of wrapped ones, so the redraw stays exact  */
        const rows = process.stdout.rows ?? 24
        const cols = process.stdout.columns ?? 80
        const out  = pickerRender(title, list, cursor, selected, Math.max(3, rows - 2))
        process.stdout.write(out.join("\n") + "\n")
        lines = out.reduce((sum, line) =>
            sum + Math.max(1, Math.ceil(util.stripVTControlCharacters(line).length / cols)), 0)
    }
    return new Promise((resolve) => {
        readline.emitKeypressEvents(process.stdin)
        process.stdin.setRawMode(true)
        process.stdin.resume()
        draw()
        const done = (result: number[] | null): void => {
            process.stdin.setRawMode(false)
            process.stdin.pause()
            process.stdin.removeListener("keypress", onKey)
            resolve(result)
        }
        const onKey = (_chunk: string, key: { name?: string, ctrl?: boolean }): void => {
            if (key.ctrl === true && key.name === "c")
                done(null)
            else if (key.name === "q" || key.name === "escape")
                done(null)
            else if (key.name === "up"   || key.name === "k") {
                cursor = (cursor + list.length - 1) % list.length
                draw()
            }
            else if (key.name === "down" || key.name === "j") {
                cursor = (cursor + 1) % list.length
                draw()
            }
            else if (key.name === "space") {
                selected = single ? list.map((_item, i) => i === cursor) :
                    pickerToggle(selected, cursor, selectAll)
                draw()
            }
            else if (key.name === "return") {
                const offset  = selectAll ? 1 : 0
                const indices = selected.map((on, i) => (on && i >= offset ? i - offset : -1))
                    .filter((i) => i >= 0)
                done(indices)
            }
        }
        process.stdin.on("keypress", onKey)
    })
}

/*  the launcher's own command line: the test and model selection and the
    confirmation, split off from the options passed through to every runner
    (exported pure, so the splitting is testable offline)  */
export type LaunchArgs = {
    tests: string[] | null, models: string[] | null, refModel: string | null, refFallback: string | null,
    onlyFailed: boolean | null, yes: boolean, passThrough: string[]
}
export const parseArgv = (argv: string[]): LaunchArgs => {
    const result: LaunchArgs = {
        tests: null, models: null, refModel: null, refFallback: null, onlyFailed: null, yes: false, passThrough: []
    }
    const items = (name: string, value: string | undefined): string[] => {
        const list = (value ?? "").split(",").map((s) => s.trim()).filter((s) => s !== "")
        if (list.length === 0)
            throw new Error(`option ${name} needs a comma-separated list`)
        return list
    }
    for (let i = 0; i < argv.length; i++) {
        const arg = argv[i]
        const opt = /^(--tests|--models)(?:=(.*))?$/.exec(arg)
        const ref = /^(--ref-model|--ref-fallback)(?:=(.*))?$/.exec(arg)
        if (ref !== null) {
            const value = ref[2] !== undefined ? ref[2] : argv[++i]
            if ((value ?? "") === "")
                throw new Error(`option ${ref[1]} needs a model id`)
            if (ref[1] === "--ref-model")
                result.refModel    = value
            else
                result.refFallback = value
        }
        else if (opt !== null) {
            const value = opt[2] !== undefined ? opt[2] : argv[++i]
            if (opt[1] === "--tests")
                result.tests  = items(opt[1], value)
            else
                result.models = items(opt[1], value)
        }
        else if (arg === "-F" || arg === "--only-failed")
            result.onlyFailed = true
        else if (arg === "--no-only-failed")
            result.onlyFailed = false
        else if (arg === "--yes")
            result.yes = true
        else
            result.passThrough.push(arg)
    }
    return result
}

/*  the command line that repeats this exact run (exported pure for testing);
    a glob character gets quoted, so the shell passes it through verbatim  */
export const repeatLine = (tests: string[], models: string[], refModel: string, refFallback: string,
    onlyFailed: boolean, passThrough: string[]): string => {
    const quote = (s: string) => /^[A-Za-z0-9._,=/@:-]+$/.test(s) ? s : `'${s.replace(/'/g, "'\\''")}'`
    return [ "./launch_tests.sh",
        "--tests",        quote(tests.join(",")),
        "--models",       quote(models.join(",")),
        "--ref-model",    quote(refModel),
        "--ref-fallback", quote(refFallback),
        onlyFailed ? "--only-failed" : "--no-only-failed",
        "--yes", ...passThrough.map(quote) ].join(" ")
}

/*  the default reference model of the judge and the simulator, which stay fixed
    across all tested models, so no model grades itself or plays its own user  */
const REF_MODEL_DEFAULT    = "eu.anthropic.claude-opus-5-5"
const REF_FALLBACK_DEFAULT = "eu.anthropic.claude-sonnet-5"

/*  cut a line to <width> visible characters, keeping its ANSI color sequences
    intact and resetting the colors after a cut (exported pure for testing; the
    matcher is built without a control-character regex literal)  */
const ansiAt = new RegExp(`^${String.fromCharCode(0x1b)}\\[[0-9;]*m`)
export const truncate = (line: string, width: number): string => {
    let out     = ""
    let visible = 0
    for (let i = 0; i < line.length;) {
        const seq = ansiAt.exec(line.slice(i))
        if (seq !== null) {
            out += seq[0]
            i   += seq[0].length
            continue
        }
        const char = String.fromCodePoint(line.codePointAt(i)!)
        if (visible >= width)
            return `${out}\x1b[0m`
        out     += char
        visible += 1
        i       += char.length
    }
    return out
}

/*  fetch the available models from the agent tool via the "initialize"
    control request of its stream-json interface  */
const modelList = async (): Promise<PickItem[]> => {
    const request = JSON.stringify({ type: "control_request", request_id: "1", request: { subtype: "initialize" } })
    const args    = [ "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose" ]
    const result  = await execa("claude", args, { input: `${request}\n`, reject: false, timeout: 120000 })
    for (const line of (result.stdout ?? "").split("\n")) {
        let msg: any
        try {
            msg = JSON.parse(line)
        }
        catch {
            continue
        }
        if (msg?.type === "control_response") {
            const models = (msg.response?.response?.models ?? []) as
                { value: string, displayName?: string, resolvedModel?: string }[]

            /*  force the resolved model id: the listing "value" can be a UI
                alias (e.g. "sonnet"), which the SDK rejects as unrecognized  */
            return models.map((model) => {
                const resolved = (model.resolvedModel ?? "") !== "" ? model.resolvedModel! : model.value
                return {
                    label: model.value,
                    hint:  `(${model.displayName ?? ""}${resolved !== model.value ? ` -> ${resolved}` : ""})`,
                    value: resolved
                }
            })
        }
    }
    throw new Error("model listing failed: no control_response from \"claude\" " +
        `(${result.exitCode !== 0 ? `exit code ${result.exitCode}` : "no models"})`)
}

/*  matcher for ANSI color sequences (built without a control-character
    regex literal) to de-colorize the runner output before parsing  */
const ansi = new RegExp(`${String.fromCharCode(0x1b)}\\[[0-9;]*m`, "g")

/*  the progress state of one per-model runner  */
type Runner = {
    model:    string
    slug:     string
    total:    number
    done:     number
    passed:   number
    costUsd:  number
    last:     string
    exitCode: number | null
}

/*  render the progress line of one runner  */
const runnerLine = (runner: Runner): string => {
    const width  = 16
    const filled = runner.total > 0 ?
        Math.min(width, Math.max(0, Math.round(width * (runner.done / runner.total)))) : 0
    const bar    = chalk.blue("▮".repeat(filled)) + chalk.dim("▯".repeat(width - filled))
    const state  = runner.exitCode === null ? chalk.dim(runner.last || "running") :
        runner.exitCode === 0 ? chalk.green("done") : chalk.red(`done (exit ${runner.exitCode})`)
    return `${runner.model.padEnd(34)} ${bar} ${runner.done}/${runner.total} runs, ` +
        `${runner.passed} passed, $${runner.costUsd.toFixed(2)}  ${state}`
}

/*  main control flow  */
const main = async (): Promise<void> => {
    const opts        = parseArgv(process.argv.slice(2))
    const interactive = opts.tests === null || opts.models === null || !opts.yes
    if (interactive && (!process.stdin.isTTY || !process.stdout.isTTY))
        throw new Error("interactive terminal required (or pass --tests, --models, and --yes)")

    /*  step 1: pick the test cases ("select all tests" as the first entry),
        or resolve the globs of --tests against the discovered cases  */
    const cases = caseDiscover(path.join(harnessRoot, "cases"))
    let selectedCases: typeof cases
    if (opts.tests !== null) {
        const matchers = opts.tests.map((glob) => ({ glob, match: picomatch(glob) }))
        for (const matcher of matchers)
            if (!cases.some((caze) => matcher.match(caze.name)))
                throw new Error(`no case matches the glob "${matcher.glob}"`)
        selectedCases = cases.filter((caze) => matchers.some((matcher) => matcher.match(caze.name)))
    }
    else {
        const caseItems = cases.map((caze) => ({
            label: caze.name,
            hint:  `(runs: ${caze.runs}, minPass: ${caze.minPass})`,
            value: caze.name
        }))
        let pickedCases: number[] | null = null
        while (pickedCases === null || pickedCases.length === 0) {
            pickedCases = await pick("Select the tests to run:", caseItems, true)
            if (pickedCases === null)
                throw new Error("aborted -- no tests were run")
        }
        selectedCases = pickedCases.map((i) => cases[i])
    }

    /*  the model listing, fetched at most once for the model and judge pickers  */
    let modelItemsCache: PickItem[] | null = null
    const modelItemsGet = async (): Promise<PickItem[]> => {
        if (modelItemsCache === null) {
            console.log(chalk.dim("fetching the available models..."))
            modelItemsCache = await modelList()
        }
        return modelItemsCache
    }

    /*  step 2: pick the models (no pre-selection, no "select all"),
        or take the ids of --models as they are (already resolved)  */
    let models: string[]
    if (opts.models !== null)
        models = opts.models
    else {
        const modelItems = await modelItemsGet()
        let pickedModels: number[] | null = null
        while (pickedModels === null || pickedModels.length === 0) {
            pickedModels = await pick("Select the models to run the tests with:", modelItems, false)
            if (pickedModels === null)
                throw new Error("aborted -- no tests were run")
        }
        models = pickedModels.map((i) => modelItems[i].value)
    }

    /*  step 2b: pick the judge and simulator model (the first listed model pre-checked),
        or take --ref-model, or skip with --yes (then $ASE_TEST_REF_MODEL, else the default)  */
    let refModel = opts.refModel ?? process.env.ASE_TEST_REF_MODEL ?? REF_MODEL_DEFAULT
    if (opts.refModel === null && !opts.yes) {
        const refItems = await modelItemsGet()
        if (refItems.length === 0)
            throw new Error("model listing is empty -- pass --ref-model")
        let pickedRef: number[] | null = null
        while (pickedRef === null || pickedRef.length !== 1) {
            pickedRef = await pick("Select the judge and simulator model:", refItems, false, [ true ], true)
            if (pickedRef === null)
                throw new Error("aborted -- no tests were run")
        }
        refModel = refItems[pickedRef[0]].value
    }

    /*  step 3: optionally skip, per model, the cases it passed in every run of its
        last two executions (pre-checked in an interactive session, off with --yes)  */
    let onlyFailed = opts.onlyFailed ?? false
    if (opts.onlyFailed === null && !opts.yes) {
        const item   = { label: "only failed", hint: "(skip the cases a model passed 100% in its last two runs)", value: "" }
        const picked = await pick("Select the options:", [ item ], false, [ true ])
        if (picked === null)
            throw new Error("aborted -- no tests were run")
        onlyFailed = picked.length > 0
    }
    const history = onlyFailed ? summaryLoadAll(path.join(harnessRoot, "results")) : []
    const plans   = models.map((model) => {
        const stable = onlyFailed ?
            stableCases(history, model, selectedCases.map((caze) => caze.name)) : new Set<string>()
        const run    = selectedCases.filter((caze) => !stable.has(caze.name))
        return { model, cases: run, stable: [ ...stable ], runs: run.reduce((sum, caze) => sum + caze.runs, 0) }
    })

    /*  step 4: confirm the matrix, as every run burns real tokens  */
    const refFallback = opts.refFallback ?? process.env.ASE_TEST_REF_FALLBACK ?? REF_FALLBACK_DEFAULT
    const totalRuns   = plans.reduce((sum, plan) => sum + plan.runs, 0)
    console.log(`\n${selectedCases.length} test(s) x ${models.length} model(s), ${totalRuns} run(s) in total, ` +
        `judge and simulator: ${refModel} (fallback: ${refFallback}).`)
    for (const plan of plans)
        console.log(`  ${plan.model}: ${plan.cases.length} case(s), ${plan.runs} run(s)` +
            (plan.stable.length > 0 ? chalk.dim(`; skipped as stable: ${plan.stable.join(", ")}`) : ""))
    if (totalRuns === 0) {
        console.log(chalk.green("nothing to run: every selected case is stable for every selected model"))
        return
    }
    console.log(chalk.yellow("WARNING: every run burns real tokens and costs actual money."))
    if (!opts.yes) {
        const answer = await new Promise<string>((resolve) => {
            const rl = readline.createInterface({ input: process.stdin, output: process.stdout })
            rl.question("Run now? [y/N] ", (text) => { rl.close(); resolve(text) })
        })
        if (answer !== "y" && answer !== "Y")
            throw new Error("aborted -- no tests were run")
    }

    /*  step 5: launch one runner process per model with cases left, each into its
        own results directory, with the full model forcing of run_all_tests.sh  */
    const timestamp = new Date().toISOString().replace(/\.\d+Z$/, "").replace(/[T:]/g, "-")
    const globs     = selectedCases.map((caze) => caze.name)
    const runners: Runner[] = []
    const children: Promise<void>[] = []
    const childProcs: ReturnType<typeof execa>[] = []
    const outageFile = path.join(harnessRoot, "results", `.outage-${timestamp}`)
    for (const [ index, plan ] of plans.filter((plan) => plan.cases.length > 0).entries()) {
        const model      = plan.model
        const slug       = model.replace(/[^A-Za-z0-9._-]+/g, "-")
        const resultsDir = path.join(harnessRoot, "results", `${timestamp}-${slug}`)
        fs.mkdirSync(resultsDir, { recursive: true })
        const log    = fs.createWriteStream(path.join(resultsDir, "launcher.log"))
        const runner: Runner = {
            model, slug, total: plan.runs,
            done: 0, passed: 0, costUsd: 0, last: "", exitCode: null
        }
        runners.push(runner)
        const env: Record<string, string> = { ...process.env as Record<string, string> }
        const forced = [
            "ASE_TEST_MODEL", "ANTHROPIC_MODEL",
            "ANTHROPIC_DEFAULT_OPUS_MODEL", "ANTHROPIC_DEFAULT_SONNET_MODEL",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL"
        ]
        for (const name of forced)
            env[name] = model
        for (const name of [ "ASE_TEST_JUDGE_MODEL", "ASE_TEST_SIM_MODEL", "ASE_TEST_SIM_FORCE" ])
            env[name] = refModel
        env.ASE_TEST_REF_FALLBACK = refFallback

        /*  all runners share one gateway outage state, and they start staggered,
            so the batch does not open all its sessions at the same instant  */
        env.ASE_TEST_OUTAGE_FILE = outageFile
        if (env.ASE_TEST_START_DELAY === undefined)
            env.ASE_TEST_START_DELAY = String(index * 20)

        /*  gateway models get no prompt caching and are slower, so their budgets
            and timeouts are scaled up  */
        if (env.ASE_TEST_BUDGET_FACTOR === undefined && !/anthropic\.claude/.test(model))
            env.ASE_TEST_BUDGET_FACTOR = "3"
        if (env.ASE_TEST_TIME_FACTOR === undefined && !/anthropic\.claude/.test(model))
            env.ASE_TEST_TIME_FACTOR = "2"
        const argv  = [ "--import", "tsx", "src/ase-test.ts", ...plan.cases.map((caze) => caze.name),
            `--results=${resultsDir}`, ...opts.passThrough ]
        const child = execa("node", argv, { cwd: harnessRoot, env, reject: false, all: true, buffer: false })
        childProcs.push(child)
        const input = readline.createInterface({ input: child.all! })
        /*  only the final report line of a run counts ("<mark> <case> run <n> (<duration>, $<cost>..."),
            never a warning about it like "⚠ <case> run <n> (retry): evaluation failed (...)", and
            each run at most once  */
        const seen = new Set<string>()
        input.on("line", (raw) => {
            log.write(`${raw}\n`)
            const line = raw.replace(ansi, "")
            const run  = /^([✔✘−⚠]) (\S+ run \d+) \([^,()]+, \$\d+\.\d+/.exec(line)
            if (run !== null && !seen.has(run[2])) {
                seen.add(run[2])
                runner.done   += 1
                runner.passed += run[1] === "✔" ? 1 : 0
                const cost = /\$(\d+\.\d+)/.exec(line)
                if (cost !== null)
                    runner.costUsd += parseFloat(cost[1])
            }
            else if (/^▸ /.test(line))
                runner.last = line.slice(2, 60)
            draw()
        })
        children.push(child.then(({ exitCode }) => {
            runner.exitCode = exitCode ?? 1
            log.end()
            draw(true)
        }))
    }

    /*  step 6: progress visualization (one line per model, redrawn in place):
        throttled to 5 redraws per second, every line cut to the terminal width
        (a wrapped line would break the cursor-up count), each line overwritten
        instead of the whole block erased first, and the whole redraw written at
        once as a synchronized update (ignored by terminals without support)  */
    let lines   = 0
    let pending: ReturnType<typeof setTimeout> | null = null
    const render = (): void => {
        pending = null
        const width = Math.max(20, (process.stdout.columns ?? 120) - 1)
        const out   = runners.map((runner) => truncate(runnerLine(runner), width))
        process.stdout.write("\x1b[?2026h" + (lines > 0 ? `\x1b[${lines}A` : "") +
            out.map((line) => `\r\x1b[2K${line}`).join("\n") + "\n\x1b[?2026l")
        lines = out.length
    }
    const draw = (now = false): void => {
        if (now) {
            if (pending !== null)
                clearTimeout(pending)
            render()
        }
        else if (pending === null)
            pending = setTimeout(render, 200)
    }
    /*  an interrupt from the terminal reaches the runners directly (same process
        group), so the launcher only waits for their teardown, while a targeted
        SIGTERM is forwarded to them  */
    process.on("SIGINT",  () => { /*  wait for the runners  */ })
    process.on("SIGTERM", () => {
        for (const child of childProcs)
            child.kill("SIGTERM")
    })
    console.log("")
    draw(true)
    await Promise.all(children)
    draw(true)
    fs.rmSync(outageFile, { force: true })
    fs.rmSync(`${outageFile}.slow`, { force: true })

    /*  step 7: refresh the comparison report over all results  */
    console.log("")
    await execa("node", [ "--import", "tsx", "src/ase-test-compare.ts" ],
        { cwd: harnessRoot, stdio: "inherit", reject: false })
    /*  the verdict per runner from its summary: a runner whose executed cases
        all passed is a PASS even when the cost ceiling skipped further runs (it
        exits non-zero) or some cases stayed incomplete (both noted), and only an
        unreadable summary falls back to the exit code  */
    const worst = Math.max(...runners.map((runner) => runner.exitCode ?? 1))
    for (const runner of runners) {
        let verdict = runner.exitCode === 0 ? chalk.green("PASS") : chalk.red("FAIL")
        try {
            const file    = path.join(harnessRoot, "results", `${timestamp}-${runner.slug}`, "summary.json")
            const summary = JSON.parse(fs.readFileSync(file, "utf8")) as
                { cases?: { pass?: boolean, incomplete?: boolean, runs?: { outcome?: string }[] }[], aborted?: string }
            const cases   = summary.cases ?? []
            const failed  = cases.some((caze) => caze.pass !== true && caze.incomplete !== true
                && (caze.runs ?? []).some((run) => run.outcome !== "skipped"))
            const aborted = (summary.aborted ?? "") !== ""
            const missing = cases.filter((caze) => caze.pass !== true && caze.incomplete === true).length
            const notes   = [
                ...(missing > 0 ? [ `${missing} incomplete` ] : []),
                ...(aborted ? [ `aborted: ${summary.aborted}` ] : [])
            ]
            verdict = failed ? chalk.red("FAIL") :
                notes.length > 0 ? chalk.yellow(`PASS (${notes.join(", ")})`) : chalk.green("PASS")
        }
        catch (_err) {
            /*  keep the exit code based verdict  */
        }
        console.log(`${verdict} ${runner.model} ` + chalk.dim(`(results/${timestamp}-${runner.slug})`))
    }

    /*  one copyable command line that repeats this exact run  */
    console.log(chalk.dim(`repeat: ${repeatLine(globs, models, refModel, refFallback, onlyFailed, opts.passThrough)}`))
    process.exit(worst)
}

/*  entry point (skipped when imported for the offline picker tests)  */
if (process.argv[1] !== undefined && /ase-test-launch\.(?:ts|js)$/.test(process.argv[1]))
    main().catch((err: Error) => {
        console.error(chalk.red(err.message))
        process.exit(2)
    })
