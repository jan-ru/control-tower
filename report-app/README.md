# report-app

The receiver of the daily reports that the repositories make of themselves (ADR-0050), and the app that shows them.
jan-ru/infra deploys both from a release. What they do, with the tests that prove it, is in
[docs/specs/report-app.md](../docs/specs/report-app.md). Why they are built this way is in
[ADR-0052](../docs/adr/0052-the-receiver-and-the-report-app.md).

A third Worker counts the traffic of the sites every hour and warns by email near Cloudflare's limit. infra does not
deploy it yet. Its spec is [docs/specs/traffic.md](../docs/specs/traffic.md), and the reasons are in
[ADR-0054](../docs/adr/0054-traffic-counts-and-warnings.md).

It needs Node 26 or newer and pnpm. It has no runtime dependency; the build puts a few
small parts of Ajv and ajv-formats in the receiver's file.

```sh
pnpm install
pnpm check      # generate, type-check, the dependency check, the tests; what CI runs
pnpm generate   # src/generated/ alone, from ../schema/report.v1.schema.json and ../sources.toml
pnpm bundle     # dist/: the three Workers and the migrations, as a release carries them
```

The tests also generate, so `pnpm exec vitest run` works in a fresh checkout. `src/generated/` is not in git.
