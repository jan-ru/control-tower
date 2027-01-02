# control-tower

[![Validate](https://github.com/jan-ru/control-tower/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/jan-ru/control-tower/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/jan-ru/control-tower?include_prereleases&sort=date)](https://github.com/jan-ru/control-tower/releases)

Cross-repo quality, security and performance indicators for the maintainer's repositories. Each repository keeps its
own gates; this one defines a common metrics format, collects what the repositories publish, and shows it in one place
([ADR-0001](docs/adr/0001-observe-centrally-gate-locally.md)).

Formerly `jan-ru/system-health`, renamed in December 2026; GitHub redirects the old name. The ADRs keep the old name
where they record history, such as `system-health#13`.

## How it fits together

```mermaid
flowchart LR
    subgraph repos["Each repository: gates stay here (sources.toml)"]
        FT["finance-tools"]
        CT["cap-tools"]
        SV["my-svelte-app"]
        BG["businessglossary"]
        DT["design-tokens"]
        INF["infra"]
        CTW["control-tower itself"]
        ABE["a-bos-effect"]
        GHR[".github"]
    end
    FT & CT & SV & BG & DT & INF -- "release assets:<br/>metrics.json, sbom.cdx.json" --> PUB[("Published files")]
    CTW & ABE & GHR -- "workflow artifact:<br/>metrics.json" --> PUB
    PUB -- "daily pull,<br/>read-only token" --> COL["Collector"]
    SCH["schema/metrics.v1.schema.json"] -. validates .-> COL
    OSV["OSV"] -. "advisories for<br/>each SBOM" .-> COL
    COL -- "valid: commit" --> HIST[("History")]
    COL -- "invalid: report" --> REP["Failed run<br/>(GitHub emails it)"]
    HIST --> IDX["dependencies.json,<br/>index.json"]
    HIST & IDX --> PAGE["REPORT.md"]
    IDX -- "compared with<br/>the previous one" --> WORSE["What-got-worse issue"]
```

The collector and the history follow [ADR-0002](docs/adr/0002-pull-metrics-do-not-push.md), the page
[ADR-0006](docs/adr/0006-markdown-report.md), the issue [ADR-0028](docs/adr/0028-the-quality-loop.md).

**[Open the report](../../blob/history/REPORT.md)**, rewritten after every collection.

A repository can also make this report about itself, with its own token, as the summary of its workflow run
([ADR-0050](docs/adr/0050-each-repository-reports-for-itself.md)). Only control-tower does so today, daily; the others are to
follow (#231, #232). The report also becomes one file in a format of its own ([spec](docs/specs/repository-report.md)).
A daily run sends that file to a receiver, and an app shows the reports behind a login, at
[report.jrmuller.nl](https://report.jrmuller.nl). Both are built here and deployed by infra ([ADR-0052](docs/adr/0052-the-receiver-and-the-report-app.md)).
A third part, deployed the same way, counts the traffic of the sites every hour and warns by email near Cloudflare's limit
([ADR-0054](docs/adr/0054-traffic-counts-and-warnings.md)).

## Contents

| Path | What it holds |
|---|---|
| [`schema/metrics.v1.schema.json`](schema/metrics.v1.schema.json) | The metrics format, version 1 ([ADR-0003](docs/adr/0003-metrics-format-v1.md)), with per-artifact and per-package figures ([ADR-0004](docs/adr/0004-artifact-and-packages.md)) and OpenSSF Scorecard results ([ADR-0005](docs/adr/0005-openssf-scorecard.md)) |
| `examples/valid/`, `examples/invalid/` | Files that must validate, and files that must not, each breaking one rule named by its file name. The numbers are illustrative. |
| [`schema/report.v1.schema.json`](schema/report.v1.schema.json), `examples/report/` | The format of a repository's own report, version 1: what may leave a repository, and nothing else ([ADR-0051](docs/adr/0051-the-report-format-version-1.md)), with examples that must validate and that must not |
| [`scripts/validate.sh`](scripts/validate.sh) | Checks both schemas against their examples; CI runs it |
| [`sources.toml`](sources.toml) | The repositories the collector pulls from, and where each publishes its `metrics.json`; `release_overdue_days`, after how many days the report flags a release as overdue ([ADR-0007](docs/adr/0007-release-status.md)); `advisory_grace_days`, after how many days a high advisory is flagged ([ADR-0008](docs/adr/0008-current-advisories.md)); and `dora_window_days` and `fix_release_days`, the Performance section's window and how soon a next release counts as a fix release ([ADR-0010](docs/adr/0010-delivery-performance.md)) |
| [`scripts/collect.py`](scripts/collect.py), [`github.py`](scripts/github.py), [`releases.py`](scripts/releases.py), [`advisories.py`](scripts/advisories.py) | The collector: fetches, validates and stores each `metrics.json` ([ADR-0002](docs/adr/0002-pull-metrics-do-not-push.md)), each repository's release status in `releases.json` ([ADR-0007](docs/adr/0007-release-status.md)), and the current advisories of each latest release's SBOM, looked up in OSV, in `advisories.json` ([ADR-0008](docs/adr/0008-current-advisories.md)), and each artifact's releases with the lead time of each commit they shipped, in `deliveries.json` ([ADR-0010](docs/adr/0010-delivery-performance.md)); and the run itself, when it started and how long it took per source, in `run.json`; specs: [collector](docs/specs/collector.md), [advisory checks](docs/specs/advisory-checks.md), [SBOM ingestion](docs/specs/sbom-ingestion.md) |
| [`dependencies.toml`](dependencies.toml), [`scripts/dependencies.py`](scripts/dependencies.py) | How the repositories depend on each other ([ADR-0015](docs/adr/0015-dependency-graph.md)): edges found in their workflows and manifests, what the collector reads, and declared edges no file states, stored as `dependencies.json` and drawn as a graph in the report; [spec](docs/specs/dependency-graph.md) |
| [`scripts/components.py`](scripts/components.py), [`scripts/third_party.py`](scripts/third_party.py) | The third-party dependencies ([ADR-0037](docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)): each latest release's direct dependencies and their footprint, read from the SBOM's graph and stored by the collector as `components.json`, and `third_party.py` renders them with version drift and totals as `DEPENDENCIES.md`; [spec](docs/specs/third-party-dependencies.md) |
| [`scripts/report.py`](scripts/report.py), `scripts/report_*.py` | The page: renders what is stored into `REPORT.md` ([ADR-0006](docs/adr/0006-markdown-report.md)), one module per section |
| [`scripts/repository_report.py`](scripts/repository_report.py), [`report_document.py`](scripts/report_document.py), [`send_report.py`](scripts/send_report.py), [`repository-report.yml`](.github/workflows/repository-report.yml), [`report.yml`](.github/workflows/report.yml) | A repository's own report ([ADR-0050](docs/adr/0050-each-repository-reports-for-itself.md)): the program that makes `report.json` and the page, the one that sends the file, the workflow every repository can call, and control-tower's own call of it; [spec](docs/specs/repository-report.md) |
| [`scripts/self_metrics.py`](scripts/self_metrics.py), [`metrics.yml`](.github/workflows/metrics.yml) | control-tower's own `metrics.json`, built on every push to main and collected like any other source's: the tests and line coverage of `scripts/`, github-config and report-app, the advisories of the last two, a coverage figure for the whole repository over the lines of all three, and the outcomes of the schema, test, github-config and report-app steps; [spec](docs/specs/self-metrics.md) |
| [`history` branch](../../tree/history) | What was collected: `<owner>/<repo>/<artifact>/<commit>.json` (`_repository` when the file names no artifact), `latest.json`, the newest per repository and artifact, `<owner>/<repo>/releases.json`, each repository's release status (latest release per artifact and the commits since it, plus `missing_metrics`: releases after the first one with a `metrics.json` that published none, [ADR-0007](docs/adr/0007-release-status.md)), `<owner>/<repo>/advisories.json`, the current advisories of each latest release with an SBOM ([ADR-0008](docs/adr/0008-current-advisories.md)), with the repository's own "not affected" analyses from the SBOM's VEX ([ADR-0013](docs/adr/0013-recorded-not-affected-analyses.md)), `<owner>/<repo>/deliveries.json`, each artifact's releases since its first with a `metrics.json` and the lead time of each commit in them ([ADR-0010](docs/adr/0010-delivery-performance.md)), `<owner>/<repo>/components.json`, each latest release's direct dependencies, their footprint and its components, with one totals row per release read ([ADR-0037](docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)), `run.json`, the last collection's start, finish and seconds, overall and per source and phase, with its Actions run, `REPORT.md` and `DEPENDENCIES.md`. Written by [`collect.yml`](.github/workflows/collect.yml) daily; on its own branch because main takes changes only through pull requests |
| [`features.toml`](features.toml), [`scripts/features.py`](scripts/features.py) | The features: each owns its files, and its spec's statements cite the tests that prove them; a file no feature owns fails CI ([ADR-0016](docs/adr/0016-feature-registry.md)); [spec](docs/specs/feature-registry.md) |
| [`overview/action.yml`](overview/action.yml), [`scripts/overview.py`](scripts/overview.py) | The release overview every repository's release carries ([ADR-0040](docs/adr/0040-one-release-overview.md)): one PDF per audience of the tag's train, from the repository's files and its `docs/overview.toml`, printed from HTML by Chromium; with its releases, measures and roadmap, and a repository's own pages; [spec](docs/specs/release-overview.md) |
| [`scripts/index.py`](scripts/index.py) | One index of every repository read for the dependency graph: workspaces, packages, modules, features, spec statements and tests, with metrics such as features without a spec and tests no spec cites, and each repository's size in non-blank lines of code without tests, stored as `index.json` (version 3) on `history` ([ADR-0017](docs/adr/0017-cross-repo-index.md), as changed by [ADR-0019](docs/adr/0019-index-lists-only-uncited-tests.md) and [ADR-0035](docs/adr/0035-size-is-lines-of-code-without-tests.md)); [spec](docs/specs/index.md) |
| [`scripts/worse.py`](scripts/worse.py), [`scripts/worse_issue.sh`](scripts/worse_issue.sh) | What got worse between the index before a collection and the one it writes: one issue labelled `what-got-worse`, opened, updated or closed by [`collect.yml`](.github/workflows/collect.yml) after each collection ([ADR-0028](docs/adr/0028-the-quality-loop.md)); [spec](docs/specs/what-got-worse.md) |
| [`scripts/ct.py`](scripts/ct.py) | `ct`, the index from the command line, as text or `--json` for agents: `ct show finance-tools/fintran --specs`, `ct gaps`, `ct find camt053`; `ct index` builds the index on your own machine ([ADR-0018](docs/adr/0018-ct-cli.md)); [spec](docs/specs/ct.md) |
| [`browser/`](browser/index.html) | The index in a static page: the views of `ct`, ported to JavaScript and tested against it, with links and red on what is missing; open `browser/index.html` from a checkout ([ADR-0021](docs/adr/0021-static-browser.md)); [spec](docs/specs/browser.md) |
| [`front-door/`](front-door/index.html) | One public page that links to every app and site, with each one's latest release and last daily check; each release carries it, and jan-ru/infra publishes it at [jrmuller.nl](https://jrmuller.nl) ([ADR-0048](docs/adr/0048-one-front-door.md)); [spec](docs/specs/front-door.md) |
| [`great-docs.yml`](great-docs.yml), [`scripts/docs_site.py`](scripts/docs_site.py), [`docs-site/action.yml`](docs-site/action.yml) | The documentation below as a site, built with Great Docs on every pull request and for each release, which jan-ru/infra publishes ([ADR-0047](docs/adr/0047-the-documents-as-a-site.md)); [spec](docs/specs/docs-site.md) |
| [`github-config/`](github-config/README.md), [`github-config.yml`](.github/workflows/github-config.yml) | The repositories' settings and shared files as code: TypeScript, Effect and Alchemy, its own pnpm package ([ADR-0012](docs/adr/0012-github-config-as-code.md)), type-checked and tested offline on every pull request; [spec](docs/specs/github-config.md) |
| [`report-app/`](report-app/README.md), [`report-app.yml`](.github/workflows/report-app.yml) | The receiver of the daily reports, and the app that shows them behind a login ([ADR-0052](docs/adr/0052-the-receiver-and-the-report-app.md)), and the hourly count of the traffic, which warns near the limit ([ADR-0054](docs/adr/0054-traffic-counts-and-warnings.md)): three Cloudflare Workers in TypeScript, their own pnpm package, checked and built on every pull request; each release carries them for jan-ru/infra to deploy, which it does for the first two and not yet for the count; [spec](docs/specs/report-app.md), [spec of the traffic](docs/specs/traffic.md) |

## Documentation

| Path | What it holds |
|---|---|
| [`docs/adr/`](docs/adr/README.md) | The design decisions |
| [`docs/specs/`](docs/specs) | The as-built specs, one per feature, each statement citing its tests |
| [`docs/vision.md`](docs/vision.md) | What the system is for |
| [`docs/policies/`](docs/policies) | What must hold: the System Control, [Information Protection](docs/policies/information-protection.md) (approved, [ADR-0032](docs/adr/0032-information-protection-policy-approved.md)), Service Continuity and Service Level policies, the [README standard](docs/policies/readme.md), and the lists they keep: [delegations](docs/policies/delegations.md), approved third parties, infrastructure not yet in code |
| [`docs/procedures/`](docs/procedures) | How: [change](docs/procedures/change.md), incident, weekly review, engagement, a repository joining or leaving |
| [`docs/governance.md`](docs/governance.md) | How the vision, the policies and the procedures fit together, as a map |
| [`docs/services.md`](docs/services.md) | Where the system runs: which service does which job, as a map |
| [`docs/research/`](docs/research/README.md) | Research notes: assessments of tools, libraries and approaches, dated so they can be revisited |

## Checking

The scripts need Python 3.14 or newer and the standard library only; CI sets up 3.14, and a job that is not required,
`Python 3.15`, runs the feature check and the tests on 3.15 ahead of moving the floor ([`validate.yml`](.github/workflows/validate.yml)).

```sh
scripts/validate.sh                              # needs uv; CI uses CHECK="pipx run check-jsonschema==0.40.0"
python3 -m unittest discover -s scripts          # the collector and the report; CHECK_REAL=1 adds the real schema check
python3 scripts/features.py                      # every file owned by a feature, every spec citation resolves (--json)
python3 scripts/collect.py                       # a collection into ./history (ignored by git), with your gh login
python3 scripts/dependencies.py                  # ./history/dependencies.json, with your gh login
python3 scripts/index.py history                 # ./history/index.json, the cross-repo index, with your gh login
python3 scripts/report.py                        # ./history/REPORT.md from that collection
python3 scripts/repository_report.py jan-ru/control-tower . /tmp/report  # its own report, from a checkout with its full history
python3 scripts/ct.py gaps                       # read the index (the one `ct index` built, else history's; or --index <file>)
python3 -m http.server -d browser                # the browser at localhost:8000 (?index=<url> for another index)
python3 -m http.server -d front-door             # the front door at localhost:8000
(cd report-app && pnpm install && pnpm check)    # the receiver, the report app and the traffic count; needs Node 26 and pnpm
(cd report-app && pnpm bundle)                   # their built files, in report-app/dist/, as a release carries them
```

## Releasing

control-tower releases as jan-ru/.github ADR-0001 says, so other repositories pin its actions (the feature check,
`overview/`) to a released tag's commit, which Dependabot moves:

1. In a PR, rename `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md) to `## [YYYY.0M.0D] — YYYY-MM-DD`, with a fresh
   `## [Unreleased]` above it, and merge it once its checks are green.
2. Tag the merge commit on `main` and push the tag:

   ```sh
   git switch main && git pull --ff-only
   git tag -a YYYY.0M.0D -m YYYY.0M.0D && git push origin YYYY.0M.0D
   ```

The tag runs [`metrics.yml`](.github/workflows/metrics.yml): it measures the tag, writes `metrics.json`, one SBOM of
the lockfiles of github-config and report-app, control-tower's own release overview, the documentation site
(`docs-site.tar.gz`, which infra's Deploy sites needs), the receiver, the report app and the traffic count
(`report-app.tar.gz`, for infra to deploy) and the front door's page (`front-door.tar.gz`), and the shared release
workflow creates the release with all six, its notes from the tag's section of the changelog. A failed step after
`metrics.json` leaves the tag without a release: delete it (`git push origin :refs/tags/YYYY.0M.0D`), fix the cause in
a PR and tag again. A tag that has a release is never moved; one release a day at most.

## Status

The decisions, the format, the collector and the report are in place. cap-tools, finance-tools (both trains),
my-svelte-app, businessglossary, design-tokens and infra publish a `metrics.json` and an SBOM (`sbom.cdx.json`) with
each release; cap-tools attaches the SBOM from 2026.12.08, and infra releases from 2026.12.18. control-tower measures itself on every push to main (`metrics.yml`) and is a source like
the others; it releases from 2026.12.18 ([Releasing](#releasing)). a-bos-effect measures itself on every push to main
too, and does not release. jan-ru/.github is a source too, and publishes nothing yet; the report shows it as "nothing
published".

my-svelte-app, businessglossary, design-tokens, control-tower itself and jan-ru/.github are the public sources;
a-bos-effect is private since 2026-12-31.
my-svelte-app's development moved back there from the private my-svelte-app-dev, archived on 2026-11-19, which
ADR-0001 and ADR-0002 still name as of their date.

## License and security

This repository has no license file. Report a vulnerability as [SECURITY.md](SECURITY.md) says.
