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

/** A good token of exactly `length` characters. */
const ofLength = async (length: number) => {
  // Base64url cannot have every length, so the header gives up to two characters and the payload the rest.
  for (const x of ["", "x", "xx"]) {
    const bare = (await signed({ pad: "" }, { x })).length
    const least = Math.floor(((length - bare) * 3) / 4) - 3
    for (let pad = least; pad < least + 8; pad++) {
      const token = await signed({ pad: "x".repeat(pad) }, { x })
      if (token.length === length) return token
    }
  }
  throw new Error(`no token of ${length} characters`)
}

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
    const asked: Keys = { find: async () => { throw new Error("asked for a key") } }
    for (const kid of [undefined, 1]) expect(await check(await signed({}, { kid }), asked)).toBeUndefined()
    await refuses(signed({}, { kid: "key-2" }))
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

  it("takes a token of 8,192 characters and refuses one of 8,193", async () => {
    expect(await check(await ofLength(8192))).toBeDefined()
    await refuses(ofLength(8193))
  })

  it("throws when the keys cannot be had", async () => {
    const down: Keys = { find: async () => { throw new KeysUnavailable() } }
    await expect(check(await signed(), down)).rejects.toBeInstanceOf(KeysUnavailable)
  })
})
