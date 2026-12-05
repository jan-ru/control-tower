/**
 * What `audit` reads from GitHub, as a service: a test provides a fake, `Cli.ts` the live one.
 *
 * Read-only. The token comes from `GITHUB_TOKEN` through Effect's `Config`, as a `Redacted`
 * value, so it never shows in a log or an error. It needs read access to the repositories'
 * contents and administration (for the private reporting flag); a fine-grained token with
 * those two read permissions is enough. Never commit it: put it in your shell or in `.env`,
 * which is ignored.
 */
import { Config, Context, Effect, Layer, Redacted, Schema } from "effect"

export class GitHubError extends Schema.TaggedError<GitHubError>()("GitHubError", {
  message: Schema.String,
  status: Schema.optionalKey(Schema.Number)
}) {}

/** The live settings `Repos.Settings` names, as GitHub reports them. */
export interface LiveSettings {
  readonly visibility: string
  readonly description: string | null
  readonly homepage: string | null
  readonly defaultBranch: string
  readonly deleteBranchOnMerge: boolean
  readonly archived: boolean
}

export interface Reader {
  /** The repository's live settings, or `undefined` if there is no such repository. */
  readonly settings: (repo: string) => Effect.Effect<LiveSettings | undefined, GitHubError>
  /** The text of `path` on the default branch, or `undefined` if there is no such file. */
  readonly file: (repo: string, path: string) => Effect.Effect<string | undefined, GitHubError>
  /** Whether private vulnerability reporting is on; `undefined` where GitHub does not say. */
  readonly privateReporting: (repo: string) => Effect.Effect<boolean | undefined, GitHubError>
}

export class GitHub extends Context.Service<GitHub, Reader>()("github-config/GitHub") {
  /** The live reader for `owner`'s repositories, with the token from `GITHUB_TOKEN`. */
  static readonly layer = (owner: string) =>
    Layer.effect(
      GitHub,
      Effect.gen(function*() {
        const token = yield* Config.Redacted("GITHUB_TOKEN")
        return live(owner, token)
      })
    )
}

const API = "https://api.github.com"

const live = (owner: string, token: Redacted.Redacted<string>): Reader => {
  const get = (path: string, accept: string) =>
    Effect.tryPromise({
      try: () =>
        fetch(`${API}/repos/${owner}/${path}`, {
          headers: {
            accept,
            authorization: `Bearer ${Redacted.value(token)}`,
            "user-agent": "github-config",
            "x-github-api-version": "2022-11-28"
          }
        }),
      catch: (cause) => new GitHubError({ message: `GitHub could not be reached: ${String(cause)}` })
    })

  const text = (response: Response) =>
    Effect.tryPromise({
      try: () => response.text(),
      catch: () => new GitHubError({ message: "GitHub's answer could not be read" })
    })

  const refused = (what: string, response: Response) =>
    new GitHubError({ message: `GitHub refused ${what}`, status: response.status })

  return {
    settings: (repo) =>
      Effect.gen(function*() {
        const response = yield* get(repo, "application/vnd.github+json")
        if (response.status === 404) return undefined
        if (!response.ok) return yield* refused(`${repo}'s settings`, response)
        const body = JSON.parse(yield* text(response)) as Record<string, unknown>
        return {
          visibility: String(body["visibility"]),
          description: typeof body["description"] === "string" ? body["description"] : null,
          homepage: typeof body["homepage"] === "string" ? body["homepage"] : null,
          defaultBranch: String(body["default_branch"]),
          deleteBranchOnMerge: body["delete_branch_on_merge"] === true,
          archived: body["archived"] === true
        }
      }),
    file: (repo, path) =>
      Effect.gen(function*() {
        const response = yield* get(`${repo}/contents/${path}`, "application/vnd.github.raw")
        if (response.status === 404) return undefined
        if (!response.ok) return yield* refused(`${repo}/${path}`, response)
        return yield* text(response)
      }),
    privateReporting: (repo) =>
      Effect.gen(function*() {
        const response = yield* get(`${repo}/private-vulnerability-reporting`, "application/vnd.github+json")
        // GitHub answers 404 or 422 for a private repository, which cannot have the feature.
        if (response.status === 404 || response.status === 422) return undefined
        if (!response.ok) return yield* refused(`${repo}'s private reporting flag`, response)
        const body = JSON.parse(yield* text(response)) as { readonly enabled?: unknown }
        return typeof body.enabled === "boolean" ? body.enabled : undefined
      })
  }
}
