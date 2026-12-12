# Where the system runs

GitHub holds the code, runs CI and keeps the records. Each other service has its own job: Vercel serves the app,
Cloudflare serves the documentation sites and a-bos-effect, Hetzner keeps the off-site backup and hosts containers,
and the market data providers and Google are called by the apps.

This map is drawn from the [approved third parties](policies/third-parties.md) and the
[infrastructure not yet in code](policies/infrastructure-not-in-code.md). Those lists are the source: a pull request
that changes one also changes this map.

```mermaid
flowchart LR
    subgraph GH["GitHub: code, CI, releases, records, GHCR"]
        direction TB
        MSA["my-svelte-app"]
        FT["finance-tools"]
        CT["cap-tools"]
        ABE["a-bos-effect"]
        CTRL["control-tower"]
    end

    OM["Owner's machine"]

    subgraph VC["Vercel"]
        VAPP["my-svelte-app"]
    end

    subgraph CF["Cloudflare"]
        direction TB
        P1["Pages: my-svelte-app<br/>API reference"]
        P2["Pages: finance-tools-docs<br/>behind Access"]
        P3["Pages: cap-tools docs<br/>behind Access, not deployed yet"]
        W["a-bos-effect:<br/>Worker, D1, Access"]
        AS["Alchemy state store"]
    end

    subgraph HZ["Hetzner"]
        direction TB
        SB["Storage Box<br/>project data-backup"]
        SRV["Server: containers<br/>project app-hosting"]
    end

    GOO["Google<br/>sign-in"]
    MD["FMP, Eulerpool, Yahoo<br/>market data"]
    AI["Anthropic (Claude), Kiro<br/>AI agents"]

    MSA -->|"deploys"| VAPP
    MSA -->|"deploys docs"| P1
    FT -->|"deploys docs"| P2
    CT -.->|"from a release, once set up"| P3
    OM -->|"deploys the stack"| W
    OM -->|"daily, encrypted, over SSH"| SB
    ABE -.->|"state moves here, issue 78"| AS
    CTRL -.->|"github-config state, issue 78"| AS
    VAPP -->|"sign-in"| GOO
    VAPP -->|"FMP, Eulerpool"| MD
    FT -->|"Yahoo"| MD
    AI -->|"work in"| GH
```

Solid arrows run today. Dashed arrows are planned and not running yet: cap-tools' docs wait on their Cloudflare
setup, and Alchemy's state is still on the owner's machine (#78).

The Hetzner server comes from the owner, not from the lists: the approved third parties name only the Storage Box.

## Who does what

| Service | Its job | What runs there |
|---|---|---|
| GitHub | Code, CI, issues, releases, container images | Every repository; the repository secrets |
| Vercel | The app | my-svelte-app |
| Cloudflare | Documentation sites, and a-bos-effect | Pages for my-svelte-app's API reference, `finance-tools-docs` and cap-tools' docs; a-bos-effect's Worker, D1 database and Access; Alchemy's state store; the Zero Trust organisation that Access needs |
| Hetzner | The off-site backup, and container hosting | A Storage Box in project data-backup ([Service Continuity Policy](policies/service-continuity.md), §5); a server for Docker containers in project app-hosting, kept apart so that its tokens cannot reach the backup |
| Google | Sign-in | The OAuth client of my-svelte-app |
| FMP, Eulerpool, Yahoo | Market data | Called by my-svelte-app (FMP, Eulerpool) and finance-tools (Yahoo) |
| Anthropic, Kiro | AI agents | Work in the repositories |
