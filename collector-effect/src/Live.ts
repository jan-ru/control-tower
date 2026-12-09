/**
 * The real GitHub, OSV and schema check, as layers.
 *
 * GitHub and OSV are called over HTTPS through one undici dispatcher, which keeps connections alive and pools them
 * per host (`collect.py` keeps one connection per thread). Behind `HTTPS_PROXY`, the dispatcher tunnels through it.
 * A download follows GitHub's redirect without the token, as `collect.py` does. The schema check runs the same
 * `check-jsonschema` as `collect.py` (`CHECK`), once for every file, so both collectors judge a file alike.
 */
import { NodeHttpClient } from "@effect/platform-node"
import * as Undici from "@effect/platform-node/Undici"
import { Config, Effect, FileSystem, Layer, Option, Redacted, Schedule, Stream } from "effect"
import { HttpClient, type HttpClientError, HttpClientRequest } from "effect/http"
import { ChildProcess, ChildProcessSpawner } from "effect/process"
import * as PyJson from "./PyJson.ts"
import { quote } from "./Py.ts"
import { GitHub, GitHubError, Osv, OsvError, SchemaCheck, SchemaCheckError } from "./Services.ts"

const API = "https://api.github.com"
const OSV_API = "https://api.osv.dev"

/** The dispatcher: through `HTTPS_PROXY` when it is set, else directly, keeping connections alive either way. */
export const dispatcher = Layer.effect(
  NodeHttpClient.Dispatcher,
  Effect.acquireRelease(
    Effect.sync((): Undici.Dispatcher =>
      process.env["HTTPS_PROXY"] || process.env["https_proxy"] // env-read: the proxy is the platform's, not ours
        ? new Undici.EnvHttpProxyAgent()
        : new Undici.Agent({ connections: 32 })
    ),
    (d) => Effect.promise(() => d.destroy())
  )
)

const http = NodeHttpClient.layerUndiciNoDispatcher.pipe(Layer.provide(dispatcher))

/** `GH_TOKEN`, else `GITHUB_TOKEN`, else what `gh auth token` prints. */
const token = Effect.gen(function*() {
  const fromEnv = yield* Config.option(Config.Redacted("GH_TOKEN").pipe(Config.orElse(() => Config.Redacted("GITHUB_TOKEN"))))
  if (Option.isSome(fromEnv)) return Option.some(fromEnv.value)
  const spawner = yield* ChildProcessSpawner.ChildProcessSpawner
  const printed = yield* spawner.string(ChildProcess.make("gh", ["auth", "token"])).pipe(Effect.option)
  return Option.flatMap(printed, (s) => (s.trim() ? Option.some(Redacted.make(s.trim())) : Option.none()))
})

/**
 * An HTTP client error without its URL: a download's URL is a signed storage link, which does not belong in a log.
 */
const describe = (error: HttpClientError.HttpClientError): string => {
  const reason = error.reason
  const cause = "cause" in reason && reason.cause instanceof Error ? reason.cause.message : undefined
  return [reason._tag, reason.description ?? cause].filter(Boolean).join(": ")
}

/** What GitHub says when it refuses: the JSON body's `message`, else the body as text. */
const refusal = (body: Uint8Array): string => {
  try {
    const parsed = PyJson.loads(body)
    const m = typeof parsed === "object" && parsed !== null ? (parsed as Record<string, unknown>)["message"] : undefined
    return typeof m === "string" ? m : ""
  } catch {
    return new TextDecoder().decode(body).trim()
  }
}

// A kept-alive connection the server closed meanwhile is opened again, once.
const onceOnReset = Schedule.recurs(1)

export const GitHubLive = Layer.effect(
  GitHub,
  Effect.gen(function*() {
    const client = yield* HttpClient.HttpClient
    const auth = yield* token
    const failed = (endpoint: string, error: HttpClientError.HttpClientError) => GitHubError.of(endpoint, describe(error))
    return {
      get: (endpoint, options) =>
        Effect.gen(function*() {
          const accept = options?.download ? "application/octet-stream" : "application/vnd.github+json"
          const request = HttpClientRequest.get(`${API}/${endpoint}`, {
            headers: {
              Accept: accept,
              "X-GitHub-Api-Version": "2022-11-28",
              "User-Agent": "control-tower-collect",
              ...(Option.isSome(auth) ? { Authorization: `token ${Redacted.value(auth.value)}` } : {})
            }
          })
          const response = yield* client.execute(request).pipe(
            Effect.retry({ schedule: onceOnReset, while: (e) => e.reason._tag === "TransportError" })
          )
          const location = response.headers["location"]
          if ([301, 302, 303, 307, 308].includes(response.status) && location) {
            // A download redirects to storage, which must not see the token.
            const target = new URL(location, API).toString()
            const redirected = yield* client.execute(HttpClientRequest.get(target, { headers: { Accept: accept } }))
            return new Uint8Array(yield* redirected.arrayBuffer)
          }
          const body = new Uint8Array(yield* response.arrayBuffer)
          if (response.status >= 200 && response.status < 300) return body
          return yield* GitHubError.of(endpoint, `gh: ${refusal(body)} (HTTP ${response.status})`)
        }).pipe(Effect.mapError((e) => (e instanceof GitHubError ? e : failed(endpoint, e))))
    }
  })
).pipe(Layer.provide(http))

export const OsvLive = Layer.effect(
  Osv,
  Effect.gen(function*() {
    const client = yield* HttpClient.HttpClient
    const call = (request: HttpClientRequest.HttpClientRequest) =>
      client.execute(request).pipe(
        Effect.flatMap((response) =>
          response.arrayBuffer.pipe(Effect.flatMap((body) =>
            response.status >= 200 && response.status < 300
              ? Effect.try({ try: () => PyJson.loads(new Uint8Array(body)), catch: (e) => new OsvError({ message: String(e) }) })
              : Effect.fail(new OsvError({ message: `HTTP Error ${response.status}` }))
          ))
        ),
        Effect.mapError((e) => (e instanceof OsvError ? e : new OsvError({ message: describe(e) })))
      )
    const headers = { "Content-Type": "application/json", Accept: "application/json" }
    return {
      querybatch: (body) =>
        call(HttpClientRequest.post(`${OSV_API}/v1/querybatch`, { headers }).pipe(
          HttpClientRequest.bodyText(PyJson.dumps(body as PyJson.Out), "application/json")
        )),
      vuln: (id) => call(HttpClientRequest.get(`${OSV_API}/v1/vulns/${quote(id, "")}`, { headers }))
    }
  })
).pipe(Layer.provide(http))

const SCHEMA = new URL("../../schema/metrics.v1.schema.json", import.meta.url).pathname

/** `CHECK` split as `shlex.split` would for the values in use (`uvx check-jsonschema@0.40.0`, `pipx run ...`). */
const command = (check: string) => check.trim().split(/\s+/)

export const SchemaCheckLive = Layer.effect(
  SchemaCheck,
  Effect.gen(function*() {
    const spawner = yield* ChildProcessSpawner.ChildProcessSpawner
    const fs = yield* FileSystem.FileSystem
    const check = yield* Config.String("CHECK").pipe(Config.withDefault("uvx check-jsonschema@0.40.0"))
    return {
      check: (datas) =>
        datas.length === 0 ? Effect.succeed([]) : Effect.scoped(Effect.gen(function*() {
          const tmp = yield* fs.makeTempDirectoryScoped()
          const files: Array<string> = []
          for (const [i, data] of datas.entries()) {
            const path = `${tmp}/${i}.json`
            yield* fs.writeFileString(path, PyJson.dumps(data))
            files.push(path)
          }
          const [program, ...args] = command(check)
          const handle = yield* spawner.spawn(ChildProcess.make(program!, [...args, "--schemafile", SCHEMA, ...files]))
          const [stdout, stderr, code] = yield* Effect.all(
            [Stream.mkString(Stream.decodeText(handle.stdout)), Stream.mkString(Stream.decodeText(handle.stderr)), handle.exitCode],
            { concurrency: "unbounded" }
          )
          if (code === 0) return datas.map(() => undefined)
          const output = (stdout + stderr).trim()
          const found: Array<Array<string>> = datas.map(() => [])
          for (const line of output.split(/\r?\n/)) {
            files.forEach((name, i) => {
              if (line.trim().startsWith(name + "::")) found[i]!.push(line.trim().replaceAll(name, `<file ${i}>`))
            })
          }
          // The check itself failed: then no file can count as valid.
          if (found.every((lines) => lines.length === 0)) return datas.map(() => output || `check-jsonschema exited ${code}`)
          return found.map((lines) => (lines.length > 0 ? lines.join("\n") : undefined))
        })).pipe(Effect.mapError((e) => new SchemaCheckError({ message: e.message })))
    }
  })
)
