/**
 * What the collector reads from outside, as services: GitHub, OSV and the schema check. `Live.ts` provides the real
 * ones; the parity harness (`parity/replay.ts`) provides recorded answers; tests provide fakes.
 */
import { Context, Data, type Effect } from "effect"
import type { PyValue } from "./PyJson.ts"

/**
 * A GitHub call that failed, worded as `collect.py`'s `GhError`: `gh api <endpoint> failed (1): <detail>`.
 * `detail` carries `(HTTP <status>)` when GitHub answered, which is how a 404 is told apart.
 */
export class GitHubError extends Data.TaggedError("GitHubError")<{
  readonly endpoint: string
  readonly detail: string
  readonly message: string
}> {
  static of(endpoint: string, detail: string): GitHubError {
    return new GitHubError({ endpoint, detail, message: `gh api ${endpoint} failed (1): ${detail.trim() || "no message"}` })
  }
  get notFound(): boolean {
    return this.detail.includes("HTTP 404")
  }
}

/** An OSV call that failed. */
export class OsvError extends Data.TaggedError("OsvError")<{ readonly message: string }> {}

/** Data that is not what the code expects, with the message Python would give (`'ahead_by'`, `not JSON: ...`). */
export class DataError extends Data.TaggedError("DataError")<{ readonly message: string }> {}

/** The schema check could not run at all: `collect.py` crashes then, and so does this collector. */
export class SchemaCheckError extends Data.TaggedError("SchemaCheckError")<{ readonly message: string }> {}

export interface GitHubApi {
  /** `gh api <endpoint>`: the body. `download` asks for the raw asset (`Accept: application/octet-stream`). */
  readonly get: (endpoint: string, options?: { readonly download?: boolean }) => Effect.Effect<Uint8Array, GitHubError>
}
export class GitHub extends Context.Service<GitHub, GitHubApi>()("collector-effect/GitHub") {}

export interface OsvApi {
  /** `POST /v1/querybatch`. Only the purls are sent. */
  readonly querybatch: (body: unknown) => Effect.Effect<unknown, OsvError>
  /** `GET /v1/vulns/<id>`. */
  readonly vuln: (id: string) => Effect.Effect<unknown, OsvError>
}
export class Osv extends Context.Service<Osv, OsvApi>()("collector-effect/Osv") {}

export interface SchemaCheckApi {
  /** Per file: `undefined` when it passes `schema/metrics.v1.schema.json`, else its errors. One check for all. */
  readonly check: (datas: ReadonlyArray<PyValue>) => Effect.Effect<ReadonlyArray<string | undefined>, SchemaCheckError>
}
export class SchemaCheck extends Context.Service<SchemaCheck, SchemaCheckApi>()("collector-effect/SchemaCheck") {}
