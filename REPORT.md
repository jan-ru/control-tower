# System health

Generated 2026-12-25 06:45 UTC · 8 of 9 sources reporting · format [v1](https://github.com/jan-ru/control-tower/blob/main/schema/metrics.v1.schema.json)

Collected 2026-12-25 06:42:27 UTC in 45.0 s ([run](https://github.com/jan-ru/control-tower/actions/runs/51741503458))

<details><summary>Collection time per source</summary>

| Source | Metrics | Releases and advisories | Total |
|---|---|---|---|
| cap-tools | 1.0 s | 2.1 s | 3.1 s |
| finance-tools | 1.4 s | 41.4 s | 42.8 s |
| my-svelte-app | 1.2 s | 2.2 s | 3.4 s |
| businessglossary | 1.0 s | 1.8 s | 2.8 s |
| design-tokens | 0.9 s | 1.3 s | 2.2 s |
| control-tower | 1.0 s | 1.8 s | 2.8 s |
| .github | 0.5 s | 0.8 s | 1.4 s |
| a-bos-effect | 0.9 s | 0.8 s | 1.7 s |
| infra | 0.9 s | 2.0 s | 2.9 s |

</details>

## Needs attention

- 🟠 **finance-tools · finance**: 1 high advisory against 2026.12.14 published more than 14 days ago (osv)
- ⏳ **finance-tools · education**: last measured 8 days ago
- ⏳ **finance-tools · finance**: last measured 10 days ago
- ⚪ **.github**: listed in `sources.toml`, nothing published yet
- ❌ **cap-tools**: watched workflow dependabot-quality-docs failed on 2026-12-15 ([run](https://github.com/jan-ru/cap-tools/actions/runs/49469817168)), never succeeded
- ❌ **finance-tools**: scheduled job backup-freshness failed on 2026-12-24 ([run](https://github.com/jan-ru/finance-tools/actions/runs/51641257003)), never succeeded
- ❌ **finance-tools**: scheduled job quality-checks failed on 2026-12-19 ([run](https://github.com/jan-ru/finance-tools/actions/runs/50453381333)), last succeeded 2026-12-12

## Overview

| Repository | Measured | Gates | Coverage | Tests | Size | Open issues | Advisories | Scorecard | Lighthouse |
|---|---|---|---|---|---|---|---|---|---|
| **a-bos-effect** | [2026-12-24](https://github.com/jan-ru/a-bos-effect/actions/runs/51647395771) · `fd6db5e` | ✅ 5 of 5 passed | 96.1 % | ✅ 330 passed, 0 failed | 4,228 lines <sub>main · fd6db5e</sub> | 0 | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | _not measured_ | _not measured_ |
| **businessglossary** | [2026-12-18](https://github.com/jan-ru/businessglossary/actions/runs/50232147158) · `a3ac683` | ✅ 5 of 5 passed | 98.1 % | ✅ 150 passed, 0 failed | 1,477 lines <sub>main · d7d65c8</sub> | 0 | ✅ 0 critical, 0 high <sub>osv · v0.1.8</sub> | 6.5 <sub>v5.7.0</sub> | _not measured_ |
| **cap-tools** | [2026-12-18](https://github.com/jan-ru/cap-tools/actions/runs/50275873838) · `359f9f9` | ✅ 20 of 20 passed | 45.0 % | ✅ 1,983 passed, 0 failed, 73 skipped | 55,846 lines <sub>main · fb17c20</sub> | _not measured_ | ✅ 0 critical, 0 high <sub>osv · 2026.12.18</sub> | 5.4 <sub>v5.7.0</sub> | _not measured_ |
| **control-tower** | [2026-12-24](https://github.com/jan-ru/control-tower/actions/runs/51650440353) · `aaf511a` | ✅ 3 of 3 passed | 96.2 % | ✅ 778 passed, 0 failed | 8,615 lines <sub>main · aaf511a</sub> | 6 | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | _not measured_ | _not measured_ |
| **design-tokens** | [2026-12-17](https://github.com/jan-ru/design-tokens/actions/runs/50109649993) · `cd350a7` | ✅ 5 of 5 passed | 71.8 % | ✅ 94 passed, 0 failed | 313 lines <sub>main · 68ce312</sub> | 0 | ✅ 0 critical, 0 high <sub>osv · v0.1.1</sub> | 5.7 <sub>v5.7.0</sub> | _not measured_ |
| **finance-tools · education** | [2026-12-16](https://github.com/jan-ru/finance-tools/actions/runs/49783528045) · `dd086f5` | ✅ 1 of 1 passed | 96.4 % | ✅ 8,673 passed, 0 failed, 3 skipped | 45,387 lines <sub>main · 2490c02</sub> <sub>in its packages</sub> | _not measured_ | ✅ 0 critical, 0 high <sub>osv · edu-2026.12.16</sub> | 5.5 <sub>v5.7.0</sub> | _not measured_ |
| **finance-tools · finance** | [2026-12-14](https://github.com/jan-ru/finance-tools/actions/runs/49372471911) · `0f06a61` | ✅ 1 of 1 passed | 92.9 % | ✅ 17,469 passed, 0 failed, 28 skipped | 133,405 lines <sub>main · 2490c02</sub> <sub>in its packages</sub> | _not measured_ | 🟠 0 critical, 1 high, 6 not affected <sub>osv · 2026.12.14</sub> | 5.5 <sub>v5.7.0</sub> | _not measured_ |
| **infra** | [2026-12-18](https://github.com/jan-ru/infra/actions/runs/50252691786) · `0e4dea6` | ✅ 2 of 2 passed | _not measured_ | _not measured_ | 324 lines <sub>main · fac5440</sub> | _not measured_ | ✅ 0 critical, 0 high <sub>osv · 2026.12.18</sub> | 6.0 <sub>v5.7.0</sub> | _not measured_ |
| **my-svelte-app** | [2026-12-18](https://github.com/jan-ru/my-svelte-app/actions/runs/50316776342) · `bd6ed43` | ✅ 1 of 1 passed | 99.4 % | ✅ 1,697 passed, 0 failed | 18,111 lines <sub>main · 2fb82bc</sub> | 5 | ✅ 0 critical, 0 high <sub>osv · 2026.12.18</sub> | 6.8 <sub>v5.7.0</sub> | 0.91 |
| .github | _nothing published yet_ | | | | 0 lines <sub>main · 7524002</sub> | 2 | | | |
| **Total** | | | 64.5 % <sub>size-weighted, over 6 of 9</sub> | ✅ 5,032 passed, 0 failed, 73 skipped <sub>over 6 of 9</sub> | 291,274 lines <sub>over 9 of 9</sub> | 13 <sub>over 6 of 9</sub> | | 6.0 <sub>mean, not a ranking, over 6 of 9</sub> | |

<sub>Coverage of the whole repository or artifact; per-package figures are in its section. Scorecard: OpenSSF Scorecard's overall score, 0 to 10, compared check by check under Security. Lighthouse: performance score of the measured page, 0 to 1. Open issues: issues, not pull requests, open on the default branch's repository when the index was last built. Size: non-blank lines of code without tests, counted on the default branch at the commit shown, not at the release like the other columns (docs/adr/0035-size-is-lines-of-code-without-tests.md). Advisories marked osv are current: looked up in OSV for the latest release's SBOM on every collection. The other advisory counts are as measured, comparable only between files from the same scanner.</sub>

<sub>Total: each repository counted once. Coverage is each repository's coverage weighted by its Size (for an artifact standing in for its repository, the lines in its packages), not covered lines over all lines, which metrics.json does not carry yet (an average of percentages is not coverage, docs/adr/0004-artifact-and-packages.md). Tests, Size and Open issues are sums. Scorecard is a mean, not a ranking: each repository's score is computed over a different set of checks. A repository that does not measure a column is left out of that total, never counted as 0. finance-tools: no artifact's packages include the others', so its tests and coverage are left out. Coverage leaves out finance-tools, .github, infra. Tests leave out finance-tools, .github, infra. Open issues leaves out cap-tools, finance-tools, infra. Scorecard leaves out control-tower, .github, a-bos-effect.</sub>

## Non-conformances

| Repository | `untested` statements | Ratchet baselines | Known test failures |
|---|---|---|---|
| cap-tools | 2 | _not measured_ | _not measured_ |
| finance-tools | 2 | 446 <sub>in 22 files</sub> <sub>▼ -9 since 2026-12-23</sub> | 0 |
| my-svelte-app | 1 | _not measured_ | _not measured_ |
| businessglossary | 0 | _not measured_ | _not measured_ |
| design-tokens | 0 | _not measured_ | _not measured_ |
| control-tower | 0 | _not measured_ | _not measured_ |
| .github | 0 | _not measured_ | _not measured_ |
| a-bos-effect | 1 <sub>▲ +1 since 2026-12-25</sub> | _not measured_ | _not measured_ |
| infra | 0 | _not measured_ | _not measured_ |

Infrastructure not yet in code (control-tower): 19 entries. The list only shrinks.

<sub>Accepted non-conformances (System Control Policy §7), read from each repository's files at the head of its default branch. A count that went up since its last move needs a recorded reason, or it is a fault (weekly review, step 5); ▲ and ▼ show the last move and stay until the next. Ratchet baselines are the entries of the repository's `*_baseline.txt` files; known test failures are the lines of `docs/known-test-failures.tsv`. A repository without that file is _not measured_ for the count, never 0. Recorded "not affected" analyses are counted under Advisories.</sub>

## Production availability

| Repository | Last result | 2026-12: failed days | Last 30 days: days passed | Page checks up |
|---|---|---|---|---|
| my-svelte-app | 2026-12-24 07:08 UTC ok | 0 <sub>of at most 2</sub> | 16 of 16 | 100.0 % <sub>48 of 48</sub> |

<sub>The production probe's daily results (Service Level Policy, §5, Available), read from each repository's `probe-*` artifacts and kept here after GitHub drops them at 90 days. A day's result is its newest run: an incident is a page that ended down or slow after its retries. Page checks up counts each page of each day's result.</sub>
<sub>my-svelte-app: 16 of the last 30 days have a result; a day without a run is neither passed nor failed</sub>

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
    n0 -. "SECURITY.md generated by github-config" .-> n4
    n1 -- "action" --> n0
    n1 -- "action" --> n4
    n2 -- "action" --> n0
    n2 -- "action" --> n4
    n3 -- "action, reusable workflow" --> n0
    n3 -- "action" --> n4
    n4 -- "action, reusable workflow, collects metrics.json" --> n0
    n4 -- "collects metrics.json" --> n1
    n4 -- "collects metrics.json, sbom.cdx.json" --> n2
    n4 -- "collects metrics.json, sbom.cdx.json" --> n3
    n4 -- "collects metrics.json, sbom.cdx.json" --> n5
    n4 -- "collects metrics.json, sbom.cdx.json" --> n6
    n4 -- "collects metrics.json, sbom.cdx.json" --> n7
    n4 -- "collects metrics.json, sbom.cdx.json" --> n8
    n5 -- "action" --> n0
    n5 -- "action" --> n4
    n6 -- "action, reusable workflow" --> n0
    n6 -- "Python" --> n2
    n6 -- "action" --> n4
    n6 -- "Python" --> n5
    n7 -- "action, reusable workflow" --> n0
    n7 -- "action" --> n4
    n8 -- "action, reusable workflow" --> n0
    n8 -- "action" --> n4
    n8 -- "npm" --> n5
    n8 -. "follows its LOGGING.md" .-> n6
    subgraph deploy_targets["Deploy targets"]
        t0(["Cloudflare Pages"])
        t1(["Cloudflare Workers + D1"])
        t2(["Coolify"])
        t3(["Hetzner host"])
        t4(["Vercel"])
    end
    n1 == "the Worker and its D1 database" ==> t1
    n3 == "docs" ==> t0
    n6 == "docs" ==> t0
    n6 == "app images from GHCR" ==> t2
    n7 == "the shared host and Rivet" ==> t3
    n8 == "API docs" ==> t0
    n8 == "the app" ==> t4
```

<sub>An arrow points from a repository to what it depends on. Solid: stated in its files or read by the collector; dashed: declared in `dependencies.toml`, which no file states; thick: where a repository deploys, declared in `dependencies.toml` with the workflow that does it.</sub>

| From | To | How | Where |
|---|---|---|---|
| jan-ru/.github | jan-ru/control-tower | declared: SECURITY.md generated by github-config | `dependencies.toml` · [source](https://github.com/jan-ru/control-tower/blob/main/github-config/README.md) |
| jan-ru/a-bos-effect | jan-ru/.github | action | [`.github/workflows/metrics.yml`](https://github.com/jan-ru/a-bos-effect/blob/main/.github/workflows/metrics.yml) |
| jan-ru/a-bos-effect | jan-ru/control-tower | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/a-bos-effect/blob/main/.github/workflows/ci.yml) |
| jan-ru/businessglossary | jan-ru/.github | action | [`.github/workflows/main.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/main.yml) |
| jan-ru/businessglossary | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/businessglossary | jan-ru/control-tower | action | [`.github/workflows/main.yml`](https://github.com/jan-ru/businessglossary/blob/main/.github/workflows/main.yml) |
| jan-ru/cap-tools | jan-ru/.github | action | [`.github/workflows/code-quality.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/code-quality.yml) |
| jan-ru/cap-tools | jan-ru/.github | reusable workflow | [`.github/workflows/code-quality.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/code-quality.yml) |
| jan-ru/cap-tools | jan-ru/control-tower | action | [`.github/workflows/code-quality.yml`](https://github.com/jan-ru/cap-tools/blob/main/.github/workflows/code-quality.yml) |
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
| jan-ru/finance-tools | jan-ru/.github | action | [`.github/workflows/qa.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/qa.yml) |
| jan-ru/finance-tools | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/finance-tools | jan-ru/.github | reusable workflow | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/finance-tools | jan-ru/businessglossary | Python | [`pyproject.toml`](https://github.com/jan-ru/finance-tools/blob/main/pyproject.toml) |
| jan-ru/finance-tools | jan-ru/control-tower | action | [`.github/workflows/import-guard.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/import-guard.yml) |
| jan-ru/finance-tools | jan-ru/control-tower | action | [`.github/workflows/quality-checks.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/quality-checks.yml) |
| jan-ru/finance-tools | jan-ru/control-tower | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/finance-tools/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/finance-tools | jan-ru/design-tokens | Python | [`pyproject.toml`](https://github.com/jan-ru/finance-tools/blob/main/pyproject.toml) |
| jan-ru/infra | jan-ru/.github | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/ci.yml) |
| jan-ru/infra | jan-ru/.github | action | [`.github/workflows/release.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/release.yml) |
| jan-ru/infra | jan-ru/.github | reusable workflow | [`.github/workflows/release.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/release.yml) |
| jan-ru/infra | jan-ru/control-tower | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/ci.yml) |
| jan-ru/infra | jan-ru/control-tower | action | [`.github/workflows/release.yml`](https://github.com/jan-ru/infra/blob/main/.github/workflows/release.yml) |
| jan-ru/my-svelte-app | jan-ru/.github | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/ci.yml) |
| jan-ru/my-svelte-app | jan-ru/.github | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/my-svelte-app | jan-ru/.github | reusable workflow | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/my-svelte-app | jan-ru/control-tower | action | [`.github/workflows/ci.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/ci.yml) |
| jan-ru/my-svelte-app | jan-ru/control-tower | action | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/main/.github/workflows/release-assets.yml) |
| jan-ru/my-svelte-app | jan-ru/design-tokens | npm | [`package.json`](https://github.com/jan-ru/my-svelte-app/blob/main/package.json) |
| jan-ru/my-svelte-app | jan-ru/finance-tools | declared: follows its LOGGING.md | `dependencies.toml` · [source](https://github.com/jan-ru/my-svelte-app/blob/main/docs/logging.md) |

| Repository | Deploys to | What | Workflow |
|---|---|---|---|
| jan-ru/a-bos-effect | Cloudflare Workers + D1 | the Worker and its D1 database | [`.github/workflows/deploy.yml`](https://github.com/jan-ru/a-bos-effect/blob/HEAD/.github/workflows/deploy.yml) |
| jan-ru/cap-tools | Cloudflare Pages | docs | [`.github/workflows/publish-docs.yml`](https://github.com/jan-ru/cap-tools/blob/HEAD/.github/workflows/publish-docs.yml) |
| jan-ru/finance-tools | Cloudflare Pages | docs | [`.github/workflows/publish-docs.yml`](https://github.com/jan-ru/finance-tools/blob/HEAD/.github/workflows/publish-docs.yml) |
| jan-ru/finance-tools | Coolify | app images from GHCR | [`.github/workflows/publish-images.yml`](https://github.com/jan-ru/finance-tools/blob/HEAD/.github/workflows/publish-images.yml) |
| jan-ru/infra | Hetzner host | the shared host and Rivet | [`.github/workflows/deploy.yml`](https://github.com/jan-ru/infra/blob/HEAD/.github/workflows/deploy.yml) |
| jan-ru/my-svelte-app | Cloudflare Pages | API docs | [`.github/workflows/docs.yml`](https://github.com/jan-ru/my-svelte-app/blob/HEAD/.github/workflows/docs.yml) |
| jan-ru/my-svelte-app | Vercel | the app | [`.github/workflows/release-assets.yml`](https://github.com/jan-ru/my-svelte-app/blob/HEAD/.github/workflows/release-assets.yml) |

Third-party dependencies, their footprint and version drift: [DEPENDENCIES.md](DEPENDENCIES.md).

## Releases

| Repository | Release | Published | Age | Commits since | Last change |
|---|---|---|---|---|---|
| cap-tools | [2026.12.18](https://github.com/jan-ru/cap-tools/releases/tag/2026.12.18) | 2026-12-18 | 6 days | 5 <sub>whole repository</sub> | 2026-12-24 |
| finance-tools · education | [edu-2026.12.16](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.12.16) | 2026-12-16 | 8 days | 34 <sub>in its packages</sub> | 2026-12-24 |
| finance-tools · finance | [2026.12.14](https://github.com/jan-ru/finance-tools/releases/tag/2026.12.14) | 2026-12-14 | 10 days | 75 <sub>in its packages</sub> | 2026-12-24 |
| my-svelte-app | [2026.12.18](https://github.com/jan-ru/my-svelte-app/releases/tag/2026.12.18) | 2026-12-18 | 6 days | 5 <sub>whole repository</sub> | 2026-12-22 |
| businessglossary | [v0.1.8](https://github.com/jan-ru/businessglossary/releases/tag/v0.1.8) | 2026-12-18 | 7 days | 5 <sub>whole repository</sub> | 2026-12-24 |
| design-tokens | [v0.1.1](https://github.com/jan-ru/design-tokens/releases/tag/v0.1.1) | 2026-12-17 | 7 days | 4 <sub>whole repository</sub> | 2026-12-24 |
| control-tower | [2026.12.18](https://github.com/jan-ru/control-tower/releases/tag/2026.12.18) | 2026-12-18 | 6 days | 21 <sub>whole repository</sub> | 2026-12-24 |
| .github | _no release_ | | | | 2026-12-24 |
| a-bos-effect | _no release_ | | | | 2026-12-24 |
| infra | [2026.12.18](https://github.com/jan-ru/infra/releases/tag/2026.12.18) | 2026-12-18 | 6 days | 3 <sub>whole repository</sub> | 2026-12-22 |

## Scheduled jobs

| Repository | Workflow | Schedule | Last run | Last success | State |
|---|---|---|---|---|---|
| cap-tools | weekly-builds | `0 9 * * 6` weekly on Saturday at 09:00 UTC | [2026-12-19 09:02](https://github.com/jan-ru/cap-tools/actions/runs/50468443763) success | [2026-12-19 09:02](https://github.com/jan-ru/cap-tools/actions/runs/50468443763) | ok |
| cap-tools | dependabot-quality-docs | `pull_request` | [2026-12-15 05:17](https://github.com/jan-ru/cap-tools/actions/runs/49469817168) failure | never | ❌ failing |
| cap-tools | dependabot npm / | `0 5 1,15 * *` | [2026-12-15 05:13](https://github.com/jan-ru/cap-tools/actions/runs/49469211144) success | [2026-12-15 05:13](https://github.com/jan-ru/cap-tools/actions/runs/49469211144) | ok |
| cap-tools | dependabot pip /duck_ui5 | `0 5 1,15 * *` | [2026-12-15 05:08](https://github.com/jan-ru/cap-tools/actions/runs/49468606999) success | [2026-12-15 05:08](https://github.com/jan-ru/cap-tools/actions/runs/49468606999) | ok |
| cap-tools | dependabot github-actions / | `0 5 1,15 * *` | [2026-12-15 05:12](https://github.com/jan-ru/cap-tools/actions/runs/49469163528) success | [2026-12-15 05:12](https://github.com/jan-ru/cap-tools/actions/runs/49469163528) | ok |
| finance-tools | backup-freshness | `0 18 * * *` daily at 18:00 UTC | [2026-12-24 18:11](https://github.com/jan-ru/finance-tools/actions/runs/51641257003) failure | never | ❌ failing |
| finance-tools | docker-build | `0 8 * * 6` weekly on Saturday at 08:00 UTC | [2026-12-19 08:05](https://github.com/jan-ru/finance-tools/actions/runs/50463291614) success | [2026-12-19 08:05](https://github.com/jan-ru/finance-tools/actions/runs/50463291614) | ok |
| finance-tools | import-guard | `30 6 * * 6` weekly on Saturday at 06:30 UTC | [2026-12-19 06:35](https://github.com/jan-ru/finance-tools/actions/runs/50455184783) success | [2026-12-19 06:35](https://github.com/jan-ru/finance-tools/actions/runs/50455184783) | ok |
| finance-tools | publish-docs | `0 7 * * 6` weekly on Saturday at 07:00 UTC | [2026-12-19 07:02](https://github.com/jan-ru/finance-tools/actions/runs/50457546117) success | [2026-12-19 07:02](https://github.com/jan-ru/finance-tools/actions/runs/50457546117) | ok |
| finance-tools | quality-checks | `0 6 * * 6` weekly on Saturday at 06:00 UTC | [2026-12-19 06:16](https://github.com/jan-ru/finance-tools/actions/runs/50453381333) failure | [2026-12-12 06:22](https://github.com/jan-ru/finance-tools/actions/runs/48941229579) | ❌ failing |
| finance-tools | dependabot uv / | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2026-12-22 12:19](https://github.com/jan-ru/finance-tools/actions/runs/51055752914) success | [2026-12-22 12:19](https://github.com/jan-ru/finance-tools/actions/runs/51055752914) | ok |
| finance-tools | dependabot npm / | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2026-12-22 12:19](https://github.com/jan-ru/finance-tools/actions/runs/51055752896) success | [2026-12-22 12:19](https://github.com/jan-ru/finance-tools/actions/runs/51055752896) | ok |
| finance-tools | dependabot docker /B2T/engine +8 | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2026-12-22 12:19](https://github.com/jan-ru/finance-tools/actions/runs/51055753073) success | [2026-12-22 12:19](https://github.com/jan-ru/finance-tools/actions/runs/51055753073) | ok |
| finance-tools | dependabot github-actions / | `0 5 1 * *` monthly on day 1 at 05:00 UTC | [2026-12-16 13:51](https://github.com/jan-ru/finance-tools/actions/runs/49812339897) success | [2026-12-16 13:51](https://github.com/jan-ru/finance-tools/actions/runs/49812339897) | ok |
| my-svelte-app | check-data | `0 6 1 * *` monthly on day 1 at 06:00 UTC | [2026-12-01 06:18](https://github.com/jan-ru/my-svelte-app/actions/runs/46589443367) success | [2026-12-01 06:18](https://github.com/jan-ru/my-svelte-app/actions/runs/46589443367) | ok |
| my-svelte-app | check-sheetjs | `30 6 1 * *` monthly on day 1 at 06:30 UTC | never | never | ok |
| my-svelte-app | check-sources | `0 6 * * 1` weekly on Monday at 06:00 UTC | [2026-12-21 06:10](https://github.com/jan-ru/my-svelte-app/actions/runs/50740760475) success | [2026-12-21 06:10](https://github.com/jan-ru/my-svelte-app/actions/runs/50740760475) | ok |
| my-svelte-app | probe | `0 7 * * *` daily at 07:00 UTC | [2026-12-24 07:08](https://github.com/jan-ru/my-svelte-app/actions/runs/51532925282) success | [2026-12-24 07:08](https://github.com/jan-ru/my-svelte-app/actions/runs/51532925282) | ok |
| my-svelte-app | dependabot npm / | `0 5 1,15 * *` | [2026-12-15 05:08](https://github.com/jan-ru/my-svelte-app/actions/runs/49468605319) success | [2026-12-15 05:08](https://github.com/jan-ru/my-svelte-app/actions/runs/49468605319) | ok |
| my-svelte-app | dependabot github-actions / | `0 5 1,15 * *` | [2026-12-15 05:11](https://github.com/jan-ru/my-svelte-app/actions/runs/49468999078) success | [2026-12-15 05:11](https://github.com/jan-ru/my-svelte-app/actions/runs/49468999078) | ok |
| businessglossary | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-21 14:33](https://github.com/jan-ru/businessglossary/actions/runs/50823340218) success | [2026-12-21 14:33](https://github.com/jan-ru/businessglossary/actions/runs/50823340218) | ok |
| businessglossary | dependabot uv / | `weekly` weekly on Monday | [2026-12-21 14:35](https://github.com/jan-ru/businessglossary/actions/runs/50823847306) success | [2026-12-21 14:35](https://github.com/jan-ru/businessglossary/actions/runs/50823847306) | ok |
| design-tokens | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-21 08:45](https://github.com/jan-ru/design-tokens/actions/runs/50763066594) success | [2026-12-21 08:45](https://github.com/jan-ru/design-tokens/actions/runs/50763066594) | ok |
| design-tokens | dependabot uv / | `weekly` weekly on Monday | [2026-12-21 08:45](https://github.com/jan-ru/design-tokens/actions/runs/50763066753) success | [2026-12-21 08:45](https://github.com/jan-ru/design-tokens/actions/runs/50763066753) | ok |
| control-tower | collect | `30 6 * * *` daily at 06:30 UTC | [2026-12-24 06:41](https://github.com/jan-ru/control-tower/actions/runs/51528917331) success | [2026-12-24 06:41](https://github.com/jan-ru/control-tower/actions/runs/51528917331) | ok |
| .github | dependabot github-actions / | `weekly` weekly | [2026-12-20 21:51](https://github.com/jan-ru/.github/actions/runs/50684738869) success | [2026-12-20 21:51](https://github.com/jan-ru/.github/actions/runs/50684738869) | ok |
| .github | dependabot pip /tests | `weekly` weekly | [2026-12-20 21:51](https://github.com/jan-ru/.github/actions/runs/50684738864) success | [2026-12-20 21:51](https://github.com/jan-ru/.github/actions/runs/50684738864) | ok |
| a-bos-effect | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-21 08:55](https://github.com/jan-ru/a-bos-effect/actions/runs/50764650074) success | [2026-12-21 08:55](https://github.com/jan-ru/a-bos-effect/actions/runs/50764650074) | ok |
| infra | dependabot github-actions / | `weekly` weekly on Monday | [2026-12-21 15:45](https://github.com/jan-ru/infra/actions/runs/50837747290) success | [2026-12-21 15:45](https://github.com/jan-ru/infra/actions/runs/50837747290) | ok |

<sub>Checked 2026-12-25 06:43 UTC. Scheduled GitHub Actions workflows, the workflows watched in sources.toml (latest run that failed, timed out or succeeded; never late) and Dependabot entries (their full update runs) of each repository in sources.toml; late is no scheduled run for twice the longest gap its schedule allows.</sub>

## Performance

| Repository | Releases | Lead time, median | Fix releases | Over | Lighthouse |
|---|---|---|---|---|---|
| businessglossary | 9 | 9.1 h <sub>67 commits</sub> | 7 of 9 settled <sub>78 %</sub> | since 2026-12-06 | _not measured_ |
| cap-tools | 4 | 3.8 days <sub>96 commits</sub> | 0 of 4 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| design-tokens | 2 | 0.0 h <sub>2 commits</sub> | 1 of 2 settled <sub>50 %</sub> | since 2026-12-17 | _not measured_ |
| finance-tools · education | 4 | 3.0 days <sub>53 commits</sub> | 0 of 4 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| finance-tools · finance | 4 | 3.9 days <sub>88 commits</sub> | 0 of 4 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| infra | 1 | — <sub>needs two releases</sub> | 0 of 1 settled <sub>0 %</sub> | since 2026-12-18 | _not measured_ |
| my-svelte-app | 10 | 15.6 h <sub>93 commits</sub> | 4 of 10 settled <sub>40 %</sub> | since 2026-11-23 | 0.91 |

<sub>DORA's keys with release in place of deployment, from each artifact's releases since its first with a metrics.json (docs/adr/0010-delivery-performance.md). Lead time: from a commit's committer date to its release, the median over the window's commits. A fix release is the artifact's next release within 2 days; a release is settled once it is older than that or has a next one. Time to restore is left out: nothing records an incident. Shown, never rated against DORA's bands.</sub>

## Security

<sub>Two kinds of figure. Exposure: what is known to be wrong now, the advisories against each latest release and the secrets found in its files (docs/adr/0008-current-advisories.md, docs/adr/0011-secret-scanning.md). Practices: OpenSSF Scorecard's checks of the safeguards that make a bad change or a tampered release harder (docs/adr/0005-openssf-scorecard.md); a high score is not the absence of exposure.</sub>

### Exposure

| Repository | Advisories | Secrets found |
|---|---|---|
| **a-bos-effect** | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | 0 |
| **businessglossary** | ✅ 0 critical, 0 high <sub>osv · v0.1.8</sub> | 0 |
| **cap-tools** | ✅ 0 critical, 0 high <sub>osv · 2026.12.18</sub> | 0 |
| **control-tower** | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | 0 |
| **design-tokens** | ✅ 0 critical, 0 high <sub>osv · v0.1.1</sub> | 0 |
| **finance-tools · education** | ✅ 0 critical, 0 high <sub>osv · edu-2026.12.16</sub> | 0 |
| **finance-tools · finance** | 🟠 0 critical, 1 high, 6 not affected <sub>osv · 2026.12.14</sub> | 0 |
| **infra** | ✅ 0 critical, 0 high <sub>osv · 2026.12.18</sub> | 0 |
| **my-svelte-app** | ✅ 0 critical, 0 high <sub>osv · 2026.12.18</sub> | 0 |

<details><summary>businessglossary: advisories against v0.1.8: 1</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| unscored | [GHSA-rr9w-vmjp-9cg9](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) <sub>CVE-2026-137940</sub> | pillow 13.0.0 | 2026-12-22, 3 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>cap-tools: advisories against 2026.12.18: 2</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| medium 5.4 | [GHSA-c859-jr93-m5j4](https://osv.dev/vulnerability/GHSA-c859-jr93-m5j4) <sub>CVE-2026-140006</sub> | minimatch 10.2.6 | 2026-12-01, 23 days ago |
| unscored | [GHSA-g3hv-75wg-m249](https://osv.dev/vulnerability/GHSA-g3hv-75wg-m249) <sub>CVE-2026-118764</sub> | minimatch 10.2.6 | 2026-10-30, 55 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>finance-tools · education: advisories against edu-2026.12.16: 1</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| unscored | [GHSA-rr9w-vmjp-9cg9](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) <sub>CVE-2026-137940</sub> | pillow 13.0.0 | 2026-12-22, 3 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>finance-tools · finance: advisories against 2026.12.14: 13</summary>

| Severity | Advisory | Package | Published | Not affected |
|---|---|---|---|---|
| critical 9.8 | [GHSA-x24x-6cph-g679](https://osv.dev/vulnerability/GHSA-x24x-6cph-g679) <sub>CVE-2026-120506, PYSEC-2026-4406</sub> | orjson 3.11.9 | 2026-12-08, 16 days ago | protected_by_mitigating_control: orjson dumps() of nested arrays overruns its buffer, no fixed release (3.13.0 still affected); nicegui serializes only server-built data (engine market data in B2T/ui, local XAF files in fpa_xaf), so a visitor cannot shape the arrays. B2T/ui is due to go (#316). (jan-ru/finance-tools#2117) |
| high 8.8 | [GHSA-27vj-qcqg-25rc](https://osv.dev/vulnerability/GHSA-27vj-qcqg-25rc) <sub>CVE-2026-104851, PYSEC-2026-4217</sub> | fsspec 2026.2.0 | 2026-10-05, 80 days ago | code_not_reachable: fsspec 2026.2.0 ReferenceFileSystem jinja RCE, fixed in 2026.6.0; nautilus-trader 1.231.0 (latest stable) pins fsspec==2026.2.0, and no code here opens a reference:// filesystem. (jan-ru/finance-tools#1470) |
| high 8.2 | [GHSA-8w9h-qcf8-jg86](https://osv.dev/vulnerability/GHSA-8w9h-qcf8-jg86) <sub>CVE-2026-111182, PYSEC-2026-4403</sub> | orjson 3.11.9 | 2026-12-10, 14 days ago | protected_by_mitigating_control: orjson loads() key-hash collision, no fixed release (3.13.0 still affected); it arrives only through nicegui's JSON codec. No access decision here depends on JSON keys: B2T/ui has no login and fpa_xaf has none and listens on loopback by default (#1415). (jan-ru/finance-tools#2117) |
| high 8.1 | [GHSA-2756-j7rr-9464](https://osv.dev/vulnerability/GHSA-2756-j7rr-9464) <sub>CVE-2026-59972</sub> | unzipper 0.10.14 | 2026-12-07, 17 days ago | |
| high 7.5 | [GHSA-w5hq-g745-h8pq](https://osv.dev/vulnerability/GHSA-w5hq-g745-h8pq) <sub>CVE-2026-41907, CVE-2026-41988</sub> | uuid 8.3.2 | 2026-04-22, 246 days ago | code_not_reachable: uuid 8.3.2 arrives through exceljs 4.4.0 (latest), which calls only v4() without a buffer; the bug is in v3, v5 and v6 with one. The browser apps run the copy bundled in exceljs's own build, so an override would change the SBOM, not the code. (jan-ru/finance-tools#2101) |
| medium 6.8 | [GHSA-xx49-6mph-j9xm](https://osv.dev/vulnerability/GHSA-xx49-6mph-j9xm) <sub>CVE-2026-111189, PYSEC-2026-4405</sub> | orjson 3.11.9 | 2026-12-10, 14 days ago | code_not_reachable: orjson loads() of a released memoryview, no fixed release (3.13.0 still affected); nicegui, the only user, passes str or bytes to loads(), never a memoryview, and no code here imports orjson. (jan-ru/finance-tools#2117) |
| medium 6.1 | [GHSA-qm7q-q8h9-jg8q](https://osv.dev/vulnerability/GHSA-qm7q-q8h9-jg8q) <sub>CVE-2026-140391</sub> | dompurify 3.4.17 | 2026-12-03, 21 days ago | |
| medium 6.1 | [GHSA-v94f-35v7-v735](https://osv.dev/vulnerability/GHSA-v94f-35v7-v735) <sub>CVE-2026-144966</sub> | docutils 0.23 | 2026-12-04, 20 days ago | |
| medium 5.9 | [GHSA-c3cf-rq9c-2hg9](https://osv.dev/vulnerability/GHSA-c3cf-rq9c-2hg9) <sub>CVE-2026-144963</sub> | docutils 0.23 | 2026-12-04, 20 days ago | |
| unscored | [GHSA-hrxw-jjj6-2g2j](https://osv.dev/vulnerability/GHSA-hrxw-jjj6-2g2j) <sub>CVE-2026-144292</sub> | dompurify 3.4.17 | 2026-12-03, 21 days ago | |
| unscored | [GHSA-rr9w-vmjp-9cg9](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) <sub>CVE-2026-137940</sub> | pillow 13.0.0 | 2026-12-22, 3 days ago | |
| unscored | [GHSA-w8v5-vhqr-4h9v](https://osv.dev/vulnerability/GHSA-w8v5-vhqr-4h9v) <sub>CVE-2025-69872, PYSEC-2026-2447</sub> | diskcache 5.6.3 | 2026-02-11, 316 days ago | requires_configuration: diskcache 5.6.3 pickle cache (CVE-2025-69872), no fixed release; openbb-ecb requires it. The pickle cache is opened only when openbb-ecb's cache is enabled, and connectors/ecb forces OPENBB_ECB_NO_CACHE=1, so it is never opened (pinned by TestDiskCacheIsOff); accepted in #1397. (jan-ru/finance-tools#2102) |
| unscored | [GHSA-xmww-55xg-h3vc](https://osv.dev/vulnerability/GHSA-xmww-55xg-h3vc) <sub>CVE-2026-112307</sub> | sqlparse 0.6.0 | 2026-12-22, 2 days ago | |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 3 of 3 have only a CVSS v4 one. Not affected: the repository's own analysis, from the VEX in its SBOM; counted apart and not flagged (docs/adr/0013-recorded-not-affected-analyses.md). (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>infra: advisories against 2026.12.18: 1</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| low 3.7 | [GHSA-fchq-xxfc-3c5m](https://osv.dev/vulnerability/GHSA-fchq-xxfc-3c5m) <sub>CVE-2026-154431</sub> | hono 4.13.24 | 2026-12-22, 2 days ago |

<sub>An advisory counts once per affected package version. (docs/adr/0008-current-advisories.md)</sub>

</details>

<details><summary>my-svelte-app: advisories against 2026.12.18: 4</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| medium 6.2 | [GHSA-rfgr-cjwv-66j6](https://osv.dev/vulnerability/GHSA-rfgr-cjwv-66j6) <sub>CVE-2026-137201</sub> | semver 7.8.5 | 2026-12-15, 9 days ago |
| medium 5.4 | [GHSA-c859-jr93-m5j4](https://osv.dev/vulnerability/GHSA-c859-jr93-m5j4) <sub>CVE-2026-140006</sub> | minimatch 10.2.6 | 2026-12-01, 23 days ago |
| low 3.7 | [GHSA-fchq-xxfc-3c5m](https://osv.dev/vulnerability/GHSA-fchq-xxfc-3c5m) <sub>CVE-2026-154431</sub> | hono 4.13.18 | 2026-12-22, 2 days ago |
| unscored | [GHSA-g3hv-75wg-m249](https://osv.dev/vulnerability/GHSA-g3hv-75wg-m249) <sub>CVE-2026-118764</sub> | minimatch 10.2.6 | 2026-10-30, 55 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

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
| Contributors <sub>not actionable</sub> | 3 | 6 | 0 | 6 | 6 | 3 | 3 |
| Dangerous-Workflow | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| Dependency-Update-Tool | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| Fuzzing | 0 | 10 | 0 | 10 | 10 | 0 | 0 |
| License | 10 | 0 | 10 | 10 | 10 | 0 | 10 |
| Maintained | 10 | 10 | 0 | 10 | 10 | 0 | 10 |
| Packaging | — | — | — | 10 | 10 | — | — |
| Pinned-Dependencies | 7 | 2 | 7 | 5 | 5 | 9 | 10 |
| SAST | 0 | 0 | 0 | 0 | 0 | 0 | 10 |
| Security-Policy | 10 | 4 | 10 | 10 | 10 | 10 | 10 |
| Signed-Releases | 0 | 0 | 0 | 0 | 0 | — | 0 |
| Token-Permissions | 10 | 10 | 10 | 0 | 0 | 10 | 10 |
| Vulnerabilities | 10 | 0 | 10 | 0 | 0 | 10 | 5 |
| _Overall_ | _6.5_ <sub>v5.7.0</sub> | _5.4_ <sub>v5.7.0</sub> | _5.7_ <sub>v5.7.0</sub> | _5.5_ <sub>v5.7.0</sub> | _5.5_ <sub>v5.7.0</sub> | _6.0_ <sub>v5.7.0</sub> | _6.8_ <sub>v5.7.0</sub> |

<sub>Scores 0 to 10 per check; — is a check Scorecard could not decide there. Compare check by check: the overall scores can be computed over different checks, so they are not a ranking. Not actionable: the check rewards a second person's review, which a repository with one maintainer cannot have.</sub>

## a-bos-effect

`refs/heads/main` at `fd6db5e`, measured 2026-12-24 18:52 UTC

| | |
|---|---|
| Coverage | 96.1 % |
| Tests | ✅ 330 passed, 0 failed |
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

`refs/tags/v0.1.8` at `a3ac683`, measured 2026-12-18 05:26 UTC

| | |
|---|---|
| Coverage | 98.1 % |
| Tests | ✅ 150 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 1 unscored <sub>osv, release v0.1.8, 9 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 6.5 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 5 of 5 passed</summary>

- ✅ ruff check
- ✅ ruff format
- ✅ ty
- ✅ pytest
- ✅ deptry

</details>

## cap-tools

`refs/tags/2026.12.18` at `359f9f9`, measured 2026-12-18 10:30 UTC

| | |
|---|---|
| Coverage | 45.0 % |
| Tests | ✅ 1,983 passed, 0 failed, 73 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 1 medium · 0 low · 1 unscored <sub>osv, release 2026.12.18, 307 components</sub> |
| Advisories at measurement | 0 critical · 23 high · 10 medium · 1 low <sub>pnpm-audit</sub> |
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
| cap_aas | 85.6 % | ✅ 938 passed, 0 failed, 27 skipped | maintainability_weighted_mi 14 |
| cap_cds_fiori | 36.6 % | ✅ 276 passed, 0 failed, 46 skipped | maintainability_weighted_mi 23.3 |
| cap_oclif_keycloack | 67.1 % | ✅ 502 passed, 0 failed | maintainability_weighted_mi 15.8 |
| cap9ui5_3apps/my-analytics-cap/cap | 11.6 % | ✅ 13 passed, 0 failed |  |
| confluence_structure | 51.3 % | ✅ 80 passed, 0 failed | maintainability_weighted_mi 19 |
| duck_ui5 | 20.3 % | ✅ 104 passed, 0 failed | maintainability_weighted_mi 29.8 |
| analytics-dashboard | 0.0 % | ✅ 3 passed, 0 failed | maintainability_weighted_mi 51.2 |
| analytics-dashboard-wc | 37.7 % | ✅ 8 passed, 0 failed |  |
| archi_bpmn | 100.0 % | ✅ 5 passed, 0 failed | maintainability_weighted_mi 40.2 |

<sub>Repository-specific, shown and never compared: maintainability_weighted_mi 17.9, maintainability_rating D (difficult to maintain), complexity_offenders 19</sub>

## control-tower

`refs/heads/main` at `aaf511a`, measured 2026-12-24 19:12 UTC

| | |
|---|---|
| Coverage | 96.2 % |
| Tests | ✅ 778 passed, 0 failed |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 3 of 3 passed</summary>

- ✅ schema examples
- ✅ tests
- ✅ github-config

</details>

| Package | Coverage | Tests | Advisories | Extra |
|---|---|---|---|---|
| scripts | 96.4 % | ✅ 626 passed, 0 failed | _not measured_ |  |
| github-config | 93.9 % | ✅ 152 passed, 0 failed | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> |  |

## design-tokens

`refs/tags/v0.1.1` at `cd350a7`, measured 2026-12-17 17:08 UTC

| | |
|---|---|
| Coverage | 71.8 % |
| Tests | ✅ 94 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored <sub>osv, release v0.1.1, 0 components</sub> |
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

`refs/tags/edu-2026.12.16` at `dd086f5`, measured 2026-12-16 11:27 UTC

| | |
|---|---|
| Coverage | 96.4 % |
| Tests | ✅ 8,673 passed, 0 failed, 3 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 1 unscored <sub>osv, release edu-2026.12.16, 88 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.5 of 10 <sub>Scorecard v5.7.0, 18 checks decided</sub> |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| apps/connectors/brightspace | 96.8 % | ✅ 6,462 passed, 0 failed, 2 skipped |  |
| apps/connectors/edumundo | 94.9 % | ✅ 11 passed, 0 failed |  |
| apps/connectors/excel | 97.7 % | ✅ 14 passed, 0 failed |  |
| apps/connectors/kaggle | 100.0 % | ✅ 29 passed, 0 failed |  |
| apps/connectors/yfinance | 100.0 % | ✅ 54 passed, 0 failed |  |
| apps/hva-connectors | 98.4 % | ✅ 162 passed, 0 failed |  |
| apps/voortgang | 93.3 % | ✅ 131 passed, 0 failed |  |
| courses/698659_LSS | 69.9 % | ✅ 4 passed, 0 failed |  |
| shared/app_config | 99.2 % | ✅ 330 passed, 0 failed |  |
| shared/connectors_core | 91.7 % | ✅ 223 passed, 0 failed |  |
| shared/disclosure | 98.2 % | ✅ 95 passed, 0 failed |  |
| shared/duckdb_utils | 98.5 % | ✅ 45 passed, 0 failed |  |
| shared/errors | 99.1 % | ✅ 80 passed, 0 failed |  |
| shared/execution_core | 97.8 % | ✅ 23 passed, 0 failed |  |
| shared/financial_types | 94.4 % | ✅ 174 passed, 0 failed |  |
| shared/gleif | 97.1 % | ✅ 22 passed, 0 failed |  |
| shared/pipeline | 100.0 % | ✅ 8 passed, 0 failed |  |
| shared/result | 100.0 % | ✅ 34 passed, 0 failed |  |
| shared/rgs | 96.9 % | ✅ 60 passed, 0 failed |  |
| shared/sbr | 94.8 % | ✅ 177 passed, 0 failed, 1 skipped |  |
| shared/test_fixtures | 70.0 % | ✅ 31 passed, 0 failed |  |
| shared/work_order | 98.9 % | ✅ 274 passed, 0 failed |  |
| shared/xaf | 97.4 % | ✅ 75 passed, 0 failed |  |
| shared/yahoo_finance | 99.2 % | ✅ 155 passed, 0 failed |  |

<sub>Repository-specific, shown and never compared: packages_measured 24, packages_not_measured 0, packages_data_only 0</sub>

## finance-tools · finance

`refs/tags/2026.12.14` at `0f06a61`, measured 2026-12-14 19:46 UTC

| | |
|---|---|
| Coverage | 92.9 % |
| Tests | ✅ 17,469 passed, 0 failed, 28 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 1 high · 3 medium · 0 low · 3 unscored · 6 not affected <sub>osv, release 2026.12.14, 336 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.5 of 10 <sub>Scorecard v5.7.0, 18 checks decided</sub> |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| B2T/engine | 86.8 % | ✅ 621 passed, 0 failed |  |
| B2T/ui | 49.1 % | ✅ 206 passed, 0 failed |  |
| a-bos | 99.3 % | ✅ 172 passed, 0 failed |  |
| apps/connectors/brightspace | 96.8 % | ✅ 6,227 passed, 0 failed |  |
| apps/connectors/edumundo | 94.9 % | ✅ 11 passed, 0 failed |  |
| apps/connectors/excel | 97.7 % | ✅ 14 passed, 0 failed |  |
| apps/connectors/yfinance | 100.0 % | ✅ 54 passed, 0 failed |  |
| apps/hva-connectors | 98.4 % | ✅ 162 passed, 0 failed |  |
| apps/voortgang | 93.3 % | ✅ 131 passed, 0 failed |  |
| caseware | 94.3 % | ✅ 2,265 passed, 0 failed, 15 skipped |  |
| clients/_support | 75.6 % | ✅ 22 passed, 0 failed |  |
| clients/prive | 44.2 % | ✅ 10 passed, 0 failed |  |
| clients/telco | 46.7 % | ✅ 20 passed, 0 failed |  |
| cockpit | 91.4 % | ✅ 250 passed, 0 failed |  |
| connectors/alphavantage | 96.9 % | ✅ 57 passed, 0 failed |  |
| connectors/ecb | 93.1 % | ✅ 34 passed, 0 failed |  |
| connectors/exactonline | 91.6 % | ✅ 83 passed, 0 failed |  |
| connectors/exactonline_core | 95.7 % | ✅ 19 passed, 0 failed |  |
| connectors/exactonline_read | 100.0 % | ✅ 17 passed, 0 failed, 4 skipped |  |
| connectors/marketaux | 100.0 % | ✅ 68 passed, 0 failed |  |
| connectors/nautilus_node | 97.1 % | ✅ 81 passed, 0 failed |  |
| connectors/polymarket | 84.5 % | ✅ 41 passed, 0 failed |  |
| courses/698659_LSS | 69.9 % | ✅ 4 passed, 0 failed |  |
| excel2budget/backend | 95.4 % | ✅ 285 passed, 0 failed |  |
| fintran | 96.6 % | ✅ 3,311 passed, 0 failed, 8 skipped |  |
| fpa_xaf | 81.2 % | ✅ 429 passed, 0 failed |  |
| overview | 97.3 % | ✅ 1,069 passed, 0 failed |  |
| shared/app_config | 99.2 % | ✅ 330 passed, 0 failed |  |
| shared/connectors_core | 91.7 % | ✅ 223 passed, 0 failed |  |
| shared/disclosure | 98.2 % | ✅ 95 passed, 0 failed |  |
| shared/duckdb_utils | 98.5 % | ✅ 45 passed, 0 failed |  |
| shared/errors | 99.1 % | ✅ 80 passed, 0 failed |  |
| shared/execution_core | 97.8 % | ✅ 23 passed, 0 failed |  |
| shared/financial_types | 94.4 % | ✅ 174 passed, 0 failed |  |
| shared/gleif | 97.1 % | ✅ 22 passed, 0 failed |  |
| shared/pipeline | 100.0 % | ✅ 8 passed, 0 failed |  |
| shared/result | 100.0 % | ✅ 34 passed, 0 failed |  |
| shared/rgs | 96.9 % | ✅ 60 passed, 0 failed |  |
| shared/sbr | 94.8 % | ✅ 177 passed, 0 failed, 1 skipped |  |
| shared/test_fixtures | 70.0 % | ✅ 31 passed, 0 failed |  |
| shared/work_order | 98.9 % | ✅ 274 passed, 0 failed |  |
| shared/xaf | 97.4 % | ✅ 75 passed, 0 failed |  |
| shared/yahoo_finance | 99.2 % | ✅ 155 passed, 0 failed |  |

<sub>Repository-specific, shown and never compared: packages_measured 43, packages_not_measured 0, packages_data_only 1</sub>

## infra

`refs/tags/2026.12.18` at `0e4dea6`, measured 2026-12-18 08:00 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | _not measured_ |
| Type errors | 0 |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 1 low · 0 unscored <sub>osv, release 2026.12.18, 235 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 6.0 of 10 <sub>Scorecard v5.7.0, 16 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 2 of 2 passed</summary>

- ✅ features
- ✅ typecheck

</details>

## my-svelte-app

`refs/tags/2026.12.18` at `bd6ed43`, measured 2026-12-18 14:38 UTC

| | |
|---|---|
| Coverage | 99.4 % |
| Tests | ✅ 1,697 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 2 medium · 1 low · 1 unscored <sub>osv, release 2026.12.18, 566 components</sub> |
| Advisories at measurement | 0 critical · 0 high · 3 medium · 0 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | 6.8 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | performance 0.91 · accessibility 1.00 · best practices 0.96 · seo 1.00 |

<sub>Repository-specific, shown and never compared: production_probe_runs 9, production_uptime_pct 100, production_response_p50_ms 541, production_response_p95_ms 1968, production_incidents 0</sub>

## Trends

```mermaid
xychart-beta
    title "businessglossary: line coverage (%)"
    x-axis ["12-07 14:30", "12-07 14:30", "12-07 14:30", "12-07 15:41", "12-15 16:42", "12-17 11:44", "12-17 12:22", "12-17 17:49", "12-18 05:26"]
    y-axis "coverage %" 77 --> 100
    line [79.7, 79.7, 80.8, 95.2, 98, 98.1, 98.1, 98.1, 98.1]
```

```mermaid
xychart-beta
    title "control-tower: line coverage (%)"
    x-axis ["12-14 19:54", "12-15 21:35", "12-16 12:59", "12-17 19:37", "12-18 20:53", "12-19 10:48", "12-21 05:22", "12-21 19:46", "12-22 13:05", "12-23 07:12", "12-24 19:12"]
    y-axis "coverage %" 93 --> 98
    line [95.4, 95.6, 95.5, 95.6, 95.9, 96.1, 96.2, 96, 96.1, 96.1, 96.2]
```

```mermaid
xychart-beta
    title "design-tokens: line coverage (%)"
    x-axis ["12-17 11:56", "12-17 17:08"]
    y-axis "coverage %" 69 --> 73
    line [71.8, 71.8]
```

```mermaid
xychart-beta
    title "finance-tools · education: line coverage (%)"
    x-axis ["11-30", "12-06", "12-16"]
    y-axis "coverage %" 94 --> 98
    line [96.3, 96.3, 96.4]
```

```mermaid
xychart-beta
    title "finance-tools · finance: line coverage (%)"
    x-axis ["11-29", "12-06", "12-14"]
    y-axis "coverage %" 90 --> 94
    line [92.9, 92.9, 92.9]
```

```mermaid
xychart-beta
    title "my-svelte-app: line coverage (%)"
    x-axis ["11-20 21:25", "11-23 05:45", "11-23 13:17", "11-23 14:38", "11-26 14:43", "11-27 13:27", "11-29 20:29", "12-04 06:21", "12-05 05:02", "12-07 05:48", "12-08 08:03", "12-09 08:39", "12-18 14:38"]
    y-axis "coverage %" 97 --> 100
    line [99, 99.1, 99.1, 99.1, 99.3, 99.4, 99.4, 99.3, 99.4, 99.4, 99.4, 99.4, 99.4]
```

<sub>A coverage trend needs two measurements with coverage; one so far: a-bos-effect, cap-tools.</sub>
