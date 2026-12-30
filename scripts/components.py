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
from collections import Counter
from datetime import datetime, timezone

DEV_PROPERTY = "cdx:npm:package:development"


def bom(content: bytes) -> dict:
    """The SBOM as a dict. ValueError when it is no CycloneDX JSON (collect.py's advisories read it the same way)."""
    try:
        bom = json.loads(content)
    except ValueError as error:
        raise ValueError(f"not JSON: {error}") from None
    if not isinstance(bom, dict) or bom.get("bomFormat") != "CycloneDX":
        raise ValueError("not a CycloneDX SBOM (bomFormat is not CycloneDX)")
    return bom


def all_components(sbom: dict) -> list[dict]:
    """Every component, nested ones included. ValueError for a component that is no JSON object."""
    found, pending = [], list(sbom.get("components") or [])
    while pending:
        component = pending.pop()
        if not isinstance(component, dict):
            raise ValueError("a component is not a JSON object")
        found.append(component)
        pending += component.get("components") or []
    return found


def versioned(purl: object) -> str | None:
    """The purl without qualifiers and subpath, or None when it has no version (an npm scope's `@` is no version).

    The same purl collect.py sends to OSV, so advisories.json and components.json agree on what has a version.
    """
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


def _marked(component: dict) -> bool:
    """A `properties` that is no list marks nothing."""
    properties = component.get("properties")
    return isinstance(properties, list) and any(
        isinstance(p, dict) and p.get("name") == DEV_PROPERTY and p.get("value") == "true" for p in properties)


def _scope(component: dict) -> str:
    return "dev" if _marked(component) else "runtime"


def development_tools(found: list[dict]) -> list[dict]:
    """The components marked as development dependencies (docs/adr/0049-development-tools-apart.md).

    A version that is also listed without the mark is part of the product, so it is not among them.
    """
    product = {versioned(c.get("purl")) for c in found if not _marked(c)} - {None}
    return [c for c in found if _marked(c) and versioned(c.get("purl")) not in product]


def tree(content: bytes, development_apart: bool = False) -> dict:
    """What is stored for one release's SBOM (see the module docstring). ValueError when it is no CycloneDX JSON.

    With `development_apart`, the development tools are left out, also of the graph.
    """
    sbom = bom(content)
    found = all_components(sbom)
    tools = development_tools(found) if development_apart else []
    left_out = {id(c) for c in tools}
    found = [c for c in found if id(c) not in left_out]
    tool_refs = {c["bom-ref"] for c in tools if isinstance(c.get("bom-ref"), str)}
    purls = sorted({p for c in found if (p := versioned(c.get("purl")))})
    metadata = sbom.get("metadata")
    root_component = metadata.get("component") if isinstance(metadata, dict) else None
    root = root_component.get("bom-ref") if isinstance(root_component, dict) else None
    dependencies = sbom.get("dependencies")
    graph = {}
    for d in dependencies if isinstance(dependencies, list) else []:
        if isinstance(d, dict) and isinstance(d.get("ref"), str):
            depends_on = d.get("dependsOn")
            graph[d["ref"]] = [r for r in depends_on if isinstance(r, str)] if isinstance(depends_on, list) else []
    graph = {ref: [r for r in needs if r not in tool_refs] for ref, needs in graph.items() if ref not in tool_refs}
    if not isinstance(root, str) or root not in graph:
        return {"graph": False, "totals": {"all": len(found)}, "components": purls}
    by_ref = {c["bom-ref"]: c for c in found if isinstance(c.get("bom-ref"), str)}
    children = list(dict.fromkeys(graph[root]))  # components, and any graph node that is not one (a workspace member)

    def reach(start: str) -> set[str]:
        """Every ref reachable from `start`, itself included, walking through nodes that are not components too."""
        seen, stack = {start}, [start]
        while stack:
            for ref in graph.get(stack.pop(), []):
                if ref not in seen:
                    seen.add(ref)
                    stack.append(ref)
        return seen

    reaches = {c: reach(c) for c in children}
    held = Counter(ref for r in reaches.values() for ref in r)  # how many of the root's children keep each ref
    direct = [c for c in children if c in by_ref]
    rows = []
    for d in direct:
        component = by_ref[d]
        purl = component.get("purl")
        rows.append({"name": _name(component), "version": component.get("version", ""),
                     "ecosystem": split_purl(purl)[0] if isinstance(purl, str) and purl.startswith("pkg:") else "unknown",
                     "scope": _scope(component),
                     "footprint": sum(1 for ref in reaches[d] if ref in by_ref and held[ref] == 1)})
    rows.sort(key=lambda r: (-r["footprint"], r["name"].lower()))
    return {"graph": True, "totals": {"direct": len(direct), "transitive": len(found) - len(direct), "all": len(found)},
            "direct": rows, "components": purls}


def several_versions(purls: list[str]) -> dict[tuple[str, str], list[str]]:
    """(name, ecosystem) -> its versions, sorted, for each package present at more than one; by name."""
    versions: dict[tuple[str, str], set[str]] = {}
    for purl in purls:
        ecosystem, name, version = split_purl(purl)
        versions.setdefault((name, ecosystem), set()).add(version)
    return {k: sorted(v) for k, v in sorted(versions.items(), key=lambda kv: kv[0][0].lower()) if len(v) > 1}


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
