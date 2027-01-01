# Design: count the requests per site, and warn near the limit (#255)

- **Status:** approved by the owner on 2027-01-01. Web Analytics on the public pages is #256, later.
- **Related:** ADR-0050, ADR-0052 (amended by ADR-0054, which this change adds), #233 (uses the same email module).

## What the owner gets

- **`/traffic` in the report app,** behind the login: requests and visits per site, requests per Worker, and how much of
  the limit is used, per day for the last 31 days. Counts older than 3 hours are marked out of date.
- **An email** at 50% and at 80% of the limit, each at most once per period. It gives the percentage and a link and names
  no site. Also one when the counts could not be read for 24 hours, at most once a day, and one single email after the
  first successful read, which proves that the emails arrive.

## How it works

A third Worker, `traffic.js`, runs every hour. It has no address. It alone holds the read-only token for the counts.

1. It reads the counts of yesterday and today (UTC) from Cloudflare's GraphQL Analytics API: per host of the zone, and
   per Worker of the account. The two are read apart: one that fails does not stop the other, or the warning.
2. It stores them in the app's database, one row per day, kind and name, and deletes rows older than 400 days.
3. It decides which emails are due and sends them. An email is recorded after it was sent, so a failed one is tried again.

**The limit** is one constant: 100,000 requests a day for all Workers of the account together (the free plan). On the paid
plan it becomes 10,000,000 a month; a calendar month can differ from Cloudflare's billing period.

**Yesterday counts too.** Above the limit Cloudflare may also stop this Worker until midnight UTC. The first run after it
then still reports the day before. Passing 50% and 80% within one hour gives one email, for 80%.

**Not read is never 0.** The API can answer 200 with `errors`, or with no zone when the token lacks a right. Both are
"not read".

## Privacy

Totals only. No address, country or browser of a visitor is asked for or stored. The counts are Internal. The owner's email
address, the token and the ids are settings that infra gives, never in this repository, a log or the database. A log line
holds the time and fixed words.

## Limits

- The check is hourly: a flood can pass the limit before the email arrives. It warns and does not block.
- The counts include bots, and Cloudflare estimates them from a sample when there are many.
- Only `jrmuller.nl` is counted per site. Valuation multiples (Vercel) and `pages.dev` are not.
- When the timer itself stops, no email can say so; the page then shows the counts as out of date.

## To confirm on the account, before the release

That sites made of files only appear per host; that Workers' counts leave out requests for files; which right the token needs
for the zone; the widest time range per query.

## Order

1. control-tower: this change. 2. A release. 3. infra: the Worker, its timer, its settings and the email binding.
#255 is closed when the app shows a week of counts and the first email has arrived.
