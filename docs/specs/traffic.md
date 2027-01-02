# The traffic counts and warnings

- **Date:** 2027-01-01
- **Status:** jan-ru/infra deployed it on 2027-01-02. It counts every hour; #255 stays open until a week is counted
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
publishes the Worker with its timer, its settings and its email binding, from a release of this repository.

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

- **Email:** on the free plan Cloudflare sends only to verified destination addresses of the account, so the owner's
  address has to be verified there. The sender's domain must be set up for sending
  ([Cloudflare's email service](https://developers.cloudflare.com/email-service/)).
- **The token's rights** are Account Analytics Read for the account and Analytics Read for the zone. They are enough for
  both kinds of counts ([checked on the account](#checked-on-the-account)). It gets no other right.
- **Logs:** Cloudflare's own log of requests is off, as for the other two Workers. The lines that the Worker writes
  stay on.
- **The compatibility date** is 2026-06-01, as for [the other two Workers](report-app.md#what-infra-has-to-do).

## Behaviour

Each statement cites the Vitest tests that prove it (ADR-0016), run by `pnpm check` in `report-app.yml`.

### The Worker

- `traffic.js` runs on a schedule and answers no request.
  `report-app/test/bundle.test.ts::the built files::have a Worker for the count that runs on a schedule and answers no request`
- It reads the seven settings by the names under [What infra has to do](#what-infra-has-to-do).
  `report-app/test/bundle.test.ts::the built files::give the count the database, the mail and the settings by the names that infra gives them`
- The token goes to Cloudflare's API only, with the zone's id for the sites and the account's id for the Workers. An
  email goes from `MAIL_FROM` to `MAIL_TO`.
  `report-app/test/bundle.test.ts::the built files::give the count's settings each to their right place: the token, the two ids and the two addresses`
- Of the three Workers, only this one names the token or Cloudflare's API.
  `report-app/test/bundle.test.ts::the built files::keep the token and the asking of Cloudflare in the count`

### Reading the counts

- Cloudflare is asked with a POST to its GraphQL API, for one kind and one UTC day, from midnight to midnight. The token
  is only in the `Authorization` header. The sites are asked by the zone, the Workers by the account.
  `report-app/test/counts.test.ts::the counts of Cloudflare::asks by POST, with the token only in the header and the zone or account in the variables`
- A site has requests and visits. A Worker has requests only. Two rows of one name are added up.
  `report-app/test/counts.test.ts::the counts of Cloudflare::gives a count per site, with its visits, and sums two rows of one name`
  `report-app/test/counts.test.ts::the counts of Cloudflare::gives a count per Worker, without visits`
- The sites are a list in [`src/sites.ts`](../../report-app/src/sites.ts), and a new site is added there. A request to
  another port counts for its site. Every other address, such as one that a bot made up, is counted in one row, "other
  addresses": its name is neither stored nor shown.
  `report-app/test/counts.test.ts::the counts of Cloudflare::counts a site's ports with the site, and every address that is not a site in one row`
  `report-app/test/counts.test.ts::the counts of Cloudflare::keeps the name of every Worker, also of one that is no site`
- Every address under `jrmuller.nl` that the front door links to is on that list.
  `report-app/test/counts.test.ts::the counts of Cloudflare::lists every address under jrmuller.nl that the front door links to`
- An answer without rows is a read that found no traffic.
  `report-app/test/counts.test.ts::the counts of Cloudflare::gives nothing when there was no traffic`
- An answer that names no zone or account, or that lacks a number, is a failed read, also with status 200.
  `report-app/test/counts.test.ts::the counts of Cloudflare::refuses a site answer that does not say how much traffic there was, with fixed words`
  `report-app/test/counts.test.ts::the counts of Cloudflare::refuses a Worker answer without an account or without a number`
- A read also fails on a status that is not a success, on `errors` in the answer, on an answer that is not JSON, on a
  row without a name, and on 1,000 rows or more, because some could then be missing. The sites and the Workers share
  this check; the test asks for the sites. The failure has a fixed text, which does not hold the answer.
  `report-app/test/counts.test.ts::the counts of Cloudflare::refuses a site answer that does not say how much traffic there was, with fixed words`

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
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::goes on after a mail that fails, ends as a failed run, and sends it by the next run`
- A run in which an email failed ends as a failed run, after the other emails. Cloudflare's list of runs then shows
  it.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::goes on after a mail that fails, ends as a failed run, and sends it by the next run`
- When the database fails, the run ends as a failed run too, with a fixed text that does not hold the database's own.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::logs an error and ends as a failed run without the text of the database when that fails`
- An email that was sent is not sent again by another run.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::sends nothing again in the same hour`
- A log line holds the time and one fixed word: `site-not-read`, `worker-not-read`, `mail-failed`, `error` or `done`.
  There is one `mail-failed` per email that failed. A failed run has no `done`.
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::logs only a time and a fixed word`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::loses nothing of the sites when the Workers fail`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::logs each mail that fails, and nothing else of them`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::logs an error and ends as a failed run without the text of the database when that fails`
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::reads both kinds for yesterday and today and stores them`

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

- The limit is 100,000 requests a day.
  `report-app/test/traffic.test.ts::the emails about the traffic::has the limit of the free plan, 100,000 requests a day`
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
  `report-app/test/count-traffic.test.ts::the hourly count of the traffic::counts yesterday and today as one month with a limit per month`
- When the sites or the Workers were not read for more than 24 hours, an email says so, at most once a UTC day. A kind
  that was never read counts from its first try.
  `report-app/test/traffic.test.ts::the emails about the traffic::warns when a kind was not read for more than 24 hours, once a day and in one email`
- That email says which was not read: the requests per site, those to the Workers, or both. Only when the Workers are
  among them does it say that a warning could be missed.
  `report-app/test/traffic.test.ts::the emails about the traffic::says which kind was not read, and of the Workers also that a warning could be missed`
- After the first successful read of the Workers, one email says that the warnings are on. It comes once.
  `report-app/test/traffic.test.ts::the emails about the traffic::says once that the warnings are on, after the first read of the Workers`
- Each email ends with the address of the page, and names no site and no Worker.
  `report-app/test/traffic.test.ts::the emails about the traffic::gives the first email and those of a level their exact words, with the page and no site or Worker`
  `report-app/test/traffic.test.ts::the emails about the traffic::says which kind was not read, and of the Workers also that a warning could be missed`
- A day starts at midnight UTC.
  `report-app/test/traffic.test.ts::the emails about the traffic::takes the UTC day just before and just after midnight`

### The page

The app shows the page at `/traffic`. Its login, headers and log line are those of [every page of the
app](report-app.md#the-app), and so are its links and the form of its tables ([every page](report-app.md#every-page)).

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
- Each of its sections, Sites, Use of the limit and Workers, says when its counts were last read. After more than
  3 hours it calls them out of date, and before the first read it says "Not counted yet".
  `report-app/test/traffic-page.test.ts::the traffic page::says per kind when it was read, that it is out of date, or that it was not counted yet`
- It says "No requests were counted" only of a kind that was read.
  `report-app/test/traffic-page.test.ts::the traffic page::says that no requests were counted only of a kind that was read`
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
- **A warning is lost when its emails keep failing until its day is no longer yesterday.** Only Cloudflare's list of
  failed runs and the Worker's log show that emails fail.
- **When the database keeps failing, no email goes out at all.** Only Cloudflare's list of failed runs and the
  Worker's log show it.
- **After a stop of more than a day, the days in between are not read again.** A day that was counted in part looks
  complete on the page. With a limit per month that would make the total too low, so a run has to read back to the last
  successful read before the limit becomes monthly.
- **There is one email a day about what was not read.** When the Workers follow the sites later on the same day, the next
  email about it comes after midnight UTC.
- **When the timer itself stops, no email says so.** The page then shows the counts as out of date. Old counts are not
  deleted either, because a read that succeeds deletes them.
- **Only `jrmuller.nl` is counted per site.** Valuation multiples (Vercel) and addresses on `pages.dev` are not.
- **An email that was sent but could not be recorded is sent again** by the next run.
- **The record of the emails is not deleted.** It holds a day or month, a fixed word and a time, and no count.

Not proven by a test: the text of each query, and its limit of 20 seconds.

## Checked on the account

On 2027-01-01 the owner ran a read-only check against the real account, with a token that has only the two rights above.
It asked for the same datasets, filters and fields as `counts.ts`, for one whole day that had ended. It showed:

- that sites made of files only, which run no Worker code, appear in the counts per host;
- that the two rights are enough: neither query gave an error;
- that the Workers' counts leave out requests for files: those sites were not among the Workers;
- that one query may ask for at least 30 days and go back at least 31 days. The Worker asks for one day at a time,
  yesterday and today.

A second check on the same day ran the queries exactly as `counts.ts` writes them. Cloudflare accepted both, and that for
the sites also for the day that had not ended.

## Checked after the deploy

infra deployed `traffic.js` on 2027-01-02 (infra 2027.01.05, with control-tower 2027.01.02). The first run
was at 11:07 UTC that day. It showed:

- that the Worker runs on Cloudflare: the page showed the sites and the Workers for that day and the day before;
- that the query for the Workers is also accepted for a day that has not ended;
- that the email binding sends: the owner received the first email.

## Not verified yet

- An email at 50% or at 80% of the limit, or about counts that were not read. Only the tests show those.
- A full week of counts. #255 is closed when the page shows one.
