import { describe, expect, it } from "vitest"

import { type Figure, FIGURES, gaps, grouped, missing } from "../src/figures.ts"
import type { Measurement, Report } from "../src/report.ts"

const ALL: Figure[] = ["tests", "coverage", "type_errors", "lint_errors", "secrets", "scorecard"]

const ZERO: Measurement = {
  commit: "0".repeat(40),
  ref: "refs/heads/main",
  measured_at: "2027-01-01T00:00:00Z",
  quality: { tests: { passed: 0, failed: 0 }, coverage_pct: 0, type_errors: 0, lint_errors: 0 },
  security: { secrets_found: 0, scorecard: { version: "v5.3.0", score: 0 } }
}

/** The measurement without these fields of its quality and security. */
const without = (...names: string[]): Measurement => {
  const rest = (part: object) => Object.fromEntries(Object.entries(part).filter(([name]) => !names.includes(name)))
  return { ...ZERO, quality: rest(ZERO.quality!), security: rest(ZERO.security!) }
}

const report = (measurements?: ReadonlyArray<Measurement>): Report => ({
  format: 1,
  made_at: "2027-01-01T00:00:00Z",
  repository: { name: "jan-ru/example", id: 1, private: false, default_branch: "main", commit: "0".repeat(40) },
  run: { id: 1, attempt: 1, program: "0".repeat(40) },
  flags: [],
  not_read: [],
  ...(measurements === undefined ? {} : { measurements })
})

describe("the expected figures", () => {
  it("are not missing when all six are measured, also when each is 0", () => {
    expect(Object.keys(FIGURES)).toEqual(ALL)
    expect(missing(ZERO)).toEqual([])
  })

  it("are each missing when they alone are left out, and all without quality and security", () => {
    const fields = {
      tests: "tests", coverage: "coverage_pct", type_errors: "type_errors", lint_errors: "lint_errors",
      secrets: "secrets_found", scorecard: "scorecard"
    }
    for (const figure of ALL) expect(missing(without(fields[figure])), figure).toEqual([figure])
    const { quality: _, security: __, ...bare } = ZERO
    expect(missing(bare)).toEqual(ALL)
  })

  it("are not missing when they do not apply, also when they are measured all the same", () => {
    const not = { type_errors: "No types" }
    expect(missing(without("type_errors", "lint_errors"), not)).toEqual(["lint_errors"])
    expect(missing(ZERO, not)).toEqual([])
  })
})

describe("the flags of what is missing", () => {
  const text = "Expected, not measured: type errors, lint errors"

  it("are one note per measurement that lacks a figure, with its artifact when it has one", () => {
    const lacking = without("lint_errors", "type_errors")
    const all = [{ ...lacking, artifact: "one" }, { ...ZERO, artifact: "two" }, lacking]
    expect(gaps(report(all))).toStrictEqual([
      { level: "note", area: "measurement", text, artifact: "one" },
      { level: "note", area: "measurement", text }
    ])
    expect(gaps(report(all), { type_errors: "No types", lint_errors: "No code" })).toEqual([])
  })

  it("are none for a report without measurements or with an empty list", () => {
    expect(gaps(report())).toEqual([])
    expect(gaps(report([]))).toEqual([])
  })
})

describe("the groups of gates", () => {
  const NAMES = ["Tests", "Types", "Lint", "Build", "Dependencies", "Features"]
  const gate = (name: string, passed = true) => ({ name, passed })
  /** The groups that hold a gate of this name. */
  const of = (name: string): string[] =>
    grouped([gate(name)]).filter(({ gates }) => gates.length > 0).map((group) => group.name)

  it("are found by each of their words, whatever the capitals and the signs between words", () => {
    const words = {
      Tests: ["test", "tests", "pytest", "coverage"],
      Types: ["typecheck", "types", "ty"],
      Lint: ["lint", "ruff", "actionlint"],
      Build: ["build"],
      Dependencies: ["deps", "deptry"],
      Features: ["features"]
    }
    for (const [group, all] of Object.entries(words)) {
      for (const word of all) {
        for (const name of [word, word.toUpperCase(), `a-${word}`, `${word}_b`, `a / ${word}: b`]) {
          expect(of(name), name).toEqual([group])
        }
      }
    }
    expect(of("Ruff Format")).toEqual(["Lint"])
    expect(of("a-b-tests")).toEqual(["Tests"])
  })

  it("are the first that fits, by whole words only, and the others when none fits", () => {
    expect(of("build-tests")).toEqual(["Tests"])
    expect(of("build-lint")).toEqual(["Lint"])
    for (const name of ["latest", "rebuild", "made-up", ""]) expect(of(name), name).toEqual(["Other checks"])
  })

  it("are always six in one order, also when empty, and the others come last and only with a gate", () => {
    expect(grouped([])).toEqual(NAMES.map((name) => ({ name, gates: [] })))
    const [other, build, lint, again] = [gate("made-up"), gate("build"), gate("lint", false), gate("ruff")]
    expect(grouped([other, build, lint, again])).toEqual([
      { name: "Tests", gates: [] }, { name: "Types", gates: [] }, { name: "Lint", gates: [lint, again] },
      { name: "Build", gates: [build] }, { name: "Dependencies", gates: [] }, { name: "Features", gates: [] },
      { name: "Other checks", gates: [other] }
    ])
  })
})
