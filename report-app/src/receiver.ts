// The receiver of the daily reports, the system's one public address: it stores a repository's report when GitHub's
// signed token proves which repository and run sent it. What anyone sends is in no answer and in no log line.
import type { Database } from "./database.ts"
import { type Claims, verify } from "./jwt.ts"
import { type Keys, KeysUnavailable } from "./keys.ts"
import type { Listed } from "./list.ts"
import type { Report } from "./report.ts"
import { keep } from "./store.ts"

/** The largest report in bytes. scripts/repository_report.py holds the same number (ADR-0052). */
export const LARGEST = 200_000
export const AUDIENCE = "https://intake.jrmuller.nl"
/** Who signs the tokens: GitHub Actions. */
export const ISSUER = "https://token.actions.githubusercontent.com"
const WORKFLOW = "jan-ru/control-tower/.github/workflows/repository-report.yml"
const EVENTS: ReadonlyArray<unknown> = ["schedule", "workflow_dispatch"]
/** Whether the report of a repository of this visibility says `private`. */
const PRIVATE = new Map<unknown, boolean>([["public", false], ["private", true], ["internal", true]])

const STATUS = {
  "stored": 200,
  "json": 400,
  "token": 401,
  "not-listed": 403,
  "branch": 403,
  "event": 403,
  "workflow": 403,
  "not-found": 404,
  "method": 405,
  "older-run": 409,
  "too-large": 413,
  "content-type": 415,
  "schema": 422,
  "mismatch": 422,
  "error": 500,
  "keys": 503
} as const

/** The one word an answer holds. */
type Word = keyof typeof STATUS

export interface Receiver {
  readonly db: Database
  readonly keys: Keys
  readonly listed: ReadonlyArray<Listed>
  readonly validate: (document: unknown) => boolean
  /** The time in milliseconds. */
  readonly now: () => number
  readonly log: (line: string) => void
}

/** What the request says of itself, before its token and its body are read. */
const unfit = ({ url, method, headers }: Request): Word | undefined => {
  if (new URL(url).pathname !== "/report") return "not-found"
  if (method !== "PUT") return "method"
  const type = headers.get("content-type") ?? ""
  if (!/^application\/json(\s*;\s*charset=[\w."-]+)?$/i.test(type)) return "content-type"
  const length = headers.get("content-length")
  if (length !== null && !(/^\d+$/.test(length) && Number(length) <= LARGEST)) return "too-large"
  return undefined
}

const authenticated = async (headers: Headers, { keys, now }: Receiver): Promise<Claims | Word> => {
  const token = /^Bearer (\S+)$/.exec(headers.get("authorization") ?? "")?.[1]
  if (token === undefined) return "token"
  return await verify(token, { issuer: ISSUER, audience: AUDIENCE, keys, now: now() }) ?? "token"
}

/** The listed repository of the token's run, when that run may report. Claims are texts. */
const allowed = (claims: Claims, listed: ReadonlyArray<Listed>): Listed | Word => {
  const repository = listed.find(({ id }) => claims["repository_id"] === String(id))
  if (repository === undefined) return "not-listed"
  if (claims["ref"] !== `refs/heads/${repository.defaultBranch}`) return "branch"
  if (!EVENTS.includes(claims["event_name"])) return "event"
  const workflow = claims["job_workflow_ref"]
  if (typeof workflow !== "string" || !workflow.startsWith(`${WORKFLOW}@`)) return "workflow"
  return repository
}

/** The body's bytes, read no further than the limit, whatever the request says of its length. */
const received = async ({ body }: Request): Promise<Uint8Array | Word> => {
  const chunks: Uint8Array<ArrayBuffer>[] = []
  let length = 0
  const reader = (body as ReadableStream<Uint8Array<ArrayBuffer>> | null)?.getReader()
  while (reader !== undefined) {
    const { done, value } = await reader.read()
    if (done) break
    length += value.byteLength
    if (length > LARGEST) {
      void reader.cancel().catch(() => {}) // the refusal depends neither on its end nor on its success
      return "too-large"
    }
    chunks.push(value)
  }
  return new Uint8Array(await new Blob(chunks).arrayBuffer())
}

/** The body as text and as the document it holds. Throws when it is not UTF-8 or not JSON. */
const parsed = (bytes: Uint8Array): { text: string; document: unknown } => {
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes)
  return { text, document: JSON.parse(text) }
}

/** Whether the report is about the repository, branch and run of the token. A run url, when given, is that run's. */
const about = ({ repository, run }: Report, claims: Claims, { defaultBranch }: Listed): boolean =>
  repository.name === claims["repository"] &&
  String(repository.id) === claims["repository_id"] &&
  repository.private === PRIVATE.get(claims["repository_visibility"]) &&
  repository.default_branch === defaultBranch &&
  String(run.id) === claims["run_id"] &&
  String(run.attempt) === claims["run_attempt"] &&
  (run.url === undefined || run.url === `https://github.com/${claims["repository"]}/actions/runs/${claims["run_id"]}`)

const answer = (word: Word): Response => new Response(`${word}\n`, {
  status: STATUS[word],
  headers: {
    "content-type": "text/plain; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    ...(word === "method" ? { allow: "PUT" } : {})
  }
})

/** The checks in their order, the cheapest first: the first that fails is the answer. */
export const receive = async (request: Request, receiver: Receiver): Promise<Response> => {
  const { db, listed, validate, now, log } = receiver
  const outcome = async (): Promise<Word> => {
    const refusal = unfit(request)
    if (refusal !== undefined) return refusal
    const claims = await authenticated(request.headers, receiver)
    if (typeof claims === "string") return claims
    const repository = allowed(claims, listed)
    if (typeof repository === "string") return repository
    const bytes = await received(request)
    if (typeof bytes === "string") return bytes
    let body: ReturnType<typeof parsed>
    try {
      body = parsed(bytes)
    } catch {
      return "json"
    }
    if (!validate(body.document)) return "schema"
    const report = body.document as Report
    if (!about(report, claims, repository)) return "mismatch"
    return keep(db, {
      repositoryId: repository.id,
      runId: report.run.id,
      runAttempt: report.run.attempt,
      receivedAt: now(),
      report: body.text
    }, listed.map(({ id }) => id))
  }
  let word: Word
  try {
    word = await outcome()
  } catch (error) {
    word = error instanceof KeysUnavailable ? "keys" : "error" // never its text: it may hold a value of the request
  }
  log(JSON.stringify({ at: new Date(now()).toISOString(), status: STATUS[word], word }))
  return answer(word)
}
