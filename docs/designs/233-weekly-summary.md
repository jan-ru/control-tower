# Design: the weekly summary and its email (#233)

- **Status:** proposed on 2026-12-31, for the owner's approval. Nothing is built.
- **Step 6 of** #226. It is built after #232: a summary over a few repositories would say little.
- **Decided before:** [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (weekly records only, 53 of them, a
  second copy with the same provider, a short email that names nothing) and the point it amends in
  [ADR-0028](../adr/0028-the-quality-loop.md) (the summary replaces the daily issue about what got worse). The owner
  decided on 2026-12-31 that the email goes to the owner only.

## What the owner gets

Every Sunday morning an email, which says no more than this:

> **Subject:** Weekly summary 2027-W06
>
> The weekly summary is ready. 3 things need attention.
> https://report.jrmuller.nl/weeks/2027-W06

And behind the login:

- **`/weeks/2027-W06`, the summary,** in this order: what needs attention now; what got worse; what got better; what
  happened during the week, by date; the releases of the week; the figures per repository, beside those of the previous
  record and of 52 weeks earlier.
- **`/weeks`, the trends:** the list of summaries, and per repository a table with one row per week.
- **`/weeks.json`,** all records as one plain JSON file, to download.

The overview links to the newest summary. When a Sunday gave none, the overview says so.

## How it works

```mermaid
flowchart LR
  R[receiver] -- "each report" --> L[(latest reports)]
  R -- "each day's facts" --> D[(days)]
  T[Sunday timer] --> W[weekly Worker]
  L --> W
  D --> W
  W --> K[(weekly records)]
  W --> C[(second database)]
  W --> E[email to the owner]
  K --> A[app, behind the login]
```

1. **The receiver also keeps the day's facts.** Today a new report replaces the old one, so on Sunday nothing would be
   left of Tuesday. In the same transaction as the report it stores one small row per repository and day: that a report
   came, the failed jobs, the critical advisories, the releases, and the days of the production check. A second report on
   one day adds its facts to the row.
2. **A third Worker makes the record,** started by a timer. It has no address, so nobody can call it. The app keeps its
   rule that it only reads, and the receiver, which is open to the internet, gets no right to send email.
3. **The record is made from** the latest reports, the days since the previous record, and the previous record. In one
   transaction the new record is stored, the 54th is deleted, and the days it covered are deleted.
4. **Then the second copy,** in a database of its own, and last the email. The record notes when each was done.

**The time.** Reports start at 05:17 UTC, and GitHub starts them late. The timer runs on Sunday at 08:00 UTC and again at
10:00 UTC. The second run does only what the first did not finish. A record is made once per week, so two runs never give
two records or, as far as can be avoided, two emails: when Cloudflare took the email and the note of it failed, a second
one can come.

**The week** is the ISO week, which ends on that Sunday. A record runs from the previous record to this one, so after a
missed Sunday the next record covers two weeks and says so.

## What a record holds

Per repository, and per artifact where the report has it so:

| Figure | Called worse when |
|---|---|
| Failed tests, failed gates, type and lint errors | it goes up |
| Test coverage | it drops by 0.5 point or more since the previous record |
| Open critical and high advisories against the product | it goes up |
| Open critical advisories against development tools | it goes up |
| Features without a spec, untested statements, check errors | it goes up |
| Accepted non-conformances | it goes up |
| Scorecard | it drops |
| Tests passed, size, direct and transitive dependencies, open issues, lower advisories, delivery figures | never: shown only |

By date: failed scheduled jobs, days without a report, new critical advisories, failed production days, releases.

- **Worse, not merely bad** (ADR-0028, point 4): a gap that was there last week is not listed again as worse. It is still
  under what needs attention, when the report flags it.
- **Not measured is never 0.** A figure that appears or disappears is listed as such, not as better or worse.
- **A repository without a recent report** gets no figures in the record, and is listed as missing. The next comparison
  uses its last record that had them.
- A record holds counts, dates, names of jobs, advisory ids and release tags. No text of a finding, no person.
- The record has a format with a version, so an old one stays readable for a year.

## The email

- **Sent by Cloudflare,** from the weekly Worker, over a binding that allows one recipient. Sending to an address that is
  confirmed in the account is free, also on the free plan (Cloudflare's documentation, read on 2026-12-31).
- **The address is not in this repository, not in a log and not in the database.** infra has it as a secret and
  gives it to the binding.
- **Nothing on the domain is disturbed.** `jrmuller.nl` receives no mail today: it has no MX record. It has an SPF and a
  DMARC record, which stay as they are. Cloudflare adds records of its own for sending, on names of their own. The sender
  is on a subdomain, which infra's tool can declare, so the main name stays untouched.
- **Cloudflare keeps no preview of the email.** It does so by default for new sending domains, and infra switches it off.
- **When it cannot be sent,** the summary is still there, and the overview says that the email was not sent.

## Computing time

The timer's run has the same 10 ms on the free plan as a request, and it reads all nine reports. Parsing them takes about
as long as the overview page does, which was 2.4 ms for half of the requests and 14 ms for the slowest. The run is
therefore measured in #231's way before it is relied on. When it is too much, there are two ways out: two runs, one per
half of the list, or the paid plan of 5 dollars a month, which is the owner's choice.

## Tests

- The comparison is a function without a clock, a database or a network: old record, latest reports and days in, new
  record out. Its cases: the first week, a missed Sunday, a missing repository, a figure that appears, a week 53, a new
  and a removed repository.
- The database's rules, in D1's own engine: one record per week, the 54th deleted in both databases, the days deleted
  only together with the record.
- The email holds no name of a repository, in a test with every example report.
- The app still runs `SELECT` only, and the pages are escaped and work without a script.

## In which order it is built

1. control-tower: the receiver keeps the days' facts. Released and deployed first, so that the first record has a week.
2. control-tower: the record, the weekly Worker, the pages, and the weekly review procedure, with an ADR.
3. infra: the timer, the second database, the email address and the sending domain. Then two Sundays are watched.

**What the owner does:** confirm the address by the link that Cloudflare emails. A right on infra's Cloudflare token may
be needed for the sending domain. That is checked first, and asked for.

## Not in it

- Drawn graphs. The tables come first.
- Making an earlier record again: the days are gone by then.
- Other readers of the email, and anything daily.

## For the owner to decide

1. **The time of the email:** 08:00 UTC, which is 09:00 in winter and 10:00 in summer. Proposed: yes.
2. **Coverage counts as worse from 0.5 point.** Without a margin nearly every week would list some. Proposed: yes.
3. **An email also in a week when nothing needs attention.** Proposed: yes, because a missing email then means that
   something broke.
