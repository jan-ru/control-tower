# The receiver and the report app: implementation plan (pull request A of #230)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan
> task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a package `report-app/` with two Cloudflare Workers, a receiver that stores each repository's daily report and an
app that shows them behind a login, built, checked and attached to a control-tower release.

**Architecture:** plain TypeScript without a framework. The logic uses web standards and small interfaces, so its tests run
in Node on Node's own SQLite; only `src/cloudflare/` and `src/workers/` name the platform. The schema check and the list of
repositories are generated when the package is built.

**Tech Stack:** Node 26, TypeScript 7, Vitest 5, knip, esbuild, Ajv (build only), smol-toml (build only), D1 (SQLite).

**Spec:** `docs/designs/230-report-app.md`. This plan covers pull request A only. The sending step, the right
`id-token: write` and everything in infra come later: build none of it here.

## Global Constraints

- Every line of prose and code is at most 120 characters. Plain words, short sentences, present tense in specs.
- Never a real company, client or person's name, address or advisory in code, tests, documents or commit messages. Test
  data is made up: `jan-ru/example`, `jan-ru/other`, `reader@example.com`.
- No runtime dependency: `package.json` has `devDependencies` only. Node `>=26`; `@types/node` on line 26.
- `corepack` is not installed on this machine: use `pnpm` directly. Commands run in `report-app/` unless said otherwise.
- Relative imports end in `.ts`. `erasableSyntaxOnly`: no enums, namespaces or parameter properties.
- A report is at most **200,000 bytes** on both sides: 200,000 is accepted, 200,001 refused.
- The audience is `https://intake.jrmuller.nl`. The path is `/report`. The method is `PUT`.
- A report is missing when it is **more than** 36 hours old, by the receiver's clock (`received_at`).
- An answer or a log line of either Worker never holds a value from a request, a token or a report, nor an error's text.
- Every tracked file belongs to a feature in `features.toml`, and every statement of a spec ends in a test that exists, or
  `untested`. Each task that adds behaviour adds its statements to `docs/specs/report-app.md`.
- `docs/adr/0025-*.md` and `docs/adr/0051-*.md` are not edited.
- Before each commit, at the root: `python3.14 scripts/features.py`, and in `report-app/`: `pnpm check`. Commits end with
  `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Do not push, merge, tag, release or change anything on GitHub or Cloudflare.

## Files

| File | What it is for |
|---|---|
| `report-app/build.ts` | `generate`: the compiled schema check and the list; `bundle`: `dist/` with both Workers and the migrations |
| `report-app/src/list.ts` | the type of a listed repository, and the check of the ones in `sources.toml` |
| `report-app/src/generated/` | not in git: `validate.js`, `validate.d.ts`, `listed.ts` |
| `report-app/src/report.ts` | the TypeScript type of a report, as far as the app reads it |
| `report-app/src/jwt.ts`, `keys.ts` | checking a signed token; keeping its issuer's public keys |
| `report-app/src/database.ts`, `store.ts` | the small part of D1 that is used; the statements |
| `report-app/src/receiver.ts` | the receiver, from request to answer |
| `report-app/src/model.ts` | what the app shows, computed from the list, the reports and the time |
| `report-app/src/html.ts`, `style.ts`, `pages.ts` | the one function that makes HTML; the style; the pages |
| `report-app/src/app.ts` | the app, from request to answer |
| `report-app/src/cloudflare/access.ts` | who the reader is, by Access's token |
| `report-app/src/workers/receiver.ts`, `workers/app.ts` | the two entries: settings in, `fetch` out |
| `report-app/migrations/0001_reports.sql` | the table |

## The contract with infra (goes into the spec in Task 7)

`report-app.tar.gz` holds, at its top level, `receiver.js`, `app.js` and `migrations/`. Both Workers are ES modules
without imports. Both have the D1 database as `DB`. The app also has two plain settings: `ACCESS_AUDIENCE`, the audience
tag of its Access application, and `ACCESS_TEAM`, the team's address such as `https://example.cloudflareaccess.com`.

---

### Task 1: The package, the list and the compiled schema check

**Files:**
- Create: `report-app/{package.json,pnpm-lock.yaml,tsconfig.json,vitest.config.ts,knip.jsonc,.gitignore,README.md,build.ts}`,
  `report-app/src/list.ts`, `report-app/test/{list,validate}.test.ts`, `.github/workflows/report-app.yml`,
  `docs/specs/report-app.md`
- Modify: `sources.toml`, `scripts/sources.py`, `scripts/test_sources.py`, `features.toml`, `docs/specs/collector.md`

**Interfaces, produced:**
- `interface Listed { readonly repo: string; readonly id: number; readonly defaultBranch: string }` and
  `listed(toml: unknown): Listed[]` in `src/list.ts`
- `src/generated/listed.ts`: `export const LISTED: ReadonlyArray<Listed>`
- `src/generated/validate.js` with `validate.d.ts`: `export default function validate(document: unknown): boolean`
- scripts `generate`, `typecheck`, `test`, `deps`, `check`

- [ ] **Step 1: the keys in `sources.toml`.** Every `[[source]]` gets two keys right after `kind`: `id` (GitHub's id) and
  `default_branch`. The latter is not `branch`, which an artifact source already has for another purpose. All branches are
  `"main"`. The ids:

  | repo | id |
  |---|---|
  | jan-ru/cap-tools | 1229527280 |
  | jan-ru/finance-tools | 1229510584 |
  | jan-ru/my-svelte-app | 889211215 |
  | jan-ru/businessglossary | 351064978 |
  | jan-ru/design-tokens | 1500565055 |
  | jan-ru/control-tower | 1464640250 |
  | jan-ru/.github | 1231239640 |
  | jan-ru/a-bos-effect | 1483963895 |
  | jan-ru/infra | 1490238926 |

  Describe both in the file's header, as the other keys are.

- [ ] **Step 2: failing tests in `scripts/test_sources.py`,** in the style of the ones there:

```python
    def test_the_repository_s_own_sources_all_have_an_id_and_a_default_branch(self):
        listed = sources.load(Path(__file__).resolve().parent.parent)["source"]
        self.assertEqual([s["repo"] for s in listed if "id" not in s or "default_branch" not in s], [])

    def test_an_id_is_a_whole_number_above_0_and_a_default_branch_is_text(self):
        self.assertEqual(problems(RELEASE + 'id = 5\ndefault_branch = "main"\n'), [])
        for bad in ('"5"', "0", "true", "1.5"):
            self.assertEqual(problems(RELEASE + f"id = {bad}\n"), ["jan-ru/a: id is not a whole number above 0"])
        for bad in ("5", '""'):
            self.assertEqual(problems(RELEASE + f"default_branch = {bad}\n"), ["jan-ru/a: default_branch is not text"])

    def test_two_sources_of_one_repository_agree_and_two_repositories_never_share_an_id(self):
        again = RELEASE + "id = 5\n" + RELEASE + "id = 6\n"
        self.assertEqual(problems(again), ["jan-ru/a: its sources differ in id"])
        self.assertEqual(problems(RELEASE + "id = 5\n" + ARTIFACT + "id = 5\n"), ["jan-ru/b: id 5 is jan-ru/a's"])
```

  Run `python3.14 -m unittest scripts/test_sources.py` from the root (`cd scripts` first if the imports need it): they fail.

- [ ] **Step 3: `scripts/sources.py`.** Add `"id"` and `"default_branch"` to `COMMON`; check them in `_source_problems` (`_days`
  already means "a whole number above 0": rename it `_whole` and use it for both). In `parse`, after the loop, compare the
  sources: the same `repo` with another `id` or `default_branch` gives `its sources differ in <key>`; the same `id` under two
  names gives `id N is <first>'s`. They stay optional for `parse`, because the tests' small files have none; the test on the
  real file insists on them. All script tests pass. Add the two keys to `docs/specs/collector.md`, where the keys are
  described, citing these tests.

- [ ] **Step 4: the package.** `package.json`: name `report-app`, version `0.1.0`, `private`, license MIT, `type: module`,
  engines and `packageManager` as in `github-config/package.json`, and

```json
{
  "scripts": {
    "generate": "node build.ts generate",
    "typecheck": "pnpm generate && tsc --noEmit",
    "test": "vitest run",
    "deps": "knip --dependencies --no-progress",
    "bundle": "node build.ts bundle",
    "check": "pnpm typecheck && pnpm deps && pnpm test"
  },
  "devDependencies": {
    "@types/node": "^26.0.0",
    "@vitest/coverage-v8": "5.1.2",
    "ajv": "8.21.0",
    "ajv-formats": "3.0.1",
    "esbuild": "0.28.2",
    "knip": "6.56.0",
    "smol-toml": "<the newest>",
    "typescript": "^7.0.2",
    "vitest": "^5.1.2"
  }
}
```

  `tsconfig.json`: github-config's compiler options without `$schema` and `plugins`, with
  `"lib": ["ES2024", "DOM", "DOM.Iterable"]` (for `Request`, `Response` and `crypto`), including `src`, `test`, `build.ts` and
  `vitest.config.ts`. `vitest.config.ts` as in github-config, with coverage over `src/**/*.ts` except
  `src/generated/**`. `.gitignore`: `node_modules/`, `dist/`, `src/generated/`. A `knip.jsonc` only if it needs an exception,
  with the reason. If pnpm refuses esbuild's build script, allow exactly that one in `pnpm-workspace.yaml`, with the reason.

- [ ] **Step 5: failing tests.** `test/list.test.ts`: `listed` gives one entry per repository in order, also when a repository is
  two sources; it throws, naming the repository, when one has no `id` or `default_branch`, and when the document has no
  source. `LISTED` equals `listed(parse(<the real sources.toml>))`. `test/validate.test.ts`:

```ts
import { readdirSync, readFileSync } from "node:fs"
import { describe, expect, it } from "vitest"
import validate from "../src/generated/validate.js"

const EXAMPLES = new URL("../../examples/report/", import.meta.url)
const files = (kind: string) => readdirSync(new URL(`${kind}/`, EXAMPLES)).filter((name) => name.endsWith(".json"))
const read = (kind: string, name: string): unknown => JSON.parse(readFileSync(new URL(`${kind}/${name}`, EXAMPLES), "utf8"))

// scripts/validate.sh holds check-jsonschema to the same verdict over the same files.
describe("the compiled check of the schema", () => {
  it("finds examples of both kinds", () => {
    expect(files("valid").length).toBeGreaterThan(0)
    expect(files("invalid").length).toBeGreaterThan(0)
  })
  it.each(files("valid"))("accepts valid/%s", (name) => expect(validate(read("valid", name))).toBe(true))
  it.each(files("invalid"))("refuses invalid/%s", (name) => expect(validate(read("invalid", name))).toBe(false))
  it.each([null, [], "text", 1, {}])("refuses %j", (value) => expect(validate(value)).toBe(false))
  it("checks a date, not only its shape", () => {
    const report = read("valid", "full.json") as { made_at: string }
    report.made_at = "2027-13-45T05:17:00Z"
    expect(validate(report)).toBe(false)
  })
})
```

- [ ] **Step 6: `build.ts generate`.** It writes `src/generated/`:

```ts
const ajv = new Ajv2020({ code: { source: true, esm: true }, strict: false, allErrors: false })
addFormats(ajv)
const code = standaloneCode(ajv, ajv.compile(schema)) // still has require() calls to Ajv's own runtime
const { outputFiles } = await esbuild.build({
  stdin: { contents: code, resolveDir: HERE, loader: "js" },
  bundle: true, format: "esm", platform: "neutral", mainFields: ["main"], write: false
})
```

  The file must hold no `new Function`, no `eval(` and no import. `listed.ts` holds `LISTED` as JSON with its type imported from
  `../list.ts`. `test` needs the generated files too: make `vitest.config.ts` run `generate` as `globalSetup`, so that
  `pnpm exec vitest run` alone works in a fresh checkout (metrics.yml does that).

- [ ] **Step 7: CI, registry, spec.** `.github/workflows/report-app.yml`: a copy of `github-config.yml` for this package (job name
  `report-app`, the same pinned actions), without a `paths` filter, because a ruleset is to require it. `features.toml`: a feature
  `report-app`, name "The receiver and the app of the daily reports", with `# #230` behind it as the others have, spec
  `docs/specs/report-app.md`, adrs `docs/adr/0050-…` (ADR-0052 follows in Task 8), code `report-app/**` and the workflow.
  `docs/specs/report-app.md`: the head and sections of `docs/specs/repository-report.md` (Date, Status, Decision records, Code,
  Related, Goal, Decisions, Usage, Behaviour), with statements for the list and the schema check. See how
  `docs/specs/github-config.md` cites Vitest tests and how `scripts/features.py` checks them. `report-app/README.md`: ten to
  twenty lines, what it is and how to check it.

- [ ] **Step 8:** `pnpm install`, `pnpm check`, `python3.14 scripts/features.py`, the script tests. Commit
  `feat(report-app): the package, its list and the compiled schema check (#230)`.

---

### Task 2: Checking a token

**Files:** Create `report-app/src/{jwt,keys}.ts`, `report-app/test/{jwt,keys}.test.ts`, `report-app/test/signer.ts`.

**Interfaces, produced:**

```ts
// keys.ts
export class KeysUnavailable extends Error {}
export interface Keys { find(kid: string): Promise<CryptoKey | undefined> } // throws KeysUnavailable
export const remoteKeys: (url: string, options: { fetch: typeof fetch; now: () => number }) => Keys
// jwt.ts
export type Claims = Readonly<Record<string, unknown>>
export const verify: (token: string, expected: { issuer: string; audience: string; keys: Keys; now: number }) =>
  Promise<Claims | undefined> // undefined: refused; throws KeysUnavailable
// test/signer.ts
export const signer: (kid?: string) => Promise<{ jwk: JsonWebKey & { kid: string };
  sign(claims: object, header?: object): Promise<string> }>
```

`now` is in milliseconds everywhere.

- [ ] **Step 1: failing tests.** With keys made in the test by `crypto.subtle.generateKey`:
  - `verify` gives the claims of a good token, with `aud` a text and with `aud` a list that holds the audience.
  - It refuses, each its own case: another issuer; another audience; no `exp`; `exp` in the past; `nbf` or `iat` more than 60
    seconds ahead; `alg` `none`, `HS256` and `RS512`; a header with `crit`; no `kid`; an unknown `kid`; a changed payload; a changed
    signature; another key under the same `kid`; two or four parts; text that is not base64url; a payload that is a list or
    `null`; more than 8,192 characters. `exp` equal to now is expired; there is no leeway for `exp`.
  - `remoteKeys` fetches once for two calls; again for an unknown `kid`, but at most once in 60 seconds; after the 60 seconds
    again. A failed fetch (rejected, not 200, not JSON, no `keys`) throws `KeysUnavailable`, and so does **every** call for an
    unknown key within the next 60 seconds, without a fetch. A key that was known stays usable while the fetching fails. Keys
    that are not RSA or are not for signing are skipped. The keys of a new answer replace the old ones.
- [ ] **Step 2: implement.**

```ts
// keys.ts
/** The public keys of one issuer, kept between requests. Only the finished keys are kept, never a promise or a response:
 * a Worker may not share those between requests. */
const COOLDOWN = 60_000 // how long after a fetch, good or failed, the next one may be

export const remoteKeys = (url: string, { fetch, now }: Options): Keys => {
  let keys: ReadonlyMap<string, CryptoKey> = new Map()
  let asked = -Infinity
  let failed = false
  return {
    async find(kid) {
      const known = keys.get(kid)
      if (known !== undefined) return known
      if (now() - asked >= COOLDOWN) {
        asked = now()
        failed = true // until the new keys are here: a request beside this one must not read "unknown key"
        keys = await read(url, fetch) // throws KeysUnavailable
        failed = false
      } else if (failed) throw new KeysUnavailable()
      return keys.get(kid)
    }
  }
}
```

  `read` passes `signal: AbortSignal.timeout(5_000)`, imports each key as `{ name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }`, not
  extractable, for `verify` only, and turns every error into `KeysUnavailable` without a text.

```ts
// jwt.ts
export const verify = async (token: string, { issuer, audience, keys, now }: Expected): Promise<Claims | undefined> => {
  if (token.length > LONGEST) return undefined
  const [head, body, signature, ...rest] = token.split(".")
  if (head === undefined || body === undefined || signature === undefined || rest.length > 0) return undefined
  const header = object(head)
  if (header === undefined || header["alg"] !== "RS256" || "crit" in header) return undefined
  const kid = header["kid"], signed = bytes(signature), claims = object(body)
  if (typeof kid !== "string" || signed === undefined || claims === undefined) return undefined
  if (!fits(claims, issuer, audience, now / 1000)) return undefined // before the signature: an old token costs no key
  const key = await keys.find(kid)
  if (key === undefined) return undefined
  const text = new TextEncoder().encode(`${head}.${body}`)
  return (await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, signed, text)) ? claims : undefined
}
```

  `bytes` accepts only `^[A-Za-z0-9_-]+$`. `object` gives a plain JSON object or `undefined`.
- [ ] **Step 3:** the spec's statements; `pnpm check`; commit `feat(report-app): checking a signed token (#230)`.

---

### Task 3: The database

**Files:** Create `report-app/migrations/0001_reports.sql`, `report-app/src/{database,store,report}.ts`,
`report-app/test/{sqlite.ts,store.test.ts}`.

**Interfaces, produced:**

```ts
// database.ts: the part of Cloudflare's D1 that is used, so that the tests can run on Node's SQLite
export type Value = string | number | null
export interface Statement { bind(...values: Value[]): Statement; all<Row>(): Promise<{ results: Row[] }> }
export interface Database { prepare(sql: string): Statement; batch(statements: Statement[]): Promise<{ results: unknown[] }[]> }
// store.ts
export interface Arrival { readonly repositoryId: number; readonly runId: number; readonly runAttempt: number
  readonly receivedAt: number; readonly report: string } // receivedAt in milliseconds
export const keep: (db: Database, arrival: Arrival, listed: ReadonlyArray<number>) => Promise<"stored" | "older-run">
export interface Kept { readonly receivedAt: number; readonly report: Report }
export const latest: (db: Database, listed: ReadonlyArray<number>) => Promise<ReadonlyMap<number, Kept>>
// report.ts
export interface Report { … } // hand-written from the schema: every field the pages of Task 6 show; optional where it is
// test/sqlite.ts
export const sqlite: () => Database // in memory, node:sqlite, with every migration applied in the order of their names
```

- [ ] **Step 1: the migration.**

```sql
-- The latest report of each repository (docs/adr/0052-the-receiver-and-the-report-app.md). Migrations only add.
CREATE TABLE reports (
  repository_id INTEGER PRIMARY KEY, -- GitHub's id
  run_id        INTEGER NOT NULL,
  run_attempt   INTEGER NOT NULL,
  received_at   INTEGER NOT NULL,    -- the receiver's clock, milliseconds
  report        TEXT NOT NULL        -- report.json, checked against the schema
) STRICT;
```

- [ ] **Step 2: failing tests.** A first report is stored; a newer run and a newer attempt of the same run replace it; the same
  run and attempt again is `stored`, with the new `received_at`; an older run, and an older attempt of the same run, are
  `older-run` and change nothing; an older run with a higher attempt is still older; a repository that is not listed loses its
  report by the next `keep`, also when that answers `older-run`; `latest` gives only listed repositories; a report with quotes
  and `');--` comes back as it was; both statements go in one `batch`; the adapter's `batch` is one transaction.
- [ ] **Step 3: implement.** Two statements in one batch:

```ts
const UPSERT = `INSERT INTO reports (repository_id, run_id, run_attempt, received_at, report) VALUES (?, ?, ?, ?, ?)
ON CONFLICT (repository_id) DO UPDATE SET run_id = excluded.run_id, run_attempt = excluded.run_attempt,
  received_at = excluded.received_at, report = excluded.report
WHERE (excluded.run_id, excluded.run_attempt) >= (reports.run_id, reports.run_attempt)
RETURNING repository_id`
const UNLISTED = "DELETE FROM reports WHERE repository_id NOT IN (SELECT value FROM json_each(?))"
```

  A returned row means `stored`. `keep` throws when `listed` is empty: that would delete everything.
- [ ] **Step 4:** the spec's statements; `pnpm check`; commit `feat(report-app): the latest report per repository (#230)`.

---

### Task 4: The receiver

**Files:** Create `report-app/src/receiver.ts`, `report-app/src/workers/receiver.ts`, `report-app/test/receiver.test.ts`. Modify
`scripts/repository_report.py` (`LARGEST = 200_000`), `scripts/test_repository_report.py`, `docs/specs/repository-report.md`.

**Interfaces, consumed:** `verify`, `Keys`, `KeysUnavailable`, `remoteKeys`, `keep`, `Database`, `Listed`, `LISTED`, `validate`.
**Produced:**

```ts
export const LARGEST = 200_000
export const AUDIENCE = "https://intake.jrmuller.nl"
export interface Receiver { readonly db: Database; readonly keys: Keys; readonly listed: ReadonlyArray<Listed>
  readonly validate: (document: unknown) => boolean; readonly now: () => number; readonly log: (line: string) => void }
export const receive: (request: Request, receiver: Receiver) => Promise<Response>
```

The answers, each `<word>\n` as `text/plain; charset=utf-8` with `Cache-Control: no-store` and
`X-Content-Type-Options: nosniff`, in the order of the checks:

| Check | Status | Word |
|---|---|---|
| the path is `/report` | 404 | `not-found` |
| the method is PUT | 405, with `Allow: PUT` | `method` |
| the content type is `application/json`, a charset allowed | 415 | `content-type` |
| `Content-Length`, when given, is at most 200,000 | 413 | `too-large` |
| `Authorization: Bearer <token>` is there and the token holds | 401 | `token` |
| the issuer's keys could be fetched | 503 | `keys` |
| `repository_id` is on the list | 403 | `not-listed` |
| `ref` is `refs/heads/` and the list's default branch | 403 | `branch` |
| `event_name` is `schedule` or `workflow_dispatch` | 403 | `event` |
| `job_workflow_ref`, up to its first `@`, is `jan-ru/control-tower/.github/workflows/repository-report.yml` | 403 | `workflow` |
| the body, counted while it is read, is at most 200,000 bytes | 413 | `too-large` |
| the body is UTF-8 and JSON | 400 | `json` |
| the body fits the schema | 422 | `schema` |
| the body is about the token's repository, branch and run | 422 | `mismatch` |
| the run is not older than the stored one | 409 | `older-run` |
| stored | 200 | `stored` |
| anything unexpected, such as the database failing | 500 | `error` |

- [ ] **Step 1: failing tests,** one per row, plus:
  - Claims are texts and the body has numbers: `repository_id` and `run_id` `"1"` equal `1`; `"01"`, `"1.0"`, `" 1"` and `""` equal
    nothing. `repository_visibility` `public` fits `private: false`; `private` and `internal` fit `private: true`; a missing or other
    word fits neither. The body's `name` equals `repository`, its `default_branch` the list's.
  - A body of exactly 200,000 bytes passes, 200,001 is refused, also without a `Content-Length` and with one that lies. Reading
    stops at the limit: a stream that never ends is refused and cancelled. Bytes are counted, not characters.
  - A refused request never touches the database, by a `Database` whose every method throws. A request without a token never
    asks for a key.
  - The log has one line per request, `{"at":"<ISO time>","status":403,"word":"not-listed"}`, and no value of the request: send a
    marker in every place a caller controls, the path included, and look for it in the answer and the log.
  - What is stored is the text that was checked.
- [ ] **Step 2: implement.** One function per group of checks, each giving a refusal or its result; `receive` is the order of the
  table and the only place with `try`/`catch`. The stored text is the decoded body. Decode with
  `new TextDecoder("utf-8", { fatal: true })`.
- [ ] **Step 3: the entry.** `src/workers/receiver.ts`: the keys of `https://token.actions.githubusercontent.com/.well-known/jwks`,
  issuer `https://token.actions.githubusercontent.com`, kept at the module's top level; `export default { fetch }` with
  `env: { DB: Database }`. Pass `fetch` as `(input, init) => fetch(input, init)`: a Worker's `fetch` loses its `this` otherwise.
- [ ] **Step 4: the program's side.** `LARGEST = 200_000`, with a comment that names ADR-0052 and `report-app/src/receiver.ts`. A
  test at the boundary of `LARGEST`, and one that reads both numbers from their files and compares them. In
  `docs/specs/repository-report.md` "over 1 MB" becomes "over 200 KB"; rename
  `test_a_document_over_1_mb_is_not_written` to `test_a_document_over_the_limit_is_not_written`, also where it is cited.
- [ ] **Step 5:** the spec's statements; all checks, the script tests too; commit `feat(report-app): the receiver (#230)`.

---

### Task 5: What the app shows, as data

**Files:** Create `report-app/src/model.ts`, `report-app/test/model.test.ts`.

**Interfaces, produced:**

```ts
export const MISSING_AFTER = 36 * 3_600_000
export type State = "never" | "missing" | "incomplete" | "read" // never reported; the last one is over 36 hours old;
export interface Row { readonly repo: string; readonly state: State; readonly receivedAt?: number; readonly report?: Report }
export interface Attention { readonly repo: string; readonly flag: Flag }                 // Flag: report.ts's
export interface Difference { readonly name: string; readonly ecosystem: string
  readonly versions: ReadonlyArray<{ readonly version: string; readonly repos: ReadonlyArray<string> }> }
export interface Overview { readonly rows: ReadonlyArray<Row>; readonly attention: ReadonlyArray<Attention>
  readonly missing: ReadonlyArray<Row>; readonly differences: ReadonlyArray<Difference> }
export const overview: (listed: ReadonlyArray<Listed>, kept: ReadonlyMap<number, Kept>, now: number) => Overview
```

- [ ] **Step 1: failing tests.**
  - One row per listed repository, in the list's order, whatever is stored. The four states; exactly 36 hours is not missing,
    one millisecond more is. A missing report that was also incomplete is `missing`, and its page still names what was not read.
  - `attention` holds the flags of every stored report, also a missing one's: critical, failed, high, late, stale, note, unknown,
    and within a level the list's order, then the report's. No flag is made or changed.
  - `missing` holds the rows that are `never` or `missing`.
  - `differences`: a direct dependency, by ecosystem and name, that two or more **repositories** have at different versions. Two
    artifacts of one repository are no difference between repositories, but both versions are shown once another repository
    has a third or one of them. One without a version is skipped. Sorted by name, then ecosystem; versions in numeric order,
    the highest first (`10.0.0` above `9.1.0`; a pre-release below its release; anything else by text).
- [ ] **Step 2: implement;** no `Date.now()`: the time comes in. The spec's statements; `pnpm check`; commit
  `feat(report-app): the overview of all reports (#230)`.

---

### Task 6: The pages, the login and the app

**Files:** Create `report-app/src/{html,style,pages,app}.ts`, `report-app/src/cloudflare/access.ts`,
`report-app/src/workers/app.ts`, `report-app/test/{html,pages,app,access}.test.ts`.

**Interfaces, produced:**

```ts
// html.ts
export class Html { constructor(readonly text: string) }
export const html: (strings: TemplateStringsArray, ...values: ReadonlyArray<Content>) => Html // escapes all but Html
export type Content = string | number | Html | undefined | ReadonlyArray<Content>             // undefined: nothing
// cloudflare/access.ts
export const reader: (request: Request, settings: { audience?: string; team?: string; keys: Keys; now: number }) => Promise<boolean>
// app.ts
export const show: (request: Request, app: { db: Database; listed: ReadonlyArray<Listed>
  allowed: (request: Request) => Promise<boolean>; now: () => number; log: (line: string) => void }) => Promise<Response>
```

- [ ] **Step 1: failing tests for `html`:** `& < > " '` escaped in text and attributes; a list is joined without commas; `Html`
  is not escaped twice; `0` is shown, `undefined` is not.
- [ ] **Step 2: failing tests for the login.** Access's token is in `Cf-Access-Jwt-Assertion`; issuer = the team's address, keys
  = `<team>/cdn-cgi/access/certs`. Refused: no header; a token `verify` refuses; an empty or missing audience or team; a team that
  is not `^https://[a-z0-9-]+\.cloudflareaccess\.com$`. Keys that cannot be fetched refuse too.
- [ ] **Step 3: failing tests for `show`.** The login comes first: without it every path and method, also an unknown one, gives
  403 and the word `login`, and the database is not touched. Then: only GET and HEAD, else 405; `/` is the overview;
  `/<owner>/<name>` a listed repository's page, 404 for any other, encoded or not; anything unexpected is 500 with a short page
  that names no error. Every answer, the refusals too, has:

  ```text
  Content-Security-Policy: default-src 'none'; style-src 'sha256-<of the style>'; img-src data:; base-uri 'none';
    form-action 'none'; frame-ancestors 'none'      (one line)
  Cache-Control: no-store
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Strict-Transport-Security: max-age=31536000
  Cross-Origin-Opener-Policy: same-origin
  ```

  The app only reads: over all routes, no statement that reaches `prepare` starts with anything but `SELECT`. The log is as the
  receiver's, one line, with the time, the status and a word (`overview`, `repository`, `not-found`, `method`, `login`, `error`),
  never a path, a header or a reader.
- [ ] **Step 4: failing tests for the pages.** Every text of a report that holds `<script>` or `"` comes out escaped: put a marker in
  each free text of `examples/report/valid/full.json` and render both pages. A link's address is only one that the schema has
  checked (`https://github.com/`) or the app's own. What the pages show:
  - **Overview**, four sections in this order: *Needs attention* (level in words and mark, repository, artifact, text, a link when
    there is one; "Nothing needs attention" only when every repository is `read`, else "No flags in the reports that were read");
    *Missing reports* (left out when there are none); *Status*, a table: repository with a link, state in words, latest release per
    artifact, critical and high advisories, failed gates, jobs that are not `ok`, the report's age; *Version differences*.
  - **A repository's page**, one section per part of the schema, in its order: measurements, releases, delivery, advisories (the
    development tools apart), dependencies, jobs, production, counts, links; before them its flags and what was not read.
  - **Three different texts for a part:** named in `not_read` and absent: "Could not be read (HTTP 403)"; named and present:
    what there is, with "Incomplete: something could not be read (…)"; not named and absent: "Nothing to report". An empty list
    has its own sentence, such as "No release yet". Left out is never 0. `development: null` reads "The release does not mark its
    development tools".
  - Times are in UTC and say so; the age is in whole hours below 48 and in days above it.
  - `<html lang="en">`, a title, one `h1`, tables with `th scope`, a wide table scrolls by itself and not the page.
- [ ] **Step 5: implement.** The marks are those of `LEVELS` in `scripts/flags.py`; colour is never the only sign. The colours and
  the font are those of `front-door/front-door.css`, light and dark. The style is one constant in an inline `<style>`; its hash is
  computed once with `crypto.subtle`. No script, no picture, no other address. Split `pages.ts` into `pages/overview.ts`,
  `pages/repository.ts` and `pages/layout.ts` when it passes 300 lines.
- [ ] **Step 6: the entry.** `src/workers/app.ts` with `env: { DB; ACCESS_AUDIENCE?; ACCESS_TEAM? }`; the keys are kept at the top
  level, per team address.
- [ ] **Step 7:** the spec's statements; `pnpm check`; commit `feat(report-app): the pages behind the login (#230)`.

---

### Task 7: The built files, the release and control-tower's own figures

**Files:** Modify `report-app/build.ts`, `report-app/package.json`, `.github/workflows/{metrics,report-app}.yml`,
`scripts/self_metrics.py`, `scripts/test_self_metrics.py`, `docs/specs/self-metrics.md`, `docs/specs/report-app.md`, `features.toml`,
`github-config/src/Repos.ts`. Create `scripts/merge_sboms.py`, `scripts/test_merge_sboms.py`, `report-app/test/bundle.test.ts`.

- [ ] **Step 1: `pnpm bundle`.** esbuild makes `dist/receiver.js` and `dist/app.js` (ES modules, `platform: "neutral"`, target ES2024,
  not minified, so that a deployed file can be read) and copies `migrations/`. `test/bundle.test.ts` builds into a temporary
  directory and holds: exactly `receiver.js`, `app.js`, `migrations/0001_reports.sql`; no import, no unresolved `require(`, `eval(`,
  `new Function` or `node:` in either; each has a default export with `fetch`; `app.js` does not hold the schema check. An `INSERT` or
  `DELETE` is only in `receiver.js`.
- [ ] **Step 2: the figures.** `self_metrics.py` takes a list of pnpm packages instead of one. The reports of report-app are
  `report-app/vitest.json`, `report-app/vitest-coverage/coverage-summary.json` and `report-app/pnpm-audit.json`; github-config's keep
  their names. `packages` lists `scripts`, `github-config`, `report-app`. Tests are summed. The repository's coverage needs all three
  coverage reports. The repository's advisories are the sum of both audits and are left out when either is missing; each package
  keeps its own. Tests first. In `metrics.yml`: install, a step with id `report-app` (`continue-on-error`), its audit, the gate
  `report-app=$REPORT_APP`. Update the module's text and `docs/specs/self-metrics.md`.
- [ ] **Step 3: the SBOM.** `merge_sboms.py NAME VERSION OUT SBOM...`, standard library only: one CycloneDX document whose root is
  `NAME` and depends directly on what each input's root depends on; `scripts/components.py` reads the direct dependencies from the
  root, and the two package names are no dependencies. Components and dependency entries with the same `bom-ref` become one, their
  `dependsOn` joined; the order is fixed. It refuses an input that is not CycloneDX, has no root in its graph, or has another
  `specVersion` than the first. Tests first, one through `components.py`. In `metrics.yml` the step makes both SBOMs and merges them
  as `control-tower` at `$GITHUB_REF_NAME`.
- [ ] **Step 4: the release file.** A step at a tag, before `release-assets`: `pnpm bundle`, then
  `tar -czf "$RUNNER_TEMP/release-assets/report-app.tar.gz" -C report-app/dist .`. `report-app.yml` runs `pnpm bundle` on every pull
  request too. Update the workflow's opening text and `test_self_metrics.py`'s lists of steps.
- [ ] **Step 5: the required check.** In `github-config/src/Repos.ts` control-tower's `requiredChecks` gets `"report-app"`, and the
  test in `test_self_metrics.py` that quotes the line follows. This only declares it: applying it is a separate step for the owner,
  after the merge.
- [ ] **Step 6:** the contract with infra in `docs/specs/report-app.md`, citing `bundle.test.ts`. All checks, `pnpm check` in
  github-config and the script tests included. Commit `feat(report-app): built files on the release, and the package in the figures
  (#230)`.

---

### Task 8: The decision and the documents

**Files:** Create `docs/adr/0052-the-receiver-and-the-report-app.md`, `.github/dependabot.yml`. Modify `docs/adr/README.md`,
`features.toml`, `docs/services.md`, `README.md`, `CHANGELOG.md`, `docs/specs/{report-app,repository-report}.md`.

- [ ] **Step 1: ADR-0052,** `status: Proposed`, date 2026-12-31, in the shape of ADR-0051: the context, the seven decisions of the
  design with their reasons, the consequences (good, bad), the alternatives (one Worker with a path without a login; pages with a
  framework; a schema library at run time; `ctx.access` instead of checking the token; infra building from source). It says what it
  amends: ADR-0051's limit of 1 MB becomes 200 KB, and ADR-0025 point 2 gets Workers beside the browser and github-config. It is a
  new part and not a port, so the comparison of ADR-0025 point 5 does not apply. Also: request logging is off; the measured
  computing times, as measured on the owner's machine, with Cloudflare's still to be measured.
- [ ] **Step 2: `.github/dependabot.yml`:** npm in `/report-app`, weekly on Monday, `@types/node` majors ignored with the reason
  (AGENTS.md rule 4), its owner in `features.toml`. Nothing for the other directories: that is not this change.
- [ ] **Step 3:** the row in `docs/adr/README.md`; the ADR in `features.toml` and the specs' heads; `docs/services.md`: the two Workers
  and the database as **planned** (dashed), because nothing is deployed yet; README: the row in the table, the commands, Releasing
  (six files, the SBOM of both lockfiles); the CHANGELOG entry under `## [Unreleased]`, `### Added`, which says that nothing is sent
  or deployed yet, and one under `### Changed` for the limit.
- [ ] **Step 4:** `scripts/validate.sh`, `python3.14 scripts/features.py`, all script tests, `pnpm check`. Commit
  `docs: ADR-0052, the receiver and the report app (#230)`.

---

### After the tasks (the controller)

1. Run the two built files in the real Workers runtime on this machine (`pnpm dlx wrangler dev --local`, or Miniflare) with a
   local D1 and the migration: a request without a token gets 401; a report signed with a test key, served by a local address in
   a **temporary** entry outside the repository, is stored; a page shows it; a page without a login gets 403.
2. The final review of the whole branch, one round of fixes, and a look at both pages in a browser, narrow and dark included.
3. Remove both working documents, set ADR-0052 to `Accepted` in the last commit, and ask the owner for the merge.
