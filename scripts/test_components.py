"""Tests for scripts/components.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import unittest
from datetime import datetime, timezone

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

    def test_a_graph_node_that_is_no_component_still_keeps_what_it_needs(self):
        # A workspace member the root depends on, in the graph but not listed as a component: what it needs stays
        # in the artifact when a direct dependency is dropped, so that dependency's footprint does not count it.
        got = components.tree(bom({"app": ["ws-a", A], "ws-a": [X, B], A: [X], B: [Y]},
                                  [comp(p) for p in (A, B, X, Y)]))
        self.assertEqual({d["name"]: d["footprint"] for d in got["direct"]}, {"a": 1})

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

    def test_development_tools_are_left_out_when_they_count_apart(self):
        # b is a tool the root names; y is needed by both, so it is part of the product.
        content = bom({"app": [A, B], A: [Y], B: [X, Y]}, [comp(A), comp(B, dev=True), comp(X, dev=True), comp(Y)])
        got = components.tree(content, development_apart=True)
        self.assertEqual(got["totals"], {"direct": 1, "transitive": 1, "all": 2})
        self.assertEqual([(d["name"], d["footprint"]) for d in got["direct"]], [("a", 2)])
        self.assertEqual(got["components"], [A, Y])
        self.assertEqual(components.tree(content)["totals"], {"direct": 2, "transitive": 2, "all": 4})

    def test_a_version_listed_with_and_without_the_mark_is_part_of_the_product(self):
        marked, plain = comp(A, dev=True), comp(A)
        marked["bom-ref"] = "a-as-a-tool"
        self.assertEqual(components.development_tools([marked, plain, comp(B, dev=True)]), [comp(B, dev=True)])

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

    def test_a_malformed_graph_is_no_graph_and_never_an_error(self):
        head = {"bomFormat": "CycloneDX", "components": [comp(A)]}
        root = {"metadata": {"component": {"bom-ref": "app"}}, "dependencies": [{"ref": "app", "dependsOn": [A]}]}
        for doc in ({**head, "metadata": "x", "dependencies": root["dependencies"]},
                    {**head, "metadata": {"component": "x"}, "dependencies": root["dependencies"]},
                    {**head, "metadata": {"component": {"bom-ref": 5}}, "dependencies": root["dependencies"]},
                    {**head, "metadata": root["metadata"], "dependencies": 5}):
            got = components.tree(json.dumps(doc).encode())
            self.assertFalse(got["graph"])
            self.assertEqual(got["totals"], {"all": 1})
        bad_edge = {**head, "metadata": root["metadata"],
                    "dependencies": [{"ref": "app", "dependsOn": [{"x": 1}, A]}]}
        got = components.tree(json.dumps(bad_edge).encode())
        self.assertTrue(got["graph"])
        self.assertEqual([d["name"] for d in got["direct"]], ["a"])
        self.assertEqual(got["totals"], {"direct": 1, "transitive": 0, "all": 1})

    def test_what_is_not_a_cyclonedx_sbom_is_refused(self):
        for content in (b"{broken", b'{"bomFormat": "SPDX"}', b'{"bomFormat": "CycloneDX", "components": [1]}'):
            with self.assertRaises(ValueError):
                components.tree(content)

    def test_split_purl_decodes_the_name_and_cuts_qualifiers(self):
        self.assertEqual(components.split_purl("pkg:npm/%40a/b@1.0?x=1#p"), ("npm", "@a/b", "1.0"))
        self.assertEqual(components.split_purl("pkg:pypi/pydantic-core@2.41.5"), ("pypi", "pydantic-core", "2.41.5"))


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


if __name__ == "__main__":
    unittest.main()
