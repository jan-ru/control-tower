// The receiver as a Cloudflare Worker: the real keys, list, clock and log around src/receiver.ts.
import type { Database } from "../database.ts"
import { LISTED } from "../generated/listed.ts"
import validate from "../generated/validate.js"
import { remoteKeys } from "../keys.ts"
import { ISSUER, receive } from "../receiver.ts"

const now = (): number => Date.now()

// Made once, so that GitHub's keys are kept between requests. The wrapper is a safeguard: a Worker's `fetch` fails when
// called on another object, and `remoteKeys` calls it as a plain function today.
const KEYS = remoteKeys(`${ISSUER}/.well-known/jwks`, { fetch: (input, init) => fetch(input, init), now })

export default {
  fetch: (request: Request, env: { DB: Database }): Promise<Response> => receive(request, {
    db: env.DB,
    keys: KEYS,
    listed: LISTED,
    validate,
    now,
    log: (line) => console.log(line)
  })
}
