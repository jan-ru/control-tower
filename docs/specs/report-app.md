# The receiver and the app of the daily reports

- **Date:** 2026-12-31
- **Status:** jan-ru/infra deployed both on 2026-12-31 (#230). control-tower sends its report; the other repositories
  follow (#231, #232). The page `/traffic` and the third Worker are built and not deployed yet (#255)
- **Decision records:** [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (each repository reports for
  itself), [ADR-0051](../adr/0051-the-report-format-version-1.md) (the format),
  [ADR-0052](../adr/0052-the-receiver-and-the-report-app.md) (the receiver and the app: what was chosen, and why),
  [ADR-0054](../adr/0054-traffic-counts-and-warnings.md) (the third Worker, which counts the traffic),
  [ADR-0055](../adr/0055-the-same-figures-for-every-repository.md) (the same figures and groups of gates for every
  repository)
- **Code:** [`report-app/`](../../report-app): [`build.ts`](../../report-app/build.ts) (what is generated and built),
  [`src/receiver.ts`](../../report-app/src/receiver.ts) (the receiver's checks),
  [`src/workers/receiver.ts`](../../report-app/src/workers/receiver.ts) (the receiver as a Worker),
  [`src/list.ts`](../../report-app/src/list.ts) (a listed repository),
  [`src/figures.ts`](../../report-app/src/figures.ts) (the expected figures and the groups of gates),
  [`src/jwt.ts`](../../report-app/src/jwt.ts) (the check of a token),
  [`src/keys.ts`](../../report-app/src/keys.ts) (an issuer's public keys),
  [`src/store.ts`](../../report-app/src/store.ts) (the latest report per repository),
  [`src/model.ts`](../../report-app/src/model.ts) (what the app shows, as data),
  [`src/app.ts`](../../report-app/src/app.ts) (the app's answers),
  [`src/cloudflare/access.ts`](../../report-app/src/cloudflare/access.ts) (the login),
  [`src/workers/app.ts`](../../report-app/src/workers/app.ts) (the app as a Worker),
  [`src/html.ts`](../../report-app/src/html.ts) (the escaping), [`src/style.ts`](../../report-app/src/style.ts) (the
  style and its policy), [`src/pages/`](../../report-app/src/pages) (the pages),
  [`src/database.ts`](../../report-app/src/database.ts) (what is used of the database),
  [`src/report.ts`](../../report-app/src/report.ts) (a report as a type) and
  [`migrations/`](../../report-app/migrations) (the database's tables); tests in
  [`report-app/test/`](../../report-app/test) (Vitest); CI in
  [`report-app.yml`](../../.github/workflows/report-app.yml); updates in
  [`dependabot.yml`](../../.github/dependabot.yml)
- **Related:** [traffic](traffic.md) (the third Worker and the page `/traffic`, with their code),
  [repository report](repository-report.md) (the report and its format), [collector](collector.md)
  (`sources.toml`)

## Goal

The daily reports of the repositories arrive in one place, and the owner reads them there. A repository that is not
listed cannot report, and a document that is not a report is not stored.

## Decisions

- **The list is `sources.toml`, built into the package.** A repository is added in one place, and nothing is read at run
  time.
- **The schema's check is compiled at build time.** A Worker may not make code from text. The check is that of
  [`report.v1.schema.json`](../../schema/report.v1.schema.json), the schema the program holds its report against.
- **A page is HTML made on the server, without a script.** One function makes all HTML and escapes every value.
- **The app checks the login itself,** also though Cloudflare Access does so before it.
- **The app works out which figures are missing** (ADR-0055), when it shows a page. The report does not hold it, so the
  summary of a repository's own run on GitHub does not show it.
- **No runtime dependency.** Ajv, ajv-formats, esbuild and smol-toml are build tools. The compiled check does need a few
  small parts of Ajv and ajv-formats, and the build puts them in the receiver's file.

## Usage

In `report-app/`: `pnpm install`, then `pnpm check`. `pnpm generate` writes `src/generated/`, and `pnpm bundle` writes
the [built files](#the-built-files-and-the-contract-with-infra) into `dist/`. Neither is in git.

## What infra has to do

These are requirements for jan-ru/infra, for the receiver and the app. Those for the third Worker, `traffic.js`, are in
[its spec](traffic.md#what-infra-has-to-do). Nothing in this repository does or checks them.

- **Addresses:** the receiver is at `https://intake.jrmuller.nl` and the app at `https://report.jrmuller.nl`. Neither
  has a `workers.dev` or a preview address.
- **The login:** the app is behind Cloudflare Access, for the readers of the documentation sites: one list for both, by
  the owner's choice. The login is made before the app's address opens.
- **The database** is made in the EU, which cannot be changed later. Taking the app offline never deletes it: from #233
  on, it holds weekly records that cannot be made again.
- **Logs:** Cloudflare's log of requests is off for both Workers, because it can hold a reader's IP address.
  The one line that each Worker writes per request stays on.
- **After a deploy,** two checks. The app asks for a login. And the receiver answers 401 and `token` to a `PUT` on
  `/report` with `content-type: application/json` and no token.
- **The compatibility date,** which tells Cloudflare which version of its rules a Worker expects, is 2026-06-01. With
  that date the receiver and the app ran on 2026-12-31 in workerd 1.20260730 (Cloudflare's own program for Workers)
  with a local D1. They needed no compatibility flag.

## Behaviour

Each statement cites the Vitest tests that prove it (ADR-0016), run by `pnpm check` in `report-app.yml`.

### The list

- The list holds one entry per repository of `sources.toml`, with its name, id and default branch, in order, also when a
  repository is two sources.
  `report-app/test/list.test.ts::the list of repositories::gives one entry per repository in order, also when a repository is two sources`
  `report-app/test/list.test.ts::the list of repositories::is generated from sources.toml`
- A source without a name, an id or a default branch stops the build, naming the repository where there is one.
  `report-app/test/list.test.ts::the list of repositories::throws, naming the repository, when a source has no id or default_branch`
- A `sources.toml` without a source stops the build.
  `report-app/test/list.test.ts::the list of repositories::throws when the document has no source`
- An entry keeps which figures do not apply to the repository, each with its reason, only when a source says so.
  `report-app/test/list.test.ts::the list of repositories::keeps which figures do not apply, each with its reason, and only when a source says so`
- A `not_applicable` that is not a table with entries, that names a figure the app does not know or that gives no
  reason stops the build, naming the repository.
  `report-app/test/list.test.ts::the list of repositories::throws, naming the repository, for a figure it does not know or one without a reason`
- The app knows the same figures as the check of `sources.toml`.
  `report-app/test/list.test.ts::the list of repositories::knows the same figures as the check of sources.toml`

### The check of the schema

- The compiled check accepts every valid example of a report and refuses every invalid one, as `scripts/validate.sh`
  does.
  `report-app/test/validate.test.ts::the compiled check of the schema::finds examples of both kinds`
  `report-app/test/validate.test.ts::the compiled check of the schema::gives every example the verdict of its directory`
- A date that has the shape of a date and is none is refused.
  `report-app/test/validate.test.ts::the compiled check of the schema::checks a date, not only its shape`
- The compiled check makes no code from text and needs no other module.
  `report-app/test/validate.test.ts::the compiled check of the schema::runs no code from text and needs no other module`
- The type that the app reads a report with has every object of the schema, with the same names.
  `report-app/test/report.test.ts::the report as a type::has every object of the schema, with the same names`

### The built files, and the contract with infra

A control-tower release carries `report-app.tar.gz`, which infra deploys without running any code of this repository.
What infra has to set and check is under [What infra has to do](#what-infra-has-to-do).

- It holds, at its top level, `receiver.js`, `app.js`, `traffic.js` and `migrations/`. `pnpm bundle` writes the same
  into `dist/`.
  `report-app/test/bundle.test.ts::the built files::are the three Workers and the migrations`
  `scripts/test_self_metrics.py::Workflow::test_metrics_yml_releases_a_tag_with_its_assets_through_the_shared_workflow`
- All three Workers are ES modules without imports. None makes code from text or names a `node:` module.
  `report-app/test/bundle.test.ts::the check of built code::names code made from text and another module, and nothing else`
  `report-app/test/bundle.test.ts::the built files::hold no code made from text and need no other module`
- The receiver and the app each have a default export with `fetch`. `traffic.js` has none: it runs on a schedule.
  `report-app/test/bundle.test.ts::the built files::that answer requests each have a default export with fetch`
  `report-app/test/bundle.test.ts::the built files::have a Worker for the count that runs on a schedule and answers no request`
- Of the two that answer requests, only the receiver holds the schema check, and only it writes to the database.
  `report-app/test/bundle.test.ts::the built files::keep the schema check and the writing of the database in the receiver`
- The receiver and the app have the D1 database as `DB`, with the tables of `migrations/`. The app also has two plain
  settings: `ACCESS_AUDIENCE`, the audience tag of its Access application, and `ACCESS_TEAM`, the team's address, such
  as `https://example.cloudflareaccess.com`.
  `report-app/test/bundle.test.ts::the built files::read the database and the settings by the names that infra gives them`
- No Worker uses code that depends on a language setting (a locale). Its first use after a start took
  about 15 ms on the owner's machine, where the free plan gives a request 10.
  `report-app/test/bundle.test.ts::the built files::hold no code that depends on a locale, whose first call takes too long after a start`

### The check of a token

- A token signed with RS256 by a key of the issuer, for the issuer and the audience, gives its claims. The audience
  is a text or a list that holds it.
  `report-app/test/jwt.test.ts::the check of a token::gives the claims of a good token`
  `report-app/test/jwt.test.ts::the check of a token::takes an audience in a list that holds it`
- A token of another issuer or for another audience is refused.
  `report-app/test/jwt.test.ts::the check of a token::refuses another issuer`
  `report-app/test/jwt.test.ts::the check of a token::refuses another audience`
- A token without an expiry is refused, and so is one that expires now or earlier: there is no leeway. Such a token
  costs no key.
  `report-app/test/jwt.test.ts::the check of a token::refuses a token without an expiry`
  `report-app/test/jwt.test.ts::the check of a token::refuses an expired token, also at the second it expires, without asking for a key`
- A token that starts or was issued more than 60 seconds ahead is refused.
  `report-app/test/jwt.test.ts::the check of a token::refuses a token that starts or was issued more than a minute ahead`
- Another algorithm than RS256, a `crit` header, a missing or an unknown key id is refused.
  `report-app/test/jwt.test.ts::the check of a token::refuses every algorithm but RS256`
  `report-app/test/jwt.test.ts::the check of a token::refuses a header with crit`
  `report-app/test/jwt.test.ts::the check of a token::refuses a token without a kid or with an unknown one`
- A changed token, or one signed by another key, is refused.
  `report-app/test/jwt.test.ts::the check of a token::refuses a changed payload or signature`
  `report-app/test/jwt.test.ts::the check of a token::refuses a token signed by another key under the same kid`
- A token is refused when it has not three parts, when a part is not base64url, when the header or the payload is not
  a JSON object, or when it is longer than 8,192 characters.
  `report-app/test/jwt.test.ts::the check of a token::refuses a token that has not three parts`
  `report-app/test/jwt.test.ts::the check of a token::refuses text that is not base64url or not a JSON object, without asking for a key`
  `report-app/test/jwt.test.ts::the check of a token::refuses a payload that is a list or null`
  `report-app/test/jwt.test.ts::the check of a token::takes a token of 8,192 characters and refuses one of 8,193`
- When the keys cannot be had, the check gives no verdict: it throws.
  `report-app/test/jwt.test.ts::the check of a token::throws when the keys cannot be had`

### The keys of an issuer

- The keys are fetched with a limit of 5 seconds and kept, for verifying only.
  `report-app/test/keys.test.ts::the keys of an issuer::fetches once for two calls, with a time limit of 5 seconds`
- An unknown key id fetches them again, at most once in 60 seconds. A new answer replaces the old keys.
  `report-app/test/keys.test.ts::the keys of an issuer::fetches again for an unknown key, but at most once in 60 seconds`
  `report-app/test/keys.test.ts::the keys of an issuer::replaces the old keys with those of a new answer`
- A set of keys older than 1 hour, counted from its last good fetch, is fetched again before a key of it is used, at
  most once in 60 seconds. A key the issuer has withdrawn is then unknown.
  `report-app/test/keys.test.ts::the keys of an issuer::fetches again before using a key of a set older than an hour, so a withdrawn key is then unknown`
  `report-app/test/keys.test.ts::the keys of an issuer::fetches once per 60 seconds while an old set cannot be refreshed`
- While the keys cannot be fetched, or a fetch is under way, a known key stays usable until the set is 24 hours old.
  Then the call throws.
  `report-app/test/keys.test.ts::the keys of an issuer::keeps a known key usable while the fetching fails`
  `report-app/test/keys.test.ts::the keys of an issuer::uses a known key while the fetching fails, until the set is 24 hours old`
  `report-app/test/keys.test.ts::the keys of an issuer::answers a request beside the refresh with the known key, without waiting`
- After a failed fetch, and while the first one is under way, an unknown key is not called unknown: the call throws,
  without a text.
  `report-app/test/keys.test.ts::the keys of an issuer::throws for every unknown key within 60 seconds of a failed fetch, without a fetch or a text`
  `report-app/test/keys.test.ts::the keys of an issuer::does not call a key unknown while the first fetch is still under way`
- Only an RSA key for signing with RS256, with a key id, is used. It need not name its
  algorithm.
  `report-app/test/keys.test.ts::the keys of an issuer::skips a key that is not RSA or not for signing`
  `report-app/test/keys.test.ts::the keys of an issuer::uses a key that names no algorithm`

### The stored reports

- One report is kept per repository, by its id: a first one is stored.
  `report-app/test/store.test.ts::the stored reports::stores a first report`
- The report of a newer run, or of a newer attempt of the same run, replaces it.
  `report-app/test/store.test.ts::the stored reports::replaces the report with that of a newer run, also of a lower attempt`
  `report-app/test/store.test.ts::the stored reports::replaces the report with that of a newer attempt of the same run`
- The same run and attempt again is stored, with the new time of receipt.
  `report-app/test/store.test.ts::the stored reports::stores the same run and attempt again, with the new time of receipt`
- An older run, or an older attempt of the same run, is called `older-run` and does not replace the report.
  `report-app/test/store.test.ts::the stored reports::changes nothing for an older run or an older attempt, also not an older run of a higher attempt`
- Keeping a report removes those of repositories that are no longer listed, also when the arriving one is older.
  `report-app/test/store.test.ts::the stored reports::removes the report of a repository that is no longer listed, also when the arrival is older`
- With an empty list nothing is kept and nothing is removed: the call throws.
  `report-app/test/store.test.ts::the stored reports::refuses an empty list and keeps what is stored`
- Storing and removing are one transaction.
  `report-app/test/store.test.ts::the stored reports::sends both statements of keeping in one batch`
  `report-app/test/store.test.ts::the database of the tests::runs a batch as one transaction`
- The latest reports are those of listed repositories only, each with its time of receipt.
  `report-app/test/store.test.ts::the stored reports::gives the latest report of each listed repository only`
- The text of a report is stored as it is, quotes and SQL included.
  `report-app/test/store.test.ts::the stored reports::gives back a report with quotes and SQL as it was`

### The receiver

A request is answered with one word, by the first of these checks that fails.

- Of two checks that fail, the earlier one gives the answer.
  `report-app/test/receiver.test.ts::the receiver::answers with the earlier of two checks that fail, and leaves the database alone`
- No body is read before the token and its claims hold.
  `report-app/test/receiver.test.ts::the receiver::reads no body before the token and its claims hold`
- A request refused before the report is stored never touches the database.
  `report-app/test/receiver.test.ts::the receiver::answers with the earlier of two checks that fail, and leaves the database alone`
- Every answer is that word and a newline, as `text/plain; charset=utf-8` with `Cache-Control: no-store` and
  `X-Content-Type-Options: nosniff`.
  `report-app/test/receiver.test.ts::the receiver::stores a report and says so, in plain text that is not kept or sniffed`
- Another path than `/report` is answered 404 `not-found`.
  `report-app/test/receiver.test.ts::the receiver::answers not-found for another path, before any other check`
- Another method than PUT is answered 405 `method`, with `Allow: PUT`.
  `report-app/test/receiver.test.ts::the receiver::answers method for another method than PUT, and names PUT`
- A content type other than `application/json`, with or without a charset, is answered 415
  `content-type`.
  `report-app/test/receiver.test.ts::the receiver::takes application/json with or without a charset, and no other content type`
- A `Content-Length` over 200,000, or one that is no number, is answered 413 `too-large` before the token is
  looked at.
  `report-app/test/receiver.test.ts::the receiver::refuses a Content-Length over the limit, or one that is no number, before the token`
- A request without `Authorization: Bearer <token>` is answered 401 `token`, and no key is asked for.
  `report-app/test/receiver.test.ts::the receiver::refuses a request without a token, without asking for a key`
- A token that does not hold, by the check above, for the issuer `https://token.actions.githubusercontent.com`
  and the audience `https://intake.jrmuller.nl`, is answered 401 `token`.
  `report-app/test/receiver.test.ts::the receiver::refuses a token that does not hold`
- When the issuer's keys cannot be had, the answer is 503 `keys`: the token is not refused.
  `report-app/test/receiver.test.ts::the receiver::answers keys, not token, when the keys cannot be had`
- A token whose `repository_id` is not the id of a listed repository, written as that number, is answered 403
  `not-listed`.
  `report-app/test/receiver.test.ts::the receiver::refuses a repository that is not listed, by its id as a text`
- A `ref` other than the default branch of the list is answered 403 `branch`.
  `report-app/test/receiver.test.ts::the receiver::refuses another ref than the default branch of the list`
- An `event_name` other than `schedule` or `workflow_dispatch` is answered 403 `event`.
  `report-app/test/receiver.test.ts::the receiver::takes a scheduled or a dispatched run, and no other event`
- A `job_workflow_ref` that is not control-tower's `repository-report.yml`, at whatever ref, is answered 403
  `workflow`.
  `report-app/test/receiver.test.ts::the receiver::takes the shared workflow of control-tower at any ref, and no other workflow`
- A body of more than 200,000 bytes is answered 413 `too-large`, whatever the request says of its length. It is
  read no further than the limit.
  `report-app/test/receiver.test.ts::the receiver::takes a body of 200,000 bytes and refuses one of 200,001`
  `report-app/test/receiver.test.ts::the receiver::counts the body while it reads, without a Content-Length and with one that lies`
  `report-app/test/receiver.test.ts::the receiver::stops reading a body at the limit and cancels it`
  `report-app/test/receiver.test.ts::the receiver::refuses a body over the limit also when cancelling it fails or never ends`
  `report-app/test/receiver.test.ts::the receiver::counts bytes, not characters`
- A body that is not UTF-8 or not JSON is answered 400 `json`.
  `report-app/test/receiver.test.ts::the receiver::refuses a body that is not UTF-8 or not JSON`
- A body that does not fit the schema is answered 422 `schema`.
  `report-app/test/receiver.test.ts::the receiver::refuses a body that does not fit the schema`
- A report whose repository id, name or default branch, or whose run or attempt, is not that of the token and the
  list is answered 422 `mismatch`. A claim equals a number only when it is written as that number. A report whose
  run url, when it has one, is not `https://github.com/<the token's repository>/actions/runs/<its run_id>` is answered
  the same.
  `report-app/test/receiver.test.ts::the receiver::refuses a body about another repository, branch or run than the token's`
  `report-app/test/receiver.test.ts::the receiver::takes a run url only when it is that of the token's run, and a report without one`
- A report is `private` when the token's `repository_visibility` is `private` or `internal`, and not when it is
  `public`. Otherwise, and with another or no visibility, the answer is 422 `mismatch`.
  `report-app/test/receiver.test.ts::the receiver::holds the visibility of the token against whether the report says private`
- A run older than the stored one is answered 409 `older-run`, and the stored report stays.
  `report-app/test/receiver.test.ts::the receiver::answers older-run for a run older than the stored one, and keeps that one`
- A report that passes every check is stored, as the text that was checked, with the time of receipt, and
  answered 200 `stored`.
  `report-app/test/receiver.test.ts::the receiver::stores a report and says so, in plain text that is not kept or sniffed`
  `report-app/test/receiver.test.ts::the receiver::stores the text that was checked, as it was sent`
- Storing a report removes those of repositories that are no longer listed.
  `report-app/test/receiver.test.ts::the receiver::removes the reports of repositories that are no longer listed`
- Anything unexpected, such as a database that fails, is answered 500 `error`.
  `report-app/test/receiver.test.ts::the receiver::answers error when something unexpected fails, without its text`
- Each request is one log line: the time, the status and the word.
  `report-app/test/receiver.test.ts::the receiver::logs one line per request, with the time, the status and the word`
- No answer and no log line holds a value of the request, or the text of an error.
  `report-app/test/receiver.test.ts::the receiver::puts no value of a request in an answer or a log line`
  `report-app/test/receiver.test.ts::the receiver::answers error when something unexpected fails, without its text`
- As a Worker it uses the database `DB`, the list of the package and GitHub's published keys, which it keeps between
  requests, and it reads the clock for each one.
  `report-app/test/receiver.test.ts::the receiver's entry::asks GitHub's keys once for two requests, takes its database, and reads the clock for each`

### The expected figures and the groups of gates

- Six figures are expected of every measurement: tests, coverage, type errors, lint errors, secrets found and the
  OpenSSF Scorecard. One that is left out is missing. One that is 0 is measured.
  `report-app/test/figures.test.ts::the expected figures::are not missing when all six are measured, also when each is 0`
  `report-app/test/figures.test.ts::the expected figures::are each missing when they alone are left out, and all without quality and security`
- A figure that does not apply to the repository, by the list, is not missing.
  `report-app/test/figures.test.ts::the expected figures::are not missing when they do not apply, also when they are measured all the same`
- Each measurement that lacks a figure gives one flag, of level note and area measurement, such as "Expected, not
  measured: type errors, lint errors", with its artifact when it has one. A report without measurements gives none.
  `report-app/test/figures.test.ts::the flags of what is missing::are one note per measurement that lacks a figure, with its artifact when it has one`
  `report-app/test/figures.test.ts::the flags of what is missing::are none for a report without measurements or with an empty list`
- A gate belongs to a group by the words of its name, in small letters or capitals. The groups with their words are
  Tests (test, tests, pytest, coverage), Types (typecheck, types, ty), Lint (lint, ruff, actionlint), Build (build),
  Dependencies (deps, deptry) and Features (features).
  `report-app/test/figures.test.ts::the groups of gates::are found by each of their words, whatever the capitals and the signs between words`
- The first group in that order that has one of the words is the gate's. Only a whole word counts. A gate that fits none
  is under Other checks.
  `report-app/test/figures.test.ts::the groups of gates::are the first that fits, by whole words only, and the others when none fits`
- The six groups are always there, in that order, also without a gate. Other checks comes last, only when it holds one.
  `report-app/test/figures.test.ts::the groups of gates::are always six in one order, also when empty, and the others come last and only with a gate`

### The overview

What the app shows is worked out from the list, the latest reports and a time that is given to it.

- There is one row per listed repository, in the list's order, whatever is stored.
  `report-app/test/model.test.ts::the rows of the overview::has one row per listed repository, in the list's order, whatever is stored`
- A repository is `never` without a report, `missing` when its report is more than 36 hours old by its time of
  receipt, else `incomplete` when the report names a part that was not read, and else `read`.
  `report-app/test/model.test.ts::the rows of the overview::has one row per listed repository, in the list's order, whatever is stored`
  `report-app/test/model.test.ts::the rows of the overview::calls a report missing when it is more than 36 hours old, and not at 36 hours`
  `report-app/test/model.test.ts::the rows of the overview::calls a report incomplete when it names a part that was not read`
  `report-app/test/model.test.ts::the rows of the overview::calls an old incomplete report missing, and keeps what was not read`
- The missing repositories are those that are `never` or `missing`.
  `report-app/test/model.test.ts::the rows of the overview::names as missing the repositories that never reported or whose report is too old`
- What needs attention is the flags of every stored report and of the figures it lacks, also of a missing one, by
  level: critical, failed, high, late, stale, note, unknown. Within a level they keep the list's order, then the
  report's, and the missing figures come after the report's own.
  `report-app/test/model.test.ts::what needs attention::orders the flags by level, then by the list, then as the report has them, also of an old report`
  `report-app/test/model.test.ts::what needs attention::adds the expected figures that a report lacks after its own notes, and changes no report`
- The missing figures are those of the measurements in the report, also when a newer one could not be read.
  `report-app/test/model.test.ts::what needs attention::takes the missing figures from the measurements in the report, also when one could not be read`
- A figure that does not apply to a repository, by the list, is not among them. That holds for that repository only.
  `report-app/test/model.test.ts::what needs attention::leaves out the figures that the list says do not apply to that repository, and to no other`
- The report's own flags are passed on unchanged, the stored report stays as it was, and a repository without a report
  has no flag.
  `report-app/test/model.test.ts::what needs attention::passes on the flags of a report as they are, and has none for a repository without a report`
  `report-app/test/model.test.ts::what needs attention::adds the expected figures that a report lacks after its own notes, and changes no report`
- A direct dependency, by ecosystem and name, is a difference when two or more repositories have it and not all with
  the same versions, over all of a repository's artifacts. Each version names its repositories, in the list's order.
  `report-app/test/model.test.ts::the differences between repositories::lists a dependency that two repositories have at different versions, naming who has each`
  `report-app/test/model.test.ts::the differences between repositories::lists none for one version, or for two artifacts of one repository`
  `report-app/test/model.test.ts::the differences between repositories::shows both versions of one repository once another has a third or only one of them`
  `report-app/test/model.test.ts::the differences between repositories::lists none when every repository has exactly the same versions`
- Runtime and development dependencies both count, and are compared with each other.
  `report-app/test/model.test.ts::the differences between repositories::compares runtime and development dependencies with each other`
- A dependency without a version is skipped.
  `report-app/test/model.test.ts::the differences between repositories::skips a dependency without a version, and a report without dependencies`
- The differences are those of every stored report, also a missing or an incomplete one.
  `report-app/test/model.test.ts::the differences between repositories::compares the reports of old and incomplete repositories too`
- The differences are sorted by name, then ecosystem.
  `report-app/test/model.test.ts::the differences between repositories::keeps the ecosystems apart and sorts by name, then ecosystem`
- Versions are listed the highest first, by their dotted numbers, however large. A pre-release, as `-beta.2` or
  `rc1`, is below its release. Within a pre-release, numbers compare as numbers and are below text. A version that does
  not start with a number is below those that do, ordered as text.
  `report-app/test/model.test.ts::the differences between repositories::orders versions by their numbers, the highest first, a pre-release below its release, other text last`
  `report-app/test/model.test.ts::the differences between repositories::compares numbers that are too large for a number exactly`
- What follows a `+` in a version is ignored. Versions that are then equal, such as `1.0` and `1.0.0`, are ordered as
  text.
  `report-app/test/model.test.ts::the differences between repositories::ignores what follows a + and orders versions that are then equal as text`
- The order of versions does not depend on the order they come in.
  `report-app/test/model.test.ts::the differences between repositories::gives the same order whatever order the versions come in`

### The HTML

- The marks `& < > " '` of every value are escaped, in text and in attributes.
  `report-app/test/html.test.ts::the function that makes HTML::escapes the five marks in text and in attributes`
- A list is joined without anything between its items.
  `report-app/test/html.test.ts::the function that makes HTML::joins a list without commas, also a list in a list`
- Only HTML that the function itself made, and the style, is not escaped.
  `report-app/test/html.test.ts::the function that makes HTML::does not escape its own HTML twice`
  `report-app/test/html.test.ts::the function that makes HTML::trusts only what it made, not an object that looks like it`
- 0 is shown; a value that is left out shows nothing.
  `report-app/test/html.test.ts::the function that makes HTML::shows 0 and an empty text, and nothing for undefined`

### The login

- A reader is let in with a token in `Cf-Access-Jwt-Assertion` that holds, by the check above, for the team's address as
  issuer and the app's audience. No other header counts.
  `report-app/test/access.test.ts::the check of the login::lets in a reader with a good token of the team, for this app`
  `report-app/test/access.test.ts::the check of the login::refuses a request without the header, also with the token in a cookie`
  `report-app/test/access.test.ts::the check of the login::refuses a token of another issuer, for another app, expired or signed by another key`
- Without an audience, or without a team whose address is `https://<name>.cloudflareaccess.com`, everyone is refused.
  `report-app/test/access.test.ts::the check of the login::refuses everyone when the audience is empty or missing, also a token with an empty one`
  `report-app/test/access.test.ts::the check of the login::refuses everyone when the team is empty, missing or not a team's address of Access`
- When the team's keys cannot be had, everyone is refused.
  `report-app/test/access.test.ts::the check of the login::refuses when the team's keys cannot be had`
- As a Worker the app uses the database `DB`, the list of the package, and the settings `ACCESS_AUDIENCE` and
  `ACCESS_TEAM`. It fetches the keys from `<team>/cdn-cgi/access/certs` and keeps them between requests.
  `report-app/test/access.test.ts::the app's entry::asks the team's keys once for two requests, takes its database, and reads the clock for each`
- Without those settings nothing is fetched.
  `report-app/test/access.test.ts::the app's entry::refuses everyone, and fetches nothing, while the audience or the team is not configured`

### The app

- Who is not let in gets 403 and the word `login` for every path and method. The database is not touched.
  `report-app/test/app.test.ts::the app::answers login to every path and method of who is not logged in, and leaves the database alone`
- Another method than GET or HEAD is answered 405, with `Allow: GET, HEAD`. HEAD is answered as GET, without the page.
  `report-app/test/app.test.ts::the app::answers only GET and HEAD, and names them`
  `report-app/test/app.test.ts::the app::answers HEAD as GET, without the page`
- `/` is the overview, and `/<owner>/<name>` the page of a listed repository, also when its name starts with a dot or it
  never reported.
  `report-app/test/app.test.ts::the app::shows the overview at the root, with every listed repository`
  `report-app/test/app.test.ts::the app::shows the page of a listed repository, also one whose name starts with a dot`
  `report-app/test/app.test.ts::the app::shows a page for a listed repository that never reported`
- `/traffic` is the page of the [traffic](traffic.md#the-page). The overview links to it.
  `report-app/test/app.test.ts::the app::shows the traffic of the last 31 days, today included`
  `report-app/test/app.test.ts::the app::links from the overview to the traffic`
- Any other path is answered 404, also a listed name that is encoded.
  `report-app/test/app.test.ts::the app::answers not found for any other path, encoded or not, and leaves the database alone`
- Anything unexpected is answered 500, with a short page that does not name the error.
  `report-app/test/app.test.ts::the app::answers an unexpected failure with a short page that does not name it`
  `report-app/test/app.test.ts::the app::answers an unexpected failure of the login's check without a page's data`
- Every answer allows no script, no frame and nothing from another address, only the page's own style by its hash. It
  may not be stored, and is for HTTPS only.
  `report-app/test/app.test.ts::the app::sends the protecting headers with every answer, with the hash of the style in the page`
- The app only reads: it runs `SELECT` statements and nothing else.
  `report-app/test/app.test.ts::the app::only reads: every statement is a SELECT, and it runs no batch`
- Each request is one log line: the time, the status and `overview`, `repository`, `traffic`, `not-found`, `method`,
  `login` or `error`. No log line and no refusal holds a value of the request.
  `report-app/test/app.test.ts::the app::logs one line per request, with the time, the status and the word`
  `report-app/test/app.test.ts::the app::puts no value of a request in a refusal`

### Every page

- Every text of a report is shown escaped.
  `report-app/test/pages.test.ts::every page::shows every free text of every example escaped, and none of them raw`
  `report-app/test/pages.test.ts::every page::shows the texts of a report on the overview escaped`
- A link leads to `https://github.com/`, to `https://osv.dev/vulnerability/` or to a page of the app. Any other address
  is not made into a link. The reader's browser tells no site which page the link was on.
  `report-app/test/pages.test.ts::every page::links only to GitHub, to an advisory at osv.dev and to the app itself`
  `report-app/test/app.test.ts::the app::sends the protecting headers with every answer, with the hash of the style in the page`
- A page names its language and has a title and one main heading. Its table headers have a scope, and each table is in a
  box that scrolls by itself and that the keyboard reaches.
  `report-app/test/pages.test.ts::every page::names its language, has a title and one main heading, and tables whose headers have a scope`
- Times are in UTC and say so. A leap second is shown as the second before it.
  `report-app/test/pages.test.ts::every page::gives times in UTC and says so, whatever the offset`
  `report-app/test/pages.test.ts::every page::shows a leap second, and a time it cannot read as it is, without failing`
- The digits of a number are grouped in threes, as `1,234`.
  `report-app/test/pages.test.ts::every page::groups the digits of a number in threes`
- An age is in whole hours below 48 hours, and in whole days from there.
  `report-app/test/pages.test.ts::every page::gives an age in whole hours below 48 and in days from there`
- A time up to 5 minutes ahead counts as now, because clocks differ. A later one reads "in the future".
  `report-app/test/pages.test.ts::every page::takes a time a few minutes ahead for now, and says of a later one that it is in the future`
- On a screen of at most 44rem (704 pixels) each flag is a block, with its text in sight and its artifact last. For a
  screen reader it stays a table, by its roles.
  `report-app/test/pages.test.ts::every page::shows the flags as a table whose roles stay when a narrow screen stacks them`

### The overview's page

- Its sections are Needs attention, Missing reports, Status and Version differences. Missing reports is left out when
  there are none.
  `report-app/test/pages.test.ts::the overview's page::has its sections in order, and leaves out Missing reports when there are none`
- Needs attention lists the flags, the worst first, each with its level in a word and the mark of `scripts/flags.py`,
  its repository, artifact, text and link.
  `report-app/test/pages.test.ts::the overview's page::lists the flags of all repositories, the worst first, each with its level, place, text and link`
  `report-app/test/pages.test.ts::the overview's page::gives each level the word and the mark of the daily page`
- Without flags it says "Nothing needs attention" only when every repository is `read`, and else that there are no flags
  in the reports that were read.
  `report-app/test/pages.test.ts::the overview's page::says that nothing needs attention only when every report was read completely`
- Missing reports says who never reported, and when the last report of the others came.
  `report-app/test/pages.test.ts::the overview's page::names under Missing reports who never reported, and when the last report came`
- Status gives the state of each repository in words: Complete, Incomplete with what was not read, Missing or Never
  reported.
  `report-app/test/pages.test.ts::the overview's page::gives the state of each repository in words, four that differ`
- Status shows the latest release per artifact, the critical and high advisories, the failed gates, the jobs that are
  not ok, and the age of the report.
  `report-app/test/pages.test.ts::the overview's page::shows per repository the latest releases, advisories, failed gates, jobs that are not ok and the age`
- The advisories of development tools are shown apart. A release that does not mark its tools is said
  not to.
  `report-app/test/pages.test.ts::the overview's page::shows the advisories of development tools apart, and an SBOM that could not be read`
  `report-app/test/pages.test.ts::the overview's page::says on the overview that a release does not mark its development tools, only when it does not`
- For each measured artifact of which no release was checked, the advisories of its measurement are shown with their
  scanner, or "Not measured". They are shown too when the advisories could not be read.
  `report-app/test/pages.test.ts::the overview's page::shows the advisories of the measurement, with their scanner, when no release was checked`
  `report-app/test/pages.test.ts::the overview's page::shows the measured advisories of an artifact of which no release was checked, beside those that were`
  `report-app/test/pages.test.ts::the overview's page::gives every measured artifact without a checked release a line, also one without a scanner`
  `report-app/test/pages.test.ts::the overview's page::shows the measured advisories beside advisories that could not be read`
- When measurements could not be read, the advisories that come from them are called incomplete.
  `report-app/test/pages.test.ts::the overview's page::says that measured advisories are incomplete, or could not be read, when the measurements were not`
- What was not read, not measured or not there is said in words, never as 0.
  `report-app/test/pages.test.ts::the overview's page::never shows a number for what was not read, not measured or not there`
- An empty part that is incomplete reads "None in what was read", and not that there is none.
  `report-app/test/pages.test.ts::the overview's page::says None only of what was read when an incomplete part is empty`
- Version differences lists each version with the repositories that have it.
  `report-app/test/pages.test.ts::the overview's page::lists the version differences with who has which`

### A repository's page

- It starts with the state, the times, the branch and the run, then the flags and what was not read. A section per part
  of the schema follows, in the schema's order.
  `report-app/test/pages.test.ts::a repository's page::says what it is about: the state, the times, the branch and the run`
  `report-app/test/pages.test.ts::a repository's page::has its flags and what was not read first, then a section per part in the schema's order`
- The run has a link when the report holds its address.
  `report-app/test/pages.test.ts::a repository's page::links to the run of the report only when the report has its address`
- For a repository that never reported it says only that, and a report that is missing is called old.
  `report-app/test/pages.test.ts::a repository's page::says only that no report has arrived for a repository that never reported`
  `report-app/test/pages.test.ts::a repository's page::says that a report is old when it is missing`
- Its flags are listed the worst first, with the expected figures that are missing, per artifact. Without any it
  says "Nothing needs attention" only when the report is `read`.
  `report-app/test/pages.test.ts::a repository's page::lists its flags, the worst first, and says none only for what was read`
  `report-app/test/pages.test.ts::a repository's page::names the missing figures under Needs attention, per artifact, and not those that do not apply`
- What was not read is listed by part, each reason once.
  `report-app/test/pages.test.ts::a repository's page::lists what was not read, each reason once`
- A part that is absent and named in `not_read` reads "Could not be read", with the reason. One that is there and named
  is shown and called incomplete. One that is absent and not named reads "Nothing to report".
  `report-app/test/pages.test.ts::a repository's page::tells apart a part that was not read, one that is incomplete and one with nothing to report`
- An empty list has a sentence of its own, such as "No release yet". When the part is incomplete it says only that there
  is none in what was read.
  `report-app/test/pages.test.ts::a repository's page::has a sentence of its own for each empty list, and none of them for an incomplete part`
- An expected figure that a measurement leaves out reads "Expected, not measured", or "Does not apply" with the reason
  when the list gives one. A measured value is always shown.
  `report-app/test/pages.test.ts::a repository's page::shows each expected figure as its value, as not applicable with the reason, or as missing, per artifact`
  `report-app/test/pages.test.ts::a repository's page::shows the reason why a figure does not apply escaped`
- Another figure that is left out reads "Not measured", and left-out gates read "No gates".
  `report-app/test/pages.test.ts::a repository's page::shows what each measurement holds, and calls the rest not measured`
- The gates have a line per group, with the repository's own names: the failed ones with the mark, then the passed
  ones. A group without a gate reads "Not reported", and is no flag.
  `report-app/test/pages.test.ts::a repository's page::shows the gates in their groups by their own names, the failed ones marked, and an empty group`
- The releases show the latest per artifact, the commits since, and the releases without `metrics.json` or an SBOM.
  `report-app/test/pages.test.ts::a repository's page::shows the latest releases, and the releases without metrics.json or an SBOM`
- A release says how many of its packages are not found on the default branch, when there are any.
  `report-app/test/pages.test.ts::a repository's page::says how many packages of a release are not on the default branch, and nothing when all are`
- The delivery figures show no lead time without a commit, and no share of fix releases without a settled one.
  `report-app/test/pages.test.ts::a repository's page::shows the delivery figures, and no lead time or fix releases where there are none to count`
- The advisories of the product and of the development tools are counted and listed apart, the worst first. When the
  release does not mark its tools, the page says so.
  `report-app/test/pages.test.ts::a repository's page::shows the advisories of the product first and those of the development tools apart`
  `report-app/test/pages.test.ts::a repository's page::says so when the release does not mark its development tools, and not when they are not counted apart`
  `report-app/test/pages.test.ts::a repository's page::lists the advisories of a release by severity, the worst first`
- Each advisory's id links to `https://osv.dev/vulnerability/<id>`, percent-encoded, also of one that is not counted.
  Its aliases are text.
  `report-app/test/pages.test.ts::a repository's page::links each advisory to osv.dev by its id, also one that is not counted, and no alias`
- The page says how many advisories are counted but not listed.
  `report-app/test/pages.test.ts::a repository's page::says how many advisories are counted but not listed, and nothing when all are`
- The page says how many recorded analyses applied to no advisory, when there are any.
  `report-app/test/pages.test.ts::a repository's page::says how many recorded analyses applied to no advisory, and nothing when there are none`
- A direct dependency without a version reads "Not known".
  `report-app/test/pages.test.ts::a repository's page::says that the version of a dependency is not known when the report has none`
- The dependencies are shown per release, and the page says when the SBOM does not tell which are direct.
  `report-app/test/pages.test.ts::a repository's page::shows the dependencies of each release, and says when the SBOM does not tell which are direct`
- The page says how many direct dependencies the report counts and does not name.
  `report-app/test/pages.test.ts::a repository's page::says how many direct dependencies are not named`
- The jobs that are not ok come first, and the newest day of the production check. A job without a known schedule, and a
  failed day whose pages are not named, say so.
  `report-app/test/pages.test.ts::a repository's page::shows the jobs, those that are not ok first, with their last run and last success`
  `report-app/test/pages.test.ts::a repository's page::shows the days of the production check, the newest first, with the pages that failed`
- A count that is left out has no line. When the open issues could not be read, the counts are called incomplete, or,
  without any count, only that is said.
  `report-app/test/pages.test.ts::a repository's page::shows the counts there are, 0 included, and no line for one that is left out`
  `report-app/test/pages.test.ts::a repository's page::says with the counts that the open issues could not be read`
- The other repositories it uses are named, with how.
  `report-app/test/pages.test.ts::a repository's page::names the other repositories it uses, and how`
