/** `check-live` against a fake GitHub, and `generate`'s files. */
import { NodeServices } from "@effect/platform-node"
import { describe, expect, it } from "@effect/vitest"
import { ConfigProvider, Console, Effect, Layer } from "effect"
import { Command } from "effect/cli"
import { afterEach, vi } from "vitest"
import { block } from "../src/Agents.ts"
import { boardReport, CHECKS_FAILED, cli, findings, generatedFiles, notChecked, POLICY } from "../src/Cli.ts"
import type { BoardData } from "../src/Board.ts"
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
const POLICY_TEXT = "# P\n\nrule\n"

const conforming: Reader = {
  settings: (repo) => Effect.succeed(liveOf(repo)),
  entry: () => Effect.succeed({ kind: "link", target: "AGENTS.md" } as const),
  file: (repo, path) =>
    path === "AGENTS.md"
      ? Effect.succeed(`# AGENTS.md\n\n${block(POLICY_TEXT)}\n## Own\n`)
      : Effect.succeed(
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
  ruleset: (repo) => Effect.succeed(Rulesets.declared(managed.find((m) => m.name === repo)!)),
  dependabotSecret: () => Effect.succeed(true),
  board: () => Effect.succeed({ workflows: [], items: [], hidden: 0 })
}

const run = (reader: Reader) => findings(POLICY_TEXT).pipe(Effect.provide(Layer.succeed(GitHub, reader)))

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
        file: (repo, path) => repo === ".github" && path !== "AGENTS.md" ? Effect.succeed("# edited by hand\n") : conforming.file(repo, path)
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

  it.effect("reports a declared Dependabot secret that is not set, asking only for the declared ones", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        dependabotSecret: (repo, name) =>
          repo === "cap-tools" && name === "DEPENDABOT_DOCS_TOKEN"
            ? Effect.succeed(false)
            : Effect.fail(new GitHubError({ message: `asked for ${repo}'s undeclared Dependabot secret ${name}` }))
      })
      expect(found).toEqual([
        { repository: "cap-tools", problem: "Dependabot secret DEPENDABOT_DOCS_TOKEN is not set" }
      ])
    }))

  it.effect("does not ask for the Dependabot secrets of a repository that does not exist", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        settings: (repo) => repo === "cap-tools" ? Effect.succeed(undefined) : conforming.settings(repo),
        dependabotSecret: (repo, name) =>
          Effect.fail(new GitHubError({ message: `asked for ${repo}'s Dependabot secret ${name}` }))
      })
      expect(found).toEqual([{ repository: "cap-tools", problem: "does not exist; a deploy would create it" }])
    }))

  it.effect("reports a repository whose AGENTS.md has no block and whose CLAUDE.md is a file", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        file: (repo, path) => (repo === "syncdb" && path === "AGENTS.md" ? Effect.succeed("# AGENTS.md\n") : conforming.file(repo, path)),
        entry: (repo) => Effect.succeed(repo === "syncdb" ? { kind: "file" } as const : { kind: "link", target: "AGENTS.md" } as const)
      })
      expect(found).toEqual([
        { repository: "syncdb", problem: "AGENTS.md has no shared block" },
        { repository: "syncdb", problem: "CLAUDE.md is a file, not a link to AGENTS.md" }
      ])
    }))

  it.effect("does not read the AGENTS.md of a repository that does not exist", () =>
    Effect.gen(function*() {
      const asked: Array<string> = []
      yield* run({
        ...conforming,
        settings: (repo) => Effect.succeed(repo === "syncdb" ? undefined : liveOf(repo)),
        entry: (repo, path) => (asked.push(`${repo}/${path}`), conforming.entry(repo, path))
      })
      expect(asked).not.toContain("syncdb/CLAUDE.md")
    }))
})

describe("agents opt-out", () => {
  it("lists no repository, since none opts out", () => {
    expect(notChecked).toEqual([])
  })

  it("gives each opt-out a reason", () => {
    expect(managed.every((r) => r.agentsOptOut === undefined || r.agentsOptOut.trim() !== "")).toBe(true)
  })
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

/**
 * `github-config check-live` as `bin.ts` runs it, against a fake `fetch` answering `status` to every request,
 * with `env` as the environment: what it prints, what it asked GitHub and the exit code it set.
 */
const checkLive = (status: number, env: Record<string, string>, command = "check-live", body = "{}") =>
  Effect.gen(function*() {
    const stdout: Array<string> = []
    const stderr: Array<string> = []
    const requests: Array<string> = []
    vi.stubGlobal("fetch", (url: string) => {
      requests.push(url)
      return Promise.resolve(new Response(body, { status }))
    })
    const console: Console.Console = Object.assign(Object.create(globalThis.console), {
      log: (...args: ReadonlyArray<unknown>) => stdout.push(args.join(" ")),
      error: (...args: ReadonlyArray<unknown>) => stderr.push(args.join(" "))
    })
    process.exitCode = undefined
    yield* Command.runWith(cli, { version: "0.1.0" })([command]).pipe(
      Effect.provideService(Console.Console, console),
      Effect.provide(Layer.mergeAll(NodeServices.layer, ConfigProvider.layer(ConfigProvider.fromUnknown(env))))
    )
    return { stdout, stderr, requests, exitCode: process.exitCode }
  })

/** What `board` prints and the exit code it sets, against a fake GitHub service whose board is `data`. */
const boardRun = (data: BoardData) =>
  Effect.gen(function*() {
    const stdout: Array<string> = []
    const console: Console.Console = Object.assign(Object.create(globalThis.console), {
      log: (...args: ReadonlyArray<unknown>) => stdout.push(args.join(" "))
    })
    process.exitCode = undefined
    const asked: Array<number> = []
    const exit = yield* Effect.exit(boardReport.pipe(
      Effect.provideService(Console.Console, console),
      Effect.provide(Layer.succeed(GitHub, { ...conforming, board: (n) => (asked.push(n), Effect.succeed(data)) }))
    ))
    return { stdout, asked, exit, exitCode: process.exitCode }
  })

const autoAddEverywhere = managed.map((m) => ({ name: `Auto-add to project - ${m.name}`, enabled: true }))

describe("the board command", () => {
  const exitCode = process.exitCode
  afterEach(() => {
    vi.unstubAllGlobals()
    process.exitCode = exitCode
  })

  it.effect("reads board 4 from the GitHub service and prints the coverage, exiting 0 when every repository is auto-added", () =>
    Effect.gen(function*() {
      const run = yield* boardRun({ workflows: autoAddEverywhere, items: ["finance-tools", "finance-tools"], hidden: 0 })
      expect(run.asked).toEqual([4])
      expect(run.stdout.join("\n")).toMatch(/finance-tools\s+on\s+2/)
      expect(run.stdout.join("\n")).toContain("Every managed repository is auto-added.")
      expect(run.exitCode).toBeUndefined()
    }))

  it.effect("exits 3 when a managed repository is not auto-added, and prints the coverage all the same", () =>
    Effect.gen(function*() {
      const run = yield* boardRun({ workflows: autoAddEverywhere.slice(1), items: [], hidden: 0 })
      expect(run.exitCode).toBe(3)
      expect(run.stdout.join("\n")).toMatch(new RegExp(`${managed[0]!.name}\\s+none\\s+0`))
    }))

  it.effect("says the number of the project when GitHub has none, in one line, and exits 1", () =>
    Effect.gen(function*() {
      const answer = JSON.stringify({
        data: { user: { projectV2: null } },
        errors: [{ type: "NOT_FOUND", message: "Could not resolve to a ProjectV2 with the number 4." }]
      })
      const run = yield* checkLive(200, { BOARD_TOKEN: "test-token" }, "board", answer)
      expect(run.exitCode).toBe(1)
      expect(run.stdout).toEqual([])
      expect(run.stderr).toEqual(["error: jan-ru has no project 4 that BOARD_TOKEN can read (a fine-grained token cannot read a user's project: use a classic token with read:project)"])
    }))

  it.effect("asks for BOARD_TOKEN, naming the permission, and does not take GITHUB_TOKEN for it", () =>
    Effect.gen(function*() {
      const run = yield* checkLive(200, { GITHUB_TOKEN: "test-token" }, "board")
      expect(run.exitCode).toBe(1)
      expect(run.stdout).toEqual([])
      expect(run.stderr).toEqual(["error: set BOARD_TOKEN to a classic token with the read:project permission"])
      expect(run.requests).toEqual([])
    }))

  it.effect("reports a refusal in one line that names the permission, and exits 1", () =>
    Effect.gen(function*() {
      const run = yield* checkLive(403, { BOARD_TOKEN: "test-token" }, "board")
      expect(run.exitCode).toBe(1)
      expect(run.stdout).toEqual([])
      expect(run.stderr).toHaveLength(1)
      expect(run.stderr[0]).toMatch(/^error: GitHub refused the board: the token needs the read:project permission .* \(HTTP 403\)$/)
    }))

  it.effect("prints the coverage from GitHub's own answer, and exits 3 where a repository is not auto-added", () =>
    Effect.gen(function*() {
      const answer = JSON.stringify({
        data: { user: { projectV2: {
          workflows: { nodes: [{ name: "Auto-add to project - finance-tools", enabled: true }] },
          items: { pageInfo: { hasNextPage: false, endCursor: null }, nodes: [{ content: { repository: { nameWithOwner: "jan-ru/finance-tools" } } }] }
        } } }
      })
      const run = yield* checkLive(200, { BOARD_TOKEN: "test-token" }, "board", answer)
      expect(run.exitCode).toBe(3)
      expect(run.stderr).toEqual([])
      expect(run.requests).toEqual(["https://api.github.com/graphql"])
      expect(run.stdout.join("\n")).toMatch(/finance-tools\s+on\s+1/)
    }))
})

describe("the check-live command", () => {
  const exitCode = process.exitCode
  afterEach(() => {
    vi.unstubAllGlobals()
    process.exitCode = exitCode
  })

  it.effect("exits 3 when it finds something", () =>
    Effect.gen(function*() {
      // Every repository answers 404: each is reported as missing, and nothing fails.
      const run = yield* checkLive(404, { GITHUB_TOKEN: "test-token" })
      expect(CHECKS_FAILED).toBe(3)
      expect(run.exitCode).toBe(3)
      expect(run.stderr).toEqual([])
      expect(run.stdout).toContain("jan-ru/syncdb: does not exist; a deploy would create it")
      expect(run.stdout.at(-1)).toMatch(/^\d+ finding\(s\)$/)
      expect(run.stdout.some((l) => l.includes("AGENTS.md"))).toBe(false)
    }))

  it.effect("reports a GitHub error in one line on stderr and exits 1", () =>
    Effect.gen(function*() {
      const run = yield* checkLive(500, { GITHUB_TOKEN: "test-token" })
      expect(run.exitCode).toBe(1)
      expect(run.stdout).toEqual([])
      expect(run.stderr).toHaveLength(1)
      expect(run.stderr[0]).toMatch(/^error: GitHub refused [^\n]+ \(HTTP 500\)$/)
    }))

  it.effect("reports a missing GITHUB_TOKEN in one line on stderr and exits 1, without asking GitHub", () =>
    Effect.gen(function*() {
      const run = yield* checkLive(200, {})
      expect(run.exitCode).toBe(1)
      expect(run.stdout).toEqual([])
      expect(run.stderr).toEqual(["error: set GITHUB_TOKEN to a token that can read the repositories"])
      expect(run.requests).toEqual([])
    }))
})
