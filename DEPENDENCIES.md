# Third-party dependencies

Generated 2027-01-02 09:51 UTC

<sub>Read from each latest release's `sbom.cdx.json` and its dependency graph (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md). Footprint: the components a direct dependency alone brings in, itself included, which leave the artifact with it. A footprint of 0 means another direct dependency also brings it in. Development tools are left out for cap-tools (docs/adr/0049-development-tools-apart.md). This page is shown, never flagged: drift and size are input for decisions, not failures.</sub>

## Direct dependencies

### cap-tools @ 2026.12.30

30 direct, 277 transitive, 307 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| typeorm | 1.1.4 | npm | runtime | 40 |
| @sap-cloud-sdk/http-client | 4.10.0 | npm | runtime | 33 |
| @oclif/core | 4.14.0 | npm | runtime | 27 |
| @duckdb/duckdb-wasm | 1.32.0 | npm | runtime | 22 |
| fast-xml-parser | 5.12.1 | npm | runtime | 8 |
| xmlbuilder2 | 4.0.3 | npm | runtime | 7 |
| morgan | 1.12.1 | npm | runtime | 6 |
| bpmn-moddle | 8.1.0 | npm | runtime | 5 |
| prom-client | 15.1.3 | npm | runtime | 4 |
| better-sqlite3 | 13.2.0 | npm | runtime | 2 |
| chart.js | 4.6.2 | npm | runtime | 2 |
| cors | 2.8.6 | npm | runtime | 2 |
| express-rate-limit | 8.7.5 | npm | runtime | 2 |
| js-yaml | 5.5.0 | npm | runtime | 2 |
| @cap-js/postgres | 3.1.3 | npm | runtime | 1 |
| @cap-js/sqlite | 3.1.3 | npm | runtime | 1 |
| @cap-tools/duckdb | 0.1.0 | npm | runtime | 1 |
| @cap-tools/logger | 0.1.0 | npm | runtime | 1 |
| @cap-tools/middleware | 0.1.0 | npm | runtime | 1 |
| @sap-tools/analytics-core | 1.0.0 | npm | runtime | 1 |
| commander | 15.1.0 | npm | runtime | 1 |
| dotenv | 18.0.10 | npm | runtime | 1 |
| helmet | 8.3.0 | npm | runtime | 1 |
| node-cron | 4.6.0 | npm | runtime | 1 |
| @sap/cds | 10.2.2 | npm | runtime | 0 |
| express | 5.3.0 | npm | runtime | 0 |
| jsonwebtoken | 9.0.3 | npm | runtime | 0 |
| pg | 8.23.1 | npm | runtime | 0 |
| reflect-metadata | 0.2.2 | npm | runtime | 0 |
| winston | 3.19.0 | npm | runtime | 0 |

### finance-tools · education @ edu-2026.12.29

26 direct, 62 transitive, 88 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| yfinance | 1.9.0 | pypi | runtime | 9 |
| great-tables | 0.21.0 | pypi | runtime | 8 |
| anthropic | 2.24.0 | pypi | runtime | 3 |
| cyclopts | 5.8.1 | pypi | runtime | 3 |
| fastapi | 0.168.4 | pypi | runtime | 3 |
| pytest | 9.2.0 | pypi | runtime | 3 |
| hypothesis | 6.177.3 | pypi | runtime | 2 |
| pdfplumber | 0.11.11 | pypi | runtime | 2 |
| playwright | 1.66.1 | pypi | runtime | 2 |
| polars | 2.2.0 | pypi | runtime | 2 |
| pydantic-settings | 2.16.4 | pypi | runtime | 2 |
| python-pptx | 1.0.2 | pypi | runtime | 2 |
| textual | 8.2.8 | pypi | runtime | 2 |
| uvicorn | 0.58.0 | pypi | runtime | 2 |
| css-inline | 1.0.0 | pypi | runtime | 1 |
| defusedxml | 0.7.1 | pypi | runtime | 1 |
| duckdb | 2.0.1 | pypi | runtime | 1 |
| pyarrow | 27.0.0 | pypi | runtime | 1 |
| structlog | 26.1.0 | pypi | runtime | 1 |
| tomli-w | 1.2.0 | pypi | runtime | 1 |
| beautifulsoup4 | 4.15.0 | pypi | runtime | 0 |
| httpx2 | 2.18.1 | pypi | runtime | 0 |
| pandas | 3.1.2 | pypi | runtime | 0 |
| pdfminer-six | 20260107 | pypi | runtime | 0 |
| pydantic | 2.14.4 | pypi | runtime | 0 |
| rich | 15.0.0 | pypi | runtime | 0 |

### finance-tools · finance @ 2026.12.27

50 direct, 277 transitive, 327 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| exceljs | 4.4.0 | npm | runtime | 85 |
| jspdf | 4.2.1 | npm | runtime | 22 |
| nicegui | 4.2.0 | pypi | runtime | 14 |
| @ui5/webcomponents | 2.29.0 | npm | runtime | 13 |
| great-tables | 0.21.0 | pypi | runtime | 5 |
| nautilus-trader | 1.231.0 | pypi | runtime | 5 |
| lit | 3.3.3 | npm | runtime | 4 |
| openbb-ecb | 2.0.0 | pypi | runtime | 4 |
| pdfplumber | 0.11.11 | pypi | runtime | 4 |
| yfinance | 1.9.0 | pypi | runtime | 4 |
| cyclopts | 5.8.1 | pypi | runtime | 3 |
| pytest | 9.2.0 | pypi | runtime | 3 |
| beancount | 3.2.3 | pypi | runtime | 2 |
| fpdf2 | 2.9.0 | pypi | runtime | 2 |
| lightweight-charts | 5.4.0 | npm | runtime | 2 |
| openpyxl | 3.1.5 | pypi | runtime | 2 |
| plotly | 7.2.0 | pypi | runtime | 2 |
| polars | 2.2.0 | pypi | runtime | 2 |
| prometheus-fastapi-instrumentator | 8.1.1 | pypi | runtime | 2 |
| textual | 8.2.8 | pypi | runtime | 2 |
| @duckdb/duckdb-wasm | 1.32.0 | npm | runtime | 1 |
| @ironcalc/wasm | 0.9.1 | npm | runtime | 1 |
| connectorx | 0.4.6 | pypi | runtime | 1 |
| dbt-duckdb | 1.12.0 | pypi | runtime | 1 |
| fastexcel | 0.22.0 | pypi | runtime | 1 |
| golden-layout | 2.6.0 | npm | runtime | 1 |
| hypothesis | 6.177.3 | pypi | runtime | 1 |
| openbb-economy | 2.0.0 | pypi | runtime | 1 |
| pydantic-settings | 2.16.4 | pypi | runtime | 1 |
| reportlab | 5.1.3 | pypi | runtime | 1 |
| ruamel-yaml | 0.19.1 | pypi | runtime | 1 |
| rxjs | 7.8.2 | npm | runtime | 1 |
| structlog | 26.1.0 | pypi | runtime | 1 |
| xlsxwriter | 3.3.7 | pypi | runtime | 1 |
| zod | 4.6.7 | npm | runtime | 1 |
| apache-arrow | 17.0.0 | npm | runtime | 0 |
| dbt-core | 1.12.8 | pypi | runtime | 0 |
| defusedxml | 0.7.1 | pypi | runtime | 0 |
| duckdb | 2.0.1 | pypi | runtime | 0 |
| fastapi | 0.168.4 | pypi | runtime | 0 |
| httpx2 | 2.18.1 | pypi | runtime | 0 |
| openbb-core | 2.0.1 | pypi | runtime | 0 |
| pandas | 3.1.2 | pypi | runtime | 0 |
| pyarrow | 27.0.0 | pypi | runtime | 0 |
| pydantic | 2.14.4 | pypi | runtime | 0 |
| pydantic-core | 2.50.5 | pypi | runtime | 0 |
| rich | 15.0.0 | pypi | runtime | 0 |
| tzdata | 2026.6 | pypi | runtime | 0 |
| uvicorn | 0.58.0 | pypi | runtime | 0 |
| websockets | 17.4 | pypi | runtime | 0 |

### my-svelte-app @ 2027.01.01

34 direct, 533 transitive, 567 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| mermaid | 12.3.0 | npm | dev | 113 |
| yahoo-finance2 | 4.0.6 | npm | runtime | 97 |
| knip | 6.56.0 | npm | dev | 58 |
| @sveltejs/adapter-vercel | 7.0.5 | npm | dev | 26 |
| typedoc | 0.28.20 | npm | dev | 19 |
| eslint-plugin-svelte | 3.24.1 | npm | dev | 15 |
| typescript-eslint | 8.73.0 | npm | dev | 12 |
| @biomejs/biome | 2.6.11 | npm | dev | 11 |
| svelte-check | 4.7.7 | npm | dev | 6 |
| pdf-lib | 1.17.1 | npm | runtime | 5 |
| @axe-core/playwright | 4.14.0 | npm | dev | 2 |
| @playwright/test | 1.65.1 | npm | dev | 2 |
| @eslint/js | 10.0.1 | npm | dev | 1 |
| @fontsource-variable/public-sans | 5.3.0 | npm | runtime | 1 |
| @fontsource/ibm-plex-mono | 5.3.0 | npm | runtime | 1 |
| @jan-ru/design-tokens | 0.1.1 | npm | dev | 1 |
| @vercel/analytics | 2.0.1 | npm | runtime | 1 |
| @vercel/speed-insights | 2.1.1 | npm | runtime | 1 |
| effect | 4.2.0 | npm | runtime | 1 |
| eslint-config-prettier | 10.1.8 | npm | dev | 1 |
| globals | 17.14.0 | npm | dev | 1 |
| marked | 18.2.1 | npm | dev | 1 |
| oauth4webapi | 3.8.9 | npm | runtime | 1 |
| unpdf | 2.2.3 | npm | runtime | 1 |
| xlsx | 0.20.3 | npm | runtime | 1 |
| @sveltejs/kit | 3.5.0 | npm | dev | 0 |
| @sveltejs/vite-plugin-svelte | 7.3.1 | npm | dev | 0 |
| @types/node | 26.6.12 | npm | dev | 0 |
| @vitest/coverage-v8 | 5.0.5 | npm | dev | 0 |
| eslint | 10.15.0 | npm | dev | 0 |
| svelte | 5.60.0 | npm | dev | 0 |
| typescript | 6.0.3 | npm | dev | 0 |
| vite | 8.4.3 | npm | dev | 0 |
| vitest | 5.0.5 | npm | dev | 0 |

### businessglossary @ v0.1.13

3 direct, 6 transitive, 9 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| pydantic | 2.14.4 | pypi | runtime | 0 |
| pyyaml | 6.0.5 | pypi | runtime | 0 |
| reportlab | 5.1.3 | pypi | runtime | 0 |

### design-tokens @ v0.2.0

0 direct, 0 transitive, 0 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|

### infra @ 2027.01.05

11 direct, 258 transitive, 269 in all.

| Package | Version | Ecosystem | Scope | Footprint |
|---|---|---|---|---|
| @alchemy.run/rivet | 2.0.0-beta.88 | npm | dev | 111 |
| @alchemy.run/cloudflare | 2.0.0-beta.88 | npm | dev | 67 |
| @effect/ui-opentui | 4.2.0 | npm | runtime | 1 |
| @alchemy.run/docker | 2.0.0-beta.88 | npm | dev | 0 |
| @alchemy.run/hetzner | 2.0.0-beta.88 | npm | dev | 0 |
| @effect/platform-node | 4.2.0 | npm | runtime | 0 |
| @opentui/core | 0.9.19 | npm | runtime | 0 |
| @types/node | 26.6.12 | npm | runtime | 0 |
| alchemy | 2.0.0-beta.88 | npm | dev | 0 |
| effect | 4.2.0 | npm | runtime | 0 |
| typescript | 7.1.2 | npm | runtime | 0 |

## Version drift

| | Package | cap-tools | finance-tools · education | finance-tools · finance | my-svelte-app | businessglossary | design-tokens | infra |
|---|---|---|---|---|---|---|---|---|
| ⚠ | typescript (npm) | | | | 6.0.3 | | | 7.1.2 |
| | @duckdb/duckdb-wasm (npm) | 1.32.0 | | 1.32.0 | | | | |
| | @types/node (npm) | | | | 26.6.12 | | | 26.6.12 |
| | cyclopts (pypi) | | 5.8.1 | 5.8.1 | | | | |
| | defusedxml (pypi) | | 0.7.1 | 0.7.1 | | | | |
| | duckdb (pypi) | | 2.0.1 | 2.0.1 | | | | |
| | effect (npm) | | | | 4.2.0 | | | 4.2.0 |
| | fastapi (pypi) | | 0.168.4 | 0.168.4 | | | | |
| | great-tables (pypi) | | 0.21.0 | 0.21.0 | | | | |
| | httpx2 (pypi) | | 2.18.1 | 2.18.1 | | | | |
| | hypothesis (pypi) | | 6.177.3 | 6.177.3 | | | | |
| | pandas (pypi) | | 3.1.2 | 3.1.2 | | | | |
| | pdfplumber (pypi) | | 0.11.11 | 0.11.11 | | | | |
| | polars (pypi) | | 2.2.0 | 2.2.0 | | | | |
| | pyarrow (pypi) | | 27.0.0 | 27.0.0 | | | | |
| | pydantic (pypi) | | 2.14.4 | 2.14.4 | | 2.14.4 | | |
| | pydantic-settings (pypi) | | 2.16.4 | 2.16.4 | | | | |
| | pytest (pypi) | | 9.2.0 | 9.2.0 | | | | |
| | reportlab (pypi) | | | 5.1.3 | | 5.1.3 | | |
| | rich (pypi) | | 15.0.0 | 15.0.0 | | | | |
| | structlog (pypi) | | 26.1.0 | 26.1.0 | | | | |
| | textual (pypi) | | 8.2.8 | 8.2.8 | | | | |
| | uvicorn (pypi) | | 0.58.0 | 0.58.0 | | | | |
| | yfinance (pypi) | | 1.9.0 | 1.9.0 | | | | |

### Several versions in one artifact

- **cap-tools**: @colors/colors (npm) 1.6.0, 1.6.1; @types/node (npm) 20.19.43, 24.19.5; ansi-regex (npm) 5.0.1, 6.6.0; ansi-styles (npm) 4.3.0, 6.2.3; ansis (npm) 3.17.0, 4.5.0; argparse (npm) 2.0.1, 3.0.4; array-back (npm) 3.1.0, 6.2.3; color-convert (npm) 2.0.1, 3.1.3; color-name (npm) 1.1.4, 2.1.1; debug (npm) 2.6.9, 4.4.3; emoji-regex (npm) 10.6.0, 8.0.0; js-yaml (npm) 4.3.2, 5.5.0; mime-db (npm) 1.52.0, 1.54.0; mime-types (npm) 2.1.35, 3.0.2; ms (npm) 2.0.0, 2.1.3; safe-buffer (npm) 5.1.2, 5.2.1; string-width (npm) 4.2.3, 7.2.0, 8.3.0; strip-ansi (npm) 6.0.1, 7.2.0; supports-color (npm) 7.2.0, 8.1.1; typical (npm) 4.0.0, 7.3.0; undici-types (npm) 6.21.0, 7.24.6; wrap-ansi (npm) 7.0.0, 9.0.2
- **finance-tools · finance**: @types/node (npm) 14.18.63, 20.19.43; archiver-utils (npm) 2.1.0, 3.0.4; array-back (npm) 3.1.0, 6.2.3; brace-expansion (npm) 1.1.21, 2.1.7; lit-html (npm) 2.8.0, 3.3.3; minimatch (npm) 3.1.5, 5.1.9; pako (npm) 1.0.11, 2.2.0; readable-stream (npm) 2.3.8, 3.6.2; safe-buffer (npm) 5.1.2, 5.2.1; string_decoder (npm) 1.1.1, 1.3.0; typical (npm) 4.0.0, 7.3.0
- **my-svelte-app**: @oxc-project/types (npm) 0.161.0, 0.162.0; ajv (npm) 6.15.0, 8.20.0; brace-expansion (npm) 5.0.12, 5.1.6; commander (npm) 15.1.0, 7.2.0; content-type (npm) 1.0.5, 2.1.0; cookie (npm) 0.7.2, 2.0.1; cose-base (npm) 1.0.3, 2.2.0; d3-array (npm) 2.12.1, 3.2.5; d3-path (npm) 1.0.9, 3.1.1; d3-shape (npm) 1.3.7, 3.2.1; eslint-scope (npm) 8.4.0, 9.1.2; eslint-visitor-keys (npm) 3.4.3, 4.2.1, 5.0.1; espree (npm) 10.4.0, 11.2.0; estree-walker (npm) 2.0.2, 3.0.3; globals (npm) 16.5.0, 17.14.0; hookified (npm) 1.15.1, 2.2.0; iconv-lite (npm) 0.6.3, 0.7.3; ignore (npm) 5.3.2, 7.0.16; internmap (npm) 1.0.1, 2.0.3; isexe (npm) 2.0.0, 3.1.5; json-schema-traverse (npm) 0.4.1, 1.0.0; layout-base (npm) 1.0.2, 2.0.1; magic-string (npm) 0.30.21, 1.4.3; marked (npm) 16.4.2, 18.2.1; minimatch (npm) 10.2.6, 11.0.31; obug (npm) 2.2.1, 3.0.0; postcss (npm) 8.5.31, 8.5.35; source-map-js (npm) 1.2.2, 1.3.0; tslib (npm) 1.14.1, 2.9.1; which (npm) 2.0.2, 4.0.0; yaml (npm) 1.10.3, 2.9.1
- **infra**: string-width (npm) 7.2.0, 8.3.0

## Totals

### cap-tools

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2026.12.30 | 2026-12-30 | 30 | 277 | 307 |
| 2026.12.28 | 2026-12-27 | 30 | 277 | 307 |
| 2026.12.26 | 2026-12-26 | 30 | 277 | 307 |
| 2026.12.18 | 2026-12-18 | 30 | 277 | 307 |
| 2026.12.08 | 2026-12-09 | 33 | 458 | 491 |

### finance-tools · education

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| edu-2026.12.29 | 2026-12-29 | 26 | 62 | 88 |
| edu-2026.12.16 | 2026-12-16 | 26 | 62 | 88 |
| edu-2026.12.06 | 2026-12-06 | _not measured_ | _not measured_ | 88 |

### finance-tools · finance

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2026.12.27 | 2026-12-27 | 50 | 277 | 327 |
| 2026.12.25 | 2026-12-25 | 50 | 277 | 327 |
| 2026.12.14 | 2026-12-14 | _not measured_ | _not measured_ | 336 |

### my-svelte-app

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2027.01.01 | 2027-01-01 | 34 | 533 | 567 |
| 2026.12.29 | 2026-12-29 | 34 | 532 | 566 |
| 2026.12.18 | 2026-12-18 | 34 | 532 | 566 |
| 2026.12.09 | 2026-12-09 | 33 | 460 | 493 |

### businessglossary

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| v0.1.13 | 2026-12-27 | 3 | 6 | 9 |
| v0.1.11 | 2026-12-26 | 3 | 6 | 9 |
| v0.1.10 | 2026-12-25 | 3 | 6 | 9 |
| v0.1.8 | 2026-12-18 | 3 | 6 | 9 |
| v0.1.4 | 2026-12-15 | 3 | 6 | 9 |

### design-tokens

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| v0.2.0 | 2026-12-27 | 0 | 0 | 0 |
| v0.1.1 | 2026-12-17 | 0 | 0 | 0 |

### infra

| Tag | Published | Direct | Transitive | All |
|---|---|---|---|---|
| 2027.01.05 | 2027-01-02 | 11 | 258 | 269 |
| 2027.01.04 | 2027-01-01 | 11 | 258 | 269 |
| 2027.01.03 | 2026-12-31 | 11 | 238 | 249 |
| 2027.01.01 | 2026-12-30 | 11 | 238 | 249 |
| 2026.12.31 | 2026-12-28 | 11 | 238 | 249 |
| 2026.12.30 | 2026-12-27 | 11 | 238 | 249 |
| 2026.12.28 | 2026-12-26 | 9 | 226 | 235 |
| 2026.12.25 | 2026-12-25 | 9 | 226 | 235 |
| 2026.12.18 | 2026-12-18 | 9 | 226 | 235 |
