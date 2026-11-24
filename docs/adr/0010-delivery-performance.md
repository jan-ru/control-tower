---
status: Accepted
date: 2026-11-24
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0010: Show delivery performance per artifact, computed from its releases: frequency, lead time and fix releases

- **Accepted:** 2026-11-24, by the maintainer, in #21.
- **Component:** [`scripts/collect.py`](../../scripts/collect.py), [`scripts/report.py`](../../scripts/report.py),
  [`sources.toml`](../../sources.toml), `<owner>/<repo>/deliveries.json` on the `history` branch

## Context

[DORA](https://dora.dev)'s four keys measure how a team delivers software: **deployment frequency**, **lead time for
changes** (from a commit to that commit running in production), **change failure rate** (the share of deployments that
cause a failure that needs a fix) and **time to restore** a failed service. They are the common standard for this,
and they describe delivery, not the code, so they belong beside the health figures rather than in `metrics.json`.

Here a release is what goes to production: jan-ru/.github's ADR-0001 deploys only from a release tag, and every
source releases through it. The collector already lists every release and attributes each to an artifact through the
`metrics.json` stored at its tag (ADR-0007). So the four keys can be derived from what is collected, with "release"
in place of "deployment" and with no change in any repository. Three of them can be read from git and the releases;
the fourth cannot.

- **No incidents are recorded anywhere.** Nothing here says when a service failed or came back. That rules out time to
  restore, and leaves change failure rate to a proxy.
- **The proxy has to be readable from what is collected.** system-health#13 proposed: a release counts as failed
  when its release workflow failed, or when another release of the same artifact follows within 2 days. The second part
  is the usual proxy, a fix release. The first is not a change failure: a release run that fails before the release
  makes no release, and one that fails after it (a PDF, an image) failed in what it attached, not in the change it
  shipped. Release notes that say "fix" cannot be read reliably.
- **History is short.** The first releases with a stored `metrics.json` are from 2026-11-22 (finance-tools, cap-tools)
  and 2026-11-23 (my-svelte-app). A 90-day window will cover less than that for months, and the page must say so
  rather than show a rate over a few releases as if it were a trend.

## Decision

1. **Per artifact, from its attributed releases.** The releases counted are those ADR-0007 attributes to an artifact
   (or to the repository as a whole), from the repository's first release with a stored `metrics.json` onwards.
   Earlier releases have no artifact and are not counted. A release listed in `missing_metrics` is not counted either.
2. **Release frequency:** the number of an artifact's releases published in the last `dora_window_days` days (a
   setting in `sources.toml`, default 90), shown with the window's actual start: the later of the window's start and
   the artifact's first counted release.
3. **Lead time for changes:** for each counted release that has an earlier counted release of the same artifact, each
   commit in `compare/<previous tag>...<tag>`, counted as in ADR-0007: only the commits touching the artifact's
   `packages` when its file lists them, otherwise every commit, with the same fallbacks. A commit's lead time is from
   its **committer date** (on `main` that is when it was merged, since the repositories squash-merge) to the release's
   `published_at`. The page shows the **median over every such commit** of the releases in the window, and the number
   of commits it is over. The first counted release of an artifact has no previous one and adds no lead time.
4. **Fix releases (change failure rate):** a counted release is a *fix release* of the one before it when it is the
   next release of the same artifact and is published at most `fix_release_days` after it (a setting, default 2). The
   rate is the share of the window's settled releases that were followed by a fix release. A release is *settled* once
   it is more than `fix_release_days` old or has a next release; an unsettled one is counted in the frequency but not
   in the rate. The release workflow's result is not used.
5. **Time to restore is left out**, and the page says why: nothing records an incident. It can come with a later ADR
   when something is deployed that reports its health.
6. **Stored per repository** in `history/<owner>/<repo>/deliveries.json`, one entry per counted release, rewritten
   every run:

   ```json
   {"repo": "jan-ru/finance-tools", "checked_at": "<UTC ISO>",
    "releases": [{"artifact": "finance", "tag": "2026.11.29", "published_at": "…", "previous": "2026.11.22",
                  "commits": 41, "counted": "paths", "lead_time_hours": [1.5, 30.2, …]}]}
   ```

   `previous` and the lead times are left out for an artifact's first counted release. A release's commits do not
   change once it is published, so an entry already stored for a tag is reused and only new releases cost compares and
   commit lookups; a stored entry is recomputed only when its previous release changed (a deleted release). The file
   sits beside `releases.json` and is not a measurement. The figures of point 2 to 4 are computed by `report.py` from
   it, so changing a setting needs no new collection.
7. **On the page** (ADR-0006): a **Performance** section with one row per artifact: releases in the window, the median
   lead time (in hours under two days, else days) with its commit count, the fix-release rate as "f of s settled"
   and its percentage, and the window's start. Beside it stays the runtime figure the format already carries
   (Lighthouse). These are DORA's definitions with "release" for "deployment", and the section says so. The numbers are
   shown, never ranked or rated against DORA's performance bands: one maintainer's release cadence is not a team's,
   and the bands are survey quartiles, not targets. Nothing is added to **Needs attention**: these describe how the
   work goes, and ADR-0007's overdue flag already covers a stalled artifact.
8. **Failures** follow ADR-0007: a source whose releases or compares cannot be read keeps its previous
   `deliveries.json`, the run records the error, and the page marks a file over a day old as "checked N days ago".

Nothing is granted: the token already reads releases, compare and commits. Schema v1 does not change.

## Alternatives ruled out

- **A failed release workflow as a change failure** (system-health#13's proposal). It measures the release tooling,
  not the change shipped, and a run that failed before the release made none to count. It would also need the Actions
  API per release.
- **Fix releases detected from notes or labels** ("fix", "hotfix"). Not written consistently across the repositories,
  so not readable reliably.
- **Lead time from the author date, or from the pull request's first commit.** The author date of a squash-merged
  commit is the oldest commit in the PR, which measures how long the work took, not how long a merged change waited
  for a release. DORA's lead time starts at the commit to the trunk.
- **Means instead of medians.** One commit that waited a month, or a release after a long pause, would move a mean of
  a handful of releases far more than it describes the usual case.
- **Each repository computes its DORA figures in its release run.** It would need the same code in every repository,
  and a figure in `metrics.json` would freeze at the tag, while frequency and the fix-release rate change after it.
- **DORA's bands** (elite, high, medium, low) on the page. See point 7.

## Consequences

- **The Performance section is near empty at first.** Each artifact has one or two counted releases, so the
  frequency is a count over days and most lead times wait for a second release. The window's actual start makes that
  visible.
- **The first collection after this costs the most calls:** a compare per counted release, and with `packages` a
  commit lookup per commit not already looked up in that run. Later runs only do this for new releases.
- **Two settings join `sources.toml`:** `dora_window_days = 90` and `fix_release_days = 2`. Tags are CalVer by day,
  so a fix release is at the earliest the next day, and with 2 the next day and the day after count.
- **A release that fixes nothing but follows quickly**, for example an education release a day after the last,
  counts as a fix release. With one maintainer, that is the cost of a proxy that needs no labels. The rate is shown
  as counts beside the percentage, so a reader can see how few releases it is over.
- **It answers the Performance half of system-health#13's "Done when":** release frequency and lead time per artifact
  for finance-tools · finance and · education, from `releases`, with no change in any repository.
