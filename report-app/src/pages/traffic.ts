import { type Content, type Html, html } from "../html.ts"
import { dayOf, type Kind, type Limit, percentage, type Read } from "../traffic.ts"
import type { Stored } from "../traffic-store.ts"
import { ago, muted, number, page, section, table, time } from "./layout.ts"

const HOUR = 3_600_000
const DAY = 24 * HOUR
const OUT_OF_DATE = 3 * HOUR
/** How many days the page shows, today included. */
export const SHOWN = 31

const total = (rows: ReadonlyArray<Stored>): number => rows.reduce((sum, { requests }) => sum + requests, 0)

/** The sum, or a dash when nothing was counted: that is not 0. */
const counted = (rows: ReadonlyArray<Stored>): Content => rows.length === 0 ? muted("–") : number(total(rows))

const readAt = (reads: ReadonlyArray<Read>, kind: Kind): number | null =>
  reads.find((read) => read.kind === kind)?.readAt ?? null

/** Of a kind that was never read it is not known whether there were requests; its freshness says so. */
const none = (reads: ReadonlyArray<Read>, kind: Kind): Content =>
  readAt(reads, kind) === null ? undefined : html`<p>No requests were counted.</p>`

const freshness = (reads: ReadonlyArray<Read>, kind: Kind, now: number): Html => {
  const at = readAt(reads, kind)
  if (at === null) return html`<p><strong>Not counted yet.</strong></p>\n`
  const text = `Counted ${time(at)}, ${ago(at, now)}.`
  return now - at > OUT_OF_DATE ? html`<p><strong>Out of date.</strong> ${text}</p>\n` : html`<p>${muted(text)}</p>\n`
}

const perName = (
  rows: ReadonlyArray<Stored>, reads: ReadonlyArray<Read>, kind: Kind, title: string, now: number
): Content => {
  const of = Map.groupBy(rows.filter((row) => row.kind === kind), ({ name }) => name)
  const since = (own: ReadonlyArray<Stored>, days: number): Stored[] =>
    own.filter(({ day }) => day >= dayOf(now - (days - 1) * DAY))
  const names = [...of].sort(([a, first], [b, second]) => total(second) - total(first) || (a < b ? -1 : 1))
  if (names.length === 0) return none(reads, kind)
  return table(title, [
    { title, kind: "name" }, { title: "Today" }, { title: "Yesterday" }, { title: "7 days" }, { title: `${SHOWN} days` },
    ...(kind === "site" ? [{ title: `Visits in ${SHOWN} days` }] : [])
  ], names.map(([name, own]) => [
    name,
    counted(own.filter(({ day }) => day === dayOf(now))),
    counted(own.filter(({ day }) => day === dayOf(now - DAY))),
    counted(since(own, 7)),
    counted(own),
    ...(kind === "site" ? [number(own.reduce((sum, { visits }) => sum + (visits ?? 0), 0))] : [])
  ]))
}

const use = (rows: ReadonlyArray<Stored>, reads: ReadonlyArray<Read>, limit: Limit, now: number): Content => {
  const days = [...Map.groupBy(rows.filter(({ kind }) => kind === "worker"), ({ day }) => day)]
  const of = (requests: number): string => `${percentage(requests, limit)}%`
  const month = dayOf(now).slice(0, 7)
  const monthly = days.filter(([day]) => day.startsWith(month)).flatMap(([, own]) => own)
  return [
    html`<p>The limit is ${number(limit.requests)} requests per ${limit.per}, for all Workers together. Sites that are
files only do not count towards it.</p>\n`,
    // No line for a month without rows: that is not 0.
    limit.per === "month" && monthly.length > 0
      ? html`<p>This month: ${number(total(monthly))} requests, ${of(total(monthly))} of the limit.</p>\n`
      : undefined,
    days.length === 0 ? none(reads, "worker") : table("Use of the limit",
      [{ title: "Day (UTC)" }, { title: "Requests to Workers" }, ...(limit.per === "day" ? [{ title: "Of the limit" }] : [])],
      days.map(([day, own]) => [day, number(total(own)), ...(limit.per === "day" ? [of(total(own))] : [])]))
  ]
}

/** The traffic of the last days. `rows` are those of `SHOWN` days, the newest day first. */
export const trafficPage = (rows: ReadonlyArray<Stored>, reads: ReadonlyArray<Read>, limit: Limit, now: number): Html =>
  page("Traffic", [
    html`<p><a href="/">All repositories</a></p>
<p class="muted">As of ${time(now)}. The counts include bots, and can be estimates when there are many.</p>\n`,
    section("Sites", [freshness(reads, "site", now), perName(rows, reads, "site", "Site", now)]),
    section("Use of the limit", [freshness(reads, "worker", now), use(rows, reads, limit, now)]),
    section("Workers", [freshness(reads, "worker", now), perName(rows, reads, "worker", "Worker", now)])
  ])
