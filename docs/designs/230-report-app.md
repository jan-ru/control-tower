# Design: the receiver and the report app (#230)

- **Status:** approved by the owner, 2026-12-31, with the limit of 200 KB
- **Step 3 of #226.** Decided already: ADR-0050 (each repository reports for itself), ADR-0051 (the format), the policies
  (#228). This document adds how the receiver and the app are built. The lasting decisions go into ADR-0052; this file
  is removed before the merge.

## What the owner gets

`https://report.jrmuller.nl`, behind a login with a code by email, for a list of readers of its own. In this step:

- **Status:** every repository on one page, with its marks, its latest release and the age of its report.
- **Needs attention:** the flags of all repositories together, the worst first.
- **One page per repository,** with the parts of its report.
- **Version differences:** the same direct dependency at different versions in two or more repositories.
- **Missing reports.**

Not in this step: trends, the weekly records, the weekly summary and its email (#233), and the front door's file (#234).
At the end of this step only control-tower sends its report. The other repositories follow in #231 and #232.

## The parts

```mermaid
flowchart LR
  Run["a repository's daily run"] -- "report + GitHub's signed token" --> In["receiver<br/>intake.jrmuller.nl"]
  In -- writes --> DB[("D1, in the EU<br/>latest report per repository")]
  DB -- reads --> App["app<br/>report.jrmuller.nl"]
  Reader --> Login["Cloudflare Access<br/>code by email"] --> App
```

A new package `report-app/` in control-tower, in TypeScript, with its own lockfile, like `github-config/`. It holds two
Workers that share one database. No framework: a page is HTML made on the server, without any script. ADR-0025 allows
TypeScript only where the platform needs it; ADR-0052 adds Workers to that.

Only four modules may name Cloudflare: storage and login now, timer and email with #233. The rest uses web standards, so
its tests run in Node, on Node's own SQLite.

## The receiver

One address, `PUT https://intake.jrmuller.nl/report`. The checks, cheapest first; the first that fails ends the request:

1. The method, the path, the content type and the size.
2. **GitHub's token:** RS256 only, a signature by GitHub's published keys, the issuer, the expiry, and the audience
   `https://intake.jrmuller.nl`. The keys are kept in memory. An unknown key makes it fetch them again, at most once a
   minute. If they cannot be fetched, the answer is 503 and not a refusal.
3. **The repository:** `repository_id` is on the list, and `ref` is that repository's default branch *from the list*,
   because the token does not say which branch is the default.
4. **The run:** `event_name` is `schedule` or `workflow_dispatch`, and `job_workflow_ref` up to its `@` is control-tower's
   `repository-report.yml`. What follows the `@` is the pinned commit, or a branch for control-tower's own call.
5. **The body** fits the schema, and its repository id, name, visibility, run and attempt are those of the token.

Then one statement stores it, only if its run is the stored one or a newer one. Sending the same report twice is
harmless. The same request removes the report of a repository that is no longer on the list.

The answer is a status and one fixed word (`stored`, `not-listed`, `older-run`, `schema` and so on), never a value from
the report, because a public repository's log is public.

**The list** is `sources.toml`, which gets each repository's GitHub `id` and default branch, and is built into the
release. A repository that joins therefore needs a control-tower release and a deploy.

## The app

- **The login is checked twice:** by Access before the app, and by the app itself on every request (signature, issuer,
  audience, expiry). If the audience or the team's address is not configured, everything is refused.
- **The list drives the page, not the database.** Four states never look alike: never reported, last report older than
  36 hours, a part that could not be read, and read with nothing found. The age is counted from the receiver's clock.
- **The flags are shown as the repository's own report made them.** The app adds only what needs several repositories.
- Every value is escaped by the one function that makes HTML. The page allows no scripts, no frames and nothing from
  another address, and browsers may not store it.
- **No personal data in logs.** Cloudflare's log of requests is off for both Workers, because it can hold a reader's IP
  address. Each writes its own short line: the time, the status and the fixed word.

## Sending

The last step of the shared workflow, in Python:

- It sends whenever `report.json` exists, also when a part could not be read. Otherwise an incomplete report would look
  like a missing one.
- Only on `schedule` and `workflow_dispatch`, at the default branch. A pull request never sends.
- It tries again on a failed connection or a 5xx answer, and then fails the run. The summary is there already.
- Both workflows get the right `id-token: write`. It lets a job ask GitHub for the token that proves its identity. It
  gives no right to change anything in the repository.

## What was tested first, 2026-12-31

| Question | Answer |
|---|---|
| Can infra's Alchemy declare it? | By its source, yes: D1 with migrations and an EU location, Access, the timer and email. The trial deploy proves it |
| Can GitHub's machines reach `jrmuller.nl`? | Yes, with a sender name of our own. With Python's default name Cloudflare answers 403 with a challenge, for reading and sending alike |
| What does the token say for a local call? | The full path of the called workflow, `@` and the branch. It is valid for 5 minutes |
| Is 10 ms of computing time enough? | Probably. On the owner's machine a real report (2 to 18 KB) takes 0.04 to 1.1 ms with a check compiled beforehand, up to 7 ms the first time. Checking the signature takes 0.1 ms. The first deploy measures it on Cloudflare |

If Cloudflare ever does challenge the reports, the receiver alone moves to an address on `workers.dev`, outside the domain.
The app stays where it is.

## Decisions for ADR-0052

1. **Two Workers.** The login of the app then has no exception for a path, and a fault in the public one cannot show a
   page. D1 has no read-only access to offer the app; a test holds that the app only reads.
2. **A report is at most 200 KB,** instead of the 1 MB of ADR-0051, on both sides. The largest today is 18 KB. At about
   150 KB the check takes 3 ms; close to 1 MB it could exceed the free plan's limit every day.
3. **The check of the schema is compiled when the package is built** (Ajv, a build tool only) and loaded when the Worker
   starts, outside the 10 ms. It must give the same verdict as `check-jsonschema` on every example.
4. **The receiver learns a new field first.** The schema is closed, so a receiver that does not know a field refuses the
   report. A change to the format is released and deployed in the receiver, and only then does the program send it.
   Because control-tower calls the workflow from its own main, that takes two pull requests.
5. **The data stays in the EU.** D1 can set that only when the database is made.
6. **infra deploys built files.** The release carries `report-app.tar.gz`: both Workers, built, and all migrations. infra
   runs none of its code while it deploys.
7. **Migrations only add.** Alchemy refuses a release that lacks a migration it has applied. Going back is therefore a new
   release with the old code and all migrations.

## In infra

An issue and a pull request of its own there:

- The stack: the database, the login with the list of readers in a secret of its own, `REPORT_ALLOWED_EMAIL`, and the two
  Workers. The login is made before the app's address opens, as for the docs.
- Neither Worker has a `workers.dev` or preview address.
- After a deploy it checks that the app asks for a login, and that the receiver refuses a request without a token.
- **Taking the app offline never deletes the database,** with a test. From #233 on, the weekly records cannot be rebuilt.

## The order

1. **Pull request A in control-tower** ("Part of #230"): the package, its checks, ADR-0052, the ids and the release file.
2. A control-tower release.
3. infra's pull request, its release, and the deploy, started by hand.
4. Measuring the computing time on Cloudflare.
5. **Pull request B in control-tower** ("Closes #230"): the sending step. Not earlier: without a receiver the daily run
   would fail every day.
6. Done when control-tower's report shows in the app behind the login.

Pull request A also touches: a CI job for the package, Dependabot, the audit, tests and coverage in control-tower's own
`metrics.json`, the SBOM (which now assumes one lockfile), `features.toml`, a spec, the services map, README and CHANGELOG.

## From the owner

- **Before step 3:** the right to edit D1 on infra's Cloudflare token, and the readers' addresses, entered by the owner as
  a secret in infra.
- **Only if step 4 shows it is needed:** the paid plan, $5 a month.

## Risks

- **Cloudflare's bot protection can change.** The run then fails and the app shows the report as missing.
- **Anyone can call the receiver.** Without a valid token a request ends before the database. The free plan's 100,000
  requests a day are shared by the account, so a flood could stop the receiver and the app until midnight UTC. The static
  sites are not affected.
- **The database holds the open advisories of private repositories.** It is Internal information, which the policies now
  allow at Cloudflare.
