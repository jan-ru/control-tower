/**
 * What `audit` reads from GitHub, as a service: a test provides a fake, `Cli.ts` the live one.
 *
 * Read-only. The token comes from `GITHUB_TOKEN` through Effect's `Config`, as a `Redacted`
 * value, so it never shows in a log or an error. It needs read access to the repositories'
 * contents, administration (for the private reporting flag) and Dependabot secrets (whether a
 * declared one exists); a fine-grained token with those three read permissions is enough. Never commit it: put it in your shell or in `.env`,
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
  /** The merge buttons GitHub offers on a pull request. */
  readonly allowSquashMerge: boolean
  readonly allowMergeCommit: boolean
  readonly allowRebaseMerge: boolean
  /** The names of the rulesets with a rule on the default branch, in GitHub's order; empty when none. */
  readonly defaultBranchRulesets: ReadonlyArray<string>
}

export interface Reader {
  /** The repository's live settings, or `undefined` if there is no such repository. */
  readonly settings: (repo: string) => Effect.Effect<LiveSettings | undefined, GitHubError>
  /** The text of `path` on the default branch, or `undefined` if there is no such file. */
  readonly file: (repo: string, path: string) => Effect.Effect<string | undefined, GitHubError>
  /** Whether private vulnerability reporting is on; `undefined` where GitHub does not say. */
  readonly privateReporting: (repo: string) => Effect.Effect<boolean | undefined, GitHubError>
  /**
   * The ruleset named `name` on `repo`, as GitHub returns it, or `undefined` if the repository does
   * not exist or has no ruleset of that name.
   */
  readonly ruleset: (repo: string, name: string) => Effect.Effect<unknown | undefined, GitHubError>
  /** Whether `repo` has the Dependabot secret `name`. GitHub says only that it exists, never its value. */
  readonly dependabotSecret: (repo: string, name: string) => Effect.Effect<boolean, GitHubError>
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

/** A rule as `GET /repos/{owner}/{repo}/rules/branches/{branch}` lists it. */
export interface Rule {
  readonly ruleset_id?: unknown
}

/** A ruleset as `GET /repos/{owner}/{repo}/rulesets` lists it. */
export interface Ruleset {
  readonly id?: unknown
  readonly name?: unknown
}

/**
 * The names of the rulesets the rules come from, each once, in the order of their first rule.
 * A ruleset the list does not name (one inherited from elsewhere) shows as `#<id>`.
 */
export const rulesetNames = (rules: ReadonlyArray<Rule>, rulesets: ReadonlyArray<Ruleset>): ReadonlyArray<string> => {
  const names = new Map(rulesets.map((r) => [r.id, typeof r.name === "string" ? r.name : undefined]))
  const ids = [...new Set(rules.map((rule) => rule.ruleset_id).filter((id) => typeof id === "number"))]
  return ids.map((id) => names.get(id) ?? `#${id}`)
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

  const json = (what: string, path: string) =>
    Effect.gen(function*() {
      const response = yield* get(path, "application/vnd.github+json")
      if (!response.ok) return yield* refused(what, response)
      return JSON.parse(yield* text(response)) as unknown
    })

  // The rules on a branch name the ruleset each comes from by id; the repository's rulesets name them.
  const rulesetsOn = (repo: string, branch: string) =>
    Effect.gen(function*() {
      const rules = (yield* json(`${repo}'s rules on ${branch}`, `${repo}/rules/branches/${encodeURIComponent(branch)}`)) as
        ReadonlyArray<Rule>
      if (rules.length === 0) return []
      return rulesetNames(rules, (yield* json(`${repo}'s rulesets`, `${repo}/rulesets`)) as ReadonlyArray<Ruleset>)
    })

  return {
    settings: (repo) =>
      Effect.gen(function*() {
        const response = yield* get(repo, "application/vnd.github+json")
        if (response.status === 404) return undefined
        if (!response.ok) return yield* refused(`${repo}'s settings`, response)
        const body = JSON.parse(yield* text(response)) as Record<string, unknown>
        const defaultBranch = String(body["default_branch"])
        return {
          visibility: String(body["visibility"]),
          description: typeof body["description"] === "string" ? body["description"] : null,
          homepage: typeof body["homepage"] === "string" ? body["homepage"] : null,
          defaultBranch,
          deleteBranchOnMerge: body["delete_branch_on_merge"] === true,
          archived: body["archived"] === true,
          allowSquashMerge: body["allow_squash_merge"] === true,
          allowMergeCommit: body["allow_merge_commit"] === true,
          allowRebaseMerge: body["allow_rebase_merge"] === true,
          defaultBranchRulesets: yield* rulesetsOn(repo, defaultBranch)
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
      }),
    ruleset: (repo, name) =>
      Effect.gen(function*() {
        const listing = yield* get(`${repo}/rulesets?includes_parents=false&per_page=100`, "application/vnd.github+json")
        if (listing.status === 404) return undefined
        if (!listing.ok) return yield* refused(`${repo}'s rulesets`, listing)
        const listed = JSON.parse(yield* text(listing)) as ReadonlyArray<Ruleset>
        const match = listed.find((r) => r.name === name)
        if (match === undefined || typeof match.id !== "number") return undefined
        return yield* json(`${repo}'s ruleset ${name}`, `${repo}/rulesets/${match.id}`)
      }),
    dependabotSecret: (repo, name) =>
      Effect.gen(function*() {
        const response = yield* get(`${repo}/dependabot/secrets/${encodeURIComponent(name)}`, "application/vnd.github+json")
        if (response.status === 404) return false
        if (!response.ok) return yield* refused(`${repo}'s Dependabot secret ${name}`, response)
        return true
      })
  }
}
