# Security policy

`control-tower` (formerly `system-health`) collects quality, security and performance metrics that the maintainer's other
repositories publish, and shows them in one report. It is a public, one-person project; only the
latest commit on `main` is supported.

## Reporting a vulnerability

Report it **privately**, through the repository's **Security → Report a vulnerability** (a GitHub
private security advisory). Do not open a public issue or pull request for a security problem.

Include what you found, where (file, commit or workflow), and how to reproduce it if you can.
Replies are best effort; expect an acknowledgement within about a week.

## In scope

- Code and workflows in this repository, including the collector and the token it uses to read
  other repositories (it should stay read-only).
- The metrics schema and the published report.

A problem in one of the observed repositories belongs with that repository.
