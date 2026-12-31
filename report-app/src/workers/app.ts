// The app as a Cloudflare Worker: the real login, list, clock and log around src/app.ts.
import { show } from "../app.ts"
import { certificates, reader } from "../cloudflare/access.ts"
import type { Database } from "../database.ts"
import { LISTED } from "../generated/listed.ts"
import { type Keys, remoteKeys } from "../keys.ts"

interface Env {
  readonly DB: Database
  readonly ACCESS_AUDIENCE?: string
  readonly ACCESS_TEAM?: string
}

const now = (): number => Date.now()

const KEYS = new Map<string, Keys>() // by the team's address, kept between requests

/** The keys of a team. Nothing is fetched until one is asked for, and `reader` checks the address before that. */
const keysOf = (team: string): Keys => {
  const keys = KEYS.get(team) ?? remoteKeys(certificates(team), { fetch: (input, init) => fetch(input, init), now })
  KEYS.set(team, keys)
  return keys
}

export default {
  fetch: (request: Request, { DB, ACCESS_AUDIENCE, ACCESS_TEAM }: Env): Promise<Response> => show(request, {
    db: DB,
    listed: LISTED,
    allowed: (request) => reader(request,
      { audience: ACCESS_AUDIENCE, team: ACCESS_TEAM, keys: keysOf(ACCESS_TEAM ?? ""), now: now() }),
    now,
    log: (line) => console.log(line)
  })
}
