#!/usr/bin/env node
/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

/*  dialog.mts -- run one command in the project of the current directory, where a model in the role of
    the user answers the questions, see "plan.sh": dialog.mts <model> <max-usd> <persona> <result> <command>  */

import fs                                  from "node:fs"
import { query }                           from "@anthropic-ai/claude-agent-sdk"
import type { Options, SDKUserMessage }    from "@anthropic-ai/claude-agent-sdk"

const [ model, maxUsd, persona, file, command ] = process.argv.slice(2)
const userModel = process.env.ASE_TEST_SIM_MODEL ?? "claude-sonnet-5-6"
const turnsMax  = 10
const end       = "<<END>>"
const claude    = process.env.PLAN_CLAUDE ?? "claude"

/*  the record of the dialog, and the costs of both sides  */
const dialog: { role: "assistant" | "user", text: string }[] = []
const costs  = { plan: 0, user: 0 }
const start  = Date.now()
const save   = (result: string) => {
    fs.writeFileSync(file, JSON.stringify({ result, total_cost_usd: costs.plan, user_cost_usd: costs.user,
        duration_ms: Date.now() - start, dialog }, null, 4))
}

/*  the next message of the user  */
const system = fs.readFileSync(persona, "utf8") +
    `\n##  Your Reply\n\nReply only with your message to the assistant. If its last message asks you nothing, reply exactly "${end}".\n`
const user = async (request: string): Promise<string> => {
    let text = ""
    const past = dialog.map((entry) => `${entry.role === "assistant" ? "ASSISTANT" : "YOU"}:\n${entry.text}`).join("\n\n")
    for await (const msg of query({ prompt: `# Dialog so far\n\n${past}\n\n# Request\n\n${request}`, options: {
        model: userModel, systemPrompt: system, tools: [], settingSources: [], maxTurns: 1, pathToClaudeCodeExecutable: claude
    } })) {
        if (msg.type === "assistant")
            text += msg.message.content.map((block) => block.type === "text" ? block.text : "").join("")
        if (msg.type === "result")
            costs.user += msg.total_cost_usd
    }
    if (text.trim() === "")
        throw new Error("the simulated user gave no answer")
    return text.trim()
}

/*  the messages to the session, one after the other  */
const inbox: SDKUserMessage[] = []
let wake   = () => {}
let closed = false
const send = (text: string) => {
    dialog.push({ role: "user", text })
    inbox.push({ type: "user", parent_tool_use_id: null, message: { role: "user", content: text } })
    wake()
}
const messages = async function* () {
    while (!closed) {
        while (inbox.length > 0)
            yield inbox.shift()!
        if (!closed)
            await new Promise<void>((resolve) => { wake = resolve })
    }
}

const options: Options = {
    model, maxBudgetUsd: Number(maxUsd), permissionMode: "auto", pathToClaudeCodeExecutable: claude,
    systemPrompt: { type: "preset", preset: "claude_code" }, settingSources: [ "user", "project", "local" ],
    canUseTool: async (name, input) => {
        if (name !== "AskUserQuestion")
            return { behavior: "allow", updatedInput: input }
        const answers: Record<string, string> = {}
        for (const question of input.questions as { question: string, options?: { label: string, description?: string }[] }[]) {
            dialog.push({ role: "assistant", text: [ question.question, ...(question.options ?? []).map((o) => `- ${o.label}: ${o.description ?? ""}`) ].join("\n") })
            answers[question.question] = await user("Answer the last question by the label of one option, or by a short text of your own.")
            dialog.push({ role: "user", text: answers[question.question] })
        }
        return { behavior: "allow", updatedInput: { ...input, answers } }
    }
}
send(command)
let text   = ""
let turns  = 0
let result = "no result"
try {
    for await (const msg of query({ prompt: messages(), options })) {
        if (msg.type === "assistant" && msg.parent_tool_use_id === null)
            text += msg.message.content.map((block) => block.type === "text" ? `${block.text}\n` : "").join("")
        if (msg.type !== "result")
            continue
        costs.plan = msg.total_cost_usd
        dialog.push({ role: "assistant", text })
        result = msg.subtype === "success" ? text.slice(-1500) : `ERROR: ${msg.subtype}`
        text   = ""
        save(result)
        const reply = msg.subtype === "success" && ++turns < turnsMax ? await user("Write your next message.") : end
        if (reply.includes(end)) {
            closed = true
            wake()
            break
        }
        send(reply)
    }
}
catch (err) {
    result = `ERROR: ${err instanceof Error ? err.message : String(err)}`
}
save(result)
process.exit(result.startsWith("ERROR") ? 1 : 0)
