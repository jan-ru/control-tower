import type { Database } from "./database.ts"
import { dayOf, type Kind, KINDS, type Mail, type Read, type Sent } from "./traffic.ts"

const KEPT = 400 * 86_400_000

export interface Count {
  /** UTC, as 2027-01-31. */
  readonly day: string
  readonly name: string
  readonly requests: number
  /** Of a site only. */
  readonly visits: number | null
}

/** Records when each kind was first tried, so that one that never succeeds is noticed too. */
export const begin = async (db: Database, now: number): Promise<void> => {
  await db.batch(KINDS.map((kind) =>
    db.prepare("INSERT INTO traffic_reads (kind, since) VALUES (?, ?) ON CONFLICT (kind) DO NOTHING").bind(kind, now)))
}

/** Stores the counts of one successful read and deletes those that are too old. */
export const save = async (db: Database, kind: Kind, counts: ReadonlyArray<Count>, now: number): Promise<void> => {
  await db.batch([
    // One statement for all the counts, however many there are.
    db.prepare(`INSERT INTO traffic (day, kind, name, requests, visits)
SELECT value ->> 'day', ?, value ->> 'name', value ->> 'requests', value ->> 'visits' FROM json_each(?) WHERE true
ON CONFLICT (day, kind, name) DO UPDATE SET requests = excluded.requests, visits = excluded.visits`)
      .bind(kind, JSON.stringify(counts)),
    db.prepare("UPDATE traffic_reads SET read_at = ? WHERE kind = ?").bind(now, kind),
    db.prepare("DELETE FROM traffic WHERE day < ?").bind(dayOf(now - KEPT))
  ])
}

/** The requests to all Workers in a period: a day, or a month as 2027-01. */
export const usedIn = async (db: Database, period: string): Promise<number> => {
  const { results } = await db.prepare(
    "SELECT coalesce(sum(requests), 0) AS used FROM traffic WHERE kind = 'worker' AND substr(day, 1, length(?)) = ?"
  ).bind(period, period).all<{ used: number }>()
  return results[0]!.used
}

export const reads = async (db: Database): Promise<Read[]> => {
  const { results } = await db.prepare("SELECT kind, since, read_at FROM traffic_reads ORDER BY kind")
    .all<{ kind: Kind; since: number; read_at: number | null }>()
  return results.map(({ kind, since, read_at: readAt }) => ({ kind, since, readAt }))
}

export const notices = async (db: Database, periods: ReadonlyArray<string>): Promise<Sent[]> => {
  const { results } = await db.prepare(
    "SELECT period, notice FROM traffic_notices WHERE period IN (SELECT value FROM json_each(?))"
  ).bind(JSON.stringify(periods)).all<Sent>()
  return results.map(({ period, notice }) => ({ period, notice }))
}

export const record = async (db: Database, { period, notices }: Mail, now: number): Promise<void> => {
  await db.batch(notices.map((notice) => db.prepare(
    "INSERT INTO traffic_notices (period, notice, sent_at) VALUES (?, ?, ?) ON CONFLICT (period, notice) DO NOTHING"
  ).bind(period, notice, now)))
}

export interface Stored extends Count {
  readonly kind: Kind
}

/** The counts from a day on: the newest day first, and in it the most requests first. */
export const recent = async (db: Database, from: string): Promise<Stored[]> => {
  const { results } = await db.prepare(
    "SELECT day, kind, name, requests, visits FROM traffic WHERE day >= ? ORDER BY day DESC, requests DESC, name"
  ).bind(from).all<Stored>()
  return results
}
