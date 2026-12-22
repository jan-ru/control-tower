/** The settings matrix, from the config and from a fake GitHub. */
import { describe, expect, it } from "@effect/vitest"
import { Effect, Layer } from "effect"
import { liveMatrix } from "../src/Cli.ts"
import { GitHub, type LiveSettings, type Reader } from "../src/GitHub.ts"
import * as Matrix from "../src/Matrix.ts"
import { managed, type Settings } from "../src/Repos.ts"

const demo: Settings = { name: "demo", visibility: "public", defaultBranch: "main", deleteBranchOnMerge: true, requiredChecks: [] }

const live: LiveSettings = {
  visibility: "public",
  description: "Live only",
  homepage: null,
  defaultBranch: "main",
  deleteBranchOnMerge: true,
  archived: false,
  allowSquashMerge: true,
  allowMergeCommit: false,
  allowRebaseMerge: false,
  defaultBranchRulesets: ["main"]
}

describe("fromConfig", () => {
  it("has a row per repository and a cell per setting, none marked", () => {
    const m = Matrix.fromConfig(managed)
    expect(m.rows.map((r) => r.repository)).toEqual(managed.map((r) => r.name))
    expect(m.rows.every((r) => r.cells.length === m.columns.length && r.cells.every((c) => !c.differs))).toBe(true)
    expect(Matrix.changes(m)).toBe(0)
  })
})

describe("fromLive", () => {
  it("shows live values and marks only what the config would change", () => {
    const m = Matrix.fromLive([[demo, { ...live, defaultBranch: "master" }]])
    const cells = Object.fromEntries(m.columns.map((c, i) => [c.name, m.rows[0]!.cells[i]!]))
    expect(cells["default branch"]).toEqual({ shown: "master", declared: "main", differs: true })
    // An undeclared description is not managed: it shows, unmarked.
    expect(cells["description"]).toEqual({ shown: "Live only", declared: "Live only", differs: false })
    expect(Matrix.changes(m)).toBe(1)
  })

  it("marks a default branch protected by anything but the one ruleset", () => {
    const m = Matrix.fromLive([[demo, { ...live, defaultBranchRulesets: ["Basic_Rules", "Protect_main"] }]])
    const i = m.columns.findIndex((c) => c.name === "default branch rulesets")
    expect(m.columns[i]!.header).toBe("ruleset")
    expect(m.rows[0]!.cells[i]).toEqual({ shown: "Basic_Rules, Protect_main", declared: "main", differs: true })
    expect(Matrix.changes(m)).toBe(1)
  })

  it("counts a missing repository as one change", () => {
    const m = Matrix.fromLive([[demo, undefined]])
    expect(m.rows[0]!.exists).toBe(false)
    expect(Matrix.changes(m)).toBe(1)
  })
})

describe("render", () => {
  it("aligns the columns and lists each marked cell under the table", () => {
    const text = Matrix.render(
      Matrix.fromLive([[demo, { ...live, deleteBranchOnMerge: false }], [{ ...demo, name: "gone" }, undefined]]),
      "jan-ru"
    )
    expect(text).toBe([
      "repository  visibility  branch  delete merged  squash  merge  rebase  description  homepage  archived  ruleset",
      "----------  ----------  ------  -------------  ------  -----  ------  -----------  --------  --------  -------",
      "demo        public      main    no *           yes     no     no      Live only    -         no        main",
      "gone *      public      main    yes            yes     no     no      -            -         no        main",
      "",
      "Live from GitHub. * differs from Repos.ts; a deploy would change:",
      "  jan-ru/demo: delete branch on merge: false → true",
      "  jan-ru/gone: does not exist; a deploy would create it"
    ].join("\n"))
  })

  it("shortens long values", () => {
    expect(Matrix.show("x".repeat(40))).toBe(`${"x".repeat(27)}…`)
    expect(Matrix.show(true)).toBe("yes")
    expect(Matrix.show(null)).toBe("-")
  })
})

describe("liveMatrix", () => {
  it.effect("reads every managed repository from GitHub", () =>
    Effect.gen(function*() {
      const reader: Reader = {
        settings: (name) => {
          const r = managed.find((m) => m.name === name)!
          return Effect.succeed(name === "syncdb" ? undefined : {
            ...live,
            visibility: r.visibility,
            description: r.description ?? null,
            homepage: r.homepage ?? null,
            defaultBranch: r.defaultBranch,
            deleteBranchOnMerge: r.deleteBranchOnMerge
          })
        },
        entry: () => Effect.succeed({ kind: "missing" } as const),
        file: () => Effect.succeed(undefined),
        privateReporting: () => Effect.succeed(undefined),
        ruleset: () => Effect.succeed(undefined),
        dependabotSecret: () => Effect.succeed(true),
        board: () => Effect.succeed({ workflows: [], items: [], hidden: 0 })
      }
      const m = yield* liveMatrix.pipe(Effect.provide(Layer.succeed(GitHub, reader)))
      expect(m.rows.length).toBe(managed.length)
      expect(m.rows.filter((r) => !r.exists).map((r) => r.repository)).toEqual(["syncdb"])
      expect(Matrix.changes(m)).toBe(1)
    }))
})
