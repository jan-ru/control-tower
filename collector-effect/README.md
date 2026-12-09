# collector-effect: `scripts/collect.py` in Effect-TS

A trial ([ADR-0025](../docs/adr/0025-effect-collector-beside-python.md), [spec](../docs/specs/collector-effect.md)):
the collector ported to Effect, beside the Python one, writing the same files to `history/`, so the two can be
compared on performance and quality and one chosen. `scripts/collect.py` stays the daily collector until then.

```sh
pnpm install                                   # here; Node 22.18+ runs the .ts files directly
node src/bin.ts [HISTORY]                      # from anywhere; as python3 scripts/collect.py [HISTORY]
pnpm check                                     # type check (tsgo with Effect's diagnostics) and unit tests
python3 parity/test_scenarios.py -v            # both collectors on test_collect.py's edge cases; CHECK as in CI
python3 parity/parity.py --help                # record, compare or live against the real sources
```

## Modules

| Module | `collect.py` | What it does |
|---|---|---|
| `Services.ts` | `gh`, `osv_api`, `check_schemas` | GitHub, OSV and the schema check as services, with typed errors |
| `Live.ts` | `GitHub`, `osv_api`, `check_schemas` | The real ones: Effect's HTTP client on one undici dispatcher, `check-jsonschema` as a child process |
| `Collect.ts` | `collect`, `fetch_*`, `problems`, `write_latest`, `advisories_status`, `check_source`, `summary`, `run_record` | The run: stages, fibers, the leaf semaphore, the report |
| `Releases.ts` | `stored_at_tags`, `Lookups`, `release_status`, `deliveries_status` | Release status and delivery history |
| `Advisories.ts`, `Cvss.ts`, `StatedRange.ts` | SBOM, OSV, CVSS, stated ranges | Pure |
| `History.ts` | the `history/` reads and writes | Glob, sort and write as Python does |
| `PyJson.ts`, `Py.ts`, `Zip.ts` | `json`, `round`, `quote`, `fromisoformat`, `zipfile` | Python's behaviour where it shows in a file |
| `Main.ts`, `bin.ts` | `main` | sources.toml, run.json, the summary, exit codes |

`parity/replay.ts` is `bin.ts` with recorded GitHub and OSV answers in place of the live ones.
