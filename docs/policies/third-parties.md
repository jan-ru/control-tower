# Approved third parties

- **Status:** Draft, version 0.3, 2026-12-09
- **Governed by:** [Information Protection Policy](information-protection.md), §7

Only a party listed here receives the system's information, and only the classes its row names. Only the owner adds,
changes or removes a row, by a pull request in control-tower.

| Party | Used for | May receive |
|---|---|---|
| GitHub | Repositories, CI, issues, releases, container images (GHCR) | Public; Secret (repository secrets) |
| Vercel | Hosting my-svelte-app | Public; Secret (environment variables); Confidential in transit, only while a request is served |
| Cloudflare | Hosting the documentation sites (my-svelte-app, finance-tools, cap-tools); a-bos-effect's Worker, D1 database and Access; Alchemy's state store for a-bos-effect | Public; Secret (its own token, and the Alchemy state) |
| Google | Sign-in (OAuth) | The signing-in person's identity, in transit |
| FMP, Yahoo, Eulerpool | Market data | Public (tickers); Secret (their own key) |
| Anthropic (Claude) | AI agents | Public; Internal; Confidential, as far as the task needs |
| Kiro | AI agents | Public; Internal; Confidential, as far as the task needs |

To be confirmed: the provider of control-tower's Alchemy remote state. a-bos-effect already keeps its state in
Cloudflare's state store. The provider is added here, with the classes it may hold (Secret), before control-tower's
state moves.
