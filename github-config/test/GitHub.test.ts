/** How the live reader names the rulesets on a default branch, and how it reads GitHub's answers, without GitHub. */
import { describe, expect, it } from "@effect/vitest"
import { ConfigProvider, Effect, Exit, Layer } from "effect"
import { afterEach, vi } from "vitest"
import { BOARD_PERMISSION, GitHub, entryOf, GitHubError, rulesetNames } from "../src/GitHub.ts"

describe("rulesetNames", () => {
  const rulesets = [{ id: 1, name: "Basic_Rules" }, { id: 2, name: "Protect_main" }]

  it("names each ruleset once, in the order of its first rule", () => {
    const rules = [{ ruleset_id: 2 }, { ruleset_id: 1 }, { ruleset_id: 2 }, { ruleset_id: 1 }]
    expect(rulesetNames(rules, rulesets)).toEqual(["Protect_main", "Basic_Rules"])
  })

  it("is empty when no rule applies", () => {
    expect(rulesetNames([], rulesets)).toEqual([])
  })

  it("shows a ruleset the list does not name by its id", () => {
    expect(rulesetNames([{ ruleset_id: 9 }], rulesets)).toEqual(["#9"])
  })

  it("skips a rule without a ruleset id", () => {
    expect(rulesetNames([{}, { ruleset_id: "1" }, { ruleset_id: 1 }], rulesets)).toEqual(["Basic_Rules"])
  })
})

/** The live reader against a fake `fetch` that answers every request with `status` and `body`. */
const reader = (answer: (url: string) => Response) =>
  Effect.gen(function*() {
    vi.stubGlobal("fetch", (url: string) => Promise.resolve(answer(url)))
    return yield* GitHub
  }).pipe(
    Effect.provide(GitHub.layer("jan-ru").pipe(
      Layer.provide(ConfigProvider.layer(ConfigProvider.fromUnknown({ GITHUB_TOKEN: "test-token" })))
    ))
  )

const status = (code: number, body: unknown = {}) => () => new Response(JSON.stringify(body), { status: code })

describe("the live reader", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it.effect("reads a 404 as no such repository, file or ruleset", () =>
    Effect.gen(function*() {
      const github = yield* reader(status(404))
      expect(yield* github.settings("syncdb")).toBeUndefined()
      expect(yield* github.file("syncdb", "SECURITY.md")).toBeUndefined()
      expect(yield* github.ruleset("syncdb", "main")).toBeUndefined()
    }))

  it.effect("fails on any other refusal rather than reading it as absent", () =>
    Effect.gen(function*() {
      const github = yield* reader(status(403))
      expect(yield* Effect.exit(github.settings("syncdb"))).toEqual(
        Exit.fail(new GitHubError({ message: "GitHub refused syncdb's settings", status: 403 }))
      )
      expect(yield* Effect.exit(github.file("syncdb", "SECURITY.md"))).toEqual(
        Exit.fail(new GitHubError({ message: "GitHub refused syncdb/SECURITY.md", status: 403 }))
      )
    }))

  it.effect("reads a link's target from its blob, asking for the tree of HEAD", () =>
    Effect.gen(function*() {
      const asked: Array<string> = []
      const github = yield* reader((url) => {
        asked.push(url)
        return url.includes("/git/blobs/")
          ? new Response("AGENTS.md\n", { status: 200 })
          : new Response(JSON.stringify({ tree: [{ path: "CLAUDE.md", mode: "120000", type: "blob", sha: "abc123" }] }), { status: 200 })
      })
      expect(yield* github.entry("syncdb", "CLAUDE.md")).toEqual({ kind: "link", target: "AGENTS.md" })
      expect(asked[0]).toMatch(/\/repos\/jan-ru\/syncdb\/git\/trees\/HEAD$/)
      expect(asked[1]).toMatch(/\/git\/blobs\/abc123$/)
    }))

  it.effect("reads a 404 or 409 tree as missing, and fails on any other refusal", () =>
    Effect.gen(function*() {
      expect(yield* (yield* reader(status(404))).entry("syncdb", "CLAUDE.md")).toEqual({ kind: "missing" })
      expect(yield* (yield* reader(status(409))).entry("syncdb", "CLAUDE.md")).toEqual({ kind: "missing" })
      expect(yield* Effect.exit((yield* reader(status(500))).entry("syncdb", "CLAUDE.md"))).toEqual(
        Exit.fail(new GitHubError({ message: "GitHub refused syncdb's tree", status: 500 }))
      )
    }))

  it.effect("reads a 404 or 422 on private reporting as cannot say", () =>
    Effect.gen(function*() {
      expect(yield* (yield* reader(status(404))).privateReporting("syncdb")).toBeUndefined()
      expect(yield* (yield* reader(status(422))).privateReporting("syncdb")).toBeUndefined()
      // What GitHub does say is read as it is, and any other refusal fails.
      expect(yield* (yield* reader(status(200, { enabled: false }))).privateReporting("control-tower")).toBe(false)
      expect(yield* (yield* reader(status(200, { enabled: true }))).privateReporting("control-tower")).toBe(true)
      expect(yield* Effect.exit((yield* reader(status(500))).privateReporting("control-tower"))).toEqual(
        Exit.fail(new GitHubError({ message: "GitHub refused control-tower's private reporting flag", status: 500 }))
      )
    }))

  it.effect("reads a Dependabot secret as set (200) or not set (404), and fails on any other answer", () =>
    Effect.gen(function*() {
      // Only the secret's own URL answers; any other request is a server error.
      const at = (code: number) => (url: string) =>
        url.endsWith("/repos/jan-ru/cap-tools/dependabot/secrets/DEPENDABOT_DOCS_TOKEN")
          ? status(code, { name: "DEPENDABOT_DOCS_TOKEN" })()
          : status(500)()
      expect(yield* (yield* reader(at(200))).dependabotSecret("cap-tools", "DEPENDABOT_DOCS_TOKEN")).toBe(true)
      expect(yield* (yield* reader(at(404))).dependabotSecret("cap-tools", "DEPENDABOT_DOCS_TOKEN")).toBe(false)
      expect(yield* Effect.exit((yield* reader(at(403))).dependabotSecret("cap-tools", "DEPENDABOT_DOCS_TOKEN")))
        .toEqual(
          Exit.fail(
            new GitHubError({ message: "GitHub refused cap-tools's Dependabot secret DEPENDABOT_DOCS_TOKEN", status: 403 })
          )
        )
    }))
})

/** The live reader for the board, whose token is `BOARD_TOKEN`, against a fake `fetch` that is given each request's body. */
interface BoardRequest {
  readonly query: string
  readonly variables: { readonly cursor: string | null }
}
const boardReader = (answer: (body: BoardRequest) => Response) =>
  Effect.gen(function*() {
    vi.stubGlobal("fetch", (url: string, init: { readonly body: string }) => {
      expect(url).toBe("https://api.github.com/graphql")
      return Promise.resolve(answer(JSON.parse(init.body)))
    })
    return yield* GitHub
  }).pipe(
    Effect.provide(GitHub.layer("jan-ru", "BOARD_TOKEN").pipe(
      Layer.provide(ConfigProvider.layer(ConfigProvider.fromUnknown({ BOARD_TOKEN: "test-token" })))
    ))
  )

/** One page as GitHub answers it: `endCursor` is there on the last page too; only `hasNextPage` says whether to go on. */
const page = (nodes: ReadonlyArray<unknown>, cursor: string, more: boolean) => ({
  data: {
    user: {
      projectV2: {
        workflows: { nodes: [{ name: "Auto-add to project - finance-tools", enabled: true }, { name: "Auto-close issue", enabled: false }] },
        items: { pageInfo: { hasNextPage: more, endCursor: cursor }, nodes }
      }
    }
  }
})
const issueIn = (nameWithOwner: string) => ({ type: "ISSUE", content: { __typename: "Issue", repository: { nameWithOwner } } })
const pullRequestIn = (nameWithOwner: string) => ({
  type: "PULL_REQUEST",
  content: { __typename: "PullRequest", repository: { nameWithOwner } }
})
const draft = { type: "DRAFT_ISSUE", content: { __typename: "DraftIssue" } }
/** An item the token cannot see: GitHub gives its type and no content. */
const redacted = { type: "REDACTED", content: null }

describe("the live reader of the board", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it.effect("reads the workflows and follows the pages of items until there is no next one", () =>
    Effect.gen(function*() {
      const cursors: Array<string | null> = []
      const github = yield* boardReader((body) => {
        cursors.push(body.variables.cursor)
        return body.variables.cursor === null
          ? status(200, page([issueIn("jan-ru/finance-tools"), draft], "c1", true))()
          : body.variables.cursor === "c1"
          ? status(200, page([issueIn("jan-ru/syncdb"), pullRequestIn("jan-ru/cap-tools"), issueIn("other/thing")], "c2", false))()
          : status(500)()
      })
      expect(yield* github.board(4)).toEqual({
        workflows: [{ name: "Auto-add to project - finance-tools", enabled: true }, { name: "Auto-close issue", enabled: false }],
        items: ["finance-tools", undefined, "syncdb", "cap-tools", "other/thing"],
        hidden: 0
      })
      expect(cursors).toEqual([null, "c1"])
    }))

  it.effect("asks for the workflows' names and state and each item's type and, for an issue or a pull request, its repository", () =>
    Effect.gen(function*() {
      const queries: Array<string> = []
      const github = yield* boardReader((body) => {
        queries.push(body.query)
        return status(200, page([], "c", false))()
      })
      yield* github.board(4)
      const query = queries[0]!.replace(/\s+/g, " ")
      expect(query).toContain("workflows(first: 50) { nodes { name enabled } }")
      expect(query).toContain("nodes { type content {")
      expect(query).toContain("... on Issue { repository { nameWithOwner } }")
      expect(query).toContain("... on PullRequest { repository { nameWithOwner } }")
    }))

  it.effect("counts the items the token cannot see apart, over all the pages, and not as drafts", () =>
    Effect.gen(function*() {
      const github = yield* boardReader((body) =>
        body.variables.cursor === null
          ? status(200, page([redacted, issueIn("jan-ru/syncdb")], "c1", true))()
          : status(200, page([redacted, redacted, draft], "c2", false))()
      )
      const board = yield* github.board(4)
      expect(board.hidden).toBe(3)
      expect(board.items).toEqual(["syncdb", undefined])
    }))

  it.effect("fails with a one-line error when there is no such project: GitHub's NOT_FOUND, or a null project", () =>
    Effect.gen(function*() {
      const notFound = status(200, {
        data: { user: { projectV2: null } },
        errors: [{ type: "NOT_FOUND", message: "Could not resolve to a ProjectV2 with the number 999." }]
      })
      const error = yield* Effect.flip((yield* boardReader(notFound)).board(999))
      expect(error.message).toBe("jan-ru has no project 999 that BOARD_TOKEN can read (a fine-grained token cannot read a user's project: use a classic token with read:project)")
      const bare = yield* Effect.flip((yield* boardReader(status(200, { data: { user: { projectV2: null } } }))).board(999))
      expect(bare.message).toBe("jan-ru has no project 999 that BOARD_TOKEN can read (a fine-grained token cannot read a user's project: use a classic token with read:project)")
    }))

  it.effect("reads a 401 as a token that is invalid or expired", () =>
    Effect.gen(function*() {
      const error = yield* Effect.flip((yield* boardReader(status(401))).board(4))
      expect(error.message).toBe("BOARD_TOKEN was refused: it is invalid or expired")
      expect(error.status).toBe(401)
    }))

  it.effect("reads a 403 with no calls left as the rate limit, and any other 403 as a missing permission", () =>
    Effect.gen(function*() {
      const limited = () => new Response("{}", { status: 403, headers: { "x-ratelimit-remaining": "0" } })
      const error = yield* Effect.flip((yield* boardReader(limited)).board(4))
      expect(error.message).toBe("GitHub refused the board: the rate limit is used up; try again later")
      expect(error.status).toBe(403)
      const left = () => new Response("{}", { status: 403, headers: { "x-ratelimit-remaining": "12" } })
      const other = yield* Effect.flip((yield* boardReader(left)).board(4))
      expect(other.message).toBe(`GitHub refused the board: ${BOARD_PERMISSION}`)
      const plain = yield* Effect.flip((yield* boardReader(status(403))).board(4))
      expect(plain.message).toBe(`GitHub refused the board: ${BOARD_PERMISSION}`)
    }))

  it.effect("names the permission for a GraphQL scope error, by its type alone or by its message alone", () =>
    Effect.gen(function*() {
      const byType = status(200, { errors: [{ type: "INSUFFICIENT_SCOPES", message: "no" }] })
      const byMessage = status(200, { errors: [{ type: "FORBIDDEN", message: "Your token has not been granted the required scopes" }] })
      for (const answer of [byType, byMessage]) {
        const error = yield* Effect.flip((yield* boardReader(answer)).board(4))
        expect(error.message).toBe(`GitHub refused the board: ${BOARD_PERMISSION}`)
      }
    }))

  it.effect("fails with GraphQL's message on any other error, and on any other HTTP refusal", () =>
    Effect.gen(function*() {
      const graphql = yield* Effect.flip((yield* boardReader(status(200, { errors: [{ message: "Something broke" }] }))).board(4))
      expect(graphql.message).toBe("GitHub's answer for the board has an error: Something broke")
      const http = yield* Effect.flip((yield* boardReader(status(500))).board(4))
      expect(http.message).toBe("GitHub refused the board")
      expect(http.status).toBe(500)
    }))
})

describe("entryOf", () => {
  // Recorded from GET /repos/jan-ru/finance-tools/git/trees/HEAD on 2026-12-22, cut to three entries.
  const tree = {
    tree: [
      { path: "AGENTS.md", mode: "100644", type: "blob", sha: "f16eb95cda7c688e7e78c556038552daf8161d4f" },
      { path: "CLAUDE.md", mode: "120000", type: "blob", sha: "47dc3e3d863cfb5727b87d785d09abf9743c0a72" },
      { path: "docs", mode: "040000", type: "tree", sha: "0000000000000000000000000000000000000000" }
    ]
  }
  it("tells a link from a file by its mode, as the contents API cannot", () => {
    expect(entryOf(tree, "CLAUDE.md")).toEqual({ kind: "link", sha: "47dc3e3d863cfb5727b87d785d09abf9743c0a72" })
    expect(entryOf(tree, "AGENTS.md")).toEqual({ kind: "file" })
  })
  it("calls a directory other, and a path that is not there missing", () => {
    expect(entryOf(tree, "docs")).toEqual({ kind: "other" })
    expect(entryOf(tree, "GEMINI.md")).toEqual({ kind: "missing" })
    expect(entryOf({}, "CLAUDE.md")).toEqual({ kind: "missing" })
  })
})
