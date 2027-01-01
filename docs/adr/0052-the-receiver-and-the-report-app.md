---
status: Accepted
date: 2026-12-31
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0052: The receiver and the report app: two Workers with one database, built here and deployed by infra

- **Proposed:** 2026-12-31, for #230.
- **Accepted:** 2026-12-31, by the owner's merge of #239.
- **Component:** [`report-app/`](../../report-app), its [spec](../specs/report-app.md), and the file
  `report-app.tar.gz` on a release
- **Amends:** [ADR-0051](0051-the-report-format-version-1.md) point 4: a report is at most 200 KB, not 1 MB. And
  [ADR-0025](0025-python-for-ci-and-cli-typescript-for-browser-and-github.md) point 2: TypeScript is also used for
  Cloudflare Workers. Their other points stand.
- **Related:** [ADR-0050](0050-each-repository-reports-for-itself.md) (each repository reports for itself),
  [ADR-0048](0048-one-front-door.md) (the front door, which infra also deploys from a release), jan-ru/infra's
  ADR-0001 (infra owns the infrastructure)

## Context

ADR-0050 decided that each repository sends its daily report to an app behind a login. ADR-0051 decided what a report
holds. This ADR decides how the two parts at the other end are built:

- **the receiver,** at `https://intake.jrmuller.nl/report`, which takes a report and stores it;
- **the app,** at `https://report.jrmuller.nl`, which shows the reports to its readers.

Both are for Cloudflare Workers: small programs that Cloudflare runs for each request. The reports are stored in D1,
Cloudflare's database. Three facts shape the design:

- The receiver has to be open to the internet, because GitHub's machines call it. The app must never be open.
- The free plan gives a request 10 ms of computing time, and the account 100,000 requests a day.
- A Worker may not make program code from text while it runs. Ajv, a common tool that checks a JSON schema, normally
  does.

Nothing is deployed yet, and nothing is sent yet. What infra has to do is written here as a requirement.

## Decision

1. **Two Workers, one database.** The receiver is public and only answers with one fixed word. The app is behind the
   login. The login then needs no exception for one path, and a fault in the receiver cannot show a page. D1 cannot
   give the app a right to read only, so tests check that the app only reads.
2. **A report is at most 200 KB** (200,000 bytes). The program does not write a larger `report.json`, and the receiver
   refuses one. Today's reports are far smaller. The time to check a report grows with its size, and 1 MB could take
   too much of the 10 ms.
3. **The check of the schema is made when the package is built.** Ajv turns the schema into code at that moment. Ajv
   is a build tool only, but the receiver's file does hold a few small parts of Ajv and of ajv-formats (its checks of
   dates) that the check needs. A test gives every example of a report to the check, and the verdict
   must be the one its directory says.
4. **The receiver learns a new field first.** The schema is closed, so a receiver that does not know a field refuses
   the whole report. A change to the format is therefore released and deployed in the receiver first. Only then does
   the program send it. That takes two pull requests.
5. **The data stays in the EU.** infra must choose this when it makes the database. D1 cannot change it later.
6. **infra deploys built files.** A control-tower release carries `report-app.tar.gz`: the two Workers, built, and all
   migrations (the files that make or change the database's tables). infra needs to run none of this repository's
   code.
7. **Migrations only add.** A migration that was released is never changed or removed. To go back is to make a new
   release, with the old code and all migrations. Alchemy, infra's deploy tool, refuses a release that lacks a
   migration it has applied. That was read in its source; the first deploy has to confirm it.

### Who may send

GitHub gives a workflow run a signed token that says which repository, branch and run it is. The receiver believes
that token and not the report:

- The token must be signed by GitHub, be meant for this receiver and not be expired.
- The repository must be on the list, which is `sources.toml`, built into the package. The branch must be its default
  branch, and the run must be a daily one or one started by hand.
- The run must use control-tower's shared workflow `repository-report.yml`. **It is accepted at any commit, tag or
  branch of control-tower,** because each repository moves to a new version when it is ready, and control-tower itself
  uses the version on its own branch.
- The report must name the same repository, branch, run and attempt as the token and the list, and must say that it is
  private exactly when the repository is private or internal. When it has a link to its run, that must be the run in
  the token.

**The limit of this check:** whoever can write to a listed repository's default branch can send a false report about
that repository, and only about that one.

**GitHub can withdraw a key it signs with.** The receiver therefore fetches GitHub's public keys again when they are
more than 1 hour old. If that fails, it uses the keys it has until they are 24 hours old, and then refuses to decide:
it answers "keys" and stores nothing. The app treats the keys of its login in the same way, and then lets nobody in.

### Who may read

- **The login is checked twice.** Cloudflare Access asks for it before the app. The app then checks, on every request,
  the token that Access signed. Without its two settings the app refuses everyone.
- **The page has no script and loads nothing from elsewhere.** Every value is escaped, which means that a text in a
  report can never act as HTML.
- **A link leads to one of three places:** GitHub, an advisory on osv.dev, as on the daily page, or the app itself.
  The site that a reader opens is not told which page the link was on.
- **No personal data in logs.** Each Worker writes one line per request: the time, the status and a fixed word.
  Cloudflare's own log of requests can hold a reader's IP address, so it has to stay off.

### What infra has to do

The full list is in the [spec](../specs/report-app.md#what-infra-has-to-do). The points that must not be lost:

- The database is made in the EU, and Cloudflare's own log of requests stays off for both Workers.
- Neither Worker has a second address, on `workers.dev` or for previews. Such an address could be outside
  Cloudflare Access.
- The login is made before the app's address opens.
- After each deploy, infra checks that the app asks for a login, and that the receiver refuses a request without a
  token.
- **Taking the app offline never deletes the database.** From #233 on it holds the weekly records, which cannot be
  made again.

### What the sending step has to do

The second pull request adds the step that sends a report, as the last step of the shared workflow. It must:

- send whenever `report.json` exists, also when a part could not be read. Otherwise an incomplete report would look
  like a missing one;
- send only for a daily run or one started by hand, on the default branch. A pull request never sends;
- give a sender name of its own, because of Cloudflare's bot check (see below);
- try again when the connection fails, and after an answer 429 (too many requests) or 5xx (a fault at the other end).
  A connection that breaks while sending counts too: the receiver may answer before it has read the whole report;
- keep trying for more than 60 seconds, because the receiver asks for GitHub's keys at most once a minute. After that,
  it fails the run;
- have the right `id-token: write` in both workflows, the shared one and the one that calls it. It lets a run ask
  GitHub for its signed token, and gives no right to change anything in the repository.

### The language

The two Workers are TypeScript, in a package of their own with its own lockfile, as github-config is. Workers are made
for JavaScript in the first place. Cloudflare also offers Python for them, which was not tried here. This is a new
part and not a port of a Python program, so the comparison that ADR-0025 point 5 asks for does not apply. The scripts
stay Python, and the rules about one repository stay in them.

## What was tested

On 2026-12-31:

- **GitHub's machines can reach the domain.** Cloudflare's bot check refuses Python's default sender name, but not a
  name of our own.
- **The computing time,** on the owner's machine, with made-up reports. The figures say what to expect, not what
  Cloudflare will measure. That is still to be done, after the first deploy. The app's first
  page took about 15 ms more until its numbers were written without JavaScript's language settings. A test keeps those
  out.

| Step | Time |
|---|---|
| Read and check a small report (3 KB) | 0.04 ms |
| The same for 18 KB | 0.2 ms |
| The same for almost 200 KB | 2 ms |
| The very first check after a start, also of a small report | 7 to 8 ms |
| The app's first page after a start, with nine small reports, without the login check | 4 ms |
| The same page later | 0.5 ms |
| Check the signature of a token | less than 0.1 ms |

## Amended

On 2026-12-31, by the pull request that adds the sending step (#230):

- **Both Workers are deployed,** by jan-ru/infra. The app's readers are those of the documentation sites, by the owner's
  choice.
- **Cloudflare's bot check also looks at how a program connects,** not only at its name. On GitHub's machines it refused
  the curl of Ubuntu 24.04 every time and that of 26.04 never. Python 3.14 got through on both.
- **The sending step therefore also tries again after a 403 that is not the receiver's own answer.** A refusal by the
  receiver itself fails at once.
- **After 409 `older-run` the run does not fail:** the receiver has the report of a newer run.
- **The computing time was measured on Cloudflare,** in its dashboard, on the first day. The first report that was stored
  (2.5 KB, on a start that had to fetch GitHub's keys) took almost 19 ms. Of the app's 13 requests, half took about
  2.4 ms and the slowest about 14 ms. Both slowest ones are over the free plan's 10 ms, and more than was expected above.
  Cloudflare stopped neither, and counted no errors. It may stop such requests, so this is measured again with more
  repositories (#231). The paid plan is the way out, and the owner's choice.

## Consequences

- Good: no key is stored for sending, and none has to be renewed.
- Good: if Cloudflare Access is switched off or passed by, the app still refuses a request without a token that Access
  signed for it.
- Bad: the app does not check the list of readers. A wrong name on that list, or a rule there that lets everyone in,
  does open the reports.
- Good: the logic uses web standards, so its tests run in Node without a Cloudflare account.
- Good: no framework and no runtime dependency to keep up to date, except the small parts of Ajv and ajv-formats in
  the receiver's file.
- Bad: control-tower has a second TypeScript package, with its own lockfile, updates and advisories. A release's
  component list (SBOM) covers both.
- Bad: a repository that joins needs a control-tower release and a deploy before its reports are accepted.
- Bad: a new field in the format takes two pull requests, with a release and a deploy between them.
- Bad: a key that GitHub withdraws is still accepted for up to an hour, and for up to 24 hours when GitHub's keys
  cannot be fetched.
- Bad: the first check after a start comes close to the 10 ms. If Cloudflare stops such requests, the paid plan allows
  more time.
- Bad: anyone can call the receiver. A request without a valid token never reaches the database, but it does count for
  the account's 100,000 a day. A flood could stop the receiver and the app until midnight UTC.
- Bad: Cloudflare can change its bot check. Reports would then be refused, and the app would show them as missing. The
  receiver could move to another address without the app.
- Neutral: only the latest report of each repository is stored. The weekly records of ADR-0050 follow in #233.
- Neutral: control-tower's own report is sent only after the first deploy, by a second pull request. Without a
  receiver the daily run would fail every day.
- Neutral: github-config declares the check `report-app` as required on main. That is not applied yet, so until then
  GitHub does not stop a merge when this check fails.
- Neutral: the front door links to the app (#240). The link says where the reports are, and nothing about what they hold.

## Alternatives considered

- **One Worker, with one path that needs no login.** One part less, but the login would have an exception, and one
  mistake in it could open the reports.
- **Pages made with a framework.** More comfort for pages that react to the reader. These pages only show text and
  tables, and a framework would bring scripts and many packages.
- **A schema library that runs in the Worker.** Ajv would make code from text, which a Worker refuses. Another library
  would be a runtime dependency, and could read the schema in a slightly different way.
- **Let Cloudflare tell the app who is logged in** (`ctx.access`), instead of checking the token. Less code in the
  app. But the receiver needs the same check for GitHub's token anyway, and our own check can be tested without
  Cloudflare.
- **infra builds the Workers from the source.** No extra file on the release, but infra would run this repository's
  build and its packages in the job that holds the keys to Cloudflare.

## Amended, 2027-01-01: three Workers, not two ([ADR-0054](0054-traffic-counts-and-warnings.md))

Point 1: a third Worker, `traffic.js`, reads Cloudflare's counts of the traffic every hour, stores them in the same
database and warns the owner by email. It has no address. `report-app.tar.gz` (point 6) therefore holds three Workers.
The rest of this ADR is unchanged.

## Amended, 2027-01-01: the app works out the missing figures and the groups of gates ([ADR-0055](0055-the-same-figures-for-every-repository.md))

Under "The language": the app works out two things about one repository itself, in TypeScript: which expected figures
are missing, and the groups in which its gates are shown. All other rules about one repository stay in the Python
scripts. The rest of this ADR is unchanged.
