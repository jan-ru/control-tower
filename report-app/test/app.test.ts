import { readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"

import { show } from "../src/app.ts"
import type { Database } from "../src/database.ts"
import type { Report } from "../src/report.ts"
import { keep } from "../src/store.ts"
import { save } from "../src/traffic-store.ts"
import { sqlite } from "./sqlite.ts"

const NOW = Date.UTC(2027, 0, 4, 8)
const ORIGIN = "https://report.example.com"
const LIST = [
  { repo: "jan-ru/example", id: 1, defaultBranch: "main" },
  { repo: "jan-ru/.github", id: 2, defaultBranch: "main" },
  { repo: "jan-ru/other", id: 3, defaultBranch: "main" }
]
const EXAMPLE = JSON.parse(
  readFileSync(new URL("../../examples/report/valid/full.json", import.meta.url), "utf8")) as Report

/** A database with the example as the report of the first two repositories; the third never reported. */
const filled = async (): Promise<Database> => {
  const db = sqlite()
  for (const repositoryId of [1, 2]) {
    await keep(db, { repositoryId, runId: 1, runAttempt: 1, receivedAt: NOW - 3 * 3_600_000,
      report: JSON.stringify(EXAMPLE) }, [1, 2, 3])
  }
  return db
}

/** A database that must not be used. */
const untouchable: Database = {
  prepare: () => { throw new Error("prepare secret-value") },
  batch: () => { throw new Error("batch secret-value") }
}

const ask = async (path: string, { method = "GET", db, allowed = true, ...rest }: {
  method?: string; db?: Database; allowed?: boolean; headers?: Record<string, string>
} = {}) => {
  const lines: string[] = []
  const response = await show(new Request(`${ORIGIN}${path}`, { method, ...rest }), {
    db: db ?? await filled(),
    listed: LIST,
    allowed: async () => allowed,
    now: () => NOW,
    log: (line) => { lines.push(line) }
  })
  return { status: response.status, headers: response.headers, text: await response.text(), lines }
}

const heading = (text: string): string | undefined => /<h1>(.*?)<\/h1>/s.exec(text)?.[1]

const digest = async (text: string): Promise<string> =>
  Buffer.from(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text))).toString("base64")

describe("the app", () => {
  it("answers login to every path and method of who is not logged in, and leaves the database alone", async () => {
    for (const path of ["/", "/traffic", "/jan-ru/example", "/jan-ru/unknown", "/favicon.ico", "/%"]) {
      for (const method of ["GET", "POST", "PUT", "DELETE", "OPTIONS"]) {
        const { status, text } = await ask(path, { method, db: untouchable, allowed: false })
        expect([status, text], `${method} ${path}`).toEqual([403, "login\n"])
      }
    }
    expect(await ask("/", { method: "HEAD", db: untouchable, allowed: false })).toMatchObject({ status: 403, text: "" })
  })

  it("answers only GET and HEAD, and names them", async () => {
    for (const method of ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"]) {
      const { status, headers } = await ask("/", { method, db: untouchable })
      expect([status, headers.get("allow")]).toEqual([405, "GET, HEAD"])
    }
  })

  it("answers HEAD as GET, without the page", async () => {
    for (const path of ["/", "/traffic", "/jan-ru/example", "/unknown"]) {
      const [get, head] = [await ask(path), await ask(path, { method: "HEAD" })]
      expect(head.text).toBe("")
      expect(head.status).toBe(get.status)
      expect([...head.headers]).toEqual([...get.headers])
    }
  })

  it("shows the overview at the root, with every listed repository", async () => {
    const { status, text } = await ask("/")
    expect(status).toBe(200)
    expect(heading(text)).toBe("Repository reports")
    for (const { repo } of LIST) expect(text).toContain(`<a href="/${repo}">${repo}</a>`)
  })

  it("links from the overview to the traffic", async () => {
    expect((await ask("/")).text).toContain('<a href="/traffic">Traffic of the sites</a>')
  })

  it("shows the traffic of the last 31 days, today included", async () => {
    const db = sqlite()
    const counts = ["2027-01-04", "2026-12-05", "2026-12-04"].map((day, index) =>
      ({ day, name: "a.example.com", requests: 10 ** index, visits: 0 }))
    await save(db, "site", counts, NOW)
    const { status, text } = await ask("/traffic", { db })
    expect([status, heading(text)]).toEqual([200, "Traffic"])
    expect(text).toContain("<td>11</td>")
    expect(text).not.toContain("<td>111</td>")
  })

  it("shows the page of a listed repository, also one whose name starts with a dot", async () => {
    for (const repo of ["jan-ru/example", "jan-ru/.github"]) {
      const { status, text } = await ask(`/${repo}`)
      expect([status, heading(text)]).toEqual([200, repo])
      expect(text).toContain("GHSA-aaaa-bbbb-cccc")
    }
  })

  it("shows a page for a listed repository that never reported", async () => {
    const { status, text } = await ask("/jan-ru/other")
    expect(status).toBe(200)
    expect(text).toContain("No report has arrived yet")
    expect(text).not.toContain("Nothing to report")
  })

  it("answers not found for any other path, encoded or not, and leaves the database alone", async () => {
    const paths = [
      "/jan-ru/unknown", "/jan-ru", "/example", "/jan-ru/example/", "/jan-ru/example/x", "//jan-ru/example",
      "/JAN-RU/example", "/jan-ru%2Fexample", "/jan-ru/%65xample", "/jan-ru/%2Egithub", "/%", "/%ff",
      "/jan-ru/%3Cscript%3E", "/favicon.ico", "/index.html", "/constructor"
    ]
    for (const path of paths) {
      const { status, text } = await ask(path, { db: untouchable })
      expect([status, heading(text)], path).toEqual([404, "Page not found"])
    }
  })

  it("answers an unexpected failure with a short page that does not name it", async () => {
    for (const path of ["/", "/traffic", "/jan-ru/example"]) {
      const { status, text, lines } = await ask(path, { db: untouchable })
      expect([status, heading(text)]).toEqual([500, "Something went wrong"])
      expect(text + lines.join()).not.toMatch(/secret-value|prepare/)
    }
  })

  it("answers an unexpected failure of the login's check without a page's data", async () => {
    const lines: string[] = []
    const response = await show(new Request(`${ORIGIN}/`), {
      db: untouchable, listed: LIST, now: () => NOW, log: (line) => { lines.push(line) },
      allowed: async () => { throw new Error("secret-value") }
    })
    expect(response.status).toBe(500)
    expect(await response.text() + lines.join()).not.toContain("secret-value")
  })

  it("sends the protecting headers with every answer, with the hash of the style in the page", async () => {
    const style = /<style>(.*?)<\/style>/s.exec((await ask("/")).text)![1]!
    const answers = [
      await ask("/"),
      await ask("/jan-ru/example"),
      await ask("/", { method: "HEAD" }),
      await ask("/unknown"),
      await ask("/", { method: "POST" }),
      await ask("/", { db: untouchable }),
      await ask("/", { allowed: false }),
      await ask("/traffic")
    ]
    expect(answers.map(({ status }) => status)).toEqual([200, 200, 200, 404, 405, 500, 403, 200])
    for (const { headers, text } of answers) {
      expect(Object.fromEntries(headers)).toMatchObject({
        "content-security-policy": `default-src 'none'; style-src 'sha256-${await digest(style)}'; img-src data:; ` +
          "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
        "referrer-policy": "no-referrer",
        "strict-transport-security": "max-age=31536000",
        "cross-origin-opener-policy": "same-origin"
      })
      for (const [, found] of text.matchAll(/<style>(.*?)<\/style>/gs)) expect(found).toBe(style)
      expect(text).not.toMatch(/ style=|<script|<img|@import|url\(/)
    }
    expect(answers[0]!.headers.get("content-type")).toBe("text/html; charset=utf-8")
    expect(answers[6]!.headers.get("content-type")).toBe("text/plain; charset=utf-8")
  })

  it("only reads: every statement is a SELECT, and it runs no batch", async () => {
    const db = await filled()
    const statements: string[] = []
    const watched: Database = {
      prepare: (sql) => {
        statements.push(sql)
        return db.prepare(sql)
      },
      batch: untouchable.batch
    }
    for (const path of ["/", "/traffic", ...LIST.map(({ repo }) => `/${repo}`), "/unknown"]) {
      for (const method of ["GET", "HEAD", "POST"]) {
        expect((await ask(path, { method, db: watched })).status).not.toBe(500)
      }
    }
    expect(statements).toHaveLength(12) // overview, 3 repositories, 2 for traffic; each by GET and HEAD
    for (const sql of statements) expect(sql).toMatch(/^SELECT /)
  })

  it("logs one line per request, with the time, the status and the word", async () => {
    const at = new Date(NOW).toISOString()
    const logged = async (...of: Parameters<typeof ask>) => (await ask(...of)).lines
    const line = (status: number, word: string) => [JSON.stringify({ at, status, word })]
    expect(await logged("/")).toEqual(line(200, "overview"))
    expect(await logged("/jan-ru/example")).toEqual(line(200, "repository"))
    expect(await logged("/traffic")).toEqual(line(200, "traffic"))
    expect(await logged("/secret-path?secret=1")).toEqual(line(404, "not-found"))
    expect(await logged("/", { method: "POST" })).toEqual(line(405, "method"))
    expect(await logged("/", { db: untouchable })).toEqual(line(500, "error"))
    expect(await logged("/secret-path", { allowed: false, headers: { "Cf-Access-Jwt-Assertion": "secret" } }))
      .toEqual(line(403, "login"))
  })

  it("puts no value of a request in a refusal", async () => {
    for (const allowed of [true, false]) {
      const { text } = await ask("/secret-path?secret=1", { allowed, headers: { "x-example": "secret" } })
      expect(text).not.toContain("secret")
    }
  })
})
