import { afterEach, beforeAll, describe, expect, it, vi } from "vitest"

import { reader } from "../src/cloudflare/access.ts"
import { type Keys, KeysUnavailable } from "../src/keys.ts"
import { signer } from "./signer.ts"
import { sqlite } from "./sqlite.ts"

const NOW = Date.UTC(2027, 0, 4, 8)
const TEAM = "https://example.cloudflareaccess.com"
const AUDIENCE = "a".repeat(64)

type Issuer = Awaited<ReturnType<typeof signer>>
let issuer: Issuer
let keys: Keys

beforeAll(async () => {
  issuer = await signer()
  const key = await crypto.subtle.importKey(
    "jwk", issuer.jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"])
  keys = { find: async (kid) => kid === issuer.jwk.kid ? key : undefined }
})

const token = (changes: object = {}): Promise<string> => issuer.sign(
  { iss: TEAM, aud: [AUDIENCE], exp: NOW / 1000 + 60, email: "reader@example.com", ...changes })

const request = (headers: Record<string, string> = {}): Request =>
  new Request("https://report.example.com/", { headers })

const signed = async (changes: object = {}): Promise<Request> =>
  request({ "Cf-Access-Jwt-Assertion": await token(changes) })

/** Keys that must not be asked for. */
const untouchable: Keys = { find: () => { throw new Error("find") } }

describe("the check of the login", () => {
  it("lets in a reader with a good token of the team, for this app", async () => {
    expect(await reader(await signed(), { audience: AUDIENCE, team: TEAM, keys, now: NOW })).toBe(true)
  })

  it("refuses a request without the header, also with the token in a cookie", async () => {
    const settings = { audience: AUDIENCE, team: TEAM, keys: untouchable, now: NOW }
    expect(await reader(request(), settings)).toBe(false)
    expect(await reader(request({ cookie: `CF_Authorization=${await token()}` }), settings)).toBe(false)
  })

  it("refuses a token of another issuer, for another app, expired or signed by another key", async () => {
    const settings = { audience: AUDIENCE, team: TEAM, keys, now: NOW }
    for (const changes of [{ iss: "https://other.cloudflareaccess.com" }, { aud: ["b"] }, { exp: NOW / 1000 }]) {
      expect(await reader(await signed(changes), settings)).toBe(false)
    }
    const other = await (await signer()).sign({ iss: TEAM, aud: [AUDIENCE], exp: NOW / 1000 + 60 })
    expect(await reader(request({ "Cf-Access-Jwt-Assertion": other }), settings)).toBe(false)
    expect(await reader(request({ "Cf-Access-Jwt-Assertion": "no token" }), settings)).toBe(false)
  })

  it("refuses everyone when the audience is empty or missing, also a token with an empty one", async () => {
    const empty = await signed({ aud: "" })
    expect(await reader(empty, { audience: "", team: TEAM, keys: untouchable, now: NOW })).toBe(false)
    expect(await reader(empty, { team: TEAM, keys: untouchable, now: NOW })).toBe(false)
  })

  it("refuses everyone when the team is empty, missing or not a team's address of Access", async () => {
    const teams = [
      "", "example", "http://example.cloudflareaccess.com", `${TEAM}/`, `${TEAM}\n`, "https://cloudflareaccess.com",
      "https://a.b.cloudflareaccess.com", "https://Example.cloudflareaccess.com",
      "https://example.cloudflareaccess.com.example.com", "https://examplexcloudflareaccess.com"
    ]
    for (const team of teams) {
      const settings = { audience: AUDIENCE, team, keys: untouchable, now: NOW }
      expect(await reader(await signed({ iss: team }), settings), team).toBe(false)
    }
    expect(await reader(await signed(), { audience: AUDIENCE, keys: untouchable, now: NOW })).toBe(false)
  })

  it("refuses when the team's keys cannot be had", async () => {
    const failing: Keys = { find: async () => { throw new KeysUnavailable() } }
    expect(await reader(await signed(), { audience: AUDIENCE, team: TEAM, keys: failing, now: NOW })).toBe(false)
  })
})

describe("the app's entry", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  const started = async () => {
    const asked: string[] = []
    vi.stubGlobal("fetch", async function (this: unknown, url: string) {
      if (this !== undefined && this !== globalThis) throw new TypeError("Illegal invocation")
      asked.push(url)
      return Response.json({ keys: [issuer.jwk] })
    })
    const log = vi.spyOn(console, "log").mockImplementation(() => {})
    vi.useFakeTimers({ toFake: ["Date"], now: NOW })
    vi.resetModules()
    const { default: worker } = await import("../src/workers/app.ts")
    return { asked, log, worker }
  }

  it("asks the team's keys once for two requests, takes its database, and reads the clock for each", async () => {
    const { asked, log, worker } = await started()
    const env = { DB: sqlite(), ACCESS_AUDIENCE: AUDIENCE, ACCESS_TEAM: TEAM }
    const first = await worker.fetch(await signed(), env)
    expect(first.status).toBe(200)
    expect(await first.text()).toContain("jan-ru/control-tower")
    vi.setSystemTime(NOW + 59_000)
    expect((await worker.fetch(await signed(), env)).status).toBe(200)
    vi.setSystemTime(NOW + 60_000) // the token expires
    expect((await worker.fetch(await signed(), env)).status).toBe(403)
    expect(asked).toEqual([`${TEAM}/cdn-cgi/access/certs`])
    expect(log).toHaveBeenLastCalledWith(
      JSON.stringify({ at: new Date(NOW + 60_000).toISOString(), status: 403, word: "login" }))
  })

  it("refuses everyone, and fetches nothing, while the audience or the team is not configured", async () => {
    const { asked, worker } = await started()
    for (const settings of [{}, { ACCESS_AUDIENCE: AUDIENCE }, { ACCESS_TEAM: TEAM }]) {
      const response = await worker.fetch(await signed(), { DB: sqlite(), ...settings })
      expect([response.status, await response.text()]).toEqual([403, "login\n"])
    }
    expect(asked).toEqual([])
  })
})
