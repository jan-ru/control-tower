// The counts per site and per Worker, from Cloudflare's GraphQL Analytics API. It is asked for totals only.
import { siteOf } from "../sites.ts"
import type { Kind } from "../traffic.ts"
import type { Count } from "../traffic-store.ts"

const API = "https://api.cloudflare.com/client/v4/graphql"
const MOST = 1_000

const QUERIES: Readonly<Record<Kind, string>> = {
  site: `query ($id: string, $from: string, $to: string) { viewer { scope: zones(filter: { zoneTag: $id }) {
    rows: httpRequestsAdaptiveGroups(limit: ${MOST}, orderBy: [count_DESC],
      filter: { datetime_geq: $from, datetime_lt: $to, requestSource: "eyeball" }) {
      count sum { visits } dimensions { name: clientRequestHTTPHost } } } } }`,
  worker: `query ($id: string, $from: string, $to: string) { viewer { scope: accounts(filter: { accountTag: $id }) {
    rows: workersInvocationsAdaptive(limit: ${MOST}, filter: { datetime_geq: $from, datetime_lt: $to }) {
      sum { requests } dimensions { name: scriptName } } } } }`
}

interface Settings {
  readonly token: string
  readonly account: string
  readonly zone: string
  /** The addresses that are counted by name. */
  readonly sites: ReadonlyArray<string>
  readonly fetch: (input: string, init: RequestInit) => Promise<Response>
}

interface Row {
  readonly count?: unknown
  readonly sum?: { readonly visits?: unknown; readonly requests?: unknown }
  readonly dimensions?: { readonly name?: unknown }
}

interface Answer {
  readonly errors?: ReadonlyArray<unknown> | null
  readonly data?: { readonly viewer?: { readonly scope?: ReadonlyArray<{ readonly rows?: ReadonlyArray<Row> }> } } | null
}

const whole = (value: unknown): number => {
  if (!Number.isSafeInteger(value) || (value as number) < 0) throw new Error("counts: not a count")
  return value as number
}

/** Reads one kind for one UTC day. Throws whenever the answer does not say how much traffic there was: that is not 0. */
export const counter = ({ token, account, zone, sites, fetch }: Settings) =>
  async (kind: Kind, day: string): Promise<Count[]> => {
    const from = `${day}T00:00:00Z`
    const to = new Date(Date.parse(from) + 86_400_000).toISOString().replace(".000Z", "Z")
    const response = await fetch(API, {
      method: "POST",
      headers: { authorization: `Bearer ${token}`, "content-type": "application/json" },
      body: JSON.stringify({ query: QUERIES[kind], variables: { id: kind === "site" ? zone : account, from, to } }),
      signal: AbortSignal.timeout(20_000)
    })
    if (!response.ok) throw new Error("counts: refused")
    let answer: Answer | null
    try {
      answer = await response.json() as Answer | null
    } catch {
      throw new Error("counts: not JSON") // the parser's own message can quote the answer
    }
    if ((answer?.errors ?? []).length > 0) throw new Error("counts: errors")
    const rows = answer?.data?.viewer?.scope?.[0]?.rows // no zone or account: the token may not read it
    if (!Array.isArray(rows)) throw new Error("counts: no answer")
    if (rows.length >= MOST) throw new Error("counts: too many")
    const counts = new Map<string, Count>()
    for (const { count, sum, dimensions } of rows as Row[]) {
      const given = dimensions?.name
      if (typeof given !== "string") throw new Error("counts: no name")
      const name = kind === "site" ? siteOf(given, sites) : given
      const before = counts.get(name)
      counts.set(name, {
        day,
        name,
        requests: (before?.requests ?? 0) + whole(kind === "site" ? count : sum?.requests),
        visits: kind === "site" ? (before?.visits ?? 0) + whole(sum?.visits) : null
      })
    }
    return [...counts.values()]
  }
