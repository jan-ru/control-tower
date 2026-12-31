/** The keys cannot be had just now. It carries no text: the cause may hold a value of the request or the answer. */
export class KeysUnavailable extends Error {}

export interface Keys {
  /** The key of this id, or `undefined` when the issuer has none. Throws `KeysUnavailable` when that is not known. */
  find(kid: string): Promise<CryptoKey | undefined>
}

interface Options {
  readonly fetch: typeof fetch
  /** The time in milliseconds. */
  readonly now: () => number
}

interface Published {
  readonly kty?: unknown
  readonly use?: unknown
  readonly alg?: unknown
  readonly kid?: unknown
  readonly n?: string
  readonly e?: string
}

const COOLDOWN = 60_000 // how long after a fetch, good or failed, the next one may be
const TIMEOUT = 5_000
const FRESH = 3_600_000 // up to this age of the set, a known key is used without a fetch
const STALEST = 24 * FRESH // up to this age, a known key is used while the set cannot be fetched
const ALGORITHM = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }

const signing = (key: Published | null): key is Published & { kid: string } =>
  key?.kty === "RSA" && key.use === "sig" && (key.alg === undefined || key.alg === "RS256") &&
  typeof key.kid === "string"

const read = async (url: string, fetch: Options["fetch"]): Promise<ReadonlyMap<string, CryptoKey>> => {
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(TIMEOUT) })
    if (response.status !== 200) throw new KeysUnavailable()
    const { keys } = await response.json() as { keys?: unknown }
    if (!Array.isArray(keys)) throw new KeysUnavailable()
    return new Map(await Promise.all((keys as Array<Published | null>).filter(signing).map(async ({ kid, n, e }) => {
      // Only the public members are imported: what else the issuer says of a key cannot widen or break its use.
      const jwk = { kty: "RSA", n: n!, e: e! }
      return [kid, await crypto.subtle.importKey("jwk", jwk, ALGORITHM, false, ["verify"])] as const
    })))
  } catch {
    throw new KeysUnavailable()
  }
}

/**
 * The public keys of one issuer, kept between requests. Only the finished keys are kept, never a promise or a response:
 * a Worker may not share those between requests. An issuer withdraws a key by no longer publishing it, so the set has
 * an age, counted from its last good fetch.
 */
export const remoteKeys = (url: string, { fetch, now }: Options): Keys => {
  let keys: ReadonlyMap<string, CryptoKey> = new Map()
  let got = -Infinity // when the fetch that gave `keys` was made
  let asked = -Infinity // when the last fetch was made, good or failed
  let failed = false
  /** The known key, when the set cannot be fetched just now. */
  const kept = (kid: string): CryptoKey => {
    const key = now() - got <= STALEST ? keys.get(kid) : undefined
    if (key === undefined) throw new KeysUnavailable()
    return key
  }
  return {
    async find(kid) {
      const known = keys.get(kid)
      if (known !== undefined && now() - got <= FRESH) return known
      if (now() - asked >= COOLDOWN) {
        const started = now()
        asked = started
        failed = true // until the new keys are here: a request beside this one must not read "unknown key"
        try {
          keys = await read(url, fetch)
        } catch {
          return kept(kid)
        }
        got = started
        failed = false
      } else if (failed) return kept(kid)
      return keys.get(kid)
    }
  }
}
