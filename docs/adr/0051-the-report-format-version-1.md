---
status: Accepted
date: 2026-12-30
decision-makers: Jan-Ru Muller (sole maintainer)
---
# ADR-0051: The report format, version 1: one closed file per repository per day, built field by field

- **Proposed:** 2026-12-30, for #229.
- **Accepted:** 2026-12-31, by the owner's merge of #237.
- **Component:** [`schema/report.v1.schema.json`](../../schema/report.v1.schema.json),
  [`examples/report/`](../../examples/report)
- **Related:** [ADR-0050](0050-each-repository-reports-for-itself.md) (each repository reports for itself),
  [ADR-0003](0003-metrics-format-v1.md) (the metrics format, whose rules this one follows),
  [ADR-0049](0049-development-tools-apart.md) (`development`, and its `null`)

## Context

Under ADR-0050 every repository makes a report about itself each day and sends it to an app outside GitHub. The report
is an interface: the program that makes it is taken by each repository in a version of its own, and the app that
receives it is built and released apart from them.

Three of the repositories are private. What the scripts keep about a repository holds more than the app needs, and some
of it should not leave GitHub: names of features and tests, source paths, and the text of errors, which could carry
anything (Information Protection Policy, §5). So the format has to say what may leave, and be able to refuse the rest.

The scripts that measure all this exist and are tested. They write some eight files in a history directory, without a
schema except for `metrics.json`.

## Decision

1. **One file per repository per day,** `report.json`, valid against `schema/report.v1.schema.json`. It says which
   repository, commit and run it comes from, and carries the measurements, releases, delivery figures, advisories,
   dependencies, jobs, production checks, counts, links to other repositories, and flags.
2. **The present scripts make it.** They run for one repository, from an empty directory, and a new script makes the
   report of what they stored.
3. **Built field by field.** Nothing that was read is copied whole, so a new field in a source never slips into a
   report.
4. **Closed everywhere, and limited.** An unknown field is an error, without the exception the metrics format makes for
   `extra`: here `extra` holds numbers and booleans only. Every list and every text has a limit. A report over 1 MB is
   refused before it is sent; the schema cannot say that, so the program does. The same schema is checked by the
   program before sending and by the app on receipt.
5. **Left out is not measured,** as in ADR-0003: never 0, never `null`. The one exception is `development`, which is
   `null` when an SBOM marks no development tools (ADR-0049). Without `artifact`, an entry is about the whole
   repository.
6. **What could not be read is named** under `not_read`: the part, and the class of the error (`HTTP 403`,
   `not readable`, `invalid`). The other parts are still reported. A part that is present and also named is incomplete:
   what it holds was read, and something that belongs to it was not.
7. **Left out on purpose:** the names of features, statements and tests; source paths, and with them the figures per
   package and the directories of a Dependabot entry; the text of an error; and the explanation beside a "not affected"
   analysis, which names files and tests. Of that analysis the report has the justification, one of CycloneDX's nine
   words. For the rest it has counts, and figures per artifact.
8. **Texts are plain and on one line,** without Markdown or HTML. Who shows them escapes them. A link leads to a
   workflow run or a release on GitHub, and a package is never a reference to a place on the machine.
9. **A new version is needed when a field changes its meaning or goes,** or when a report that was valid no longer is.
   It is a new schema file with the next number in `format`. A new optional field is not a new version, but the app
   must have it in its schema before a repository sends it, because the schema is closed.
10. **The app accepts the current version and the one before it.** `format` says which schema a report is checked
    against. The app takes a new version first, then the repositories, each when it takes the new workflow. The older
    version is dropped from the app when no repository sends it any more.

## Consequences

- Good: what may leave a private repository can be read in one file, and what is not in it is refused in two places.
- Good: the rules stay in the tested scripts, and the app needs none of them.
- Good: the examples pin the rules. Each file in `examples/report/invalid/` breaks one, and a test checks that it is
  refused for that reason and no other.
- Bad: a new field takes three steps: the schema, the app, the program.
- Bad: one value beyond a limit costs the whole part that holds it: the program leaves the part out and names it as
  `invalid`. A value outside the parts, such as in a flag, refuses the whole report. The limits are well above today's
  sizes for that reason.
- Bad: the app shows that an advisory does not affect a repository and in which of nine ways, but not the explanation.
  That stays in the release's SBOM.
- Bad: the schema cannot tell a source path from another text in a gate's name or a flag. The program decides what goes
  into them. It takes out a word with a slash, so a check's name may still hold the name of a subproject or a file:
  without it the app could not say which check failed.
- Neutral: the values of levels, areas, kinds and states are in the schema and in the scripts. Tests compare the two.

## Alternatives considered

- **A new program that builds the report directly.** Cleaner in the end, but the same rules would exist in two programs
  until the old collection stops (#235), and all their tests would be written again.
- **Send the files as they are, and let the app make sense of them.** The least work now, but the format would be eight
  files without a schema, private details would leave with them, and the rules would move to the app, against ADR-0050
  point 3.
- **An open schema,** where unknown fields are ignored. New fields would need no order of release, but a typo or a
  detail that does not belong would pass without a word.

## Amended, 2026-12-31: a report is at most 200 KB ([ADR-0052](0052-the-receiver-and-the-report-app.md))

Point 4: the limit is 200 KB (200,000 bytes) and no longer 1 MB. A larger `report.json` is not written, and the receiver
refuses one. The rest of this ADR is unchanged.
