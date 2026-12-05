/*
**  compare.mts -- compare the arms of the ASE uplift benchmarks: reads all
**  "summary.json" files below the results base of one "run_uplift_test.sh"
**  invocation, groups their cases into benchmarks ("csvq": "one-shot",
**  "plan-mode", and "flow/csvq-grill"; else the first path segment of the
**  case, e.g. "lint" of "lint/ase"), and prints per benchmark one table over
**  outcome, hidden suite tests (with the test groups of the benchmark), exec
**  oracles, cost, and duration, plus the uplift line of the mean and best scores
**
**  Usage: node --import tsx uplift/compare.mts results/uplift-<timestamp>
*/

import * as fs   from "node:fs"
import * as path from "node:path"

type Oracle  = { kind: string, pass: boolean, detail?: string }
type Run     = { run: number, outcome: string, costUsd: number, durationMs: number, artifacts?: string, oracles: Oracle[] }
type Case    = { name: string, pass: boolean, runs: Run[] }
type Summary = { cases: Case[] }

const base = process.argv[2]
if (base === undefined) {
    console.error("usage: compare.mts <results-base-directory>")
    process.exit(2)
}

/*  the hidden test groups reported per benchmark, by the "test_<group>_" prefix of the test names  */
const GROUPS: Record<string, string[]> = {
    implement: [ "dom", "ifc", "arc", "imp", "reg", "con" ],
    lint:      [ "defect", "decoy", "reg" ],
    elicit:    [ "cli", "parse", "conv", "cat", "dup", "sign", "report", "month", "budget", "err" ],
    handoff:   [ "cli", "parse", "conv", "cat", "dup", "sign", "report", "month", "budget", "err" ],
    "handoff-gaps": [ "cli", "parse", "conv", "cat", "dup", "sign", "report", "month", "budget", "err" ],
    "elicit-gaps": [ "cli", "parse", "conv", "cat", "dup", "sign", "report", "month", "budget", "err" ],
    resume:    [ "cli", "parse", "conv", "cat", "dup", "sign", "report", "month", "budget", "err", "struct" ]
}

/*  the cases which additionally serve as an arm of another benchmark
    ("elicit/ase" implements in a fresh session, so it is the ASE arm of "handoff")  */
const SHARED: Record<string, string> = { "elicit/ase": "handoff", "elicit-gaps/ase": "handoff-gaps" }

/*  load all summary.json files below the base (a missing base yields no rows)  */
const summaries = (dir: string): Case[] => {
    if (!fs.existsSync(dir))
        return []
    const cases: Case[] = []
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
        const file = path.join(dir, entry.name)
        if (entry.isDirectory() && !/^run-\d+/.test(entry.name))
            cases.push(...summaries(file))
        else if (entry.isFile() && entry.name === "summary.json")
            cases.push(...(JSON.parse(fs.readFileSync(file, "utf8")) as Summary).cases)
    }
    return cases
}

/*  the benchmark and the arm of a case  */
const benchmarkOf = (name: string): { benchmark: string, arm: string } => {
    if (!name.includes("/") || name === "flow/csvq-grill")
        return { benchmark: "csvq", arm: name.split("/").at(-1)! }
    const segments = name.split("/")
    return { benchmark: segments[0], arm: segments.at(-1)! }
}

/*  the hidden suite tests passed/total of one run, parsed from the "suite"
    oracle detail ("12/12 tests passed" resp. "ran 12, failures 2, ...")  */
const suiteScore = (run: Run): [ number, number ] | null => {
    const detail = run.oracles.find((oracle) => oracle.kind === "suite")?.detail ?? ""
    let m = /^(\d+)\/(\d+) tests passed/.exec(detail)
    if (m !== null)
        return [ Number(m[1]), Number(m[2]) ]
    m = /^ran (\d+), failures (\d+), errors (\d+), skipped (\d+)/.exec(detail)
    if (m !== null && Number(m[1]) > 0)
        return [ Number(m[1]) - Number(m[2]) - Number(m[3]) - Number(m[4]), Number(m[1]) ]
    return null
}

/*  the passed/total tests per group of one run, parsed from its "suite.log"  */
const groupScores = (run: Run, groups: string[]): string => {
    const log = run.artifacts !== undefined ? path.join(run.artifacts, "suite.log") : ""
    if (log === "" || !fs.existsSync(log))
        return ""
    /*  the tests from their verbose headers, the failed ones from the summary headers
        (a test printing to stdout splits its verbose line, but never its header)  */
    const text   = fs.readFileSync(log, "utf8")
    const tests  = new Set([ ...text.matchAll(/^(test_\w+) \(/gm) ].map((m) => m[1]))
    const failed = new Set([ ...text.matchAll(/^(?:FAIL|ERROR): (test_\w+) \(/gm) ].map((m) => m[1]))
    const score  = new Map<string, [ number, number ]>(groups.map((group) => [ group, [ 0, 0 ] ]))
    for (const test of tests) {
        const entry = score.get(/^test_([a-z0-9]+)_/.exec(test)?.[1] ?? "")
        if (entry === undefined)
            continue
        entry[1] += 1
        if (!failed.has(test))
            entry[0] += 1
    }
    return groups.map((group) => `${group} ${score.get(group)![0]}/${score.get(group)![1]}`).join(", ")
}

/*  the user effort of one run: the replies of the (simulated) user, i.e. its
    free-text turns after the first prompt of each session, its answers to
    "AskUserQuestion", and its plan review feedback, with their words, counted
    over the transcripts of all sessions of the run  */
const userEffort = (run: Run): string => {
    if (run.artifacts === undefined || !fs.existsSync(run.artifacts))
        return "-"
    let turns = 0
    let words = 0
    const count = (text: string) => {
        turns += 1
        words += text.split(/\s+/).filter((word) => word !== "").length
    }
    for (const file of fs.readdirSync(run.artifacts).filter((name) => /^(?:stage-\d+-)?transcript\.jsonl$/.test(name))) {
        const tools = new Map<string, string>()
        let   first = true
        for (const line of fs.readFileSync(path.join(run.artifacts, file), "utf8").split("\n")) {
            if (line.trim() === "")
                continue
            const event = JSON.parse(line) as { type?: string, parent_tool_use_id?: string | null,
                message?: { content?: string | { type: string, id?: string, name?: string, tool_use_id?: string, content?: unknown }[] } }
            if (event.parent_tool_use_id !== null && event.parent_tool_use_id !== undefined)
                continue
            const content = event.message?.content
            if (event.type === "assistant" && Array.isArray(content)) {
                for (const block of content)
                    if (block.type === "tool_use")
                        tools.set(block.id!, block.name!)
            }
            else if (event.type === "user") {
                if (typeof content === "string") {
                    if (!first)
                        count(content)
                    first = false
                }
                else if (Array.isArray(content)) {
                    for (const block of content) {
                        const text = typeof block.content === "string" ? block.content :
                            (Array.isArray(block.content) ? (block.content as { text?: string }[]).map((part) => part.text ?? "").join(" ") : "")
                        if (block.type === "text" && first)
                            first = false
                        else if (block.type === "text")
                            count(String((block as { text?: string }).text ?? ""))
                        else if (block.type === "tool_result" && tools.get(block.tool_use_id!) === "AskUserQuestion")
                            count(text.replace(/^[^]*?have answered your questions?:/, ""))
                        else if (block.type === "tool_result" && tools.get(block.tool_use_id!) === "ExitPlanMode" &&
                            text.includes("The user did not approve the plan:"))
                            count(text.replace(/^[^]*?The user did not approve the plan:/, ""))
                    }
                }
            }
        }
    }
    return `${turns}/${words}`
}

/*  group the cases into benchmarks  */
const benchmarks = new Map<string, { arm: string, caze: Case }[]>()
for (const caze of summaries(base)) {
    const { benchmark, arm } = benchmarkOf(caze.name)
    for (const name of [ benchmark, ...(SHARED[caze.name] !== undefined ? [ SHARED[caze.name] ] : []) ]) {
        if (!benchmarks.has(name))
            benchmarks.set(name, [])
        benchmarks.get(name)!.push({ arm, caze })
    }
}
if (benchmarks.size === 0) {
    console.error(`compare: no runs found below "${base}"`)
    process.exit(2)
}

/*  render per benchmark the per-run rows plus the closing uplift line  */
for (const [ benchmark, arms ] of [ ...benchmarks.entries() ].sort(([ a ], [ b ]) => a.localeCompare(b))) {
    const groups = GROUPS[benchmark] ?? []
    const rows: string[][] = [ [ "arm", "run", "outcome", "suite tests",
        ...(groups.length > 0 ? [ "test groups" ] : []), "exec oracles", "user turns/words", "cost", "duration" ] ]
    const uplift: string[] = []
    for (const { arm, caze } of arms.sort((a, b) => a.arm.localeCompare(b.arm))) {
        const scores: number[] = []
        let   total = 0
        let   cost  = 0
        for (const run of caze.runs) {
            const execs = run.oracles.filter((oracle) => oracle.kind === "exec")
            const suite = suiteScore(run)
            if (suite !== null) {
                scores.push(suite[0])
                total = suite[1]
            }
            else if (run.outcome !== "error" && run.outcome !== "skipped")
                scores.push(0)
            cost += run.costUsd
            rows.push([ arm, String(run.run), run.outcome, suite !== null ? `${suite[0]}/${suite[1]}` : "0/?",
                ...(groups.length > 0 ? [ groupScores(run, groups) ] : []),
                execs.length > 0 ? `${execs.filter((oracle) => oracle.pass).length}/${execs.length}` : "-",
                userEffort(run), `$${run.costUsd.toFixed(2)}`, `${(run.durationMs / 60000).toFixed(1)}m` ])
        }
        const mean = scores.length > 0 ? scores.reduce((sum, score) => sum + score, 0) / scores.length : NaN
        const best = scores.length > 0 ? Math.max(...scores) : NaN
        uplift.push(`${arm} mean ${Number.isNaN(mean) ? "-" : mean.toFixed(1)}/${total || "?"} ` +
            `best ${Number.isNaN(best) ? "-" : best}/${total || "?"} ` +
            `($${(caze.runs.length > 0 ? cost / caze.runs.length : 0).toFixed(2)}/run)`)
    }
    const width = rows[0].map((_, i) => Math.max(...rows.map((row) => row[i].length)))
    const line  = (row: string[]) => "| " + row.map((cell, i) => cell.padEnd(width[i])).join(" | ") + " |"
    console.log("")
    console.log(`## ${benchmark}`)
    console.log("")
    console.log(line(rows[0]))
    console.log("|" + width.map((w) => "-".repeat(w + 2)).join("|") + "|")
    for (const row of rows.slice(1))
        console.log(line(row))
    console.log("")
    console.log(`uplift (hidden suite tests): ${uplift.join(", ")}`)
}
