/*
**  Agentic Software Engineering (ASE)
**  Copyright (c) 2025-2026 Dr. Ralf S. Engelschall <rse@engelschall.com>
**  Licensed under Apache 2.0 <https://spdx.org/licenses/Apache-2.0>
*/

/*  print the data of the attachment of a kind of a stored task plan:
    "node attachment.mjs <task-file> <kind>"  */

import * as fs from "node:fs"

const [ file, kind ] = process.argv.slice(2)
const text  = fs.readFileSync(file, "utf8")
const start = text.search(new RegExp(`^Type: .*kind="${kind}"`, "m"))
const data  = start < 0 ? null : /^Data:.*\n((?:(?:[ \t].*)?\n)+)/m.exec(text.slice(start))
if (data !== null) {
    const indent = /^[ \t]+/.exec(data[1])?.[0].length ?? 0
    process.stdout.write(data[1].split("\n").map((line) => line.slice(indent)).join("\n"))
}
