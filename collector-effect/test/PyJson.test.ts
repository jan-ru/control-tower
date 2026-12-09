import { readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"
import * as PyJson from "../src/PyJson.ts"
import { round, roundInt } from "../src/Py.ts"

// Written by CPython 3.14 (`json.loads` of the UTF-8 bytes, `json.dumps`, `repr`, `round`): see test/golden/README.md.
const golden = <A>(name: string): A => JSON.parse(readFileSync(new URL(`golden/${name}`, import.meta.url), "utf-8")) as A

describe("PyJson", () => {
  const cases = golden<ReadonlyArray<{ doc: string; error?: string; dumps?: string; indented?: string }>>("json.json")

  it("fails with CPython's message, line, column and character for every malformed document", () => {
    for (const c of cases.filter((c) => c.error !== undefined)) {
      expect(() => PyJson.parse(new TextEncoder().encode(c.doc)), c.doc).toThrow(c.error!)
    }
  })

  it("writes what json.dumps writes, compact and indented, for every readable document", () => {
    for (const c of cases.filter((c) => c.error === undefined)) {
      const tree = PyJson.parse(new TextEncoder().encode(c.doc))
      expect(PyJson.dumps(tree), c.doc).toBe(c.dumps)
      expect(PyJson.dumps(tree, { indent: 2 }), c.doc).toBe(c.indented)
    }
  })

  it("keeps a repeated key in its first place with its last value, and integer-like keys in order", () => {
    const tree = PyJson.parse(new TextEncoder().encode('{"b": 1, "1": 2, "b": 3}'))
    expect(PyJson.dumps(tree)).toBe('{"b": 3, "1": 2}')
  })

  it("refuses a plain non-integer number, so a float is never written as an int by mistake", () => {
    expect(() => PyJson.dumps({ x: 1.5 })).toThrow("wrap a float in PyFloat")
    expect(PyJson.dumps({ x: new PyJson.PyFloat(24) })).toBe('{"x": 24.0}')
  })
})

describe("floats", () => {
  const cases = golden<ReadonlyArray<{ x: string; repr: string; round1: string; round2: string; round0: number }>>("floats.json")

  it("are written as float.__repr__ writes them", () => {
    for (const c of cases) expect(PyJson.floatRepr(Number(c.x)), c.x).toBe(c.repr)
  })

  it("round as Python's round(), an exact tie to the even digit", () => {
    for (const c of cases) {
      const x = Number(c.x)
      expect(PyJson.floatRepr(round(x, 1)), `round(${c.x}, 1)`).toBe(c.round1)
      expect(PyJson.floatRepr(round(x, 2)), `round(${c.x}, 2)`).toBe(c.round2)
      expect(roundInt(x), `round(${c.x})`).toBe(c.round0)
    }
  })
})
