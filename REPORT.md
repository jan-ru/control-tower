# System health

Generated 2026-12-08 06:44 UTC · 5 of 5 sources reporting · format [v1](https://github.com/jan-ru/control-tower/blob/main/schema/metrics.v1.schema.json)

Collected 2026-12-08 06:43:37 UTC in 54.5 s ([run](https://github.com/jan-ru/control-tower/actions/runs/48004580642))

<details><summary>Collection time per source</summary>

| Source | Metrics | Releases and advisories | Total |
|---|---|---|---|
| cap-tools | 7.1 s | 1.9 s | 9.0 s |
| finance-tools | 5.1 s | 24.1 s | 29.2 s |
| my-svelte-app | 5.5 s | 3.5 s | 9.0 s |
| businessglossary | 3.1 s | 2.2 s | 5.4 s |
| control-tower | 1.3 s | 0.7 s | 2.0 s |

</details>

## Needs attention

- 🟠 **finance-tools · finance**: 2 high advisories against 2026.12.06 published more than 14 days ago (osv)
- 🔴 **cap-tools**: 0 critical and 8 high advisories (npm-audit)
- ⏳ **cap-tools**: last measured 8 days ago

## Overview

| Repository | Measured | Gates | Coverage | Tests | Advisories | Scorecard | Lighthouse |
|---|---|---|---|---|---|---|---|
| **businessglossary** | [2026-12-07](https://github.com/jan-ru/businessglossary/actions/runs/47857036199) · `d49de6d` | ✅ 4 of 4 passed | 95.2 % | ✅ 92 passed, 0 failed | ✅ 0 critical, 0 high <sub>osv · v0.1.3</sub> | 5.4 <sub>v5.7.0</sub> | _not measured_ |
| **cap-tools** | [2026-11-29](https://github.com/jan-ru/cap-tools/actions/runs/46311717878) · `3f0b80a` | ✅ 12 of 12 passed | _not measured_ | ✅ 1,023 passed, 0 failed, 27 skipped | 🟠 0 critical, 8 high <sub>npm-audit</sub> | 5.2 <sub>v5.7.0</sub> | _not measured_ |
| **control-tower** | [2026-12-07](https://github.com/jan-ru/control-tower/actions/runs/47893844436) · `b8094e0` | ✅ 3 of 3 passed | _not measured_ | ✅ 209 passed, 0 failed | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> | _not measured_ | _not measured_ |
| **finance-tools · education** | [2026-12-06](https://github.com/jan-ru/finance-tools/actions/runs/47694009838) · `874a411` | ✅ 1 of 1 passed | 96.3 % | ✅ 8,363 passed, 0 failed, 1 skipped | ✅ 0 critical, 0 high <sub>osv · edu-2026.12.06</sub> | 5.5 <sub>v5.7.0</sub> | _not measured_ |
| **finance-tools · finance** | [2026-12-06](https://github.com/jan-ru/finance-tools/actions/runs/47691515713) · `5ee1974` | ✅ 1 of 1 passed | 92.9 % | ✅ 17,422 passed, 0 failed, 28 skipped | 🟠 0 critical, 3 high <sub>osv · 2026.12.06</sub> | 5.5 <sub>v5.7.0</sub> | _not measured_ |
| **my-svelte-app** | [2026-12-07](https://github.com/jan-ru/my-svelte-app/actions/runs/47758635090) · `247e935` | ✅ 1 of 1 passed | 99.4 % | ✅ 1,450 passed, 0 failed | ✅ 0 critical, 0 high <sub>osv · 2026.12.07</sub> | 6.8 <sub>v5.7.0</sub> | 0.97 |

<sub>Coverage of the whole repository or artifact; per-package figures are in its section. Scorecard: OpenSSF Scorecard's overall score, 0 to 10, compared check by check below. Lighthouse: performance score of the measured page, 0 to 1. Advisories marked osv are current: looked up in OSV for the latest release's SBOM on every collection. The other advisory counts are as measured, comparable only between files from the same scanner.</sub>

## Releases

| Repository | Release | Published | Age | Commits since |
|---|---|---|---|---|
| cap-tools | [2026.11.29](https://github.com/jan-ru/cap-tools/releases/tag/2026.11.29) | 2026-11-29 | 8 days | 18 <sub>whole repository</sub> |
| finance-tools · education | [edu-2026.12.06](https://github.com/jan-ru/finance-tools/releases/tag/edu-2026.12.06) | 2026-12-06 | 1 day | 1 <sub>in its packages</sub> |
| finance-tools · finance | [2026.12.06](https://github.com/jan-ru/finance-tools/releases/tag/2026.12.06) | 2026-12-06 | 1 day | 9 <sub>in its packages</sub> |
| my-svelte-app | [2026.12.07](https://github.com/jan-ru/my-svelte-app/releases/tag/2026.12.07) | 2026-12-07 | 1 day | 5 <sub>whole repository</sub> |
| businessglossary | [v0.1.3](https://github.com/jan-ru/businessglossary/releases/tag/v0.1.3) | 2026-12-07 | 0 days | 11 <sub>whole repository</sub> |
| control-tower | _no release_ | | | |

## Performance

| Repository | Releases | Lead time, median | Fix releases | Over | Lighthouse |
|---|---|---|---|---|---|
| businessglossary | 4 | 4.5 h <sub>28 commits</sub> | 3 of 3 settled <sub>100 %</sub> | since 2026-12-06 | _not measured_ |
| cap-tools | 2 | 4.5 days <sub>13 commits</sub> | 0 of 2 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| finance-tools · education | 3 | 4.2 days <sub>32 commits</sub> | 0 of 2 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| finance-tools · finance | 3 | 3.6 days <sub>68 commits</sub> | 0 of 2 settled <sub>0 %</sub> | since 2026-11-22 | _not measured_ |
| my-svelte-app | 7 | 12.0 h <sub>64 commits</sub> | 2 of 6 settled <sub>33 %</sub> | since 2026-11-23 | 0.97 |

<sub>DORA's keys with release in place of deployment, from each artifact's releases since its first with a metrics.json (docs/adr/0010-delivery-performance.md). Lead time: from a commit's committer date to its release, the median over the window's commits. A fix release is the artifact's next release within 2 days; a release is settled once it is older than that or has a next one. Time to restore is left out: nothing records an incident. Shown, never rated against DORA's bands.</sub>

## Scorecard

| Check | businessglossary | cap-tools | finance-tools · education | finance-tools · finance | my-svelte-app |
|---|---|---|---|---|---|
| Binary-Artifacts | 10 | 9 | 8 | 8 | 10 |
| Branch-Protection | 0 | 4 | 4 | 4 | 4 |
| CI-Tests | 10 | 10 | 10 | 10 | 10 |
| CII-Best-Practices <sub>not actionable</sub> | 0 | 0 | 0 | 0 | 0 |
| Code-Review <sub>not actionable</sub> | 0 | 0 | 0 | 0 | 0 |
| Contributors <sub>not actionable</sub> | 3 | 6 | 6 | 6 | 3 |
| Dangerous-Workflow | 10 | 10 | 10 | 10 | 10 |
| Dependency-Update-Tool | 10 | 10 | 10 | 10 | 10 |
| Fuzzing | 0 | 10 | 10 | 10 | 0 |
| License | 10 | 0 | 10 | 10 | 10 |
| Maintained | 10 | 10 | 10 | 10 | 10 |
| Packaging | — | — | 10 | 10 | — |
| Pinned-Dependencies | 7 | 1 | 5 | 5 | 10 |
| SAST | 0 | 0 | 0 | 0 | 10 |
| Security-Policy | 10 | 0 | 10 | 10 | 10 |
| Signed-Releases | 0 | 0 | 0 | 0 | 0 |
| Token-Permissions | 0 | 10 | 0 | 0 | 10 |
| Vulnerabilities | 10 | 0 | 0 | 0 | 6 |
| _Overall_ | _5.4_ <sub>v5.7.0</sub> | _5.2_ <sub>v5.7.0</sub> | _5.5_ <sub>v5.7.0</sub> | _5.5_ <sub>v5.7.0</sub> | _6.8_ <sub>v5.7.0</sub> |

<sub>Scores 0 to 10 per check; — is a check Scorecard could not decide there. Compare check by check: the overall scores can be computed over different checks, so they are not a ranking. Not actionable: the check rewards a second person's review, which a repository with one maintainer cannot have.</sub>

## businessglossary

`refs/tags/v0.1.3` at `d49de6d`, measured 2026-12-07 15:41 UTC

| | |
|---|---|
| Coverage | 95.2 % |
| Tests | ✅ 92 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored <sub>osv, release v0.1.3, 9 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.4 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 4 of 4 passed</summary>

- ✅ ruff check
- ✅ ruff format
- ✅ ty
- ✅ pytest

</details>

## cap-tools

`refs/tags/2026.11.29` at `3f0b80a`, measured 2026-11-29 21:26 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | ✅ 1,023 passed, 0 failed, 27 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 8 high · 61 medium · 2 low <sub>npm-audit</sub> |
| Secrets found | 0 |
| Scorecard | 5.2 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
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
| cap_aas | 81.7 % | ✅ 910 passed, 0 failed, 27 skipped | maintainability_weighted_mi 14 |
| cap_cds_fiori | _not measured_ | _not measured_ | maintainability_weighted_mi 25.1 |
| cap_oclif_keycloack | _not measured_ | _not measured_ | maintainability_weighted_mi 16.3 |
| confluence_structure | _not measured_ | ✅ 70 passed, 0 failed | maintainability_weighted_mi 20.9 |
| duck_ui5 | _not measured_ | _not measured_ | maintainability_weighted_mi 29.6 |
| analytics-dashboard | _not measured_ | _not measured_ | maintainability_weighted_mi 55 |
| analytics-dashboard-wc | _not measured_ | _not measured_ |  |
| archi_bpmn | _not measured_ | _not measured_ | maintainability_weighted_mi 44.9 |

<sub>Repository-specific, shown and never compared: maintainability_weighted_mi 18.2, maintainability_rating D (difficult to maintain), complexity_offenders 19</sub>

## control-tower

`refs/heads/main` at `b8094e0`, measured 2026-12-07 18:43 UTC

| | |
|---|---|
| Coverage | _not measured_ |
| Tests | ✅ 209 passed, 0 failed |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low <sub>pnpm-audit</sub> |
| Secrets found | _not measured_ |
| Scorecard | _not measured_ |
| Lighthouse | _not measured_ |

<details><summary>Gates: ✅ 3 of 3 passed</summary>

- ✅ schema examples
- ✅ tests
- ✅ github-config

</details>

| Package | Coverage | Tests | Advisories | Extra |
|---|---|---|---|---|
| scripts | 96.1 % | ✅ 184 passed, 0 failed | _not measured_ |  |
| github-config | _not measured_ | ✅ 25 passed, 0 failed | ✅ 0 critical, 0 high <sub>pnpm-audit</sub> |  |

## finance-tools · education

`refs/tags/edu-2026.12.06` at `874a411`, measured 2026-12-06 20:06 UTC

| | |
|---|---|
| Coverage | 96.3 % |
| Tests | ✅ 8,363 passed, 0 failed, 1 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 0 high · 0 medium · 0 low · 0 unscored <sub>osv, release edu-2026.12.06, 88 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.5 of 10 <sub>Scorecard v5.7.0, 18 checks decided</sub> |
| Lighthouse | _not measured_ |

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| apps/connectors/brightspace | 96.8 % | ✅ 6,181 passed, 0 failed |  |
| apps/connectors/edumundo | 94.9 % | ✅ 11 passed, 0 failed |  |
| apps/connectors/excel | 97.7 % | ✅ 14 passed, 0 failed |  |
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

<sub>Repository-specific, shown and never compared: packages_measured 23, packages_not_measured 0, packages_data_only 0</sub>

## finance-tools · finance

`refs/tags/2026.12.06` at `5ee1974`, measured 2026-12-06 19:50 UTC

| | |
|---|---|
| Coverage | 92.9 % |
| Tests | ✅ 17,422 passed, 0 failed, 28 skipped |
| Type errors | _not measured_ |
| Lint errors | _not measured_ |
| Advisories | 0 critical · 3 high · 1 medium · 0 low · 3 unscored <sub>osv, release 2026.12.06, 331 components</sub> |
| Advisories at measurement | _not measured_ |
| Secrets found | 0 |
| Scorecard | 5.5 of 10 <sub>Scorecard v5.7.0, 18 checks decided</sub> |
| Lighthouse | _not measured_ |

<details><summary>Advisories against 2026.12.06: 7</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| high 8.8 | [GHSA-27vj-qcqg-25rc](https://osv.dev/vulnerability/GHSA-27vj-qcqg-25rc) <sub>CVE-2026-104851, PYSEC-2026-4217</sub> | fsspec 2026.2.0 | 2026-10-05, 63 days ago |
| high 8.1 | [GHSA-2756-j7rr-9464](https://osv.dev/vulnerability/GHSA-2756-j7rr-9464) <sub>CVE-2026-59972</sub> | unzipper 0.10.14 | 2026-12-07, 0 days ago |
| high 7.5 | [GHSA-w5hq-g745-h8pq](https://osv.dev/vulnerability/GHSA-w5hq-g745-h8pq) <sub>CVE-2026-41907, CVE-2026-41988</sub> | uuid 8.3.2 | 2026-04-22, 229 days ago |
| medium 6.1 | [GHSA-qm7q-q8h9-jg8q](https://osv.dev/vulnerability/GHSA-qm7q-q8h9-jg8q) <sub>CVE-2026-140391</sub> | dompurify 3.4.17 | 2026-12-03, 4 days ago |
| unscored | [GHSA-c6wh-w8c3-cv3g](https://osv.dev/vulnerability/GHSA-c6wh-w8c3-cv3g) <sub>CVE-2026-144291</sub> | glob 7.2.3 | 2026-12-04, 3 days ago |
| unscored | [GHSA-hrxw-jjj6-2g2j](https://osv.dev/vulnerability/GHSA-hrxw-jjj6-2g2j) <sub>CVE-2026-144292</sub> | dompurify 3.4.17 | 2026-12-03, 4 days ago |
| unscored | [GHSA-w8v5-vhqr-4h9v](https://osv.dev/vulnerability/GHSA-w8v5-vhqr-4h9v) <sub>CVE-2025-69872, PYSEC-2026-2447</sub> | diskcache 5.6.3 | 2026-02-11, 299 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 3 of 3 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

| Package | Coverage | Tests | Extra |
|---|---|---|---|
| B2T/engine | 86.8 % | ✅ 618 passed, 0 failed |  |
| B2T/ui | 49.1 % | ✅ 206 passed, 0 failed |  |
| a-bos | 99.3 % | ✅ 172 passed, 0 failed |  |
| apps/connectors/brightspace | 96.8 % | ✅ 6,181 passed, 0 failed |  |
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
| overview | 97.3 % | ✅ 1,071 passed, 0 failed |  |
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

## my-svelte-app

`refs/tags/2026.12.07` at `247e935`, measured 2026-12-07 05:48 UTC

| | |
|---|---|
| Coverage | 99.4 % |
| Tests | ✅ 1,450 passed, 0 failed |
| Type errors | 0 |
| Lint errors | 0 |
| Advisories | 0 critical · 0 high · 1 medium · 0 low · 1 unscored <sub>osv, release 2026.12.07, 488 components</sub> |
| Advisories at measurement | 0 critical · 0 high · 2 medium · 0 low <sub>pnpm-audit</sub> |
| Secrets found | 0 |
| Scorecard | 6.8 of 10 <sub>Scorecard v5.7.0, 17 checks decided</sub> |
| Lighthouse | performance 0.97 · accessibility 1.00 · best practices 0.96 · seo 1.00 |

<details><summary>Advisories against 2026.12.07: 2</summary>

| Severity | Advisory | Package | Published |
|---|---|---|---|
| medium 5.4 | [GHSA-c859-jr93-m5j4](https://osv.dev/vulnerability/GHSA-c859-jr93-m5j4) <sub>CVE-2026-140006</sub> | minimatch 10.2.6 | 2026-12-01, 6 days ago |
| unscored | [GHSA-g3hv-75wg-m249](https://osv.dev/vulnerability/GHSA-g3hv-75wg-m249) <sub>CVE-2026-118764</sub> | minimatch 10.2.6 | 2026-10-30, 38 days ago |

<sub>An advisory counts once per affected package version. Unscored: no CVSS v3 vector to score; 1 of 1 have only a CVSS v4 one. (docs/adr/0008-current-advisories.md)</sub>

</details>

<sub>Not counted, outside the range GitHub states although OSV lists them: GHSA-4r6h-8v6p-xvw6 (xlsx 0.20.3, affected &lt; 0.19.3); GHSA-5pgg-2g8v-p4x9 (xlsx 0.20.3, affected &lt; 0.20.2) (docs/adr/0014-github-stated-range.md)</sub>

## Trends

```mermaid
xychart-beta
    title "businessglossary: line coverage (%)"
    x-axis ["12-07 14:30", "12-07 14:30", "12-07 14:30", "12-07 15:41"]
    y-axis "coverage %" 77 --> 97
    line [79.7, 79.7, 80.8, 95.2]
```

```mermaid
xychart-beta
    title "finance-tools · education: line coverage (%)"
    x-axis ["11-30", "12-06"]
    y-axis "coverage %" 94 --> 98
    line [96.3, 96.3]
```

```mermaid
xychart-beta
    title "finance-tools · finance: line coverage (%)"
    x-axis ["11-29", "12-06"]
    y-axis "coverage %" 90 --> 94
    line [92.9, 92.9]
```

```mermaid
xychart-beta
    title "my-svelte-app: line coverage (%)"
    x-axis ["11-20 21:25", "11-23 05:45", "11-23 13:17", "11-23 14:38", "11-26 14:43", "11-27 13:27", "11-29 20:29", "12-04 06:21", "12-05 05:02", "12-07 05:48"]
    y-axis "coverage %" 97 --> 100
    line [99, 99.1, 99.1, 99.1, 99.3, 99.4, 99.4, 99.3, 99.4, 99.4]
```
