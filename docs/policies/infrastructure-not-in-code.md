# Infrastructure not yet in code

- **Status:** Draft, version 0.6, 2026-12-17
- **Governed by:** [System Control Policy](system-control.md), §3 (Complete)

Infrastructure that is still set by hand rather than declared in Alchemy code. This list only shrinks: a resource
leaves it when its code is merged, and nothing new is added to it. A change to a resource on the list is still made
only with the owner's approval.

Repository settings and rulesets are already code (control-tower's `github-config`, ADR-0012) and are not listed, nor
are a-bos-effect's Worker, D1 database and Access application and policy (its `alchemy.run.ts`).

| Resource | Repository | Where it is set today |
|---|---|---|
| Alchemy's state (still local, in `github-config/.alchemy/`; moves to Cloudflare's state store, #78) | control-tower | the owner's machine |
| Vercel project, its settings and environment variables (Production and Preview) | my-svelte-app | Vercel dashboard |
| Cloudflare Pages project for the API reference | my-svelte-app | Cloudflare dashboard |
| Cloudflare Pages project `finance-tools-docs` | finance-tools | Cloudflare dashboard |
| Cloudflare Pages project for the documentation (`CLOUDFLARE_PAGES_PROJECT`) | cap-tools | Cloudflare dashboard |
| Container image packages on GHCR (`ghcr.io/jan-ru/finance-tools/*`) and their visibility | finance-tools | GitHub package settings |
| Actions secrets and variables: `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`, `VERCEL_TOKEN` | my-svelte-app | GitHub settings |
| Actions secrets: `CLAUDE_CODE_OAUTH_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | finance-tools | GitHub settings |
| Actions secret `METRICS_READ_TOKEN` | control-tower | GitHub settings |
| Actions secrets of cap-tools (see the note below) | cap-tools | GitHub settings |
| Deployment environments: `production` (finance-tools); `Production`, `Preview`, `github-pages` (my-svelte-app); `github-pages` (businessglossary); `copilot` (cap-tools, my-svelte-app, control-tower) | several | GitHub settings |
| Google OAuth client for Sign in with Google | my-svelte-app | Google Cloud console |
| Cloudflare Zero Trust organisation, set up once per account before Access works | a-bos-effect | Cloudflare dashboard |
| Actions secrets that `deploy.yml` reads (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `ABOS_ALLOWED_EMAIL`): not set today, so the stack is deployed from the owner's machine | a-bos-effect | GitHub settings |
| Storage Box in Hetzner project data-backup, and the sub-account that writes the off-site backup (missed until #109; no Alchemy resource exists for it) | none | Hetzner Console |
| Server in Hetzner project app-hosting, for Docker containers, deployed to through Coolify (missed until #109; replaced by jan-ru/infra's host, infra#1, then removed) | none | Hetzner Console |
| Coolify, a hosted service: its connection to the app-hosting server, its apps and their environment variables (missed until #109; shut down once infra's host runs, infra ADR-0001, §10) | several | Coolify dashboard |
| Sentry organisation, each app's project and its keys (missed until #109; moving into code as infra's `infra-sentry`, infra ADR-0001, §3) | several | Sentry dashboard |
| The System board (GitHub Project 4): its fields, columns and built-in workflows, among them the auto-add workflow for each repository (missed until #159; GitHub has no API to create or edit a workflow, so auto-add cannot be declared in code) | several | the board's web UI |

Note: cap-tools' `publish-docs.yml` reads `vars.CLOUDFLARE_PAGES_PROJECT` and Cloudflare credentials, but the
repository has no such variable, and its one secret has a name that is not a variable name. That entry needs the
owner's attention before it can be moved into code.
