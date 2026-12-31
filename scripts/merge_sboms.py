"""One CycloneDX SBOM of control-tower's release from the SBOMs of its pnpm lockfiles, one per package
(.github/workflows/metrics.yml; docs/specs/self-metrics.md).

The root is NAME at VERSION and depends directly on what each input's root depends on: scripts/components.py reads the
direct dependencies from the root, and the packages' own names are no dependencies. Components and dependency entries
with the same `bom-ref` become one, their `dependsOn` joined. A component that any input holds as part of its product
is not marked as a development tool (docs/adr/0049-development-tools-apart.md). The order is fixed: by `bom-ref`.

Usage: python3 scripts/merge_sboms.py NAME VERSION OUT SBOM...

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import components


def root_and_graph(sbom: object) -> tuple[str, dict[str, list[str]]]:
    """The root's `bom-ref` and the dependency graph. ValueError when this is no CycloneDX SBOM, or its root has no
    entry in the graph."""
    if not isinstance(sbom, dict) or sbom.get("bomFormat") != "CycloneDX":
        raise ValueError("not a CycloneDX SBOM (bomFormat is not CycloneDX)")
    graph: dict[str, list[str]] = {}
    for entry in sbom.get("dependencies", []):
        graph.setdefault(entry["ref"], []).extend(entry.get("dependsOn", []))
    root = sbom.get("metadata", {}).get("component", {}).get("bom-ref")
    if root not in graph:
        raise ValueError("no root in its dependency graph")
    return root, graph


def is_tool(component: dict) -> bool:
    """Marked as a development dependency (scripts/components.py)."""
    return bool(components.development_tools([component]))


def merge(name: str, version: str, sboms: list[dict]) -> dict:
    """The one document (see the module docstring). ValueError for an input it refuses."""
    found: dict[str, dict] = {}
    graph: dict[str, set[str]] = {}
    roots, direct = set(), set()
    for sbom in sboms:
        root, needs = root_and_graph(sbom)
        if sbom.get("specVersion") != sboms[0].get("specVersion"):
            raise ValueError(f"specVersion {sbom.get('specVersion')}, the first has {sboms[0].get('specVersion')}")
        roots.add(root)
        direct.update(needs.pop(root))
        for ref, depends_on in needs.items():
            graph.setdefault(ref, set()).update(depends_on)
        for component in sbom.get("components", []):
            key = component.get("bom-ref") or json.dumps(component, sort_keys=True)
            # The first one stands for both, unless it is marked and this one is the product's, without the marks.
            if key not in found or is_tool(found[key]) and not is_tool(component):
                found[key] = component
    top = f"{name}@{version}"
    graph = {top: direct, **{ref: graph[ref] for ref in sorted(graph) if ref not in roots}}
    return {
        "bomFormat": "CycloneDX", "specVersion": sboms[0].get("specVersion"), "version": 1,
        "metadata": {**sboms[0]["metadata"],
                     "component": {"type": "application", "bom-ref": top, "name": name, "version": version}},
        "components": [found[key] for key in sorted(found)],
        "dependencies": [{"ref": ref, "dependsOn": sorted(needs - roots)} for ref, needs in graph.items()],
    }


def main(argv: list[str]) -> int:
    if len(argv) < 5:
        print("usage: merge_sboms.py NAME VERSION OUT SBOM...", file=sys.stderr)
        return 2
    name, version, out, *paths = argv[1:]
    sboms = []
    for path in paths:
        try:
            sbom = components.bom(Path(path).read_bytes())
            root_and_graph(sbom)
        except ValueError as error:
            print(f"merge_sboms.py: {path}: {error}", file=sys.stderr)
            return 1
        sboms.append(sbom)
    try:
        document = merge(name, version, sboms)
    except ValueError as error:
        print(f"merge_sboms.py: {error}", file=sys.stderr)
        return 1
    Path(out).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
