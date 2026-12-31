import type { Database } from "./database.ts"
import type { Report } from "./report.ts"

export interface Arrival {
  readonly repositoryId: number
  readonly runId: number
  readonly runAttempt: number
  /** The receiver's clock, in milliseconds. */
  readonly receivedAt: number
  readonly report: string
}

export interface Kept {
  readonly receivedAt: number
  readonly report: Report
}

// An older run, or an older attempt of the same run, changes nothing and returns no row.
const UPSERT = `INSERT INTO reports (repository_id, run_id, run_attempt, received_at, report) VALUES (?, ?, ?, ?, ?)
ON CONFLICT (repository_id) DO UPDATE SET run_id = excluded.run_id, run_attempt = excluded.run_attempt,
  received_at = excluded.received_at, report = excluded.report
WHERE (excluded.run_id, excluded.run_attempt) >= (reports.run_id, reports.run_attempt)
RETURNING repository_id`
const UNLISTED = "DELETE FROM reports WHERE repository_id NOT IN (SELECT value FROM json_each(?))"
const LATEST = `SELECT repository_id, received_at, report FROM reports
WHERE repository_id IN (SELECT value FROM json_each(?))`

interface Stored {
  readonly repository_id: number
  readonly received_at: number
  readonly report: string
}

/**
 * Stores the report of a run that is not older than the stored one, and removes those of repositories that are no
 * longer listed. Throws on an empty list, which would remove every report.
 */
export const keep = async (
  db: Database,
  { repositoryId, runId, runAttempt, receivedAt, report }: Arrival,
  listed: ReadonlyArray<number>
): Promise<"stored" | "older-run"> => {
  if (listed.length === 0) throw new Error("no repository is listed")
  const [upserted] = await db.batch([
    db.prepare(UPSERT).bind(repositoryId, runId, runAttempt, receivedAt, report),
    db.prepare(UNLISTED).bind(JSON.stringify(listed))
  ])
  return upserted!.results.length > 0 ? "stored" : "older-run"
}

/** The latest report of each listed repository that has one, by its id. It was checked before it was stored. */
export const latest = async (db: Database, listed: ReadonlyArray<number>): Promise<ReadonlyMap<number, Kept>> => {
  const { results } = await db.prepare(LATEST).bind(JSON.stringify(listed)).all<Stored>()
  return new Map(results.map(({ repository_id: id, received_at: receivedAt, report }) =>
    [id, { receivedAt, report: JSON.parse(report) as Report }]))
}
