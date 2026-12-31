import { beforeAll, describe, expect, it } from "vitest"
import { verify } from "../src/jwt.ts"
import { KeysUnavailable, remoteKeys, type Keys } from "../src/keys.ts"
import { signer } from "./signer.ts"

const NOW = 1_800_000_000_000
const SECONDS = NOW / 1000
const ISSUER = "https://issuer.example.com"
const AUDIENCE = "https://app.example.com"
const GOOD = { iss: ISSUER, aud: AUDIENCE, exp: SECONDS + 300, sub: "jan-ru/example" }

let issuer: Awaited<ReturnType<typeof signer>>
let stranger: Awaited<ReturnType<typeof signer>>
let keys: Keys

beforeAll(async () => {
  issuer = await signer()
  stranger = await signer() // another key under the same kid
  const fetch = async () => Response.json({ keys: [issuer.jwk] })
  keys = remoteKeys("https://issuer.example.com/keys", { fetch, now: () => NOW })
})

const check = (token: string, using: Keys = keys) =>
  verify(token, { issuer: ISSUER, audience: AUDIENCE, keys: using, now: NOW })

/** A token that is good in everything but what `claims` and `header` change. */
const signed = (claims: object = {}, header: object = {}) => issuer.sign({ ...GOOD, ...claims }, header)

const part = (value: unknown) => Buffer.from(JSON.stringify(value)).toString("base64url")

const refuses = async (...tokens: Array<string | Promise<string>>) => {
  for (const token of tokens) expect(await check(await token)).toBeUndefined()
}

describe("the check of a token", () => {
  it("gives the claims of a good token", async () => {
    expect(await check(await signed())).toEqual(GOOD)
  })

  it("takes an audience in a list that holds it", async () => {
    const aud = ["https://other.example.com", AUDIENCE]
    expect(await check(await signed({ aud }))).toEqual({ ...GOOD, aud })
  })

  it("refuses another issuer", async () => {
    await refuses(signed({ iss: "https://other.example.com" }), signed({ iss: undefined }), signed({ iss: [ISSUER] }))
  })

  it("refuses another audience", async () => {
    const other = "https://other.example.com"
    await refuses(signed({ aud: other }), signed({ aud: [other] }), signed({ aud: [] }), signed({ aud: undefined }))
  })

  it("refuses a token without an expiry", async () => {
    const endless = issuer.sign({ iss: ISSUER, aud: AUDIENCE })
    const infinite = issuer.sign(JSON.parse(`{"iss":"${ISSUER}","aud":"${AUDIENCE}","exp":1e999}`) as object)
    await refuses(endless, infinite, signed({ exp: String(SECONDS + 300) }))
  })

  it("refuses an expired token, also at the second it expires, without asking for a key", async () => {
    const asked: Keys = { find: async () => { throw new Error("asked for a key") } }
    for (const exp of [SECONDS, SECONDS - 1]) expect(await check(await signed({ exp }), asked)).toBeUndefined()
    expect(await check(await signed({ exp: SECONDS + 1 }))).toBeDefined()
  })

  it("refuses a token that starts or was issued more than a minute ahead", async () => {
    for (const claim of ["nbf", "iat"]) {
      expect(await check(await signed({ [claim]: SECONDS + 60 }))).toBeDefined()
      await refuses(signed({ [claim]: SECONDS + 61 }), signed({ [claim]: String(SECONDS) }), signed({ [claim]: null }))
    }
  })

  it("refuses every algorithm but RS256", async () => {
    for (const alg of ["none", "HS256", "RS512", undefined]) await refuses(signed({}, { alg }))
  })

  it("refuses a header with crit", async () => {
    await refuses(signed({}, { crit: ["exp"] }))
  })

  it("refuses a token without a kid or with an unknown one", async () => {
    await refuses(signed({}, { kid: undefined }), signed({}, { kid: 1 }), signed({}, { kid: "key-2" }))
  })

  it("refuses a changed payload or signature", async () => {
    const [head, body, signature] = (await signed()).split(".") as [string, string, string]
    const other = signature.startsWith("A") ? "B" : "A"
    await refuses(`${head}.${part({ ...GOOD, sub: "jan-ru/other" })}.${signature}`,
      `${head}.${body}.${other}${signature.slice(1)}`)
  })

  it("refuses a token signed by another key under the same kid", async () => {
    await refuses(stranger.sign(GOOD))
  })

  it("refuses a token that has not three parts", async () => {
    const token = await signed()
    await refuses("", token.slice(0, token.lastIndexOf(".")), `${token}.${part({})}`, `${token}.`)
  })

  it("refuses text that is not base64url or not a JSON object, without asking for a key", async () => {
    const [head, body, signature] = (await signed()).split(".") as [string, string, string]
    const encoded = (text: string, encoding: BufferEncoding = "utf8") =>
      Buffer.from(text, encoding).toString("base64url")
    // Claims that would pass, but for the one byte that is not UTF-8.
    const latin = encoded(JSON.stringify({ ...GOOD, name: "\xff" }), "latin1")
    // The same bytes as the good signature, in text that atob reads and base64url is not.
    const padded = Buffer.from(signature, "base64url").toString("base64")
    const asked: Keys = { find: async () => { throw new Error("asked for a key") } }
    const tokens = [`${head}.${body}.${padded}`, `${head}.${body}.${signature}\n`, `${head}.${body}.+/`,
      `${head}.${body}.A`, `${head}.${body}.`, `!.${body}.${signature}`, `${head}.!.${signature}`,
      `${part("text")}.${body}.${signature}`, `${head}.${latin}.${signature}`, `${head}.${encoded("{")}.${signature}`]
    for (const token of tokens) expect(await check(token, asked)).toBeUndefined()
  })

  it("refuses a payload that is a list or null", async () => {
    await refuses(issuer.sign([GOOD]), issuer.sign(null as unknown as object))
  })

  it("refuses a token of more than 8,192 characters", async () => {
    // Three characters of padding are four of base64url, so the two lengths straddle the limit closely.
    const base = (await signed({ pad: "" })).length
    const pad = Math.floor((8192 - base) / 4) * 3
    const longest = await signed({ pad: "x".repeat(pad) })
    const longer = await signed({ pad: "x".repeat(pad + 6) })
    expect(longest.length).toBeLessThanOrEqual(8192)
    expect(longer.length).toBeGreaterThan(8192)
    expect(await check(longest)).toBeDefined()
    await refuses(longer)
  })

  it("throws when the keys cannot be had", async () => {
    const down: Keys = { find: async () => { throw new KeysUnavailable() } }
    await expect(check(await signed(), down)).rejects.toBeInstanceOf(KeysUnavailable)
  })
})
