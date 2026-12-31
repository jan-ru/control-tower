import { readdirSync, readFileSync } from "node:fs"
import { DatabaseSync } from "node:sqlite"

import type { Database, Statement, Value } from "../src/database.ts"

const MIGRATIONS = new URL("../migrations/", import.meta.url)

interface Runnable extends Statement {
  run(): unknown[]
}

const statement = (db: DatabaseSync, sql: string, values: Value[]): Runnable => {
  // Node binds a missing value as NULL; D1 refuses it, and so does this.
  const run = (): unknown[] => {
    const parameters = sql.split("?").length - 1
    if (values.length !== parameters) throw new Error(`${values.length} values for ${parameters} parameters`)
    return db.prepare(sql).all(...values)
  }
  return {
    bind: (...bound) => statement(db, sql, bound),
    all: async <Row>() => ({ results: run() as Row[] }),
    run
  }
}

/** A database in memory with every migration applied, in the order of their names. */
export const sqlite = (): Database => {
  const db = new DatabaseSync(":memory:")
  for (const name of readdirSync(MIGRATIONS).filter((name) => name.endsWith(".sql")).sort()) {
    db.exec(readFileSync(new URL(name, MIGRATIONS), "utf8"))
  }
  return {
    prepare: (sql) => statement(db, sql, []),
    // Nothing is awaited between BEGIN and COMMIT, so no other statement gets into the transaction.
    async batch(statements) {
      db.exec("BEGIN")
      try {
        const results = (statements as Runnable[]).map((each) => ({ results: each.run() }))
        db.exec("COMMIT")
        return results
      } catch (error) {
        db.exec("ROLLBACK")
        throw error
      }
    }
  }
}
