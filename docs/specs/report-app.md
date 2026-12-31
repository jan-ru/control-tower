# The receiver and the app of the daily reports

- **Date:** 2026-12-31
- **Status:** the package holds the receiver (#230). It is not deployed, so no report arrives yet, and nothing shows
  one
- **Decision records:** [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (each repository reports for
  itself)
- **Code:** [`report-app/`](../../report-app): [`build.ts`](../../report-app/build.ts) (what is generated),
  [`src/receiver.ts`](../../report-app/src/receiver.ts) (the receiver's checks),
  [`src/workers/receiver.ts`](../../report-app/src/workers/receiver.ts) (the receiver as a Worker),
  [`src/list.ts`](../../report-app/src/list.ts) (a listed repository),
  [`src/jwt.ts`](../../report-app/src/jwt.ts) (the check of a token),
  [`src/keys.ts`](../../report-app/src/keys.ts) (an issuer's public keys),
  [`src/store.ts`](../../report-app/src/store.ts) (the latest report per repository),
  [`src/model.ts`](../../report-app/src/model.ts) (what the app shows, as data),
  [`src/database.ts`](../../report-app/src/database.ts) (what is used of the database),
  [`src/report.ts`](../../report-app/src/report.ts) (a report as a type) and
  [`migrations/`](../../report-app/migrations) (the database's table); tests in
  [`report-app/test/`](../../report-app/test) (Vitest); CI in
  [`report-app.yml`](../../.github/workflows/report-app.yml)
- **Related:** [repository report](repository-report.md) (the report and its format), [collector](collector.md)
  (`sources.toml`)

## Goal

The daily reports of the repositories arrive in one place, and the owner reads them there. A repository that is not
listed cannot report, and a document that is not a report is not stored.

## Decisions

- **The list is `sources.toml`, built into the package.** A repository is added in one place, and nothing is read at run
  time.
- **The schema's check is compiled at build time.** A Worker may not make code from text. The check is that of
  [`report.v1.schema.json`](../../schema/report.v1.schema.json), the schema the program holds its report against.
- **No runtime dependency.** Ajv, esbuild and smol-toml only build.

## Usage

In `report-app/`: `pnpm install`, then `pnpm check`. `pnpm generate` writes `src/generated/`, which is not in git.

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

### The check of the schema

- The compiled check accepts every valid example of a report and refuses every invalid one, as `scripts/validate.sh`
  does.
  `report-app/test/validate.test.ts::the compiled check of the schema::finds examples of both kinds`
  `report-app/test/validate.test.ts::the compiled check of the schema::gives every example the verdict of its directory`
- A date that has the shape of a date and is none is refused.
  `report-app/test/validate.test.ts::the compiled check of the schema::checks a date, not only its shape`
- The compiled check makes no code from text and needs no other module.
  `report-app/test/validate.test.ts::the compiled check of the schema::runs no code from text and needs no other module`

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
- What needs attention is the flags of every stored report, also a missing one's, by level: critical, failed, high,
  late, stale, note, unknown. Within a level they keep the list's order, then the report's.
  `report-app/test/model.test.ts::what needs attention::orders the flags by level, then by the list, then as the report has them, also of an old report`
- No flag is made or changed.
  `report-app/test/model.test.ts::what needs attention::passes on the flags of the reports and makes none, also for a repository without a report`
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
- The order of versions does not depend on the order they come in.
  `report-app/test/model.test.ts::the differences between repositories::gives the same order whatever order the versions come in`
