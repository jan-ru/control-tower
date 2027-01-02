# Changelog

Every pull request adds its entry under `## [Unreleased]`, in the [Keep a Changelog](https://keepachangelog.com)
format. A release renames that heading to the tag; how is in the README's [Releasing](README.md#releasing) section.

## [Unreleased]

### Changed

- **Every repository reports daily** (#232), and the documents say so. The procedure for a repository that joins or leaves
  (version 0.4) says when to add or remove its `report.yml`.
- **The traffic count runs** (#255), since infra deployed it on 2027-01-02. The first count and the first email arrived. The
  specs, the services map and the README say so, and the spec says what was seen in production and what was not yet.

## [2027.01.02] — 2027-01-02

### Added

- **The same figures and groups of gates for every repository** (#259, ADR-0055), in the report app. Six figures are
  expected: tests, coverage, type errors, lint errors, secrets found and the OpenSSF Scorecard. One that is missing
  reads "Expected, not measured" and is a note under Needs attention, also for reports that are already stored. A source
  in `sources.toml` can say with `not_applicable` which figure does not apply, and why; none does yet. A repository's
  page shows its gates in the groups Tests, Types, Lint, Build, Dependencies and Features, with their own names. infra's
  next Deploy report app publishes it.
- **A rule for the names of tokens** (Information Protection Policy, version 1.5, §6): a token is named after the place that
  holds it and its name there, such as `github: infra/production/CLOUDFLARE_API_TOKEN`, also in Bitwarden.
- **The traffic is counted, and an email warns near the limit** (#255, ADR-0054). A third Worker in
  `report-app.tar.gz`, `traffic.js`, reads Cloudflare's own counts every hour. The report app shows them at
  `/traffic`, behind the login: requests and visits per site, requests per Worker, and the use of the limit of 100,000
  requests a day. An email goes out at 50% and at 80%, when the counts were not read for 24 hours (it says which), and
  once to show that the emails arrive. When an email fails, the run ends as failed. It warns and does not block. Totals
  only, kept for 400 days (Information Protection Policy, version 1.4). **infra must deploy the new Worker before
  anything is counted.**

## [2027.01.01] — 2027-01-01

### Added

- **Four shared rules for agents** (#251, ADR-0053), 12 to 15 in `docs/policies/agents.md`: clean up only after a confirmed
  merge, never commit over a failing check, check before stating, and ask before deleting what git cannot bring back. Each
  other repository takes them over in a pull request of its own.
- **A repository's daily report goes to the report app** (#230, ADR-0052): the last step of `repository-report.yml` sends
  `report.json` to the receiver, with GitHub's signed token and no stored key. control-tower is the first. A run started
  by hand on the default branch sends too; a pull request never does. A repository that calls the workflow now also grants
  `id-token: write`. When the report cannot be sent, the run fails.
- **The front door links to the report app** (#240), under Apps and marked `login`. infra's Deploy sites publishes it.

### Changed

- **a-bos-effect is private** (#245), since 2026-12-31. github-config now declares it so; until this change, its next
  deploy would have made the repository public again. `sources.toml` and the READMEs say the same.
- **The demonstration on a-bos-effect is paused** (#245), since 2027-01-01. The Service Level Policy (version 0.2) marks it
  in the catalogue and says what *paused* means: not shown or offered to users, and no targets until the owner resumes it.
  The public pages of my-svelte-app stay.

### Security

- **The daily report's schema checker is held to a list of hashes** (#232): a new or changed release on PyPI can no longer
  run in the job that may ask GitHub for a signed token.

## [2026.12.31] — 2026-12-31

### Added

- **The receiver and the report app** (#230, ADR-0052): `report-app/` holds two small programs for Cloudflare Workers.
  The receiver takes a repository's daily report when GitHub's signed token proves who sent it, and keeps the latest
  one per repository. The app shows all reports behind a login: what needs attention, missing reports, the status of
  each repository, version differences, and a page per repository. A release carries both as `report-app.tar.gz`, for
  jan-ru/infra to deploy, and its SBOM covers both lockfiles. Dependabot proposes updates of the package every week.
  github-config declares the check `report-app` as required, which is not applied yet. **Nothing is deployed yet, and
  nothing is sent yet.**
- **A repository can report on itself** (#229, ADR-0051): the shared workflow `repository-report.yml` makes a repository's
  own daily report with its own read-only token. The page is the summary of the run. Beside it the program makes
  `report.json`, in a closed format that holds no source paths, no names of features or tests and no text of an error. What
  could not be read is named, and the run then fails after writing the page. control-tower reports on itself daily;
  nothing is sent yet (#230).
- **`ct index`** (#229) builds the index of every repository on your own machine, with your own GitHub login, and keeps it
  in `~/.cache/ct`, readable by you only. `ct` reads that one when it is there; `--refresh` fetches the one on `history`.
- **Advisories against development tools, beside the product's** (#222, ADR-0049): for a source with
  `development_apart = true` in `sources.toml` (cap-tools), the report shows them behind the product's count and in a
  list of their own, and flags only a critical one. The product's count and mark leave them out. `DEPENDENCIES.md`
  leaves the development tools out. The report says "not measured" until a cap-tools release lists its development tools
  in its SBOM.

### Changed

- **A report is at most 200 KB** (#230, ADR-0052), where ADR-0051 said 1 MB: a larger `report.json` is not written. The
  receiver has the same limit.
- **The policies allow the private reports** (#228, ADR-0050): the Information Protection Policy (1.3) classes a private
  repository's report and the combined view as Internal, accepts a one-time code by email for them, and keeps weekly
  records for 53 weeks. Cloudflare may hold them (approved third parties, 0.11). The System Control Policy (0.7) says
  who may see which report.
- **Decided: each repository reports for itself** (#226, ADR-0050): every repository makes its own daily report and
  sends it to an app behind a login, which keeps 53 weekly records. It replaces ADR-0002 and ADR-0036. The report itself is
  built (#229), and so is the app (#230), which is not deployed yet. The daily collection runs as before.
- **The report says which components are development tools** (#224): the repository section names how many of a release's
  components they are, and `DEPENDENCIES.md` names the repositories whose development tools it leaves out.
- **The front door is recorded where it runs**: at `https://jrmuller.nl`, on Cloudflare Workers, open to everyone, deployed
  by infra since 2026-12-29. It is in the map of where the system runs, the approved third parties (v0.10) and
  `dependencies.toml`.

### Fixed

- **`ct`'s options work before the command too** (#229): `ct --json gaps` and `ct --index FILE gaps` ignored the option
  without a word, and only `ct gaps --json` worked.

## [2026.12.28] — 2026-12-28

### Added

- **The front door** (#218, ADR-0048): `front-door/` is one public page that links to every app and site, with each
  one's latest release and last daily check. A release now carries it as `front-door.tar.gz`. jan-ru/infra does not
  publish it yet.

### Changed

- **The site of these documents is recorded where it runs**: at `https://control-docs.jrmuller.nl`, on Cloudflare Workers,
  behind an Access login, deployed by infra since 2026-12-27. It is in the map of where the system runs, the approved
  third parties (v0.9) and `dependencies.toml`.

## [2026.12.27] — 2026-12-27

### Added

- **The documents as a site** (ADR-0047): Great Docs builds the policies, procedures, decisions, specs and maps into one
  site, on every pull request and for each release, which carries it as `docs-site.tar.gz`. A link between documents
  that leads nowhere fails the pull request. jan-ru/infra will publish it at `https://control-docs.jrmuller.nl`, behind a
  login.
- **One standard for every repository's README** (#203, ADR-0046): `docs/policies/readme.md` fixes the title, at most
  three badges, the mission and four section names. `check-live` reports a README that falls short; what fell short on
  2026-12-24 is accepted per repository in `Repos.ts`. control-tower's own README follows it.
- **Delegation D-3: Dependabot patch and minor updates** (delegation schedule v0.4): an agent may ask Dependabot to
  rebase such a pull request and merge it by squash once its CI is green and it is up to date with the default branch.
  It does not cover major updates, runtime-line moves, pull requests with other changes or commits, or
  `gh pr merge --auto`.
- **One shared AGENTS.md for every repository** (#198, epic #197, ADR-0045): the rules that hold in every repository
  are written once in `docs/policies/agents.md`. `github-config agents <checkout>` splices them into a checkout's
  `AGENTS.md` as a marked block and links `CLAUDE.md` to it; `check-live` reports a repository whose block is missing,
  broken or different, or whose `CLAUDE.md` is not a link to `AGENTS.md` (read from the git tree, as the contents API
  follows links). control-tower's own `AGENTS.md` is the first copy.
- **The report shows production availability** (#91): `scripts/availability.py` reads the `probe-*` artifacts of each
  source with `probe = true` (my-svelte-app) into `<owner>/<name>/probe.json`, and `REPORT.md` gains a Production
  availability section: the last result, the failed days of the month against the 2 the Service Level Policy allows,
  and the share of the last 30 days that passed. More than 2 failed days in a month is a line under Needs attention.
- **The report shows the accepted non-conformances** (#90): a Non-conformances section with, per repository, `untested`
  statements, ratchet baselines (the entries of `*_baseline.txt` files) and listed known test failures
  (`docs/known-test-failures.tsv`), each with its last move (▲ or ▼, earlier value, date), and the size of the list of
  infrastructure not yet in code. `index.py` counts them from the tarball it already reads and keeps the moves in
  `index.json` (`changes`). A count a repository does not record is _not measured_, never 0.
- **The Overview shows each repository's open issues** (#75): `index.py` counts them (issues, not pull requests) with
  the collector's token into `index.json` (`metrics.open_issues`), and `REPORT.md` gains an Open issues column and a
  total. A count GitHub cannot give is left out and shown as _not measured_, never as 0.

### Changed

- **infra's `main` requires the `tui` check** (jan-ru/infra#30): it tests the terminal UI, whose confirmation is the last
  stop before a deploy to production.
- **github-config runs on Node 26**, the current LTS line, instead of 24. The workflows install Corepack themselves,
  because Node no longer brings it.
- **finance-tools' old docs site is gone from the records**: its Cloudflare Pages project `finance-tools-docs` was
  deleted on 2026-12-27, so it leaves the Cloudflare row of `docs/services.md` and the list of infrastructure
  not yet in code (v0.8). So do finance-tools' two Cloudflare secrets, which no workflow read any more.
- **The docs sites of cap-tools and finance-tools are recorded where they run now**: on Cloudflare Workers, at
  `https://cap-docs.jrmuller.nl` and `https://finance-docs.jrmuller.nl`, each behind an Access login, deployed by infra.
  The map and `dependencies.toml` say so, and two entries of cap-tools leave the list of infrastructure not yet in code
  (v0.7): it has no Pages project and no secrets.
- **The business glossary's site is recorded**: at `https://glossary.jrmuller.nl`, on Cloudflare Workers, deployed by
  infra. It is in the map of where the system runs, the approved third parties (v0.8), `dependencies.toml` and the
  repository's homepage in `github-config`.
- **jan-ru/.github publishes `metrics.json`** (.github#13): a `metrics` artifact from every push to its `main`, since
  2026-12-25. `sources.toml` and the README's diagram say so.
- **a-bos-effect is described as publishing** (a-bos-effect#33): it uploads `metrics.json` as a workflow artifact on
  every push to main, so the README and the comment in `sources.toml` no longer say it publishes nothing.
- **The README matches `sources.toml` and the releases again**: design-tokens and infra are shown as publishing with each
  release, and design-tokens is among the public sources.
- **ADR-0044 proposes that `finance-courses` is not backed up off the machine** (#199): it changes the Information
  Protection Policy's §4 to agree with the Service Continuity Policy. Proposed, for the owner's decision.
- **`finance-courses` is a cache of Brightspace** (#119): the Service Continuity Policy (version 0.3) says it is downloaded
  again, not restored, and leaves it out of the off-site backup; Brightspace is added to the approved third parties
  (version 0.7).
- **The map of where the system runs shows my-svelte-app calling Yahoo** (it did already, through `yahoo.ts`), and names
  my-svelte-app's weekly source check as a use of the FMP and Eulerpool keys, held as GitHub Actions secrets
  (`docs/services.md`, `docs/policies/third-parties.md`).
- **`report.py` is split into one module per report section** (#186), with no change in output (`REPORT.md` is
  byte-identical on the same history): `report.py` (1,016 lines, now about 220) assembles the page and its Needs
  attention list from `report_repos.py`, `report_security.py`, `report_advisories.py`, `report_releases.py`,
  `report_schedules.py`, `report_performance.py`, `report_trends.py` and `report_dependencies.py`, with the shared
  cells in `report_text.py`.
- **`collect.py` is split along its sections** (#185), with no change in behaviour: the GitHub client in
  `scripts/github.py`, release status and delivery performance in `scripts/releases.py`, current advisories in
  `scripts/advisories.py`; `collect.py` (1,176 lines, now about 500) keeps the run. Scripts that need only the
  client import it from `github.py`.
- **Each scheduled job names its kind** (#183): every job in `schedules.json` has `kind` (`schedule`, `dependabot`
  or `watched`) and one shape, built by `scripts/jobs.py`, instead of a `watched` flag on some and a guess from the path
  for the rest. A file written before still reads right.

### Added

- **Unrecognised Dependabot run titles are flagged** (#184): when GitHub changes the title of Dependabot's update runs
  so that none matches, each entry of that repository is `unrecognised` and Needs attention says why, instead of every
  entry quietly reading as never run and turning late weeks later.
- **`sources.toml` is checked** (#182): every script reads it through one loader, `scripts/sources.py`, which stops
  the run naming each unknown or misspelt key or setting, missing key or wrong value. Before,
  only an unknown `kind` was caught, and a typo such as `wacth` silently did nothing. The three copies of the
  timestamp parser `instant()` are one, in `scripts/timestamps.py`.
- **Watched workflows in Scheduled jobs** (#176): a source in `sources.toml` can list workflows without a schedule
  under `watch`, such as cap-tools' `dependabot-quality-docs.yml`, which runs on pull requests. Each is a row with its
  latest run that failed, timed out or succeeded (skipped ones left out), flagged when failing or missing.

- **Dependabot in Scheduled jobs** (#163): each entry of a repository's `dependabot.yml` is a scheduled job in the
  report, with its schedule, its latest full update run and success, and its state, so a Dependabot entry that stops
  running or keeps failing is flagged under Needs attention and in what got worse.

### Fixed

- **A release overview's theme names the record it means.** A theme listed a record by number, and where two
  series share a number (finance-tools' ADR-009 and a-bos's ADR-0009) it showed the first found, or nothing, without
  a word. A theme may now name a record by its path, and a shared number or a path that is no record fails the build
  with the records named.

## [2026.12.18] — 2026-12-18

The first release, a month after the repository began (as `jan-ru/system-health`, 2026-11-19): 41 decision records and
the code that carries them, released from now on under jan-ru/.github ADR-0001, so that other repositories pin
control-tower's actions to a release instead of a commit on `main`.

### Added

- **The metrics format v1** and its schema, with valid and invalid examples (ADR-0003).
- **The collector, the daily report and what got worse**: each repository's `metrics.json` and SBOM, pulled, checked
  and kept on the `history` branch, with advisories from OSV, delivery performance, secrets found and Scorecard
  (ADR-0002, ADR-0005, ADR-0008 to ADR-0011).
- **The dependency graph, the index, `ct` and the browser**: which repository uses which, declared, collected and found
  in their files, and one cross-repository index to read it (ADR-0028 onwards).
- **The feature registry check** as a released action, `jan-ru/control-tower@<sha>` (ADR-0016, ADR-0038).
- **github-config**: the repositories' settings and rulesets as code (ADR-0012).
- **The release overview**, `jan-ru/control-tower/overview@<sha>`: one PDF per audience, from a repository's own files
  and its `docs/overview.toml`, with an intro per page, a preview for pull requests and page numbers (ADR-0040,
  #169 to #173). An own overview may stay beside it (ADR-0042, #173). An SBOM that records no licences says so (#174).
- **control-tower's own release**: `metrics.yml` measures a pushed tag, writes the SBOM of github-config's lockfile and
  control-tower's own release overview, and the shared release workflow publishes them (#175).
