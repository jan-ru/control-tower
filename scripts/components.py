#!/usr/bin/env python3
"""The third-party components of a release, read from its CycloneDX SBOM (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md).

Pure functions, no I/O. scripts/collect.py calls `tree` on each latest release's sbom.cdx.json, the bytes it already
downloads for the advisories (ADR-0008), and `document` to build history/<owner>/<repo>/components.json from those trees
(one entry per release, plus the totals of every release ever read, carried over from the previous file);
scripts/third_party.py renders DEPENDENCIES.md from that file.

The root is `metadata.component`; its `dependsOn` in `dependencies` lists the direct dependencies. A direct dependency's
footprint is the number of components reachable from it, itself included, that no other direct dependency reaches:
what leaves the artifact with it. An SBOM without that graph keeps its total only.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import datetime, timezone

DEV_PROPERTY = "cdx:npm:package:development"


def _bom(content: bytes) -> dict:
    try:
        bom = json.loads(content)
    except ValueError as error:
        raise ValueError(f"not JSON: {error}") from None
    if not isinstance(bom, dict) or bom.get("bomFormat") != "CycloneDX":
        raise ValueError("not a CycloneDX SBOM (bomFormat is not CycloneDX)")
    return bom


def _all(bom: dict) -> list[dict]:
    """Every component, nested ones included."""
    found, pending = [], list(bom.get("components") or [])
    while pending:
        component = pending.pop()
        if not isinstance(component, dict):
            raise ValueError("a component is not a JSON object")
        found.append(component)
        pending += component.get("components") or []
    return found


def _versioned(purl: object) -> str | None:
    """The purl without qualifiers and subpath, or None when it has no version (an npm scope's `@` is no version)."""
    if not isinstance(purl, str) or not purl.startswith("pkg:"):
        return None
    bare = purl.split("#")[0].split("?")[0]
    return bare if bare.rsplit("/", 1)[-1].partition("@")[2] else None


def split_purl(purl: str) -> tuple[str, str, str]:
    """(ecosystem, name, version) of a purl; the name percent-decoded, an npm scope kept: `@scope/name`."""
    bare = purl.split("#")[0].split("?")[0].removeprefix("pkg:")
    ecosystem, _, rest = bare.partition("/")
    path, _, last = rest.rpartition("/")
    name, _, version = last.partition("@")
    return ecosystem, urllib.parse.unquote(f"{path}/{name}" if path else name), version


def _name(component: dict) -> str:
    group = component.get("group")
    return f"{group}/{component.get('name', '')}" if group else component.get("name", "")


def _scope(component: dict) -> str:
    dev = any(isinstance(p, dict) and p.get("name") == DEV_PROPERTY and p.get("value") == "true"
              for p in component.get("properties") or [])
    return "dev" if dev else "runtime"


def tree(content: bytes) -> dict:
    """What is stored for one release's SBOM (see the module docstring). ValueError when it is no CycloneDX JSON."""
    bom = _bom(content)
    found = _all(bom)
    purls = sorted({p for c in found if (p := _versioned(c.get("purl")))})
    metadata = bom.get("metadata")
    root_component = metadata.get("component") if isinstance(metadata, dict) else None
    root = root_component.get("bom-ref") if isinstance(root_component, dict) else None
    dependencies = bom.get("dependencies")
    graph = {}
    for d in dependencies if isinstance(dependencies, list) else []:
        if isinstance(d, dict) and isinstance(d.get("ref"), str):
            depends_on = d.get("dependsOn")
            graph[d["ref"]] = [r for r in depends_on if isinstance(r, str)] if isinstance(depends_on, list) else []
    if not isinstance(root, str) or root not in graph:
        return {"graph": False, "totals": {"all": len(found)}, "components": purls}
    by_ref = {c["bom-ref"]: c for c in found if isinstance(c.get("bom-ref"), str)}
    direct = [r for r in dict.fromkeys(graph[root]) if r in by_ref]

    def reach(start: str) -> set[str]:
        seen, stack = {start}, [start]
        while stack:
            for ref in graph.get(stack.pop(), []):
                if ref in by_ref and ref not in seen:
                    seen.add(ref)
                    stack.append(ref)
        return seen

    reaches = {d: reach(d) for d in direct}
    rows = []
    for d in direct:
        others = set().union(*(reaches[o] for o in direct if o != d))
        component = by_ref[d]
        purl = component.get("purl")
        rows.append({"name": _name(component), "version": component.get("version", ""),
                     "ecosystem": split_purl(purl)[0] if isinstance(purl, str) and purl.startswith("pkg:") else "unknown",
                     "scope": _scope(component), "footprint": len(reaches[d] - others)})
    rows.sort(key=lambda r: (-r["footprint"], r["name"].lower()))
    return {"graph": True, "totals": {"direct": len(direct), "transitive": len(found) - len(direct), "all": len(found)},
            "direct": rows, "components": purls}


def document(repo: str, entries: list[dict], previous: dict | None, published: dict[str, str], now: datetime) -> dict:
    """components.json: this run's entries, and one totals row per (artifact, tag) ever read, newest first.

    `previous` is the file the last run wrote (None when there is none); `published` maps a tag to its published_at.
    """
    rows = {(t.get("artifact"), t["tag"]): t for t in (previous or {}).get("totals", [])}
    for e in entries:
        head = {"artifact": e["artifact"]} if "artifact" in e else {}
        rows[(e.get("artifact"), e["tag"])] = {**head, "tag": e["tag"], "published_at": published.get(e["tag"], ""),
                                               **e["totals"]}
    return {"repo": repo, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "releases": entries,
            "totals": sorted(rows.values(), key=lambda t: t["published_at"], reverse=True)}
