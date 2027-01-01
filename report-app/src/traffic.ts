// Which emails about the traffic are due. No clock, database or network, so that each case can be tested.

export type Kind = "site" | "worker"
export const KINDS: ReadonlyArray<Kind> = ["site", "worker"]

export interface Limit {
  readonly requests: number
  readonly per: "day" | "month"
}

/**
 * Cloudflare's free plan: all Workers of the account together. Files that are served without a Worker do not count. On
 * the paid plan this is 10,000,000 per month; a calendar month can differ from Cloudflare's billing period. Before a
 * limit per month, a run must read back to the last successful read: only yesterday and today are read now, so the days
 * of a longer stop would be missing from the month's total.
 */
export const LIMIT: Limit = { requests: 100_000, per: "day" }

/** The percentages of the limit that give an email, the highest first. */
export const LEVELS: ReadonlyArray<number> = [80, 50]

const COUNTED: Readonly<Record<Kind, string>> = { site: "requests per site", worker: "requests to the Workers" }
const DAY = 86_400_000
const UNREAD_AFTER = DAY
const PAGE = "https://report.jrmuller.nl/traffic"

/** The UTC day of a time in milliseconds. */
export const dayOf = (at: number): string => new Date(at).toISOString().slice(0, 10)

/** Yesterday and today, in UTC. Yesterday is read and judged again: its last hours were not counted yet. */
export const daysAt = (now: number): readonly [string, string] => [dayOf(now - DAY), dayOf(now)]

export const periodOf = (day: string, { per }: Limit): string => per === "day" ? day : day.slice(0, 7)

/** The whole percentage of the limit, rounded down so that it never says more than was counted. */
export const percentage = (requests: number, limit: Limit): number => Math.floor(requests * 100 / limit.requests)

export interface Read {
  readonly kind: Kind
  readonly since: number
  readonly readAt: number | null
}

export interface Sent {
  readonly period: string
  readonly notice: string
}

export interface Mail {
  readonly period: string
  /** What is recorded as sent with it: a higher level covers the lower ones. */
  readonly notices: ReadonlyArray<string>
  readonly subject: string
  readonly text: string
}

interface State {
  /** The Workers' requests by period, for the periods of yesterday and today. */
  readonly used: ReadonlyMap<string, number>
  readonly reads: ReadonlyArray<Read>
  readonly sent: ReadonlyArray<Sent>
  readonly now: number
  readonly limit: Limit
}

const mail = (period: string, notices: ReadonlyArray<string>, subject: string, text: string): Mail =>
  ({ period, notices, subject, text: `${text}\n${PAGE}\n` })

export const due = ({ used, reads, sent, now, limit }: State): Mail[] => {
  const was = (period: string, notice: string): boolean =>
    sent.some((each) => each.period === period && each.notice === notice)
  const mails: Mail[] = []
  if (reads.some(({ kind, readAt }) => kind === "worker" && readAt !== null) && !was("", "on")) {
    mails.push(mail("", ["on"], "Traffic warnings are on",
      `You get an email when the traffic reaches ${[...LEVELS].reverse().join("% and ")}% of the limit.`))
  }
  for (const [period, requests] of used) {
    const percent = percentage(requests, limit)
    const reached = LEVELS.filter((level) => percent >= level).map(String)
    if (reached.length === 0 || was(period, reached[0]!)) continue
    mails.push(mail(period, reached.filter((level) => !was(period, level)), `Traffic at ${percent}% of the limit`,
      `The traffic of ${period} (UTC) is at ${percent}% of the limit per ${limit.per}.`))
  }
  const today = dayOf(now)
  const unread = KINDS.filter((kind) =>
    reads.some((read) => read.kind === kind && now - (read.readAt ?? read.since) > UNREAD_AFTER))
  if (unread.length > 0 && !was(today, "unread")) {
    // Only the Workers' requests count towards the limit.
    mails.push(mail(today, ["unread"], "Traffic is not being counted",
      `The ${unread.map((kind) => COUNTED[kind]).join(" and the ")} could not be read for more than 24 hours${
        unread.includes("worker") ? ", so a warning could be missed" : ""}.`))
  }
  return mails
}
