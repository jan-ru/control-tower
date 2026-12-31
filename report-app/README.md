# report-app

The receiver of the daily reports that the repositories make of themselves (ADR-0050), and the app that shows them.
So far it holds the list of repositories and the compiled check of the report's schema. What it does, with the tests
that prove it, is in [docs/specs/report-app.md](../docs/specs/report-app.md).

It needs Node 26 or newer and pnpm. It has no runtime dependency.

```sh
pnpm install
pnpm check      # generate, type-check, the dependency check, the tests; what CI runs
pnpm generate   # src/generated/ alone, from ../schema/report.v1.schema.json and ../sources.toml
```

The tests also generate, so `pnpm exec vitest run` works in a fresh checkout. `src/generated/` is not in git.
