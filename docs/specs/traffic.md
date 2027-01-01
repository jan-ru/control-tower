# The traffic counts and warnings

- **Date:** 2027-01-01
- **Status:** built (#255), not deployed. Nothing is counted until jan-ru/infra deploys the Worker
- **Decision records:** [ADR-0054](../adr/0054-traffic-counts-and-warnings.md) (what was chosen, and why),
  [ADR-0052](../adr/0052-the-receiver-and-the-report-app.md) (the app and its database)
- **Code:** in [`report-app/`](../../report-app): [`src/traffic.ts`](../../report-app/src/traffic.ts) (the limit, and
  which emails are due), [`src/traffic-store.ts`](../../report-app/src/traffic-store.ts) (the stored counts),
  [`src/count-traffic.ts`](../../report-app/src/count-traffic.ts) (one run of the count),
  [`src/cloudflare/counts.ts`](../../report-app/src/cloudflare/counts.ts) (the questions to Cloudflare),
  [`src/mail.ts`](../../report-app/src/mail.ts) (sending an email),
  [`src/workers/traffic.ts`](../../report-app/src/workers/traffic.ts) (the count as a Worker),
  [`src/pages/traffic.ts`](../../report-app/src/pages/traffic.ts) (the page) and
  [`migrations/0002_traffic.sql`](../../report-app/migrations/0002_traffic.sql) (the tables); tests in
  [`report-app/test/`](../../report-app/test) (Vitest)
- **Related:** [report app](report-app.md) (the login, the app's other pages and the built files)

## Goal

The owner sees how many requests each site and each Worker gets, and is warned by email before the Workers reach the
limit of Cloudflare's plan. The warning blocks nothing. On the free plan Cloudflare answers with an error above the
limit, and does not send a bill.

## Decisions

- **Cloudflare counts, and a Worker reads the counts every hour.** That Worker, `traffic.js`, has no address, and it
  alone holds the token.
- **The limit is one constant,** `LIMIT` in `src/traffic.ts`: 100,000 requests a day, for all Workers of the account
  together. On the paid plan it becomes 10,000,000 a month.
- **Totals only.** Nothing about a visitor is asked for or stored.
- **Not read is never 0.** A failed read stores nothing, and the page shows a dash where nothing was counted.
- **All days are in UTC,** as Cloudflare's limit is.

## What infra has to do

These are requirements for jan-ru/infra. Nothing in this repository does or checks them. infra's Deploy report app
moves only `receiver.js`, `app.js` and the migrations today, so the Worker, its timer, its settings and its email
binding have to be added there.

- **The timer** is `7 * * * *`: every hour, at 7 minutes past.
- **No address:** the Worker gets no domain, no `workers.dev` address and no preview address.
- **The seven settings,** by these names:

  | Name | What it is |
  |---|---|
  | `DB` | The report app's D1 database, with all migrations |
  | `EMAIL` | The binding that sends email, limited to one recipient and one sender |
  | `MAIL_FROM` | The sender's address, the one that the binding allows |
  | `MAIL_TO` | The owner's address, the one that the binding allows. Confidential |
  | `COUNTS_TOKEN` | The token that reads the counts. Secret |
  | `ACCOUNT_ID` | The id of the Cloudflare account, for the counts per Worker |
  | `ZONE_ID` | The id of the zone `jrmuller.nl`, for the counts per site |

- **The token's rights** are Account Analytics Read for the account and, to be confirmed on the account, Analytics
  Read for the zone. It gets no other right.
- **Logs:** Cloudflare's own log of requests is off, as for the other two Workers. The lines that the Worker writes
  stay on.

## Behaviour

Each statement cites the Vitest tests that prove it (ADR-0016), run by `pnpm check` in `report-app.yml`.

### The Worker

- `traffic.js` runs on a schedule and answers no request.
  `report-app/test/bundle.test.ts::the built files::have a Worker for the count that runs on a schedule and answers no request`
- It reads the seven settings by the names under [What infra has to do](#what-infra-has-to-do).
  `report-app/test/bundle.test.ts::the built files::give the count the database, the mail and the settings by the names that infra gives them`
- Of the three Workers, only this one names the token or Cloudflare's API.
  `report-app/test/bundle.test.ts::the built files::keep the token and the asking of Cloudflare in the count`

### Reading the counts

- Cloudflare is asked with a POST to its GraphQL API, for one kind and one UTC day, from midnight to midnight. The token
  is only in the `Authorization` header. The sites are asked by the zone, the Workers by the account.
  `report-app/test/counts.test.ts::the counts of Cloudflare::asks by POST, with the token only in the header and the zone or account in the variables`
- A site has requests and visits. A Worker has requests only. Two rows of one name are added up.
  `report-app/test/counts.test.ts::the counts of Cloudflare::gives a count per site, with its visits, and sums two rows of one name`
  `report-app/test/counts.test.ts::the counts of Cloudflare::gives a count per Worker, without visits`
- An answer without rows is a read that found no traffic.
  `report-app/test/counts.test.ts::the counts of Cloudflare::gives nothing when there was no traffic`
- An answer that names no account, or that lacks a number, is a failed read, also with status 200.
  `report-app/test/counts.test.ts::the counts of Cloudflare::refuses a Worker answer without an account or without a number`

### One run

- A run reads the sites and the Workers, each for yesterday and today, and stores them.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::reads both kinds for yesterday and today and stores them`
- When the sites cannot be read, the Workers are still stored and the warnings still sent. When the Workers cannot be
  read, the sites are still stored.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::still stores the Workers and emails a level when the sites fail`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::loses nothing of the sites when the Workers fail`
- When one of the two days of a kind cannot be read, nothing of that kind is stored, and the earlier counts stay.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::stores nothing of a kind when one of its days fails`
- An email is recorded only after it was sent. One that fails does not stop the others, and the next run tries it again.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::goes on after a mail that fails, does not record it, and sends it by the next run`
- An email that was sent is not sent again by another run.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::sends nothing again in the same hour`
- A log line holds the time and one fixed word: `site-not-read`, `worker-not-read`, `mail-failed` or `done`.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::logs only a time and a fixed word`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::loses nothing of the sites when the Workers fail`

### The stored counts

- There is one count per day, kind and name. A later read replaces it, and marks only its own kind as read.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::stores counts, replaces those of the same day, kind and name, and marks its own kind as read`
- A read that found no traffic is marked as a read too.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::marks a read that found no traffic as a read`
- The time of the first try of each kind is kept, so that a kind that was never read is noticed.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::records once when each kind was first tried`
- Storing a read deletes the counts of more than 400 days old.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::deletes counts of more than 400 days old`
- Storing a read takes at most 3 statements, however many names it has.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::runs at most 3 statements, also for 40 counts`
- The use of a day or a month is the sum of the requests to all Workers. Those to the sites do not count towards it.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::sums the requests to the Workers of a day or a month`
- An email that was sent is recorded once, by its period and level.
  `report-app/test/traffic-store.test.ts::the stored traffic counts::gives back which notices were sent, also when one is recorded again`

### The emails

- At 50% of the limit an email is due, and at 80% another, each once per period. Below 50% none is.
  `report-app/test/traffic.test.ts::the emails about the traffic::gives nothing below 50%, one notice at 50% and one email with both at 80%`
  `report-app/test/traffic.test.ts::the emails about the traffic::gives nothing after 80 was sent, and only 80 after 50 was sent`
- When both levels are passed between two runs, there is one email, for both.
  `report-app/test/traffic.test.ts::the emails about the traffic::gives nothing below 50%, one notice at 50% and one email with both at 80%`
- Yesterday is judged too, also when today is quiet.
  `report-app/test/traffic.test.ts::the emails about the traffic::warns about yesterday although today is quiet`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::warns about yesterday`
- With a limit per month, yesterday and today in one month give one email.
  `report-app/test/traffic.test.ts::the emails about the traffic::gives one email for a month that holds yesterday and today`
- When the sites or the Workers were not read for more than 24 hours, an email says so, at most once a UTC day. A kind
  that was never read counts from its first try.
  `report-app/test/traffic.test.ts::the emails about the traffic::warns when a kind was not read for more than 24 hours, once a day and in one email`
- After the first successful read of the Workers, one email says that the warnings are on. It comes once.
  `report-app/test/traffic.test.ts::the emails about the traffic::says once that the warnings are on, after the first read of the Workers`
- Each email ends with the address of the page.
  `report-app/test/traffic.test.ts::the emails about the traffic::names the page in each email, and no site or Worker`
- A day starts at midnight UTC.
  `report-app/test/traffic.test.ts::the emails about the traffic::takes the UTC day just before and just after midnight`

### The page

The app shows the page at `/traffic`. Its login, headers and log line are those of [every page of the
app](report-app.md#the-app).

- It shows the last 31 days, today included.
  `report-app/test/app.test.ts::the app::shows the traffic of the last 31 days, today included`
- Per site it shows the requests of today, yesterday, 7 days and 31 days, and the visits in 31 days, the most requests
  first. Per Worker it shows the same without visits.
  `report-app/test/traffic-page.test.ts::the traffic page::shows per site the four periods and the visits, the most requests first`
  `report-app/test/traffic-page.test.ts::the traffic page::shows per Worker the same four periods`
- Per day, the newest first, it shows the requests to all Workers together and their percentage of the limit.
  `report-app/test/traffic-page.test.ts::the traffic page::shows per day, newest first, all Workers' requests and the percentage of a limit per day`
- With a limit per month it shows no percentage per day, but the total of this month and its percentage. Without a
  count in this month it shows no total.
  `report-app/test/traffic-page.test.ts::the traffic page::shows for a limit per month no percentage per day, but the month's total and its percentage`
  `report-app/test/traffic-page.test.ts::the traffic page::shows no total for a month of which nothing was counted`
- It says when the sites and the Workers were last read. After more than 3 hours it calls them out of date, and before
  the first read "Not counted yet".
  `report-app/test/traffic-page.test.ts::the traffic page::says per kind when it was read, that it is out of date, or that it was not counted yet`
- A period in which nothing was counted shows a dash, not 0.
  `report-app/test/traffic-page.test.ts::the traffic page::does not show a day without rows as 0`
- The names of sites and Workers are escaped.
  `report-app/test/traffic-page.test.ts::the traffic page::escapes the names`
- It says that the counts include bots, and can be estimates when there are many.
  `report-app/test/traffic-page.test.ts::the traffic page::says that the counts include bots and can be estimates`

## Known limits

- **It warns and does not block.** The count runs once an hour, so a flood can pass the limit before the email arrives.
- **Above the limit Cloudflare may also stop this Worker** until midnight UTC. The first run after that reports the day
  before.
- **When the timer itself stops, no email says so.** The page then shows the counts as out of date. Old counts are not
  deleted either, because a read that succeeds deletes them.
- **Only `jrmuller.nl` is counted per site.** Valuation multiples (Vercel) and addresses on `pages.dev` are not.
- **An email that was sent but could not be recorded is sent again** by the next run.
- **The record of the emails is not deleted.** It holds a day or month, a fixed word and a time, and no count.
- **The section Workers does not say when it was read.** The section Use of the limit does, for the same counts.
  Before the first read, the section Workers says that no requests were counted.

Not proven by a test that can be cited here:

- A read also fails on a status that is not a success, on `errors` in the answer, on an answer without a zone, and on
  1,000 rows or more, because some could then be missing. `counts.test.ts` tests these in one table, whose titles are
  made at run time, so the registry's check cannot find them.
- When the database fails, the run logs `error` and fails, with a fixed text that does not hold the database's own.
  `count-traffic.test.ts` tests this, in a test whose title holds backticks, which a citation cannot.
- The text of each query, and its limit of 20 seconds.
- That an email names no site and no Worker. The code that writes the emails is given no names.
- The checks of [every page](report-app.md#every-page) in `pages.test.ts`, such as the scope of the table headers, leave
  this page out.
- That the built Worker passes each id and each address to its right place, and that an email holds the addresses given.

## Not verified yet

The GraphQL queries and the email binding have not been run against Cloudflare. To confirm on the account, before the
release unless it needs the deploy:

- that sites made of files only, which run no Worker code, appear in the counts per host;
- that the Workers' counts leave out requests for files, which do not count towards the limit;
- which right the token needs for the zone;
- the widest time range that one query may ask for, and that a day that has not ended yet may be asked for as a whole;
- that the binding sends the email to the owner's address. The first email shows it, after the deploy.
