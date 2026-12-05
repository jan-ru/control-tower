# Security policy

`control-tower` (formerly `system-health`) collects quality, security and performance metrics that the maintainer's other
repositories publish, and shows them in one report. It is a private, one-person project; only the
latest commit on `main` is supported.

## Reporting a vulnerability

This repository is private, so GitHub's **Report a vulnerability** button is not available here.
If you have access and find a security problem, tell the maintainer
([@jan-ru](https://github.com/jan-ru)) directly, or open an issue in this repository (only people
with access can see it). Do not mention it anywhere public.

Include what you found, where (file, commit or workflow), and how to reproduce it if you can.
Replies are best effort; expect an acknowledgement within about a week.

## In scope

- Code and workflows in this repository, including the collector and the token it uses to read
  other repositories (it should stay read-only).
- The metrics schema and the published report.

A problem in one of the observed repositories belongs with that repository.
