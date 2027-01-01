# Approved third parties

- **Status:** Draft, version 0.12, 2027-01-01
- **Governed by:** [Information Protection Policy](information-protection.md), §7

Only a party listed here receives the system's information, and only the classes its row names. Only the owner adds,
changes or removes a row, by a pull request in control-tower.

[Where the system runs](../services.md) draws these parties as a map.

| Party | Used for | May receive |
|---|---|---|
| GitHub | Repositories, CI, issues, releases, container images (GHCR) | Public; Internal (a private repository's own report, in its workflow runs); Secret (repository secrets) |
| Vercel | Hosting my-svelte-app | Public; Secret (environment variables); Confidential in transit, only while a request is served |
| Cloudflare | Hosting the documentation sites (my-svelte-app, finance-tools, cap-tools, control-tower), businessglossary's public site and the public front door, `jrmuller.nl`; a-bos-effect's Worker, D1 database and Access; the report app, its receiver, database, login and weekly email ([ADR-0050](../adr/0050-each-repository-reports-for-itself.md)), and its traffic counts and the emails that warn about them ([ADR-0054](../adr/0054-traffic-counts-and-warnings.md)); Alchemy's state store, for infra, for a-bos-effect and for control-tower's github-config | Public; Internal (the repositories' reports, the combined view, the weekly records and the traffic counts); Confidential (the email addresses of the people who may sign in, and nothing else); Secret (its own token, and the Alchemy state) |
| Google | Sign-in (OAuth) | The signing-in person's identity, in transit |
| FMP, Yahoo, Eulerpool | Market data, and my-svelte-app's weekly check that their responses have not changed (the FMP and Eulerpool keys are GitHub Actions secrets there) | Public (tickers); Secret (their own key) |
| Anthropic (Claude) | AI agents | Public; Internal; Confidential, as far as the task needs |
| Kiro | AI agents | Public; Internal; Confidential, as far as the task needs |
| Hetzner (Storage Box) | The off-site backup ([Service Continuity Policy](service-continuity.md), §5): a Storage Box in Germany or Finland, under a processing agreement, written only over SSH by a sub-account limited to the backup's directory, with no snapshots of its own | Confidential, encrypted before it leaves the machine, so ciphertext only |
| Hetzner (Cloud server) | The server in project app-hosting, which runs the apps' Docker containers; next, the host that jan-ru/infra declares (its ADR-0001, §2). Kept in a project apart from the Storage Box, so its tokens cannot reach the backup | Public (container images); Secret (the containers' environment variables); Confidential in transit, only while a request is served |
| Coolify (hosted) | Deploying the containers from GitHub to the Hetzner server, until jan-ru/infra's host replaces it and Coolify is shut down (infra ADR-0001, §10) | Public (source and images); Secret (the apps' environment variables, and its access to the server) |
| Sentry | Observability: the errors, traces and logs that every app reports through OpenTelemetry (infra ADR-0001, §8) | Internal (errors, traces and logs, with personal data kept out by the app and scrubbed by Sentry; never Confidential); Secret (its own DSN and auth token) |
| Bitwarden (Secrets Manager, EU region) | The value of every key, which jan-ru/infra's deploy fetches (infra ADR-0001, §6) | Secret |
| Brightspace (the school's learning environment) | The source of a course's students' data. finance-tools' Brightspace extractor reads it through the owner's own signed-in browser and keeps the result in `finance-courses` ([Service Continuity Policy](service-continuity.md), §4). The school decides about that data ([Engagement](../procedures/engagement.md)) | Nothing is sent to it by the system. It already holds the students' data, which is Confidential |
