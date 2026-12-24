/** `check-live` against a fake GitHub, `generate`'s files and the `agents` command on a temporary checkout. */
import { NodeServices } from "@effect/platform-node"
import { describe, expect, it } from "@effect/vitest"
import { ConfigProvider, Console, Effect, FileSystem, Layer } from "effect"
import { Command } from "effect/cli"
import { readFileSync, readlinkSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { afterEach, vi } from "vitest"
import { block, OPEN, problems, splice } from "../src/Agents.ts"
import { acceptedReadme, boardReport, CHECKS_FAILED, cli, findings, generatedFiles, notChecked, POLICY } from "../src/Cli.ts"
import type { BoardData } from "../src/Board.ts"
import { GitHub, GitHubError, type LiveSettings, type Reader } from "../src/GitHub.ts"
import { managed } from "../src/Repos.ts"
import { shortfalls } from "../src/Readme.ts"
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

/** A stand-in for docs/policies/agents.md, so the fake GitHub's AGENTS.md need not track the real one. */
const POLICY_TEXT = "# P\n\nrule\n"

/** A README for `name` that falls short on exactly what `Repos.ts` accepts for it. */
const readmeOf = (name: string): string => {
  const accepted = managed.find((m) => m.name === name)!.readmeShortfalls ?? []
  const badges = accepted.includes("has more than 3 badges") ? 4 : accepted.includes("has no badge") ? 0 : 1
  return [
    accepted.includes("title is not the repository's name") ? "# Another name" : `# ${name}`,
    ...Array.from({ length: badges }, () => "![CI](ci.svg)"),
    "What it is for.",
    ...(accepted.includes("has no Contents section") ? [] : ["## Contents"]),
    ...(accepted.includes("has no Documentation section") ? [] : ["## Documentation"])
  ].join("\n\n")
}

/** A GitHub where every repository matches `Repos.ts` and private ones point to @jan-ru. */
const conforming: Reader = {
  settings: (repo) => Effect.succeed(liveOf(repo)),
  entry: () => Effect.succeed({ kind: "link", target: "AGENTS.md" } as const),
  file: (repo, path) =>
    path === "README.md"
      ? Effect.succeed(readmeOf(repo))
      : path === "AGENTS.md"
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
        file: (repo, path) => repo === ".github" && path !== "AGENTS.md" && path !== "README.md" ? Effect.succeed("# edited by hand\n") : conforming.file(repo, path)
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
        entry: (repo, path) => (asked.push(`${repo}/${path}`), conforming.entry(repo, path)),
        file: (repo, path) => (asked.push(`${repo}/${path}`), conforming.file(repo, path))
      })
      // Both spies are wired: another repository's two paths are asked for.
      expect(asked).toContain("cap-tools/AGENTS.md")
      expect(asked).toContain("cap-tools/CLAUDE.md")
      expect(asked).not.toContain("syncdb/AGENTS.md")
      expect(asked).not.toContain("syncdb/CLAUDE.md")
    }))

  it.effect("reports a new README shortfall, and an accepted one that no longer holds", () =>
    Effect.gen(function*() {
      const found = yield* run({
        ...conforming,
        file: (repo, path) =>
          repo === "phd-research" && path === "README.md"
            ? Effect.succeed("# PhD\n\nResearch.\n\n## Contents\n")
            : conforming.file(repo, path)
      })
      expect(found).toEqual([
        { repository: "phd-research", problem: "README.md title is not the repository's name" },
        { repository: "phd-research", problem: "remove \"has no Contents section\" from readmeShortfalls: it no longer holds" }
      ])
    }))

  it.effect("asks for a README badge only from a repository with required checks", () =>
    Effect.gen(function*() {
      const bare = (name: string) => `# ${name}\n\nWhat it is for.\n\n## Contents\n\n## Documentation\n`
      const found = yield* run({
        ...conforming,
        file: (repo, path) =>
          (repo === "control-tower" || repo === "phd-research") && path === "README.md"
            ? Effect.succeed(bare(repo))
            : conforming.file(repo, path)
      })
      expect(found.filter((f) => f.problem.includes("badge"))).toEqual([
        { repository: "control-tower", problem: "README.md has no badge" }
      ])
    }))

  it.effect("does not read the README of a repository that does not exist", () =>
    Effect.gen(function*() {
      const asked: Array<string> = []
      yield* run({
        ...conforming,
        settings: (repo) => Effect.succeed(repo === "syncdb" ? undefined : liveOf(repo)),
        file: (repo, path) => (asked.push(`${repo}/${path}`), conforming.file(repo, path))
      })
      expect(asked).toContain("cap-tools/README.md")
      expect(asked).not.toContain("syncdb/README.md")
    }))
})

describe("control-tower's own AGENTS.md", () => {
  it("carries the block the policy yields, and CLAUDE.md links to it", () => {
    const own = readFileSync(fileURLToPath(new URL("../../AGENTS.md", POLICY)), "utf8")
    const policy = readFileSync(fileURLToPath(POLICY), "utf8")
    expect(problems(own, { kind: "link", target: "AGENTS.md" }, block(policy))).toEqual([])
    expect(readlinkSync(fileURLToPath(new URL("../../CLAUDE.md", POLICY)))).toBe("AGENTS.md")
  })
})

describe("control-tower's own README.md", () => {
  it("follows the standard, with nothing accepted", () => {
    const own = readFileSync(fileURLToPath(new URL("../../README.md", POLICY)), "utf8")
    expect(shortfalls(own, { name: "control-tower", hasCi: true })).toEqual([])
    expect(managed.find((m) => m.name === "control-tower")!.readmeShortfalls).toBeUndefined()
  })
})

describe("agents opt-out", () => {
  it("lists no repository, since none opts out", () => {
    expect(notChecked).toEqual([])
  })

  it("gives each opt-out a reason", () => {
    expect(managed.every((r) => r.agentsOptOut === undefined || r.agentsOptOut.trim() !== "")).toBe(true)
  })
})

describe("accepted README shortfalls", () => {
  it("lists each repository that has some, on one line, and no other", () => {
    expect(acceptedReadme).toContain("jan-ru/cap-tools: README.md accepted for now: has no Contents section")
    expect(acceptedReadme).toHaveLength(managed.filter((r) => (r.readmeShortfalls ?? []).length > 0).length)
    expect(acceptedReadme.some((line) => line.startsWith("jan-ru/control-tower:"))).toBe(false)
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
      // The accepted README shortfalls are printed, and not counted.
      expect(run.stdout).toContain("jan-ru/cap-tools: README.md accepted for now: has no Contents section")
      const printed = run.stdout.length - 1 - acceptedReadme.length
      expect(run.stdout.at(-1)).toBe(`${printed} finding(s)`)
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

/** `github-config agents <checkout>` on `dir`: what it printed and the exit code it set. */
const agents = (dir: string) =>
  Effect.gen(function*() {
    const stdout: Array<string> = []
    const stderr: Array<string> = []
    const console: Console.Console = Object.assign(Object.create(globalThis.console), {
      log: (...args: ReadonlyArray<unknown>) => stdout.push(args.join(" ")),
      error: (...args: ReadonlyArray<unknown>) => stderr.push(args.join(" "))
    })
    process.exitCode = undefined
    yield* Command.runWith(cli, { version: "0.1.0" })(["agents", dir]).pipe(
      Effect.provideService(Console.Console, console),
      Effect.provide(NodeServices.layer)
    )
    return { stdout, stderr, exitCode: process.exitCode }
  })

/** A temporary directory with a `.git` in it, and the shared block the real policy yields. */
const checkout = Effect.gen(function*() {
  const fs = yield* FileSystem.FileSystem
  const dir = yield* fs.makeTempDirectoryScoped()
  yield* fs.makeDirectory(`${dir}/.git`)
  const policy = yield* fs.readFileString(fileURLToPath(POLICY))
  const spliced = splice(undefined, block(policy))
  if (!spliced.ok) throw new Error(spliced.problem)
  return { fs, dir, policy, fresh: spliced.text }
})

describe("the agents command", () => {
  it.effect("writes the block into an empty checkout and links CLAUDE.md", () =>
    Effect.gen(function*() {
      const { fs, dir, fresh } = yield* checkout
      const run = yield* agents(dir)
      expect(yield* fs.readFileString(`${dir}/AGENTS.md`)).toBe(fresh)
      expect(yield* fs.readLink(`${dir}/CLAUDE.md`)).toBe("AGENTS.md")
      expect(run.stdout).toEqual([`linked ${dir}/CLAUDE.md -> AGENTS.md`, `wrote ${dir}/AGENTS.md`])
      expect(run.stderr).toEqual([])
      expect(run.exitCode ?? 0).toBe(0)
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))

  it.effect("is idempotent: the second run says it is up to date", () =>
    Effect.gen(function*() {
      const { fs, dir, fresh } = yield* checkout
      yield* agents(dir)
      const run = yield* agents(dir)
      expect(run.stdout).toEqual([`${dir}/AGENTS.md is up to date`])
      expect(yield* fs.readFileString(`${dir}/AGENTS.md`)).toBe(fresh)
      expect(run.exitCode ?? 0).toBe(0)
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))

  it.effect("keeps a repository's own rules below the block", () =>
    Effect.gen(function*() {
      const { fs, dir } = yield* checkout
      yield* fs.writeFileString(`${dir}/AGENTS.md`, "# AGENTS.md\n\n## Own\n\nUse tabs.\n")
      yield* agents(dir)
      const text = yield* fs.readFileString(`${dir}/AGENTS.md`)
      expect(text).toContain("## Own\n\nUse tabs.\n")
      expect(text.indexOf("## Own")).toBeGreaterThan(text.indexOf("<!--"))
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))

  it.effect("stops when CLAUDE.md is a separate file, and writes nothing", () =>
    Effect.gen(function*() {
      const { fs, dir } = yield* checkout
      yield* fs.writeFileString(`${dir}/CLAUDE.md`, "my rules\n")
      const run = yield* agents(dir)
      expect(run.stderr).toEqual(["error: CLAUDE.md is a separate file; merge it into AGENTS.md by hand first"])
      expect(run.exitCode).toBe(1)
      expect(yield* fs.exists(`${dir}/AGENTS.md`)).toBe(false)
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))

  it.effect("stops when CLAUDE.md links elsewhere", () =>
    Effect.gen(function*() {
      const { fs, dir } = yield* checkout
      yield* fs.symlink("OTHER.md", `${dir}/CLAUDE.md`)
      const run = yield* agents(dir)
      expect(run.stderr).toEqual(["error: CLAUDE.md links to OTHER.md, not AGENTS.md"])
      expect(run.exitCode).toBe(1)
      expect(yield* fs.exists(`${dir}/AGENTS.md`)).toBe(false)
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))

  it.effect("stops on a broken AGENTS.md and leaves it unchanged", () =>
    Effect.gen(function*() {
      const { fs, dir } = yield* checkout
      const broken = `# AGENTS.md\n\n${OPEN}\nhalf\n`
      yield* fs.writeFileString(`${dir}/AGENTS.md`, broken)
      const run = yield* agents(dir)
      expect(run.stderr).toEqual(["error: AGENTS.md has an opening marker without its closing one"])
      expect(run.exitCode).toBe(1)
      expect(yield* fs.readFileString(`${dir}/AGENTS.md`)).toBe(broken)
      expect(yield* fs.exists(`${dir}/CLAUDE.md`)).toBe(false)
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))

  it.effect("stops when the directory is not a git checkout", () =>
    Effect.gen(function*() {
      const fs = yield* FileSystem.FileSystem
      const dir = yield* fs.makeTempDirectoryScoped()
      const run = yield* agents(dir)
      expect(run.stderr).toEqual([`error: ${dir} is not a git checkout`])
      expect(run.exitCode).toBe(1)
      expect(yield* fs.exists(`${dir}/AGENTS.md`)).toBe(false)
    }).pipe(Effect.scoped, Effect.provide(NodeServices.layer)))
})
