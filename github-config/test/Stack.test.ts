/**
 * What `alchemy.run.ts` declares, without Alchemy or GitHub: the stack's program runs with
 * `alchemy` and `@alchemy.run/github` replaced by fakes that record each resource declared.
 */
import { describe, expect, it } from "@effect/vitest"
import { Effect } from "effect"
import { vi } from "vitest"
import { archived, managed, OWNER } from "../src/Repos.ts"
import { alchemyProps } from "../src/Rulesets.ts"

interface Declared {
  readonly id: string
  readonly props: Readonly<Record<string, unknown>>
}

const declared = vi.hoisted(() => ({
  repositories: [] as Array<Declared>,
  rulesets: [] as Array<Declared>
}))

// `Alchemy.Stack` hands back its program, unrun; the providers and the state store are never built.
vi.mock("alchemy", () => ({
  Stack: (_name: string, _options: unknown, program: unknown) => program,
  localState: () => undefined
}))

vi.mock("@alchemy.run/github", async () => {
  const { Effect } = await import("effect")
  return {
    providers: () => undefined,
    Repository: (id: string, props: Readonly<Record<string, unknown>>) =>
      Effect.sync(() => {
        declared.repositories.push({ id, props })
        return { fullName: `${String(props["owner"])}/${String(props["name"])}` }
      }),
    Ruleset: (id: string, props: Readonly<Record<string, unknown>>) =>
      Effect.sync(() => {
        declared.rulesets.push({ id, props })
        return { name: props["name"] }
      })
  }
})

/** Run the stack's program and return what it declared. */
const declare = Effect.gen(function*() {
  declared.repositories.length = 0
  declared.rulesets.length = 0
  const stack = (yield* Effect.promise(() => import("../alchemy.run.ts"))).default
  const output = yield* (stack as unknown as Effect.Effect<{ repositories: Array<string>; rulesets: Array<string> }>)
  return { ...declared, output }
})

describe("the stack", () => {
  it.effect("declares one repository and one ruleset per managed repository", () =>
    Effect.gen(function*() {
      const { output, repositories, rulesets } = yield* declare
      expect(repositories.map((r) => r.id)).toEqual(managed.map((m) => m.name))
      expect(repositories.map((r) => [r.props["owner"], r.props["name"]])).toEqual(
        managed.map((m) => [OWNER, m.name])
      )
      expect(rulesets).toEqual(managed.map((m) => ({ id: `${m.name}-ruleset`, props: alchemyProps(m) })))
      expect(output).toEqual({
        repositories: managed.map((m) => `${OWNER}/${m.name}`),
        rulesets: managed.map(() => "main")
      })
    }))

  it.effect("offers only the squash merge button on every repository", () =>
    Effect.gen(function*() {
      const { repositories } = yield* declare
      expect(repositories).toHaveLength(managed.length)
      for (const { props } of repositories) {
        expect([props["allowSquashMerge"], props["allowMergeCommit"], props["allowRebaseMerge"]]).toEqual([
          true,
          false,
          false
        ])
      }
    }))

  it.effect("never declares an archived repository", () =>
    Effect.gen(function*() {
      const { repositories, rulesets } = yield* declare
      expect(archived.length).toBeGreaterThan(0)
      const named = [...repositories.map((r) => r.props["name"]), ...rulesets.map((r) => r.props["repository"])]
      for (const name of archived) expect(named).not.toContain(name)
    }))
})
