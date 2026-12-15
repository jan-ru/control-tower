---
status: Accepted
date: 2026-11-22
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0007: Show each repository's release status: the latest release per artifact, its age and the commits since

- **Accepted:** 2026-11-22, in #10.
- **Component:** [`scripts/collect.py`](../../scripts/collect.py), [`scripts/report.py`](../../scripts/report.py),
  [`sources.toml`](../../sources.toml), `<owner>/<repo>/releases.json` on the `history` branch

## Context

The report answers how each repository measures, and not what needs a release. finance-tools releases weekly on two
trains, finance and education, all as pre-releases; my-svelte-app has pre-releases; cap-tools has none. Whether a
release is due is visible only by opening each repository.

Releases still start in their own repository. This repository observes (ADR-0001) and its one token is read-only
(ADR-0002). The page adds a source of data to the collector and a flag to the report (ADR-0006, whose Consequences
expect additions), and changes neither of those decisions.

## Decision

The collector stores each source's release status, and the report shows it.

- **Telling artifacts apart:** a release's artifact is the `artifact` of the stored `metrics.json` whose `ref` is
  the release's tag. It is read from what the collector validated and stored, never from an unvalidated asset. A
  stored file that names no artifact counts for the repository as a whole, and two files at one tag give the release
  to each artifact (the newest of them by `measured_at` decides its packages). From a repository's first release that
  carried a stored file onwards, every release must carry one. Before any release has a file, the newest release is
  the repository's single entry, as for a repository that never publishes one. From the first onwards a release
  without a stored file gives no entry, and a stored file that names no artifact still counts for the repository: the
  entries are the newest release per artifact (or for the repository). Releases older than the first without a file are
  ignored as history from before metrics, and each later release without one is listed in `releases.json` as
  `missing_metrics` (tag, `published_at`, url, newest first; omitted when empty). The
  report flags each of them (⚪ release X published no metrics.json) and lists them in one row of the table. Overdue
  stays per entry. No tag patterns go into `sources.toml`.
- **Counting unreleased commits:** the commits on the default branch since the newest release of the artifact, from
  `compare/<tag>...<branch>`. An artifact whose file lists `packages` counts only the commits that touch one of
  those names as a path (the name itself, or anything below it); any other status counts every commit (`ahead_by`).
  A commit that touches two packages counts once. A package name that is no path on the branch (ADR-0004 does not
  require it to be one) makes the artifact fall back to counting every commit, and the report says which names had
  no path. It never shows 0 for that case. The same fallback applies when the compare lists fewer commits than its
  `ahead_by`: the page never undercounts.
- **Overdue:** a release is flagged once it is more than `release_overdue_days` whole days old, 28 when
  `sources.toml` leaves it out. The flag is its own line in Needs attention, apart from "last measured N days ago", which is about metrics.
- **Never released:** a repository with no release shows "no release". It is not an error and raises no flag, as
  a source that has published nothing is not one today. A repository whose status has not been collected yet is
  shown as such and is not flagged either.
- **Stored in `releases.json`**, one per repository next to its artifact directories, rewritten every run with the
  time it was checked. It is not a measurement of a commit, so it stays out of `metrics.json` and schema v1 does
  not change. A repository whose releases cannot be read keeps its previous file, fails the run like a source that
  cannot be fetched, and the other sources go on. The failure carries gh's own message. A status whose
  `checked_at` is over a day old is marked "checked N days ago" on the page, so a frozen file does not look current.
- **Last change:** `releases.json` also keeps `last_change`, the committer date of the default branch's head
  (`branches/<branch>`, one call per source), and the Releases table shows its date on each row of the repository
  (System Control Policy §3, Observable). A file stored before this field existed shows "—" until the next run.
- **Read-only:** the token already reads releases, branches, compare, contents and commits. Nothing new is granted.

## Alternatives ruled out

- **Starting releases from here.** It would need write tokens to every repository and turn the observer into an
  actor (ADR-0001, ADR-0002). The page only shows what needs one.
- **Tag patterns in `sources.toml`** to tell artifacts apart. Each repository would have to be described twice, and
  a rename of a train would silently split its history. The stored files already name the artifact.
- **The artifact from the release's own `metrics.json` asset.** It is the same field, but unvalidated at that point.
- **`commits?sha=<branch>&path=<package>`**, one call per package. It lists a commit once per package, so a commit
  touching two would need de-duplicating, and a name that is no path returns nothing, which reads as 0.
- **Keeping a repository-level row once artifacts exist.** It guesses which train a release without a file belongs
  to from the absence of a file. A release from before the split would be flagged overdue for ever, or a silent train
  would be hidden by the artifacts beside it.
- **Release status inside `metrics.json`.** It would change the schema for a figure about the repository, not a
  commit.

## Consequences

- Until finance-tools publishes `metrics.json` at its release tags, no stored file matches its tags, and its two
  trains show as one repository-level status: the newest tag of either, counting every commit. Its `metrics.json`
  work is what splits them.
- An artifact is matched only through a file stored at its release tag. The rule has one known limit: a train that
  has never published a `metrics.json` is not known as a train. Its releases before the first stored file are ignored,
  and after it each is flagged as missing metrics. The page cannot age a train it was never told about, and telling
  it would need tag patterns, which the first decision rules out.
- The step costs, per source: one call for the repository, one per 100 releases, one compare per artifact or
  repository-level key (plus one per further 100 commits when counting by paths), one contents call per package, and
  one commit call per unreleased commit when counting by paths. The compare of a tag, a package's path check and a
  commit's files are each fetched once per source and shared across keys. `collect.yml` therefore allows 20 minutes.
  A commit's files are read from the first page only, at most 300: the collector does not page them, although the API
  pages up to 3000.
- Release status is current only as of the last daily run, and the page shows the age from the day it was generated.
