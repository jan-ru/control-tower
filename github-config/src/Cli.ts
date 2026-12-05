/**
 * `github-config generate` and `github-config audit`: the shared files, from `Repos.ts` and
 * `Security.ts`.
 *
 * - `generate [--out DIR]` writes jan-ru/.github's files under `DIR/.github/` (default `out`),
 *   to be copied into that repository by a pull request there. Offline.
 * - `check-live` reads every managed repository's settings, `SECURITY.md` and private
 *   reporting flag, and jan-ru/.github's files, and lists where they differ from `Repos.ts`
 *   and the convention. Read-only; needs `GITHUB_TOKEN`. Exit 3 when it finds something.
 *   A settings difference is what the next `pnpm deploy` would change.
 *
 * Repository settings are not here: `alchemy.run.ts` manages those.
 */
import { Console, Effect, FileSystem, Path } from "effect"
import { Command, Flag } from "effect/cli"
import { GitHub } from "./GitHub.ts"
import { DOT_GITHUB, managed, OWNER } from "./Repos.ts"
import * as Security from "./Security.ts"
import * as Settings from "./Settings.ts"

/** The files jan-ru/.github holds, by path in that repository. */
export const dotGithubFiles = (owner: string): ReadonlyArray<readonly [path: string, text: string]> => [
  ["SECURITY.md", Security.accountDefault(owner)]
]

export const CHECKS_FAILED = 3

const generate = Command.make("generate", {
  out: Flag.String("out").pipe(Flag.withDescription("Where to write; files go under OUT/.github/."), Flag.withDefault("out"))
}, ({ out }) =>
  Effect.gen(function*() {
    const fs = yield* FileSystem.FileSystem
    const path = yield* Path.Path
    for (const [file, text] of dotGithubFiles(OWNER)) {
      const target = path.join(out, DOT_GITHUB, file)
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

/** jan-ru/.github's files that differ from what `generate` writes. */
const drift = Effect.gen(function*() {
  const github = yield* GitHub
  const findings: Array<Security.Finding> = []
  for (const [file, text] of dotGithubFiles(OWNER)) {
    const live = yield* github.file(DOT_GITHUB, file)
    if (live !== text) {
      findings.push({ repository: DOT_GITHUB, problem: `${file} differs from what generate writes` })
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

/** The findings of `check-live`, without printing them. */
export const findings = Effect.gen(function*() {
  const observed = yield* observe
  return [
    ...(yield* settingsDrift),
    ...observed.flatMap((repo) => Security.audit(OWNER, repo)),
    ...(yield* drift)
  ]
})

const checkLive = Command.make("check-live", {}, () =>
  Effect.gen(function*() {
    const found = yield* findings
    for (const f of found) yield* Console.log(`${OWNER}/${f.repository}: ${f.problem}`)
    yield* Console.log(found.length === 0 ? "all repositories follow the convention" : `${found.length} finding(s)`)
    if (found.length > 0) process.exitCode = CHECKS_FAILED
  }).pipe(
    Effect.provide(GitHub.layer(OWNER)),
    Effect.catchTag("GitHubError", (e) => stop(`${e.message}${e.status === undefined ? "" : ` (HTTP ${e.status})`}`)),
    Effect.catchTag("ConfigError", () => stop("set GITHUB_TOKEN to a token that can read the repositories"))
  ))

/** Report a failure in one line and exit 1, without a stack trace. */
const stop = (message: string) =>
  Console.error(`error: ${message}`).pipe(Effect.andThen(Effect.sync(() => (process.exitCode = 1))))

export const cli = Command.make("github-config").pipe(
  Command.withDescription("jan-ru's repositories: generate the shared files, and check the live ones."),
  Command.withSubcommands([generate, checkLive])
)
