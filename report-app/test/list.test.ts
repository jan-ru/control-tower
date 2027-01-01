import { readFileSync } from "node:fs"
import { parse } from "smol-toml"
import { describe, expect, it } from "vitest"
import { FIGURES } from "../src/figures.ts"
import { LISTED } from "../src/generated/listed.ts"
import { listed } from "../src/list.ts"

const source = (repo: string, id = 1) => ({ repo, id, default_branch: "main" })

describe("the list of repositories", () => {
  it("gives one entry per repository in order, also when a repository is two sources", () => {
    const document = { source: [source("jan-ru/example", 5), source("jan-ru/other", 6), source("jan-ru/example", 5)] }
    expect(listed(document)).toEqual([
      { repo: "jan-ru/example", id: 5, defaultBranch: "main" },
      { repo: "jan-ru/other", id: 6, defaultBranch: "main" }
    ])
  })

  it("throws, naming the repository, when a source has no id or default_branch", () => {
    const without = [{ repo: "jan-ru/other", default_branch: "main" }, { repo: "jan-ru/other", id: 1 }]
    for (const bad of without) {
      expect(() => listed({ source: [source("jan-ru/example"), bad] })).toThrow("jan-ru/other")
    }
    expect(() => listed({ source: [{ id: 1, default_branch: "main" }] })).toThrow("without a repo")
    // A second source of a repository already listed is checked too.
    expect(() => listed({ source: [source("jan-ru/example"), { repo: "jan-ru/example" }] })).toThrow("jan-ru/example")
  })

  it("throws when the document has no source", () => {
    for (const document of [{}, { source: [] }, null]) expect(() => listed(document)).toThrow("no source")
  })

  it("is generated from sources.toml", () => {
    const toml = readFileSync(new URL("../../sources.toml", import.meta.url), "utf8")
    expect(LISTED).toEqual(listed(parse(toml)))
    expect(LISTED.map((entry) => entry.repo)).toContain("jan-ru/control-tower")
  })

  it("keeps which figures do not apply, each with its reason, and only when a source says so", () => {
    const not_applicable = { type_errors: "No typed code" }
    expect(listed({ source: [{ ...source("jan-ru/example"), not_applicable }, source("jan-ru/other", 2)] })).toStrictEqual([
      { repo: "jan-ru/example", id: 1, defaultBranch: "main", notApplicable: not_applicable },
      { repo: "jan-ru/other", id: 2, defaultBranch: "main" }
    ])
  })

  it("throws, naming the repository, for a figure it does not know or one without a reason", () => {
    for (const not_applicable of [{ types: "No typed code" }, { toString: "x" }, { tests: " " }, { tests: 1 }, "tests", {}]) {
      expect(() => listed({ source: [{ ...source("jan-ru/example"), not_applicable }] })).toThrow("jan-ru/example")
    }
  })

  it("knows the same figures as the check of sources.toml", () => {
    const python = readFileSync(new URL("../../scripts/sources.py", import.meta.url), "utf8")
    const names = /^FIGURES = \(([^)]*)\)/m.exec(python)![1]!.match(/\w+/g)
    expect(Object.keys(FIGURES)).toEqual(names)
  })
})
