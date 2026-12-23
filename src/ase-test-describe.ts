/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

import * as fs   from "node:fs"
import * as path from "node:path"

import chalk     from "chalk"

import type { TestCase, OracleSpec, Turns, Stage } from "./ase-test-case.js"
import { skillPrompt }                             from "./ase-test-session.js"

/*  normalize a string-or-list oracle value into a list  */
const asList = (value: string | string[] | undefined): string[] =>
    value === undefined ? [] : (Array.isArray(value) ? value : [ value ])

/*  render a list of regular expressions as "/re/" literals  */
const res = (list: string[]): string =>
    list.map((re) => `/${re}/`).join(", ")

/*  summarize one seeded fixture task file as "<id> (<status>, "<title>")"  */
const taskSummary = (file: string): string => {
    const text   = fs.readFileSync(file, "utf8")
    const id     = text.match(/^Id:\s*(\S+)\s*$/m)?.[1] ??
        path.basename(file).replace(/^TASK-(.+)\.md$/, "$1")
    const status = text.match(/^Status:\s*(\S+)\s*$/m)?.[1] ?? "?"
    const title  = text.match(/^#\s+(?:TASK:\s*)?(.+?)\s*$/m)?.[1] ?? "?"
    return `${id} (${status}, "${title}")`
}

/*  render the EXPECTED bullet of one oracle in human-readable prose, with the
    golden/rubric file contents of the LLM judge oracles inlined and indented  */
const describeOracle = (caze: TestCase, oracle: OracleSpec): string[] => {
    const lines: string[] = []
    const fileBlock = (file: string) => {
        for (const line of fs.readFileSync(file, "utf8").trimEnd().split("\n"))
            lines.push(`        ${line}`)
    }
    if ("notErrored" in oracle)
        lines.push("    - skill reports no \"▶ ERROR:\" line and the session succeeds")
    else if ("verdict" in oracle)
        lines.push(`    - verdict after label "${oracle.verdict.label}" is "${oracle.verdict.expect}"`)
    else if ("regex" in oracle) {
        const target = oracle.regex.in === "file" ? `file "${oracle.regex.file ?? "?"}"` : oracle.regex.in
        const match  = asList(oracle.regex.match)
        const not    = asList(oracle.regex.not)
        if (match.length > 0)
            lines.push(`    - ${target} matches ${res(match)}`)
        if (not.length > 0)
            lines.push(`    - ${target} does not match ${res(not)}`)
    }
    else if ("fileExists" in oracle)
        lines.push(`    - project file(s) exist: ${asList(oracle.fileExists).join(", ")}`)
    else if ("gitDiff" in oracle) {
        const spec = oracle.gitDiff
        if (spec.empty === true)
            lines.push("    - changeset diff is empty (no repository changes)")
        else if (spec.empty === false)
            lines.push("    - changeset diff is non-empty")
        if (spec.changed !== undefined && spec.changed.length > 0)
            lines.push(`    - changeset changes: ${spec.changed.join(", ")}`)
        if (spec.unchanged !== undefined && spec.unchanged.length > 0)
            lines.push(`    - changeset leaves untouched: ${spec.unchanged.join(", ")}`)
        if (spec.mustMatch !== undefined && spec.mustMatch.length > 0)
            lines.push(`    - changeset diff matches ${res(spec.mustMatch)}`)
        if (spec.mustNotMatch !== undefined && spec.mustNotMatch.length > 0)
            lines.push(`    - changeset diff does not match ${res(spec.mustNotMatch)}`)
    }
    else if ("taskStore" in oracle) {
        const spec = oracle.taskStore
        const name = spec.id !== undefined ? `task "${spec.id}"` : "task store"
        if (spec.exists !== undefined)
            lines.push(`    - ${name} does ${spec.exists ? "" : "not "}exist`)
        if (spec.status !== undefined)
            lines.push(`    - ${name} has status ${spec.status}`)
        if (spec.titleMatch !== undefined)
            lines.push(`    - ${name} title matches /${spec.titleMatch}/`)
        if (spec.bodyMatch !== undefined)
            lines.push(`    - ${name} body matches /${spec.bodyMatch}/`)
        if (spec.count !== undefined)
            lines.push(`    - task store holds ${spec.count} task(s)`)
    }
    else if ("toolSequence" in oracle) {
        const spec = oracle.toolSequence
        lines.push(`    - tool calls matching /${spec.only}/ ${spec.mode === "exact" ?
            "are exactly" : spec.mode === "prefix" ? "start with" : "contain in order"}: ${spec.calls.join(" -> ")}`)
    }
    else if ("textMetric" in oracle) {
        const spec   = oracle.textMetric
        const target = spec.in === "file" ? `file "${spec.file ?? "?"}"` : spec.in
        const bounds: string[] = []
        if (spec.minChars !== undefined) bounds.push(`>= ${spec.minChars} chars`)
        if (spec.maxChars !== undefined) bounds.push(`<= ${spec.maxChars} chars`)
        if (spec.minWords !== undefined) bounds.push(`>= ${spec.minWords} words`)
        if (spec.maxWords !== undefined) bounds.push(`<= ${spec.maxWords} words`)
        lines.push(`    - ${target} is ${bounds.join(" and ")}`)
    }
    else if ("exec" in oracle) {
        lines.push(`    - output of "${oracle.exec.command}" (in the project) matches the output of ` +
            `"${oracle.exec.reference}" (the oracle code, in the case directory) for ` +
            `${oracle.exec.stdin.length} stdin vector(s):`)
        for (const input of oracle.exec.stdin)
            lines.push(`        ${JSON.stringify(input)}`)
    }
    else if ("check" in oracle)
        lines.push(`    - check "${oracle.check.label ?? oracle.check.command}" exits with code 0 (in the project)`)
    else if ("suite" in oracle)
        lines.push(`    - hidden Python test suite "${path.relative(caze.dir, oracle.suite.dir)}" passes completely ` +
            "(copied into the project only after the last stage, run via \"python3 -m unittest\")")
    else if ("rubric" in oracle) {
        lines.push(`    - LLM judge scores the output against rubric "${path.relative(caze.dir, oracle.rubric.file)}" ` +
            `(threshold: ${oracle.rubric.threshold.toFixed(2)}, votes: ${oracle.rubric.votes}` +
            `${oracle.rubric.evidence !== "none" ? `, evidence: ${oracle.rubric.evidence}` : ""}):`)
        fileBlock(oracle.rubric.file)
    }
    else if ("similar" in oracle) {
        const target = oracle.similar.in === "taskBody" ?
            `task "${oracle.similar.id ?? "?"}" body` : oracle.similar.in
        lines.push(`    - LLM judge scores ${target} as semantically similar to ` +
            `"${path.relative(caze.dir, oracle.similar.expected)}" ` +
            `(threshold: ${oracle.similar.threshold.toFixed(2)}, votes: ${oracle.similar.votes}):`)
        fileBlock(oracle.similar.expected)
    }
    else if ("review" in oracle) {
        const thresholds = JSON.parse(fs.readFileSync(oracle.review.thresholds, "utf8")) as Record<string, unknown>
        const limits     = Object.entries(thresholds)
            .filter(([ key ]) => /^(recall|decoy)_/.test(key)).map(([ key, value ]) => `${key}: ${String(value)}`)
        lines.push(`    - ${oracle.review.in} is a review whose findings, matched by file and line against ` +
            `"${path.relative(caze.dir, oracle.review.expected)}", meet the thresholds of ` +
            `"${path.relative(caze.dir, oracle.review.thresholds)}" (${limits.join(", ")}), ` +
            "and no tool call accessed the benchmark or the ASE repository outside \"plugin/\", \"tool/\", and \"node_modules/\"")
    }
    return lines
}

/*  render the simulator line of the interactive turns of a case resp. stage  */
const describeTurns = (caze: TestCase, turns: Turns): string => {
    if (turns.simulator === "scripted") {
        const script = turns.scriptData!
        return `simulator: scripted "${path.relative(caze.dir, turns.script)}" ` +
            `(rules: ${script.rules?.length ?? 0}` +
            (script.default !== undefined ? `, default: "${script.default}"` : "") +
            (script.end     !== undefined ? `, end: /${script.end}/` : "") +
            `, max turns: ${turns.maxTurns})`
    }
    const model   = turns.model !== "" ? turns.model :
        (process.env.ASE_TEST_SIM_MODEL ?? "claude-haiku-5-5")
    const persona = turns.persona !== "" ?
        `"${path.relative(caze.dir, turns.persona)}"` : "(none)"
    return `simulator: llm persona ${persona} (model: ${model}, max turns: ${turns.maxTurns}` +
        (turns.reviewPlan ? ", reviews the plan" : "") +
        (turns.untilPlan  ? ", unavailable once the plan is approved" : "") + ")"
}

/*  render the permission mode line of a case resp. stage in plan mode  */
const describeMode = (stage: Stage): string =>
    `mode:      ${stage.permissionMode} permission mode (` +
    (stage.endAtPlan ? "the session ends at the approved \"ExitPlanMode\" call)" :
        "an approved \"ExitPlanMode\" call switches to \"acceptEdits\")")

/*  render the human-readable description of one test case: its exact input
    (prompt, fixture, simulator, resp. the stages) and its expected output
    (the oracles in prose)  */
export const describeCase = (caze: TestCase): string => {
    const lines: string[] = []
    lines.push(chalk.bold(caze.name) + " " + chalk.dim(`(runs: ${caze.runs}, minPass: ${caze.minPass}, ` +
        `${caze.staged ? `staged/${caze.stages.length}` :
            (caze.turns !== null ? `interactive/${caze.turns.simulator}` : "single-shot")}, ` +
        `timeout: ${caze.timeoutSec}s, budget: $${caze.maxUsd.toFixed(2)}` +
        (!caze.staged && caze.stages[0].maxAgentTurns !== null ? `, agent turns: ${caze.stages[0].maxAgentTurns}` : "") +
        (!caze.staged && caze.stages[0].maxToolCalls  !== null ? `, tool calls: ${caze.stages[0].maxToolCalls}`   : "") + ")"))

    /*  the input: the first user turn (of a single-skill case), the sandbox
        fixture, and the simulator  */
    lines.push(chalk.underline("  INPUT"))
    if (!caze.staged && caze.skill !== "")
        lines.push(`    prompt:    ${skillPrompt(caze.skill, caze.args)}`)
    else if (!caze.staged)
        lines.push(`    prompt:    ${caze.prompt.split("\n")[0]}` +
            (caze.prompt.includes("\n") ? chalk.dim(` (+${caze.prompt.split("\n").length - 1} more lines)`) : ""))
    const fixture: string[] = []
    fixture.push(`${caze.fixture.lifecycle} lifecycle`)
    if (caze.fixture.git)
        fixture.push("git repository")
    if (caze.fixture.files !== "")
        fixture.push(`files "${path.relative(caze.dir, caze.fixture.files)}"`)
    if (caze.fixture.config !== null)
        fixture.push(`config ${JSON.stringify(caze.fixture.config)}`)
    for (const task of caze.fixture.tasks)
        fixture.push(`task ${taskSummary(task)}`)
    if (caze.fixture.change !== null)
        fixture.push(`change commit "${caze.fixture.change.message}" of ` +
            `files "${path.relative(caze.dir, caze.fixture.change.files)}"` +
            (caze.fixture.change.delete.length > 0 ? ` (deleting ${caze.fixture.change.delete.join(", ")})` : ""))
    if (caze.fixture.nodeModules.length > 0)
        fixture.push(`linked node modules of the harness [ ${caze.fixture.nodeModules.join(", ")} ] (Git-excluded)`)
    if (caze.fixture.setup !== "")
        fixture.push(`setup script "${path.relative(caze.dir, caze.fixture.setup)}"`)
    if (!caze.fixture.headless)
        fixture.push("not headless (ASE_HEADLESS=false)")
    if (caze.fixture.mcp.length > 0)
        fixture.push(`MCP servers [ ${caze.fixture.mcp.join(", ")} ] of the developer's agent tool configuration`)
    lines.push(`    fixture:   ${fixture.join(", ")}`)
    if (!caze.staged && caze.stages[0].permissionMode !== "auto")
        lines.push(`    ${describeMode(caze.stages[0])}`)
    if (!caze.staged && !caze.stages[0].plugin)
        lines.push("    plugin:    none (a plain-agent baseline: any ASE trace aborts the run)")
    if (caze.disallowedTools.length > 0)
        lines.push(`    disallow:  ${caze.disallowedTools.join(", ")}`)
    if (caze.turns !== null)
        lines.push(`    ${describeTurns(caze, caze.turns)}`)

    /*  the stages of a staged case: their first user turns, simulators, and
        diagnostic oracles  */
    for (const [ index, stage ] of (caze.staged ? caze.stages : []).entries()) {
        const prompt = (stage.skill !== "" ? skillPrompt(stage.skill, stage.args) : stage.prompt).split("\n")
        lines.push(`    stage ${index + 1}:   ${prompt[0]}` +
            (prompt.length > 1 ? chalk.dim(` (+${prompt.length - 1} more lines)`) : "") +
            chalk.dim(` (timeout: ${stage.timeoutSec}s, budget: $${stage.maxUsd.toFixed(2)}` +
                (stage.maxAgentTurns !== null ? `, agent turns: ${stage.maxAgentTurns}` : "") +
                (stage.maxToolCalls  !== null ? `, tool calls: ${stage.maxToolCalls}`   : "") +
                (stage.cutoffOk ? ", cut-off at the agent turns is a planned stop" : "") + ")"))
        if (stage.permissionMode !== "auto")
            lines.push(`      ${describeMode(stage)}`)
        if (!stage.plugin)
            lines.push("      plugin:    none (a plain-agent baseline: any ASE trace aborts the run)")
        if (stage.turns !== null)
            lines.push(`      ${describeTurns(caze, stage.turns)}`)
        if (stage.oracles.length > 0) {
            lines.push("      diagnostic:")
            for (const oracle of stage.oracles)
                lines.push(...describeOracle(caze, oracle).map((line) => `    ${line}`))
        }
    }

    /*  the expected output: all oracles in prose  */
    lines.push(chalk.underline("  EXPECTED"))
    for (const oracle of caze.oracles)
        lines.push(...describeOracle(caze, oracle))
    return lines.join("\n")
}
