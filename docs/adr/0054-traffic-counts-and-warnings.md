---
status: Accepted
date: 2027-01-01
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0054: The traffic is counted by Cloudflare, read every hour by a third Worker, which warns by email

- **Proposed:** 2027-01-01, for #255.
- **Accepted:** 2027-01-01, by the owner's merge of #257.
- **Component:** the Worker `traffic.js` and the page `/traffic` of [`report-app/`](../../report-app), and their
  [spec](../specs/traffic.md)
- **Amends:** [ADR-0052](0052-the-receiver-and-the-report-app.md) point 1: three Workers, not two. So
  `report-app.tar.gz` (point 6) holds three. Its other points stand.
- **Related:** [ADR-0050](0050-each-repository-reports-for-itself.md) (the app, and the weekly email of #233),
  [Information Protection Policy](../policies/information-protection.md) (§4 and §8 name the counts), jan-ru/infra's
  ADR-0001 (infra owns the infrastructure)

## Context

The owner wants to see how much the sites are used, and to be warned when there is so much traffic that it matters for
the service or the bill.

- All Workers of the account together may get 100,000 requests a day on Cloudflare's free plan. Above that Cloudflare
  answers with an error until midnight UTC. It does not send a bill. On the paid plan, more traffic can cost money.
- Cloudflare already counts every request. Its GraphQL Analytics API gives the totals to who has a token that may read
  them.
- The report app already has a login and a database.

Nothing of this is deployed yet. What infra has to do is written in the
[spec](../specs/traffic.md#what-infra-has-to-do).

## Decision

1. **Cloudflare's own counts are used.** Nothing is added to a site, and no request is counted by us.
2. **A third Worker, `traffic.js`, reads them every hour** and stores them in the app's database. It has no address, so
   nobody can call it. It alone holds the token that reads the counts. The app, which answers requests, only shows what
   is stored, on the page `/traffic` behind the login.
3. **Totals only, kept for 400 days:** per day, the requests and visits per site and the requests per Worker. No
   address, country or browser of a visitor is asked for or stored. 400 days allow a comparison with a year before.
   The counts are Internal. The Information Protection Policy goes to version 1.4 for them, and Cloudflare's row in the
   list of approved third parties names them.
4. **An email warns the owner:**
   - at 50% and at 80% of the limit, each at most once per period;
   - when the counts of the sites or of the Workers were not read for more than 24 hours, at most once a day. It says
     which, and that a warning could be missed when the Workers are among them;
   - once after the first successful read of the Workers' counts, to prove that the emails arrive.

   An email holds a fixed text and a link to the page. One about a level also holds the percentage and the day or month.
   No email names a site or a Worker. When an email fails, the run ends as failed, so that Cloudflare shows it.
5. **The limit is one constant:** 100,000 requests a day. On the paid plan it becomes 10,000,000 a month. That is a
   change of one line and a release, but first a run must read back to the last successful read. Else the days of a
   longer stop are missing from the month's total.
6. **Not read is never 0.** An answer that does not say how much traffic there was is a failed read, also when it
   comes with status 200. The counts of the sites and of the Workers are read apart, so one that fails does not stop
   the other, or the warning.
7. **Yesterday is read and judged again.** Above the limit Cloudflare may also stop this Worker until midnight UTC. The
   first run after that still reports the day before.

## Consequences

- Good: a visitor's browser loads nothing extra, and counting costs the sites no request.
- Good: the part that is open to the internet holds no token that reads the account's counts.
- Good: no new party receives information. Cloudflare has these counts already.
- Good: no runtime dependency is added.
- Bad: it warns and does not block. The check is hourly, so a flood can pass the limit before the email arrives.
- Bad: the counts include bots, and Cloudflare estimates them from a sample when there are many.
- Bad: they say how much a site is used, not which page or how. That is for #256.
- Bad: only the sites under `jrmuller.nl` are counted per site. Valuation multiples, which is on Vercel, and addresses
  on `pages.dev` are not.
- Bad: when the timer itself stops, no email can say so. The page then shows the counts as out of date.
- Bad: on the paid plan, a calendar month can differ from Cloudflare's billing period.
- Bad: there is one more token to keep and to review.
- Bad: D1 gives every Worker that uses the database the right to write, so the new Worker could also change the stored
  reports. Its code does not touch them.
- Neutral: a check on the account on 2027-01-01 showed that the token's two read rights are enough, and that sites made of
  files only are counted. The Worker's exact queries and the email have not been run against Cloudflare yet. The
  [spec](../specs/traffic.md#not-verified-yet) lists what has to be confirmed.

## Alternatives considered

- **Cloudflare Web Analytics.** It counts page views in the visitor's browser, and so says more about use. But it puts a
  script on each page, and it does not warn. It may follow later for the public pages (#256).
- **A counter of our own.** Every view would cost a request to a Worker, which counts towards the limit that we want to
  guard.
- **Cloudflare's own usage alert.** The least work, but Cloudflare's documentation lists it for the Professional plan or
  higher.
- **The app reads the counts when somebody opens the page.** No timer, but the app would hold the token, and nobody
  would be warned while nobody looks.
