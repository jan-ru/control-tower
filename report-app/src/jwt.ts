// The check of a signed token (a JWT, RS256). Whatever is not as expected is refused.
import type { Keys } from "./keys.ts"

export type Claims = Readonly<Record<string, unknown>>

interface Expected {
  readonly issuer: string
  readonly audience: string
  readonly keys: Keys
  /** The time in milliseconds. */
  readonly now: number
}

const LONGEST = 8192 // characters of a token
const AHEAD = 60 // seconds an issuer's clock may be ahead, for `nbf` and `iat`; `exp` has no leeway

const bytes = (text: string): Uint8Array<ArrayBuffer> | undefined => {
  if (!/^[A-Za-z0-9_-]+$/.test(text)) return undefined
  try {
    return Uint8Array.from(atob(text.replaceAll("-", "+").replaceAll("_", "/")), (char) => char.charCodeAt(0))
  } catch {
    return undefined // a length no base64 text has
  }
}

const object = (part: string): Claims | undefined => {
  const encoded = bytes(part)
  if (encoded === undefined) return undefined
  try {
    const value: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(encoded))
    return typeof value === "object" && value !== null && !Array.isArray(value) ? value as Claims : undefined
  } catch {
    return undefined
  }
}

const time = (value: unknown): value is number => Number.isFinite(value)

/** Whether the claims are for us and hold at `now`, in seconds. */
const fits = (claims: Claims, issuer: string, audience: string, now: number): boolean => {
  const { iss, aud, exp, nbf, iat } = claims
  if (iss !== issuer) return false
  if (aud !== audience && !(Array.isArray(aud) && aud.includes(audience))) return false
  if (!time(exp) || exp <= now) return false
  return [nbf, iat].every((start) => start === undefined || (time(start) && start <= now + AHEAD))
}

/** The claims of a good token, or `undefined` for a refused one. Throws `KeysUnavailable`. */
export const verify = async (token: string, { issuer, audience, keys, now }: Expected): Promise<Claims | undefined> => {
  if (token.length > LONGEST) return undefined
  const [head, body, signature, ...rest] = token.split(".")
  if (head === undefined || body === undefined || signature === undefined || rest.length > 0) return undefined
  const header = object(head)
  if (header === undefined || header["alg"] !== "RS256" || "crit" in header) return undefined
  const kid = header["kid"], signed = bytes(signature), claims = object(body)
  if (typeof kid !== "string" || signed === undefined || claims === undefined) return undefined
  if (!fits(claims, issuer, audience, now / 1000)) return undefined // before the signature: an old token costs no key
  const key = await keys.find(kid)
  if (key === undefined) return undefined
  const text = new TextEncoder().encode(`${head}.${body}`)
  return (await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, signed, text)) ? claims : undefined
}
