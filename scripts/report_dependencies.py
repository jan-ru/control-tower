"""The Dependencies section of REPORT.md (docs/adr/0015-dependency-graph.md): the graph from dependencies.json and
the line pointing at DEPENDENCIES.md. Split from report.py (#186).
"""

from __future__ import annotations

import json
from pathlib import Path

from report_text import cell


DEPENDENCY_KINDS = {"workflow": "reusable workflow", "action": "action", "npm": "npm", "python": "Python",
                    "submodule": "submodule"}


def mermaid_text(text: str) -> str:
    return text.replace('"', "#quot;")


def dependencies_section(history: Path) -> list[str]:
    """The graph of how the repositories depend on each other and where they deploy, from dependencies.json
    (docs/adr/0015-dependency-graph.md, docs/adr/0039-deploy-targets.md)."""
    path = history / "dependencies.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    found = [e for r in data["repos"].values() for e in r["edges"]]
    edges = found + data["collected"] + data["declared"]
    deploys = data.get("deploys", [])
    names = sorted({*data["repos"], *(e["source"] for e in edges), *(e["target"] for e in edges),
                    *(d["repo"] for d in deploys)}, key=str.lower)
    one_owner = len({n.split("/")[0] for n in names}) == 1
    node = {n: f"n{i}" for i, n in enumerate(names)}

    def how(e: dict) -> str:
        return {"collects": f"collects {e['detail']}", "declared": e["detail"]}.get(e["kind"], DEPENDENCY_KINDS.get(e["kind"], e["kind"]))

    out = ["## Dependencies", "", "```mermaid", "flowchart LR"]
    out += [f'    {node[n]}["{mermaid_text(n.split("/")[1] if one_owner else n)}"]' for n in names]
    pairs: dict[tuple[str, str], list[dict]] = {}
    for e in edges:
        pairs.setdefault((e["source"], e["target"]), []).append(e)
    for (source, target), group in sorted(pairs.items(), key=lambda p: (p[0][0].lower(), p[0][1].lower())):
        text = mermaid_text(", ".join(dict.fromkeys(how(e) for e in group)))
        if all(e["kind"] == "declared" for e in group):
            out.append(f'    {node[source]} -. "{text}" .-> {node[target]}')
        else:
            out.append(f'    {node[source]} -- "{text}" --> {node[target]}')
    out += deploy_graph(deploys, node)
    out += ["```", "",
            "<sub>An arrow points from a repository to what it depends on. Solid: stated in its files or read by the "
            "collector; dashed: declared in `dependencies.toml`, which no file states"
            + ("; thick: where a repository deploys, declared in `dependencies.toml` with the workflow that does it"
               if deploys else "") + ".</sub>", ""]

    notes = [f"- **{r}** could not be read; its edges are from "
             f"{v['checked_at'][:10] if v.get('checked_at') else 'no earlier run (none shown)'}: {cell(v['error'])}"
             for r, v in sorted(data["repos"].items()) if "error" in v]
    notes += [f"- {e['source']} → {e['target']} is declared in `dependencies.toml` and now stated by a file or the "
              "collector: drop it there." for e in data.get("redundant", [])]
    notes += [f"- {d['repo']} deploys to {d['target']} through `{d['workflow']}`, which it no longer has: fix or drop "
              "the deploy in `dependencies.toml`." for d in deploys if d.get("found") is False]
    out += [*notes, *([""] if notes else [])]

    out += ["| From | To | How | Where |", "|---|---|---|---|"]
    for e in sorted(edges, key=lambda e: (e["source"].lower(), e["target"].lower(), e["kind"], e["detail"])):
        if e["kind"] == "declared":
            where = "`dependencies.toml`" + (f" · [source]({e['url']})" if e.get("url") else "")
        else:
            where = "`sources.toml`" if e["kind"] == "collects" else f"`{e['detail']}`"
            where = f"[{where}]({e['url']})" if e.get("url") else where
        kind = "declared" if e["kind"] == "declared" else "collected" if e["kind"] == "collects" else DEPENDENCY_KINDS.get(e["kind"], e["kind"])
        what = f"{kind}: {e['detail']}" if e["kind"] in ("declared", "collects") else kind
        out.append(f"| {e['source']} | {e['target']} | {cell(what)} | {where} |")
    out.append("")
    if deploys:
        out += ["| Repository | Deploys to | What | Workflow |", "|---|---|---|---|"]
        out += [f"| {d['repo']} | {cell(d['target'])} | {cell(d['detail'])} | [`{cell(d['workflow'])}`]({d['url']})"
                f"{' (missing)' if d.get('found') is False else ''} |" for d in deploys]
        out.append("")
    return out


def deploy_graph(deploys: list[dict], node: dict[str, str]) -> list[str]:
    """The deploy targets as one subgraph of rounded nodes, and a thick arrow per repository and target."""
    if not deploys:
        return []
    targets = {t: f"t{i}" for i, t in enumerate(sorted({d["target"] for d in deploys}, key=str.lower))}
    out = ['    subgraph deploy_targets["Deploy targets"]']
    out += [f'        {tid}(["{mermaid_text(t)}"])' for t, tid in targets.items()]
    out.append("    end")
    pairs: dict[tuple[str, str], list[str]] = {}
    for d in deploys:
        pairs.setdefault((d["repo"], d["target"]), []).append(d["detail"])
    for (repo, target), what in sorted(pairs.items(), key=lambda p: (p[0][0].lower(), p[0][1].lower())):
        out.append(f'    {node[repo]} == "{mermaid_text(", ".join(dict.fromkeys(what)))}" ==> {targets[target]}')
    return out


def third_party_line(history: Path) -> list[str]:
    """A link to DEPENDENCIES.md when the collector stored any components.json (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)."""
    if not any(history.glob("*/*/components.json")):
        return []
    return ["Third-party dependencies, their footprint and version drift: [DEPENDENCIES.md](DEPENDENCIES.md).", ""]
