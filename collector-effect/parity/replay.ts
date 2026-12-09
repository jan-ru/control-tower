#!/usr/bin/env node
/**
 * The Effect collector answering from recorded fixtures instead of GitHub and OSV, for the parity checks:
 *
 *     node collector-effect/parity/replay.ts HISTORY --root ROOT --now 2026-11-20T12:00:00Z --fixtures FIXTURES
 *
 * FIXTURES is what `parity.py record` (or a scenario) saved: index.json, mapping each GitHub endpoint to a status
 * and an answer file, each purl to the advisory ids OSV listed, and each advisory id to its record. The schema check
 * is the real one (`CHECK`), as on the Python side. Only the services differ from `src/bin.ts`.
 */
import { NodeRuntime, NodeServices } from "@effect/platform-node"
import { Effect, FileSystem, Layer } from "effect"
import { resolve } from "node:path"
import { parseArgs } from "node:util"
import { SchemaCheckLive } from "../src/Live.ts"
import { main } from "../src/Main.ts"
import * as PyJson from "../src/PyJson.ts"
import { GitHub, GitHubError, Osv, OsvError } from "../src/Services.ts"

interface Index {
  readonly github: Readonly<Record<string, { readonly status: number; readonly file: string }>>
  readonly osv: {
    readonly ids: Readonly<Record<string, ReadonlyArray<string>>>
    readonly vulns: Readonly<Record<string, string>>
  }
}

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: { root: { type: "string" }, now: { type: "string" }, fixtures: { type: "string" } }
})
const fixtures = resolve(values.fixtures!)

const loadIndex = Effect.gen(function*() {
  const fs = yield* FileSystem.FileSystem
  const index = JSON.parse(yield* fs.readFileString(`${fixtures}/index.json`)) as Index
  const answer = (file: string) => fs.readFile(`${fixtures}/${file}`).pipe(Effect.orDie)
  return { index, answer }
})

const RecordedGitHub = Layer.effect(
  GitHub,
  Effect.gen(function*() {
    const { index, answer } = yield* loadIndex
    return {
      get: (endpoint) =>
        Effect.gen(function*() {
          const found = index.github[endpoint]
          if (found === undefined) return yield* GitHubError.of(endpoint, "no recorded response")
          const content = yield* answer(found.file)
          if (found.status !== 200) {
            return yield* GitHubError.of(endpoint, `${new TextDecoder().decode(content)} (HTTP ${found.status})`)
          }
          return content
        })
    }
  })
)

interface Query {
  readonly package: { readonly purl: string }
}

const RecordedOsv = Layer.effect(
  Osv,
  Effect.gen(function*() {
    const { index, answer } = yield* loadIndex
    return {
      querybatch: (body) =>
        Effect.sync(() => ({
          results: (body as { readonly queries: ReadonlyArray<Query> }).queries.map((q) => {
            const ids = index.osv.ids[q.package.purl] ?? []
            return ids.length > 0 ? { vulns: ids.map((id) => ({ id })) } : {}
          })
        })),
      vuln: (id) => {
        const file = index.osv.vulns[id]
        return file === undefined
          ? Effect.fail(new OsvError({ message: `no recorded advisory ${id}` }))
          : answer(file).pipe(Effect.map(PyJson.loads))
      }
    }
  })
)

const services = Layer.mergeAll(RecordedGitHub, RecordedOsv, SchemaCheckLive).pipe(Layer.provideMerge(NodeServices.layer))

main({
  root: resolve(values.root!),
  history: resolve(positionals[0]!),
  ...(values.now ? { now: Date.parse(values.now) } : {}),
  env: { ...process.env, GITHUB_STEP_SUMMARY: undefined }
}).pipe(
  Effect.tap((code) => Effect.sync(() => (process.exitCode = code))),
  Effect.provide(services),
  NodeRuntime.runMain
)
