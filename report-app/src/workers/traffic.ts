// The hourly count as a Cloudflare Worker. It has no `fetch`, so it answers no request.
import { counter } from "../cloudflare/counts.ts"
import { countTraffic } from "../count-traffic.ts"
import type { Database } from "../database.ts"
import { type Binding, mailer } from "../mail.ts"
import { SITES } from "../sites.ts"
import { LIMIT } from "../traffic.ts"

interface Env {
  readonly DB: Database
  readonly EMAIL: Binding
  readonly MAIL_FROM: string
  readonly MAIL_TO: string
  readonly COUNTS_TOKEN: string
  readonly ACCOUNT_ID: string
  readonly ZONE_ID: string
}

export default {
  scheduled: (_event: unknown, env: Env): Promise<void> => countTraffic({
    db: env.DB,
    read: counter({
      token: env.COUNTS_TOKEN, account: env.ACCOUNT_ID, zone: env.ZONE_ID, sites: SITES,
      fetch: (input, init) => fetch(input, init)
    }),
    send: mailer(env.EMAIL, env.MAIL_FROM, env.MAIL_TO),
    limit: LIMIT,
    now: () => Date.now(),
    log: (line) => console.log(line)
  })
}
