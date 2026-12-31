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
 * a Worker may not share those between requests.
 */
export const remoteKeys = (url: string, { fetch, now }: Options): Keys => {
  let keys: ReadonlyMap<string, CryptoKey> = new Map()
  let asked = -Infinity
  let failed = false
  return {
    async find(kid) {
      const known = keys.get(kid)
      if (known !== undefined) return known
      if (now() - asked >= COOLDOWN) {
        asked = now()
        failed = true // until the new keys are here: a request beside this one must not read "unknown key"
        keys = await read(url, fetch) // throws KeysUnavailable
        failed = false
      } else if (failed) throw new KeysUnavailable()
      return keys.get(kid)
    }
  }
}
