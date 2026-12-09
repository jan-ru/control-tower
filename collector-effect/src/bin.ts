#!/usr/bin/env node
/**
 * The Effect collector: `node collector-effect/src/bin.ts [HISTORY]`, as `python3 scripts/collect.py [HISTORY]`.
 * Reads the repository's sources.toml, writes HISTORY (default history/); needs GH_TOKEN or gh signed in.
 */
import { NodeRuntime, NodeServices } from "@effect/platform-node"
import { Effect, Layer } from "effect"
import { resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { GitHubLive, OsvLive, SchemaCheckLive } from "./Live.ts"
import { main } from "./Main.ts"

const root = fileURLToPath(new URL("../..", import.meta.url))
const history = resolve(process.argv[2] ?? `${root}/history`)
const live = Layer.mergeAll(GitHubLive, OsvLive, SchemaCheckLive).pipe(Layer.provideMerge(NodeServices.layer))

main({ root, history, env: process.env }).pipe(
  Effect.tap((code) => Effect.sync(() => (process.exitCode = code))),
  Effect.provide(live),
  NodeRuntime.runMain
)
