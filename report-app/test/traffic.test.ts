import { describe, expect, it } from "vitest"

import { dayOf, daysAt, due, type Limit, LIMIT, periodOf, type Read, type Sent } from "../src/traffic.ts"

const NOW = Date.parse("2027-01-31T12:00:00Z")
const DAY = 86_400_000
const TODAY = "2027-01-31"
const YESTERDAY = "2027-01-30"
const ON: Sent = { period: "", notice: "on" }
const PAGE = "https://report.jrmuller.nl/traffic"
/** Of these tests, so that another `LIMIT` breaks none of them. */
const DAILY: Limit = { requests: 100_000, per: "day" }

const readAt = (at: number | null, since = NOW - 10 * DAY): Read[] =>
  [{ kind: "site", since, readAt: at }, { kind: "worker", since, readAt: at }]

/** By default both kinds were just read and the first email was sent, so that only the levels can give an email. */
const state = (changes: Partial<Parameters<typeof due>[0]> = {}): Parameters<typeof due>[0] =>
  ({ used: new Map(), reads: readAt(NOW), sent: [ON], now: NOW, limit: DAILY, ...changes })

const today = (requests: number, sent: Sent[] = []) =>
  due(state({ used: new Map([[TODAY, requests]]), sent: [ON, ...sent] }))

describe("the emails about the traffic", () => {
  it("has the limit of the free plan, 100,000 requests a day", () => {
    expect(LIMIT).toEqual({ requests: 100_000, per: "day" })
  })

  it("takes the UTC day just before and just after midnight", () => {
    expect(dayOf(Date.parse("2027-01-31T23:59:59.999Z"))).toBe(TODAY)
    expect(dayOf(Date.parse("2027-02-01T00:00:00.000Z"))).toBe("2027-02-01")
  })

  it("gives nothing below 50%, one notice at 50% and one email with both at 80%", () => {
    expect(today(49_999)).toEqual([])
    expect(today(50_000).map(({ period, notices }) => ({ period, notices })))
      .toEqual([{ period: TODAY, notices: ["50"] }])
    expect(today(79_999).map(({ notices }) => notices)).toEqual([["50"]])
    expect(today(80_000).map(({ notices }) => notices)).toEqual([["80", "50"]])
  })

  it("gives nothing after 80 was sent, and only 80 after 50 was sent", () => {
    expect(today(90_000, [{ period: TODAY, notice: "80" }])).toEqual([])
    expect(today(60_000, [{ period: TODAY, notice: "50" }])).toEqual([])
    expect(today(80_000, [{ period: TODAY, notice: "50" }]).map(({ notices }) => notices)).toEqual([["80"]])
  })

  it("warns about yesterday although today is quiet", () => {
    const mails = due(state({ used: new Map([[YESTERDAY, 120_000], [TODAY, 10]]) }))
    expect(mails.map(({ period }) => period)).toEqual([YESTERDAY])
    expect(mails[0]!.subject).toContain("120%")
    expect(mails[0]!.text).toContain("120%")
  })

  it("gives one email for a month that holds yesterday and today", () => {
    const limit: Limit = { requests: 100, per: "month" }
    const used = new Map(daysAt(NOW).map((day) => [periodOf(day, limit), 60]))
    expect(due(state({ used, limit })).map(({ period }) => period)).toEqual(["2027-01"])
  })

  it("warns when a kind was not read for more than 24 hours, once a day and in one email", () => {
    expect(due(state({ reads: readAt(NOW - DAY) }))).toEqual([])
    const unread = [{ period: TODAY, notices: ["unread"] }]
    for (const reads of [readAt(NOW - DAY - 1), readAt(null, NOW - DAY - 1)]) {
      expect(due(state({ reads })).map(({ period, notices }) => ({ period, notices }))).toEqual(unread)
    }
    expect(due(state({ reads: readAt(null, NOW - DAY) }))).toEqual([])
    expect(due(state({ reads: readAt(NOW - DAY - 1), sent: [ON, { period: TODAY, notice: "unread" }] }))).toEqual([])
  })

  it("says which kind was not read, and of the Workers also that a warning could be missed", () => {
    const old = NOW - DAY - 1
    const unread = (site: number, worker: number) => due(state({ reads: [
      { kind: "site", since: NOW - 10 * DAY, readAt: site }, { kind: "worker", since: NOW - 10 * DAY, readAt: worker }
    ] }))
    const mail = (text: string) => [{
      period: TODAY, notices: ["unread"], subject: "Traffic is not being counted", text: `${text}\n${PAGE}\n`
    }]
    expect(unread(old, NOW)).toEqual(mail("The requests per site could not be read for more than 24 hours."))
    expect(unread(NOW, old)).toEqual(mail(
      "The requests to the Workers could not be read for more than 24 hours, so a warning could be missed."))
    expect(unread(old, old)).toEqual(mail("The requests per site and the requests to the Workers could not be read " +
      "for more than 24 hours, so a warning could be missed."))
  })

  it("says once that the warnings are on, after the first read of the Workers", () => {
    const first = due(state({ sent: [] }))
    expect(first.map(({ period, notices }) => ({ period, notices }))).toEqual([{ period: "", notices: ["on"] }])
    expect(first[0]!.text).toContain("50% and 80%")
    expect(due(state())).toEqual([])
    const siteOnly: Read[] = [{ kind: "site", since: NOW, readAt: NOW }, { kind: "worker", since: NOW, readAt: null }]
    expect(due(state({ sent: [], reads: siteOnly }))).toEqual([])
  })

  it("gives the first email and those of a level their exact words, with the page and no site or Worker", () => {
    const used = new Map([[YESTERDAY, 120_000], [TODAY, 50_999]])
    // The sites were not read, so that the email about it is due in the same run.
    const reads: Read[] = [{ kind: "site", since: 0, readAt: NOW - DAY - 1 }, { kind: "worker", since: 0, readAt: NOW }]
    expect(due(state({ used, reads, sent: [] })).map(({ subject, text }) => [subject, text])).toEqual([
      ["Traffic warnings are on", `You get an email when the traffic reaches 50% and 80% of the limit.\n${PAGE}\n`],
      ["Traffic at 120% of the limit", `The traffic of 2027-01-30 (UTC) is at 120% of the limit per day.\n${PAGE}\n`],
      ["Traffic at 50% of the limit", `The traffic of 2027-01-31 (UTC) is at 50% of the limit per day.\n${PAGE}\n`],
      ["Traffic is not being counted", `The requests per site could not be read for more than 24 hours.\n${PAGE}\n`]
    ])
  })
})
