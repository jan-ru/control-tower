# system-health

[![Validate](https://github.com/jan-ru/system-health/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/jan-ru/system-health/actions/workflows/validate.yml)
[![Metrics format](https://img.shields.io/badge/metrics%20format-v1-blue)](schema/metrics.v1.schema.json)

Cross-repo quality, security and performance indicators for the maintainer's repositories. Each repository keeps its
own gates; this one defines a common metrics format, collects what the repositories publish, and shows it in one place
([ADR-0001](docs/adr/0001-observe-centrally-gate-locally.md)).

## Layout

| Path | What it holds |
|---|---|
| [`schema/metrics.v1.schema.json`](schema/metrics.v1.schema.json) | The metrics format, version 1 ([ADR-0003](docs/adr/0003-metrics-format-v1.md)), with per-artifact and per-package figures ([ADR-0004](docs/adr/0004-artifact-and-packages.md)) |
| `examples/valid/`, `examples/invalid/` | Files that must validate, and files that must not, each breaking one rule named by its file name. The numbers are illustrative. |
| [`scripts/validate.sh`](scripts/validate.sh) | Checks the schema against both sets of examples; CI runs it |
| [`docs/adr/`](docs/adr/README.md) | The design decisions |

## Checking

```sh
scripts/validate.sh        # needs uv; CI uses CHECK="pipx run check-jsonschema==0.39.0"
```

## Status

Steps 1 and 2 of the plan: the decisions and the format. Next: the first repository that publishes a `metrics.json`
(my-svelte-app-dev), then cap-tools and finance-tools, then the collector ([ADR-0002](docs/adr/0002-pull-metrics-do-not-push.md))
and the page.
