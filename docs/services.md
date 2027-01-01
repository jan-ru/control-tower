# Where the system runs

GitHub holds the code, runs CI and keeps the records. Each other service has its own job: Vercel serves the app,
Cloudflare serves the front door, the documentation sites, the business glossary and a-bos-effect, Coolify deploys the containers to
the Hetzner server, Hetzner also keeps the off-site backup, Sentry receives what the apps report, and Google and the
market data providers are called by the apps.

jan-ru/infra is the one repository that changes this infrastructure, and Bitwarden will hold the values of its keys
([infra ADR-0001](https://github.com/jan-ru/infra/blob/main/docs/adr/0001-infra-owns-infrastructure-and-keys.md)).
Its host replaces Coolify and the current server.

This map is drawn from the [approved third parties](policies/third-parties.md), the
[infrastructure not yet in code](policies/infrastructure-not-in-code.md) and infra's ADR-0001. Those are the source: a
pull request that changes one also changes this map.

```mermaid
flowchart LR
    subgraph GH["GitHub: code, CI, releases, records, GHCR"]
        direction TB
        MSA["my-svelte-app"]
        FT["finance-tools"]
        CT["cap-tools"]
        ABE["a-bos-effect"]
        CTRL["control-tower"]
        INFRA["infra"]
    end

    OM["Owner's machine"]
    COOL["Coolify (hosted)<br/>to be shut down"]
    BW["Bitwarden<br/>key values"]

    subgraph VC["Vercel"]
        VAPP["my-svelte-app"]
    end

    subgraph CF["Cloudflare"]
        direction TB
        P1["Pages: my-svelte-app<br/>API reference"]
        P2["finance-tools docs:<br/>Worker, behind Access"]
        P3["cap-tools docs:<br/>Worker, behind Access"]
        P4["control-tower docs:<br/>Worker, behind Access"]
        P5["Front door, jrmuller.nl:<br/>Worker, public"]
        W["a-bos-effect:<br/>Worker, D1, Access"]
        G["businessglossary site:<br/>Worker, public"]
        RCV["Report receiver:<br/>Worker, public"]
        RAPP["Report app:<br/>Worker, behind Access"]
        CNT["Traffic count:<br/>Worker, every hour,<br/>no address"]
        RDB[("Latest reports:<br/>D1, in the EU")]
        AS["Alchemy state store"]
    end

    subgraph HZ["Hetzner"]
        direction TB
        SRV["Server: containers<br/>project app-hosting"]
        HOST["Host: Docker swarm, Rivet<br/>infra PR 1, not deployed yet"]
        SB["Storage Box<br/>project data-backup"]
    end

    SEN["Sentry<br/>errors, traces, logs"]
    GOO["Google<br/>sign-in"]
    MD["FMP, Eulerpool, Yahoo<br/>market data"]
    AI["Anthropic (Claude), Kiro<br/>AI agents"]

    MSA -->|"deploys"| VAPP
    MSA -->|"deploys docs"| P1
    GH -->|"source and images"| COOL
    COOL -->|"deploys containers"| SRV
    INFRA -->|"deploys the site"| G
    INFRA -->|"deploys the docs of a release"| P2
    INFRA -->|"deploys the docs of a release"| P3
    INFRA -->|"deploys the docs of a release"| P4
    INFRA -->|"deploys the front door of a control-tower release"| P5
    INFRA -->|"state, encrypted"| AS
    INFRA -->|"deploys, from a control-tower release"| RCV
    INFRA -->|"deploys, from a control-tower release"| RAPP
    CTRL -->|"its daily report"| RCV
    RCV -->|"stores"| RDB
    RDB -->|"is read by"| RAPP
    INFRA -.->|"deploys, from a control-tower release"| CNT
    CNT -.->|"stores the counts, issue 255"| RDB
    INFRA -.->|"deploys, replacing Coolify"| HOST
    INFRA -.->|"fetches key values"| BW
    OM -->|"deploys the stack"| W
    OM -->|"daily, encrypted, over SSH"| SB
    ABE -.->|"state moves here, issue 78"| AS
    CTRL -.->|"github-config state, issue 78"| AS
    VAPP -->|"OpenTelemetry"| SEN
    SRV -->|"OpenTelemetry"| SEN
    VAPP -->|"sign-in"| GOO
    VAPP -->|"FMP, Eulerpool"| MD
    VAPP -->|"Yahoo"| MD
    FT -->|"Yahoo"| MD
    AI -->|"work in"| GH
```

Solid arrows run today. Dashed arrows are planned and not running yet: the Alchemy state of a-bos-effect and
control-tower is still on the owner's machine (#78), and infra's host and its use of Bitwarden come with infra#1 and
the steps after it. The report receiver, the report app and their database run on Cloudflare
([ADR-0052](adr/0052-the-receiver-and-the-report-app.md), #230). control-tower's report is the first to go there; the
other repositories follow (#231, #232). The Worker that reads Cloudflare's counts of the traffic every hour, and warns
the owner by email near the limit, is built and not deployed yet ([ADR-0054](adr/0054-traffic-counts-and-warnings.md),
#255).

Every app reports to Sentry through OpenTelemetry, wherever it runs (infra ADR-0001, §8). The map draws that from the
two hosts that run apps outside Cloudflare. The report receiver, the report app and the traffic count are the
exception: they send nothing to Sentry. The first two write one line per request to their own log, and the count a few
per run.

## Who does what

| Service | Its job | What runs there |
|---|---|---|
| GitHub | Code, CI, issues, releases, container images | Every repository; the repository secrets, among them my-svelte-app's FMP and Eulerpool keys for its weekly source check |
| Vercel | The app | my-svelte-app |
| Cloudflare | The front door, documentation sites, the business glossary, and a-bos-effect | Pages for my-svelte-app's API reference; the Workers that serve the front door at `jrmuller.nl` and businessglossary's site at `glossary.jrmuller.nl`, both open to everyone, and the docs of cap-tools, finance-tools and control-tower at `cap-docs.jrmuller.nl`, `finance-docs.jrmuller.nl` and `control-docs.jrmuller.nl`, each behind an Access login; a-bos-effect's Worker, D1 database and Access; the report receiver at `intake.jrmuller.nl`, open to everyone, and the report app at `report.jrmuller.nl`, behind an Access login, with one D1 database; planned, the hourly traffic count, a Worker without an address that uses the same database; Alchemy's state store; the Zero Trust organisation that Access needs |
| Coolify | Deploying the containers to the Hetzner server, until infra's host replaces it | A hosted service, holding the apps' environment variables |
| Hetzner | Container hosting, and the off-site backup, in two projects | A server for Docker containers in project app-hosting, and next infra's host with Docker swarm and Rivet; a Storage Box in project data-backup ([Service Continuity Policy](policies/service-continuity.md), §5). Kept apart, so a token for the servers cannot reach the backup |
| Sentry | Observability | Each app's project, receiving errors, traces and logs through OpenTelemetry |
| Bitwarden | The values of the keys | Secrets Manager, EU region, read by infra's deploy |
| Google | Sign-in | The OAuth client of my-svelte-app |
| FMP, Eulerpool, Yahoo | Market data | Called by my-svelte-app (FMP, Eulerpool, Yahoo) and finance-tools (Yahoo) |
| Anthropic, Kiro | AI agents | Work in the repositories |
