import { mkdtemp, readdir, readFile, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest"
import { bundle } from "../build.ts"
import { forbidden } from "./code.ts"
import { sqlite } from "./sqlite.ts"

const ANSWERING = ["receiver.js", "app.js"]
const WORKERS = [...ANSWERING, "traffic.js"]
let out: string
const built = (name: string): Promise<string> => readFile(join(out, name), "utf8")
type Worker = { default: { fetch: (request: Request, env: object) => Promise<Response> } }
const load = async (name: string): Promise<Worker> => await import(pathToFileURL(join(out, name)).href) as Worker
type Scheduled = { default: { scheduled: (event: unknown, env: object) => Promise<void>; fetch?: unknown } }
const traffic = async (): Promise<Scheduled> => await import(pathToFileURL(join(out, "traffic.js")).href) as Scheduled

// The global setup has generated src/generated/: this only bundles, so that no other test file sees it rewritten.
beforeAll(async () => {
  out = await mkdtemp(join(tmpdir(), "report-app-"))
  await bundle(out)
})
afterAll(() => rm(out, { recursive: true, force: true }))
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe("the check of built code", () => {
  it("names code made from text and another module, and nothing else", () => {
    const bad = [
      "eval(x)", "new Function('a')", "Function('a')()", "require(\"a\")", "__require(\"a\")", "require (name)",
      "import x from \"a\"", "import{a}from\"a\"", "import\"a\"", "import * as a from \"a\"", "await import(a)",
      "export * from \"a\"", "export{a}from\"a\"", "export * as b from \"a\"", "const a = \"node:fs\"",
      ".code = 'require(\"other\").default'"
    ]
    const good = [
      "function (a) {}", "isFunction(a)", "evaluate(a)", "export { a as default };", "const important = 1",
      "({ node: 1 })", "var __commonJS = (cb) => function __require() {}", "require_equal()",
      "equal.code = 'require(\"ajv/dist/runtime/equal\").default';"
    ]
    expect(bad.filter((code) => forbidden(code).length === 0)).toEqual([])
    expect(good.filter((code) => forbidden(code).length > 0)).toEqual([])
  })
})

describe("the built files", () => {
  it("are the three Workers and the migrations", async () => {
    const entries = await readdir(out, { recursive: true, withFileTypes: true })
    const files = entries.filter((e) => e.isFile()).map((e) => join(e.parentPath, e.name).slice(out.length + 1))
    expect(files.sort()).toEqual([
      "app.js", "migrations/0001_reports.sql", "migrations/0002_traffic.sql", "receiver.js", "traffic.js"
    ])
  })
  it("hold no code made from text and need no other module", async () => {
    for (const name of WORKERS) expect([name, forbidden(await built(name))]).toEqual([name, []])
  })
  it("hold no code that depends on a locale, whose first call takes too long after a start", async () => {
    for (const name of WORKERS) {
      expect([name, (await built(name)).match(/\btoLocale\w*|\bIntl\b/g)]).toEqual([name, null])
    }
  })
  it("that answer requests each have a default export with fetch", async () => {
    for (const name of ANSWERING) {
      expect(typeof (await load(name)).default.fetch).toBe("function")
    }
  })
  it("read the database and the settings by the names that infra gives them", async () => {
    vi.spyOn(console, "log").mockImplementation(() => {})
    const names: Array<[string, string[]]> = []
    for (const name of ANSWERING) {
      const read = new Set<string>()
      const env = new Proxy({}, { get: (_, key) => void read.add(String(key)) })
      await (await load(name)).default.fetch(new Request("https://example.com/"), env)
      names.push([name, [...read].sort()])
    }
    expect(names).toEqual([["receiver.js", ["DB"]], ["app.js", ["ACCESS_AUDIENCE", "ACCESS_TEAM", "DB"]]])
  })
  it("have a Worker for the count that runs on a schedule and answers no request", async () => {
    const worker = (await traffic()).default
    expect(typeof worker.scheduled).toBe("function")
    expect(worker.fetch).toBeUndefined()
  })
  it("give the count the database, the mail and the settings by the names that infra gives them", async () => {
    vi.spyOn(console, "log").mockImplementation(() => {})
    const fetch = vi.fn()
    vi.stubGlobal("fetch", fetch) // nothing may leave the machine
    const read = new Set<string>()
    const env = new Proxy({}, { get: (_, key) => void read.add(String(key)) })
    await expect((await traffic()).default.scheduled({}, env)).rejects.toThrow("the traffic was not counted")
    expect(fetch).not.toHaveBeenCalled()
    expect([...read].sort())
      .toEqual(["ACCOUNT_ID", "COUNTS_TOKEN", "DB", "EMAIL", "MAIL_FROM", "MAIL_TO", "ZONE_ID"])
  })
  it("give the count's settings each to their right place: the token, the two ids and the two addresses", async () => {
    vi.spyOn(console, "log").mockImplementation(() => {})
    const asked: string[] = []
    vi.stubGlobal("fetch", async (url: string, { headers, body }: RequestInit) => {
      const { query, variables } = JSON.parse(String(body)) as { query: string; variables: { id: string } }
      const scope = /scope: (\w+)/.exec(query)?.[1]
      asked.push(`${new URL(url).host} ${new Headers(headers).get("authorization")} ${scope} ${variables.id}`)
      return Response.json({ data: { viewer: { scope: [{ rows: [] }] } } })
    })
    const sent: unknown[] = []
    await (await traffic()).default.scheduled({}, {
      DB: sqlite(),
      EMAIL: { send: async (message: unknown) => void sent.push(message) },
      MAIL_FROM: "sender@example.com",
      MAIL_TO: "owner@example.com",
      COUNTS_TOKEN: "made-up-token",
      ACCOUNT_ID: "made-up-account",
      ZONE_ID: "made-up-zone"
    })
    const [site, worker] = ["zones made-up-zone", "accounts made-up-account"]
      .map((end) => `api.cloudflare.com Bearer made-up-token ${end}`)
    expect(asked).toEqual([site, site, worker, worker]) // yesterday and today
    expect(sent).toEqual([{
      from: "sender@example.com",
      to: "owner@example.com",
      subject: "Traffic warnings are on",
      text: "You get an email when the traffic reaches 50% and 80% of the limit.\nhttps://report.jrmuller.nl/traffic\n"
    }])
  })
  it("keep the token and the asking of Cloudflare in the count", async () => {
    const [receiver, app, count] = await Promise.all(WORKERS.map(built))
    for (const only of [/api\.cloudflare\.com/, /\bCOUNTS_TOKEN\b/]) {
      expect(count).toMatch(only)
      expect(receiver).not.toMatch(only)
      expect(app).not.toMatch(only)
    }
    expect(app).not.toMatch(/\bUPDATE\b/)
  })
  it("keep the schema check and the writing of the database in the receiver", async () => {
    const [receiver, app] = await Promise.all(ANSWERING.map(built))
    for (const only of [/instancePath/, /\bINSERT\b/, /\bDELETE\b/]) {
      expect(receiver).toMatch(only)
      expect(app).not.toMatch(only)
    }
  })
})
