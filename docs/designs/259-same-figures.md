# Design: the same figures and the same names for the checks (#259)

- **Status:** for the owner's approval, 2027-01-01
- **Class:** architectural. A new ADR comes with the build (the next free number)

## Goal

The owner sees the same figures and the same groups of checks for every repository in the report app, and sees at once
which figure is missing.

## The main choice: the app works it out

The report's format does not change, and neither do the repositories. The app already has the list of `sources.toml`
built in. It compares each report with the fixed set when it shows the page.

- **Good:** one pull request, one release and one deploy. It works at once for all nine repositories and for reports that
  are already stored. The weekly summary (#233) is made in the same place and can use the same code.
- **Bad:** the summary of a repository's own workflow run on GitHub does not show the gaps, only the app does.

The alternative is a new field in the report. The receiver refuses a field it does not know (ADR-0052, point 4), so that
takes a release and a deploy for the receiver, a second release, and then an update in every repository.

## The figures

Six are expected of every repository, and of each artifact when it releases several: **tests, coverage, type errors, lint
errors, secrets found, OpenSSF Scorecard**.

Each has one of three states:

| State | When | Shown as |
|---|---|---|
| Measured | The report has it | The value |
| Does not apply | `sources.toml` says so | "Does not apply", with the reason |
| Missing | Neither | "Expected, not measured" |

A measured value is always shown, also when `sources.toml` says that it does not apply. The other figures, such as
Lighthouse, stay as they are, and are never counted as missing.

## Where one does not apply

A source in `sources.toml` gets an optional table, for example:

```toml
not_applicable = { type_errors = "It holds no code in a language with types" }
```

- `scripts/sources.py` refuses an unknown figure and an empty reason. Two sources of one repository must agree.
- control-tower is public. So a reason says what kind of code there is, and never a figure or a detail of a private
  repository.
- **The list starts empty.** Each exception is a decision of the owner, in a pull request of its own or together with others.

## Needs attention

One line per artifact, at the lowest level (⚪ note): "Expected, not measured: type errors, lint errors". It also counts in
the overview, as other notes do. A repository without any measurement keeps the one line that it has today.

## The names of the checks

The app puts each check in one of six groups, by the words in its name:

| Group | Words |
|---|---|
| Tests | test, tests, pytest, coverage |
| Types | typecheck, types, ty |
| Lint | lint, ruff, actionlint |
| Build | build |
| Dependencies | deps, deptry |
| Features | features |

- The first group that fits counts, in this order. A check that fits none is under **Other checks**.
- A group fails when one of its checks failed, and the page names that check. The repository's own names stay visible.
- A group without a check shows "Not reported", and is not a line under Needs attention.
- The table holds general words only, no names from private repositories.

## What changes

- **control-tower:** `sources.toml` (its description), `scripts/sources.py`, and in `report-app/` the built-in list, one new
  file with the rules (no database or network in it), the repository's page and the overview. With tests, the specs, an ADR
  and the changelog.
- **infra and the other repositories:** nothing. infra's next Deploy report app publishes it.
- **The stored reports, the database and the receiver:** nothing.

## Tests

- Each figure in each of the three states, and a measured 0 that is not taken for missing.
- A repository with two artifacts, where one lacks a figure.
- Each group with its words; a name with several words; an unknown name; a group with one failed check.
- `sources.toml` with an unknown figure, an empty reason and two sources that disagree.

## Risks

- **More lines under Needs attention at first.** That is the purpose, and they are notes.
- **A wrong group** when a name holds a misleading word. The own name is next to it, so that it can be seen.
