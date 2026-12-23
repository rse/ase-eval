/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

import * as fs   from "node:fs"
import * as path from "node:path"
import * as url  from "node:url"

import { z }     from "zod"
import YAML      from "yaml"

import { scriptLoad }  from "./ase-test-simulator.js"
import type { Script } from "./ase-test-simulator.js"
import { reviewLeaks } from "./ase-test-review.js"

/*  the harness root (this module lives in "<harness>/src/"), e.g. for the node modules of the fixtures  */
const casesHarnessRoot = path.resolve(path.dirname(url.fileURLToPath(import.meta.url)), "..")

/*  the oracle specifications: each oracle is an object with exactly one key
    naming the oracle kind, mirroring the evaluation criteria of the agent
    engine (see "tool/src/ase-agent-runtime-engine.ts", "DefinedCore.evaluate"),
    where all oracle defaults live here only (the parsed specs are complete)  */
const oracleSchema = z.union([

    /*  the skill reported no "▶ ERROR:" line (see "skillErrored" of
        "tool/src/ase-agent-runtime-tool.ts") and the session itself succeeded  */
    z.strictObject({ notErrored: z.literal(true) }),

    /*  the last verdict word following a label matches (see "verdictOf")  */
    z.strictObject({
        verdict: z.strictObject({
            label:        z.string(),
            expect:       z.string()
        })
    }),

    /*  regular expressions which must (not) match a target text  */
    z.strictObject({
        regex: z.strictObject({
            in:           z.enum([ "lastMessage", "output", "dialog", "file" ]).default("lastMessage"),
            file:         z.string().optional(),
            flags:        z.string().default("m"),
            match:        z.union([ z.string(), z.array(z.string()) ]).optional(),
            not:          z.union([ z.string(), z.array(z.string()) ]).optional()
        })
    }),

    /*  files which must exist in the sandbox project after the run  */
    z.strictObject({ fileExists: z.union([ z.string(), z.array(z.string()) ]) }),

    /*  the Git changeset diff of the run (against the fixture commit)  */
    z.strictObject({
        gitDiff: z.strictObject({
            empty:        z.boolean().optional(),
            changed:      z.array(z.string()).optional(),
            unchanged:    z.array(z.string()).optional(),
            mustMatch:    z.array(z.string()).optional(),
            mustNotMatch: z.array(z.string()).optional()
        })
    }),

    /*  the state of the file task store (".ase/task/") after the run  */
    z.strictObject({
        taskStore: z.strictObject({
            id:           z.string().optional(),
            exists:       z.boolean().optional(),
            status:       z.string().optional(),
            titleMatch:   z.string().optional(),
            bodyMatch:    z.string().optional(),
            count:        z.number().int().optional()
        })
    }),

    /*  the order of the tool calls of the session: the names (matched by
        their suffix after the last "__") of the calls matching "only", which
        must equal "calls" ("exact"), start with them ("prefix"), or contain
        them in order ("subsequence")  */
    z.strictObject({
        toolSequence: z.strictObject({
            calls:        z.array(z.string()).min(1),
            mode:         z.enum([ "exact", "prefix", "subsequence" ]).default("subsequence"),
            only:         z.string().default("^mcp__")
        })
    }),

    /*  length metrics of a target text  */
    z.strictObject({
        textMetric: z.strictObject({
            in:           z.enum([ "lastMessage", "output", "file" ]).default("lastMessage"),
            file:         z.string().optional(),
            minChars:     z.number().int().optional(),
            maxChars:     z.number().int().optional(),
            minWords:     z.number().int().optional(),
            maxWords:     z.number().int().optional()
        })
    }),

    /*  a behavioral comparison: a command run in the sandbox project must produce
        the same stdout as a case-local reference command (the "oracle code", run
        in the case directory) for every stdin vector  */
    z.strictObject({
        exec: z.strictObject({
            command:      z.string(),
            reference:    z.string(),
            stdin:        z.array(z.string()).min(1),
            timeoutSec:   z.number().int().min(1).default(10)
        })
    }),

    /*  a shell check: a command run in the sandbox project (with the case directory
        in "$CASE_DIR") passes on exit code 0, e.g. an assertion on the Git state  */
    z.strictObject({
        check: z.strictObject({
            command:      z.string(),
            label:        z.string().optional(),
            timeoutSec:   z.number().int().min(1).default(30)
        })
    }),

    /*  a hidden Python unit-test suite: the case-local directory is copied into
        the sandbox project only after the last stage and run there, where it
        passes only if every discovered test ran and passed  */
    z.strictObject({
        suite: z.strictObject({
            dir:          z.string(),
            timeoutSec:   z.number().int().min(1).default(120)
        })
    }),

    /*  an LLM judge scoring the run output against a rubric (majority of votes)  */
    z.strictObject({
        rubric: z.strictObject({
            file:         z.string(),
            threshold:    z.number().min(0).max(1).default(0.7),
            votes:        z.number().int().min(1).default(3),
            evidence:     z.enum([ "none", "diffstat" ]).default("none")
        })
    }),

    /*  an LLM judge scoring the semantic similarity of a target text against
        the golden expected output of a file (majority of votes)  */
    z.strictObject({
        similar: z.strictObject({
            expected:     z.string(),
            in:           z.enum([ "lastMessage", "output", "dialog", "taskBody" ]).default("lastMessage"),
            id:           z.string().optional(),
            threshold:    z.number().min(0).max(1).default(0.7),
            votes:        z.number().int().min(1).default(3)
        })
    }),

    /*  a deterministic scoring of the findings table of an "ase-repo-review" output
        against the expected-results list and the thresholds of a review benchmark
        case (see "cases/review/" and "src/review/"), with a contamination check of all tool calls  */
    z.strictObject({
        review: z.strictObject({
            expected:     z.string(),
            thresholds:   z.string(),
            in:           z.enum([ "lastMessage", "output" ]).default("lastMessage")
        })
    })
])
export type OracleSpec = z.infer<typeof oracleSchema>

/*  the schema of the interactive turns of a session, where "reviewPlan" lets the
    simulated user review an "ExitPlanMode" plan (instead of its auto-approval) and
    "untilPlan" makes the user unavailable once a plan is approved  */
const turnsSchema = z.strictObject({
    simulator:  z.enum([ "scripted", "llm" ]),
    script:     z.string().optional(),
    persona:    z.string().optional(),
    model:      z.string().optional(),
    maxTurns:   z.number().int().min(1).optional(),
    reviewPlan: z.boolean().optional(),
    untilPlan:  z.boolean().optional()
})

/*  the schema of one stage of a staged case: a session of its own in the shared
    sandbox (a skill or a free-text prompt), with its own limits and its diagnostic
    (never verdict-deciding) oracles, where "endAtPlan" ends the session right at
    an approved plan and "cutoffOk" turns a hit "maxAgentTurns" cap into a planned stop  */
const stageSchema = z.strictObject({
    skill:      z.string().optional(),
    promptFile: z.string().optional(),
    permissionMode: z.enum([ "plan" ]).optional(),
    plugin:     z.boolean().optional(),
    endAtPlan:  z.boolean().optional(),
    cutoffOk:   z.boolean().optional(),
    args:       z.string().optional(),
    timeoutSec: z.number().int().min(1).optional(),
    maxAgentTurns: z.number().int().min(1).optional(),
    maxToolCalls: z.number().int().min(1).optional(),
    budget:     z.strictObject({
        maxUsd:     z.number().positive()
    }).optional(),
    turns:      turnsSchema.optional(),
    disallowedTools: z.array(z.string()).optional(),
    oracles:    z.array(oracleSchema).optional()
})

/*  the schema of a "case.yaml" file (unknown keys are errors)  */
const caseSchema = z.strictObject({
    skill:      z.string().optional(),
    args:       z.string().optional(),
    promptFile: z.string().optional(),
    permissionMode: z.enum([ "plan" ]).optional(),
    plugin:     z.boolean().optional(),
    stages:     z.array(stageSchema).min(1).optional(),
    runs:       z.number().int().min(1).optional(),
    minPass:    z.number().int().min(1).optional(),
    failHint:   z.string().optional(),
    timeoutSec: z.number().int().min(1).optional(),
    maxAgentTurns: z.number().int().min(1).optional(),
    maxToolCalls: z.number().int().min(1).optional(),
    budget:     z.strictObject({
        maxUsd:     z.number().positive()
    }).optional(),
    fixture:    z.strictObject({
        git:        z.boolean().optional(),
        lifecycle:  z.string().optional(),
        config:     z.record(z.string(), z.unknown()).optional(),
        tasks:      z.array(z.string()).optional(),
        files:      z.string().optional(),
        nodeModules: z.array(z.string().regex(/^(?:@[a-z0-9._-]+\/)?[a-z0-9._-]+$/)).optional(),
        setup:      z.string().optional(),
        headless:   z.boolean().optional(),
        mcp:        z.array(z.string()).optional(),
        change:     z.strictObject({
            files:      z.string(),
            delete:     z.string().optional(),
            message:    z.string()
        }).optional()
    }).optional(),
    turns:      turnsSchema.optional(),
    disallowedTools: z.array(z.string()).optional(),
    oracles:    z.array(oracleSchema).min(1)
})

/*  the loaded and normalized interactive turns of a session  */
export type Turns = {
    simulator:  "scripted" | "llm"
    script:     string
    scriptData: Script | null
    persona:    string
    model:      string
    maxTurns:   number
    reviewPlan: boolean
    untilPlan:  boolean
}

/*  one loaded and normalized stage: a single session in the shared sandbox,
    with its diagnostic oracles (a single-skill case is one stage without any)  */
export type Stage = {
    skill:      string
    args:       string
    prompt:     string
    timeoutSec: number
    maxUsd:     number
    maxAgentTurns: number | null
    maxToolCalls: number | null
    turns:      Turns | null
    permissionMode: "auto" | "plan"
    plugin:     boolean
    endAtPlan:  boolean
    cutoffOk:   boolean
    disallowedTools: string[]
    oracles:    OracleSpec[]
}

/*  the optional change commit on top of the fixture commit: a file tree overlaid
    onto the project, the project files removed, and the commit message  */
export type FixtureChange = {
    files:      string
    delete:     string[]
    message:    string
}

/*  a loaded and normalized test case, where a staged case carries the sum of
    the limits of its stages and the skill names of its stages joined by " > "  */
export type TestCase = {
    name:       string
    dir:        string
    skill:      string
    args:       string
    prompt:     string
    runs:       number
    minPass:    number
    failHint:   string
    timeoutSec: number
    maxUsd:     number
    fixture: {
        git:        boolean
        lifecycle:  string
        config:     Record<string, unknown> | null
        tasks:      string[]
        files:      string
        nodeModules: string[]
        setup:      string
        headless:   boolean
        mcp:        string[]
        change:     FixtureChange | null
    }
    turns:      Turns | null
    disallowedTools: string[]
    oracles:    OracleSpec[]
    staged:     boolean
    stages:     Stage[]
}

/*  load and normalize one "case.yaml" file, resolving the relative file
    references against the case directory and checking their existence  */
export const caseLoad = (casesDir: string, file: string): TestCase => {
    const dir  = path.dirname(file)
    const name = path.relative(casesDir, dir).split(path.sep).join("/")
    const raw  = caseSchema.safeParse(YAML.parse(fs.readFileSync(file, "utf8")))
    if (!raw.success)
        throw new Error(`case "${name}": invalid "case.yaml": ${z.prettifyError(raw.error)}`)
    const spec = raw.data

    /*  exactly one of the three inputs: a skill, a prompt file, or a list of stages,
        where the limits and turns of a staged case belong to its stages  */
    if ([ spec.skill, spec.promptFile, spec.stages ].filter((input) => input !== undefined).length !== 1)
        throw new Error(`case "${name}": exactly one of "skill", "promptFile", or "stages" is required`)
    if (spec.stages !== undefined
        && (spec.turns !== undefined || spec.timeoutSec !== undefined || spec.budget !== undefined
            || spec.disallowedTools !== undefined || spec.maxAgentTurns !== undefined
            || spec.maxToolCalls !== undefined))
        throw new Error(`case "${name}": "turns", "timeoutSec", "maxAgentTurns", "maxToolCalls", "budget", ` +
            "and \"disallowedTools\" belong to the stages of a staged case")
    if (spec.stages !== undefined && spec.permissionMode !== undefined)
        throw new Error(`case "${name}": "permissionMode" is supported for single-session cases only`)
    if (spec.plugin === false && spec.promptFile === undefined)
        throw new Error(`case "${name}": "plugin: false" requires "promptFile" (a skill needs the plugin)`)
    if (spec.fixture?.change !== undefined && spec.fixture.git !== true)
        throw new Error(`case "${name}": "fixture.change" requires "fixture.git"`)
    const resolve = (ref: string, kind: string): string => {
        const resolved = path.resolve(dir, ref)
        if (!resolved.startsWith(dir + path.sep))
            throw new Error(`case "${name}": ${kind} reference "${ref}" escapes the case directory`)
        if (!fs.existsSync(resolved))
            throw new Error(`case "${name}": ${kind} file "${ref}" not found`)
        return resolved
    }
    const runs = spec.runs ?? 1
    if ((spec.minPass ?? 1) > runs)
        throw new Error(`case "${name}": "minPass" exceeds "runs"`)

    /*  load the interactive turns of the case resp. of one of its stages  */
    const turnsLoad = (turns: z.infer<typeof turnsSchema> | undefined, where: string): Turns | null => {
        if (turns === undefined)
            return null
        if (turns.simulator === "scripted" && turns.script === undefined)
            throw new Error(`case "${name}": scripted simulator${where} requires "script"`)
        return {
            simulator:  turns.simulator,
            script:     turns.script  !== undefined ? resolve(turns.script,  "script")  : "",
            scriptData: turns.script  !== undefined ? scriptLoad(resolve(turns.script, "script"), name) : null,
            persona:    turns.persona !== undefined ? resolve(turns.persona, "persona") : "",
            model:      process.env.ASE_TEST_SIM_FORCE ?? turns.model ?? "",
            maxTurns:   turns.maxTurns ?? 16,
            reviewPlan: turns.reviewPlan ?? false,
            untilPlan:  turns.untilPlan ?? false
        }
    }

    /*  resolve the file references of one oracle  */
    const oracleResolve = (oracle: OracleSpec): OracleSpec => {
        if ("rubric" in oracle)
            return { rubric: { ...oracle.rubric, file: resolve(oracle.rubric.file, "rubric") } }
        else if ("similar" in oracle) {
            if (oracle.similar.in === "taskBody" && oracle.similar.id === undefined)
                throw new Error(`case "${name}": similar oracle target "taskBody" requires the "id" key`)
            return { similar: { ...oracle.similar, expected: resolve(oracle.similar.expected, "expected") } }
        }
        else if ("suite" in oracle) {
            const suite = resolve(oracle.suite.dir, "suite")
            if (!fs.statSync(suite).isDirectory())
                throw new Error(`case "${name}": suite "${oracle.suite.dir}" is no directory`)
            return { suite: { ...oracle.suite, dir: suite } }
        }
        else if ("review" in oracle)
            return {
                review: {
                    ...oracle.review,
                    expected:   resolve(oracle.review.expected,   "expected"),
                    thresholds: resolve(oracle.review.thresholds, "thresholds")
                }
            }
        return oracle
    }

    /*  load the stages of a staged case, whose arguments may only reference the
        last message of an earlier stage, and whose diagnostic oracles must never
        expose the hidden suite before the last stage has finished  */
    const stages: Stage[] = (spec.stages ?? []).map((stage, index) => {
        const where = ` of stage ${index + 1}`
        for (const m of (stage.args ?? "").matchAll(/\{\{(.*?)\}\}/g)) {
            const ref = /^stage(\d+)\.lastMessage$/.exec(m[1])
            if (ref === null || Number(ref[1]) < 1 || Number(ref[1]) > index)
                throw new Error(`case "${name}": invalid placeholder "${m[0]}"${where} ` +
                    "(only \"{{stage<N>.lastMessage}}\" of an earlier stage is supported)")
        }
        if ((stage.oracles ?? []).some((oracle) => "suite" in oracle))
            throw new Error(`case "${name}": "suite" oracle${where} is allowed at the top-level only`)
        if ((stage.skill === undefined) === (stage.promptFile === undefined))
            throw new Error(`case "${name}": exactly one of "skill" or "promptFile" is required${where}`)
        if (stage.plugin === false && stage.promptFile === undefined)
            throw new Error(`case "${name}": "plugin: false"${where} requires "promptFile" (a skill needs the plugin)`)
        if (stage.endAtPlan === true && stage.permissionMode !== "plan")
            throw new Error(`case "${name}": "endAtPlan"${where} requires "permissionMode: plan"`)
        return {
            skill:      stage.skill ?? "",
            args:       stage.args ?? "",
            prompt:     stage.promptFile !== undefined ?
                fs.readFileSync(resolve(stage.promptFile, "prompt"), "utf8").trim() : "",
            timeoutSec: stage.timeoutSec ?? 300,
            maxUsd:     stage.budget?.maxUsd ?? 2.0,
            maxAgentTurns: stage.maxAgentTurns ?? null,
            maxToolCalls: stage.maxToolCalls ?? null,
            turns:      turnsLoad(stage.turns, where),
            permissionMode: stage.permissionMode ?? "auto",
            plugin:     stage.plugin ?? true,
            endAtPlan:  stage.endAtPlan ?? false,
            cutoffOk:   stage.cutoffOk ?? false,
            disallowedTools: stage.disallowedTools ?? [],
            oracles:    (stage.oracles ?? []).map(oracleResolve)
        }
    })
    const staged = spec.stages !== undefined
    const result: TestCase = {
        name,
        dir,
        skill:      staged ? stages.map((stage) => stage.skill !== "" ? stage.skill : "prompt").join(" > ") : (spec.skill ?? ""),
        args:       spec.args ?? "",
        prompt:     spec.promptFile !== undefined ?
            fs.readFileSync(resolve(spec.promptFile, "prompt"), "utf8").trim() : "",
        runs,
        minPass:    spec.minPass ?? runs,
        failHint:   spec.failHint ?? "",
        timeoutSec: staged ? stages.reduce((sum, stage) => sum + stage.timeoutSec, 0) : (spec.timeoutSec ?? 300),
        maxUsd:     staged ? stages.reduce((sum, stage) => sum + stage.maxUsd, 0) : (spec.budget?.maxUsd ?? 2.0),
        fixture: {
            git:        spec.fixture?.git ?? false,
            lifecycle:  spec.fixture?.lifecycle ?? "solo",
            config:     spec.fixture?.config ?? null,
            tasks:      (spec.fixture?.tasks ?? []).map((task) => resolve(task, "task")),
            files:      spec.fixture?.files !== undefined ? resolve(spec.fixture.files, "files") : "",
            nodeModules: (spec.fixture?.nodeModules ?? []).map((pkg) => {
                if (!fs.existsSync(path.join(casesHarnessRoot, "node_modules", pkg, "package.json")))
                    throw new Error(`case "${name}": fixture node module "${pkg}" is not installed in the harness`)
                return pkg
            }),
            setup:      spec.fixture?.setup !== undefined ? resolve(spec.fixture.setup, "setup") : "",
            headless:   spec.fixture?.headless ?? true,
            mcp:        spec.fixture?.mcp ?? [],
            change:     spec.fixture?.change !== undefined ? {
                files:      resolve(spec.fixture.change.files, "change"),
                delete:     spec.fixture.change.delete !== undefined ?
                    fs.readFileSync(resolve(spec.fixture.change.delete, "delete"), "utf8")
                        .split(/\r?\n/).map((line) => line.trim()).filter((line) => line !== "") : [],
                message:    spec.fixture.change.message
            } : null
        },
        turns:      turnsLoad(spec.turns, ""),
        disallowedTools: spec.disallowedTools ?? [],
        oracles:    spec.oracles.map(oracleResolve),
        staged,
        stages
    }

    /*  a single-skill case is the degenerate one-stage case without diagnostic oracles  */
    if (!staged)
        result.stages = [ {
            skill:      result.skill,
            args:       result.args,
            prompt:     result.prompt,
            timeoutSec: result.timeoutSec,
            maxUsd:     result.maxUsd,
            maxAgentTurns: spec.maxAgentTurns ?? null,
            maxToolCalls: spec.maxToolCalls ?? null,
            turns:      result.turns,
            permissionMode: spec.permissionMode ?? "auto",
            plugin:     spec.plugin ?? true,
            endAtPlan:  false,
            cutoffOk:   false,
            disallowedTools: result.disallowedTools,
            oracles:    []
        } ]
    for (const stage of result.stages)
        if ((stage.turns?.reviewPlan === true || stage.turns?.untilPlan === true) && stage.permissionMode !== "plan")
            throw new Error(`case "${name}": "turns.reviewPlan" and "turns.untilPlan" require "permissionMode: plan"`)
    caseCheckRes(result)

    /*  a review benchmark case must give nothing away: reject hinting terms in the
        fixture and the change commit message already at load time  */
    if ([ ...result.oracles, ...result.stages.flatMap((stage) => stage.oracles) ].some((oracle) => "review" in oracle)) {
        const leaks = reviewLeaks([ result.fixture.files, result.fixture.change?.files ?? "" ],
            result.fixture.change?.message ?? "")
        if (leaks.length > 0)
            throw new Error(`case "${name}": fixture leaks hints at the expected results: ${leaks.slice(0, 5).join("; ")}`)
    }
    return result
}

/*  reject invalid regular expressions of the oracles already at load time
    (a JavaScript regex, so inline flags like "(?i)" are not supported),
    as an evaluation throwing only after the expensive session wastes a run  */
const caseCheckRes = (caze: TestCase): void => {
    const check = (res: (string | undefined)[], flags: string, kind: string) => {
        for (const re of res)
            if (re !== undefined) {
                try {
                    RegExp(re, flags)
                }
                catch (err) {
                    throw new Error(`case "${caze.name}": invalid ${kind} regular expression ` +
                        `"${re}": ${err instanceof Error ? err.message : String(err)}`, { cause: err })
                }
            }
    }
    const asList = (value: string | string[] | undefined): (string | undefined)[] =>
        value === undefined ? [] : (Array.isArray(value) ? value : [ value ])
    for (const oracle of [ ...caze.oracles, ...caze.stages.flatMap((stage) => stage.oracles) ]) {
        if ("regex" in oracle)
            check([ ...asList(oracle.regex.match), ...asList(oracle.regex.not) ],
                oracle.regex.flags, "regex oracle")
        else if ("gitDiff" in oracle)
            check([ ...(oracle.gitDiff.mustMatch ?? []), ...(oracle.gitDiff.mustNotMatch ?? []) ],
                "m", "gitDiff oracle")
        else if ("taskStore" in oracle) {
            check([ oracle.taskStore.titleMatch ], "i",  "taskStore title")
            check([ oracle.taskStore.bodyMatch ],  "im", "taskStore body")
        }
    }
}

/*  discover all test cases below the cases directory, sorted by name  */
export const caseDiscover = (casesDir: string): TestCase[] => {
    const files: string[] = []
    const walk = (dir: string) => {
        for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
            if (entry.isDirectory())
                walk(path.join(dir, entry.name))
            else if (entry.name === "case.yaml")
                files.push(path.join(dir, entry.name))
        }
    }
    if (fs.existsSync(casesDir))
        walk(casesDir)
    return files.sort().map((file) => caseLoad(casesDir, file))
}
