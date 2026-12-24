/**
 * `github-config generate` and `github-config audit`: the shared files, from `Repos.ts` and
 * `Security.ts`.
 *
 * - `generate [--out DIR]` writes the generated files (jan-ru/.github's SECURITY.md and each
 *   kept repository's ruleset file) under `DIR/<repository>/` (default `out`), to be copied
 *   into those repositories by pull requests there. Offline.
 * - `check-live` reads every managed repository's settings, `SECURITY.md` and private
 *   reporting flag, each repository's ruleset `main`, whether each declared Dependabot secret
 *   exists, every generated file, each repository's `AGENTS.md` and what its `CLAUDE.md` is
 *   (against `docs/policies/agents.md`), and each repository's `README.md` (against ADR-0046's
 *   standard), and lists where they differ from `Repos.ts` and the convention. Read-only; needs
 *   `GITHUB_TOKEN`. Exit 3 when it finds something. A settings difference is what the next
 *   `pnpm deploy` would change.
 * - `matrix [--config]` prints the managed repositories as rows and their settings as
 *   columns, live from GitHub, marking each value `Repos.ts` would change. Read-only; needs
 *   `GITHUB_TOKEN`. With `--config` it prints what `Repos.ts` declares and reads nothing.
 *
 * - `board` reads the System board (GitHub Project 4) and prints, per managed repository, whether an
 *   auto-add workflow watches it and how many items it has, then the other workflows and anything
 *   unattributed or unmanaged. Read-only; needs `BOARD_TOKEN`, a classic token with `read:project` (and `repo`, for private repositories)
 *   (a fine-grained one cannot read a user-owned project). Exit 3 when a managed repository is not
 *   auto-added.
 *
 * - `agents <checkout>` writes the shared block into that checkout's `AGENTS.md` and links `CLAUDE.md`
 *   to it. Offline; writes nothing until every check has passed.
 *
 * Repository settings are not here: `alchemy.run.ts` manages those.
 */
import { fileURLToPath } from "node:url"
import { Console, Effect, FileSystem, Path } from "effect"
import { Argument, Command, Flag } from "effect/cli"
import { block, FILE, LINK, problems, splice } from "./Agents.ts"
import { GitHub, GitHubError } from "./GitHub.ts"
import { compare, README, shortfalls } from "./Readme.ts"
import { BOARD, DOT_GITHUB, managed, OWNER } from "./Repos.ts"
import * as Board from "./Board.ts"
import * as Matrix from "./Matrix.ts"
import * as Rulesets from "./Rulesets.ts"
import * as Security from "./Security.ts"
import * as Settings from "./Settings.ts"

/** Every file `generate` writes, as (repository, path in it, text). */
export const generatedFiles = (owner: string): ReadonlyArray<readonly [repo: string, path: string, text: string]> => [
  [DOT_GITHUB, "SECURITY.md", Security.accountDefault(owner)],
  ...managed
    .filter((repo) => repo.rulesetFile)
    .map((repo) => [repo.name, Rulesets.RULESET_FILE, Rulesets.render(Rulesets.declared(repo))] as const)
]

export const CHECKS_FAILED = 3

const generate = Command.make("generate", {
  out: Flag.String("out").pipe(Flag.withDescription("Where to write; each file goes under OUT/<repository>/."), Flag.withDefault("out"))
}, ({ out }) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const path = yield* Path.Path
    for (const [repo, file, text] of generatedFiles(OWNER)) {
      const target = path.join(out, repo, file)
      yield* fs.makeDirectory(path.dirname(target), { recursive: true })
      yield* fs.writeFileString(target, text)
      yield* Console.log(`wrote ${target}`)
    }
  }))

/** Each managed repository as `audit` sees it. */
const observe = Effect.gen(function*() {
  const github = yield* GitHub
  return yield* Effect.forEach(managed, (repo) =>
    Effect.gen(function*() {
      const policy = (yield* github.file(repo.name, "SECURITY.md")) ??
        (yield* github.file(repo.name, ".github/SECURITY.md"))
      const privateReporting = repo.visibility === "public" ? yield* github.privateReporting(repo.name) : undefined
      return { name: repo.name, visibility: repo.visibility, policy, privateReporting } satisfies Security.Observed
    }), { concurrency: 4 })
})

/** The generated files that differ from what `generate` writes, in their repositories. */
const drift = Effect.gen(function*() {
  const github = yield* GitHub
  const findings: Array<Security.Finding> = []
  for (const [repo, file, text] of generatedFiles(OWNER)) {
    if ((yield* github.file(repo, file)) !== text) {
      findings.push({ repository: repo, problem: `${file} differs from what generate writes` })
    }
  }
  return findings
})

/** Each managed repository's declared settings that differ from its live ones. */
const settingsDrift = Effect.gen(function*() {
  const github = yield* GitHub
  const found = yield* Effect.forEach(managed, (repo) =>
    Effect.gen(function*() {
      const live = yield* github.settings(repo.name)
      if (live === undefined) return [{ repository: repo.name, problem: "does not exist; a deploy would create it" }]
      return Settings.differences(repo, live).map((d) => ({ repository: repo.name, problem: `deploy would change ${d}` }))
    }), { concurrency: 4 })
  return found.flat()
})

/**
 * Each managed repository whose ruleset `main` differs from the one ADR-0020 declares. A repository
 * that does not exist is skipped: `settingsDrift` already reports it, and it has no ruleset to read.
 */
const rulesetDrift = Effect.gen(function*() {
  const github = yield* GitHub
  const found = yield* Effect.forEach(managed, (repo) =>
    Effect.gen(function*() {
      if ((yield* github.settings(repo.name)) === undefined) return []
      const live = yield* github.ruleset(repo.name, Rulesets.RULESET)
      return Rulesets.differences(Rulesets.declared(repo), live).map((d) => ({
        repository: repo.name,
        problem: `ruleset ${Rulesets.RULESET}: ${d}`
      }))
    }), { concurrency: 4 })
  return found.flat()
})

/**
 * Each declared Dependabot secret that is not set. Only the declared names are asked for, and a
 * repository that does not exist is skipped, as in `rulesetDrift`.
 */
const missingSecrets = Effect.gen(function*() {
  const github = yield* GitHub
  const found = yield* Effect.forEach(managed.filter((repo) => repo.dependabotSecrets !== undefined), (repo) =>
    Effect.gen(function*() {
      if ((yield* github.settings(repo.name)) === undefined) return []
      const missing: Array<Security.Finding> = []
      for (const name of repo.dependabotSecrets ?? []) {
        if (!(yield* github.dependabotSecret(repo.name, name))) {
          missing.push({ repository: repo.name, problem: `Dependabot secret ${name} is not set` })
        }
      }
      return missing
    }), { concurrency: 4 })
  return found.flat()
})

/** docs/policies/agents.md, found from this file so it works from any directory. */
export const POLICY: URL = new URL("../../docs/policies/agents.md", import.meta.url)

/**
 * Each managed repository, unless it opted out, whose `AGENTS.md` lacks the shared block of `policy`
 * or whose `CLAUDE.md` is not a link to it. A repository that does not exist is skipped, as in `rulesetDrift`.
 */
const agentsDrift = (policy: string) =>
  Effect.gen(function*() {
    const github = yield* GitHub
    const shared = block(policy)
    const found = yield* Effect.forEach(managed.filter((repo) => repo.agentsOptOut === undefined), (repo) =>
      Effect.gen(function*() {
        if ((yield* github.settings(repo.name)) === undefined) return []
        const agents = yield* github.file(repo.name, FILE)
        const claude = yield* github.entry(repo.name, LINK)
        return problems(agents, claude, shared).map((problem) => ({ repository: repo.name, problem }))
      }), { concurrency: 4 })
    return found.flat()
  })

/** The repositories that opted out of the shared block, as lines check-live prints apart from its findings. */
export const notChecked: ReadonlyArray<string> = managed.flatMap((repo) =>
  repo.agentsOptOut === undefined ? [] : [`${OWNER}/${repo.name}: AGENTS.md not checked: ${repo.agentsOptOut}`])

/**
 * Each managed repository whose README falls short on something `Repos.ts` does not accept, or no longer on something
 * it does (ADR-0046). A repository that does not exist is skipped, as in `rulesetDrift`.
 */
const readmeDrift = Effect.gen(function*() {
  const github = yield* GitHub
  const found = yield* Effect.forEach(managed, (repo) =>
    Effect.gen(function*() {
      if ((yield* github.settings(repo.name)) === undefined) return []
      const text = yield* github.file(repo.name, README)
      const now = shortfalls(text, { name: repo.name, hasCi: repo.requiredChecks.length > 0 })
      return compare(now, repo.readmeShortfalls ?? []).map((problem) => ({ repository: repo.name, problem }))
    }), { concurrency: 4 })
  return found.flat()
})

/** The README shortfalls `Repos.ts` accepts, one line per repository, which check-live prints apart from its findings. */
export const acceptedReadme: ReadonlyArray<string> = managed.flatMap((repo) =>
  (repo.readmeShortfalls ?? []).length === 0
    ? []
    : [`${OWNER}/${repo.name}: ${README} accepted for now: ${repo.readmeShortfalls!.join("; ")}`])

/** The findings of check-live for the policy text `policy`, without printing them. */
export const findings = (policy: string) => Effect.gen(function*() {
  const observed = yield* observe
  return [
    ...(yield* settingsDrift),
    ...(yield* rulesetDrift),
    ...(yield* missingSecrets),
    ...observed.flatMap((repo) => Security.audit(OWNER, repo)),
    ...(yield* drift),
    ...(yield* agentsDrift(policy)),
    ...(yield* readmeDrift)
  ]
})

/** Run `effect` against the live GitHub, turning its failures into a one-line error. */
const withGitHub = <A>(effect: Effect.Effect<A, GitHubError, GitHub>, tokenVariable = "GITHUB_TOKEN", needs = "a token that can read the repositories") =>
  effect.pipe(
    Effect.provide(GitHub.layer(OWNER, tokenVariable)),
    Effect.catchTag("GitHubError", (e) => stop(`${e.message}${e.status === undefined ? "" : ` (HTTP ${e.status})`}`)),
    Effect.catchTag("ConfigError", () => stop(`set ${tokenVariable} to ${needs}`))
  )

/** The text of docs/policies/agents.md, or a one-line stop when it cannot be read. */
const readPolicy = Effect.gen(function*() {
  const fs = yield* FileSystem.FileSystem
  const policy = yield* fs.readFileString(fileURLToPath(POLICY)).pipe(Effect.option)
  return policy._tag === "None" ? undefined : policy.value
})

const checkLive = Command.make("check-live", {}, () =>
  Effect.gen(function*() {
    const policy = yield* readPolicy
    if (policy === undefined) return yield* stop("cannot read docs/policies/agents.md")
    yield* withGitHub(Effect.gen(function*() {
      const found = yield* findings(policy)
      for (const line of [...notChecked, ...acceptedReadme]) yield* Console.log(line)
      for (const f of found) yield* Console.log(`${OWNER}/${f.repository}: ${f.problem}`)
      yield* Console.log(found.length === 0 ? "all repositories follow the convention" : `${found.length} finding(s)`)
      if (found.length > 0) process.exitCode = CHECKS_FAILED
    }))
  }))

const agents = Command.make("agents", {
  checkout: Argument.String("checkout").pipe(Argument.withDescription("A git checkout whose AGENTS.md gets the shared block."))
}, ({ checkout }) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const path = yield* Path.Path
    if (!(yield* fs.exists(path.join(checkout, ".git")))) return yield* stop(`${checkout} is not a git checkout`)
    const policy = yield* readPolicy
    if (policy === undefined) return yield* stop("cannot read docs/policies/agents.md")
    const agentsFile = path.join(checkout, FILE)
    const claudeFile = path.join(checkout, LINK)
    const target = yield* fs.readLink(claudeFile).pipe(Effect.option)
    let createLink = false
    if (target._tag === "Some") {
      if (target.value !== FILE) return yield* stop(`${LINK} links to ${target.value}, not ${FILE}`)
    } else if (yield* fs.exists(claudeFile)) {
      return yield* stop(`${LINK} is a separate file; merge it into ${FILE} by hand first`)
    } else {
      createLink = true
    }
    const existing = (yield* fs.exists(agentsFile)) ? yield* fs.readFileString(agentsFile) : undefined
    const spliced = splice(existing, block(policy))
    if (!spliced.ok) return yield* stop(`${FILE} ${spliced.problem}`)
    // Every check is done. The link goes first: alone it is harmless, and a re-run writes AGENTS.md.
    if (createLink) {
      yield* fs.symlink(FILE, claudeFile)
      yield* Console.log(`linked ${claudeFile} -> ${FILE}`)
    }
    if (spliced.text === existing) {
      yield* Console.log(`${agentsFile} is up to date`)
    } else {
      yield* fs.writeFileString(agentsFile, spliced.text)
      yield* Console.log(`wrote ${agentsFile}`)
    }
  }))

/** The live matrix: every managed repository's settings, read from GitHub. */
export const liveMatrix = Effect.gen(function*() {
  const github = yield* GitHub
  const live = yield* Effect.forEach(managed, (repo) => github.settings(repo.name), { concurrency: 4 })
  return Matrix.fromLive(managed.map((repo, i) => [repo, live[i]] as const))
})

const matrix = Command.make("matrix", {
  config: Flag.Boolean("config").pipe(Flag.withDescription("Show what Repos.ts declares; do not read GitHub."), Flag.withDefault(false))
}, ({ config }) =>
  config
    ? Console.log(Matrix.render(Matrix.fromConfig(managed), OWNER))
    : withGitHub(liveMatrix.pipe(Effect.flatMap((m) => Console.log(Matrix.render(m, OWNER))))))

/** The board's coverage of the managed repositories, read from GitHub and printed; sets exit 3 when one is not auto-added. */
export const boardReport = Effect.gen(function*() {
  const github = yield* GitHub
  const data = yield* github.board(BOARD)
  const coverage = Board.coverage(managed, data)
  yield* Console.log(Board.render(coverage))
  if (!Board.allAutoAdded(coverage)) process.exitCode = CHECKS_FAILED
})

const board = Command.make("board", {}, () =>
  withGitHub(boardReport, "BOARD_TOKEN", "a classic token with the read:project permission"))

/** Report a failure in one line and exit 1, without a stack trace. */
const stop = (message: string) =>
  Console.error(`error: ${message}`).pipe(Effect.andThen(Effect.sync(() => (process.exitCode = 1))))

export const cli = Command.make("github-config").pipe(
  Command.withDescription("jan-ru's repositories: generate the shared files, check the live ones, show their settings, and show the board's auto-add coverage."),
  Command.withSubcommands([generate, checkLive, agents, matrix, board])
)
