import { readdirSync, readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"
import validate from "../src/generated/validate.js"
import { forbidden } from "./code.ts"

const EXAMPLES = new URL("../../examples/report/", import.meta.url)
const files = (kind: string) => readdirSync(new URL(`${kind}/`, EXAMPLES)).filter((name) => name.endsWith(".json"))
const read = (kind: string, name: string): unknown =>
  JSON.parse(readFileSync(new URL(`${kind}/${name}`, EXAMPLES), "utf8"))

// scripts/validate.sh holds check-jsonschema to the same verdict over the same files.
describe("the compiled check of the schema", () => {
  it("finds examples of both kinds", () => {
    expect(files("valid").length).toBeGreaterThan(0)
    expect(files("invalid").length).toBeGreaterThan(0)
  })
  it.each(files("valid"))("accepts valid/%s", (name) => expect(validate(read("valid", name))).toBe(true))
  it.each(files("invalid"))("refuses invalid/%s", (name) => expect(validate(read("invalid", name))).toBe(false))
  it("gives every example the verdict of its directory", () => {
    expect(files("valid").filter((name) => !validate(read("valid", name)))).toEqual([])
    expect(files("invalid").filter((name) => validate(read("invalid", name)))).toEqual([])
  })
  it.each([null, [], "text", 1, {}])("refuses %j", (value) => expect(validate(value)).toBe(false))
  it("checks a date, not only its shape", () => {
    const report = read("valid", "full.json") as { made_at: string }
    report.made_at = "2027-13-45T05:17:00Z"
    expect(validate(report)).toBe(false)
  })
  it("runs no code from text and needs no other module", () => {
    const code = readFileSync(new URL("../src/generated/validate.js", import.meta.url), "utf8")
    expect(forbidden(code)).toEqual([])
  })
})
