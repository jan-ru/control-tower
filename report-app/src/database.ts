// The part of Cloudflare's D1 that is used, so that the tests can run on Node's SQLite.

export type Value = string | number | null

export interface Statement {
  bind(...values: Value[]): Statement
  all<Row>(): Promise<{ results: Row[] }>
}

export interface Database {
  prepare(sql: string): Statement
  /** Runs the statements in one transaction: all of them, or none. */
  batch(statements: Statement[]): Promise<{ results: unknown[] }[]>
}
