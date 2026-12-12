/** How the live reader names the rulesets on a default branch, and how it reads GitHub's answers, without GitHub. */
import { describe, expect, it } from "@effect/vitest"
import { ConfigProvider, Effect, Exit, Layer } from "effect"
import { afterEach, vi } from "vitest"
import { GitHub, GitHubError, rulesetNames } from "../src/GitHub.ts"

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
