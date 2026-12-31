# The receiver and the app of the daily reports

- **Date:** 2026-12-31
- **Status:** the package has its list of repositories, its check of the schema, its check of a signed token and its
  store of reports (#230). It receives and shows nothing yet
- **Decision records:** [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (each repository reports for
  itself)
- **Code:** [`report-app/`](../../report-app): [`build.ts`](../../report-app/build.ts) (what is generated),
  [`src/list.ts`](../../report-app/src/list.ts) (a listed repository),
  [`src/jwt.ts`](../../report-app/src/jwt.ts) (the check of a token),
  [`src/keys.ts`](../../report-app/src/keys.ts) (an issuer's public keys),
  [`src/store.ts`](../../report-app/src/store.ts) (the latest report per repository),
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
