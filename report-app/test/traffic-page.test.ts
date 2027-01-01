import { describe, expect, it } from "vitest"

import { trafficPage } from "../src/pages/traffic.ts"
import type { Kind, Limit, Read } from "../src/traffic.ts"
import type { Stored } from "../src/traffic-store.ts"

const HOUR = 3_600_000
const NOW = Date.UTC(2027, 0, 4, 8)
const DAILY: Limit = { requests: 1_000, per: "day" }
const MONTHLY: Limit = { requests: 10_000, per: "month" }
const READ: Read[] = [
  { kind: "site", since: 0, readAt: NOW - HOUR },
  { kind: "worker", since: 0, readAt: NOW - HOUR }
]

const site = (day: string, name: string, requests: number, visits = 0): Stored =>
  ({ day, kind: "site", name, requests, visits })
const worker = (day: string, name: string, requests: number): Stored =>
  ({ day, kind: "worker", name, requests, visits: null })

/** The page of these rows, given as `recent` gives them: the newest day first. */
const made = (rows: ReadonlyArray<Stored>, { reads = READ, limit = DAILY } = {}): string =>
  trafficPage([...rows].sort((a, b) => b.day.localeCompare(a.day) || b.requests - a.requests), reads, limit, NOW).text

const section = (text: string, title: string): string => {
  const found = text.split("<section>").find((each) => each.startsWith(`<h2>${title}</h2>`))
  if (found === undefined) throw new Error(`no section ${title}`)
  return found.split("</section>")[0]!
}

/** The cells of the table's head and rows under a heading, without their tags. */
const cells = (text: string, title: string): string[][] =>
  [...section(text, title).matchAll(/<tr[^>]*>(.*?)<\/tr>/gs)].map(([, row]) =>
    [...row!.matchAll(/<t[hd][^>]*>(.*?)<\/t[hd]>/gs)].map(([, cell]) => cell!.replace(/<[^>]*>/g, "")))

const ROWS: Stored[] = [
  // The first of today, the second of the 31 days.
  site("2027-01-04", "a.example.com", 900, 9),
  site("2027-01-04", "b.example.com", 1, 1),
  site("2027-01-03", "b.example.com", 20, 2),
  site("2026-12-29", "b.example.com", 300, 3), // 6 days back: in the last 7
  site("2026-12-28", "b.example.com", 4_000, 4), // 7 days back: not in the last 7
  worker("2027-01-04", "w-one", 1),
  worker("2027-01-03", "w-two", 20),
  worker("2026-12-29", "w-two", 300),
  worker("2026-12-28", "w-two", 4_000)
]

describe("the traffic page", () => {
  it("shows per site the four periods and the visits, the most requests first", () => {
    expect(cells(made(ROWS), "Sites")).toEqual([
      ["Site", "Today", "Yesterday", "7 days", "31 days", "Visits in 31 days"],
      ["b.example.com", "1", "20", "321", "4,321", "10"],
      ["a.example.com", "900", "–", "900", "900", "9"]
    ])
  })

  it("shows per day, newest first, all Workers' requests and the percentage of a limit per day", () => {
    const rows = [worker("2027-01-03", "w-one", 700), worker("2027-01-03", "w-two", 500),
      worker("2027-01-04", "w-one", 55), site("2027-01-04", "a.example.com", 999)]
    const text = made(rows)
    expect(cells(text, "Use of the limit")).toEqual([
      ["Day (UTC)", "Requests to Workers", "Of the limit"],
      ["2027-01-04", "55", "5%"],
      ["2027-01-03", "1,200", "120%"]
    ])
    expect(text).toContain("The limit is 1,000 requests per day")
    expect(text).not.toContain("This month")
  })

  it("shows for a limit per month no percentage per day, but the month's total and its percentage", () => {
    const rows = [worker("2027-01-04", "w-one", 1_000), worker("2027-01-01", "w-two", 500),
      worker("2026-12-31", "w-one", 7_000)]
    const text = made(rows, { limit: MONTHLY })
    expect(cells(text, "Use of the limit")).toEqual([
      ["Day (UTC)", "Requests to Workers"],
      ["2027-01-04", "1,000"],
      ["2027-01-01", "500"],
      ["2026-12-31", "7,000"]
    ])
    expect(text).toContain("This month: 1,500 requests, 15% of the limit.")
  })

  it("shows no total for a month of which nothing was counted", () => {
    for (const rows of [[], [worker("2026-12-31", "w-one", 7_000)]]) {
      expect(made(rows, { limit: MONTHLY })).not.toContain("This month")
    }
  })

  it("shows per Worker the same four periods", () => {
    expect(cells(made(ROWS), "Workers")).toEqual([
      ["Worker", "Today", "Yesterday", "7 days", "31 days"],
      ["w-two", "–", "20", "320", "4,320"],
      ["w-one", "1", "–", "1", "1"]
    ])
  })

  it("says per kind when it was read, that it is out of date, or that it was not counted yet", () => {
    const of = (site: number | null, worker: number | null): string[] => {
      const read = (kind: Kind, ago: number | null): Read =>
        ({ kind, since: 0, readAt: ago === null ? null : NOW - ago })
      const text = made(ROWS, { reads: [read("site", site), read("worker", worker)] })
      return ["Sites", "Use of the limit", "Workers"].map((title) => /<p>(.*?)<\/p>/s.exec(section(text, title))![1]!)
    }
    const fresh = '<span class="muted">Counted 2027-01-04 05:00 UTC, 3 hours ago.</span>'
    const stale = "<strong>Out of date.</strong> Counted 2027-01-04 04:59 UTC, 3 hours ago."
    const never = "<strong>Not counted yet.</strong>"
    expect(of(3 * HOUR, 3 * HOUR + 1)).toEqual([fresh, stale, stale])
    expect(of(3 * HOUR + 1, 3 * HOUR)).toEqual([stale, fresh, fresh])
    expect(of(null, 3 * HOUR)).toEqual([never, fresh, fresh])
    expect(made([], { reads: [] }).match(/Not counted yet/g)).toHaveLength(3)
  })

  it("says that no requests were counted only of a kind that was read", () => {
    const saying = (kinds: ReadonlyArray<Kind>): string[] => {
      const text = made([], { reads: READ.map((read) => kinds.includes(read.kind) ? read : { ...read, readAt: null }) })
      return ["Sites", "Use of the limit", "Workers"]
        .filter((title) => section(text, title).includes("No requests were counted."))
    }
    expect(saying([])).toEqual([])
    expect(saying(["site"])).toEqual(["Sites"])
    expect(saying(["worker"])).toEqual(["Use of the limit", "Workers"])
    expect(made([], { reads: [] })).not.toContain("No requests were counted.")
  })

  it("does not show a day without rows as 0", () => {
    const text = made([site("2027-01-03", "a.example.com", 5)])
    expect(cells(text, "Sites")[1]).toEqual(["a.example.com", "–", "5", "5", "5", "0"])
    expect(text).toContain('<span class="muted">–</span>')
    expect(section(text, "Workers")).toContain("No requests were counted.")
    expect(section(text, "Use of the limit")).toContain("No requests were counted.")
  })

  it("escapes the names", () => {
    const text = made([site("2027-01-04", "<script>", 1), worker("2027-01-04", "<script>", 1)])
    expect(text).not.toContain("<script>")
    expect(text.match(/&lt;script&gt;/g)).toHaveLength(2)
  })

  it("says that the counts include bots and can be estimates", () => {
    expect(made(ROWS)).toContain("The counts include bots, and can be estimates when there are many.")
  })
})
