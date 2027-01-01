---
status: Accepted
date: 2027-01-01
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0055: The same six figures and the same groups of gates for every repository, worked out by the report app

- **Proposed:** 2027-01-01, for #259.
- **Accepted:** 2027-01-01, by the owner's merge of #261.
- **Component:** the app of [`report-app/`](../../report-app) and its [spec](../specs/report-app.md), and
  [`sources.toml`](../../sources.toml) ([spec](../specs/collector.md))
- **Amends:** [ADR-0050](0050-each-repository-reports-for-itself.md) point 3 and
  [ADR-0052](0052-the-receiver-and-the-report-app.md), under "The language": the app works out two things about one
  repository, the expected figures that are missing and the groups of gates. All other rules about one repository stay
  in the shared program, and the rest of both ADRs stands.
- **Related:** [ADR-0003](0003-metrics-format-v1.md) (left out is not measured),
  [ADR-0051](0051-the-report-format-version-1.md) (the report's format, which does not change)

## Context

The owner wants to see the same figures and the same kinds of checks for every repository, and to see at once what is
missing.

- Each repository measures what it chose to measure. A figure that is left out reads "Not measured", whether it was
  forgotten or has no meaning there. Nothing asks for attention.
- Each repository names its gates itself. So the same check has another name in each, and a kind of check that a
  repository does not have is not seen.
- The app has the list of `sources.toml` built in, and the latest report of each repository.

## Decision

1. **Six figures are expected of every repository,** and of each artifact when it releases several: tests, coverage,
   type errors, lint errors, secrets found and the OpenSSF Scorecard. Other figures, such as Lighthouse, are never
   counted as missing.
2. **A figure is measured, does not apply or is missing.** A missing one reads "Expected, not measured". It is a flag of
   level note, one per measurement. 0 is measured, and a measured value is always shown.
3. **That a figure does not apply is written in `sources.toml`,** as `not_applicable`, with a reason. control-tower is
   public, so the reason says what kind of code there is, and holds no figure or detail of a private repository. The
   list starts empty: each exception is a decision of the owner.
4. **The app works it out when it shows a page.** The report, its format, the receiver and the database do not change.
5. **The gates are shown in six groups, by the words in their names:** Tests, Types, Lint, Build, Dependencies and
   Features. The first group that fits counts, and a gate that fits none is under Other checks. The repository's own
   names stay visible. A group without a gate reads "Not reported" and is no flag. The words are general ones, because
   the code is public. They are in the [spec](../specs/report-app.md#the-expected-figures-and-the-groups-of-gates).

## Consequences

- Good: it works at once for every repository and for the reports that are already stored, with one deploy and without a
  change in any other repository.
- Good: the weekly email of #233 is made in the same place and can use the same rules.
- Bad: the summary of a repository's own run on GitHub does not show what is missing. Only the app does.
- Bad: there are more notes under Needs attention at first. That is the purpose.
- Bad: a name with a misleading word puts a gate in the wrong group. Its own name is next to it, so that it can be seen.
- Neutral: a new exception or a new word is a change here, and is seen after the next release and deploy.

## Alternatives considered

- **A new field in the report.** The summary of the repository's own run could then show the gaps too. But the
  receiver refuses a field it does not know, so this takes a release and a deploy of the receiver, then a second
  release, and then an update in every repository.
- **The exact names of each repository's gates, in a table.** No gate would be in a wrong group. But the table would
  show the names of private repositories' gates in public, and would be out of date after each new or renamed gate.
