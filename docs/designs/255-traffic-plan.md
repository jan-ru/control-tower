# Traffic counts and warnings: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task.

**Goal:** the report app shows requests per site and per Worker, and the owner gets an email near the limit.

**Architecture:** a third Worker, `traffic.js`, started hourly by a timer and without an address, reads Cloudflare's counts,
stores them in the app's D1 database and sends the emails that a pure function says are due. The app gets a read-only page.

**Tech stack:** TypeScript on Cloudflare Workers, D1 (SQLite), Vitest, Node 26, pnpm.

**Spec:** `docs/designs/255-traffic.md`

## Global Constraints

- Limit: 100,000 requests a day for all Workers together. Levels: 80 and 50 percent. Out of date after 3 hours. Unread
  warning after 24 hours. Rows kept 400 days. The page shows 31 days. All days are UTC.
- Not read is never 0. The two kinds of counts are read apart; one failure never stops the other, or the emails.
- An email names no site, Worker or repository. No address, token, id, count or error text in a log line: fixed words only.
- No runtime dependency. No `toLocale*` or `Intl` (a test forbids them in built files). Cloudflare-specific code lives in
  `src/cloudflare/` and `src/workers/`.
- The app only runs `SELECT`, never `batch`. Migrations only add: never change `0001_reports.sql`.
- Made-up data in tests: `example.com` names, invented numbers. No real host, account id or email address.
- Style of the code: as the files beside it (no semicolons, two spaces, short doc comments, plain English).
- Work in `report-app/`; check with `pnpm check`. Commits end with
  `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`. Never `--no-verify`. Do not push.

---

### Task 1: The stored counts and the decision which emails are due

**Files:**
- Create: `report-app/migrations/0002_traffic.sql`, `report-app/src/traffic.ts`, `report-app/src/traffic-store.ts`
- Modify: `report-app/test/bundle.test.ts` (the migrations in the list of built files)
- Test: `report-app/test/traffic.test.ts`, `report-app/test/traffic-store.test.ts`

**Interfaces:**
- Consumes: `Database` from `src/database.ts` (`prepare(sql).bind(...).all<Row>()`, `batch(statements)`), `sqlite()` from
  `test/sqlite.ts`.
- Produces: everything exported below, with these names.

- [ ] **Step 1: the migration**

```sql
-- The requests per site and per Worker, and the emails about them (docs/adr/0054-traffic-counts-and-warnings.md).
CREATE TABLE traffic (
  day      TEXT NOT NULL,    -- UTC, 2027-01-31
  kind     TEXT NOT NULL CHECK (kind IN ('site', 'worker')),
  name     TEXT NOT NULL,    -- the host, or the Worker's name
  requests INTEGER NOT NULL,
  visits   INTEGER,          -- of a site only
  PRIMARY KEY (day, kind, name)
) STRICT;

CREATE TABLE traffic_reads (
  kind    TEXT PRIMARY KEY CHECK (kind IN ('site', 'worker')),
  since   INTEGER NOT NULL,  -- the first try, milliseconds
  read_at INTEGER            -- the last read that succeeded, milliseconds; NULL before the first
) STRICT;

CREATE TABLE traffic_notices (
  period  TEXT NOT NULL,     -- the day or month it is about; empty for the first email
  notice  TEXT NOT NULL,     -- '80', '50', 'unread' or 'on'
  sent_at INTEGER NOT NULL,  -- milliseconds
  PRIMARY KEY (period, notice)
) STRICT;
```

- [ ] **Step 2: failing tests for `src/traffic.ts`** in `test/traffic.test.ts`. One `it` for each:
  - `dayOf` gives the UTC day just before and just after midnight.
  - below 50% nothing is due; at exactly 50,000 a notice `["50"]`; at exactly 80,000 one mail with notices `["80", "50"]`.
  - with `80` sent nothing more is due for that period; with `50` sent and 80% reached, `["80"]` only.
  - yesterday at 120,000 and today at 10 gives one mail for yesterday with "120%".
  - a limit per month sums a period `2027-01`, and yesterday and today in one month give one mail, not two.
  - not read for exactly 24 hours: nothing; 1 ms more: notice `unread` with the day of now as the period; also when
    `readAt` is null and `since` is that old; when it was sent today: nothing; both kinds unread: one mail.
  - the first successful read of the Workers gives `{ period: "", notices: ["on"] }`, once; not while `readAt` is null.
  - no mail's subject or text holds a name: assert that each text matches
    `/^[^]*https:\/\/report\.jrmuller\.nl\/traffic\n$/` and holds neither "site" names nor "worker" names that were given.

- [ ] **Step 3: run `pnpm exec vitest run test/traffic.test.ts`; expect failure: module not found.**

- [ ] **Step 4: `src/traffic.ts`**

```ts
// Which emails about the traffic are due. No clock, database or network, so that each case can be tested.

export type Kind = "site" | "worker"
export const KINDS: ReadonlyArray<Kind> = ["site", "worker"]

export interface Limit {
  readonly requests: number
  readonly per: "day" | "month"
}

/**
 * Cloudflare's free plan: all Workers of the account together. Files that are served without a Worker do not count. On
 * the paid plan this is 10,000,000 per month; a calendar month can differ from Cloudflare's billing period.
 */
export const LIMIT: Limit = { requests: 100_000, per: "day" }

/** The percentages of the limit that give an email, the highest first. */
export const LEVELS: ReadonlyArray<number> = [80, 50]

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
  if (reads.some(({ since, readAt }) => now - (readAt ?? since) > UNREAD_AFTER) && !was(today, "unread")) {
    mails.push(mail(today, ["unread"], "Traffic is not being counted",
      "The traffic could not be read for more than 24 hours, so a warning could be missed."))
  }
  return mails
}
```

- [ ] **Step 5: run the test; expect pass.**

- [ ] **Step 6: failing tests for `src/traffic-store.ts`** in `test/traffic-store.test.ts`. One `it` for each:
  - `begin` records `since` once for both kinds; a second call later changes nothing.
  - `save` stores counts, replaces those of the same day, kind and name, and sets `read_at` of its own kind only.
  - `save` runs at most 3 statements, also for 40 counts.
  - `save` with no counts still sets `read_at` (a read that found no traffic is a read).
  - `save` deletes rows of more than 400 days before today and keeps the one of exactly 400 days.
  - `usedIn` sums the Workers only, for a day and for a month, and gives 0 for a period without rows.
  - `record` then `notices` gives back what was sent; recording the same again does not throw.
  - `recent` gives the rows from the given day on, newest day first, then the most requests first, then by name.

- [ ] **Step 7: `src/traffic-store.ts`**

```ts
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
    // One statement for all: the free plan gives a run 50 queries.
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
```

- [ ] **Step 8:** in `test/bundle.test.ts` add `"migrations/0002_traffic.sql"` to the expected files, in sorted order.
- [ ] **Step 9:** `pnpm check` passes. Commit: `feat(report-app): store the traffic counts and decide which emails are due (#255)`.

---

### Task 2: The Worker that reads the counts and sends the emails

**Files:**
- Create: `report-app/src/cloudflare/counts.ts`, `report-app/src/mail.ts`, `report-app/src/count-traffic.ts`,
  `report-app/src/workers/traffic.ts`
- Modify: `report-app/build.ts` (entry points and the two comments that say "two Workers"), `report-app/test/bundle.test.ts`
- Test: `report-app/test/counts.test.ts`, `report-app/test/count-traffic.test.ts`

**Interfaces:**
- Consumes (Task 1): from `src/traffic.ts`: `Kind`, `KINDS`, `LIMIT`, `Limit`, `Mail`, `daysAt`, `dayOf`, `due`,
  `periodOf`; from `src/traffic-store.ts`: `Count`, `begin`, `save`, `usedIn`, `reads`, `notices`, `record`.
- Produces: `counter(settings): (kind: Kind, day: string) => Promise<Count[]>`; `mailer(binding, from, to): Send`;
  `countTraffic(deps): Promise<void>`; the built file `dist/traffic.js`, which reads the settings `DB`, `EMAIL`,
  `MAIL_FROM`, `MAIL_TO`, `COUNTS_TOKEN`, `ACCOUNT_ID`, `ZONE_ID`.

- [ ] **Step 1: failing tests for the counts** in `test/counts.test.ts`, with a stand-in `fetch` that records requests:
  - a site answer and a Worker answer become `Count`s (`visits` is null for a Worker); two rows of one name are summed.
  - the request is a POST to `https://api.cloudflare.com/client/v4/graphql`, with the token only in the `authorization`
    header, the zone or the account in the variables, and a range from the day's midnight to the next, also over a month's
    end.
  - these are refused (rejects): HTTP 403; 200 with a non-empty `errors`; `zones: []`; `accounts: []`; no `data`; a count
    that is negative, a text or missing; a body that is not JSON. None gives `[]`.
  - `zones: [{ httpRequestsAdaptiveGroups: [] }]` gives `[]`: no traffic.
  - a full page of 1,000 rows is refused, because more could be missing.
  - a rejection's message holds no token and nothing from the answer.

- [ ] **Step 2: `src/cloudflare/counts.ts`**

```ts
// The counts per site and per Worker, from Cloudflare's GraphQL Analytics API. It is asked for totals only.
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
export const counter = ({ token, account, zone, fetch }: Settings) =>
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
      const name = dimensions?.name
      if (typeof name !== "string") throw new Error("counts: no name")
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
```

- [ ] **Step 3: `src/mail.ts`** (#233 uses it too)

```ts
// Sending a short email to the owner. Only the binding is Cloudflare's; its addresses are settings, never in the code.

export interface Binding {
  send(message: { from: string; to: string; subject: string; text: string }): Promise<unknown>
}

export type Send = (subject: string, text: string) => Promise<void>

export const mailer = (binding: Binding, from: string, to: string): Send => async (subject, text) => {
  await binding.send({ from, to, subject, text })
}
```

- [ ] **Step 4: failing tests for the run** in `test/count-traffic.test.ts`, with `sqlite()`, a stand-in `read` and `send`:
  - both kinds are read for yesterday and today and stored.
  - the sites fail: the Workers are still stored and a level is still emailed; and the other way round nothing of the
    sites is lost. One log line has the word `site-not-read` or `worker-not-read`.
  - when one of the two days fails, nothing of that kind is stored and its `read_at` stays.
  - a mail that fails is not recorded, is logged as `mail-failed`, does not stop the next mail, and is sent by the next run.
  - a second run in the same hour sends nothing again.
  - a run that counts 120,000 for yesterday sends the warning for yesterday.
  - each log line is JSON with exactly `at` and `word`, and holds no name, number of requests or error text.
  - a database that fails gives the log word `error` and a rejection that holds no text of the database's error.

- [ ] **Step 5: `src/count-traffic.ts`**

```ts
// One run of the hourly count: read, store, and send what is due. What fails is logged as a fixed word.
import type { Database } from "./database.ts"
import type { Send } from "./mail.ts"
import { daysAt, dayOf, due, type Kind, KINDS, type Limit, periodOf } from "./traffic.ts"
import { begin, type Count, notices, reads, record, save, usedIn } from "./traffic-store.ts"

interface Run {
  readonly db: Database
  readonly read: (kind: Kind, day: string) => Promise<Count[]>
  readonly send: Send
  readonly limit: Limit
  /** The time in milliseconds. */
  readonly now: () => number
  readonly log: (line: string) => void
}

export const countTraffic = async ({ db, read, send, limit, now, log }: Run): Promise<void> => {
  const at = now(), days = daysAt(at)
  const say = (word: string): void => log(JSON.stringify({ at: new Date(at).toISOString(), word }))
  try {
    await begin(db, at)
    for (const kind of KINDS) {
      let counts: Count[]
      try {
        counts = (await Promise.all(days.map((day) => read(kind, day)))).flat()
      } catch {
        say(`${kind}-not-read`)
        continue
      }
      await save(db, kind, counts, at)
    }
    const periods = [...new Set(days.map((day) => periodOf(day, limit)))]
    const used = new Map<string, number>()
    for (const period of periods) used.set(period, await usedIn(db, period))
    const sent = await notices(db, ["", dayOf(at), ...periods])
    for (const mail of due({ used, reads: await reads(db), sent, now: at, limit })) {
      try {
        await send(mail.subject, mail.text)
      } catch {
        say("mail-failed") // not recorded, so the next run tries again
        continue
      }
      await record(db, mail, at)
    }
  } catch {
    say("error")
    throw new Error("the traffic was not counted") // so that Cloudflare shows the run as failed
  }
  say("done")
}
```

- [ ] **Step 6: `src/workers/traffic.ts`**

```ts
// The hourly count as a Cloudflare Worker. It has no `fetch`, so it answers no request.
import { counter } from "../cloudflare/counts.ts"
import { countTraffic } from "../count-traffic.ts"
import type { Database } from "../database.ts"
import { type Binding, mailer } from "../mail.ts"
import { LIMIT } from "../traffic.ts"

interface Env {
  readonly DB: Database
  readonly EMAIL: Binding
  readonly MAIL_FROM: string
  readonly MAIL_TO: string
  readonly COUNTS_TOKEN: string
  readonly ACCOUNT_ID: string
  readonly ZONE_ID: string
}

export default {
  scheduled: (_event: unknown, env: Env): Promise<void> => countTraffic({
    db: env.DB,
    read: counter({
      token: env.COUNTS_TOKEN, account: env.ACCOUNT_ID, zone: env.ZONE_ID, fetch: (input, init) => fetch(input, init)
    }),
    send: mailer(env.EMAIL, env.MAIL_FROM, env.MAIL_TO),
    limit: LIMIT,
    now: () => Date.now(),
    log: (line) => console.log(line)
  })
}
```

- [ ] **Step 7:** add `"src/workers/traffic.ts"` to `entryPoints` in `build.ts`; its comments say "three Workers".
- [ ] **Step 8: `test/bundle.test.ts`:** `traffic.js` is in the list of built files and in the checks for code made from
  text, other modules and locales. The checks that call `fetch` stay for `receiver.js` and `app.js`. New tests: `traffic.js`
  has a default export with `scheduled` and without `fetch`; it reads exactly the seven settings named above (the `Proxy`
  as in the existing test, `scheduled` called with it, its rejection expected, and `fetch` stubbed so that nothing leaves
  the machine); `app.js` holds no `INSERT`, `DELETE`, `UPDATE`, `api.cloudflare.com` or `COUNTS_TOKEN`; `receiver.js` holds
  none of the last two.
- [ ] **Step 9:** `pnpm check` passes. Commit: `feat(report-app): an hourly Worker counts the traffic and warns by email (#255)`.

---

### Task 3: The page

**Files:**
- Create: `report-app/src/pages/traffic.ts`
- Modify: `report-app/src/app.ts` (route, log word), `report-app/src/pages/overview.ts` (a link)
- Test: `report-app/test/traffic-page.test.ts`, `report-app/test/app.test.ts`, `report-app/test/pages.test.ts` if it
  compares the overview's text

**Interfaces:**
- Consumes: `recent(db, from)`, `reads(db)`, `Stored` from `src/traffic-store.ts`; `Read`, `LIMIT`, `Limit`, `dayOf`,
  `percentage` from `src/traffic.ts`; `page`, `section`, `table`, `muted`, `number`, `time`, `ago` from `src/pages/layout.ts`.
- Produces: `trafficPage(rows, reads, limit, now): Html`, and `GET /traffic` with the log word `traffic`.

- [ ] **Step 1: failing tests.** `test/traffic-page.test.ts`, one `it` for each:
  - per site: today, yesterday, the last 7 days and the last 31 days (today included in both), with its visits over 31 days;
    the site with the most requests over 31 days first.
  - per day, newest first: the requests to all Workers, and for a limit per day the percentage of it, "120%" also above it.
  - for a limit per month no percentage per day is shown, but the month's total and its percentage are.
  - per Worker the same four periods.
  - a kind read 3 hours ago is not marked; 1 ms longer says "Out of date"; never read says "Not counted yet".
  - a day without rows is not shown as 0: a site that has no row for today shows "–".
  - names are escaped (`<script>`).
  - it says that the counts include bots and can be estimates.

  In `test/app.test.ts`: `/traffic` answers 200 with the heading "Traffic" and logs `traffic`; it is added to the lists of
  paths in the tests for the login, for HEAD, for the failure page and for "only reads" (the expected number of statements
  becomes 12: two more, each by GET and HEAD); the overview links to `/traffic`.

- [ ] **Step 2: `src/pages/traffic.ts`**

```ts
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

const freshness = (reads: ReadonlyArray<Read>, kind: Kind, now: number): Html => {
  const at = reads.find((read) => read.kind === kind)?.readAt ?? null
  if (at === null) return html`<p><strong>Not counted yet.</strong></p>\n`
  const text = `Counted ${time(at)}, ${ago(at, now)}.`
  return now - at > OUT_OF_DATE ? html`<p><strong>Out of date.</strong> ${text}</p>\n` : html`<p>${muted(text)}</p>\n`
}

const perName = (rows: ReadonlyArray<Stored>, kind: Kind, title: string, now: number): Content => {
  const of = Map.groupBy(rows.filter((row) => row.kind === kind), ({ name }) => name)
  const since = (own: ReadonlyArray<Stored>, days: number): Stored[] =>
    own.filter(({ day }) => day >= dayOf(now - (days - 1) * DAY))
  const names = [...of].sort(([a, first], [b, second]) => total(second) - total(first) || (a < b ? -1 : 1))
  if (names.length === 0) return html`<p>No requests were counted.</p>`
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

const use = (rows: ReadonlyArray<Stored>, limit: Limit, now: number): Content => {
  const days = [...Map.groupBy(rows.filter(({ kind }) => kind === "worker"), ({ day }) => day)]
  const of = (requests: number): string => `${percentage(requests, limit)}%`
  const month = dayOf(now).slice(0, 7)
  const thisMonth = total(days.filter(([day]) => day.startsWith(month)).flatMap(([, own]) => own))
  return [
    html`<p>The limit is ${number(limit.requests)} requests per ${limit.per}, for all Workers together. Sites that are
files only do not count towards it.</p>\n`,
    limit.per === "month" ? html`<p>This month: ${number(thisMonth)} requests, ${of(thisMonth)} of the limit.</p>\n` : undefined,
    days.length === 0 ? html`<p>No requests were counted.</p>` : table("Use of the limit",
      [{ title: "Day (UTC)" }, { title: "Requests to Workers" }, ...(limit.per === "day" ? [{ title: "Of the limit" }] : [])],
      days.map(([day, own]) => [day, number(total(own)), ...(limit.per === "day" ? [of(total(own))] : [])]))
  ]
}

/** The traffic of the last days. `rows` are those of `SHOWN` days, the newest day first. */
export const trafficPage = (rows: ReadonlyArray<Stored>, reads: ReadonlyArray<Read>, limit: Limit, now: number): Html =>
  page("Traffic", [
    html`<p><a href="/">All repositories</a></p>
<p class="muted">As of ${time(now)}. The counts include bots, and can be estimates when there are many.</p>\n`,
    section("Sites", [freshness(reads, "site", now), perName(rows, "site", "Site", now)]),
    section("Use of the limit", [freshness(reads, "worker", now), use(rows, limit, now)]),
    section("Workers", perName(rows, "worker", "Worker", now))
  ])
```

  A month has up to 31 days, so `SHOWN` covers the whole current month. When `Map.groupBy` is not in the TypeScript library
  that `tsconfig.json` names (ES2024 has it), stop and report; do not change `tsconfig.json`.

- [ ] **Step 3: the route** in `src/app.ts`: `"traffic": 200` in `STATUS`, and after the overview's line:

```ts
    if (pathname === "/traffic") {
      const rows = await recent(db, dayOf(at - (SHOWN - 1) * 86_400_000))
      return ["traffic", trafficPage(rows, await reads(db), LIMIT, at)]
    }
```

- [ ] **Step 4: the link** in `src/pages/overview.ts`, right after the line with the number of repositories:
  `html\`<p><a href="/traffic">Traffic of the sites</a></p>\n\``.
- [ ] **Step 5:** `pnpm check` passes. Commit: `feat(report-app): a page with the traffic per site and the use of the limit (#255)`.

---

### Task 4: The decision, the spec and the policies

**Files:**
- Create: `docs/adr/0054-traffic-counts-and-warnings.md`, `docs/specs/traffic.md`
- Modify: `docs/adr/README.md`, `docs/specs/report-app.md`, `docs/policies/information-protection.md`,
  `docs/policies/third-parties.md`, `docs/services.md`, `features.toml`, `README.md`, `report-app/README.md`, `CHANGELOG.md`,
  the comment at the top of `.github/workflows/metrics.yml` that says "two Workers", and any other index of specs or ADRs
  that the repository's checks name

- [ ] **Step 1: ADR-0054,** in the shape of ADR-0052, status `Proposed`, date 2027-01-01, "Amends ADR-0052 point 1: three
  Workers, not two". Context: the owner wants to see use and be warned. Decision: Cloudflare's own counts, read hourly by a
  Worker without an address that alone holds the token; totals only, kept 400 days; emails at 50% and 80% of the free plan's
  limit, when unread for 24 hours, and once to prove they arrive; the limit is one constant. Alternatives: Web Analytics (a
  script on each page, later, #256); a counter of our own (every view costs a Worker request); Cloudflare's own usage alert
  (its documentation lists it for the Professional plan or higher). Consequences, good and bad, from the design's Limits.
  Give ADR-0052 an "Amended" line in the way earlier ADRs here were amended; rewrite nothing else in it.
- [ ] **Step 2: `docs/specs/traffic.md`,** in the shape of the other specs: goal, decisions, what infra has to do (timer
  `7 * * * *`; no address, `workers.dev` or preview; the seven settings of `traffic.js`, each with what it is; the token's
  rights Account Analytics Read and, to be confirmed on the account, Analytics Read for the zone; the email binding limited
  to one recipient and one sender; Cloudflare's own logs of requests off), behaviour with every statement citing its tests
  in the form the other specs use, and what is not verified yet.
- [ ] **Step 3: the rest.** `report-app.md`: the built files are three Workers and the migrations, the page `/traffic` and
  the changed tests it cites. Information Protection Policy: a row in §8, "The report app's traffic counts per site | 400
  days", and "traffic counts" among the Internal examples in §4; version 1.4, 2027-01-01, with ADR-0054. Third parties:
  Cloudflare's row names the traffic counts; version 0.12, 2027-01-01. `services.md`: the hourly Worker, in the text's map.
  `features.toml`: a feature `traffic` with the spec, the ADR and the new files. CHANGELOG: one entry under Unreleased,
  Added, which says that infra must deploy the new Worker before anything is counted.
- [ ] **Step 4:** run every check that `.github/workflows/validate.yml` runs, and
  `python3.14 -m unittest discover -s scripts`. Commit: `docs: the traffic counts and warnings (#255, ADR-0054)`.
