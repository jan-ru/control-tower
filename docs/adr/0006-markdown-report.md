---
status: Accepted
date: 2026-11-20
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0006: Show the results as one Markdown page, written by the collector to the history branch

- **Accepted:** 2026-11-20, in #8.
- **Component:** [`scripts/report.py`](../../scripts/report.py), [`collect.yml`](../../.github/workflows/collect.yml),
  `REPORT.md` on the `history` branch

## Context

The collector stores each valid `metrics.json` on the `history` branch and lists the newest per repository and
artifact in `latest.json` (ADR-0002). Nothing shows them yet: reading the results means opening JSON files one by
one. The page in ADR-0001 is the missing part.

What the page has to do is small. There are three sources and a daily collection. The useful questions are what needs
attention today, how the repositories compare on the figures they share, and how a figure moved over time. The rules
of the format have to survive the display: a field left out was not measured and must not show as 0 (ADR-0003), an
advisory count means something only next to its scanner, and `extra` is shown but never compared.

This repository is private and so is most of what it collects. A page that GitHub serves to anyone who has the link
would publish what the private repositories measure.

## Decision

`scripts/report.py` renders what is stored into one Markdown file, `REPORT.md`, at the root of the `history` branch.
`collect.yml` runs it after every collection and also appends it to the run's summary. GitHub renders the file when it
is opened on the branch, with the repository's own access control.

- **Inputs:** `latest.json`, the stored files and `sources.toml`. The report fetches nothing, so it cannot show
  anything the collector did not validate.
- **Needs attention** comes first. It lists critical or high advisories, failed gates, failed tests, a newest
  measurement older than 7 days, and a source in `sources.toml` that has published nothing. Otherwise it says
  "Nothing."
- **Overview:** one row per repository and artifact, with the date linked to the CI run and the short commit, then
  gates, coverage, tests, advisories with their scanner, and the Lighthouse performance score.
- **One section per repository and artifact** with every figure the format has, the gates (collapsed when there is
  more than one), the packages (ADR-0004) and `extra` in small print, labelled as never compared.
- **Not measured is written out** as _not measured_ wherever a field is left out, and 0 stays 0.
- **Trends:** a Mermaid line chart of coverage per repository and artifact, over its newest 30 stored measurements.
  A repository with fewer than two measurements with coverage gets a line saying so instead of a chart.
- **Rewritten every run**, even when nothing new arrived, because the staleness flags depend on the day. Such a run
  commits with the message `report: refreshed`.
- **Standard library only**, like the collector, and tested in `scripts/test_report.py`, which also renders every
  valid example.

## Alternatives ruled out

- **GitHub Pages.** A rendered site with real charts. But Pages for a private repository needs a paid plan, and the
  site is public unless the plan is Enterprise Cloud, which would publish the private repositories' figures. It also
  needs a build and a deploy.
- **A static HTML page** committed to the branch. GitHub shows HTML files as source, so it has to be downloaded to be
  read.
- **A hosted dashboard** (Grafana, a spreadsheet, a BI tool). It needs an account, a data feed and access control of
  its own, for three sources.
- **An issue updated by the collector.** It renders the same Markdown and notifies on change. But an issue is edited
  in place with no history, and its notifications would be daily noise. The branch keeps every version of the report
  in its commits.
- **Charts as images** (rendered in CI). They work in any viewer, but need a plotting dependency, and the chart data
  is no longer readable in the file.

## Consequences

- `REPORT.md` is the page that ADR-0001 promises, and the README links to it.
- The `history` branch gets a commit every day, including days with no new measurement. Those commits change only
  `REPORT.md`.
- Mermaid's `xychart-beta` is a beta chart type. If GitHub stops rendering it, the chart shows as its source, which
  still lists the numbers, and the chart can be replaced without touching anything else.
- A figure added to the format later, such as Scorecard (ADR-0005), needs a change here to be shown. ADR-0005 asks
  for a per-check comparison, which would be its own table.
- If the report outgrows one page, the stored files and `latest.json` stay the same, so a different renderer can
  replace this one.

## Amended, 2026-12-30: the report is made per repository ([ADR-0050](0050-each-repository-reports-for-itself.md))

The report is rendered in each repository's own run and shown in that run's summary. The view over all repositories is
an app, not a page on the `history` branch. The rules for what is flagged, and _not measured_, stand. This takes
effect when #226 removes the branch. The rest of this ADR is unchanged.
