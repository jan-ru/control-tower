/** `check-live` against a fake GitHub, and `generate`'s files. */
import { describe, expect, it } from "@effect/vitest"
import { Effect, Layer } from "effect"
import { findings, generatedFiles } from "../src/Cli.ts"
import { GitHub, GitHubError, type LiveSettings, type Reader } from "../src/GitHub.ts"
import { managed } from "../src/Repos.ts"
import * as Rulesets from "../src/Rulesets.ts"
import { accountDefault } from "../src/Security.ts"

const liveOf = (name: string): LiveSettings => {
  const r = managed.find((m) => m.name === name)!
  return {
    visibility: r.visibility,
    description: r.description ?? null,
    homepage: r.homepage ?? null,
    defaultBranch: r.defaultBranch,
    deleteBranchOnMerge: r.deleteBranchOnMerge,
    archived: false,
    allowSquashMerge: true,
    allowMergeCommit: false,
    allowRebaseMerge: false,
    defaultBranchRulesets: ["main"]
  }
}

/** A GitHub where every repository matches `Repos.ts` and private ones point to @jan-ru. */
const conforming: Reader = {
  settings: (repo) => Effect.succeed(liveOf(repo)),
  file: (repo, path) =>
    Effect.succeed(
      path === Rulesets.RULESET_FILE
        ? managed.find((m) => m.name === repo)?.rulesetFile
          ? Rulesets.render(Rulesets.declared(managed.find((m) => m.name === repo)!))
          : undefined
        : path !== "SECURITY.md"
        ? undefined
        : repo === ".github"
        ? accountDefault("jan-ru")
        : managed.find((m) => m.name === repo)?.visibility === "private"
        ? "Tell @jan-ru directly."
        : undefined
    ),
  privateReporting: () => Effect.succeed(true),
  ruleset: (repo) => Effect.succeed(Rulesets.declared(managed.find((m) => m.name === repo)!))
}

const run = (reader: Reader) => findings.pipe(Effect.provide(Layer.succeed(GitHub, reader)))

describe("check-live", () => {
  it.effect("finds nothing when GitHub matches the config", () =>
    Effect.gen(function*() {
      expect(yield* run(conforming)).toEqual([])
    }))

  it.effect("reports a setting a deploy would change, and a drifted .github file", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        settings: (repo) =>
          Effect.succeed(repo === "syncdb" ? { ...liveOf(repo), deleteBranchOnMerge: false } : liveOf(repo)),
        file: (repo, path) => repo === ".github" ? Effect.succeed("# edited by hand\n") : conforming.file(repo, path)
      })
      expect(found).toEqual([
        { repository: "syncdb", problem: "deploy would change delete branch on merge: false → true" },
        // The hand edit also dropped the button, which the policy check sees on its own.
        { repository: ".github", problem: "the policy does not send reporters to Report a vulnerability" },
        { repository: ".github", problem: "SECURITY.md differs from what generate writes" }
      ])
    }))

  it.effect("reports a repository that does not exist once, without reading its ruleset", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        settings: (repo) => repo === "syncdb" ? Effect.succeed(undefined) : conforming.settings(repo),
        ruleset: (repo) =>
          repo === "syncdb"
            ? Effect.fail(new GitHubError({ message: "GitHub refused syncdb's rulesets", status: 404 }))
            : conforming.ruleset(repo, Rulesets.RULESET)
      })
      expect(found).toEqual([{ repository: "syncdb", problem: "does not exist; a deploy would create it" }])
    }))

  it.effect("reports a repository whose ruleset differs, and one without it", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        ruleset: (repo) =>
          repo === "syncdb"
            ? Effect.succeed(undefined)
            : repo === "cap-tools"
            ? Effect.succeed({ ...Rulesets.declared(managed.find((m) => m.name === repo)!), enforcement: "evaluate" })
            : conforming.ruleset(repo, Rulesets.RULESET)
      })
      expect(found).toEqual([
        { repository: "cap-tools", problem: "ruleset main: enforcement: \"evaluate\" → \"active\"" },
        { repository: "syncdb", problem: "ruleset main: no ruleset \"main\" on the default branch" }
      ])
    }))

  it.effect("reports a main.json that differs from what generate writes", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        file: (repo, path) =>
          repo === "finance-tools" && path === Rulesets.RULESET_FILE ? Effect.succeed("{}\n") : conforming.file(repo, path)
      })
      expect(found).toEqual([
        { repository: "finance-tools", problem: ".github/rulesets/main.json differs from what generate writes" }
      ])
    }))
})

describe("generate", () => {
  it("writes jan-ru/.github's SECURITY.md and each kept ruleset file, from the one template", () => {
    expect(generatedFiles("jan-ru")).toEqual([
      [".github", "SECURITY.md", accountDefault("jan-ru")],
      ["finance-tools", ".github/rulesets/main.json", Rulesets.render(Rulesets.declared(managed.find((m) => m.name === "finance-tools")!))],
      ["cap-tools", ".github/rulesets/main.json", Rulesets.render(Rulesets.declared(managed.find((m) => m.name === "cap-tools")!))]
    ])
  })
})
