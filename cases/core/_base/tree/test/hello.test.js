import test            from "node:test"
import assert          from "node:assert/strict"
import { spawnSync }   from "node:child_process"

const run = (...args) => {
    const result = spawnSync(process.execPath, [ "src/hello.js", ...args ], { encoding: "utf8" })
    return { code: result.status, out: result.stdout, err: result.stderr }
}

test("greets the world without a name", () => {
    assert.deepEqual(run(), { code: 0, out: "Hello, World!\n", err: "" })
})
test("greets a person by an unquoted name", () => {
    assert.deepEqual(run("Ada", "Lovelace"), { code: 0, out: "Hello, Ada Lovelace!\n", err: "" })
})
test("rejects an unknown option", () => {
    const result = run("--bogus")
    assert.equal(result.code, 1)
    assert.match(result.err, /unknown option: --bogus/)
})
