# How the governance documents fit together

The vision says why, the policies say what must hold, and the procedures say how. The records show that the
procedures ran.

This map is drawn from the documents' headers. Each one names the document above it in a **Governed by** or
**Carries out** line, and each solid arrow below is one of those lines, labelled with the sections it cites. The headers
are the source: a pull request that changes one also changes this map.

```mermaid
flowchart TB
    V["<b>Vision</b><br/>what the system is for"]

    subgraph Policies["Policies: what must hold"]
        direction LR
        SCP["<b>System Control Policy</b><br/>scope, objectives, roles"]
        IPP["<b>Information Protection Policy</b><br/>classes, where, retention, GDPR"]
        SCont["<b>Service Continuity Policy</b><br/>backups, recovery"]
        SLP["<b>Service Level Policy</b><br/>services, targets"]
        DEL["Delegation schedule<br/>D-1 release, D-2 incident,<br/>D-3 Dependabot merges"]
        INF["Infrastructure not yet in code"]
        TP["Approved third parties"]
        READ["README standard"]
    end

    subgraph Procedures["Procedures: how"]
        direction LR
        CH["<b>Change</b><br/>issue, pull request, the owner merges"]
        REPO["<b>Repository</b><br/>joins or leaves the system"]
        ENG["<b>Engagement</b><br/>a client or a course"]
        INC["<b>Incident</b><br/>contain, report, assess, prevent"]
        WR["<b>Weekly review</b><br/>Sundays"]
    end

    subgraph Records["Records: the evidence"]
        direction LR
        RPR["Pull request with its issue,<br/>ADRs, as-built specs"]
        RENG["engagement.toml, deletions.toml<br/>(in the data store, Confidential)"]
        RINC["Incident issue"]
        RWR["Weekly review issue"]
    end

    V --> SCP
    V --> IPP
    V --> SCont
    V --> SLP

    SCP -->|"§5, §6"| DEL
    SCP -->|"§3"| INF
    SCP -->|"§4"| READ
    IPP -->|"§7"| TP

    SCP -->|"§2–§5, §9"| CH
    SCP -->|"§2, §9"| REPO
    IPP -->|"§7, §10"| REPO
    IPP -->|"§3–§8"| ENG
    IPP -->|"§9"| INC
    SCP -->|"§6"| INC
    DEL -->|"D-2"| INC
    SCP -->|"§3, §7"| WR
    IPP -->|"§6, §8"| WR
    SCont -->|"§5"| WR
    SLP -->|"§6, §7"| WR
    SLP -->|"§5"| INC
    SLP -->|"§3, §6"| ENG

    CH --> RPR
    REPO --> RPR
    ENG --> RENG
    INC --> RINC
    WR --> RWR

    WR -.->|"each January"| V
    WR -.->|"each January"| Policies
```

The dotted arrows run upward: in the first weekly review of January, the vision, the policies and the procedures are
reviewed.

## The layers

- **[Vision](vision.md).** A point on the horizon, not a rule: what the system is for and whom it serves. Each
  repository's own mission fits under it.
- **Policies.** Rules that must hold.
  - The [System Control Policy](policies/system-control.md) covers the system itself.
  - The [Information Protection Policy](policies/information-protection.md) covers the information in it.
  - The [Service Continuity Policy](policies/service-continuity.md) covers getting it back after a loss.
  - The [Service Level Policy](policies/service-level.md) covers what its users may count on: the catalogue of
    services and their targets.

  Two of them keep lists: the [delegation schedule](policies/delegations.md), the
  [infrastructure not yet in code](policies/infrastructure-not-in-code.md) and the
  [approved third parties](policies/third-parties.md).

  The [README standard](policies/readme.md) says what every repository's README holds.
- **Procedures.** How the policies are carried out:
  - [change](procedures/change.md);
  - a [repository joining or leaving](procedures/repository.md);
  - an [engagement](procedures/engagement.md);
  - an [incident](procedures/incident.md);
  - the [weekly review](procedures/weekly-review.md).
- **Records.** The proof that the procedures ran: pull requests and their issues, [ADRs](adr/README.md), as-built specs,
  the incident and weekly review issues, and the history branch that the daily collector writes and the weekly review
  reads. Public records name no client, only counts.

## Worth knowing

- **Decisions sit beside the map.** An ADR says why a policy is as it is ([Change](procedures/change.md), §8). Three
  shape the whole set:
  - [ADR-0029](adr/0029-company-data-is-confidential-and-lives-in-a-store-per-company.md): company data and its stores.
  - [ADR-0030](adr/0030-several-views-of-one-model.md): several views of one model.
  - [ADR-0031](adr/0031-itil-4-is-the-reference-for-the-practices.md): ITIL 4 as the reference. Each policy and
    procedure names its ITIL 4 practice, the new ones now and the others when they are next changed.
- **The company's own controls live in a-bos.** They sit outside this map, which holds only the controls of the system
  itself ([ADR-0030](adr/0030-several-views-of-one-model.md)).
- **Everything is still a draft.** Approving a policy as version 1.0 needs an ADR ([Change](procedures/change.md), §8).
