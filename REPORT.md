# System health

Generated 2027-01-02 09:51 UTC · 9 of 9 sources reporting · format [v1](https://github.com/jan-ru/control-tower/blob/main/schema/metrics.v1.schema.json)

Collected 2027-01-02 09:48:45 UTC in 16.0 s ([run](https://github.com/jan-ru/control-tower/actions/runs/53280555017))

<details><summary>Collection time per source</summary>

| Source | Metrics | Releases and advisories | Total |
|---|---|---|---|
| cap-tools | 1.3 s | 3.1 s | 4.4 s |
| finance-tools | 1.5 s | 10.5 s | 12.0 s |
| my-svelte-app | 1.6 s | 2.2 s | 3.8 s |
| businessglossary | 1.7 s | 2.3 s | 4.0 s |
| design-tokens | 1.0 s | 1.2 s | 2.2 s |
| control-tower | 1.0 s | 1.1 s | 2.1 s |
| .github | 1.0 s | 0.7 s | 1.7 s |
| a-bos-effect | 1.1 s | 0.7 s | 1.9 s |
| infra | 1.3 s | 1.8 s | 3.0 s |

</details>

## Needs attention

- ❌ **finance-tools**: scheduled job backup-freshness failed on 2027-01-01 ([run](https://github.com/jan-ru/finance-tools/actions/runs/53178439673)), never succeeded
- ❌ **control-tower**: scheduled job collect failed on 2027-01-02 ([run](https://github.com/jan-ru/control-tower/actions/runs/53261429730)), last succeeded 2026-12-31

## Overview

| Repository | Measured | Gates | Coverage | Tests | Size | Open issues | Advisories | Scorecard | Lighthouse |
|---|---|---|---|---|---|---|---|---|---|
| **.github** | [2027-01-01](https://github.com/jan-ru/.github/actions/runs/53130603919) · `13f33b1` | ✅ 3 of 3 passed | _not measured_ | ✅ 87 passed, 0 failed | 74 lines <sub>main · 13f33b1</sub> | 1 | _not measured_ | _not measured_ | _not measured_ |
| **a-bos-effect** | [2027-01-01](https://github.com/jan-ru/a-bos-effect/actions/runs/53130638503) · `10dd4c3` | ✅ 5 of 5 passed | 96.1 % | ✅ 331 passed, 0 failed | 4,228 lines <sub>main · 10dd4c3</sub> | _not measured_ | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | _not measured_ | _not measured_ |
| **businessglossary** | [2026-12-27](https://github.com/jan-ru/businessglossary/actions/runs/52170859595) · `3298c4c` | ✅ 5 of 5 passed | 98.0 % | ✅ 156 passed, 0 failed | 1,962 lines <sub>main · ca4faa7</sub> | 1 | ✅ 0 critical, 0 high <sub>osv · v0.1.13</sub> | 6.3 <sub>v5.7.0</sub> | _not measured_ |
| **cap-tools** | [2026-12-30](https://github.com/jan-ru/cap-tools/actions/runs/52747982971) · `e6bd0ba` | ✅ 20 of 20 passed | 45.1 % | ✅ 1,987 passed, 0 failed, 73 skipped | 47,069 lines <sub>main · 71ab15d</sub> | _not measured_ | 🟠 0 critical, 1 high · 🔧 development tools: _not measured_ <sub>osv · 2026.12.30</sub> | 5.4 <sub>v5.7.0</sub> | _not measured_ |
| **control-tower** | [2027-01-02](https://github.com/jan-ru/control-tower/actions/runs/53274934885) · `cd771c8` | ✅ 4 of 4 passed | 96.5 % | ✅ 1,331 passed, 0 failed | 12,238 lines <sub>main · cd771c8</sub> | 17 | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | _not measured_ | _not measured_ |
| **design-tokens** | [2026-12-27](https://github.com/jan-ru/design-tokens/actions/runs/52126454278) · `77b8c34` | ✅ 5 of 5 passed | 100.0 % | ✅ 105 passed, 0 failed | 426 lines <sub>main · fff110e</sub> | 0 | ✅ 0 critical, 0 high <sub>osv · v0.2.0</sub> | 5.7 <sub>v5.7.0</sub> | _not measured_ |
| **finance-tools · education** | [2026-12-29](https://github.com/jan-ru/finance-tools/actions/runs/52558986706) · `52abb31` | ✅ 1 of 1 passed | 96.6 % | ✅ 9,525 passed, 0 failed, 3 skipped | 46,082 lines <sub>main · a256c61</sub> <sub>in its packages</sub> | _not measured_ | ✅ 0 critical, 0 high, 1 not affected <sub>osv · edu-2026.12.29</sub> | 5.5 <sub>v5.7.0</sub> | _not measured_ |
| **finance-tools · finance** | [2026-12-27](https://github.com/jan-ru/finance-tools/actions/runs/52164296090) · `b9cbd11` | ✅ 1 of 1 passed | 93.9 % | ✅ 19,337 passed, 0 failed, 30 skipped | 133,591 lines <sub>main · a256c61</sub> <sub>in its packages</sub> | _not measured_ | ✅ 0 critical, 0 high, 5 not affected <sub>osv · 2026.12.27</sub> | 5.5 <sub>v5.7.0</sub> | _not measured_ |
| **infra** | [2027-01-02](https://github.com/jan-ru/infra/actions/runs/53275655059) · `08959e0` | ✅ 2 of 2 passed | _not measured_ | _not measured_ | 1,440 lines <sub>main · 08959e0</sub> | _not measured_ | ✅ 0 critical, 0 high <sub>osv · 2027.01.05</sub> | 5.4 <sub>v5.7.0</sub> | _not measured_ |
| **my-svelte-app** | [2027-01-01](https://github.com/jan-ru/my-svelte-app/actions/runs/53131399949) · `c955947` | ✅ 1 of 1 passed | 99.4 % | ✅ 1,709 passed, 0 failed | 18,111 lines <sub>main · c955947</sub> | 6 | ✅ 0 critical, 0 high <sub>osv · 2027.01.01</sub> | 6.3 <sub>v5.7.0</sub> | 0.90 |
| **Total** | | | 84.0 % <sub>size-weighted, over 7 of 9</sub> | ✅ 25,043 passed, 0 failed, 103 skipped <sub>over 8 of 9</sub> | 289,275 lines <sub>over 9 of 9</sub> | 25 <sub>over 5 of 9</sub> | | 5.8 <sub>mean, not a ranking, over 6 of 9</sub> | |

<sub>Coverage of the whole repository or artifact; per-package figures are in its section. Scorecard: OpenSSF Scorecard's overall score, 0 to 10, compared check by check under Security. Lighthouse: performance score of the measured page, 0 to 1. Open issues: issues, not pull requests, open on the default branch's repository when the index was last built. Size: non-blank lines of code without tests, counted on the default branch at the commit shown, not at the release like the other columns (docs/adr/0035-size-is-lines-of-code-without-tests.md). Advisories marked osv are current: looked up in OSV for the latest release's SBOM on every collection. The other advisory counts are as measured, comparable only between files from the same scanner.</sub>

<sub>Total: each repository counted once. Coverage is each repository's coverage weighted by its Size (for an artifact standing in for its repository, the lines in its packages), not covered lines over all lines, which metrics.json does not carry yet (an average of percentages is not coverage, docs/adr/0004-artifact-and-packages.md). Tests, Size and Open issues are sums. Scorecard is a mean, not a ranking: each repository's score is computed over a different set of checks. A repository that does not measure a column is left out of that total, never counted as 0. finance-tools: its finance artifact, whose packages include the others'. Coverage leaves out .github, infra. Tests leave out infra. Open issues leaves out cap-tools, finance-tools, a-bos-effect, infra. Scorecard leaves out control-tower, .github, a-bos-effect.</sub>

## Non-conformances

| Repository | `untested` statements | Ratchet baselines | Known test failures |
|---|---|---|---|
| cap-tools | 2 | _not measured_ | _not measured_ |
| finance-tools | 2 | 445 <sub>in 22 files</sub> <sub>▼ -1 since 2026-12-26</sub> | 0 |
| my-svelte-app | 1 | _not measured_ | _not measured_ |
| businessglossary | 0 | _not measured_ | _not measured_ |
| design-tokens | 0 | _not measured_ | _not measured_ |
| control-tower | 0 | _not measured_ | _not measured_ |
| .github | 0 | _not measured_ | _not measured_ |
| a-bos-effect | 1 <sub>▲ +1 since 2026-12-25</sub> | _not measured_ | _not measured_ |
| infra | 0 | _not measured_ | _not measured_ |

Infrastructure not yet in code (control-tower): 16 <sub>▼ -1 since 2026-12-28</sub> entries. The list only shrinks.

<sub>Accepted non-conformances (System Control Policy §7), read from each repository's files at the head of its default branch. A count that went up since its last move needs a recorded reason, or it is a fault (weekly review, step 5); ▲ and ▼ show the last move and stay until the next. Ratchet baselines are the entries of the repository's `*_baseline.txt` files; known test failures are the lines of `docs/known-test-failures.tsv`. A repository without that file is _not measured_ for the count, never 0. Recorded "not affected" analyses are counted under Advisories.</sub>

## Production availability

| Repository | Last result | 2027-01: failed days | Last 30 days: days passed | Page checks up |
|---|---|---|---|---|
| my-svelte-app | 2027-01-02 07:07 UTC ok | 0 <sub>of at most 2</sub> | 25 of 25 | 100.0 % <sub>75 of 75</sub> |

<sub>The production probe's daily results (Service Level Policy, §5, Available), read from each repository's `probe-*` artifacts and kept here after GitHub drops them at 90 days. A day's result is its newest run: an incident is a page that ended down or slow after its retries. Page checks up counts each page of each day's result.</sub>
<sub>my-svelte-app: 25 of the last 30 days have a result; a day without a run is neither passed nor failed</sub>

## Dependencies

```mermaid
flowchart LR
    n0[".github"]
    n1["a-bos-effect"]
    n2["businessglossary"]
    n3["cap-tools"]
    n4["control-tower"]
    n5["design-tokens"]
    n6["finance-tools"]
    n7["infra"]
    n8["my-svelte-app"]
    n0 -- "reusable workflow, SECURITY.md generated by github-config" --> n4
    n1 -- "action" --> n0
    n1 -- "action, reusable workflow" --> n4
    n2 -- "action" --> n0
    n2 -- "action, reusable workflow" --> n4
    n2 -- "npm" --> n5
    n3 -- "action, reusable workflow" --> n0
    n3 -- "action, reusable workflow" --> n4
    n4 -- "action, reusable workflow, collects metrics.json" --> n0
    n4 -- "collects metrics.json" --> n1
    n4 -- "collects metrics.json, sbom.cdx.json" --> n2
    n4 -- "collects metrics.json, sbom.cdx.json" --> n3
    n4 -- "collects metrics.json, sbom.cdx.json" --> n5
    n4 -- "collects metrics.json, sbom.cdx.json" --> n6
    n4 -- "collects metrics.json, sbom.cdx.json" --> n7
    n4 -- "collects metrics.json, sbom.cdx.json" --> n8
    n5 -- "action" --> n0
    n5 -- "action, reusable workflow" --> n4
    n6 -- "action, reusable workflow" --> n0
    n6 -- "Python" --> n2
    n6 -- "action, reusable workflow" --> n4
    n6 -- "Python" --> n5
    n7 -- "action, reusable workflow" --> n0
    n7 -- "action, reusable workflow" --> n4
    n8 -- "action, reusable workflow" --> n0
    n8 -- "action, reusable workflow" --> n4
    n8 -- "npm" --> n5
    n8 -. "follows its LOGGING.md" .-> n6
    subgraph deploy_targets["Deploy targets"]
        t0(["Cloudflare Pages"])
        t1(["Cloudflare Workers"])
        t2(["Cloudflare Workers + D1"])
        t3(["Coolify"])
        t4(["Hetzner host"])
        t5(["Vercel"])
    end
    n1 == "the Worker and its D1 database" ==> t2
    n6 == "app images from GHCR" ==> t3
    n7 == "businessglossary's site, the docs of cap-tools, finance-tools and control-tower, and control-tower's front door" ==> t1
    n7 == "the shared host and Rivet" ==> t4
    n8 == "API docs" ==> t0
    n8 == "the app" ==> t5
```

<sub>An arrow points from a repository to what it depends on. Solid: stated in its files or read by the collector; dashed: declared in `dependencies.toml`, which no file states; thick: where a repository deploys, declared in `dependencies.toml` with the workflow that does it.</sub>

- jan-ru/.github → jan-ru/control-tower is declared in `dependencies.toml` and now stated by a file or the collector: drop it there.

| From | To | How | Where |
|---|---|---|---|
| jan-ru/.github | jan-ru/control-tower | declared: SECURITY.md generated by github-config | `dependencies.toml` · [source](https://github.com/jan-ru/control-tower/blob/main/github-config/README.md) |
| jan-ru/.github | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/.github/blob/main/.github/workflows/report.yml) |
| jan-ru/a-bos-effect | jan-ru/.github | action | [`.github/workflows/metrics.yml`](https://github.com/jan-ru/a-bos-effect/blob/main/.github/workflows/metrics.yml) |
| jan-ru/a-bos-effect | jan-ru/control-tower | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/a-bos-effect/blob/main/.github/workflows/ci.yml) |
| jan-ru/a-bos-effect | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/a-bos-effect/blob/main/.github/workflows/report.yml) |
| jan-ru/businessglossary | jan-ru/.github | action | [`.github/workflows/main.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/main.yml) |
| jan-ru/businessglossary | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/businessglossary | jan-ru/control-tower | action | [`.github/workflows/main.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/main.yml) |
| jan-ru/businessglossary | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/report.yml) |
| jan-ru/businessglossary | jan-ru/design-tokens | npm | [`ui/package.json`](https://github.com/jan-ru/businessglossary/blob/main/ui/package.json) |
| jan-ru/cap-tools | jan-ru/.github | action | [`.github/workflows/code-quality.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/code-quality.yml) |
| jan-ru/cap-tools | jan-ru/.github | reusable workflow | [`.github/workflows/code-quality.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/code-quality.yml) |
| jan-ru/cap-tools | jan-ru/control-tower | action | [`.github/workflows/code-quality.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/code-quality.yml) |
| jan-ru/cap-tools | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/report.yml) |
| jan-ru/control-tower | jan-ru/.github | action | [`.github/workflows/metrics.yml`](https://github.com/jan-ru/control-tower/blob/main/.github/workflows/metrics.yml) |
| jan-ru/control-tower | jan-ru/.github | action | [`.github/workflows/validate.yml`](https://github.com/jan-ru/control-tower/blob/main/.github/workflows/validate.yml) |
| jan-ru/control-tower | jan-ru/.github | collected: metrics.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/.github | reusable workflow | [`.github/workflows/metrics.yml`](https://github.com/jan-ru/control-tower/blob/main/.github/workflows/metrics.yml) |
| jan-ru/control-tower | jan-ru/a-bos-effect | collected: metrics.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/businessglossary | collected: metrics.json, sbom.cdx.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/cap-tools | collected: metrics.json, sbom.cdx.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/design-tokens | collected: metrics.json, sbom.cdx.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/finance-tools | collected: metrics.json, sbom.cdx.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/infra | collected: metrics.json, sbom.cdx.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/control-tower | jan-ru/my-svelte-app | collected: metrics.json, sbom.cdx.json | [`sources.toml`](https://github.com/jan-ru/control-tower/blob/main/sources.toml) |
| jan-ru/design-tokens | jan-ru/.github | action | [`.github/workflows/main.yml`](https://github.com/jan-ru/design-tokens/blob/main/.github/workflows/main.yml) |
| jan-ru/design-tokens | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/design-tokens/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/design-tokens | jan-ru/control-tower | action | [`.github/workflows/main.yml`](https://github.com/jan-ru/design-tokens/blob/main/.github/workflows/main.yml) |
| jan-ru/design-tokens | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/design-tokens/blob/main/.github/workflows/report.yml) |
| jan-ru/finance-tools | jan-ru/.github | action | [`.github/workflows/qa.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/qa.yml) |
| jan-ru/finance-tools | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/finance-tools | jan-ru/.github | reusable workflow | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/finance-tools | jan-ru/businessglossary | Python | [`pyproject.toml`](https://github.com/jan-ru/finance-tools/blob/main/pyproject.toml) |
| jan-ru/finance-tools | jan-ru/control-tower | action | [`.github/workflows/import-guard.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/import-guard.yml) |
| jan-ru/finance-tools | jan-ru/control-tower | action | [`.github/workflows/quality-checks.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/quality-checks.yml) |
| jan-ru/finance-tools | jan-ru/control-tower | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/finance-tools | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/report.yml) |
| jan-ru/finance-tools | jan-ru/design-tokens | Python | [`pyproject.toml`](https://github.com/jan-ru/finance-tools/blob/main/pyproject.toml) |
| jan-ru/infra | jan-ru/.github | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/ci.yml) |
| jan-ru/infra | jan-ru/.github | action | [`.github/workflows/release.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/release.yml) |
| jan-ru/infra | jan-ru/.github | reusable workflow | [`.github/workflows/release.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/release.yml) |
| jan-ru/infra | jan-ru/control-tower | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/ci.yml) |
| jan-ru/infra | jan-ru/control-tower | action | [`.github/workflows/release.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/release.yml) |
| jan-ru/infra | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/report.yml) |
| jan-ru/my-svelte-app | jan-ru/.github | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/ci.yml) |
| jan-ru/my-svelte-app | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/my-svelte-app | jan-ru/.github | reusable workflow | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/my-svelte-app | jan-ru/control-tower | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/ci.yml) |
| jan-ru/my-svelte-app | jan-ru/control-tower | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/my-svelte-app | jan-ru/control-tower | reusable workflow | [`.github/workflows/report.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/report.yml) |
| jan-ru/my-svelte-app | jan-ru/design-tokens | npm | [`package.json`](https://github.com/jan-ru/my-svelte-app/blob/main/package.json) |
| jan-ru/my-svelte-app | jan-ru/finance-tools | declared: follows its LOGGING.md | `dependencies.toml` · [source](https://github.com/jan-ru/my-svelte-app/blob/main/docs/logging.md) |

| Repository | Deploys to | What | Workflow |
|---|---|---|---|
| jan-ru/a-bos-effect | Cloudflare Workers + D1 | the Worker and its D1 database | [`.github/workflows/deploy.yml`](https://github.com/jan-ru/a-bos-effect/blob/HEAD/.github/workflows/deploy.yml) |
| jan-ru/finance-tools | Coolify | app images from GHCR | [`.github/workflows/publish-images.yml`](https://github.com/jan-ru/finance-tools/blob/HEAD/.github/workflows/publish-images.yml) |
| jan-ru/infra | Cloudflare Workers | businessglossary's site, the docs of cap-tools, finance-tools and control-tower, and control-tower's front door | [`.github/workflows/deploy-sites.yml`](https://github.com/jan-ru/infra/blob/HEAD/.github/workflows/deploy-sites.yml) |
| jan-ru/infra | Hetzner host | the shared host and Rivet | [`.github/workflows/deploy.yml`](https://github.com/jan-ru/infra/blob/HEAD/.github/workflows/deploy.yml) |
| jan-ru/my-svelte-app | Cloudflare Pages | API docs | [`.github/workflows/docs.yml`](https://github.com/jan-ru/my-svelte-app/blob/HEAD/.github/workflows/docs.yml) |
| jan-ru/my-svelte-app | Vercel | the app | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/HEAD/.github/workflows/release-assets.yml) |

Third-party dependencies, their footprint and version drift: [DEPENDENCIES.md](DEPENDENCIES.md).

## Releases

| Repository | Release | Published | Age | Commits since | Last change |
|---|---|---|---|---|---|
| cap-tools | [2026.12.30](https://github.com/jan-ru/cap-tools/releases/tag/2026.12.30) | 2026-12-30 | 2 days | 17 <sub>whole repository</sub> | 2027-01-01 |
| finance-tools · education | [edu-2026.12.29](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.12.29) | 2026-12-29 | 3 days | 0 <sub>in its packages</sub> | 2027-01-02 |
| finance-tools · finance | [2026.12.27](https://github.com/jan-ru/finance-tools/releases/tag/2026.12.27) | 2026-12-27 | 5 days | 3 <sub>in its packages</sub> | 2027-01-02 |
| my-svelte-app | [2027.01.01](https://github.com/jan-ru/my-svelte-app/releases/tag/2027.01.01) | 2027-01-01 | 0 days | 0 <sub>whole repository</sub> | 2027-01-01 |
| businessglossary | [v0.1.13](https://github.com/jan-ru/businessglossary/releases/tag/v0.1.13) | 2026-12-27 | 5 days | 3 <sub>whole repository</sub> | 2027-01-01 |
| design-tokens | [v0.2.0](https://github.com/jan-ru/design-tokens/releases/tag/v0.2.0) | 2026-12-27 | 5 days | 3 <sub>whole repository</sub> | 2027-01-01 |
| control-tower | [2027.01.02](https://github.com/jan-ru/control-tower/releases/tag/2027.01.02) | 2027-01-02 | 0 days | 0 <sub>whole repository</sub> | 2027-01-02 |
| .github | _no release_ | | | | 2027-01-01 |
| a-bos-effect | _no release_ | | | | 2027-01-01 |
| infra | [2027.01.05](https://github.com/jan-ru/infra/releases/tag/2027.01.05) | 2027-01-02 | 0 days | 0 <sub>whole repository</sub> | 2027-01-02 |

## Scheduled jobs

| Repository | Workflow | Schedule | Last run | Last success | State |
|---|---|---|---|---|---|
| cap-tools | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:20](https://github.com/jan-ru/cap-tools/actions/runs/53253446171) success | [2027-01-02 05:20](https://github.com/jan-ru/cap-tools/actions/runs/53253446171) | ok |
| cap-tools | weekly-builds | `0 9 * * 6` weekly on Saturday at 09:00 UTC | [2027-01-02 09:02](https://github.com/jan-ru/cap-tools/actions/runs/53275745220) success | [2027-01-02 09:02](https://github.com/jan-ru/cap-tools/actions/runs/53275745220) | ok |
| cap-tools | dependabot-quality-docs | `pull_request` | [2027-01-01 05:29](https://github.com/jan-ru/cap-tools/actions/runs/53094674000) success | [2027-01-01 05:29](https://github.com/jan-ru/cap-tools/actions/runs/53094674000) | ok |
| cap-tools | dependabot npm / | `0 5 1,15 * *` | [2027-01-01 05:27](https://github.com/jan-ru/cap-tools/actions/runs/53094478211) success | [2027-01-01 05:27](https://github.com/jan-ru/cap-tools/actions/runs/53094478211) | ok |
| cap-tools | dependabot pip /duck_ui5 | `0 5 1,15 * *` | [2027-01-01 05:14](https://github.com/jan-ru/cap-tools/actions/runs/53093099516) success | [2027-01-01 05:14](https://github.com/jan-ru/cap-tools/actions/runs/53093099516) | ok |
| cap-tools | dependabot github-actions / | `0 5 1,15 * *` | [2027-01-01 05:26](https://github.com/jan-ru/cap-tools/actions/runs/53094372381) success | [2027-01-01 05:26](https://github.com/jan-ru/cap-tools/actions/runs/53094372381) | ok |
| finance-tools | backup-freshness | `0 18 * * *` daily at 18:00 UTC | [2027-01-01 18:10](https://github.com/jan-ru/finance-tools/actions/runs/53178439673) failure | never | ❌ failing |
| finance-tools | docker-build | `0 8 * * 6` weekly on Saturday at 08:00 UTC | [2027-01-02 08:06](https://github.com/jan-ru/finance-tools/actions/runs/53270064201) success | [2027-01-02 08:06](https://github.com/jan-ru/finance-tools/actions/runs/53270064201) | ok |
| finance-tools | import-guard | `30 6 * * 6` weekly on Saturday at 06:30 UTC | [2027-01-02 06:38](https://github.com/jan-ru/finance-tools/actions/runs/53261216095) success | [2027-01-02 06:38](https://github.com/jan-ru/finance-tools/actions/runs/53261216095) | ok |
| finance-tools | publish-docs | `0 7 * * 6` weekly on Saturday at 07:00 UTC | [2027-01-02 07:02](https://github.com/jan-ru/finance-tools/actions/runs/53263649063) success | [2027-01-02 07:02](https://github.com/jan-ru/finance-tools/actions/runs/53263649063) | ok |
| finance-tools | quality-checks | `0 6 * * 6` weekly on Saturday at 06:00 UTC | [2027-01-02 06:17](https://github.com/jan-ru/finance-tools/actions/runs/53259061570) success | [2027-01-02 06:17](https://github.com/jan-ru/finance-tools/actions/runs/53259061570) | ok |
| finance-tools | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:18](https://github.com/jan-ru/finance-tools/actions/runs/53253233358) success | [2027-01-02 05:18](https://github.com/jan-ru/finance-tools/actions/runs/53253233358) | ok |
| finance-tools | dependabot uv / | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2027-01-01 05:14](https://github.com/jan-ru/finance-tools/actions/runs/53093107737) success | [2027-01-01 05:14](https://github.com/jan-ru/finance-tools/actions/runs/53093107737) | ok |
| finance-tools | dependabot npm / | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2027-01-01 05:18](https://github.com/jan-ru/finance-tools/actions/runs/53093530224) success | [2027-01-01 05:18](https://github.com/jan-ru/finance-tools/actions/runs/53093530224) | ok |
| finance-tools | dependabot docker /B2T/engine +8 | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2027-01-01 05:19](https://github.com/jan-ru/finance-tools/actions/runs/53093646771) success | [2027-01-01 05:19](https://github.com/jan-ru/finance-tools/actions/runs/53093646771) | ok |
| finance-tools | dependabot github-actions / | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2027-01-01 05:22](https://github.com/jan-ru/finance-tools/actions/runs/53093970982) success | [2027-01-01 05:22](https://github.com/jan-ru/finance-tools/actions/runs/53093970982) | ok |
| my-svelte-app | check-data | `0 6 1 * *` monthly on day 1 at 06:00 UTC | [2027-01-01 06:12](https://github.com/jan-ru/my-svelte-app/actions/runs/53099005221) success | [2027-01-01 06:12](https://github.com/jan-ru/my-svelte-app/actions/runs/53099005221) | ok |
| my-svelte-app | check-sheetjs | `30 6 1 * *` monthly on day 1 at 06:30 UTC | [2027-01-01 06:40](https://github.com/jan-ru/my-svelte-app/actions/runs/53101924511) success | [2027-01-01 06:40](https://github.com/jan-ru/my-svelte-app/actions/runs/53101924511) | ok |
| my-svelte-app | check-sources | `0 6 * * 1` weekly on Monday at 06:00 UTC | [2026-12-28 06:10](https://github.com/jan-ru/my-svelte-app/actions/runs/52237265976) success | [2026-12-28 06:10](https://github.com/jan-ru/my-svelte-app/actions/runs/52237265976) | ok |
| my-svelte-app | probe | `0 7 * * *` daily at 07:00 UTC | [2027-01-02 07:06](https://github.com/jan-ru/my-svelte-app/actions/runs/53264105764) success | [2027-01-02 07:06](https://github.com/jan-ru/my-svelte-app/actions/runs/53264105764) | ok |
| my-svelte-app | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:23](https://github.com/jan-ru/my-svelte-app/actions/runs/53253766677) success | [2027-01-02 05:23](https://github.com/jan-ru/my-svelte-app/actions/runs/53253766677) | ok |
| my-svelte-app | dependabot npm / | `0 5 1,15 * *` | [2026-12-27 09:36](https://github.com/jan-ru/my-svelte-app/actions/runs/52089099952) success | [2026-12-27 09:36](https://github.com/jan-ru/my-svelte-app/actions/runs/52089099952) | ok |
| my-svelte-app | dependabot github-actions / | `0 5 1,15 * *` | [2027-01-01 05:23](https://github.com/jan-ru/my-svelte-app/actions/runs/53094044356) success | [2027-01-01 05:23](https://github.com/jan-ru/my-svelte-app/actions/runs/53094044356) | ok |
| businessglossary | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:20](https://github.com/jan-ru/businessglossary/actions/runs/53253445568) success | [2027-01-02 05:20](https://github.com/jan-ru/businessglossary/actions/runs/53253445568) | ok |
| businessglossary | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-28 14:33](https://github.com/jan-ru/businessglossary/actions/runs/52316217396) success | [2026-12-28 14:33](https://github.com/jan-ru/businessglossary/actions/runs/52316217396) | ok |
| businessglossary | dependabot uv / | `weekly` weekly on Monday | [2026-12-28 14:35](https://github.com/jan-ru/businessglossary/actions/runs/52316642408) success | [2026-12-28 14:35](https://github.com/jan-ru/businessglossary/actions/runs/52316642408) | ok |
| businessglossary | dependabot npm /ui | `weekly` weekly on Monday | [2026-12-25 19:07](https://github.com/jan-ru/businessglossary/actions/runs/51833993142) success | [2026-12-25 19:07](https://github.com/jan-ru/businessglossary/actions/runs/51833993142) | ok |
| design-tokens | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:20](https://github.com/jan-ru/design-tokens/actions/runs/53253428859) success | [2027-01-02 05:20](https://github.com/jan-ru/design-tokens/actions/runs/53253428859) | ok |
| design-tokens | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-28 08:45](https://github.com/jan-ru/design-tokens/actions/runs/52259470804) success | [2026-12-28 08:45](https://github.com/jan-ru/design-tokens/actions/runs/52259470804) | ok |
| design-tokens | dependabot uv / | `weekly` weekly on Monday | [2026-12-28 08:45](https://github.com/jan-ru/design-tokens/actions/runs/52259470812) success | [2026-12-28 08:45](https://github.com/jan-ru/design-tokens/actions/runs/52259470812) | ok |
| control-tower | collect | `30 6 * * *` daily at 06:30 UTC | [2027-01-02 06:40](https://github.com/jan-ru/control-tower/actions/runs/53261429730) failure | [2026-12-31 06:43](https://github.com/jan-ru/control-tower/actions/runs/52917936328) | ❌ failing |
| control-tower | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:18](https://github.com/jan-ru/control-tower/actions/runs/53253265664) success | [2027-01-02 05:18](https://github.com/jan-ru/control-tower/actions/runs/53253265664) | ok |
| control-tower | dependabot npm /report-app | `weekly` weekly on Monday | [2026-12-31 12:56](https://github.com/jan-ru/control-tower/actions/runs/52968519102) success | [2026-12-31 12:56](https://github.com/jan-ru/control-tower/actions/runs/52968519102) | ok |
| .github | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:20](https://github.com/jan-ru/.github/actions/runs/53253417510) success | [2027-01-02 05:20](https://github.com/jan-ru/.github/actions/runs/53253417510) | ok |
| .github | dependabot github-actions / | `weekly` weekly | [2026-12-27 21:51](https://github.com/jan-ru/.github/actions/runs/52176876162) success | [2026-12-27 21:51](https://github.com/jan-ru/.github/actions/runs/52176876162) | ok |
| .github | dependabot pip /tests | `weekly` weekly | [2026-12-27 21:51](https://github.com/jan-ru/.github/actions/runs/52176876178) success | [2026-12-27 21:51](https://github.com/jan-ru/.github/actions/runs/52176876178) | ok |
| a-bos-effect | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:18](https://github.com/jan-ru/a-bos-effect/actions/runs/53253279571) success | [2027-01-02 05:18](https://github.com/jan-ru/a-bos-effect/actions/runs/53253279571) | ok |
| a-bos-effect | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-28 08:55](https://github.com/jan-ru/a-bos-effect/actions/runs/52260977334) success | [2026-12-28 08:55](https://github.com/jan-ru/a-bos-effect/actions/runs/52260977334) | ok |
| infra | report | `17 5 * * *` daily at 05:17 UTC | [2027-01-02 05:21](https://github.com/jan-ru/infra/actions/runs/53253599936) success | [2027-01-02 05:21](https://github.com/jan-ru/infra/actions/runs/53253599936) | ok |
| infra | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-28 15:45](https://github.com/jan-ru/infra/actions/runs/52329260781) success | [2026-12-28 15:45](https://github.com/jan-ru/infra/actions/runs/52329260781) | ok |

<sub>Checked 2027-01-02 09:49 UTC. Scheduled GitHub Actions workflows, the workflows watched in sources.toml (latest run that failed, timed out or succeeded; never late) and Dependabot entries (their full update runs) of each repository in sources.toml; late is no scheduled run for twice the longest gap its schedule allows.</sub>

## Performance

| Repository | Releases | Lead time, median | Fix releases | Over | Lighthouse |
|---|---|---|---|---|---|
| businessglossary | 14 | 9.0 h <sub>84 commits</sub> | 11 of 14 settled <sub>79 %</sub> | since 2026-12-06 | _not measured_ |
| cap-tools | 8 | 3.8 days <sub>114 commits</sub> | 2 of 8 settled <sub>25 %</sub> | since 2026-11-22 | _not measured_ |
| design-tokens | 3 | 43.2 h <sub>9 commits</sub> | 1 of 3 settled <sub>33 %</sub> | since 2026-12-17 | _not measured_ |
| finance-tools · education | 5 | 5.0 days <sub>96 commits</sub> | 0 of 5 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| finance-tools · finance | 6 | 4.3 days <sub>180 commits</sub> | 0 of 6 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| infra | 13 | 0.3 h <sub>39 commits</sub> | 11 of 12 settled <sub>92 %</sub> | since 2026-12-18 | _not measured_ |
| my-svelte-app | 12 | 15.8 h <sub>106 commits</sub> | 4 of 11 settled <sub>36 %</sub> | since 2026-11-23 | 0.90 |

<sub>DORA's keys with release in place of deployment, from each artifact's releases since its first with a metrics.json (docs/adr/0010-delivery-performance.md). Lead time: from a commit's committer date to its release, the median over the window's commits. A fix release is the artifact's next release within 2 days; a release is settled once it is older than that or has a next one. Time to restore is left out: nothing records an incident. Shown, never rated against DORA's bands.</sub>

## Security

<sub>Two kinds of figure. Exposure: what is known to be wrong now, the advisories against each latest release and the secrets found in its files (docs/adr/0008-current-advisories.md, docs/adr/0011-secret-scanning.md). Practices: OpenSSF Scorecard's checks of the safeguards that make a bad change or a tampered release harder (docs/adr/0005-openssf-scorecard.md); a high score is not the absence of exposure.</sub>

### Exposure

| Repository | Advisories | Secrets found |
|---|---|---|
| **.github** | _not measured_ | 0 |
| **a-bos-effect** | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | 0 |
| **businessglossary** | ✅ 0 critical, 0 high <sub>osv · v0.1.13</sub> | 0 |
| **cap-tools** | 🟠 0 critical, 1 high · 🔧 development tools: _not measured_ <sub>osv · 2026.12.30</sub> | 0 |
| **control-tower** | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | 0 |
| **design-tokens** | ✅ 0 critical, 0 high <sub>osv · v0.2.0</sub> | 0 |
| **finance-tools · education** | ✅ 0 critical, 0 high, 1 not affected <sub>osv · edu-2026.12.29</sub> | 0 |
| **finance-tools · finance** | ✅ 0 critical, 0 high, 5 not affected <sub>osv · 2026.12.27</sub> | 0 |
| **infra** | ✅ 0 critical, 0 high <sub>osv · 2027.01.05</sub> | 0 |
| **my-svelte-app** | ✅ 0 critical, 0 high <sub>osv · 2027.01.01</sub> | 0 |

<details><summary>businessglossary: advisories against v0.1.13: 1</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| unscored | [GHSA-rr9w-vmjp-9cg9](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) <sub>CVE-2026-137940</sub> | pillow 13.0.0 | 2026-12-22, 11 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>cap-tools: advisories against 2026.12.30: 3</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| high 7.5 | [GHSA-2xrw-5p2q-h55j](https://osv.dev/vulnerability/GHSA-2xrw-5p2q-h55j) <sub>CVE-2026-162278</sub> | js-yaml 4.3.2 | 2026-12-30, 2 days ago |
| medium 5.4 | [GHSA-c859-jr93-m5j4](https://osv.dev/vulnerability/GHSA-c859-jr93-m5j4) <sub>CVE-2026-140006</sub> | minimatch 10.2.6 | 2026-12-01, 31 days ago |
| unscored | [GHSA-g3hv-75wg-m249](https://osv.dev/vulnerability/GHSA-g3hv-75wg-m249) <sub>CVE-2026-118764</sub> | minimatch 10.2.6 | 2026-10-30, 63 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>finance-tools · education: advisories against edu-2026.12.29: 1</summary>

| Severity | Advisory | Package | Published | Not affected |
|---|---|---|---|---|
| unscored | [GHSA-rr9w-vmjp-9cg9](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) <sub>CVE-2026-137940</sub> | pillow 13.0.0 | 2026-12-22, 11 days ago | code_not_reachable: pillow 13.0.0 ImageMath integer divide/modulo of INT32_MIN by -1 crashes (GHSA-rr9w-vmjp-9cg9); fixed upstream in Pillow PR #10641, not yet released. No code here, ours or any installed dependency (fpdf2, python-pptx, pdfplumber, great-docs, reportlab), uses ImageMath. (jan-ru/finance-tools#2285) |

<sub>An advisory counts once per affected package version. Not affected: the repository's own analysis, from the VEX in its SBOM; counted apart and not flagged (docs/adr/0013-recorded-not-affected-analyses.md). (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>finance-tools · finance: advisories against 2026.12.27: 7</summary>

| Severity | Advisory | Package | Published | Not affected |
|---|---|---|---|---|
| high 8.8 | [GHSA-27vj-qcqg-25rc](https://osv.dev/vulnerability/GHSA-27vj-qcqg-25rc) <sub>CVE-2026-104851, PYSEC-2026-4217</sub> | fsspec 2026.2.0 | 2026-10-05, 88 days ago | code_not_reachable: fsspec 2026.2.0 ReferenceFileSystem jinja RCE, fixed in 2026.6.0; nautilus-trader 1.231.0 (latest stable) pins fsspec==2026.2.0, and no code here opens a reference:// filesystem. (jan-ru/finance-tools#1470) |
| high 8.1 | [GHSA-2756-j7rr-9464](https://osv.dev/vulnerability/GHSA-2756-j7rr-9464) <sub>CVE-2026-59972</sub> | unzipper 0.10.14 | 2026-12-07, 25 days ago | code_not_reachable: unzipper 0.10.14 arrives through exceljs 4.4.0 (latest), whose streaming reader calls only Parse(), never the vulnerable Extract(); no code here imports unzipper or uses that reader, and the browser apps run exceljs's own build, which holds no unzipper. (jan-ru/finance-tools#2178) |
| high 7.5 | [GHSA-w5hq-g745-h8pq](https://osv.dev/vulnerability/GHSA-w5hq-g745-h8pq) <sub>CVE-2026-41907, CVE-2026-41988</sub> | uuid 8.3.2 | 2026-04-22, 254 days ago | code_not_reachable: uuid 8.3.2 arrives through exceljs 4.4.0 (latest), which calls only v4() without a buffer; the bug is in v3, v5 and v6 with one. The browser apps run the copy bundled in exceljs's own build, so an override would change the SBOM, not the code. (jan-ru/finance-tools#2101) |
| medium 6.1 | [GHSA-qm7q-q8h9-jg8q](https://osv.dev/vulnerability/GHSA-qm7q-q8h9-jg8q) <sub>CVE-2026-140391</sub> | dompurify 3.4.17 | 2026-12-03, 29 days ago | |
| unscored | [GHSA-hrxw-jjj6-2g2j](https://osv.dev/vulnerability/GHSA-hrxw-jjj6-2g2j) <sub>CVE-2026-144292</sub> | dompurify 3.4.17 | 2026-12-03, 29 days ago | |
| unscored | [GHSA-rr9w-vmjp-9cg9](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) <sub>CVE-2026-137940</sub> | pillow 13.0.0 | 2026-12-22, 11 days ago | code_not_reachable: pillow 13.0.0 ImageMath integer divide/modulo of INT32_MIN by -1 crashes (GHSA-rr9w-vmjp-9cg9); fixed upstream in Pillow PR #10641, not yet released. No code here, ours or any installed dependency (fpdf2, python-pptx, pdfplumber, great-docs, reportlab), uses ImageMath. (jan-ru/finance-tools#2285) |
| unscored | [GHSA-w8v5-vhqr-4h9v](https://osv.dev/vulnerability/GHSA-w8v5-vhqr-4h9v) <sub>CVE-2025-69872, PYSEC-2026-2447</sub> | diskcache 5.6.3 | 2026-02-11, 324 days ago | requires_configuration: diskcache 5.6.3 pickle cache (CVE-2025-69872), no fixed release; openbb-ecb requires it. The pickle cache is opened only when openbb-ecb's cache is enabled, and connectors/ecb forces OPENBB_ECB_NO_CACHE=1, so it is never opened (pinned by TestDiskCacheIsOff); accepted in #1397. (jan-ru/finance-tools#2102) |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. Not affected: the repository's own analysis, from the VEX in its SBOM; counted apart and not flagged (docs/adr/0013-recorded-not-affected-analyses.md). (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>my-svelte-app: advisories against 2027.01.01: 5</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| medium 6.2 | [GHSA-rfgr-cjwv-66j6](https://osv.dev/vulnerability/GHSA-rfgr-cjwv-66j6) <sub>CVE-2026-137201</sub> | semver 7.8.5 | 2026-12-15, 17 days ago |
| medium 5.4 | [GHSA-c859-jr93-m5j4](https://osv.dev/vulnerability/GHSA-c859-jr93-m5j4) <sub>CVE-2026-140006</sub> | minimatch 10.2.6 | 2026-12-01, 31 days ago |
| low 3.7 | [GHSA-w4g8-mp59-hhc3](https://osv.dev/vulnerability/GHSA-w4g8-mp59-hhc3) <sub>CVE-2026-162268</sub> | glob 14.0.9 | 2026-12-31, 2 days ago |
| unscored | [GHSA-g3hv-75wg-m249](https://osv.dev/vulnerability/GHSA-g3hv-75wg-m249) <sub>CVE-2026-118764</sub> | minimatch 10.2.6 | 2026-10-30, 63 days ago |
| unscored | [GHSA-ph72-6qx5-m2gq](https://osv.dev/vulnerability/GHSA-ph72-6qx5-m2gq) <sub>CVE-2026-162270</sub> | glob 14.0.9 | 2026-12-30, 2 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 2 of 2 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<sub>my-svelte-app: not counted, outside the range GitHub states although OSV lists them: GHSA-4r6h-8v6p-xvw6 (xlsx 0.20.3, affected &lt; 0.19.3); GHSA-5pgg-2g8v-p4x9 (xlsx 0.20.3, affected &lt; 0.20.2) (docs/adr/0014-github-stated-range.md)</sub>

### Practices: OpenSSF Scorecard

| Check | businessglossary | cap-tools | design-tokens | finance-tools · education | finance-tools · finance | infra | my-svelte-app |
|---|---|---|---|---|---|---|---|
| Binary-Artifacts | 10 | 9 | 10 | 8 | 8 | 10 | 10 |
| Branch-Protection | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| CI-Tests | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| CII-Best-Practices <sub>not actionable</sub> | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Code-Review <sub>not actionable</sub> | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Contributors <sub>not actionable</sub> | 3 | 6 | 3 | 6 | 6 | 3 | 3 |
| Dangerous-Workflow | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| Dependency-Update-Tool | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| Fuzzing | 0 | 10 | 0 | 10 | 10 | 0 | 0 |
| License | 10 | 0 | 10 | 10 | 10 | 0 | 10 |
| Maintained | 10 | 10 | 0 | 10 | 10 | 0 | 10 |
| Packaging | — | — | — | 10 | 10 | — | — |
| Pinned-Dependencies | 6 | 2 | 7 | 4 | 4 | 5 | 5 |
| SAST | 0 | 0 | 0 | 0 | 0 | 0 | 9 |
| Security-Policy | 10 | 4 | 10 | 10 | 10 | 10 | 10 |
| Signed-Releases | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Token-Permissions | 10 | 10 | 10 | 0 | 0 | 10 | 10 |
| Vulnerabilities | 9 | 0 | 10 | 0 | 0 | 10 | 3 |
| _Overall_ | _6.3_ <sub>v5.7.0</sub> | _5.4_ <sub>v5.7.0</sub> | _5.7_ <sub>v5.7.0</sub> | _5.5_ <sub>v5.7.0</sub> | _5.5_ <sub>v5.7.0</sub> | _5.4_ <sub>v5.7.0</sub> | _6.3_ <sub>v5.7.0</sub> |

<sub>Scores 0 to 10 per check; — is a check Scorecard could not decide there. Compare check by check: the overall scores can be computed over different checks, so they are not a ranking. Not actionable: the check rewards a second person's review, which a repository with one maintainer cannot have.</sub>

## .github

`refs/heads/main` at `13f33b1`, measured 2027-01-01 11:15 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | ✅ 87 passed, 0 failed |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | _not measured_ |
| Secrets found | 0 |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 3 of 3 passed</summary>

- ✅ tests
- ✅ actionlint
- ✅ features

</details>

## a-bos-effect

`refs/heads/main` at `10dd4c3`, measured 2027-01-01 11:16 UTC

| | |
|---|---|
| Coverage | 96.1 % |
| Tests | ✅ 331 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 0 medium · 0 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 5 of 5 passed</summary>

- ✅ typecheck
- ✅ lint
- ✅ deps
- ✅ tests
- ✅ build

</details>

## businessglossary

`refs/tags/v0.1.13` at `3298c4c`, measured 2026-12-27 21:02 UTC

| | |
|---|---|
| Coverage | 98.0 % |
| Tests | ✅ 156 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 1 unscored <sub>osv, release v0.1.13, 9 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 6.3 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 5 of 5 passed</summary>

- ✅ ruff check
- ✅ ruff format
- ✅ ty
- ✅ pytest
- ✅ deptry

</details>

## cap-tools

`refs/tags/2026.12.30` at `e6bd0ba`, measured 2026-12-30 12:19 UTC

| | |
|---|---|
| Coverage | 45.1 % |
| Tests | ✅ 1,987 passed, 0 failed, 73 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 1 high · 1 medium · 0 low · 1 unscored <sub>osv, release 2026.12.30, 307 components</sub><br>🔧 development tools: _not measured_ |
| Advisories at measurement | 0 critical · 26 high · 21 medium · 5 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | 5.4 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 20 of 20 passed</summary>

- ✅ maintainability
- ✅ lint
- ✅ build
- ✅ archi-bpmn-build
- ✅ cap-aas-build
- ✅ cap-oclif-build
- ✅ cap-aas-tests
- ✅ cap-cds-fiori-data
- ✅ quality-docs
- ✅ confluence-structure-tests
- ✅ analytics-core-tests
- ✅ cap-cds-fiori-tests
- ✅ cap9-balance-sheet-tests
- ✅ cap-oclif-tests
- ✅ archi-bpmn-tests
- ✅ analytics-dashboard-wc-tests
- ✅ repository-checks-tests
- ✅ shared-coverage
- ✅ duck-ui5-tests
- ✅ wdi5-cap-cds-fiori

</details>

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| shared/duckdb | 0.0 % | ✅ 0 passed, 0 failed |  |
| shared/logger | 0.0 % | ✅ 0 passed, 0 failed |  |
| shared/middleware | 0.0 % | ✅ 0 passed, 0 failed |  |
| shared/analytics-core | 56.9 % | ✅ 54 passed, 0 failed |  |
| cap_aas | 85.6 % | ✅ 938 passed, 0 failed, 27 skipped | maintainability_weighted_mi 14.3 |
| cap_cds_fiori | 36.6 % | ✅ 277 passed, 0 failed, 46 skipped | maintainability_weighted_mi 22.7 |
| cap_oclif_keycloack | 67.1 % | ✅ 502 passed, 0 failed | maintainability_weighted_mi 16 |
| cap9ui5_3apps/my-analytics-cap/cap | 12.1 % | ✅ 16 passed, 0 failed |  |
| confluence_structure | 51.3 % | ✅ 80 passed, 0 failed | maintainability_weighted_mi 18.1 |
| duck_ui5 | 20.3 % | ✅ 104 passed, 0 failed | maintainability_weighted_mi 29.7 |
| analytics-dashboard | 0.0 % | ✅ 3 passed, 0 failed | maintainability_weighted_mi 48.5 |
| analytics-dashboard-wc | 37.7 % | ✅ 8 passed, 0 failed |  |
| archi_bpmn | 100.0 % | ✅ 5 passed, 0 failed | maintainability_weighted_mi 39.7 |

<sub>Repository-specific, shown and never compared: maintainability_weighted_mi 18, maintainability_rating D (difficult to maintain), complexity_offenders 14</sub>

## control-tower

`refs/heads/main` at `cd771c8`, measured 2027-01-02 08:56 UTC

| | |
|---|---|
| Coverage | 96.5 % |
| Tests | ✅ 1,331 passed, 0 failed |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 4 of 4 passed</summary>

- ✅ schema examples
- ✅ tests
- ✅ github-config
- ✅ report-app

</details>

| Package | Coverage | Tests | Advisories | Extra |
|---|---|---|---|---|
| scripts | 96.4 % | ✅ 899 passed, 0 failed | _not measured_ |  |
| github-config | 93.9 % | ✅ 152 passed, 0 failed | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> |  |
| report-app | 99.0 % | ✅ 280 passed, 0 failed | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> |  |

## design-tokens

`refs/tags/v0.2.0` at `77b8c34`, measured 2026-12-27 14:58 UTC

| | |
|---|---|
| Coverage | 100.0 % |
| Tests | ✅ 105 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored <sub>osv, release v0.2.0, 0 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.7 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 5 of 5 passed</summary>

- ✅ ruff check
- ✅ ruff format
- ✅ ty
- ✅ pytest
- ✅ deptry

</details>

## finance-tools · education

`refs/tags/edu-2026.12.29` at `52abb31`, measured 2026-12-29 16:19 UTC

| | |
|---|---|
| Coverage | 96.6 % |
| Tests | ✅ 9,525 passed, 0 failed, 3 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored · 1 not affected <sub>osv, release edu-2026.12.29, 88 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.5 of 10 <sub>Scorecard v5.7.0, 18 checks decided</sub> |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| apps/connectors/brightspace | 97.0 % | ✅ 7,255 passed, 0 failed, 2 skipped |  |
| apps/connectors/edumundo | 94.9 % | ✅ 11 passed, 0 failed |  |
| apps/connectors/excel | 97.7 % | ✅ 14 passed, 0 failed |  |
| apps/connectors/kaggle | 100.0 % | ✅ 29 passed, 0 failed |  |
| apps/connectors/yfinance | 100.0 % | ✅ 54 passed, 0 failed |  |
| apps/hva-connectors | 98.4 % | ✅ 170 passed, 0 failed |  |
| apps/voortgang | 93.8 % | ✅ 133 passed, 0 failed |  |
| courses/698659_LSS | 69.9 % | ✅ 4 passed, 0 failed |  |
| shared/app_config | 99.2 % | ✅ 339 passed, 0 failed |  |
| shared/connectors_core | 92.1 % | ✅ 252 passed, 0 failed |  |
| shared/disclosure | 98.2 % | ✅ 95 passed, 0 failed |  |
| shared/duckdb_utils | 98.5 % | ✅ 46 passed, 0 failed |  |
| shared/errors | 99.1 % | ✅ 80 passed, 0 failed |  |
| shared/execution_core | 97.9 % | ✅ 26 passed, 0 failed |  |
| shared/financial_types | 94.4 % | ✅ 174 passed, 0 failed |  |
| shared/gleif | 97.1 % | ✅ 22 passed, 0 failed |  |
| shared/pipeline | 100.0 % | ✅ 8 passed, 0 failed |  |
| shared/result | 100.0 % | ✅ 39 passed, 0 failed |  |
| shared/rgs | 96.9 % | ✅ 60 passed, 0 failed |  |
| shared/sbr | 94.8 % | ✅ 177 passed, 0 failed, 1 skipped |  |
| shared/test_fixtures | 70.0 % | ✅ 31 passed, 0 failed |  |
| shared/work_order | 98.9 % | ✅ 274 passed, 0 failed |  |
| shared/xaf | 97.4 % | ✅ 75 passed, 0 failed |  |
| shared/yahoo_finance | 99.2 % | ✅ 157 passed, 0 failed |  |

<sub>Repository-specific, shown and never compared: packages_measured 24, packages_not_measured 0</sub>

## finance-tools · finance

`refs/tags/2026.12.27` at `b9cbd11`, measured 2026-12-27 20:29 UTC

| | |
|---|---|
| Coverage | 93.9 % |
| Tests | ✅ 19,337 passed, 0 failed, 30 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 1 medium · 0 low · 1 unscored · 5 not affected <sub>osv, release 2026.12.27, 327 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.5 of 10 <sub>Scorecard v5.7.0, 18 checks decided</sub> |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| B2T/engine | 88.7 % | ✅ 656 passed, 0 failed |  |
| B2T/ui | 49.9 % | ✅ 208 passed, 0 failed |  |
| a-bos | 99.5 % | ✅ 632 passed, 0 failed |  |
| apps/connectors/brightspace | 97.0 % | ✅ 7,255 passed, 0 failed, 2 skipped |  |
| apps/connectors/edumundo | 94.9 % | ✅ 11 passed, 0 failed |  |
| apps/connectors/excel | 97.7 % | ✅ 14 passed, 0 failed |  |
| apps/connectors/kaggle | 100.0 % | ✅ 29 passed, 0 failed |  |
| apps/connectors/yfinance | 100.0 % | ✅ 54 passed, 0 failed |  |
| apps/hva-connectors | 98.4 % | ✅ 170 passed, 0 failed |  |
| apps/voortgang | 93.8 % | ✅ 133 passed, 0 failed |  |
| caseware | 94.7 % | ✅ 2,296 passed, 0 failed, 15 skipped |  |
| clients/_support | 96.5 % | ✅ 26 passed, 0 failed |  |
| cockpit | 91.5 % | ✅ 250 passed, 0 failed |  |
| connectors/alphavantage | 96.9 % | ✅ 57 passed, 0 failed |  |
| connectors/ecb | 93.2 % | ✅ 35 passed, 0 failed |  |
| connectors/exactonline | 92.5 % | ✅ 85 passed, 0 failed |  |
| connectors/exactonline_core | 95.7 % | ✅ 19 passed, 0 failed |  |
| connectors/exactonline_read | 100.0 % | ✅ 17 passed, 0 failed, 4 skipped |  |
| connectors/marketaux | 100.0 % | ✅ 68 passed, 0 failed |  |
| connectors/nautilus_node | 97.6 % | ✅ 95 passed, 0 failed |  |
| connectors/polymarket | 84.6 % | ✅ 42 passed, 0 failed |  |
| courses/698659_LSS | 69.9 % | ✅ 4 passed, 0 failed |  |
| excel2budget/backend | 95.5 % | ✅ 307 passed, 0 failed |  |
| fintran | 96.7 % | ✅ 3,455 passed, 0 failed, 8 skipped |  |
| fpa_xaf | 81.4 % | ✅ 430 passed, 0 failed |  |
| overview | 97.5 % | ✅ 1,134 passed, 0 failed |  |
| shared/app_config | 99.2 % | ✅ 339 passed, 0 failed |  |
| shared/connectors_core | 92.1 % | ✅ 252 passed, 0 failed |  |
| shared/disclosure | 98.2 % | ✅ 95 passed, 0 failed |  |
| shared/duckdb_utils | 98.5 % | ✅ 46 passed, 0 failed |  |
| shared/errors | 99.1 % | ✅ 80 passed, 0 failed |  |
| shared/execution_core | 97.9 % | ✅ 26 passed, 0 failed |  |
| shared/financial_types | 94.4 % | ✅ 174 passed, 0 failed |  |
| shared/gleif | 97.1 % | ✅ 22 passed, 0 failed |  |
| shared/pipeline | 100.0 % | ✅ 8 passed, 0 failed |  |
| shared/result | 100.0 % | ✅ 39 passed, 0 failed |  |
| shared/rgs | 96.9 % | ✅ 60 passed, 0 failed |  |
| shared/sbr | 94.8 % | ✅ 177 passed, 0 failed, 1 skipped |  |
| shared/test_fixtures | 70.0 % | ✅ 31 passed, 0 failed |  |
| shared/work_order | 98.9 % | ✅ 274 passed, 0 failed |  |
| shared/xaf | 97.4 % | ✅ 75 passed, 0 failed |  |
| shared/yahoo_finance | 99.2 % | ✅ 157 passed, 0 failed |  |

<sub>Repository-specific, shown and never compared: packages_measured 42, packages_not_measured 0</sub>

## infra

`refs/tags/2027.01.05` at `08959e0`, measured 2027-01-02 09:02 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | _not measured_ |
| Type errors | 0 |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored <sub>osv, release 2027.01.05, 269 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.4 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 2 of 2 passed</summary>

- ✅ features
- ✅ typecheck

</details>

## my-svelte-app

`refs/tags/2027.01.01` at `c955947`, measured 2027-01-01 11:26 UTC

| | |
|---|---|
| Coverage | 99.4 % |
| Tests | ✅ 1,709 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 2 medium · 1 low · 2 unscored <sub>osv, release 2027.01.01, 567 components</sub> |
| Advisories at measurement | 0 critical · 0 high · 4 medium · 1 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | 6.3 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | performance 0.90 · accessibility 1.00 · best practices 0.96 · seo 1.00 |

<sub>Repository-specific, shown and never compared: production_probe_runs 3, production_uptime_pct 100, production_response_p50_ms 493, production_response_p95_ms 1736, production_incidents 0</sub>

## Trends

```mermaid
xychart-beta
    title "a-bos-effect: line coverage (%)"
    x-axis ["12-24", "12-27", "12-30", "01-01"]
    y-axis "coverage %" 94 --> 98
    line [96.1, 96.1, 96.1, 96.1]
```

```mermaid
xychart-beta
    title "businessglossary: line coverage (%)"
    x-axis ["12-07 14:30", "12-07 14:30", "12-07 14:30", "12-07 15:41", "12-15 16:42", "12-17 11:44", "12-17 12:22", "12-17 17:49", "12-18 05:26", "12-25 11:02", "12-25 19:30", "12-26 08:07", "12-27 18:52", "12-27 21:02"]
    y-axis "coverage %" 77 --> 100
    line [79.7, 79.7, 80.8, 95.2, 98, 98.1, 98.1, 98.1, 98.1, 98.1, 98.1, 98.1, 98, 98]
```

```mermaid
xychart-beta
    title "cap-tools: line coverage (%)"
    x-axis ["12-18 10:30", "12-26 17:36", "12-27 13:24", "12-27 15:44", "12-30 12:19"]
    y-axis "coverage %" 43 --> 47
    line [45, 45.1, 45.1, 45.1, 45.1]
```

```mermaid
xychart-beta
    title "control-tower: line coverage (%)"
    x-axis ["12-14 19:54", "12-15 21:35", "12-16 12:59", "12-17 19:37", "12-18 20:53", "12-19 10:48", "12-21 05:22", "12-21 19:46", "12-22 13:05", "12-23 07:12", "12-24 19:12", "12-25 20:02", "12-26 21:35", "12-27 14:17", "12-28 09:21", "12-29 20:46", "12-31 06:14", "12-31 19:11", "01-01 21:33", "01-02 08:56"]
    y-axis "coverage %" 93 --> 98
    line [95.4, 95.6, 95.5, 95.6, 95.9, 96.1, 96.2, 96, 96.1, 96.1, 96.2, 96.2, 96.2, 96.1, 96.1, 96.1, 96.4, 96.4, 96.5, 96.5]
```

```mermaid
xychart-beta
    title "design-tokens: line coverage (%)"
    x-axis ["12-17 11:56", "12-17 17:08", "12-27 14:58"]
    y-axis "coverage %" 69 --> 100
    line [71.8, 71.8, 100]
```

```mermaid
xychart-beta
    title "finance-tools · education: line coverage (%)"
    x-axis ["11-30", "12-06", "12-16", "12-29"]
    y-axis "coverage %" 94 --> 98
    line [96.3, 96.3, 96.4, 96.6]
```

```mermaid
xychart-beta
    title "finance-tools · finance: line coverage (%)"
    x-axis ["11-29", "12-06", "12-14", "12-25", "12-27"]
    y-axis "coverage %" 90 --> 95
    line [92.9, 92.9, 92.9, 93.8, 93.9]
```

```mermaid
xychart-beta
    title "my-svelte-app: line coverage (%)"
    x-axis ["11-20 21:25", "11-23 05:45", "11-23 13:17", "11-23 14:38", "11-26 14:43", "11-27 13:27", "11-29 20:29", "12-04 06:21", "12-05 05:02", "12-07 05:48", "12-08 08:03", "12-09 08:39", "12-18 14:38", "12-29 15:25", "01-01 11:26"]
    y-axis "coverage %" 97 --> 100
    line [99, 99.1, 99.1, 99.1, 99.3, 99.4, 99.4, 99.3, 99.4, 99.4, 99.4, 99.4, 99.4, 99.4, 99.4]
```
