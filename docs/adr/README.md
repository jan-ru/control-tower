# Design decisions

One decision per ADR. A changed decision is a new ADR that supersedes the old one, which stays with its status set to
`Superseded by ADR-N`. A change to some points of a decision whose other points stand is a new ADR that amends it: the
old one keeps its status and gains an `Amended` section naming the points and the new ADR. Status is one of
`Proposed`, `Accepted`, `Deprecated` or `Superseded by ADR-N`, and this table lists every ADR with the same status as
its file.

| ADR | Title | Status | File |
|---|---|---|---|
| ADR-0001 | Observe centrally, gate in each repository | Accepted | [0001-observe-centrally-gate-locally.md](0001-observe-centrally-gate-locally.md) |
| ADR-0002 | Collect the metrics by pulling them; repositories do not push | Superseded by ADR-0050 | [0002-pull-metrics-do-not-push.md](0002-pull-metrics-do-not-push.md) |
| ADR-0003 | One metrics format, version 1: what is omitted was not measured | Accepted | [0003-metrics-format-v1.md](0003-metrics-format-v1.md) |
| ADR-0004 | A measurement names what it covers: the repository, one artifact, and its packages | Accepted | [0004-artifact-and-packages.md](0004-artifact-and-packages.md) |
| ADR-0005 | Record how each repository is run: OpenSSF Scorecard results in `security.scorecard` | Accepted | [0005-openssf-scorecard.md](0005-openssf-scorecard.md) |
| ADR-0006 | Show the results as one Markdown page, written by the collector to the history branch | Accepted | [0006-markdown-report.md](0006-markdown-report.md) |
| ADR-0007 | Show each repository's release status: the latest release per artifact, its age and the commits since | Accepted | [0007-release-status.md](0007-release-status.md) |
| ADR-0008 | Keep each release's advisories current: the collector looks up the release's SBOM in OSV on every run | Superseded by ADR-0037 | [0008-current-advisories.md](0008-current-advisories.md) |
| ADR-0009 | Run Scorecard's command-line tool in each release run, against the repository as it is then | Accepted | [0009-scorecard-cli-in-the-release-run.md](0009-scorecard-cli-in-the-release-run.md) |
| ADR-0010 | Show delivery performance per artifact, computed from its releases: frequency, lead time and fix releases | Accepted | [0010-delivery-performance.md](0010-delivery-performance.md) |
| ADR-0011 | Scan for secrets with gitleaks: a gate on each pull request's commits, and a count over the tag's tree | Accepted | [0011-secret-scanning.md](0011-secret-scanning.md) |
| ADR-0012 | Keep the repositories' settings and shared files as code here, with Alchemy for the settings | Accepted | [0012-github-config-as-code.md](0012-github-config-as-code.md) |
| ADR-0013 | Show a repository's recorded "not affected" analysis beside the advisory, from VEX in the release's SBOM | Accepted | [0013-recorded-not-affected-analyses.md](0013-recorded-not-affected-analyses.md) |
| ADR-0014 | Where OSV's range for a GitHub advisory is open, the range GitHub states decides for an npm version | Accepted | [0014-github-stated-range.md](0014-github-stated-range.md) |
| ADR-0015 | Show how the repositories depend on each other as one graph, found in their files where it can be | Accepted | [0015-dependency-graph.md](0015-dependency-graph.md) |
| ADR-0016 | Each repository lists its features in `features.toml`, owning every file, and each spec statement cites its test by a language-agnostic id | Accepted | [0016-feature-registry.md](0016-feature-registry.md) |
| ADR-0017 | Index every repository's workspaces, packages, modules, features, specs and tests in one JSON file | Superseded by ADR-0019 | [0017-cross-repo-index.md](0017-cross-repo-index.md) |
| ADR-0018 | Read the index with `ct`, a Python command line with `--json` on every command | Accepted | [0018-ct-cli.md](0018-ct-cli.md) |
| ADR-0019 | The index lists only the tests no spec cites, grouped by file | Superseded by ADR-0035 | [0019-index-lists-only-uncited-tests.md](0019-index-lists-only-uncited-tests.md) |
| ADR-0020 | One ruleset, declared in github-config, protects every repository's default branch | Accepted | [0020-one-ruleset-on-every-default-branch.md](0020-one-ruleset-on-every-default-branch.md) |
| ADR-0021 | Browse the index in a static page that ports `ct`'s views to JavaScript and reads `index.json` as it is | Proposed | [0021-static-browser.md](0021-static-browser.md) |
| ADR-0022 | The index lists each repository's decision records, and a feature names the ones that shaped it | Accepted | [0022-decisions-in-the-index.md](0022-decisions-in-the-index.md) |
| ADR-0023 | `ct` and the browser show what changed between two versions of the index, by meaning | Accepted | [0023-changes-between-two-indexes.md](0023-changes-between-two-indexes.md) |
| ADR-0024 | A feature may be marked a first cut, which has no spec by design and is not a gap | Accepted | [0024-first-cut-features.md](0024-first-cut-features.md) |
| ADR-0025 | Python for CI and the command line; JavaScript only in the browser, TypeScript only in github-config | Accepted | [0025-python-for-ci-and-cli-typescript-for-browser-and-github.md](0025-python-for-ci-and-cli-typescript-for-browser-and-github.md) |
| ADR-0026 | Architecture, domain, value and planning are views over the same features, each kept where it is maintained, and drawn together in ArchiMate | Accepted | [0026-views-over-features.md](0026-views-over-features.md) |
| ADR-0027 | Business processes are a hierarchy, drawn in BPMN, automated by features and observed in an event log | Accepted | [0027-processes-bpmn-and-event-logs.md](0027-processes-bpmn-and-event-logs.md) |
| ADR-0028 | control-tower is one part of a quality loop with three circuits, and the measurement circuit reports what got worse | Accepted | [0028-the-quality-loop.md](0028-the-quality-loop.md) |
| ADR-0029 | All company data is Confidential and lives outside the repositories, in a data store with one directory per company | Accepted | [0029-company-data-is-confidential-and-lives-in-a-store-per-company.md](0029-company-data-is-confidential-and-lives-in-a-store-per-company.md) |
| ADR-0030 | The owner governs through several views of one model, each for one concern; information flows into a view only from its own class or a lower one | Accepted | [0030-several-views-of-one-model.md](0030-several-views-of-one-model.md) |
| ADR-0031 | ITIL 4 is the reference for the system's management practices, and service continuity is the first practice added | Accepted | [0031-itil-4-is-the-reference-for-the-practices.md](0031-itil-4-is-the-reference-for-the-practices.md) |
| ADR-0032 | The Information Protection Policy is approved as version 1.0 | Accepted | [0032-information-protection-policy-approved.md](0032-information-protection-policy-approved.md) |
| ADR-0033 | A Service Level Policy sets measured targets for a catalogue of three services, within what one owner can keep | Accepted | [0033-a-service-level-policy-with-a-catalogue-of-three-services.md](0033-a-service-level-policy-with-a-catalogue-of-three-services.md) |
| ADR-0034 | The off-site backup reads its secrets from the owner's macOS login Keychain, and runs weekly or daily as its config sets | Accepted | [0034-the-offsite-backups-secrets-and-frequency.md](0034-the-offsite-backups-secrets-and-frequency.md) |
| ADR-0035 | The index counts each repository's size as non-blank lines of code without tests | Accepted | [0035-size-is-lines-of-code-without-tests.md](0035-size-is-lines-of-code-without-tests.md) |
| ADR-0036 | The history branch keeps at least a year, not exactly a year | Superseded by ADR-0050 | [0036-history-kept-at-least-a-year.md](0036-history-kept-at-least-a-year.md) |
| ADR-0037 | The direct dependencies and their footprint come from each release SBOM's dependency graph, and a list of its components is stored | Accepted | [0037-direct-dependencies-from-the-sboms-graph.md](0037-direct-dependencies-from-the-sboms-graph.md) |
| ADR-0038 | Every repository runs one released checker for the feature registry, a composite action tagged by date, with a ratchet on untested statements | Accepted | [0038-one-released-checker.md](0038-one-released-checker.md) |
| ADR-0039 | Where each repository deploys is declared in dependencies.toml with the workflow that does it, and drawn in the report's dependency graph | Proposed | [0039-deploy-targets.md](0039-deploy-targets.md) |
| ADR-0040 | Every release carries an overview PDF from one released generator here, fed by the repository's own files and one curated file, printed from HTML by Chromium | Accepted | [0040-one-release-overview.md](0040-one-release-overview.md) |
| ADR-0041 | The business is modelled in ArchiMate by a-bos, as a source; control-tower's ArchiMate export draws the software and names the business by id | Accepted | [0041-the-business-is-modelled-by-a-bos.md](0041-the-business-is-modelled-by-a-bos.md) |
| ADR-0042 | A repository's own overview may stay beside the shared one | Accepted | [0042-an-own-overview-may-stay-beside-the-shared-one.md](0042-an-own-overview-may-stay-beside-the-shared-one.md) |
| ADR-0043 | The top of the capability map is a-bos's, as Capability elements of its ArchiMate model; repositories still declare their own capabilities and link up to it by id | Accepted | [0043-the-top-of-the-capability-map-is-a-bos.md](0043-the-top-of-the-capability-map-is-a-bos.md) |
| ADR-0044 | `finance-courses` is a cache of Brightspace and is not backed up off the machine | Proposed | [0044-finance-courses-is-not-backed-up-off-the-machine.md](0044-finance-courses-is-not-backed-up-off-the-machine.md) |
| ADR-0045 | Every repository's AGENTS.md carries the shared rules, generated from one policy here | Accepted | [0045-every-agents-md-carries-the-shared-rules.md](0045-every-agents-md-carries-the-shared-rules.md) |
| ADR-0046 | Every repository's README follows one standard, reported centrally by check-live, with today's shortfalls as the baseline | Accepted | [0046-one-standard-for-every-readme.md](0046-one-standard-for-every-readme.md) |
| ADR-0047 | The documents are published as a site, built with Great Docs for each release and deployed by infra | Accepted | [0047-the-documents-as-a-site.md](0047-the-documents-as-a-site.md) |
| ADR-0048 | One public front door at jrmuller.nl links to every app and shows its latest release and last daily check | Accepted | [0048-one-front-door.md](0048-one-front-door.md) |
| ADR-0049 | Advisories against development tools are counted apart from the product's, where a source says so | Accepted | [0049-development-tools-apart.md](0049-development-tools-apart.md) |
| ADR-0050 | Each repository reports for itself, and one app behind a login brings the reports together | Accepted | [0050-each-repository-reports-for-itself.md](0050-each-repository-reports-for-itself.md) |
| ADR-0051 | The report format, version 1: one closed file per repository per day, built field by field | Accepted | [0051-the-report-format-version-1.md](0051-the-report-format-version-1.md) |
| ADR-0052 | The receiver and the report app: two Workers with one database, built here and deployed by infra | Accepted | [0052-the-receiver-and-the-report-app.md](0052-the-receiver-and-the-report-app.md) |
| ADR-0053 | Four shared rules for agents: on merging, committing, checking and deleting | Accepted | [0053-shared-rules-for-merging-committing-checking-and-deleting.md](0053-shared-rules-for-merging-committing-checking-and-deleting.md) |
| ADR-0054 | The traffic is counted by Cloudflare, read every hour by a third Worker, which warns by email | Accepted | [0054-traffic-counts-and-warnings.md](0054-traffic-counts-and-warnings.md) |
| ADR-0055 | The same six figures and the same groups of gates for every repository, worked out by the report app | Accepted | [0055-the-same-figures-for-every-repository.md](0055-the-same-figures-for-every-repository.md) |
