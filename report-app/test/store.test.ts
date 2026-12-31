import { describe, expect, it } from "vitest"

import type { Database, Statement } from "../src/database.ts"
import { type Arrival, keep, latest } from "../src/store.ts"
import { sqlite } from "./sqlite.ts"

const LISTED = [1, 2]

const arrival = (changes: Partial<Arrival> = {}): Arrival => ({
  repositoryId: 1,
  runId: 100,
  runAttempt: 2,
  receivedAt: 1_000,
  report: JSON.stringify({ made_at: "first" }),
  ...changes
})

/** The table as it is, whatever is listed. */
const rows = async (db: Database) => {
  const { results } = await db.prepare("SELECT * FROM reports ORDER BY repository_id").all<object>()
  return results.map((row) => ({ ...row }))
}

const row = (changes: object = {}) => ({
  repository_id: 1,
  run_id: 100,
  run_attempt: 2,
  received_at: 1_000,
  report: JSON.stringify({ made_at: "first" }),
  ...changes
})

const NEXT = { receivedAt: 2_000, report: JSON.stringify({ made_at: "next" }) }
const REPLACED = { received_at: 2_000, report: NEXT.report }

const holding = async (): Promise<Database> => {
  const db = sqlite()
  await keep(db, arrival(), LISTED)
  return db
}

describe("the stored reports", () => {
  it("stores a first report", async () => {
    const db = sqlite()
    expect(await keep(db, arrival(), LISTED)).toBe("stored")
    expect(await rows(db)).toEqual([row()])
  })

  it("replaces the report with that of a newer run, also of a lower attempt", async () => {
    const db = await holding()
    expect(await keep(db, arrival({ ...NEXT, runId: 101, runAttempt: 1 }), LISTED)).toBe("stored")
    expect(await rows(db)).toEqual([row({ ...REPLACED, run_id: 101, run_attempt: 1 })])
  })

  it("replaces the report with that of a newer attempt of the same run", async () => {
    const db = await holding()
    expect(await keep(db, arrival({ ...NEXT, runAttempt: 3 }), LISTED)).toBe("stored")
    expect(await rows(db)).toEqual([row({ ...REPLACED, run_attempt: 3 })])
  })

  it("stores the same run and attempt again, with the new time of receipt", async () => {
    const db = await holding()
    expect(await keep(db, arrival(NEXT), LISTED)).toBe("stored")
    expect(await rows(db)).toEqual([row(REPLACED)])
  })

  it("changes nothing for an older run or an older attempt, also not an older run of a higher attempt", async () => {
    const db = await holding()
    for (const older of [{ runId: 99 }, { runAttempt: 1 }, { runId: 99, runAttempt: 3 }]) {
      expect(await keep(db, arrival({ ...NEXT, ...older }), LISTED)).toBe("older-run")
      expect(await rows(db)).toEqual([row()])
    }
  })

  it("removes the report of a repository that is no longer listed, also when the arrival is older", async () => {
    for (const [runId, answer] of [[101, "stored"], [99, "older-run"]] as const) {
      const db = await holding()
      await keep(db, arrival({ repositoryId: 2 }), LISTED)
      expect(await keep(db, arrival({ runId }), [1])).toBe(answer)
      expect((await rows(db)).map((each) => (each as { repository_id: number }).repository_id)).toEqual([1])
    }
  })

  it("refuses an empty list and keeps what is stored", async () => {
    const db = await holding()
    await expect(keep(db, arrival({ runId: 101 }), [])).rejects.toThrow("no repository is listed")
    expect(await rows(db)).toEqual([row()])
  })

  it("gives the latest report of each listed repository only", async () => {
    const db = await holding()
    await keep(db, arrival({ ...NEXT, repositoryId: 2 }), LISTED)
    expect(await latest(db, [2, 3])).toEqual(new Map([[2, { receivedAt: 2_000, report: { made_at: "next" } }]]))
    expect([...(await latest(db, LISTED)).keys()].sort()).toEqual([1, 2])
    expect(await latest(db, [])).toEqual(new Map())
  })

  it("gives back a report with quotes and SQL as it was", async () => {
    const db = sqlite()
    const report = JSON.stringify({ text: `a "quote", 'another' and ');-- DROP TABLE reports;` })
    await keep(db, arrival({ report }), LISTED)
    expect(await rows(db)).toEqual([row({ report })])
    expect((await latest(db, LISTED)).get(1)?.report).toEqual(JSON.parse(report))
  })

  it("sends both statements of keeping in one batch", async () => {
    const db = sqlite()
    const batches: number[] = []
    let alone = 0
    const watched = (statement: Statement): Statement => ({
      ...statement,
      bind: (...values) => watched(statement.bind(...values)),
      all: <Row>() => {
        alone += 1
        return statement.all<Row>()
      }
    })
    await keep({
      prepare: (sql) => watched(db.prepare(sql)),
      batch: (statements) => {
        batches.push(statements.length)
        return db.batch(statements)
      }
    }, arrival(), LISTED)
    expect({ batches, alone }).toEqual({ batches: [2], alone: 0 })
  })
})

describe("the database of the tests", () => {
  it("runs a batch as one transaction", async () => {
    const db = sqlite()
    const insert = db.prepare("INSERT INTO reports VALUES (?, 1, 1, 1, ?)")
    await expect(db.batch([insert.bind(1, "{}"), insert.bind(2, null)])).rejects.toThrow("NOT NULL")
    expect(await rows(db)).toEqual([])
    await db.batch([insert.bind(1, "{}")])
    expect(await rows(db)).toHaveLength(1)
  })

  it("throws when the values are not as many as the question marks, as D1 does", async () => {
    const db = sqlite()
    const insert = db.prepare("INSERT INTO reports VALUES (?, ?, 1, 1, '{}')")
    await expect(db.batch([insert.bind(1, 1), insert.bind(2)])).rejects.toThrow("1 values for 2 parameters")
    expect(await rows(db)).toEqual([])
    await expect(insert.all()).rejects.toThrow("0 values for 2 parameters")
    await expect(insert.bind(1, 1, 1).all()).rejects.toThrow("3 values for 2 parameters")
  })
})
