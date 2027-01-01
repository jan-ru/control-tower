---
status: Accepted
date: 2026-12-30
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0050: Each repository reports for itself, and one app behind a login brings the reports together

- **Proposed:** 2026-12-30, for #226.
- **Accepted:** 2026-12-30, by the owner's merge of #227.
- **Component:** the collection (`collect.yml` and the scripts it runs), the `history` branch, a new shared workflow,
  a receiver and an app on Cloudflare
- **Supersedes:** [ADR-0002](0002-pull-metrics-do-not-push.md) (pull, do not push) and
  [ADR-0036](0036-history-kept-at-least-a-year.md) (at least a year of history)
- **Amends:** [ADR-0006](0006-markdown-report.md), [ADR-0017](0017-cross-repo-index.md) point 1,
  [ADR-0018](0018-ct-cli.md) point 2, [ADR-0021](0021-static-browser.md) point 3, [ADR-0028](0028-the-quality-loop.md)
  point 3 and [ADR-0048](0048-one-front-door.md) point 6. Their other points stand.
- **Related:** [ADR-0001](0001-observe-centrally-gate-locally.md) (observe centrally),
  [ADR-0025](0025-python-for-ci-and-cli-typescript-for-browser-and-github.md) (the languages), jan-ru/infra's ADR-0001
  (infra owns the infrastructure)

## Context

control-tower collects from nine repositories, three of them private, with one token that can read them all. It keeps
the result on its `history` branch. ADR-0002 chose this when control-tower was private. It is public now, so one
public place describes repositories with different readers.

The owner wants the report as an app behind a login, for themselves and a few people they invite. The question is
where the data comes from and where it stays.

Each repository can already do most of the work: it measures itself in a shared format (ADR-0003), and what the
collection reads from it should be within reach of its own token (#226 checks this per figure before the trial).
ADR-0002 ruled out pushing because every repository would need a write token for control-tower, and their pushes would
race. Neither holds when the receiver is a service: GitHub signs
a short-lived token that proves which repository is calling, so there is no key to store, and each repository has a
place of its own.

## Decision

1. **Each repository makes its own report every day,** with one shared workflow from control-tower and its own
   `GITHUB_TOKEN`. The report shows in the summary of that run, so it has the repository's readers: a private
   repository's report is private, a public one's is public.
2. **Each repository sends its report to the app.** The receiver takes the repository's identity from GitHub's signed
   token, never from the report, and accepts only listed repositories, their default branch and the shared workflow.
   No key is stored.
3. **The rules about one repository are applied in its report,** by the shared program. The app adds what needs
   several repositories or weeks, and flags a report that is missing.
4. **The combined view is private:** an app on Cloudflare behind a login with a one-time code by email, for a list of
   readers.
5. **Only weekly records are kept, 53 of them:** the current week and the 52 before it, so a week can be compared with
   the same week a year earlier. A daily report is replaced by the next one. The oldest weekly record is deleted when
   a new one is made, in the second copy too.
6. **The app makes the weekly summary,** every Sunday before the weekly review, and sends a short email that names no
   repository and no detail. It takes the place of the daily issue about what got worse.
7. **The index of features, specs and tests is no longer published.** `ct` and the browser page work on an index built
   on the owner's machine. The reports carry its counts only.
8. **The front door reads a small public file of its own,** with only the figures it shows today.
9. **The old collection runs beside the new one until the figures agree.** Then `collect.yml`, its token and the
   `history` branch are removed. Its data is not moved: the weekly records start empty.

## Consequences

- Good: who may read a report follows from the repository, and nobody has to decide it per figure.
- Good: no token that reads every repository, and none that expires.
- Good: one repository's failure does not stop the others' reports.
- Good: less is kept, for a fixed time.
- Bad: nine daily runs instead of one. Those of the three private repositories use Actions minutes.
- Bad: a changed rule or format reaches a repository only when it takes the new version of the workflow. The app has
  to accept the previous version of the format as well.
- Bad: a run that never starts reports nothing, and GitHub switches off the schedule of a public repository after 60
  days without activity. Only the app can notice.
- Bad: what changes and changes back within a week is not seen, except for what the weekly record keeps by date:
  failed jobs, missing reports, new critical advisories and failed production checks.
- Bad: the weekly records exist nowhere else and cannot be rebuilt. The second copy is with the same provider.
- Bad: the comparison with a year earlier has nothing to compare with until the records are a year old.
- Bad: the features browser has no public data any more, and there is none in the app at first.
- Neutral: the Information Protection Policy, the approved third parties and the System Control Policy change before
  the first private report is sent. The epic lists the changes.
- Neutral: public repositories' reports stay public, their open advisories included. Anyone can work those out from
  the component list of their releases.

## Alternatives considered

- **A private repository for the data,** with the central collection as it is. Less work, but it keeps the token that
  reads everything, and one more repository to look after.
- **The app fetches the reports from GitHub.** It would need a token on Cloudflare that also reads the private source
  code.
- **The report on a branch in each repository.** It needs write access, keeps every old version in git, and puts more
  than Public information in a repository, which the Information Protection Policy (§5) does not allow.
- **Keeping the daily reports for a year.** Most days are the same as the day before. The weekly record keeps by date
  what matters by day.
- **The app applies all the rules.** One place to change them, but it means rewriting tested Python in TypeScript, and
  a repository's own report would show figures without a judgment.
- **The weekly summary as an issue in a private repository.** GitHub would send the email, but the app would need
  write access to it, and the summary would be in two places.

## Amended, 2027-01-01: the app works out the missing figures and the groups of gates ([ADR-0055](0055-the-same-figures-for-every-repository.md))

Point 3: the app works out two things about one repository itself, from its report and `sources.toml`: which expected
figures are missing, and the groups in which its gates are shown. All other rules about one repository stay in the
shared program. The rest of this ADR is unchanged.
