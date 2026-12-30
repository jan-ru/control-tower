# The report format and the shared workflow: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Steps use checkboxes.

**Goal:** a repository makes its own daily report, `report.json` and a page, with one shared workflow.

**Architecture:** the present scripts run for one source in an empty directory; `scripts/repository_report.py` turns what
they wrote into one closed, versioned document. Flags become data first, so the page and the document share the rules.

**Tech stack:** Python 3.14, standard library only; JSON Schema 2020-12 through `check-jsonschema`; GitHub Actions.

**Spec:** `docs/designs/229-report-format.md`

## Global constraints

- Standard library only, Python 3.14 or newer. Tests are `unittest`, in `scripts/test_*.py`, with made-up data only.
- The old collection keeps its behaviour: `REPORT.md` does not change by a character, and `collect.py`'s output neither.
  New behaviour is behind parameters whose defaults are today's.
- `report.json` never holds: a name of a feature, statement or test; a source path (package names and `unmatched` are
  source paths); the text of an error. It is built field by field; no dict that was read is copied whole.
- A value that was not measured is left out: never `null`, never 0. The one exception: an advisories entry's
  `development` is `null` when its SBOM marks no tools (ADR-0049).
- Every tracked file belongs to a feature in `features.toml`; run `python3.14 scripts/features.py` before each commit.
- Never commit anything read from a real repository. The private `history` copy is read in the scratchpad only.
- Existing comments and docstrings set the tone: they say why, briefly.
- Before each commit, in parallel: `python3.14 -m unittest discover -s scripts`, `scripts/validate.sh`,
  `python3.14 scripts/features.py`. Commits end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

---

### Task 1: Flags as data

**Files:** create `scripts/flags.py`, `scripts/test_flags.py`; modify `scripts/report.py` (`attention`, `render`),
`scripts/report_advisories.py` (`current_flags`), `scripts/report_security.py` (`secrets_flags`),
`scripts/report_schedules.py` (`schedule_flags`), `scripts/report_availability.py` (`availability_flags`),
`features.toml` (feature `report` gets the two new files).

**Produces:**

```python
# scripts/flags.py
@dataclass(frozen=True)
class Value:            # data: escaped with report_text.cell in Markdown, as it is in plain text
    text: str
@dataclass(frozen=True)
class Code:             # `text` in Markdown, text in plain
    text: str
@dataclass(frozen=True)
class Link:             # [text](url) in Markdown, text in plain
    text: str
    url: str
Part = str | Value | Code | Link   # a str is the program's own wording

LEVELS = {"🔴": "critical", "❌": "failed", "🟠": "high", "⏰": "late", "⏳": "stale", "⚪": "note", "❓": "unknown"}
AREAS = ("advisories", "secrets", "quality", "measurement", "releases", "jobs", "production")

@dataclass(frozen=True)
class Flag:
    mark: str                 # a key of LEVELS
    area: str                 # one of AREAS
    repo: str                 # owner/name
    artifact: str | None
    parts: tuple[Part, ...]
    @property
    def level(self) -> str: ...
    @property
    def url(self) -> str | None: ...     # the first Link's url
    def plain(self) -> str: ...          # the parts only: no mark, no subject, no Markdown
    def markdown(self) -> str: ...       # f"{mark} **{subject}**: {parts}", without the leading "- "
```

The subject is what `report_text.label({"repo": …, "artifact": …})` gives. The five functions return `list[Flag]`.
`report.py` gets `def all_flags(history, sources, now, overdue_days, grace_days) -> list[Flag]`, which reads what `render`
reads for its list and returns the flags in today's order; `render` calls it and writes `f"- {flag.markdown()}"`.

- [ ] Before any change, render the baseline: `python3.14 $BASE/render_fixed.py <worktree> > $BASE/before.md` (the
  controller gives the path; it renders a stored copy with a fixed time).
- [ ] Write the tests: `plain()` holds no `*`, backtick, `[` or `\\` for a flag whose Value contains `|` and `<`;
  `markdown()` escapes the Value as `cell` does; `url` is the Link's, and None without one; an unknown mark or area raises
  `ValueError`; and, in `test_report.py`, `all_flags` over a history with one of each kind of flag gives every area, and
  each one's `markdown()` is a line of the page's list.
- [ ] Run them: they fail on the missing module. Implement. Every existing test of the page passes unchanged.
- [ ] Render again: `diff before.md after.md` is empty. Put that result in the task report. Commit.

### Task 2: Commits from git

**Files:** create `scripts/git_commits.py`, `scripts/test_git_commits.py`; modify `scripts/releases.py`,
`scripts/collect.py` (`collect`, `check_source`), `features.toml` (feature `collector`).

**Produces:** one interface with two implementations.

```python
class Commits(Protocol):                                       # in releases.py
    def unreleased(self, tag: str, *, listing: bool) -> tuple[int, list[str]]: ...
    def released(self, base: str, head: str) -> tuple[int, list[tuple[str, str]]]: ...
    def is_path(self, name: str, tag: str | None = None) -> bool: ...   # None: on the default branch
    def touches(self, commit: str, names: list[str]) -> bool: ...
```

- `Lookups(api, repo, branch)` is the API implementation. It gets `unreleased` and `released`, which call the present
  `unreleased_commits` and `released_commits`. Its `is_path` ignores `tag`: today's behaviour.
- `git_commits.GitCommits(checkout: Path, branch: str)` is the git one.
- `release_status`, `deliveries_status`, `check_source` and `collect` get `commits: Callable[[str, str], Commits] | None = None`,
  called with (repo, branch). None gives `Lookups(api, repo, branch)`.
- `release_status` calls `is_path(name)`: a package that moved is still reported as `unmatched`. `deliveries_status` calls
  `is_path(name, tag)` with the release's own tag.

The git implementation:

```python
LOG = ("log", "-z", "--format=%x01%H %cI", "--name-only", "-M", "--diff-merges=first-parent")
# tag    -> f"refs/tags/{tag}^{{commit}}"      branch -> f"refs/remotes/origin/{branch}"
# released(base, head) reads LOG over base..head once and remembers each commit's files for touches()
# is_path -> `git cat-file -e <rev>:<name>`: exit 0 True, otherwise False, after `git rev-parse --verify` showed the rev exists
```

`git` runs with a list of arguments, never a shell; a failing command raises `subprocess.CalledProcessError`. Dates are
given to `instant` as they are.

- [ ] Write the tests over a repository made in a temporary directory (fixed author, dates and `GIT_CONFIG_GLOBAL=/dev/null`):
  a release range with a real merge commit counts that commit once, and `touches` sees the files that differ from its first
  parent; a file renamed inside a package counts for its new path; a package that moved after the release is found at the
  tag and not on the branch; a tag that does not exist raises; `released` equals what `Lookups` gives for the same commits
  through a fake api, dates compared as instants; `deliveries_status` with each implementation gives the same entries.
- [ ] They fail; implement; all tests of `test_collect.py` pass unchanged. Commit.

### Task 3: The window: releases and production checks

**Files:** modify `scripts/collect.py`, `scripts/releases.py`, `scripts/availability.py` and their tests.

**Produces:**

```python
# collect.py
def in_window(releases: list[dict], since: datetime, floor: int) -> list[dict]:
    """By published_at, newest first: every release since *since*; for each kind of tag (the text before its first digit)
    the newest one before that and the newest one before that with a metrics.json; and never fewer than the newest *floor*."""
def collect(..., since: datetime | None = None)          # None: today's newest `releases`
# releases.py
def release_status(..., by_assets: bool = False)         # True: "published no metrics.json" from the list of files
# availability.py
def collect(repos, history, api, now, since: datetime | None = None)   # an artifact created before *since* is not downloaded
```

- Drafts are never in the window. `collect(since=…)` passes `by_assets=True` on.
- With `by_assets`, a release that has a `metrics.json` in its `assets` is never in `missing_metrics`. `advisories_status` gets
  the same parameter: with it, a release that carries a `metrics.json` counts as measured for `missing_sbom`, fetched or not.
- Two artifacts that share a kind of tag cannot be told apart from the list of files. The older one is then found only in
  the window or among the last ten; no repository has that today.
- `listing(…, since)` stops paging at a page that holds an artifact created before `since`: they are listed newest first.

- [ ] Write the tests: 12 releases in the window are all fetched; an `edu-` release of 200 days ago is fetched beside ten
  newer ones without that prefix, and its artifact is still in `releases.json`; a release with the file that was not
  fetched is not flagged, one without the file is; without `since` the fetched files are the ones of today; a production
  artifact of 36 days ago is not downloaded, one of 34 days ago is.
- [ ] They fail; implement; everything passes. Commit.

### Task 4: The format

**Files:** create `schema/report.v1.schema.json`, `examples/report/valid/*.json`, `examples/report/invalid/*.json`,
`docs/adr/0051-the-report-format-version-1.md` (status Proposed); modify `scripts/validate.sh`, `scripts/test_validate.py`,
`scripts/collect.py` (`check_schemas(datas, schema=SCHEMA)`), `features.toml` (new feature `repository-report`).

`examples/report/valid/full.json` is this document, and it fixes every name:

```json
{
  "format": 1,
  "made_at": "2027-01-04T05:17:00Z",
  "repository": {"name": "jan-ru/example", "id": 1, "private": true, "default_branch": "main", "commit": "0123456789abcdef0123456789abcdef01234567"},
  "run": {"id": 10, "attempt": 1, "url": "https://github.com/jan-ru/example/actions/runs/10", "program": "89abcdef0123456789abcdef0123456789abcdef"},
  "measurements": [{"artifact": "finance", "commit": "0123456789abcdef0123456789abcdef01234567", "ref": "refs/tags/2027.01.01", "measured_at": "2027-01-01T10:00:00Z",
    "gates": [{"name": "lint", "passed": true}], "quality": {"coverage_pct": 91.5, "tests": {"passed": 120, "failed": 0}},
    "security": {"secrets_found": 0, "scorecard": {"version": "v5.3.0", "score": 7.1}}, "performance": {"lighthouse": {"performance": 0.98}}, "extra": {"pages": 12}}],
  "releases": {"last_change": "2027-01-03T09:00:00Z",
    "latest": [{"artifact": "finance", "tag": "2027.01.01", "published_at": "2027-01-01T10:05:00Z", "url": "https://github.com/jan-ru/example/releases/tag/2027.01.01", "commits_since": 3, "counted": "paths", "unmatched": 0}],
    "without_metrics": [], "without_sbom": [{"tag": "edu-2026.12.20", "published_at": "2026-12-20T10:00:00Z"}]},
  "delivery": [{"artifact": "finance", "since": "2026-10-06T05:17:00Z", "full": true, "releases": 6, "settled": 5, "fix_releases": 1, "commits": 80, "lead_time_hours": 41.5}],
  "advisories": {"source": "osv", "releases": [{"artifact": "finance", "tag": "2027.01.01", "sbom": "read", "components": 307, "not_checked": 0, "ignored_analyses": 0,
    "counts": {"critical": 0, "high": 1, "medium": 0, "low": 0, "none": 0, "unscored": 0, "not_affected": 0}, "development": null,
    "found": [{"id": "GHSA-aaaa-bbbb-cccc", "purl": "pkg:npm/example@1.0.0", "severity": "high", "score": 7.5, "published": "2026-12-28T00:00:00Z"}]}]},
  "dependencies": [{"artifact": "finance", "tag": "2027.01.01", "totals": {"direct": 1, "transitive": 306, "all": 307},
    "direct": [{"name": "example", "version": "1.0.0", "ecosystem": "npm", "scope": "runtime", "footprint": 4}], "several_versions": [{"name": "npm/other", "versions": ["1.0.0", "2.0.0"]}]}],
  "jobs": [{"name": "Weekly builds", "kind": "scheduled", "state": "ok", "schedule": ["0 9 * * 6"], "last_run": {"at": "2027-01-02T09:00:00Z", "conclusion": "success", "url": "https://github.com/jan-ru/example/actions/runs/9"}, "last_success": {"at": "2027-01-02T09:00:00Z", "url": "https://github.com/jan-ru/example/actions/runs/9"}}],
  "production": [{"day": "2027-01-03", "passed": false, "failed_pages": ["/financials"], "pages": 2}],
  "counts": {"features": 18, "features_without_spec": 0, "statements": 200, "statements_untested": 0, "check_errors": 0, "tests": 640, "adrs": 51, "loc": 48210, "loc_per_artifact": {"finance": 30100}, "open_issues": 7},
  "links": [{"target": "jan-ru/other", "kind": "workflow"}],
  "flags": [{"level": "late", "area": "releases", "artifact": "finance", "text": "last release 2027.01.01 was 30 days ago, 3 commits since"}],
  "not_read": [{"part": "production", "why": "HTTP 403"}]
}
```

- The keys of `counts` in `advisories` are the ones `advisories.severity_counts` returns: read them there and correct the
  example if they differ. `counts` also takes `baseline_files`, `baseline_entries`, `known_test_failures`,
  `infrastructure_not_in_code`, `specs`, `tests_uncited` and `adrs_unnamed`, all optional.
- Required: `format`, `made_at`, `repository`, `run`, `flags`, `not_read`. Every other part is optional: left out, it was not
  read or does not apply.
- Every object is closed. Every list has `maxItems`, every text `maxLength`; texts that people read refuse control
  characters. `sbom` is `read` or `unreadable`; with `unreadable` the entry has only `artifact`, `tag` and `sbom`.
  `why` matches `^(HTTP [0-9]{3}|not readable|invalid)$`. `part` and `area` are enums, `level` is the values of `flags.LEVELS`.
  A `url` starts with `https://`.
- Invalid examples, one rule each: an unknown top-level key, a `packages` list in a measurement, an `error` text in an
  advisories entry, a free text in `why`, `null` for `commits_since`, `format` 2, a `javascript:` url, a page path that does
  not start with `/`.
- `validate.sh` checks both pairs with one function, and still refuses to pass when a directory is empty.
- ADR-0051 (MADR, as ADR-0050): context from the design, the decision (one file per repository per day, closed, built
  field by field, what is left out and why, when a version changes, how the app accepts the current and the previous one),
  the three ways weighed. `docs/adr/` gets no other change.

- [ ] Write the tests in `test_validate.py` (each invalid example is refused, both directories count), see them fail, add
  the schema and the examples, see them pass. Commit.

### Task 5: The report program

**Files:** create `scripts/report_document.py` (pure: from what is stored to the document), `scripts/repository_report.py`
(the program), `scripts/test_repository_report.py`; modify `scripts/report.py`, `features.toml`.

**Consumes:** everything above. **Produces:**

```python
# report_document.py
def document(repo: str, history: Path, entry: dict | None, links: list[dict], flags: list[Flag], not_read: list[dict],
             run: dict, now: datetime, *, window_days: int, fix_days: int) -> dict
def why(error: object) -> str          # "HTTP 403" when the text names a state, else "not readable"; never the text itself
# report.py
def render(..., single: bool = False)  # True: no run lines, Total row, dependency graph, third-party line, trends
# repository_report.py
def make(repo, checkout, out, api, env, now, schemas=…) -> tuple[dict, str, bool]   # document, page, complete
def main(argv=None) -> int             # REPO CHECKOUT OUT; 0 complete, 1 something not read, 2 usage or an unknown repository
```

- `make` runs five parts side by side, each with its own failure: the collection (`collect.collect` with `since` = 90 days,
  `commits` = `GitCommits`), the jobs, the production checks (only with `probe`; `since` = 35 days), the index
  (`index.scan([repo], …)`), the links (`dependencies.scan([repo], …)`). Then it writes `latest.json` and the files the page
  reads, with each `error` replaced by `why(error)`, makes the flags with `report.all_flags`, the document and the page.
- Each entry of `Report.errors` and `Report.invalid` becomes one `not_read` with its part (`measurements`, `releases`,
  `delivery`, `advisories`, `dependencies`) and `why`; `invalid` for a file the schema refused. Open issues that GitHub did
  not count give a `not_read` for `open_issues`.
- A shallow checkout would count too few commits without a word: `make` refuses one
  (`git rev-parse --is-shallow-repository`), and `main` returns 2.
- `links` are the distinct (target, kind) of the edges; the file and the address are left out.
- A Dependabot job's name holds its directories, which are source paths. Before the flags and the document are made, it
  becomes `dependabot <ecosystem>`, with ` 2`, ` 3` in file order when an ecosystem has several entries. The page of the
  repository itself keeps the full name in its table of jobs.
- A flag's text becomes one line in the document: a run of whitespace is one space. A test checks, for every flag
  `all_flags` makes over a history with each kind, that `plain()` holds no `*`, backtick, `[` or backslash.
- `loc_per_artifact` is `report_repos.lines_in` over the artifact's packages, for an artifact whose packages all hold a
  module; otherwise the artifact is left out.
- `extra` keeps numbers and booleans, not texts, and only keys the schema takes.
- One odd value never costs the whole report. A flag's text is cut at the schema's limit with an ellipsis; an empty version,
  a schedule in a form the schema refuses, a `null` that was read and a dependency with a local reference are left out. A
  watched workflow's `schedule` keeps only GitHub's own event names, from a closed set in the program: `on:` is read
  loosely, and a word in it may be a directory. An advisory's analysis keeps its `justification` only. A test gives each of
  these to `document` and checks the result against the schema.
- The document is written with `json.dumps(..., allow_nan=False)`.
- Without `PROGRAM_SHA`, `run.program` is the HEAD of the program's own checkout.
- When the measurements could not be fetched, `releases.json`, `deliveries.json`, `advisories.json` and `components.json` are
  dropped before the page and the document are made: the page must not say "no release" for "not read".
- The document is checked against the schema and is at most 1 MB; a document that fails is not written, and `main`
  returns 1 with the names of the failing fields only.
- The page goes to `GITHUB_STEP_SUMMARY` when set, and to `OUT/REPORT.md`; the document to `OUT/report.json`.
- `run.program` is `PROGRAM_SHA`, the ids are `GITHUB_REPOSITORY_ID`, `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT`. Without them, as
  on the owner's machine, the ids are 0 and `url` is left out (`url` in `run` is optional).

- [ ] Write the tests over a fake api and a made-up checkout: a complete repository gives a document that passes the real
  schema (skipped without `CHECK_REAL`, as `test_collect.py` does) and exit 0; for each part, an api that refuses it with
  403 gives the other parts, one `not_read` with `HTTP 403`, and exit 1; an error text that holds the made-up word
  `CANARY` is in neither the document nor the page nor the output; the names of a feature, a test, a package and a module
  of the checkout are not in the document; an unknown repository gives 2; with `single` the page has no Total row, no
  trends and no graph, and without it the page is as before.
- [ ] They fail; implement; everything passes. Render the baseline again: the diff is empty.
- [ ] Run it for real, into the scratchpad only: `python3.14 scripts/repository_report.py jan-ru/control-tower . <out>`.
  Commit.

### Task 6: The shared workflow and control-tower's own report

**Files:** create `.github/workflows/repository-report.yml`, `.github/workflows/report.yml`,
`scripts/test_repository_workflow.py`; modify `features.toml`, and `docs/services.md` if it lists the workflows.

`repository-report.yml`: `on: workflow_call`, no inputs, no secrets, `permissions: {actions: read, contents: read, issues: read}`,
one job `report` on `ubuntu-latest`, `timeout-minutes: 10`. Steps, with the pins `collect.yml` uses:

1. checkout of the caller: `ref: ${{ github.event.repository.default_branch }}`, `fetch-depth: 0`, `path: repository`,
   `persist-credentials: false`. On `pull_request` the ref is `${{ github.sha }}`, so the run shows the change.
2. checkout of the program: `repository: ${{ job.workflow_repository }}`, `ref: ${{ job.workflow_sha }}`,
   `path: control-tower`, `persist-credentials: false`.
3. setup-python 3.14.
4. `python3.14 control-tower/scripts/repository_report.py "$GITHUB_REPOSITORY" repository "$RUNNER_TEMP/report"` with
   `GITHUB_TOKEN: ${{ github.token }}`, `PROGRAM_SHA: ${{ job.workflow_sha }}`,
   `CHECK: pipx run check-jsonschema==0.40.0`.

`report.yml` is the caller: `cron: "17 5 * * *"`, `workflow_dispatch`, and `pull_request` for the paths of this feature;
`uses: ./.github/workflows/repository-report.yml`; the same three read permissions.

- [ ] Write the tests, reading both files as text as the other workflow tests do: only the three permissions, each `read`;
  every `uses:` but the local one has a 40-character commit; the program's ref is `job.workflow_sha`; no `${{` inside a
  `run:`; `persist-credentials: false` twice; no `upload-artifact`.
- [ ] They fail; add the workflows; they pass. Commit. The controller pushes and compares the pull request's run with the
  day's page.

### Task 7: `ct index`

**Files:** modify `scripts/ct.py`, `scripts/test_ct.py`, `docs/specs/ct.md`, `docs/specs/browser.md`.

- `ct index` builds the index of the repositories `index.repositories(ROOT)` names, with the owner's login, and writes
  `<cache>/ct/local-index.json`, never the downloaded copy's `index.json`. It writes a temporary file and renames it.
- `load` with no `--index` and no `CT_INDEX` uses the local index when it is there, and prints its age on stderr once it is
  older than a day. `--refresh` still fetches the public one. A repository that could not be read is named, and the exit
  code is 1.

- [ ] Write the tests: the order `--index`, `CT_INDEX`, local, downloaded; the age line at 25 hours and none at 23; the
  downloaded copy is untouched by `ct index`; `--json` output stays pure JSON on stdout. They fail; implement; pass. Commit.

### Task 8: Words

**Files:** create `docs/specs/repository-report.md`; modify `docs/specs/report.md`, `docs/specs/collector.md`,
`docs/specs/availability.md`, `docs/specs/metrics-format.md`, `README.md`, `CHANGELOG.md`, `features.toml`.

- The new spec follows `docs/specs/availability.md`: goal, decisions, usage (the caller's file as the design has it, with
  the pin), behaviour, every statement ending in the tests that prove it. No statement is `untested` that a test can prove.
- The other specs say what the new parameters do. CHANGELOG, under `## [Unreleased]`, `### Added`: one entry naming #229
  and ADR-0051.
- [ ] `python3.14 scripts/features.py` says OK. Commit.

The controller removes the design and this plan, and sets ADR-0051 to Accepted, in the last commit before the merge.
