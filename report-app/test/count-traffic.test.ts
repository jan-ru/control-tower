import { describe, expect, it } from "vitest"

import { countTraffic } from "../src/count-traffic.ts"
import type { Database } from "../src/database.ts"
import type { Kind, Limit } from "../src/traffic.ts"
import { type Count, notices, reads, recent } from "../src/traffic-store.ts"
import { sqlite } from "./sqlite.ts"

const NOW = Date.parse("2027-01-31T12:00:00Z")
const HOUR = 3_600_000
const TODAY = "2027-01-31"
const YESTERDAY = "2027-01-30"
const ON = "Traffic warnings are on"
const DAILY: Limit = { requests: 100_000, per: "day" }

interface Setup {
  readonly db?: Database
  readonly at?: number
  /** The requests to the one name of a kind on a day, or `undefined` for a read that fails. */
  readonly counts?: (kind: Kind, day: string) => number | undefined
  /** The subjects whose mail fails. */
  readonly failing?: ReadonlyArray<string>
  readonly limit?: Limit
}

/** One run, with the error it ended with, if any. */
const attempt = async ({ db = sqlite(), at = NOW, counts = () => 10, failing = [], limit = DAILY }: Setup = {}) => {
  const asked: string[] = [], mails: string[] = [], lines: string[] = []
  const error = await countTraffic({
    db,
    read: async (kind, day): Promise<Count[]> => {
      asked.push(`${kind} ${day}`)
      const requests = counts(kind, day)
      if (requests === undefined) throw new Error("secret-of-the-read")
      return [{ day, name: `made-up-${kind}`, requests, visits: kind === "site" ? 1 : null }]
    },
    send: async (subject) => {
      if (failing.includes(subject)) throw new Error("secret-of-the-mail")
      mails.push(subject)
    },
    limit,
    now: () => at,
    log: (line) => lines.push(line)
  }).then(() => undefined, (error: Error) => error)
  const words = lines.map((line) => (JSON.parse(line) as { word: string }).word)
  return { db, asked, mails, lines, words, error }
}

/** One run that must succeed. */
const run = async (setup: Setup = {}) => {
  const { error, ...rest } = await attempt(setup)
  if (error !== undefined) throw error
  return rest
}

const stored = async (db: Database) =>
  (await recent(db, "")).map(({ day, kind, requests }) => `${day} ${kind} ${requests}`)

describe("the hourly count of the traffic", () => {
  it("reads both kinds for yesterday and today and stores them", async () => {
    const { db, asked, mails, words } = await run()
    expect(asked.sort()).toEqual(
      [`site ${YESTERDAY}`, `site ${TODAY}`, `worker ${YESTERDAY}`, `worker ${TODAY}`].sort())
    expect(await stored(db)).toHaveLength(4)
    expect((await reads(db)).map(({ readAt }) => readAt)).toEqual([NOW, NOW])
    expect(mails).toEqual([ON])
    expect(words).toEqual(["done"])
  })

  it("still stores the Workers and emails a level when the sites fail", async () => {
    const { db, mails, words } = await run({ counts: (kind) => kind === "site" ? undefined : 60_000 })
    expect(await stored(db)).toEqual([`${TODAY} worker 60000`, `${YESTERDAY} worker 60000`])
    expect(mails).toContain("Traffic at 60% of the limit")
    expect(words).toEqual(["site-not-read", "done"])
  })

  it("loses nothing of the sites when the Workers fail", async () => {
    const { db, words } = await run({ counts: (kind) => kind === "worker" ? undefined : 10 })
    expect(await stored(db)).toEqual([`${TODAY} site 10`, `${YESTERDAY} site 10`])
    expect(words).toEqual(["worker-not-read", "done"])
  })

  it("stores nothing of a kind when one of its days fails", async () => {
    const { db } = await run()
    await run({
      db, at: NOW + HOUR,
      counts: (kind, day) => kind === "worker" && day === TODAY ? undefined : 20
    })
    expect((await stored(db)).sort()).toEqual([
      `${TODAY} site 20`, `${TODAY} worker 10`, `${YESTERDAY} site 20`, `${YESTERDAY} worker 10`
    ].sort())
    expect((await reads(db)).map(({ kind, readAt }) => [kind, readAt])).toEqual([["site", NOW + HOUR], ["worker", NOW]])
  })

  it("goes on after a mail that fails, ends as a failed run, and sends it by the next run", async () => {
    const counts = () => 60_000
    const first = await attempt({ counts, failing: [ON] })
    expect(first.error?.message).toBe("the traffic was not counted")
    expect(first.error?.cause).toBeUndefined()
    expect(first.words).toEqual(["mail-failed"])
    expect(first.mails).toEqual(["Traffic at 60% of the limit", "Traffic at 60% of the limit"])
    expect(await notices(first.db, [""])).toEqual([])
    expect(await notices(first.db, [YESTERDAY, TODAY])).toHaveLength(2)
    const next = await run({ db: first.db, at: NOW + HOUR, counts })
    expect(next.mails).toEqual([ON])
  })

  it("sends nothing again in the same hour", async () => {
    const counts = () => 90_000
    const first = await run({ counts })
    expect(first.mails).toHaveLength(3)
    expect((await run({ db: first.db, counts })).mails).toEqual([])
  })

  it("logs each mail that fails, and nothing else of them", async () => {
    const { words, mails } = await attempt({ counts: () => 60_000, failing: [ON, "Traffic at 60% of the limit"] })
    expect(words).toEqual(["mail-failed", "mail-failed", "mail-failed"])
    expect(mails).toEqual([])
  })

  it("counts yesterday and today as one month with a limit per month", async () => {
    const { db, mails } = await run({ counts: () => 30, limit: { requests: 100, per: "month" } })
    expect(mails).toEqual([ON, "Traffic at 60% of the limit"])
    expect(await notices(db, ["2027-01"])).toEqual([{ period: "2027-01", notice: "50" }])
  })

  it("warns about yesterday", async () => {
    const { db, mails } = await run({ counts: (_, day) => day === YESTERDAY ? 120_000 : 10 })
    expect(mails).toEqual([ON, "Traffic at 120% of the limit"])
    expect((await notices(db, [YESTERDAY])).map(({ notice }) => notice).sort()).toEqual(["50", "80"])
  })

  it("logs only a time and a fixed word", async () => {
    const { lines, words } = await attempt({
      counts: (kind) => kind === "site" ? undefined : 60_000, failing: [ON]
    })
    expect(words).toEqual(["site-not-read", "mail-failed"])
    for (const line of lines) {
      const entry = JSON.parse(line) as Record<string, unknown>
      expect(Object.keys(entry)).toEqual(["at", "word"])
      expect(entry["at"]).toBe("2027-01-31T12:00:00.000Z")
      expect(line).not.toMatch(/made-up|secret|60000/)
    }
  })

  it("logs an error and ends as a failed run without the text of the database when that fails", async () => {
    const broken: Database = {
      prepare: () => { throw new Error("secret-of-the-database") },
      batch: async () => { throw new Error("secret-of-the-database") }
    }
    const lines: string[] = []
    const error = await countTraffic({
      db: broken, read: async () => [], send: async () => {}, limit: DAILY, now: () => NOW,
      log: (line) => lines.push(line)
    }).then(() => undefined, (error: Error) => error)
    expect(error?.message).toBe("the traffic was not counted")
    expect(error?.cause).toBeUndefined()
    expect(lines).toEqual([JSON.stringify({ at: "2027-01-31T12:00:00.000Z", word: "error" })])
  })
})
