import { beforeAll, describe, expect, it, vi } from "vitest"
import { KeysUnavailable, remoteKeys } from "../src/keys.ts"
import { signer } from "./signer.ts"

const URL_OF_KEYS = "https://issuer.example.com/keys"
const HOUR = 3_600_000
const DAY = 24 * HOUR
type Jwk = Awaited<ReturnType<typeof signer>>["jwk"]

let one: Jwk
let two: Jwk

beforeAll(async () => {
  one = (await signer("one")).jwk
  two = (await signer("two")).jwk
})

/** Keys over an issuer whose next answer and whose clock the test sets. */
const issuer = (...first: Jwk[]) => {
  const state = { time: 0, answer: async (): Promise<Response> => Response.json({ keys: first }) }
  const fetch = vi.fn<typeof globalThis.fetch>(() => state.answer())
  const keys = remoteKeys(URL_OF_KEYS, { fetch, now: () => state.time })
  const publish = (...published: unknown[]) => { state.answer = async () => Response.json({ keys: published }) }
  return { state, fetch, keys, publish }
}

const failures: Array<() => Promise<Response>> = [
  () => Promise.reject(new TypeError("no network to secret.example.com")),
  async () => Response.json({ keys: [] }, { status: 500 }),
  async () => Response.json({ keys: [] }, { status: 201 }),
  async () => new Response("not json"),
  async () => Response.json({}),
  async () => Response.json({ keys: "none" }),
  async () => Response.json(null)
]

describe("the keys of an issuer", () => {
  it("fetches once for two calls, with a time limit of 5 seconds", async () => {
    const timeout = vi.spyOn(AbortSignal, "timeout")
    const { fetch, keys } = issuer(one)
    const key = await keys.find("one")
    expect(key).toMatchObject({ extractable: false, usages: ["verify"], algorithm: { hash: { name: "SHA-256" } } })
    expect(await keys.find("one")).toBe(key)
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(timeout).toHaveBeenCalledExactlyOnceWith(5_000)
    expect(fetch).toHaveBeenCalledWith(URL_OF_KEYS, { signal: timeout.mock.results[0]!.value })
    timeout.mockRestore()
  })

  it("fetches again for an unknown key, but at most once in 60 seconds", async () => {
    const { state, fetch, keys, publish } = issuer(one)
    await keys.find("one")
    publish(one, two)
    state.time = 59_999
    expect(await keys.find("two")).toBeUndefined()
    expect(fetch).toHaveBeenCalledTimes(1)
    state.time = 60_000
    expect(await keys.find("two")).toBeDefined()
    expect(await keys.find("three")).toBeUndefined()
    expect(fetch).toHaveBeenCalledTimes(2)
    state.time = 120_000
    expect(await keys.find("three")).toBeUndefined()
    expect(fetch).toHaveBeenCalledTimes(3)
  })

  it("throws for every unknown key within 60 seconds of a failed fetch, without a fetch or a text", async () => {
    for (const failure of failures) {
      const { state, fetch, keys, publish } = issuer(one)
      state.answer = failure
      for (const [time, kid] of [[0, "one"], [1, "one"], [59_999, "two"]] as const) {
        state.time = time
        const error: unknown = await keys.find(kid).catch((thrown: unknown) => thrown)
        expect(error).toBeInstanceOf(KeysUnavailable)
        expect(error).toMatchObject({ message: "" })
        expect(error).not.toHaveProperty("cause")
      }
      expect(fetch).toHaveBeenCalledTimes(1)
      publish(one)
      state.time = 60_000
      expect(await keys.find("one")).toBeDefined()
      expect(await keys.find("two")).toBeUndefined()
    }
  })

  it("keeps a known key usable while the fetching fails", async () => {
    const { state, keys } = issuer(one)
    const key = await keys.find("one")
    state.answer = () => Promise.reject(new TypeError("down"))
    state.time = 60_000
    await expect(keys.find("two")).rejects.toBeInstanceOf(KeysUnavailable)
    expect(await keys.find("one")).toBe(key)
  })

  it("fetches again before using a key of a set older than an hour, so a withdrawn key is then unknown", async () => {
    const { state, fetch, keys, publish } = issuer(one, two)
    const key = await keys.find("one")
    publish(two)
    state.time = HOUR
    expect(await keys.find("one")).toBe(key)
    expect(fetch).toHaveBeenCalledTimes(1)
    state.time = HOUR + 1
    expect(await keys.find("one")).toBeUndefined()
    state.time = 2 * HOUR + 1 // the new set is an hour old: the age is counted from the last good fetch
    expect(await keys.find("two")).toBeDefined()
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it("uses a known key while the fetching fails, until the set is 24 hours old", async () => {
    const { state, fetch, keys, publish } = issuer(one)
    const key = await keys.find("one")
    state.answer = () => Promise.reject(new TypeError("down"))
    for (const time of [HOUR + 1, DAY - 60_000, DAY]) {
      state.time = time
      expect(await keys.find("one")).toBe(key)
    }
    expect(fetch).toHaveBeenCalledTimes(4)
    state.time = DAY + 1 // within the cooldown of the last failed fetch
    await expect(keys.find("one")).rejects.toBeInstanceOf(KeysUnavailable)
    state.time = DAY + 60_000 // and with a fetch that fails
    await expect(keys.find("one")).rejects.toBeInstanceOf(KeysUnavailable)
    expect(fetch).toHaveBeenCalledTimes(5)
    publish(one)
    state.time = DAY + 120_000
    expect(await keys.find("one")).toBeDefined()
  })

  it("fetches once per 60 seconds while an old set cannot be refreshed", async () => {
    const { state, fetch, keys } = issuer(one)
    const key = await keys.find("one")
    state.answer = () => Promise.reject(new TypeError("down"))
    for (const [time, fetches] of [[HOUR + 1, 2], [HOUR + 2, 2], [HOUR + 60_000, 2], [HOUR + 60_001, 3]] as const) {
      state.time = time
      expect(await keys.find("one")).toBe(key)
      expect(fetch).toHaveBeenCalledTimes(fetches)
    }
  })

  it("answers a request beside the refresh with the known key, without waiting", async () => {
    const { state, fetch, keys } = issuer(one)
    const key = await keys.find("one")
    let answer = (_: Response) => {}
    state.answer = () => new Promise((resolve) => { answer = resolve })
    state.time = HOUR + 1
    const refreshing = keys.find("one")
    expect(await keys.find("one")).toBe(key)
    answer(Response.json({ keys: [] }))
    expect(await refreshing).toBeUndefined()
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it("uses a key that names no algorithm", async () => {
    const { keys, publish } = issuer()
    const { alg: _, ...unnamed } = one
    publish(unnamed)
    expect(await keys.find("one")).toBeDefined()
  })

  it("does not call a key unknown while the first fetch is still under way", async () => {
    const { state, fetch, keys } = issuer()
    let answer = (_: Response) => {}
    state.answer = () => new Promise((resolve) => { answer = resolve })
    const first = keys.find("one")
    await expect(keys.find("one")).rejects.toBeInstanceOf(KeysUnavailable)
    answer(Response.json({ keys: [one] }))
    expect(await first).toBeDefined()
    expect(fetch).toHaveBeenCalledTimes(1)
  })

  it("skips a key that is not RSA or not for signing", async () => {
    const { keys, publish } = issuer()
    const { use: _, ...unsaid } = { ...one, kid: "unsaid" }
    publish(null, "text", { kty: "EC", use: "sig", kid: "curve" }, { ...one, kid: "secret", use: "enc" }, unsaid,
      { ...one, kid: "other-alg", alg: "RS512" }, { ...one, kid: 1 }, two)
    for (const kid of ["curve", "secret", "unsaid", "other-alg"]) expect(await keys.find(kid)).toBeUndefined()
    expect(await keys.find("two")).toBeDefined()
  })

  it("replaces the old keys with those of a new answer", async () => {
    const { state, keys, publish } = issuer(one)
    await keys.find("one")
    publish(two)
    state.time = 60_000
    expect(await keys.find("two")).toBeDefined()
    expect(await keys.find("one")).toBeUndefined()
  })
})
