/**
 * What the commands read from GitHub, as a service: a test provides a fake, `Cli.ts` the live one.
 *
 * Read-only. A token comes from the environment through Effect's `Config`, as a `Redacted` value,
 * so it never shows in a log or an error. `check-live` and `matrix` use `GITHUB_TOKEN`, which needs
 * read access to the repositories' contents, administration (for the private reporting flag) and
 * Dependabot secrets (whether a declared one exists); a fine-grained token with those three read
 * permissions is enough. `board` uses `BOARD_TOKEN`: the System board is a user-owned project, which
 * a fine-grained token cannot read, so it is a classic token with `read:project` (and `repo`, to see
 * the items of private repositories). Never commit one: put it in your shell or in `.env`, which is
 * ignored.
 */
import { Config, Context, Effect, Layer, Redacted, Schema } from "effect"
import type { Entry } from "./Agents.ts"
import type { BoardData } from "./Board.ts"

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
  /**
   * What the root path `path` is on the default branch. The contents API follows a symlink and reports its
   * target as a file, so the git tree is read instead; a link's target is the body of its blob.
   */
  readonly entry: (repo: string, path: string) => Effect.Effect<Entry, GitHubError>
  /** Whether private vulnerability reporting is on; `undefined` where GitHub does not say. */
  readonly privateReporting: (repo: string) => Effect.Effect<boolean | undefined, GitHubError>
  /**
   * The ruleset named `name` on `repo`, as GitHub returns it, or `undefined` if the repository does
   * not exist or has no ruleset of that name.
   */
  readonly ruleset: (repo: string, name: string) => Effect.Effect<unknown | undefined, GitHubError>
  /** Whether `repo` has the Dependabot secret `name`. GitHub says only that it exists, never its value. */
  readonly dependabotSecret: (repo: string, name: string) => Effect.Effect<boolean, GitHubError>
  /**
   * The workflows and the items' repositories of the user-owned project `number`; fails with
   * "<owner> has no project <number> that BOARD_TOKEN can read" if there is none. Reading it needs a classic token with
   * `read:project`.
   */
  readonly board: (number: number) => Effect.Effect<BoardData, GitHubError>
}

export class GitHub extends Context.Service<GitHub, Reader>()("github-config/GitHub") {
  /**
   * The live reader for `owner`'s repositories, with the token from the variable `tokenVariable`
   * (`GITHUB_TOKEN` unless told otherwise; `board` reads `BOARD_TOKEN`).
   */
  static readonly layer = (owner: string, tokenVariable = "GITHUB_TOKEN") =>
    Layer.effect(
      GitHub,
      Effect.gen(function*() {
        const token = yield* Config.Redacted(tokenVariable)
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

/** One page of a project's workflows and items; see `boardPage` for what is read from it. */
const BOARD_QUERY = `query($owner: String!, $number: Int!, $cursor: String) {
  user(login: $owner) {
    projectV2(number: $number) {
      workflows(first: 50) { nodes { name enabled } }
      items(first: 100, after: $cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { type content { __typename ... on Issue { repository { nameWithOwner } } ... on PullRequest { repository { nameWithOwner } } } }
      }
    }
  }
}`

/** What a refusal of the board for want of a permission tells the reader to do about it. */
export const BOARD_PERMISSION = "the token needs the read:project permission (a classic token; a fine-grained one cannot read a user-owned project)"

/** A project that is not there, or that the token cannot see: GitHub answers NOT_FOUND to a fine-grained token on a user's project too. */
const noProject = (owner: string, number: number) =>
  new GitHubError({
    message:
      `${owner} has no project ${number} that BOARD_TOKEN can read (a fine-grained token cannot read a user's project: use a classic token with read:project)`
  })

/** One page of the board, parsed: its workflows, its items' repositories, and where the next page starts. */
export interface BoardPage extends BoardData {
  readonly next: string | undefined
}

/**
 * Parse one page of the GraphQL answer. A missing project is a `GitHubError` ("<owner> has no project
 * <number>"; GitHub sends a `NOT_FOUND` error and a null project), and so is any other GraphQL error.
 * An item's repository is its name under `owner`, `<owner>/<name>` under another owner, and
 * `undefined` for a draft; an item of type `REDACTED`, which the token cannot see, is only counted.
 */
export const boardPage = (answer: unknown, owner: string, number: number): BoardPage | GitHubError => {
  const body = answer as {
    readonly errors?: ReadonlyArray<{ readonly message?: unknown; readonly type?: unknown }>
    readonly data?: {
      readonly user?: {
        readonly projectV2?: {
          readonly workflows: { readonly nodes: ReadonlyArray<{ readonly name: string; readonly enabled: boolean }> }
          readonly items: {
            readonly pageInfo: { readonly hasNextPage: boolean; readonly endCursor: string | null }
            readonly nodes: ReadonlyArray<{ readonly type?: string; readonly content: { readonly repository?: { readonly nameWithOwner: string } } | null }>
          }
        } | null
      } | null
    }
  }
  if (body.errors !== undefined && body.errors.length > 0) {
    const first = body.errors[0]!
    if (first.type === "NOT_FOUND") return noProject(owner, number)
    const scope = first.type === "INSUFFICIENT_SCOPES" || /scope/i.test(String(first.message))
    return new GitHubError({
      message: scope
        ? `GitHub refused the board: ${BOARD_PERMISSION}`
        : `GitHub's answer for the board has an error: ${String(first.message)}`
    })
  }
  const project = body.data?.user?.projectV2
  if (project === undefined || project === null) return noProject(owner, number)
  const prefix = `${owner}/`
  const seen = project.items.nodes.filter((item) => item.type !== "REDACTED")
  return {
    workflows: project.workflows.nodes.map((w) => ({ name: w.name, enabled: w.enabled })),
    hidden: project.items.nodes.length - seen.length,
    items: seen.map((item) => {
      const full = item.content?.repository?.nameWithOwner
      return full === undefined ? undefined : full.startsWith(prefix) ? full.slice(prefix.length) : full
    }),
    next: project.items.pageInfo.hasNextPage ? (project.items.pageInfo.endCursor ?? undefined) : undefined
  }
}

/** The entry for the root path `path` in a GET /git/trees answer; a link's target is read separately. */
export const entryOf = (tree: unknown, path: string):
  | { readonly kind: "missing" }
  | { readonly kind: "file" }
  | { readonly kind: "link"; readonly sha: string }
  | { readonly kind: "other" } => {
  const entries = (tree as { readonly tree?: unknown } | null | undefined)?.tree
  if (!Array.isArray(entries)) return { kind: "missing" }
  const found = (entries as ReadonlyArray<{ readonly path?: unknown; readonly mode?: unknown; readonly sha?: unknown }>)
    .find((e) => e.path === path)
  if (found === undefined) return { kind: "missing" }
  if (found.mode === "120000" && typeof found.sha === "string") return { kind: "link", sha: found.sha }
  return found.mode === "100644" || found.mode === "100755" ? { kind: "file" } : { kind: "other" }
}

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

  const boardRequest = (number: number, cursor: string | undefined) =>
    Effect.tryPromise({
      try: () =>
        fetch(`${API}/graphql`, {
          method: "POST",
          headers: {
            authorization: `Bearer ${Redacted.value(token)}`,
            "content-type": "application/json",
            "user-agent": "github-config"
          },
          body: JSON.stringify({ query: BOARD_QUERY, variables: { owner, number, cursor: cursor ?? null } })
        }),
      catch: (cause) => new GitHubError({ message: `GitHub could not be reached: ${String(cause)}` })
    })

  return {
    board: (number) =>
      Effect.gen(function*() {
        let workflows: BoardData["workflows"] = []
        const items: Array<string | undefined> = []
        let hidden = 0
        let cursor: string | undefined
        do {
          const response = yield* boardRequest(number, cursor)
          if (response.status === 401) {
            return yield* new GitHubError({ message: "BOARD_TOKEN was refused: it is invalid or expired", status: 401 })
          }
          if (response.status === 403) {
            const limited = response.headers.get("x-ratelimit-remaining") === "0"
            return yield* new GitHubError({
              message: `GitHub refused the board: ${limited ? "the rate limit is used up; try again later" : BOARD_PERMISSION}`,
              status: 403
            })
          }
          if (!response.ok) return yield* refused(`the board`, response)
          const page = boardPage(JSON.parse(yield* text(response)) as unknown, owner, number)
          if (page instanceof GitHubError) return yield* page
          workflows = page.workflows
          items.push(...page.items)
          hidden += page.hidden
          cursor = page.next
        } while (cursor !== undefined)
        return { workflows, items, hidden }
      }),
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
    entry: (repo, path) =>
      Effect.gen(function*() {
        const listing = yield* get(`${repo}/git/trees/HEAD`, "application/vnd.github+json")
        // An empty repository has no tree: GitHub answers 409 (or 404 where there is no such branch).
        if (listing.status === 404 || listing.status === 409) return { kind: "missing" } as const
        if (!listing.ok) return yield* refused(`${repo}'s tree`, listing)
        const found = entryOf(JSON.parse(yield* text(listing)) as unknown, path)
        if (found.kind !== "link") return found
        const blob = yield* get(`${repo}/git/blobs/${found.sha}`, "application/vnd.github.raw")
        if (!blob.ok) return yield* refused(`${repo}/${path}`, blob)
        return { kind: "link", target: (yield* text(blob)).trim() } as const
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
