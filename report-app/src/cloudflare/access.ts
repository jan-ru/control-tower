// The login: Cloudflare Access asks for it before the app, and signs a token for each request it lets through. The app
// checks that token itself, so that it refuses everyone when Access is off or passed by. Who may read is for Access
// alone: the app does not know the list of readers.
import { verify } from "../jwt.ts"
import { type Keys, KeysUnavailable } from "../keys.ts"

const TEAM = /^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/

interface Settings {
  /** The tag of the app in Access. */
  readonly audience?: string | undefined
  /** The team's address, which signs the tokens. */
  readonly team?: string | undefined
  readonly keys: Keys
  /** The time in milliseconds. */
  readonly now: number
}

/** Where a team publishes its keys. */
export const certificates = (team: string): string => `${team}/cdn-cgi/access/certs`

/** Whether the request comes from a reader whom Access let in. Without its settings, or the keys, nobody does. */
export const reader = async ({ headers }: Request, { audience, team, keys, now }: Settings): Promise<boolean> => {
  if (!audience || !team || !TEAM.test(team)) return false
  const token = headers.get("cf-access-jwt-assertion")
  if (token === null) return false
  try {
    return await verify(token, { issuer: team, audience, keys, now }) !== undefined
  } catch (error) {
    if (error instanceof KeysUnavailable) return false
    throw error
  }
}
