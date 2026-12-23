/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

import * as fs   from "node:fs"
import * as os   from "node:os"
import * as path from "node:path"

import { execa } from "execa"

import type { TestCase, OracleSpec } from "./ase-test-case.js"
import type { Sandbox }              from "./ase-test-sandbox.js"
import type { SessionResult }        from "./ase-test-session.js"
import { judgeRubric, judgeSimilar } from "./ase-test-judge.js"
import { reviewScore }               from "./ase-test-review.js"

/*  the verdict of one oracle (with the raw judge scores of the LLM judge oracles resp. the
    metrics of the review oracle), where a diagnostic oracle of a stage explains a failure,
    but never decides the verdict  */
export type OracleResult = {
    kind: string, pass: boolean, detail: string, scores?: number[], diagnostic?: boolean, log?: string,
    metrics?: Record<string, unknown>
}

/*  whether a skill reported an error in its main-thread text blocks, as the skills report
    their errors as "▶ ERROR: ..." while the agent tool still exits successfully
    (see "skillErrored" of "tool/src/ase-agent-runtime-tool.ts")  */
export const skillErrored = (output: string[], ownSkills: string[] = []): boolean => {
    /*  an "ERROR:" at the start of a text block, resp. a "▶ ERROR:" anywhere  */
    const lines = output.map((text) => text.trim()).flatMap((text) =>
        text.split("\n").map((line, index) => ({ line: line.trim(), first: index === 0 })))
    const named = (line: string): string =>
        /✪ skill: \*\*(?:ase:)?([a-z0-9-]+)\*\*/.exec(line)?.[1] ?? ""
    const own   = new Set(ownSkills.map((skill) => skill.replace(/^ase:/, "")))
    return lines.some(({ line, first }, index) => {
        if (!/▶ ERROR:/.test(line) && !(first && /^ERROR:/.test(line)))
            return false

        /*  the error of a nested foreign skill (e.g. "ase-meta-search" without a
            search backend) counts only if no own skill finished after it, as the
            calling skill then recovered from it  */
        const skill = named(line)
        if (skill === "" || own.size === 0 || own.has(skill))
            return true
        return !lines.slice(index + 1).some(({ line: later }) =>
            own.has(named(later)) && /▶ status: \*\*skill finished\*\*/.test(later))
    })
}

/*  whether a skill produced any output of its own at all, recognized by the
    "⧉ **ASE**" header or the "▶ ERROR:" line of the skill output conventions
    (see "plugin/meta/ase-skill.md"), which separates a session crashing before
    the skill ran (infrastructure) from a skill failing (a case failure)  */
export const skillSpoke = (output: string[]): boolean =>
    output.some((line) => /⧉ \*\*ASE\*\*|▶ ERROR:/.test(line))

/*  quote a literal string for interpolation into a regular expression  */
const reQuote = (text: string): string =>
    text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")

/*  the last verdict word following the label <label> in the output lines of a
    skill (see "verdictOf" of "tool/src/ase-agent-runtime-tool.ts")  */
export const verdictOf = (output: string[], label: string): string => {
    const re = new RegExp(`${reQuote(label)}\\W*([A-Z]+)`)
    let verdict = ""
    for (const line of output) {
        const m = re.exec(line)
        if (m !== null)
            verdict = m[1]
    }
    return verdict
}

/*  run a Git command in the sandbox project  */
const git = async (sandbox: Sandbox, args: string[], env: Record<string, string> = {}) =>
    execa("git", args, {
        cwd: sandbox.project, env: { ...sandbox.env, ...env }, extendEnv: false,
        stdin: "ignore", timeout: 60 * 1000
    })

/*  the text-only unified diff of the change set of the sandbox project against the
    fixture commit, including untracked files, captured through a temporary index so
    the real index stays untouched (see "gitChangesetDiff" of
    "tool/src/ase-agent-runtime-exec.ts")  */
export const changesetDiff = async (sandbox: Sandbox): Promise<string> => {
    if (sandbox.baseRef === "")
        return ""
    const args  = [ "--no-color", "--no-ext-diff" ]
    const paths = [ "--", ".", ":(exclude).ase" ]
    const { stdout: index } = await git(sandbox, [ "rev-parse", "--path-format=absolute", "--git-path", "index" ])
    const temp = await fs.promises.mkdtemp(path.join(os.tmpdir(), "ase-test-index-"))
    try {
        const env = { GIT_INDEX_FILE: path.join(temp, "index") }
        await fs.promises.copyFile(index.trim(), env.GIT_INDEX_FILE).catch((err: unknown) => {
            if ((err as NodeJS.ErrnoException).code !== "ENOENT")
                throw err
        })

        /*  drop the ASE state afterwards instead of excluding it by pathspec, as
            Git refuses to add an explicitly named path which is ignored  */
        await git(sandbox, [ "add", "--all", "--", "." ], env)
        await git(sandbox, [ "rm", "-r", "-f", "-q", "--cached", "--ignore-unmatch", "--", ".ase" ], env)
        const { stdout: diff } = await git(sandbox, [ "diff", "--cached", ...args, sandbox.baseRef, ...paths ], env)
        return diff !== "" && !diff.endsWith("\n") ? `${diff}\n` : diff
    }
    finally {
        await fs.promises.rm(temp, { recursive: true, force: true })
    }
}

/*  the file paths touched by a unified diff  */
export const diffPaths = (diff: string): string[] => {
    const paths: string[] = []
    for (const m of diff.matchAll(/^diff --git a\/(.+?) b\/(.+)$/gm)) {
        paths.push(m[1])
        if (m[2] !== m[1])
            paths.push(m[2])
    }
    return paths
}

/*  the frontmatter and body of a task plan file of the file task store  */
const taskFile = (sandbox: Sandbox, id: string): { front: Record<string, string>, body: string } | null => {
    const file = path.join(sandbox.project, ".ase", "task", `TASK-${id}.md`)
    if (!fs.existsSync(file))
        return null
    const text  = fs.readFileSync(file, "utf8")
    const m     = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(text)
    const front: Record<string, string> = {}
    for (const line of (m?.[1] ?? "").split(/\r?\n/)) {
        const kv = /^([A-Za-z]+):[ \t]*(.*)$/.exec(line)
        if (kv !== null)
            front[kv[1]] = kv[2].trim()
    }
    return { front, body: m?.[2] ?? text }
}

/*  the target text of a "regex", "textMetric", or "similar" oracle: "lastMessage"
    is the last assistant text block, "output" all assistant text, "dialog" the
    user/assistant texts without tool calls (not the "transcript.md" artifact),
    "file" a project file, and "taskBody" the body of a task plan, where a missing
    file or task yields null (the oracle must fail then, as matching "not" patterns
    or length bounds against an empty string would pass vacuously)  */
const targetText = (spec: { in: string, file?: string, id?: string }, caze: TestCase,
    sandbox: Sandbox, result: SessionResult): string | null => {
    if (spec.in === "lastMessage")
        return result.lastText
    else if (spec.in === "output")
        return result.output.join("\n")
    else if (spec.in === "dialog")
        return result.dialog.map((entry) => `${entry.role}: ${entry.text}`).join("\n")
    else if (spec.in === "taskBody")
        return taskFile(sandbox, spec.id!)?.body ?? null
    else {
        if (spec.file === undefined)
            throw new Error(`case "${caze.name}": oracle target "file" requires the "file" key`)
        const file = path.resolve(sandbox.project, spec.file)
        return fs.existsSync(file) ? fs.readFileSync(file, "utf8") : null
    }
}

/*  the failure detail of a missing target of a "regex", "textMetric", or "similar" oracle  */
const targetMissing = (spec: { in: string, file?: string, id?: string }): string =>
    spec.in === "taskBody" ? `target task "${spec.id}" missing` : `target file "${spec.file}" missing`

/*  evaluate the oracles of a test case (resp. of one of its stages) against the
    outcome of one run (resp. of one stage)  */
export const oraclesRun = async (oracles: OracleSpec[], caze: TestCase, sandbox: Sandbox,
    result: SessionResult, diff: string): Promise<OracleResult[]> => {
    const results: OracleResult[] = []
    const asList  = (value: string | string[] | undefined): string[] =>
        value === undefined ? [] : (Array.isArray(value) ? value : [ value ])
    for (const oracle of oracles) {
        if ("notErrored" in oracle) {
            const errored = result.errored || skillErrored(result.mainBlocks, caze.stages.map((stage) => stage.skill))
            results.push({
                kind: "notErrored", pass: !errored,
                detail: errored ? (result.failure !== "" ? result.failure : "skill reported \"▶ ERROR:\"") : "no error"
            })
        }
        else if ("verdict" in oracle) {
            const verdict = verdictOf(result.output, oracle.verdict.label)
            results.push({
                kind: "verdict", pass: verdict === oracle.verdict.expect,
                detail: `expected "${oracle.verdict.expect}", got "${verdict}"`
            })
        }
        else if ("regex" in oracle) {
            const text = targetText(oracle.regex, caze, sandbox, result)
            if (text === null) {
                results.push({ kind: "regex", pass: false, detail: targetMissing(oracle.regex) })
                continue
            }
            const flags   = oracle.regex.flags
            const missing = asList(oracle.regex.match).filter((re) => !new RegExp(re, flags).test(text))
            const illegal = asList(oracle.regex.not).filter((re) => new RegExp(re, flags).test(text))
            results.push({
                kind: "regex", pass: missing.length === 0 && illegal.length === 0,
                detail: [
                    ...missing.map((re) => `missing match: ${re}`),
                    ...illegal.map((re) => `forbidden match: ${re}`)
                ].join(", ") || "all patterns satisfied"
            })
        }
        else if ("fileExists" in oracle) {
            const missing = asList(oracle.fileExists)
                .filter((file) => !fs.existsSync(path.resolve(sandbox.project, file)))
            results.push({
                kind: "fileExists", pass: missing.length === 0,
                detail: missing.length > 0 ? `missing: ${missing.join(", ")}` : "all files exist"
            })
        }
        else if ("gitDiff" in oracle) {
            const spec    = oracle.gitDiff
            const touched = diffPaths(diff)
            const faults: string[] = []
            if (spec.empty === true  && diff !== "")
                faults.push("diff is not empty")
            if (spec.empty === false && diff === "")
                faults.push("diff is empty")
            for (const file of spec.changed ?? [])
                if (!touched.includes(file))
                    faults.push(`unchanged: ${file}`)
            for (const file of spec.unchanged ?? [])
                if (touched.includes(file))
                    faults.push(`changed: ${file}`)
            for (const re of spec.mustMatch ?? [])
                if (!new RegExp(re, "m").test(diff))
                    faults.push(`missing match: ${re}`)
            for (const re of spec.mustNotMatch ?? [])
                if (new RegExp(re, "m").test(diff))
                    faults.push(`forbidden match: ${re}`)
            results.push({
                kind: "gitDiff", pass: faults.length === 0,
                detail: faults.join(", ") || `diff touches [ ${touched.join(", ")} ]`
            })
        }
        else if ("taskStore" in oracle) {
            const spec   = oracle.taskStore
            const store  = path.join(sandbox.project, ".ase", "task")
            const faults: string[] = []
            if (spec.count !== undefined) {
                const count = fs.existsSync(store) ?
                    fs.readdirSync(store).filter((file) => /^TASK-.+\.md$/.test(file)).length : 0
                if (count !== spec.count)
                    faults.push(`expected ${spec.count} tasks, found ${count}`)
            }
            if (spec.id !== undefined) {
                const task = taskFile(sandbox, spec.id)
                if ((spec.exists ?? true) !== (task !== null))
                    faults.push(task === null ? `task "${spec.id}" missing` : `task "${spec.id}" exists`)
                if (task !== null) {
                    if (spec.status !== undefined && task.front.Status !== spec.status)
                        faults.push(`expected status "${spec.status}", got "${task.front.Status ?? ""}"`)
                    if (spec.titleMatch !== undefined) {
                        const title = /^#\s+TASK:\s*(.*)$/m.exec(task.body)?.[1] ?? ""
                        if (!new RegExp(spec.titleMatch, "i").test(title))
                            faults.push(`title "${title}" does not match "${spec.titleMatch}"`)
                    }
                    if (spec.bodyMatch !== undefined && !new RegExp(spec.bodyMatch, "im").test(task.body))
                        faults.push(`body does not match "${spec.bodyMatch}"`)
                }
            }
            results.push({
                kind: "taskStore", pass: faults.length === 0,
                detail: faults.join(", ") || "task store as expected"
            })
        }
        else if ("toolSequence" in oracle) {
            const spec   = oracle.toolSequence
            const only   = new RegExp(spec.only)
            const called = result.messages
                .filter((msg) => msg.type === "assistant")
                .flatMap((msg) => ((msg.message?.content ?? []) as { type: string, name?: string }[])
                    .filter((block) => block.type === "tool_use")
                    .map((block) => block.name ?? ""))
                .filter((name) => only.test(name))
                .map((name) => name.split("__").at(-1) ?? name)
            let fault = ""
            if (spec.mode === "exact" || spec.mode === "prefix") {
                const n = spec.mode === "exact" ? Math.max(called.length, spec.calls.length) : spec.calls.length
                for (let i = 0; i < n; i++)
                    if (called[i] !== spec.calls[i]) {
                        fault = called[i]     === undefined ? `call ${i + 1} missing, expected "${spec.calls[i]}"` :
                            spec.calls[i] === undefined ? `unexpected call ${i + 1} "${called[i]}"` :
                                `call ${i + 1} was "${called[i]}", expected "${spec.calls[i]}"`
                        break
                    }
            }
            else {
                let at = 0
                for (const name of called)
                    if (at < spec.calls.length && name === spec.calls[at])
                        at++
                if (at < spec.calls.length)
                    fault = `call "${spec.calls[at]}" missing or out of order`
            }
            results.push({
                kind: "toolSequence", pass: fault === "",
                detail: fault !== "" ? `${fault} (got: ${called.join(", ") || "none"})` : "call sequence as expected"
            })
        }
        else if ("textMetric" in oracle) {
            const spec = oracle.textMetric
            const text = targetText(spec, caze, sandbox, result)
            if (text === null) {
                results.push({ kind: "textMetric", pass: false, detail: targetMissing(spec) })
                continue
            }
            const chars = text.length
            const words = text.trim() === "" ? 0 : text.trim().split(/\s+/).length
            const faults: string[] = []
            if (spec.minChars !== undefined && chars < spec.minChars) faults.push(`chars ${chars} < ${spec.minChars}`)
            if (spec.maxChars !== undefined && chars > spec.maxChars) faults.push(`chars ${chars} > ${spec.maxChars}`)
            if (spec.minWords !== undefined && words < spec.minWords) faults.push(`words ${words} < ${spec.minWords}`)
            if (spec.maxWords !== undefined && words > spec.maxWords) faults.push(`words ${words} > ${spec.maxWords}`)
            results.push({
                kind: "textMetric", pass: faults.length === 0,
                detail: faults.join(", ") || `chars: ${chars}, words: ${words}`
            })
        }
        else if ("exec" in oracle) {
            const spec    = oracle.exec
            const timeout = spec.timeoutSec * 1000
            const norm    = (text: string): string =>
                text.split("\n").map((line) => line.replace(/\s+$/, "")).join("\n").replace(/\n+$/, "")
            const run     = (command: string, cwd: string, input: string) =>
                execa(command, { shell: true, cwd, env: sandbox.env, extendEnv: false, input, timeout, reject: false })
            const faults: string[] = []
            for (const [ index, input ] of spec.stdin.entries()) {
                const expected = await run(spec.reference, caze.dir, input)
                if (expected.exitCode !== 0) {
                    faults.push(`vector ${index}: reference command failed (exit ${expected.exitCode})`)
                    continue
                }
                const actual = await run(spec.command, sandbox.project, input)
                if (actual.exitCode !== 0)
                    faults.push(`vector ${index}: command failed (exit ${actual.exitCode}): ` +
                        `${actual.stderr.split("\n")[0] ?? ""}`)
                else if (norm(actual.stdout) !== norm(expected.stdout))
                    faults.push(`vector ${index}: expected ${JSON.stringify(norm(expected.stdout))}, ` +
                        `got ${JSON.stringify(norm(actual.stdout))}`)
            }
            results.push({
                kind: "exec", pass: faults.length === 0,
                detail: faults.join("; ") || `${spec.stdin.length}/${spec.stdin.length} vectors match`
            })
        }
        else if ("check" in oracle) {
            const spec  = oracle.check
            const check = await execa(spec.command, {
                shell: true, cwd: sandbox.project, env: { ...sandbox.env, CASE_DIR: caze.dir }, extendEnv: false,
                stdin: "ignore", timeout: spec.timeoutSec * 1000, reject: false, all: true
            })
            const tail  = (check.all ?? "").trim().split("\n").slice(-5).join(" / ")
            results.push({
                kind: "check", pass: check.exitCode === 0,
                detail: `${spec.label ?? spec.command.slice(0, 60)}: ` +
                    (check.exitCode === 0 ? "ok" : `failed (exit ${check.exitCode ?? "timeout"})${tail !== "" ? `: ${tail}` : ""}`)
            })
        }
        else if ("suite" in oracle) {
            /*  copy the hidden suite into the project only now (after the changeset diff
                was taken) and run it there, where the project root is on the module path  */
            const spec   = oracle.suite
            const name   = path.basename(spec.dir)
            const target = path.join(sandbox.project, name)
            if (fs.existsSync(target)) {
                results.push({ kind: "suite", pass: false, detail: `suite directory "${name}" already exists in the project` })
                continue
            }
            await fs.promises.cp(spec.dir, target, { recursive: true })
            const run = await execa("python3", [ "-m", "unittest", "discover", "-s", name, "-v" ], {
                cwd: sandbox.project, env: { ...sandbox.env, PYTHONDONTWRITEBYTECODE: "1" }, extendEnv: false,
                stdin: "ignore", all: true, timeout: spec.timeoutSec * 1000, reject: false
            })
            /*  take the counts from the final summary only, and the failures from the
                summary headers of the suite's own test modules only, as a test may quote
                the output of another unittest run (e.g. of the project's tests) in its
                assertion message  */
            const text     = String(run.all ?? "").replace(/\r\n/g, "\n")
            const tail     = text.slice(text.lastIndexOf("\nRan ") + 1)
            const ran      = Number(/^Ran (\d+) tests?/m.exec(tail)?.[1] ?? 0)
            const final    = tail.split("\n").find((line) => /^(?:OK|FAILED)\b/.test(line)) ?? ""
            const failures = Number(/failures=(\d+)/.exec(final)?.[1] ?? 0)
            const errors   = Number(/errors=(\d+)/.exec(final)?.[1] ?? 0)
            const skipped  = Number(/skipped=(\d+)/.exec(final)?.[1] ?? 0)
            const modules  = new Set(fs.readdirSync(target)
                .filter((file) => file.endsWith(".py")).map((file) => file.replace(/\.py$/, "")))
            const failed   = [ ...new Set([
                ...[ ...text.matchAll(/^(FAIL|ERROR): (\w+) \((\w+)\./gm) ]
                    .filter((m) => modules.has(m[3])).map((m) => `${m[2]} (${m[1]})`),
                ...[ ...text.matchAll(/^(\w+) \((\w+)\..*?\)(?:\n.*?)? \.\.\. (skipped|unexpected success)\b/gm) ]
                    .filter((m) => modules.has(m[2])).map((m) => `${m[1]} (${m[3]})`)
            ]) ]
            const pass     = run.exitCode === 0 && ran > 0 && failures === 0 && errors === 0 && skipped === 0
            results.push({
                kind: "suite", pass, log: text,
                detail: pass ? `${ran}/${ran} tests passed` :
                    `ran ${ran}, failures ${failures}, errors ${errors}, skipped ${skipped}` +
                    (failed.length > 0 ? `; not passed: ${failed.join(", ")}` : "") +
                    (run.timedOut ? `; timeout after ${spec.timeoutSec}s` : "") +
                    (ran === 0 ? `; ${text.trim().split("\n").at(-1) ?? ""}` : "")
            })
        }
        else if ("rubric" in oracle)
            results.push(await judgeRubric(sandbox, result, oracle.rubric, diff))
        else if ("similar" in oracle) {
            const spec = oracle.similar
            const text = targetText(spec, caze, sandbox, result)
            if (text === null) {
                results.push({ kind: "similar", pass: false, detail: targetMissing(spec) })
                continue
            }
            results.push(await judgeSimilar(sandbox, fs.readFileSync(spec.expected, "utf8"), text, spec))
        }
        else if ("review" in oracle) {
            const spec = oracle.review
            const text = targetText(spec, caze, sandbox, result) ?? ""
            results.push(reviewScore(text, spec.expected, spec.thresholds, result.messages))
        }
    }
    return results
}
