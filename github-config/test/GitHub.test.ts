/** How the live reader names the rulesets on a default branch, and how it reads GitHub's answers, without GitHub. */
import { describe, expect, it } from "@effect/vitest"
import { ConfigProvider, Effect, Exit, Layer } from "effect"
import { afterEach, vi } from "vitest"
import { BOARD_PERMISSION, GitHub, GitHubError, rulesetNames } from "../src/GitHub.ts"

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
const boardReader = (answer: (body: { readonly variables: { readonly cursor: string | null } }) => Response) =>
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

/** GitHub gives an `endCursor` on the last page too; only `hasNextPage` says whether to go on. */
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
const issueIn = (nameWithOwner: string) => ({ content: { __typename: "Issue", repository: { nameWithOwner } } })
const draft = { content: { __typename: "DraftIssue" } }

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
          ? status(200, page([issueIn("jan-ru/syncdb"), issueIn("other/thing")], "c2", false))()
          : status(500)()
      })
      expect(yield* github.board(4)).toEqual({
        workflows: [{ name: "Auto-add to project - finance-tools", enabled: true }, { name: "Auto-close issue", enabled: false }],
        items: ["finance-tools", undefined, "syncdb", "other/thing"]
      })
      expect(cursors).toEqual([null, "c1"])
    }))

  it.effect("reads a project that is not there as undefined", () =>
    Effect.gen(function*() {
      const github = yield* boardReader(status(200, { data: { user: { projectV2: null } } }))
      expect(yield* github.board(99)).toBeUndefined()
    }))

  it.effect("names the permission when GitHub answers 401 or 403, or a GraphQL scope error", () =>
    Effect.gen(function*() {
      for (const code of [401, 403]) {
        const error = yield* Effect.flip((yield* boardReader(status(code))).board(4))
        expect(error.message).toBe(`GitHub refused the board: ${BOARD_PERMISSION}`)
        expect(error.status).toBe(code)
      }
      const scope = status(200, { errors: [{ type: "INSUFFICIENT_SCOPES", message: "Your token has not been granted the required scopes" }] })
      const error = yield* Effect.flip((yield* boardReader(scope)).board(4))
      expect(error.message).toBe(`GitHub refused the board: ${BOARD_PERMISSION}`)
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
