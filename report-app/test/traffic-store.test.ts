import { describe, expect, it } from "vitest"

import type { Database, Statement } from "../src/database.ts"
import { dayOf, type Mail } from "../src/traffic.ts"
import { begin, type Count, notices, reads, recent, record, save, usedIn } from "../src/traffic-store.ts"
import { sqlite } from "./sqlite.ts"

const NOW = Date.parse("2027-01-31T12:00:00Z")
const DAY = 86_400_000

const count = (changes: Partial<Count> = {}): Count =>
  ({ day: "2027-01-31", name: "example.com", requests: 10, visits: 3, ...changes })

/** The counts as they are, as plain objects. */
const stored = async (db: Database) => (await recent(db, "")).map((row) => ({ ...row }))

const holding = async (): Promise<Database> => {
  const db = sqlite()
  await begin(db, NOW)
  return db
}

const mail: Mail = { period: "2027-01-31", notices: ["80", "50"], subject: "made up", text: "made up" }

describe("the stored traffic counts", () => {
  it("records once when each kind was first tried", async () => {
    const db = await holding()
    await begin(db, NOW + DAY)
    expect(await reads(db)).toEqual([
      { kind: "site", since: NOW, readAt: null },
      { kind: "worker", since: NOW, readAt: null }
    ])
  })

  it("stores counts, replaces those of the same day, kind and name, and marks its own kind as read", async () => {
    const db = await holding()
    await save(db, "site", [count()], NOW)
    await save(db, "worker", [count({ visits: null })], NOW)
    await save(db, "site", [count({ requests: 20, visits: 4 })], NOW + 1)
    expect(await stored(db)).toEqual([
      { ...count({ requests: 20, visits: 4 }), kind: "site" },
      { ...count({ visits: null }), kind: "worker" }
    ])
    expect((await reads(db)).map(({ readAt }) => readAt)).toEqual([NOW + 1, NOW])
  })

  it("runs at most 3 statements, also for 40 counts", async () => {
    const db = await holding()
    let statements = 0
    const watched = (statement: Statement): Statement => ({
      ...statement,
      bind: (...values) => watched(statement.bind(...values)),
      all: <Row>() => {
        statements += 1
        return statement.all<Row>()
      }
    })
    const counts = Array.from({ length: 40 }, (_, index) => count({ name: `${index}.example.com` }))
    await save({
      prepare: (sql) => watched(db.prepare(sql)),
      batch: (each) => {
        statements += each.length
        return db.batch(each)
      }
    }, "site", counts, NOW)
    expect(statements).toBeLessThanOrEqual(3)
    expect(await stored(db)).toHaveLength(40)
  })

  it("marks a read that found no traffic as a read", async () => {
    const db = await holding()
    await save(db, "worker", [], NOW)
    expect((await reads(db)).map(({ readAt }) => readAt)).toEqual([null, NOW])
    expect(await stored(db)).toEqual([])
  })

  it("deletes counts of more than 400 days old", async () => {
    const db = await holding()
    const [kept, gone] = [dayOf(NOW - 400 * DAY), dayOf(NOW - 401 * DAY)]
    await save(db, "site", [count({ day: kept }), count({ day: gone })], NOW - 100 * DAY)
    await save(db, "worker", [], NOW)
    expect((await stored(db)).map(({ day }) => day)).toEqual([kept])
  })

  it("sums the requests to the Workers of a day or a month", async () => {
    const db = await holding()
    await save(db, "site", [count({ requests: 1_000 })], NOW)
    await save(db, "worker", [
      count({ name: "one", requests: 1 }),
      count({ name: "two", requests: 2 }),
      count({ day: "2027-01-01", name: "one", requests: 4 }),
      count({ day: "2026-12-31", name: "one", requests: 8 }),
      count({ day: "2027-02-01", name: "one", requests: 16 })
    ], NOW)
    expect(await usedIn(db, "2027-01-31")).toBe(3)
    expect(await usedIn(db, "2027-01")).toBe(7)
    expect(await usedIn(db, "2027-03")).toBe(0)
  })

  it("gives back which notices were sent, also when one is recorded again", async () => {
    const db = await holding()
    await record(db, mail, NOW)
    await record(db, mail, NOW + 1)
    await record(db, { ...mail, period: "", notices: ["on"] }, NOW)
    const sent = await notices(db, ["2027-01-31", "2027-01-30"])
    expect(sent.sort((a, b) => a.notice.localeCompare(b.notice))).toEqual([
      { period: "2027-01-31", notice: "50" },
      { period: "2027-01-31", notice: "80" }
    ])
    expect(await notices(db, [""])).toEqual([{ period: "", notice: "on" }])
  })

  it("gives the counts from a day on: newest day, then most requests, then name", async () => {
    const db = await holding()
    await save(db, "site", [
      count({ day: "2027-01-29" }),
      count({ day: "2027-01-30", name: "b.example.com", requests: 5 }),
      count({ day: "2027-01-30", name: "a.example.com", requests: 5 }),
      count({ day: "2027-01-30", name: "c.example.com", requests: 9 }),
      count({ requests: 1 })
    ], NOW)
    expect((await recent(db, "2027-01-30")).map(({ day, name }) => `${day} ${name}`)).toEqual([
      "2027-01-31 example.com",
      "2027-01-30 c.example.com",
      "2027-01-30 a.example.com",
      "2027-01-30 b.example.com"
    ])
  })
})
