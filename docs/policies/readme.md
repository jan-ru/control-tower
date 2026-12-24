# README standard

- **Status:** Draft, version 0.1, 2026-12-24
- **Governed by:** [System Control Policy](system-control.md), §4
- **Decision record:** [ADR-0046](../adr/0046-one-standard-for-every-readme.md)

A reader who opens any jan-ru repository finds the same things in the same place: what it is, whether it is healthy, what
is in it, how to start and where the documentation is.

This covers the root `README.md` of every repository that control-tower's `github-config` manages (`managed` in
`Repos.ts`). READMEs elsewhere in a repository, such as those of packages in a monorepo, are the repository's own.

## 1. What a README holds

1. **Title.** The first line is `# <name>`: the repository's name on GitHub, without the owner.
2. **Badges.** Directly under the title, three at most:
   - **CI on `main`**, only where CI runs on pushes to `main`: GitHub's workflow badge with `?branch=main`.
   - **The latest release**, where the repository makes releases. A public repository uses shields.io's
     `github/v/release` badge. shields.io cannot read a private repository, so a private one uses GitHub's badge of the
     workflow that runs on the release tag, with `?event=push`. That badge shows whether the run passed, not the version.
   - **One more** that is useful there, such as the API docs.

   No badge holds a value typed by hand that can go stale, such as a version or a count. A repository with neither CI nor
   releases needs no badge.
3. **Mission.** A few sentences after the badges and before the first section.
4. **Sections.** Four second-level headings have a fixed name and order:

   | Heading | Holds | Required |
   |---|---|---|
   | `## Contents` | what is in the repository, and where | always |
   | `## Quick start` | the fewest steps to a working state | where there is something to run |
   | `## Documentation` | where the rest is written | always |
   | `## License and security` | the license, and how to report a vulnerability | where it applies |

   A repository adds its own sections wherever they fit. Only the order of these four is fixed.

## 2. When it binds

A new repository conforms when it [joins](../procedures/repository.md). An existing README conforms when it is next
changed for another reason. No pull request is opened only to conform ([Change](../procedures/change.md), §7).

## 3. How it is checked

`github-config check-live` reads each README and reports what it falls short on. What fell short on 2026-12-24 is accepted
per repository in `Repos.ts` (`readmeShortfalls`) and printed apart. Once a README no longer falls short on an accepted
point, `check-live` reports that too, and a pull request in control-tower removes the entry. The list only shrinks.

The check asks for a badge where `Repos.ts` lists required checks, whichever badge it is. A repository whose CI runs
only on pull requests and that makes no releases has neither badge named above; it uses its one free choice.

Not checked, and left to the reviewer:

- whether a badge's value can go stale, and whether its link works;
- whether the badges are the ones named above;
- whether a repository needs a `Quick start` or a `License and security`, and whether one exists under another name, such
  as `License`;
- whether a repository without required checks needs a badge;
- whether the badges stand directly under the title, rather than elsewhere above the first section.

A badge is recognised only when it is written as a Markdown image with its address in place, `![…](…)`, linked or not,
on a line above the first section that holds nothing but such images; neither the image's nor the link's address may
hold parentheses.
