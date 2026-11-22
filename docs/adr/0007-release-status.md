---
status: Proposed
date: 2026-11-22
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0007: Show each repository's release status: the latest release per artifact, its age and the commits since

- **Proposed:** 2026-11-22, in #10.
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
  release with no such file, or with a file that names no artifact, counts for the repository as a whole, and two
  files at one tag give the release to each artifact. No tag patterns go into `sources.toml`.
- **Counting unreleased commits:** the commits on the default branch since the newest release of the artifact, from
  `compare/<tag>...<branch>`. An artifact whose file lists `packages` counts only the commits that touch one of
  those names as a path (the name itself, or anything below it); any other status counts every commit (`ahead_by`).
  A commit that touches two packages counts once. A package name that is no path on the branch (ADR-0004 does not
  require it to be one) makes the artifact fall back to counting every commit, and the report says which names had
  no path. It never shows 0 for that case.
- **Overdue:** a release is overdue after `release_overdue_days` days, 28 when `sources.toml` leaves it out. The
  flag is its own line in Needs attention, apart from "last measured N days ago", which is about metrics.
- **Never released:** a repository with no release shows "no release". It is not an error and raises no flag, as
  a source that has published nothing is not one today. A repository whose status has not been collected yet is
  shown as such and is not flagged either.
- **Stored in `releases.json`**, one per repository next to its artifact directories, rewritten every run with the
  time it was checked. It is not a measurement of a commit, so it stays out of `metrics.json` and schema v1 does
  not change. A repository whose releases cannot be read keeps its previous file, fails the run like a source that
  cannot be fetched, and the other sources go on.
- **Read-only:** the token already reads releases, branches, compare and commits. Nothing new is granted.

## Alternatives ruled out

- **Starting releases from here.** It would need write tokens to every repository and turn the observer into an
  actor (ADR-0001, ADR-0002). The page only shows what needs one.
- **Tag patterns in `sources.toml`** to tell artifacts apart. Each repository would have to be described twice, and
  a rename of a train would silently split its history. The stored files already name the artifact.
- **The artifact from the release's own `metrics.json` asset.** It is the same field, but unvalidated at that point.
- **`commits?sha=<branch>&path=<package>`**, one call per package. It lists a commit once per package, so a commit
  touching two would need de-duplicating, and a name that is no path returns nothing, which reads as 0.
- **Release status inside `metrics.json`.** It would change the schema for a figure about the repository, not a
  commit.

## Consequences

- Until finance-tools publishes `metrics.json` at its release tags, no stored file matches its tags, and its two
  trains show as one repository-level status: the newest tag of either, counting every commit. Its `metrics.json`
  work is what splits them.
- An artifact is matched through a file stored at its release tag, so a release before the first such file counts for
  the repository.
- The step costs two to three calls per source, plus one per package and one per unreleased commit when counting by
  paths. The commits of an artifact are fetched once per source, and a commit lists at most 300 files, which is not
  paged.
- Release status is current only as of the last daily run, and the page shows the age from the day it was generated.
