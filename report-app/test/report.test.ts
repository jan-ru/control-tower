import { readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"

const read = (path: string): string => readFileSync(new URL(path, import.meta.url), "utf8")

/** The names in each closed object of a schema, sorted and joined. */
const objects = (schema: unknown): string[] => {
  if (typeof schema !== "object" || schema === null) return []
  const { properties, additionalProperties } = schema as { properties?: object; additionalProperties?: unknown }
  const own = properties && additionalProperties === false ? [Object.keys(properties).sort().join()] : []
  return [...own, ...Object.values(schema).flatMap(objects)]
}

describe("the report as a type", () => {
  it("has every object of the schema, with the same names", () => {
    const typed: string[] = [], open: string[][] = []
    for (const [mark, name] of read("../src/report.ts").matchAll(/[{}]|readonly (\w+)\??:/g)) {
      if (mark === "{") open.push([])
      else if (mark === "}") typed.push(open.pop()!.sort().join())
      else open.at(-1)!.push(name!)
    }
    const schema = objects(JSON.parse(read("../../schema/report.v1.schema.json")))
    expect(schema.length).toBeGreaterThan(30)
    expect(schema.filter((names) => !typed.includes(names))).toEqual([])
  })
})
