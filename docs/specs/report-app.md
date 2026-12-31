# The receiver and the app of the daily reports

- **Date:** 2026-12-31
- **Status:** the package has its list of repositories and its check of the schema (#230). It receives and shows nothing
  yet
- **Decision records:** [ADR-0050](../adr/0050-each-repository-reports-for-itself.md) (each repository reports for
  itself)
- **Code:** [`report-app/`](../../report-app): [`build.ts`](../../report-app/build.ts) (what is generated) and
  [`src/list.ts`](../../report-app/src/list.ts) (a listed repository); tests in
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
