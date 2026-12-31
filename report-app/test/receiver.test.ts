import { readFileSync } from "node:fs"
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest"

import type { Database } from "../src/database.ts"
import { LISTED } from "../src/generated/listed.ts"
import validate from "../src/generated/validate.js"
import { KeysUnavailable } from "../src/keys.ts"
import { AUDIENCE, ISSUER, LARGEST, type Receiver, receive } from "../src/receiver.ts"
import type { Report } from "../src/report.ts"
import { signer } from "./signer.ts"
import { sqlite } from "./sqlite.ts"

const NOW = Date.UTC(2027, 0, 1, 5, 17)
const URL_OF_REPORT = "https://intake.example.com/report"
const REPOSITORY = "jan-ru/example"
const WORKFLOW = "jan-ru/control-tower/.github/workflows/repository-report.yml"
const LIST = [
  { repo: REPOSITORY, id: 1, defaultBranch: "trunk" },
  { repo: "jan-ru/other", id: 2, defaultBranch: "main" }
]

const EXAMPLE = JSON.parse(
  readFileSync(new URL("../../examples/report/valid/full.json", import.meta.url), "utf8")) as Report

type Issuer = Awaited<ReturnType<typeof signer>>
let issuer: Issuer
let key: CryptoKey

beforeAll(async () => {
  issuer = await signer()
  key = await crypto.subtle.importKey(
    "jwk", issuer.jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"])
})

const claims = (changes: object = {}) => ({
  iss: ISSUER,
  aud: AUDIENCE,
  exp: NOW / 1000 + 300,
  repository: REPOSITORY,
  repository_id: "1",
  repository_visibility: "public",
  ref: "refs/heads/trunk",
  event_name: "schedule",
  job_workflow_ref: `${WORKFLOW}@refs/heads/main`,
  run_id: "100",
  run_attempt: "2",
  ...changes
})

const OWN = { name: REPOSITORY, id: 1, private: false, default_branch: "trunk" }

const runUrl = (name: string, id: number): string => `https://github.com/${name}/actions/runs/${id}`

/** A report of the token's run, unless changed; its url follows its name and run id. */
const report = (repository: object = {}, run: object = {}): Report => {
  const about = { ...EXAMPLE.repository, ...OWN, ...repository }
  const made = { ...EXAMPLE.run, id: 100, attempt: 2, ...run }
  return { ...EXAMPLE, repository: about, run: { ...made, url: runUrl(about.name, made.id), ...run } }
}

/** The body of a report without a run url, so that nothing but the field in question can tell it apart. */
const bare = (repository: object = {}, run: object = {}): string => {
  const whole = report(repository, run)
  const { url: _, ...rest } = whole.run
  return JSON.stringify({ ...whole, run: rest })
}

/** A database that must not be used. */
const untouchable: Database = {
  prepare: () => { throw new Error("prepare") },
  batch: () => { throw new Error("batch") }
}

interface Sent {
  readonly url?: string
  readonly method?: string
  /** Headers to add or, with `undefined`, to take away. */
  readonly headers?: Readonly<Record<string, string | undefined>>
  readonly claims?: object
  readonly body?: string | Uint8Array<ArrayBuffer> | ReadableStream<Uint8Array> | null
}

const request = async ({ url = URL_OF_REPORT, method = "PUT", headers = {}, ...sent }: Sent): Promise<Request> => {
  const all = {
    "content-type": "application/json",
    authorization: `Bearer ${await issuer.sign(claims(sent.claims))}`,
    ...headers
  }
  const body = sent.body === undefined ? JSON.stringify(report()) : sent.body
  return new Request(url, {
    method,
    headers: Object.entries(all).filter((each): each is [string, string] => each[1] !== undefined),
    ...(method === "GET" ? {} : { body, duplex: "half" })
  } as RequestInit)
}

interface Outcome {
  readonly status: number
  readonly word: string
  readonly headers: Headers
  readonly lines: string[]
}

/** Sends a request to a receiver that, unless told otherwise, has no database to touch. */
const send = async (sent: Sent = {}, changes: Partial<Receiver> = {}): Promise<Outcome> => {
  const lines: string[] = []
  const response = await receive(await request(sent), {
    db: untouchable,
    keys: { find: async (kid) => kid === issuer.jwk.kid ? key : undefined },
    listed: LIST,
    validate,
    now: () => NOW,
    log: (line) => { lines.push(line) },
    ...changes
  })
  const text = await response.text()
  expect(text).toMatch(/^[a-z-]+\n$/)
  return { status: response.status, word: text.trimEnd(), headers: response.headers, lines }
}

const answered = async (sent: Sent, changes: Partial<Receiver> = {}) => {
  const { status, word } = await send(sent, changes)
  return [status, word]
}

const stored = async (db: Database) => {
  const { results } = await db.prepare("SELECT * FROM reports").all<object>()
  return results.map((row) => ({ ...row }))
}

/** A valid report of exactly `bytes` bytes. */
const sized = (bytes: number): string => {
  const text = JSON.stringify(report())
  return text + " ".repeat(bytes - new TextEncoder().encode(text).length)
}

const chunked = (text: string): ReadableStream<Uint8Array> => {
  const bytes = new TextEncoder().encode(text)
  return new ReadableStream({
    start(controller) {
      for (let at = 0; at < bytes.length; at += 65_536) controller.enqueue(bytes.slice(at, at + 65_536))
      controller.close()
    }
  })
}

describe("the receiver", () => {
  it("stores a report and says so, in plain text that is not kept or sniffed", async () => {
    const db = sqlite()
    const { status, word, headers } = await send({}, { db })
    expect([status, word]).toEqual([200, "stored"])
    expect(Object.fromEntries(headers)).toEqual({
      "content-type": "text/plain; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff"
    })
    expect(await stored(db)).toEqual(
      [{ repository_id: 1, run_id: 100, run_attempt: 2, received_at: NOW, report: JSON.stringify(report()) }])
  })

  it("stores the text that was checked, as it was sent", async () => {
    const db = sqlite()
    const text = JSON.stringify(report(), null, 3)
    expect(await answered({ body: text }, { db })).toEqual([200, "stored"])
    expect(await stored(db)).toMatchObject([{ report: text }])
  })

  it("answers not-found for another path, before any other check", async () => {
    for (const path of ["/", "/report/", "/reports", "/Report"]) {
      const sent = { url: `https://intake.example.com${path}`, method: "GET" }
      expect(await answered(sent)).toEqual([404, "not-found"])
    }
  })

  it("answers method for another method than PUT, and names PUT", async () => {
    for (const method of ["GET", "POST", "DELETE", "PATCH"]) {
      const { status, word, headers } = await send({ method, headers: { "content-type": "text/plain" } })
      expect([status, word, headers.get("allow")]).toEqual([405, "method", "PUT"])
    }
  })

  it("takes application/json with or without a charset, and no other content type", async () => {
    for (const type of ["application/json; charset=utf-8", "Application/JSON;charset=\"UTF-8\""]) {
      const sent = { headers: { "content-type": type } }
      expect(await answered(sent, { db: sqlite() })).toEqual([200, "stored"])
    }
    const others = ["text/plain", "application/jsonp", "application/json; boundary=1", "a/application/json"]
    for (const type of [undefined, ...others]) {
      const sent = { headers: { "content-type": type }, body: new TextEncoder().encode("{}") }
      expect(await answered(sent)).toEqual([415, "content-type"])
    }
  })

  it("refuses a Content-Length over the limit, or one that is no number, before the token", async () => {
    for (const length of [String(LARGEST + 1), "many", "-1", "1e3"]) {
      const sent = { headers: { "content-length": length, authorization: undefined } }
      expect(await answered(sent)).toEqual([413, "too-large"])
    }
    const sent = { headers: { "content-length": String(LARGEST), authorization: undefined } }
    expect(await answered(sent)).toEqual([401, "token"])
  })

  it("refuses a request without a token, without asking for a key", async () => {
    const find = vi.fn(async () => key)
    const token = await issuer.sign(claims())
    for (const authorization of [undefined, "", "Bearer", token, `Basic ${token}`, `Bearer ${token} more`]) {
      expect(await answered({ headers: { authorization } }, { keys: { find } })).toEqual([401, "token"])
    }
    expect(find).not.toHaveBeenCalled()
  })

  it("refuses a token that does not hold", async () => {
    for (const changes of [{ aud: "https://example.com" }, { iss: "https://example.com" }, { exp: NOW / 1000 }]) {
      expect(await answered({ claims: changes })).toEqual([401, "token"])
    }
    const forged = await (await signer()).sign(claims())
    expect(await answered({ headers: { authorization: `Bearer ${forged}` } })).toEqual([401, "token"])
  })

  it("answers keys, not token, when the keys cannot be had", async () => {
    const find = async (): Promise<CryptoKey> => { throw new KeysUnavailable() }
    expect(await answered({}, { keys: { find } })).toEqual([503, "keys"])
  })

  it("refuses a repository that is not listed, by its id as a text", async () => {
    for (const id of ["3", "01", "1.0", " 1", "", 1, undefined]) {
      expect(await answered({ claims: { repository_id: id } })).toEqual([403, "not-listed"])
    }
  })

  it("refuses another ref than the default branch of the list", async () => {
    for (const ref of ["refs/heads/main", "refs/tags/trunk", "trunk", "refs/heads/trunk/x", undefined]) {
      expect(await answered({ claims: { ref } })).toEqual([403, "branch"])
    }
  })

  it("takes a scheduled or a dispatched run, and no other event", async () => {
    const dispatched = { claims: { event_name: "workflow_dispatch" } }
    expect(await answered(dispatched, { db: sqlite() })).toEqual([200, "stored"])
    for (const event of ["push", "pull_request", "pull_request_target", undefined]) {
      expect(await answered({ claims: { event_name: event } })).toEqual([403, "event"])
    }
  })

  it("takes the shared workflow of control-tower at any ref, and no other workflow", async () => {
    const pinned = { claims: { job_workflow_ref: `${WORKFLOW}@${"a".repeat(40)}` } }
    expect(await answered(pinned, { db: sqlite() })).toEqual([200, "stored"])
    for (const ref of [
      "jan-ru/example/.github/workflows/repository-report.yml@refs/heads/trunk",
      "jan-ru/control-tower/.github/workflows/report.yml@refs/heads/main",
      `${WORKFLOW}x@refs/heads/main`,
      `x/${WORKFLOW}@refs/heads/main`,
      WORKFLOW,
      undefined
    ]) {
      expect(await answered({ claims: { job_workflow_ref: ref } })).toEqual([403, "workflow"])
    }
  })

  it("takes a body of 200,000 bytes and refuses one of 200,001", async () => {
    expect(LARGEST).toBe(200_000)
    expect(await answered({ body: sized(LARGEST) }, { db: sqlite() })).toEqual([200, "stored"])
    expect(await answered({ body: sized(LARGEST + 1) })).toEqual([413, "too-large"])
  })

  it("counts the body while it reads, without a Content-Length and with one that lies", async () => {
    for (const length of [undefined, "10"]) {
      const headers = { "content-length": length }
      expect(await answered({ headers, body: chunked(sized(LARGEST)) }, { db: sqlite() })).toEqual([200, "stored"])
      expect(await answered({ headers, body: chunked(sized(LARGEST + 1)) })).toEqual([413, "too-large"])
    }
  })

  it("stops reading a body at the limit and cancels it", async () => {
    let pulled = 0
    const cancel = vi.fn()
    const body = new ReadableStream<Uint8Array>({
      pull(controller) {
        pulled += 1
        controller.enqueue(new Uint8Array(50_000))
      },
      cancel
    })
    expect(await answered({ body })).toEqual([413, "too-large"])
    expect(cancel).toHaveBeenCalledTimes(1)
    expect(pulled).toBeLessThan(8)
  })

  it("refuses a body over the limit also when cancelling it fails or never ends", async () => {
    for (const cancel of [() => Promise.reject(new Error("CANARY")), () => new Promise<void>(() => {})]) {
      const body = new ReadableStream<Uint8Array>({
        pull: (controller) => controller.enqueue(new Uint8Array(50_000)),
        cancel
      })
      expect(await answered({ body })).toEqual([413, "too-large"])
    }
  })

  it("counts bytes, not characters", async () => {
    expect(await answered({ body: "é".repeat(LARGEST / 2) })).toEqual([400, "json"])
    expect(await answered({ body: "é".repeat(LARGEST / 2 + 1) })).toEqual([413, "too-large"])
  })

  it("refuses a body that is not UTF-8 or not JSON", async () => {
    const latin = new Uint8Array([0x22, 0xe9, 0x22])
    for (const body of [null, "", "{", `${JSON.stringify(report())}x`, latin]) {
      expect(await answered({ body })).toEqual([400, "json"])
    }
  })

  it("refuses a body that does not fit the schema", async () => {
    for (const body of ["null", "[]", "{}", JSON.stringify({ ...report(), more: 1 })]) {
      expect(await answered({ body })).toEqual([422, "schema"])
    }
  })

  it("refuses a body about another repository, branch or run than the token's", async () => {
    const others: Sent[] = [
      { body: bare({ name: "jan-ru/other" }) },
      { body: bare({ id: 2 }) },
      { body: bare({ default_branch: "main" }) },
      { body: bare({}, { id: 101 }) },
      { body: bare({}, { attempt: 1 }) },
      { claims: { repository: undefined } },
      { claims: { run_id: 100 } }
    ]
    for (const id of ["0100", "100.0", " 100", ""]) others.push({ claims: { run_id: id } })
    for (const attempt of ["02", "2.0", " 2", ""]) others.push({ claims: { run_attempt: attempt } })
    for (const sent of others) expect(await answered({ body: bare(), ...sent })).toEqual([422, "mismatch"])
  })

  it("takes a run url only when it is that of the token's run, and a report without one", async () => {
    for (const url of [runUrl("jan-ru/other", 100), runUrl(REPOSITORY, 101)]) {
      expect(await answered({ body: JSON.stringify(report({}, { url })) })).toEqual([422, "mismatch"])
    }
    expect(report().run.url).toBe("https://github.com/jan-ru/example/actions/runs/100")
    expect(await answered({ body: bare() }, { db: sqlite() })).toEqual([200, "stored"])
  })

  it("holds the visibility of the token against whether the report says private", async () => {
    for (const [visibility, isPrivate] of [["public", false], ["private", true], ["internal", true]] as const) {
      const sent = { claims: { repository_visibility: visibility } }
      const body = (value: boolean) => bare({ private: value })
      expect(await answered({ ...sent, body: body(isPrivate) }, { db: sqlite() })).toEqual([200, "stored"])
      expect(await answered({ ...sent, body: body(!isPrivate) })).toEqual([422, "mismatch"])
    }
    for (const visibility of [undefined, "Public", "secret"]) {
      for (const isPrivate of [false, true]) {
        const body = bare({ private: isPrivate })
        const sent = { claims: { repository_visibility: visibility }, body }
        expect(await answered(sent)).toEqual([422, "mismatch"])
      }
    }
  })

  it("answers older-run for a run older than the stored one, and keeps that one", async () => {
    const db = sqlite()
    await send({}, { db })
    const older = { claims: { run_id: "99" }, body: JSON.stringify(report({}, { id: 99 })) }
    expect(await answered(older, { db })).toEqual([409, "older-run"])
    expect(await stored(db)).toMatchObject([{ run_id: 100 }])
  })

  it("removes the reports of repositories that are no longer listed", async () => {
    const db = sqlite()
    await send({}, { db })
    const other = report({ name: "jan-ru/other", id: 2, default_branch: "main" })
    const sent = {
      claims: { repository: "jan-ru/other", repository_id: "2", ref: "refs/heads/main" },
      body: JSON.stringify(other)
    }
    expect(await answered(sent, { db, listed: LIST.slice(1) })).toEqual([200, "stored"])
    expect(await stored(db)).toMatchObject([{ repository_id: 2 }])
  })

  it("reads no body before the token and its claims hold", async () => {
    for (const [sent, expected] of [
      [{ headers: { authorization: undefined } }, [401, "token"]],
      [{ claims: { repository_id: "3" } }, [403, "not-listed"]],
      [{ claims: { job_workflow_ref: "other" } }, [403, "workflow"]]
    ] as const) {
      const body = new ReadableStream<Uint8Array>({ pull: (controller) => controller.enqueue(new Uint8Array(50_000)) })
      expect(await answered({ ...sent, body })).toEqual(expected)
    }
  })

  it("answers with the earlier of two checks that fail, and leaves the database alone", async () => {
    const elsewhere = { ref: "refs/heads/main", event_name: "push", job_workflow_ref: "other" }
    const other = JSON.stringify(report({ id: 2 }))
    const long = { "content-type": "text/plain", "content-length": String(LARGEST + 1) }
    for (const [sent, word] of [
      [{ headers: long }, "content-type"],
      [{ claims: { ...elsewhere, repository_id: "3" } }, "not-listed"],
      [{ claims: elsewhere }, "branch"],
      [{ claims: { event_name: "push", job_workflow_ref: "other" } }, "event"],
      [{ claims: { job_workflow_ref: "other" }, body: "{" }, "workflow"],
      [{ body: JSON.stringify({ repository: { id: 2 } }) }, "schema"],
      [{ body: other }, "mismatch"]
    ] as const) {
      expect((await send(sent)).word).toBe(word)
    }
  })

  it("answers error when something unexpected fails, without its text", async () => {
    const fail = (): never => { throw new TypeError("CANARY") }
    for (const changes of [
      { db: { prepare: fail, batch: fail } },
      { db: { ...sqlite(), batch: async () => fail() } },
      { keys: { find: async () => fail() } },
      { validate: fail }
    ]) {
      const { status, word, lines } = await send({}, changes)
      expect([status, word]).toEqual([500, "error"])
      expect(lines.join()).not.toContain("CANARY")
    }
  })

  it("logs one line per request, with the time, the status and the word", async () => {
    const at = "2027-01-01T05:17:00.000Z"
    expect((await send({}, { db: sqlite() })).lines).toEqual([JSON.stringify({ at, status: 200, word: "stored" })])
    expect((await send({ claims: { repository_id: "3" } })).lines).toEqual(
      [`{"at":"${at}","status":403,"word":"not-listed"}`])
    expect((await send()).lines).toEqual([JSON.stringify({ at, status: 500, word: "error" })])
  })

  it("puts no value of a request in an answer or a log line", async () => {
    const mark = "CANARY"
    const marked = JSON.stringify(report({ name: `jan-ru/${mark}` }))
    const sent: Sent[] = [
      { url: `https://intake.example.com/${mark}?${mark}=1`, method: "GET" },
      { method: mark },
      { headers: { "content-type": mark } },
      { headers: { "content-length": mark } },
      { headers: { authorization: `Bearer ${mark}` } },
      { claims: { repository_id: mark } },
      { claims: { ref: mark } },
      { claims: { event_name: mark } },
      { claims: { job_workflow_ref: mark } },
      { body: mark },
      { body: JSON.stringify({ [mark]: mark }) },
      { body: marked },
      { claims: { repository: mark } },
      { claims: { repository_visibility: mark } },
      { claims: { run_attempt: mark } },
      { headers: { authorization: `Bearer ${await issuer.sign(claims(), { kid: mark })}` } },
      { url: `${URL_OF_REPORT}?${mark}`, headers: { "x-more": mark }, claims: { run_id: mark }, body: marked }
    ]
    for (const each of sent) {
      const { status, word, headers, lines } = await send(each)
      expect(status).toBeGreaterThanOrEqual(400)
      expect(word).not.toBe("error")
      expect(lines).toHaveLength(1)
      expect(JSON.stringify([word, [...headers], lines]).toUpperCase()).not.toContain(mark)
    }
    const flagged = JSON.stringify({ ...report(), flags: [{ level: "note", area: "jobs", text: mark }] })
    const { word, headers, lines } = await send({ url: `${URL_OF_REPORT}?${mark}`, body: flagged }, { db: sqlite() })
    expect(word).toBe("stored")
    expect(JSON.stringify([[...headers], lines]).toUpperCase()).not.toContain(mark)
  })
})

describe("the receiver's entry", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it("asks GitHub's keys once for two requests, takes its database, and reads the clock for each", async () => {
    const asked: string[] = []
    // A Worker's fetch refuses a call on another object than the global one. `remoteKeys` calls it as a plain function
    // today; this and the entry's wrapper guard against a change there.
    vi.stubGlobal("fetch", async function (this: unknown, url: string) {
      if (this !== undefined && this !== globalThis) throw new TypeError("Illegal invocation")
      asked.push(url)
      return Response.json({ keys: [issuer.jwk] })
    })
    const log = vi.spyOn(console, "log").mockImplementation(() => {})
    vi.useFakeTimers({ toFake: ["Date"], now: NOW })
    const { default: worker } = await import("../src/workers/receiver.ts")
    const { repo, id, defaultBranch } = LISTED[0]!
    const sent = {
      claims: { repository: repo, repository_id: String(id), ref: `refs/heads/${defaultBranch}` },
      body: JSON.stringify(report({ name: repo, id, default_branch: defaultBranch }))
    }
    const env = { DB: sqlite() }
    const first = await worker.fetch(await request(sent), env)
    expect(await first.text()).toBe("stored\n")
    vi.setSystemTime(NOW + 299_000)
    expect(await (await worker.fetch(await request(sent), env)).text()).toBe("stored\n")
    expect(await stored(env.DB)).toMatchObject([{ repository_id: id, received_at: NOW + 299_000 }])
    vi.setSystemTime(NOW + 300_000) // the token expires
    expect(await (await worker.fetch(await request(sent), env)).text()).toBe("token\n")
    expect(asked).toEqual(["https://token.actions.githubusercontent.com/.well-known/jwks"])
    expect(log).toHaveBeenLastCalledWith(
      JSON.stringify({ at: new Date(NOW + 300_000).toISOString(), status: 401, word: "token" }))
  })
})
