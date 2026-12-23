/*  hello.js -- print a greeting for a given name  */

const args = process.argv.slice(2)
const unknown = args.find((arg) => arg.startsWith("-") && arg !== "--help")
if (args.includes("--help"))
    console.log("Usage: node src/hello.js [<name>...]")
else if (unknown !== undefined) {
    console.error(`ERROR: unknown option: ${unknown}`)
    process.exitCode = 1
}
else {
    const name = args.join(" ").trim()
    console.log(`Hello, ${name !== "" ? name : "World"}!`)
}
