# Third-party dependencies

Generated 2026-12-18 06:43 UTC

<sub>Read from each latest release's `sbom.cdx.json` and its dependency graph (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md). Footprint: the components a direct dependency alone brings in, itself included, which leave the artifact with it. A footprint of 0 means another direct dependency also brings it in. This page is shown, never flagged: drift and size are input for decisions, not failures.</sub>

## Direct dependencies

### cap-tools @ 2026.12.08

33 direct, 458 transitive, 491 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| exceljs | 4.4.0 | npm | runtime | 145 |
| express | 5.3.0 | npm | runtime | 66 |
| @aptos-labs/ts-sdk | 7.5.0 | npm | runtime | 37 |
| @sap-cloud-sdk/http-client | 4.10.0 | npm | runtime | 31 |
| @oclif/core | 4.14.0 | npm | runtime | 30 |
| winston | 3.19.0 | npm | runtime | 26 |
| typeorm | 1.1.4 | npm | runtime | 24 |
| @duckdb/duckdb-wasm | 1.32.0 | npm | runtime | 22 |
| jsonwebtoken | 9.0.3 | npm | runtime | 15 |
| pg | 8.23.1 | npm | runtime | 14 |
| jwks-client | 2.1.0 | npm | runtime | 13 |
| @duckdb/node-api | 1.4.4-r.4 | npm | runtime | 8 |
| fast-xml-parser | 5.12.1 | npm | runtime | 8 |
| xmlbuilder2 | 4.0.3 | npm | runtime | 7 |
| morgan | 1.12.1 | npm | runtime | 6 |
| @sap/cds | 10.2.1 | npm | runtime | 5 |
| bpmn-moddle | 8.1.0 | npm | runtime | 5 |
| @sap-cloud-sdk/odata-v4 | 4.10.0 | npm | runtime | 4 |
| prom-client | 15.1.3 | npm | runtime | 4 |
| @cap-js/postgres | 3.1.3 | npm | runtime | 2 |
| @sap-cloud-sdk/util | 4.10.0 | npm | runtime | 2 |
| better-sqlite3 | 13.2.0 | npm | runtime | 2 |
| chart.js | 4.6.2 | npm | runtime | 2 |
| cors | 2.8.6 | npm | runtime | 2 |
| express-rate-limit | 8.7.5 | npm | runtime | 2 |
| js-yaml | 5.5.0 | npm | runtime | 2 |
| @cap-js/sqlite | 3.1.3 | npm | runtime | 1 |
| @oclif/plugin-help | 6.3.0 | npm | runtime | 1 |
| commander | 15.1.0 | npm | runtime | 1 |
| dotenv | 18.0.10 | npm | runtime | 1 |
| helmet | 8.3.0 | npm | runtime | 1 |
| node-cron | 4.6.0 | npm | runtime | 1 |
| reflect-metadata | 0.2.2 | npm | runtime | 1 |

### finance-tools · education @ edu-2026.12.16

26 direct, 62 transitive, 88 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| yfinance | 1.8.0 | pypi | runtime | 9 |
| great-tables | 0.21.0 | pypi | runtime | 8 |
| anthropic | 2.20.0 | pypi | runtime | 3 |
| cyclopts | 5.7.5 | pypi | runtime | 3 |
| fastapi | 0.168.0 | pypi | runtime | 3 |
| pytest | 9.2.0 | pypi | runtime | 3 |
| hypothesis | 6.173.2 | pypi | runtime | 2 |
| pdfplumber | 0.11.11 | pypi | runtime | 2 |
| playwright | 1.66.0 | pypi | runtime | 2 |
| polars | 2.2.0 | pypi | runtime | 2 |
| pydantic-settings | 2.16.4 | pypi | runtime | 2 |
| python-pptx | 1.0.2 | pypi | runtime | 2 |
| textual | 8.2.8 | pypi | runtime | 2 |
| uvicorn | 0.56.0 | pypi | runtime | 2 |
| css-inline | 0.27.0 | pypi | runtime | 1 |
| defusedxml | 0.7.1 | pypi | runtime | 1 |
| duckdb | 2.0.1 | pypi | runtime | 1 |
| pyarrow | 26.0.1 | pypi | runtime | 1 |
| structlog | 26.1.0 | pypi | runtime | 1 |
| tomli-w | 1.2.0 | pypi | runtime | 1 |
| beautifulsoup4 | 4.15.0 | pypi | runtime | 0 |
| httpx2 | 2.18.1 | pypi | runtime | 0 |
| pandas | 3.1.2 | pypi | runtime | 0 |
| pdfminer-six | 20260107 | pypi | runtime | 0 |
| pydantic | 2.14.4 | pypi | runtime | 0 |
| rich | 15.0.0 | pypi | runtime | 0 |

### finance-tools · finance @ 2026.12.14

No dependency graph in its SBOM: 336 components in all.

### my-svelte-app @ 2026.12.09

33 direct, 460 transitive, 493 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| mermaid | 12.3.0 | npm | dev | 114 |
| yahoo-finance2 | 4.0.6 | npm | runtime | 98 |
| @sveltejs/adapter-vercel | 7.0.5 | npm | dev | 26 |
| typedoc | 0.28.20 | npm | dev | 18 |
| eslint-plugin-svelte | 3.24.1 | npm | dev | 14 |
| typescript-eslint | 8.73.0 | npm | dev | 12 |
| svelte-check | 4.7.7 | npm | dev | 6 |
| pdf-lib | 1.17.1 | npm | runtime | 5 |
| @axe-core/playwright | 4.14.0 | npm | dev | 2 |
| @playwright/test | 1.65.1 | npm | dev | 2 |
| @eslint/js | 10.0.1 | npm | dev | 1 |
| @fontsource-variable/public-sans | 5.3.0 | npm | runtime | 1 |
| @fontsource/ibm-plex-mono | 5.3.0 | npm | runtime | 1 |
| @vercel/analytics | 2.0.1 | npm | runtime | 1 |
| @vercel/speed-insights | 2.1.1 | npm | runtime | 1 |
| effect | 4.1.5 | npm | runtime | 1 |
| eslint-config-prettier | 10.1.8 | npm | dev | 1 |
| globals | 17.14.0 | npm | dev | 1 |
| marked | 18.2.1 | npm | dev | 1 |
| oauth4webapi | 3.8.9 | npm | runtime | 1 |
| prettier-plugin-svelte | 4.1.1 | npm | dev | 1 |
| unpdf | 2.2.3 | npm | runtime | 1 |
| xlsx | 0.20.3 | npm | runtime | 1 |
| @sveltejs/kit | 3.5.0 | npm | dev | 0 |
| @sveltejs/vite-plugin-svelte | 7.3.1 | npm | dev | 0 |
| @types/node | 24.19.2 | npm | dev | 0 |
| @vitest/coverage-v8 | 5.0.5 | npm | dev | 0 |
| eslint | 10.15.0 | npm | dev | 0 |
| prettier | 3.10.1 | npm | dev | 0 |
| svelte | 5.60.0 | npm | dev | 0 |
| typescript | 6.0.3 | npm | dev | 0 |
| vite | 8.3.5 | npm | dev | 0 |
| vitest | 5.0.5 | npm | dev | 0 |

### businessglossary @ v0.1.8

3 direct, 6 transitive, 9 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| pydantic | 2.14.4 | pypi | runtime | 0 |
| pyyaml | 6.0.4 | pypi | runtime | 0 |
| reportlab | 5.1.3 | pypi | runtime | 0 |

### design-tokens @ v0.1.1

0 direct, 0 transitive, 0 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|

## Version drift

| | Package | cap-tools | finance-tools · education | my-svelte-app | businessglossary | design-tokens |
|---|---|---|---|---|---|---|
| | pydantic (pypi) | | 2.14.4 | | 2.14.4 | |

### Several versions in one artifact

- **cap-tools**: @colors/colors (npm) 1.6.0, 1.6.1; @types/node (npm) 14.18.63, 20.19.43; ansi-regex (npm) 5.0.1, 6.6.0; ansi-styles (npm) 4.3.0, 6.2.3; ansis (npm) 3.17.0, 4.5.0; archiver-utils (npm) 2.1.0, 3.0.4; argparse (npm) 2.0.1, 3.0.4; array-back (npm) 3.1.0, 6.2.3; balanced-match (npm) 1.0.2, 4.0.4; brace-expansion (npm) 1.1.22, 2.1.8, 5.1.2; color-convert (npm) 2.0.1, 3.1.3; color-name (npm) 1.1.4, 2.1.1; core-util-is (npm) 1.0.2, 1.0.3; debug (npm) 2.6.9, 4.4.3; emoji-regex (npm) 10.6.0, 8.0.0; is-stream (npm) 2.0.1, 4.0.1; isarray (npm) 1.0.0, 2.0.5; js-yaml (npm) 4.3.2, 5.5.0; lowercase-keys (npm) 3.0.0, 4.0.1; mime-db (npm) 1.52.0, 1.54.0; mime-types (npm) 2.1.35, 3.0.2; minimatch (npm) 10.2.6, 3.1.5, 5.1.9; ms (npm) 2.0.0, 2.1.3; readable-stream (npm) 2.3.8, 3.6.2; safe-buffer (npm) 5.1.2, 5.2.1; string-width (npm) 4.2.3, 7.2.0, 8.3.0; string_decoder (npm) 1.1.1, 1.4.0; strip-ansi (npm) 6.0.1, 7.2.0; supports-color (npm) 7.2.0, 8.1.1; type-fest (npm) 0.21.3, 5.10.0; typical (npm) 4.0.0, 7.3.0; wrap-ansi (npm) 7.0.0, 9.0.2
- **finance-tools · finance**: @types/node (npm) 14.18.63, 20.19.43, 25.9.12; apache-arrow (npm) 17.0.0, 21.2.0; archiver-utils (npm) 2.1.0, 3.0.4; array-back (npm) 3.1.0, 6.2.3; brace-expansion (npm) 1.1.21, 2.1.7; flatbuffers (npm) 24.12.23, 25.9.23; lit-html (npm) 2.8.0, 3.3.3; minimatch (npm) 3.1.5, 5.1.9; pako (npm) 1.0.11, 2.2.0; readable-stream (npm) 2.3.8, 3.6.2; safe-buffer (npm) 5.1.2, 5.2.1; string_decoder (npm) 1.1.1, 1.3.0; typical (npm) 4.0.0, 7.3.0; undici-types (npm) 6.21.0, 7.24.6
- **my-svelte-app**: ajv (npm) 6.15.0, 8.20.0; commander (npm) 15.1.0, 7.2.0; content-type (npm) 1.0.5, 2.1.0; cookie (npm) 0.7.2, 2.0.1; cose-base (npm) 1.0.3, 2.2.0; d3-array (npm) 2.12.1, 3.2.5; d3-path (npm) 1.0.9, 3.1.1; d3-shape (npm) 1.3.7, 3.2.1; eslint-scope (npm) 8.4.0, 9.1.2; eslint-visitor-keys (npm) 3.4.3, 4.2.1, 5.0.1; espree (npm) 10.4.0, 11.2.0; estree-walker (npm) 2.0.2, 3.0.3; globals (npm) 16.5.0, 17.14.0; hookified (npm) 1.15.1, 2.2.0; iconv-lite (npm) 0.6.3, 0.7.3; ignore (npm) 5.3.2, 7.0.16; internmap (npm) 1.0.1, 2.0.3; isexe (npm) 2.0.0, 3.1.5; json-schema-traverse (npm) 0.4.1, 1.0.0; layout-base (npm) 1.0.2, 2.0.1; magic-string (npm) 0.30.21, 1.4.3; marked (npm) 16.4.2, 18.2.1; minimatch (npm) 10.2.6, 11.0.10; obug (npm) 2.2.1, 3.0.0; which (npm) 2.0.2, 4.0.0; yaml (npm) 1.10.3, 2.9.1

## Totals

### cap-tools

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2026.12.08 | 2026-12-09 | 33 | 458 | 491 |

### finance-tools · education

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| edu-2026.12.16 | 2026-12-16 | 26 | 62 | 88 |
| edu-2026.12.06 | 2026-12-06 | _not measured_ | _not measured_ | 88 |

### finance-tools · finance

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2026.12.14 | 2026-12-14 | _not measured_ | _not measured_ | 336 |

### my-svelte-app

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2026.12.09 | 2026-12-09 | 33 | 460 | 493 |

### businessglossary

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| v0.1.8 | 2026-12-18 | 3 | 6 | 9 |
| v0.1.4 | 2026-12-15 | 3 | 6 | 9 |

### design-tokens

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| v0.1.1 | 2026-12-17 | 0 | 0 | 0 |
