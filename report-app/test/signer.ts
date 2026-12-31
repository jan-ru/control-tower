// An issuer for the tests: a fresh RSA key, its public half as an issuer publishes it, and tokens signed with it.

const ALGORITHM = { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }

const encoded = (value: object | ArrayBuffer): string =>
  Buffer.from(value instanceof ArrayBuffer ? new Uint8Array(value) : JSON.stringify(value)).toString("base64url")

export const signer = async (kid = "key-1") => {
  const pair = await crypto.subtle.generateKey(
    { ...ALGORITHM, modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]) }, true, ["sign", "verify"])
  const exported = await crypto.subtle.exportKey("jwk", pair.publicKey)
  const jwk: JsonWebKey & { kid: string } = { ...exported, kid, use: "sig", alg: "RS256" }
  return {
    jwk,
    /** A token over `claims`; `header` adds to the header or, with `undefined`, takes a field away. */
    async sign(claims: object, header: object = {}): Promise<string> {
      const text = `${encoded({ alg: "RS256", typ: "JWT", kid, ...header })}.${encoded(claims)}`
      const signature = await crypto.subtle.sign(ALGORITHM, pair.privateKey, new TextEncoder().encode(text))
      return `${text}.${encoded(signature)}`
    }
  }
}
