# DEPENDENCIES.md (#141) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Render `DEPENDENCIES.md` on the `history` branch: each artifact's direct third-party dependencies with their
footprint, version drift across artifacts, and component totals over time, all read from each release SBOM's
dependency graph.

**Architecture:** A new pure module `scripts/components.py` turns one SBOM into a stored entry (direct dependencies,
footprint, totals, purls). `scripts/collect.py` calls it on the SBOM bytes it already downloads for advisories and
writes `history/<owner>/<repo>/components.json`. A new `scripts/third_party.py` renders `DEPENDENCIES.md` from those
files; `scripts/report.py` links it.

**Tech Stack:** Python 3.14+, standard library only, `unittest` (`python3 -m unittest discover -s scripts`).

**Spec:** [`docs/designs/141-third-party-dependencies.md`](141-third-party-dependencies.md) and
[ADR-0037](../adr/0037-direct-dependencies-from-the-sboms-graph.md). Read both before starting.

## Global Constraints

- Python 3.14 or newer; standard library only; no new dependency. CI runs 3.14 and 3.15.
- Every test runs without network: `python3 -m unittest discover -s scripts`.
- `python3 scripts/features.py` must pass: every tracked file owned by a feature, every spec statement citing a test as
  `scripts/test_x.py::Class::test_name`.
- Nothing is flagged in Needs attention; the page is shown, never flagged.
- Left out is not measured (ADR-0003): a graph-less release has no `direct`/`transitive`, never 0.
- Dev dependency: CycloneDX property `cdx:npm:package:development` with value `"true"`; everything else is runtime.
- Footprint of a direct dependency `d` = `| reach(d) ∪ {d} − ⋃ (reach(d′) ∪ {d′}) for every other direct d′ |`.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Work on branch `issue-141-third-party-dependencies`. Never merge.

## File Structure

| File | Responsibility |
|---|---|
| `scripts/components.py` (new) | Pure: one SBOM → stored entry (`tree`), purl splitting (`split_purl`), the `components.json` document with carried totals (`document`) |
| `scripts/test_components.py` (new) | Tests for the above |
| `scripts/collect.py` (modify) | Keep each downloaded SBOM's tree; write or delete `components.json` |
| `scripts/test_collect.py` (modify) | Collector tests for `components.json` |
| `scripts/third_party.py` (new) | Render `DEPENDENCIES.md` from the stored files |
| `scripts/test_third_party.py` (new) | Tests for the page |
| `scripts/report.py`, `scripts/test_report.py` (modify) | One line in `REPORT.md` linking the page |
| `.github/workflows/collect.yml` (modify) | Run `third_party.py`; header comment |
| `docs/specs/third-party-dependencies.md` (new), `docs/specs/sbom-ingestion.md`, `docs/specs/report.md`, `features.toml` (modify) | As-built docs and registry |

---

### Task 1: `components.tree`: one SBOM to its direct dependencies and footprints

**Files:**
- Create: `scripts/components.py`
- Test: `scripts/test_components.py`

**Interfaces:**
- Produces:
  - `components.DEV_PROPERTY: str = "cdx:npm:package:development"`
  - `components.split_purl(purl: str) -> tuple[str, str, str]`: `(ecosystem, name, version)`, name percent-decoded
    (`pkg:npm/%40a/b@1.0?x=1#p` → `("npm", "@a/b", "1.0")`).
  - `components.tree(content: bytes) -> dict`. With a graph:
    `{"graph": True, "totals": {"direct": int, "transitive": int, "all": int}, "direct": [{"name", "version", "ecosystem", "scope", "footprint"}], "components": [purl, …]}`;
    without: `{"graph": False, "totals": {"all": int}, "components": [purl, …]}`. Raises `ValueError` for non-JSON or
    non-CycloneDX input, or a component that is not an object.

- [ ] **Step 1: Write the failing tests**

Create `scripts/test_components.py`:

```python
"""Tests for scripts/components.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import unittest

import components


def comp(ref: str, dev: bool = False, group: str | None = None) -> dict:
    """A component whose purl and bom-ref are `ref`, like pnpm's and uv's output."""
    name, _, version = ref.rsplit("/", 1)[1].partition("@")
    c = {"type": "library", "name": name, "version": version, "purl": ref, "bom-ref": ref}
    if group:
        c["group"] = group
    if dev:
        c["properties"] = [{"name": components.DEV_PROPERTY, "value": "true"}]
    return c


def bom(graph: dict[str, list[str]] | None, comps: list[dict], root: str = "app") -> bytes:
    """A CycloneDX SBOM with this root, these components and, unless None, this dependency graph."""
    doc = {"bomFormat": "CycloneDX", "specVersion": "1.5",
           "metadata": {"component": {"bom-ref": root, "name": "app"}}, "components": comps}
    if graph is not None:
        doc["dependencies"] = [{"ref": k, "dependsOn": v} for k, v in graph.items()]
    return json.dumps(doc).encode()


A, B, X, Y, Z = (f"pkg:npm/{n}@1.0.0" for n in "abxyz")


class Tree(unittest.TestCase):
    def test_the_roots_dependson_are_the_direct_dependencies_with_exclusive_footprints(self):
        content = bom({"app": [A, B], A: [X], X: [Y], B: [Y, Z]}, [comp(p) for p in (A, B, X, Y, Z)])
        got = components.tree(content)
        self.assertTrue(got["graph"])
        self.assertEqual(got["totals"], {"direct": 2, "transitive": 3, "all": 5})
        self.assertEqual([(d["name"], d["footprint"]) for d in got["direct"]], [("a", 2), ("b", 2)])  # y is shared

    def test_a_direct_dependency_another_pulls_in_has_footprint_0(self):
        got = components.tree(bom({"app": [A, B], A: [B]}, [comp(A), comp(B)]))
        self.assertEqual({d["name"]: d["footprint"] for d in got["direct"]}, {"a": 1, "b": 0})

    def test_a_cycle_ends(self):
        got = components.tree(bom({"app": [A], A: [X], X: [A]}, [comp(A), comp(X)]))
        self.assertEqual(got["direct"][0]["footprint"], 2)

    def test_sorted_by_footprint_then_name(self):
        content = bom({"app": [B, A, Z], Z: [X, Y]}, [comp(p) for p in (A, B, X, Y, Z)])
        self.assertEqual([d["name"] for d in components.tree(content)["direct"]], ["z", "a", "b"])

    def test_dev_scope_ecosystem_and_group_in_the_name(self):
        kit = "pkg:npm/%40sveltejs/kit@3.5.0"
        got = components.tree(bom({"app": [kit, "pkg:pypi/pydantic@2.0"]},
                                  [comp(kit, dev=True, group="@sveltejs"), comp("pkg:pypi/pydantic@2.0")]))
        self.assertEqual(got["direct"], [
            {"name": "@sveltejs/kit", "version": "3.5.0", "ecosystem": "npm", "scope": "dev", "footprint": 1},
            {"name": "pydantic", "version": "2.0", "ecosystem": "pypi", "scope": "runtime", "footprint": 1},
        ])

    def test_a_dangling_ref_is_skipped(self):
        got = components.tree(bom({"app": [A, "ghost"]}, [comp(A)]))
        self.assertEqual([d["name"] for d in got["direct"]], ["a"])
        self.assertEqual(got["totals"], {"direct": 1, "transitive": 0, "all": 1})

    def test_without_a_graph_only_the_total_is_kept(self):
        got = components.tree(bom(None, [comp(A), comp(B)]))
        self.assertEqual(got, {"graph": False, "totals": {"all": 2}, "components": [A, B]})

    def test_a_graph_without_the_root_is_no_graph(self):
        got = components.tree(bom({A: [B]}, [comp(A), comp(B)]))
        self.assertFalse(got["graph"])
        self.assertNotIn("direct", got)

    def test_components_are_versioned_purls_cut_deduplicated_and_sorted(self):
        nested = comp(A) | {"components": [comp(X)]}
        extra = [{"type": "library", "name": "n"}, {"type": "library", "name": "u", "purl": "pkg:npm/u"},
                 comp(B) | {"purl": B + "?arch=x86#sub", "bom-ref": "b2"}]
        got = components.tree(bom(None, [nested, *extra]))
        self.assertEqual(got["components"], [A, B, X])
        self.assertEqual(got["totals"], {"all": 5})  # nested and unversioned components still count

    def test_what_is_not_a_cyclonedx_sbom_is_refused(self):
        for content in (b"{broken", b'{"bomFormat": "SPDX"}', b'{"bomFormat": "CycloneDX", "components": [1]}'):
            with self.assertRaises(ValueError):
                components.tree(content)

    def test_split_purl_decodes_the_name_and_cuts_qualifiers(self):
        self.assertEqual(components.split_purl("pkg:npm/%40a/b@1.0?x=1#p"), ("npm", "@a/b", "1.0"))
        self.assertEqual(components.split_purl("pkg:pypi/pydantic-core@2.41.5"), ("pypi", "pydantic-core", "2.41.5"))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest scripts/test_components.py -v` from the repository root, or
`cd scripts && python3 -m unittest test_components -v`.
Expected: `ModuleNotFoundError: No module named 'components'`.

- [ ] **Step 3: Implement**

Create `scripts/components.py`:

```python
#!/usr/bin/env python3
"""The third-party components of a release, read from its CycloneDX SBOM (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md).

Pure functions, no I/O. scripts/collect.py calls `tree` on each latest release's sbom.cdx.json, the bytes it already
downloads for the advisories (ADR-0008), and stores `document` as history/<owner>/<repo>/components.json;
scripts/third_party.py renders DEPENDENCIES.md from it.

The root is `metadata.component`; its `dependsOn` in `dependencies` lists the direct dependencies. A direct dependency's
footprint is the number of components reachable from it, itself included, that no other direct dependency reaches:
what leaves the artifact with it. An SBOM without that graph keeps its total only.
"""

from __future__ import annotations

import json
import urllib.parse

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
    root = ((bom.get("metadata") or {}).get("component") or {}).get("bom-ref")
    graph = {d["ref"]: list(d.get("dependsOn") or []) for d in bom.get("dependencies") or []
             if isinstance(d, dict) and isinstance(d.get("ref"), str)}
    if root is None or root not in graph:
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
```

- [ ] **Step 4: Run them to see them pass**

Run: `cd scripts && python3 -m unittest test_components -v`
Expected: 11 tests, all OK.

- [ ] **Step 5: Commit**

```bash
git add scripts/components.py scripts/test_components.py
git commit -m "components.tree: direct dependencies and footprint from an SBOM's graph (#141)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: `components.json`, written by the collector with its totals carried over

**Files:**
- Modify: `scripts/components.py` (add `document`)
- Modify: `scripts/collect.py`: `advisories_status` (around lines 868–927) and `check_source` (around lines 953–986);
  the module docstring's list of what is stored (around line 49)
- Test: `scripts/test_components.py` (class `Document`), `scripts/test_collect.py` (class `Advisories`)

**Interfaces:**
- Consumes: `components.tree(content: bytes) -> dict` (Task 1).
- Produces:
  - `components.document(repo: str, entries: list[dict], previous: dict | None, published: dict[str, str], now: datetime) -> dict`
    where each entry is `{"artifact"?: str, "tag": str, **tree}`, `published` maps a tag to its `published_at`, and the
    result is `{"repo", "checked_at", "releases": entries, "totals": [{"artifact"?, "tag", "published_at", "direct"?, "transitive"?, "all"}]}`,
    `totals` newest `published_at` first, one row per (artifact, tag).
  - `collect.advisories_status(...)` now returns `(doc | None, unreadable: list[str], trees: dict[str, dict])`.
  - File `history/<owner>/<repo>/components.json` (shape above), read by Task 3.

- [ ] **Step 1: Write the failing `document` tests**

Append to `scripts/test_components.py`, before the `if __name__` line:

```python
from datetime import datetime, timezone

NOW = datetime(2026, 12, 15, 6, 30, tzinfo=timezone.utc)


class Document(unittest.TestCase):
    def test_totals_are_carried_over_and_extended_newest_first(self):
        old = {"repo": "r", "totals": [{"artifact": "finance", "tag": "v1", "published_at": "2026-12-01T00:00:00Z", "all": 4},
                                       {"artifact": "finance", "tag": "v2", "published_at": "2026-12-05T00:00:00Z",
                                        "direct": 1, "transitive": 3, "all": 4}]}
        entry = {"artifact": "finance", "tag": "v3", **components.tree(bom({"app": [A]}, [comp(A)]))}
        got = components.document("r", [entry], old, {"v3": "2026-12-10T00:00:00Z"}, NOW)
        self.assertEqual((got["repo"], got["checked_at"]), ("r", "2026-12-15T06:30:00Z"))
        self.assertEqual(got["releases"], [entry])
        self.assertEqual([(t["tag"], t.get("direct")) for t in got["totals"]], [("v3", 1), ("v2", 1), ("v1", None)])

    def test_the_same_tag_is_one_row_rewritten(self):
        old = {"totals": [{"tag": "v1", "published_at": "2026-12-01T00:00:00Z", "all": 9}]}
        entry = {"tag": "v1", **components.tree(bom(None, [comp(A)]))}
        got = components.document("r", [entry], old, {"v1": "2026-12-01T00:00:00Z"}, NOW)
        self.assertEqual(got["totals"], [{"tag": "v1", "published_at": "2026-12-01T00:00:00Z", "all": 1}])

    def test_artifacts_keep_their_own_rows(self):
        e1 = {"artifact": "finance", "tag": "f1", **components.tree(bom(None, [comp(A)]))}
        e2 = {"artifact": "education", "tag": "e1", **components.tree(bom(None, [comp(A), comp(B)]))}
        got = components.document("r", [e1, e2], None, {"f1": "2026-12-02T00:00:00Z", "e1": "2026-12-01T00:00:00Z"}, NOW)
        self.assertEqual([(t["artifact"], t["all"]) for t in got["totals"]], [("finance", 1), ("education", 2)])
```

Run: `cd scripts && python3 -m unittest test_components -v`. Expected: the three `Document` tests fail with
`AttributeError: module 'components' has no attribute 'document'`.

- [ ] **Step 2: Implement `document`**

Add to `scripts/components.py` (add `from datetime import datetime, timezone` to the imports):

```python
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
```

Run: `cd scripts && python3 -m unittest test_components -v`. Expected: 14 tests, OK.

- [ ] **Step 3: Write the failing collector tests**

In `scripts/test_collect.py`, add after `with_sbom` (around line 655):

```python
def graph_sbom(*purls) -> bytes:
    """A CycloneDX SBOM whose root depends directly on every purl, each its own bom-ref."""
    comps = [{"type": "library", "name": p, "version": p.rsplit("@", 1)[1], "purl": p, "bom-ref": p} for p in purls]
    return json.dumps({"bomFormat": "CycloneDX", "specVersion": "1.5", "metadata": {"component": {"bom-ref": "root"}},
                       "components": comps, "dependencies": [{"ref": "root", "dependsOn": list(purls)}]}).encode()
```

and, in class `Advisories`, these methods (after `entry`) and tests:

```python
    def components(self, repo="jan-ru/cap-tools") -> dict:
        return json.loads((self.history / repo / "components.json").read_text(encoding="utf-8"))

    def test_components_json_is_written_from_the_same_download(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0", "pkg:pypi/b@2.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1", artifact="finance"))
        stored = self.components()
        self.assertEqual((stored["repo"], stored["checked_at"]), ("jan-ru/cap-tools", "2026-11-20T12:00:00Z"))
        [entry] = stored["releases"]
        self.assertEqual((entry["artifact"], entry["tag"], entry["graph"]), ("finance", "v1", True))
        self.assertEqual(entry["totals"], {"direct": 2, "transitive": 0, "all": 2})
        self.assertEqual(stored["totals"], [{"artifact": "finance", "tag": "v1", "published_at": "2026-11-15T10:00:00Z",
                                             "direct": 2, "transitive": 0, "all": 2}])
        self.assertEqual(len([c for c in api.calls if "/releases/assets/" in c]), 1)

    def test_components_totals_are_carried_to_the_next_release(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: graph_sbom("pkg:pypi/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"))
        api = GhWithSboms(releases=[with_sbom("v2", 8, "2026-11-18T00:00:00Z"), with_sbom("v1", 7)],
                          sboms={7: graph_sbom("pkg:pypi/a@1.0"), 8: graph_sbom("pkg:pypi/a@1.0", "pkg:pypi/b@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v2", commit=sha(902)), self.at_tag("v1"))
        self.assertEqual([(t["tag"], t["all"]) for t in self.components()["totals"]], [("v2", 2), ("v1", 1)])

    def test_without_any_sbom_no_components_file_and_an_old_one_goes(self):
        (self.history / "jan-ru/cap-tools").mkdir(parents=True)
        (self.history / "jan-ru/cap-tools/components.json").write_text("{}", encoding="utf-8")
        self.collect(GhWithSboms(releases=[release("v1")]), FakeOsv(), self.at_tag("v1"))
        self.assertFalse((self.history / "jan-ru/cap-tools/components.json").exists())

    def test_an_unreadable_sbom_has_no_components_entry(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: b"{broken"})
        self.collect(api, FakeOsv(), self.at_tag("v1"), expect_errors=True)
        self.assertEqual(self.components()["releases"], [])
```

Run: `cd scripts && python3 -m unittest test_collect.Advisories -v`. Expected: the four new tests fail
(`FileNotFoundError` on `components.json`, or the old file still existing); the existing ones pass.

- [ ] **Step 4: Implement in `scripts/collect.py`**

1. Add `import components` with the other imports at the top (the scripts directory is on `sys.path` both when run as
   `python3 scripts/collect.py` and under `unittest discover -s scripts`).
2. In `advisories_status`: change the return annotation to `tuple[dict | None, list[str], dict[str, dict]]`; change the
   early `return None, []` to `return None, [], {}`; add `trees: dict[str, dict] = {}` before the read loop; inside the
   `try` that calls `sbom_purls`, after the `read[...] = ...` line, add `trees[entry["tag"]] = components.tree(content)`;
   change the final `return doc, unreadable` to `return doc, unreadable, trees`. Update the docstring's first line to
   `"""(advisories.json for the source, or None when none of its releases carries an SBOM; the SBOMs it could not read;
   the tree of each SBOM read, by tag (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)).`
3. In `check_source`: change the call to `doc, unreadable, trees = advisories_status(...)`, and replace the block from
   `path = history / repo / "advisories.json"` to the final `return report` with:

```python
    path = history / repo / "advisories.json"
    tree_path = history / repo / "components.json"
    if doc is None:
        path.unlink(missing_ok=True)  # no release of it carries an SBOM (any more): the page shows metrics.json's count
        tree_path.unlink(missing_ok=True)
    else:
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        report.advisories[repo] = doc
        entries = [{**({"artifact": e["artifact"]} if "artifact" in e else {}), "tag": e["tag"], **trees[e["tag"]]}
                   for e in status["releases"] if e["tag"] in trees]
        previous = json.loads(tree_path.read_text(encoding="utf-8")) if tree_path.exists() else None
        published = {r["tag_name"]: r["published_at"] for r in releases}
        tree_path.write_text(json.dumps(components.document(repo, entries, previous, published, now), indent=2) + "\n",
                             encoding="utf-8")
    return report
```

4. Update `check_source`'s docstring to `"""Write one source's releases.json, deliveries.json, advisories.json and components.json."""`,
   and in the module docstring, after the paragraph on `advisories.json` (around line 49–56), add one sentence:
   `From the same downloads it stores history/<owner>/<name>/components.json: each latest release's direct dependencies,
   their footprint and its components, and one totals row per tag ever read (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md).`

- [ ] **Step 5: Run the whole suite**

Run: `python3 -m unittest discover -s scripts`
Expected: all tests pass (if `features.py` is exercised by a test, it may complain that `scripts/components.py` is not
owned; that is fixed in Task 4. Note the failure and carry on if it is only that).

- [ ] **Step 6: Commit**

```bash
git add scripts/components.py scripts/test_components.py scripts/collect.py scripts/test_collect.py
git commit -m "Collector stores components.json per repository from each latest SBOM (#141)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: `DEPENDENCIES.md`, rendered by `scripts/third_party.py`, and linked from `REPORT.md`

**Files:**
- Create: `scripts/third_party.py`
- Test: `scripts/test_third_party.py`
- Modify: `scripts/report.py` (new `third_party_line`, called in `render` right after `dependencies_section`)
- Modify: `scripts/test_report.py` (one test class)
- Modify: `.github/workflows/collect.yml` (run step and header comment)

**Interfaces:**
- Consumes: `history/<owner>/<repo>/components.json` as produced in Task 2; `components.split_purl` (Task 1).
- Produces: `third_party.OUTPUT = "DEPENDENCIES.md"`, `third_party.render(history: Path, sources: list[dict], now: datetime) -> str`,
  `third_party.main() -> int`; `report.third_party_line(history: Path) -> list[str]`.

- [ ] **Step 1: Write the failing page tests**

Create `scripts/test_third_party.py`:

```python
"""Tests for scripts/third_party.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import report
import third_party

NOW = datetime(2026, 12, 15, 6, 30, tzinfo=timezone.utc)
SOURCES = [{"repo": "jan-ru/my-svelte-app"}, {"repo": "jan-ru/finance-tools"}, {"repo": "jan-ru/businessglossary"}]


def dep(name, version, footprint, ecosystem="npm", scope="runtime") -> dict:
    return {"name": name, "version": version, "ecosystem": ecosystem, "scope": scope, "footprint": footprint}


class Page(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def store(self, repo, releases, totals):
        (self.history / repo).mkdir(parents=True, exist_ok=True)
        (self.history / repo / "components.json").write_text(json.dumps(
            {"repo": repo, "checked_at": "2026-12-15T06:30:00Z", "releases": releases, "totals": totals}))

    def page(self) -> str:
        return third_party.render(self.history, SOURCES, NOW)

    def fill(self):
        self.store("jan-ru/my-svelte-app", [{
            "tag": "2026.12.09", "graph": True, "totals": {"direct": 2, "transitive": 3, "all": 5},
            "direct": [dep("effect", "4.1.5", 3), dep("@sveltejs/kit", "3.5.0", 2, scope="dev")],
            "components": ["pkg:npm/%40sveltejs/kit@3.5.0", "pkg:npm/effect@4.1.5", "pkg:npm/semver@6.3.1",
                           "pkg:npm/semver@7.7.0", "pkg:npm/tslib@2.8.1"]}],
            [{"tag": "2026.12.09", "published_at": "2026-12-09T00:00:00Z", "direct": 2, "transitive": 3, "all": 5},
             {"tag": "2026.12.08", "published_at": "2026-12-08T00:00:00Z", "all": 4}])
        self.store("jan-ru/finance-tools", [
            {"artifact": "finance", "tag": "2026.12.14", "graph": False, "totals": {"all": 336},
             "components": ["pkg:npm/effect@4.1.5"]},
            {"artifact": "education", "tag": "2026.12.06", "graph": True, "totals": {"direct": 2, "transitive": 0, "all": 2},
             "direct": [dep("effect", "4.0.0", 1), dep("pydantic", "2.0", 1, ecosystem="pypi")],
             "components": ["pkg:npm/effect@4.0.0", "pkg:pypi/pydantic@2.0"]}],
            [{"artifact": "finance", "tag": "2026.12.14", "published_at": "2026-12-14T00:00:00Z", "all": 336},
             {"artifact": "education", "tag": "2026.12.06", "published_at": "2026-12-06T00:00:00Z",
              "direct": 2, "transitive": 0, "all": 2}])
        self.store("jan-ru/businessglossary", [{
            "tag": "v0.1.3", "graph": True, "totals": {"direct": 1, "transitive": 0, "all": 1},
            "direct": [dep("pydantic", "2.0", 1, ecosystem="pypi")], "components": ["pkg:pypi/pydantic@2.0"]}],
            [{"tag": "v0.1.3", "published_at": "2026-12-01T00:00:00Z", "direct": 1, "transitive": 0, "all": 1}])

    def test_direct_dependencies_per_artifact_in_footprint_order(self):
        self.fill()
        text = self.page()
        self.assertIn("### my-svelte-app @ 2026.12.09", text)
        self.assertIn("| Package | Version | Ecosystem | Scope | Footprint |", text)
        self.assertLess(text.index("| effect | 4.1.5 | npm | runtime | 3 |"), text.index("| @sveltejs/kit | 3.5.0 | npm | dev | 2 |"))
        self.assertIn("2 direct, 3 transitive, 5 in all.", text)

    def test_an_sbom_without_a_graph_shows_its_total(self):
        self.fill()
        self.assertIn("### finance-tools · finance @ 2026.12.14", self.page())
        self.assertIn("No dependency graph in its SBOM: 336 components in all.", self.page())

    def test_drift_marks_only_differing_versions_and_lists_them_first(self):
        self.fill()
        text = self.page()
        self.assertIn("| | Package | my-svelte-app | finance-tools · education | businessglossary |", text)
        effect = "| ⚠ | effect (npm) | 4.1.5 | 4.0.0 | |"
        pydantic = "| | pydantic (pypi) | | 2.0 | 2.0 |"
        self.assertIn(effect, text)
        self.assertIn(pydantic, text)
        self.assertLess(text.index(effect), text.index(pydantic))
        self.assertNotIn("@sveltejs/kit (npm) |", text)  # direct in one artifact only

    def test_several_versions_inside_one_artifact(self):
        self.fill()
        self.assertIn("- **my-svelte-app**: semver (npm) 6.3.1, 7.7.0", self.page())

    def test_totals_newest_first_with_not_measured(self):
        self.fill()
        text = self.page()
        self.assertIn("| 2026.12.09 | 2026-12-09 | 2 | 3 | 5 |", text)
        self.assertIn("| 2026.12.08 | 2026-12-08 | _not measured_ | _not measured_ | 4 |", text)
        self.assertLess(text.index("| 2026.12.09 | 2026-12-09"), text.index("| 2026.12.08 | 2026-12-08"))

    def test_repositories_follow_sources_toml(self):
        self.fill()
        text = self.page()
        self.assertLess(text.index("### my-svelte-app @"), text.index("### finance-tools · finance @"))
        self.assertLess(text.index("### finance-tools · education @"), text.index("### businessglossary @"))

    def test_nothing_stored_says_so(self):
        self.assertIn("Nothing stored yet", self.page())

    def test_shown_never_flagged(self):
        self.fill()
        self.assertIn("shown, never flagged", self.page())


class ReportLink(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.history = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_report_links_the_page_only_when_a_components_file_exists(self):
        self.assertEqual(report.third_party_line(self.history), [])
        (self.history / "jan-ru/x").mkdir(parents=True)
        (self.history / "jan-ru/x/components.json").write_text("{}")
        self.assertIn("[DEPENDENCIES.md](DEPENDENCIES.md)", "\n".join(report.third_party_line(self.history)))


if __name__ == "__main__":
    unittest.main()
```

(The `ReportLink` test lives here rather than in `test_report.py` so the feature owns its test; `test_report.py` is
not changed.)

Run: `cd scripts && python3 -m unittest test_third_party -v`. Expected: `ModuleNotFoundError: No module named 'third_party'`.

- [ ] **Step 2: Implement `scripts/third_party.py`**

```python
#!/usr/bin/env python3
"""Render the third-party dependencies into DEPENDENCIES.md (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md).

    python3 scripts/third_party.py [HISTORY]  # reads HISTORY/<owner>/<repo>/components.json and sources.toml,
                                              # writes HISTORY/DEPENDENCIES.md

It reads only what the collector stored and fetches nothing. Three sections: the direct dependencies of each artifact
with their footprint, the version drift of direct dependencies across artifacts and the packages at several versions
inside one artifact, and the component totals per release. Shown, never flagged.
"""

from __future__ import annotations

import json
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from components import split_purl

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "DEPENDENCIES.md"
NOT_MEASURED = "_not measured_"


def _cell(value: object) -> str:
    return str(value).replace("|", "\\|")


def _row(cells: list[str]) -> str:
    """A table row; an empty cell is written `| |`."""
    return "|" + "|".join(f" {c} " if c else " " for c in cells) + "|"


def _stored(history: Path, sources: list[dict]) -> list[tuple[str, dict]]:
    """(repo, components.json) in the order of sources.toml, for each repository that has one."""
    found = []
    for repo in dict.fromkeys(s["repo"] for s in sources):
        path = history / repo / "components.json"
        if path.exists():
            found.append((repo, json.loads(path.read_text(encoding="utf-8"))))
    return found


def _label(repo: str, artifact: str | None) -> str:
    return repo.split("/")[1] + (f" · {artifact}" if artifact else "")


def _direct(releases: list[tuple[str, dict]]) -> list[str]:
    out = ["## Direct dependencies", ""]
    for label, r in releases:
        out += [f"### {label} @ {r['tag']}", ""]
        totals = r["totals"]
        if not r.get("graph"):
            out += [f"No dependency graph in its SBOM: {totals['all']} components in all.", ""]
            continue
        out += [f"{totals['direct']} direct, {totals['transitive']} transitive, {totals['all']} in all.", "",
                "| Package | Version | Ecosystem | Scope | Footprint |", "|---|---|---|---|---|"]
        out += [f"| {_cell(d['name'])} | {_cell(d['version'])} | {d['ecosystem']} | {d['scope']} | {d['footprint']} |"
                for d in r["direct"]]
        out.append("")
    return out


def _drift(releases: list[tuple[str, dict]]) -> list[str]:
    out = ["## Version drift", ""]
    with_graph = [(label, r) for label, r in releases if r.get("graph")]
    used: dict[tuple[str, str], dict[str, str]] = {}
    for label, r in with_graph:
        for d in r["direct"]:
            used.setdefault((d["name"], d["ecosystem"]), {})[label] = d["version"]
    shared = [(key, versions) for key, versions in used.items() if len(versions) >= 2]
    if shared:
        labels = [label for label, _ in with_graph]
        out += ["| | Package | " + " | ".join(labels) + " |", "|---|---|" + "---|" * len(labels)]
        rows = sorted(shared, key=lambda kv: (len(set(kv[1].values())) == 1, kv[0][0].lower()))
        for (name, ecosystem), versions in rows:
            mark = "⚠" if len(set(versions.values())) > 1 else ""
            out.append(_row([mark, f"{_cell(name)} ({ecosystem})", *(_cell(versions.get(label, "")) for label in labels)]))
    else:
        out.append("No direct dependency is shared by two artifacts.")
    out += ["", "### Several versions in one artifact", ""]
    lines = []
    for label, r in releases:
        versions: dict[tuple[str, str], list[str]] = {}
        for purl in r["components"]:
            ecosystem, name, version = split_purl(purl)
            versions.setdefault((name, ecosystem), []).append(version)
        several = sorted(((k, v) for k, v in versions.items() if len(set(v)) > 1), key=lambda kv: kv[0][0].lower())
        if several:
            lines.append(f"- **{label}**: " + "; ".join(f"{_cell(n)} ({e}) {', '.join(sorted(set(v)))}" for (n, e), v in several))
    return [*out, *(lines or ["None."]), ""]


def _totals(stored: list[tuple[str, dict]]) -> list[str]:
    out = ["## Totals", ""]
    for repo, doc in stored:
        artifacts = list(dict.fromkeys(t.get("artifact") for t in doc.get("totals", [])))
        for artifact in artifacts:
            out += [f"### {_label(repo, artifact)}", "", "| Tag | Published | Direct | Transitive | All |", "|---|---|---|---|---|"]
            for t in doc["totals"]:
                if t.get("artifact") == artifact:
                    out.append(f"| {t['tag']} | {t['published_at'][:10]} | {t.get('direct', NOT_MEASURED)} | "
                               f"{t.get('transitive', NOT_MEASURED)} | {t['all']} |")
            out.append("")
    return out


def render(history: Path, sources: list[dict], now: datetime) -> str:
    stored = _stored(history, sources)
    out = ["# Third-party dependencies", "", f"Generated {now:%Y-%m-%d %H:%M} UTC", "",
           "<sub>Read from each latest release's `sbom.cdx.json` and its dependency graph "
           "(docs/adr/0037-direct-dependencies-from-the-sboms-graph.md). Footprint: the components a direct dependency "
           "alone brings in, itself included, which leave the artifact with it. This page is shown, never flagged: drift "
           "and size are input for decisions, not failures.</sub>", ""]
    releases = [(_label(repo, r.get("artifact")), r) for repo, doc in stored for r in doc.get("releases", [])]
    if not stored:
        return "\n".join([*out, "Nothing stored yet: no release carries an SBOM."]) + "\n"
    out += _direct(releases) + _drift(releases) + _totals(stored)
    return "\n".join(out).rstrip("\n") + "\n"


def main() -> int:
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    config = tomllib.loads((ROOT / "sources.toml").read_text(encoding="utf-8"))
    history.mkdir(parents=True, exist_ok=True)
    (history / OUTPUT).write_text(render(history, config["source"], datetime.now(timezone.utc)), encoding="utf-8")
    print(f"Wrote {history / OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

`_row` writes the drift rows the tests expect: `| ⚠ | effect (npm) | 4.1.5 | 4.0.0 | |` and
`| | pydantic (pypi) | | 2.0 | 2.0 |`.

- [ ] **Step 3: Add `third_party_line` to `scripts/report.py`**

After `dependencies_section` add:

```python
def third_party_line(history: Path) -> list[str]:
    """A link to DEPENDENCIES.md when the collector stored any components.json (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)."""
    if not any(history.glob("*/*/components.json")):
        return []
    return ["Third-party dependencies, their footprint and version drift: [DEPENDENCIES.md](DEPENDENCIES.md).", ""]
```

and in `render`, change `out += dependencies_section(history)` to
`out += dependencies_section(history) + third_party_line(history)`.

- [ ] **Step 4: Run the tests**

Run: `python3 -m unittest discover -s scripts`
Expected: all pass, including the 9 new tests.

- [ ] **Step 5: Run it in the workflow**

In `.github/workflows/collect.yml`, in step "Collect and commit", after `python3 scripts/report.py history` add
`python3 scripts/third_party.py history`. In the header comment, after the dependency-graph paragraph, add:

```yaml
# The third-party dependencies (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md) are read from the same
# sbom.cdx.json the advisories download, stored as <owner>/<repo>/components.json and rendered as DEPENDENCIES.md by
# scripts/third_party.py. Newly needed: none.
```

- [ ] **Step 6: Try it on the real SBOMs (no commit of the output)**

```bash
S=/private/tmp/claude-501/s/995649859434/scratchpad/try141 && rm -rf $S && mkdir -p $S/jan-ru/my-svelte-app
gh release download 2026.12.09 -R jan-ru/my-svelte-app -p sbom.cdx.json -O $S/msa.json
python3 -I -c "
import json,sys; sys.path.insert(0,'scripts'); import components
from datetime import datetime,timezone
t=components.tree(open('$S/msa.json','rb').read())
d=components.document('jan-ru/my-svelte-app',[{'tag':'2026.12.09',**t}],None,{'2026.12.09':'2026-12-09T00:00:00Z'},datetime.now(timezone.utc))
open('$S/jan-ru/my-svelte-app/components.json','w').write(json.dumps(d))"
python3 scripts/third_party.py $S && head -40 $S/DEPENDENCIES.md
```

Expected: 33 direct dependencies with footprints that sum to at most 493. Look at the output; if anything is
implausible (all footprints 0, or a footprint above 493), stop and report.

- [ ] **Step 7: Commit**

```bash
git add scripts/third_party.py scripts/test_third_party.py scripts/report.py .github/workflows/collect.yml
git commit -m "DEPENDENCIES.md: direct dependencies, version drift and totals (#141)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: As-built spec, feature registry, and the specs it changes

**Files:**
- Create: `docs/specs/third-party-dependencies.md`
- Modify: `features.toml`, `docs/specs/sbom-ingestion.md`, `docs/specs/report.md`

**Interfaces:**
- Consumes: the test names of Tasks 1–3 (cite them exactly as `scripts/test_x.py::Class::test_name`).

- [ ] **Step 1: Register the feature**

In `features.toml`, after the `sbom-ingestion` feature, add:

```toml
[[feature]]
id = "third-party-dependencies"
name = "DEPENDENCIES.md: direct dependencies, their footprint and version drift"
spec = "docs/specs/third-party-dependencies.md"
adrs = ["docs/adr/0037-direct-dependencies-from-the-sboms-graph.md"]
code = ["scripts/components.py", "scripts/test_components.py", "scripts/third_party.py", "scripts/test_third_party.py",
        "scripts/collect.py", "scripts/test_collect.py", "scripts/report.py", ".github/workflows/collect.yml"]
```

- [ ] **Step 2: Write the spec**

Create `docs/specs/third-party-dependencies.md` following the shape of `docs/specs/dependency-graph.md`: a header
(Date 2026-12-15, Status implemented, Decision record ADR-0037, Code, Related), then **Goal**, **Decisions**,
**What is read**, **Stored: `<owner>/<repo>/components.json`** (with the JSON example from the design),
**The page: `DEPENDENCIES.md`** (the three sections), **Behaviour**, **Out of scope**. In Behaviour, write one statement
per test, each followed by the cited test on its own indented line, for every test in `scripts/test_components.py`,
`scripts/test_third_party.py` and the four new `Advisories` tests in `scripts/test_collect.py`. Statements say what the
code does (for example "A direct dependency that another direct one also pulls in has footprint 0."), not what the
test does. Out of scope: per-package attribution in monorepos, generating SBOMs or reading lock files, flagging,
licences, unused dependencies (#142). Note that finance-tools' SBOM has no graph today and is shown by its total.

- [ ] **Step 3: Update `docs/specs/sbom-ingestion.md`**

- In **Decisions**, replace the bullet "**Not stored here.** …" with: "**Not stored here.** The release asset is the
  copy; `history/` keeps the component counts and what OSV said (`advisories.json`), and a list derived from it:
  the direct dependencies, their footprint and the versioned purls (`components.json`, ADR-0037)."
- In **What the collector reads**, item 3, add: "For `components.json`: `metadata.component["bom-ref"]`,
  `dependencies[].ref` and `dependsOn`, and each component's `group`, `name`, `version` and `properties`
  (`cdx:npm:package:development`) ([third-party dependencies](third-party-dependencies.md))."
- In the **Per repository** table, add to each row's "What it covers" whether its SBOM carries the dependency graph:
  my-svelte-app yes, businessglossary yes, cap-tools yes (pnpm, one root for the workspace; it now releases with an
  SBOM, 491 components on 2026.12.08, so update its row and the header's Status line too), finance-tools no
  (`release_sbom.py` drops `bom-ref` and the graph).
- In **Out of scope**, change "Storing the SBOM on the `history` branch." to "Storing the SBOM itself on the `history`
  branch (a derived list is stored, ADR-0037)."
- Add ADR-0037 to the header's Decision records.

- [ ] **Step 4: Update `docs/specs/report.md`**

Add `components.json` to the Inputs list under Decisions, and a statement in its Behaviour section (or the section that
lists the page's parts, wherever the Dependencies section is described): "After the Dependencies section, a line links
`DEPENDENCIES.md` when any `components.json` is stored." citing
`scripts/test_third_party.py::ReportLink::test_report_links_the_page_only_when_a_components_file_exists`.

- [ ] **Step 5: Check**

Run: `python3 scripts/features.py && python3 -m unittest discover -s scripts`
Expected: `OK` from features.py with `third-party-dependencies` listed and every statement cited; all tests pass.

- [ ] **Step 6: Commit**

```bash
git add features.toml docs/specs/
git commit -m "Spec for the third-party dependencies; SBOM ingestion and report specs updated (#141)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5 (controller, not a subagent): follow-ups, pull request, and the pre-merge commit

- [ ] Open the two follow-up issues named in the design (finance-tools: keep the graph in `release_sbom.py`;
      control-tower: per-package attribution), and link them in the spec's Out of scope.
- [ ] Push the branch and open the pull request with `Closes #141`, saying what the first collection will write and
      that ADR-0037 is Proposed.
- [ ] Last commit before the owner merges: ADR-0037 status `Accepted` (front matter, an **Accepted** line, the index);
      ADR-0008 status `Superseded by ADR-0037` in its front matter and the index, plus a **Superseded by** line;
      `git rm docs/designs/141-third-party-dependencies.md docs/designs/141-third-party-dependencies-plan.md`.
