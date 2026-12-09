# Infrastructure not yet in code

- **Status:** Draft, version 0.1, 2026-12-09
- **Governed by:** [System Control Policy](system-control.md), §3 (Complete)

Infrastructure that is still set by hand rather than declared in Alchemy code. This list only shrinks: a resource
leaves it when its code is merged, and nothing new is added to it. A change to a resource on the list is still made
only with the owner's approval.

| Resource | Repository | Where it is set today |
|---|---|---|
| Vercel project settings and environment variables | my-svelte-app | Vercel dashboard |
| Cloudflare Pages project for the API reference | my-svelte-app | Cloudflare dashboard |
| GitHub Actions secrets and variables | every repository in scope | GitHub settings |
| Alchemy's state (still local, in `github-config/.alchemy/`) | control-tower | the owner's machine |

To be completed: the resources of the other repositories in `sources.toml`.
