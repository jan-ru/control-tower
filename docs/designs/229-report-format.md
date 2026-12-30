# Design: the report format and the shared workflow (#229)

Step 2 of #226, under ADR-0050. It gives every repository a daily report of its own, in one format. Sending the report
comes with the receiver (#230).

## What the owner sees

- A workflow **Report** in a repository, daily and by hand. Its run summary is that repository's report: the page of
  today, for one repository.
- Nothing else changes. The daily collection keeps running until #235.

In this step only control-tower gets the workflow. cap-tools and businessglossary follow in #231, the rest in #232.

## What was tried first

The present scripts were run for one repository at a time, starting from an empty directory, and compared with what the
daily collection had stored that morning (2026-12-30, six repositories).

- **No stored history is needed.** The advisories were the same for every repository without a new release since the
  morning. Releases and delivery figures were the same but for the edge of what is fetched, and the two points below.
- **Delivery figures of older releases can shift.** A release's packages are looked up on today's default branch. When a
  package has moved since, an older release falls back to counting the whole repository. The stored figures hid this,
  because they were computed when the release was new.
- **It is slow for finance-tools:** about two minutes and 255 requests, nearly all of them one request per commit to
  see which files it touched. The other five took 4 to 15 seconds.
- **Git answers both.** Read from a clone, at the release's own tag, the number of commits, the way they were counted and
  every lead time were the same as the stored ones for all 38 releases compared, in at most five seconds. A merge commit
  counts the files that differ from its first parent, as GitHub does.
- **Reading only the last ten releases raises a false flag.** An older release whose `metrics.json` was not fetched looks
  like one that never had any. The report must decide that from the release's list of files.
- **my-svelte-app's production checks** can be read from an empty directory: 22 runs in 21 seconds.

## Approach

**Run what exists for one repository, in an empty directory, and put the result in one file.** Three ways were weighed:

| Way | For | Against |
|---|---|---|
| **The present scripts, one source, an empty directory; a new script makes `report.json` of it** (chosen) | The tested code stays the code. The old collection keeps using it until #235 | The scripts keep their notion of a history directory for a while |
| A new program that builds the report directly | Cleaner in the end | Two programs with the same rules until #235, and all their tests again |
| Send the files as they are, and let the app make sense of them | Least work here | The format would be eight files with no schema, and the rules would move to the app, against ADR-0050 point 3 |

### The shared workflow

`.github/workflows/repository-report.yml` in control-tower, with `on: workflow_call`. One job:

1. Check out the calling repository with its full history and tags, without keeping the credentials.
2. Check out control-tower at the workflow's own commit (`job.workflow_repository`, `job.workflow_sha`), so the program
   and the workflow are always the same version.
3. Run `scripts/repository_report.py`: it collects, makes `report.json`, checks it against the schema and writes the
   page to the run's summary.

A calling repository adds one file:

```yaml
name: Report
on:
  schedule: [{ cron: "17 5 * * *" }]
  workflow_dispatch:
permissions: { actions: read, contents: read, issues: read }
jobs:
  report:
    uses: jan-ru/control-tower/.github/workflows/repository-report.yml@<commit> # <release>
```

- **The version is pinned** by commit, with the release in a comment, as for the other shared workflows. Dependabot offers
  the update.
- **`GITHUB_TOKEN` only,** read-only. #230 adds `id-token: write` for sending.
- **A part that cannot be read does not stop the rest.** It is named under `not_read`, and the job fails after the report
  is made, as the collection does today.
- **Settings stay in `sources.toml`** (`kind`, `watch`, `probe`, `development_apart`, the number of days before a flag). The
  System Control Policy defines the system by that file. A changed setting reaches a repository with the next version.

### What changes in the scripts

- **Commits and paths come from git** when there is a checkout. `releases.py` gets them through a small interface with two
  implementations: the API, for the old collection, and git, for the report. With git, a release's packages are looked up
  at that release's tag.
- **Releases by time, not by number:** sorted by publication, every release of the last 90 days (`dora_window_days`), and
  for each kind of tag (the text before its first digit, such as `edu-`) the newest one before that, and the newest one
  before that with a `metrics.json`; and never fewer than the last ten. So an artifact that was last released
  long ago is still found, and still flagged. The setting `releases` stays for the old collection.
- **"Published no metrics.json" and "no SBOM"** are decided from the release's list of files, not from what was fetched.
- **Commits since the latest release** keep looking a package up on the default branch, so that a package that moved is
  still reported as not matched. Only delivery figures look at the tag.
- **Production checks:** the results of the last 35 days, enough for the calendar month and the 30-day window. Older
  artifacts are not downloaded.
- **A flag becomes data.** The functions that write "Needs attention" return a level, a subject, a plain text and, for some,
  a link. Escaping and Markdown are added when the page is made. Today's page does not change by a character: it is made
  before and after the change from the same stored data and the same time, and the two are compared.
- **The page for one repository** is today's page without what needs several repositories or several days: the total row,
  the version differences between repositories, the dependency graph and the trend charts.

### `ct` and the browser

`ct index` builds the index on the owner's machine with their own login and keeps it in `~/.cache/ct/`, in a file of its own
beside the downloaded copy. `ct` uses it when it
is there, says how old it is, and otherwise reads the public one until #235. The browser page can open the same file already.

## The format, version 1

`schema/report.v1.schema.json`, closed (`additionalProperties: false`), with made-up examples in `examples/`. As in
ADR-0003, a field that was not measured is left out, never 0 or `null`; the exception is `development`, which ADR-0049
defines.

| Field | What | From |
|---|---|---|
| `format` | `1` | |
| `repository` | name, GitHub's id, private or public, default branch, commit | the run |
| `run` | id, attempt, link, version of the program | the run |
| `made_at` | when | |
| `measurements` | per artifact, from the newest `metrics.json`: gates, quality, security, performance and the numbers in `extra`; not its `packages` | `collect.py` |
| `releases` | latest release per artifact, commits since, how many packages were not matched, releases without metrics or SBOM | `releases.py` |
| `delivery` | per artifact: releases, median lead time, fix releases, over 90 days | `report_performance.py` |
| `advisories` | per latest release: counts and each advisory, for the product and for development tools; the standard reason of a not-affected analysis, not its explanation; whether the SBOM could be read | `advisories.py` |
| `dependencies` | per artifact: direct dependencies with version and footprint, totals, packages present at several versions | `components.py` |
| `jobs` | the scheduled jobs with their state | `schedules.py` |
| `production` | per day: passed or failed, and the pages that failed | `availability.py` |
| `counts` | features, statements, untested, check errors, tests, decisions, non-conformances, lines of code in total and per artifact, open issues | `index.py` |
| `links` | the other repositories of the system that this one uses | `dependencies.py` |
| `flags` | level, area, artifact, text | the rules |
| `not_read` | the part, and the class of the error | |

- **Left out on purpose:** names of features, statements and tests, and source paths; the text of an error, which could
  carry anything (Information Protection Policy, §5). Package names are source paths too, so the figures per package stay
  in the repository's own `metrics.json`; the report has the figures per artifact.
- **Built field by field.** Nothing that was read is copied whole, so a new field in a source never slips into a report.
- **Texts are plain text,** without Markdown or HTML. Who shows them escapes them.
- **Size:** the parts measured so far come to 2 to 120 KB per repository, ten measurements included, where the report
  carries only the newest. The schema puts a limit on every list, and a report over 1 MB is refused before it is sent.
- **A new version** is needed when a field changes its meaning or goes. A new optional field is not a new version, but the
  app must have it in its schema before a repository sends it.

The examples get a directory of their own, `examples/report/`, because `examples/valid/` and `examples/invalid/` belong to
the metrics format.

The format is an interface between repositories, so it gets a decision record of its own: ADR-0051, "The report format,
version 1".

## Testing

- **Same rules, same page:** the existing report tests run unchanged against the changed flags.
- **Git against the API:** both implementations over the same made-up repository give the same commits and lead times, and
  git handles a package that moved after the release.
- **The report:** from a made-up directory to a file that passes the schema; one part that fails gives the others and a
  `not_read`; nothing of an error's text is in it; no feature name, test name or path is in it.
- **The workflow:** a test reads the file and checks its permissions, its pins, and that the program comes from the
  workflow's own commit.
- **For real:** control-tower's own report from a pull request's run, compared with that day's page.

## Checked first (2026-12-30)

A workflow run with only `GITHUB_TOKEN` read every part, with the same counts as the owner's login:

| Repository | Parts read | The job |
|---|---|---|
| control-tower (public) | all | 17 seconds |
| cap-tools (private) | all | 15 seconds |

Neither has production checks; my-svelte-app's were read with the owner's login only. The temporary branches are gone. A
private repository's run is billed per started minute, so three of them use about 90 minutes a month.

## Not in this step

Sending, the receiver and the app (#230); the weekly record (#233); removing anything of the old collection (#235).
