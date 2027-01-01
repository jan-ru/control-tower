// One run of the hourly count: read, store, and send what is due. What fails is logged as a fixed word.
import type { Database } from "./database.ts"
import type { Send } from "./mail.ts"
import { daysAt, dayOf, due, type Kind, KINDS, type Limit, periodOf } from "./traffic.ts"
import { begin, type Count, notices, reads, record, save, usedIn } from "./traffic-store.ts"

interface Run {
  readonly db: Database
  readonly read: (kind: Kind, day: string) => Promise<Count[]>
  readonly send: Send
  readonly limit: Limit
  /** The time in milliseconds. */
  readonly now: () => number
  readonly log: (line: string) => void
}

/** What a run ends with so that Cloudflare shows it as failed. */
const failed = (): Error => new Error("the traffic was not counted")

export const countTraffic = async ({ db, read, send, limit, now, log }: Run): Promise<void> => {
  const at = now(), days = daysAt(at)
  const say = (word: string): void => log(JSON.stringify({ at: new Date(at).toISOString(), word }))
  let unsent = false
  try {
    await begin(db, at)
    for (const kind of KINDS) {
      let counts: Count[]
      try {
        counts = (await Promise.all(days.map((day) => read(kind, day)))).flat()
      } catch {
        say(`${kind}-not-read`)
        continue
      }
      await save(db, kind, counts, at)
    }
    const periods = [...new Set(days.map((day) => periodOf(day, limit)))]
    const used = new Map<string, number>()
    for (const period of periods) used.set(period, await usedIn(db, period))
    const sent = await notices(db, ["", dayOf(at), ...periods])
    for (const mail of due({ used, reads: await reads(db), sent, now: at, limit })) {
      try {
        await send(mail.subject, mail.text)
      } catch {
        say("mail-failed") // not recorded, so the next run tries again
        unsent = true
        continue
      }
      await record(db, mail, at)
    }
  } catch {
    say("error")
    throw failed()
  }
  if (unsent) throw failed()
  say("done")
}
