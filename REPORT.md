# System health

Generated 2026-11-28 06:42 UTC · 3 of 3 sources reporting · format [v1](https://github.com/jan-ru/system-health/blob/main/schema/metrics.v1.schema.json)

## Needs attention

- 🔴 **cap-tools**: 2 critical and 24 high advisories (npm-audit)
- ❌ **finance-tools · education**: gate failed: coverage at tag
- ❌ **finance-tools · finance**: gate failed: coverage at tag

## Overview

| Repository | Measured | Gates | Coverage | Tests | Advisories | Scorecard | Lighthouse |
|---|---|---|---|---|---|---|---|
| **cap-tools** | [2026-11-22](https://github.com/jan-ru/cap-tools/actions/runs/45070988657) · `56ef3a6` | ✅ 12 of 12 passed | _not measured_ | ✅ 1,021 passed, 0 failed, 27 skipped | 🔴 2 critical, 24 high <sub>npm-audit</sub> | _not measured_ | _not measured_ |
| **finance-tools · education** | [2026-11-22](https://github.com/jan-ru/finance-tools/actions/runs/45050397538) · `7298d25` | ❌ 0 of 1 passed | _not measured_ | _not measured_ | _not measured_ | _not measured_ | _not measured_ |
| **finance-tools · finance** | [2026-11-22](https://github.com/jan-ru/finance-tools/actions/runs/45045944867) · `6dad06e` | ❌ 0 of 1 passed | _not measured_ | _not measured_ | _not measured_ | _not measured_ | _not measured_ |
| **my-svelte-app** | [2026-11-27](https://github.com/jan-ru/my-svelte-app/actions/runs/46006818391) · `5583381` | ✅ 1 of 1 passed | 99.4 % | ✅ 1,230 passed, 0 failed | ✅ 0 critical, 0 high <sub>npm-audit</sub> | 6.3 <sub>v5.7.0</sub> | 0.72 |

<sub>Coverage of the whole repository or artifact; per-package figures are in its section. Scorecard: OpenSSF Scorecard's overall score, 0 to 10, compared check by check below. Lighthouse: performance score of the measured page, 0 to 1. Advisory counts are as measured, comparable only between files from the same scanner.</sub>

## Releases

| Repository | Release | Published | Age | Commits since |
|---|---|---|---|---|
| cap-tools | [2026.11.22](https://github.com/jan-ru/cap-tools/releases/tag/2026.11.22) | 2026-11-22 | 5 days | 10 <sub>whole repository</sub> |
| finance-tools · education | [edu-2026.11.22](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.11.22) | 2026-11-22 | 5 days | 22 <sub>in its packages</sub> |
| finance-tools · finance | [2026.11.22](https://github.com/jan-ru/finance-tools/releases/tag/2026.11.22) | 2026-11-22 | 5 days | 32 <sub>in its packages</sub> |
| my-svelte-app | [2026.11.27](https://github.com/jan-ru/my-svelte-app/releases/tag/2026.11.27) | 2026-11-27 | 0 days | 5 <sub>whole repository</sub> |

## Performance

| Repository | Releases | Lead time, median | Fix releases | Over | Lighthouse |
|---|---|---|---|---|---|
| cap-tools | 1 | — <sub>needs two releases</sub> | 0 of 1 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| finance-tools · education | 1 | — <sub>needs two releases</sub> | 0 of 1 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| finance-tools · finance | 1 | — <sub>needs two releases</sub> | 0 of 1 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| my-svelte-app | 3 | 5.4 h <sub>24 commits</sub> | 1 of 2 settled <sub>50 %</sub> | since 2026-11-23 | 0.72 |

<sub>DORA's keys with release in place of deployment, from each artifact's releases since its first with a metrics.json (docs/adr/0010-delivery-performance.md). Lead time: from a commit's committer date to its release, the median over the window's commits. A fix release is the artifact's next release within 2 days; a release is settled once it is older than that or has a next one. Time to restore is left out: nothing records an incident. Shown, never rated against DORA's bands.</sub>

## Scorecard

| Check | my-svelte-app |
|---|---|
| Binary-Artifacts | 10 |
| Branch-Protection | 4 |
| CI-Tests | 10 |
| CII-Best-Practices <sub>not actionable</sub> | 0 |
| Code-Review <sub>not actionable</sub> | 0 |
| Contributors <sub>not actionable</sub> | 3 |
| Dangerous-Workflow | 10 |
| Dependency-Update-Tool | 10 |
| Fuzzing | 0 |
| License | 10 |
| Maintained | 10 |
| Pinned-Dependencies | 10 |
| SAST | 0 |
| Security-Policy | 10 |
| Signed-Releases | 0 |
| Token-Permissions | 10 |
| Vulnerabilities | 6 |
| _Overall_ | _6.3_ <sub>v5.7.0</sub> |

<sub>Scores 0 to 10 per check; — is a check Scorecard could not decide there. Compare check by check: the overall scores can be computed over different checks, so they are not a ranking. Not actionable: the check rewards a second person's review, which a repository with one maintainer cannot have.</sub>

## cap-tools

`refs/tags/2026.11.22` at `56ef3a6`, measured 2026-11-22 21:19 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | ✅ 1,021 passed, 0 failed, 27 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 2 critical · 24 high · 60 medium · 2 low <sub>npm-audit</sub> |
| Secrets found | _not measured_ |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 12 of 12 passed</summary>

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
- ✅ wdi5-cap-cds-fiori

</details>

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| shared/duckdb | _not measured_ | _not measured_ |  |
| shared/logger | _not measured_ | _not measured_ |  |
| shared/middleware | _not measured_ | _not measured_ |  |
| shared/analytics-core | _not measured_ | ✅ 43 passed, 0 failed |  |
| cap_aas | 81.4 % | ✅ 908 passed, 0 failed, 27 skipped | maintainability_weighted_mi 13.7 |
| cap_cds_fiori | _not measured_ | _not measured_ | maintainability_weighted_mi 25.1 |
| cap_oclif_keycloack | _not measured_ | _not measured_ | maintainability_weighted_mi 15.7 |
| confluence_structure | _not measured_ | ✅ 70 passed, 0 failed | maintainability_weighted_mi 20.9 |
| duck_ui5 | _not measured_ | _not measured_ | maintainability_weighted_mi 29.6 |
| analytics-dashboard | _not measured_ | _not measured_ | maintainability_weighted_mi 55 |
| analytics-dashboard-wc | _not measured_ | _not measured_ |  |
| archi_bpmn | _not measured_ | _not measured_ | maintainability_weighted_mi 44.9 |

<sub>Repository-specific, shown and never compared: maintainability_weighted_mi 17.8, maintainability_rating D (difficult to maintain), complexity_offenders 22</sub>

## finance-tools · education

`refs/tags/edu-2026.11.22` at `7298d25`, measured 2026-11-22 17:48 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | _not measured_ |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | _not measured_ |
| Secrets found | _not measured_ |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| apps/connectors/brightspace | 96.0 % | _not measured_ |  |
| apps/connectors/edumundo | 95.0 % | _not measured_ |  |
| apps/connectors/excel | 98.0 % | _not measured_ |  |
| apps/connectors/yfinance | 100.0 % | _not measured_ |  |
| apps/hva-connectors | 98.0 % | _not measured_ |  |
| apps/voortgang | 93.0 % | _not measured_ |  |
| courses/698659_LSS | _not measured_ | _not measured_ |  |
| shared/app_config | 99.0 % | _not measured_ |  |
| shared/connectors_core | 92.0 % | _not measured_ |  |
| shared/disclosure | 98.0 % | _not measured_ |  |
| shared/duckdb_utils | 99.0 % | _not measured_ |  |
| shared/errors | 99.0 % | _not measured_ |  |
| shared/execution_core | 98.0 % | _not measured_ |  |
| shared/financial_types | 94.0 % | _not measured_ |  |
| shared/gleif | 97.0 % | _not measured_ |  |
| shared/pipeline | 100.0 % | _not measured_ |  |
| shared/result | 100.0 % | _not measured_ |  |
| shared/rgs | 97.0 % | _not measured_ |  |
| shared/sbr | 95.0 % | _not measured_ |  |
| shared/test_fixtures | 70.0 % | _not measured_ |  |
| shared/work_order | 99.0 % | _not measured_ |  |
| shared/xaf | 97.0 % | _not measured_ |  |
| shared/yahoo_finance | 99.0 % | _not measured_ |  |

<sub>Repository-specific, shown and never compared: packages_measured 22, packages_not_measured 1, packages_data_only 0</sub>

## finance-tools · finance

`refs/tags/2026.11.22` at `6dad06e`, measured 2026-11-22 17:12 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | _not measured_ |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | _not measured_ |
| Secrets found | _not measured_ |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| B2T/engine | 87.0 % | _not measured_ |  |
| B2T/ui | 49.0 % | _not measured_ |  |
| apps/connectors/brightspace | 96.0 % | _not measured_ |  |
| apps/connectors/edumundo | 95.0 % | _not measured_ |  |
| apps/connectors/excel | 98.0 % | _not measured_ |  |
| apps/connectors/yfinance | 100.0 % | _not measured_ |  |
| apps/hva-connectors | 98.0 % | _not measured_ |  |
| apps/voortgang | 93.0 % | _not measured_ |  |
| caseware | 94.0 % | _not measured_ |  |
| clients/_support | 76.0 % | _not measured_ |  |
| clients/prive | 44.0 % | _not measured_ |  |
| clients/telco | 47.0 % | _not measured_ |  |
| cockpit | 91.0 % | _not measured_ |  |
| connectors/alphavantage | 97.0 % | _not measured_ |  |
| connectors/ecb | 93.0 % | _not measured_ |  |
| connectors/exactonline | 92.0 % | _not measured_ |  |
| connectors/exactonline_core | 96.0 % | _not measured_ |  |
| connectors/exactonline_read | 100.0 % | _not measured_ |  |
| connectors/marketaux | 100.0 % | _not measured_ |  |
| connectors/nautilus_node | 97.0 % | _not measured_ |  |
| connectors/polymarket | 85.0 % | _not measured_ |  |
| courses/698659_LSS | _not measured_ | _not measured_ |  |
| excel2budget/backend | 95.0 % | _not measured_ |  |
| fintran | 97.0 % | _not measured_ |  |
| fpa_xaf | 81.0 % | _not measured_ |  |
| overview | 97.0 % | _not measured_ |  |
| shared/app_config | 99.0 % | _not measured_ |  |
| shared/connectors_core | 92.0 % | _not measured_ |  |
| shared/disclosure | 98.0 % | _not measured_ |  |
| shared/duckdb_utils | 99.0 % | _not measured_ |  |
| shared/errors | 99.0 % | _not measured_ |  |
| shared/execution_core | 98.0 % | _not measured_ |  |
| shared/financial_types | 94.0 % | _not measured_ |  |
| shared/gleif | 97.0 % | _not measured_ |  |
| shared/pipeline | 100.0 % | _not measured_ |  |
| shared/result | 100.0 % | _not measured_ |  |
| shared/rgs | 97.0 % | _not measured_ |  |
| shared/sbr | 95.0 % | _not measured_ |  |
| shared/test_fixtures | 70.0 % | _not measured_ |  |
| shared/work_order | 99.0 % | _not measured_ |  |
| shared/xaf | 97.0 % | _not measured_ |  |
| shared/yahoo_finance | 99.0 % | _not measured_ |  |

<sub>Repository-specific, shown and never compared: packages_measured 41, packages_not_measured 1, packages_data_only 1</sub>

## my-svelte-app

`refs/tags/2026.11.27` at `5583381`, measured 2026-11-27 13:27 UTC

| | |
|---|---|
| Coverage | 99.4 % |
| Tests | ✅ 1,230 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 4 medium · 0 low <sub>npm-audit</sub> |
| Secrets found | 0 |
| Scorecard | 6.3 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | performance 0.72 · accessibility 1.00 · best practices 0.96 · seo 1.00 |

## Trends

```mermaid
xychart-beta
    title "my-svelte-app: line coverage (%)"
    x-axis ["11-20 21:25", "11-23 05:45", "11-23 13:17", "11-23 14:38", "11-26 14:43", "11-27 13:27"]
    y-axis "coverage %" 97 --> 100
    line [99, 99.1, 99.1, 99.1, 99.3, 99.4]
```
