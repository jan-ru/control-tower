/** `check-live` against a fake GitHub, and `generate`'s files. */
import { describe, expect, it } from "@effect/vitest"
import { Effect, Layer } from "effect"
import { dotGithubFiles, findings } from "../src/Cli.ts"
import { GitHub, type LiveSettings, type Reader } from "../src/GitHub.ts"
import { managed } from "../src/Repos.ts"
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
      path !== "SECURITY.md"
        ? undefined
        : repo === ".github"
        ? accountDefault("jan-ru")
        : managed.find((m) => m.name === repo)?.visibility === "private"
        ? "Tell @jan-ru directly."
        : undefined
    ),
  privateReporting: () => Effect.succeed(true),
  ruleset: () => Effect.succeed(undefined)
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
})

describe("generate", () => {
  it("writes jan-ru/.github's SECURITY.md from the one template", () => {
    expect(dotGithubFiles("jan-ru")).toEqual([["SECURITY.md", accountDefault("jan-ru")]])
  })
})
