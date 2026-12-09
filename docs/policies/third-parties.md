# Approved third parties

- **Status:** Draft, version 0.2, 2026-12-09
- **Governed by:** [Information Protection Policy](information-protection.md), §7

Only a party listed here receives the system's information, and only the classes its row names. Only the owner adds,
changes or removes a row, by a pull request in control-tower.

| Party | Used for | May receive |
|---|---|---|
| GitHub | Repositories, CI, issues, releases, container images (GHCR) | Public; Secret (repository secrets) |
| Vercel | Hosting my-svelte-app | Public; Secret (environment variables); Confidential in transit, only while a request is served |
| Cloudflare | Hosting the documentation sites (my-svelte-app, finance-tools, cap-tools) | Public; Secret (its own token) |
| Google | Sign-in (OAuth) | The signing-in person's identity, in transit |
| FMP, Yahoo, Eulerpool | Market data | Public (tickers); Secret (their own key) |
| Anthropic (Claude) | AI agents | Public; Internal; Confidential, as far as the task needs |
| Kiro | AI agents | Public; Internal; Confidential, as far as the task needs |

To be confirmed: the provider of Alchemy's remote state. It is added here, with the classes it may hold (Secret), before
the state moves.
