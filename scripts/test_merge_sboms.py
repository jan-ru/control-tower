"""Tests for scripts/merge_sboms.py. Standard library only:  python3 -m unittest discover -s scripts"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import components
import merge_sboms

A, B, X, Y = (f"pkg:npm/{n}@1.0.0" for n in "abxy")
ONE, TWO = "pkg:npm/one@0.1.0", "pkg:npm/two@0.1.0"


def comp(ref: str, dev: bool = False) -> dict:
    """A component as pnpm writes it; a development dependency is marked twice."""
    name, _, version = ref.rsplit("/", 1)[1].partition("@")
    c = {"type": "library", "name": name, "version": version, "purl": ref, "bom-ref": ref}
    if dev:
        c |= {"scope": "excluded", "properties": [{"name": components.DEV_PROPERTY, "value": "true"}]}
    return c


def bom(root: str, graph: dict[str, list[str]], comps: list[dict], spec: str = "1.7") -> dict:
    return {"bomFormat": "CycloneDX", "specVersion": spec, "serialNumber": f"urn:uuid:{root}", "version": 1,
            "metadata": {"timestamp": "2027-01-01T00:00:00Z", "component": {"bom-ref": root, "name": root}},
            "components": comps, "dependencies": [{"ref": k, "dependsOn": v} for k, v in graph.items()]}


# x is in both: part of the product in the first, a development tool in the second, and it needs another thing in each.
FIRST = bom(ONE, {ONE: [X], X: [A], A: []}, [comp(X), comp(A)])
SECOND = bom(TWO, {TWO: [Y, X], Y: [], X: [B], B: []}, [comp(Y, dev=True), comp(X, dev=True), comp(B, dev=True)])


def merged(*boms: dict) -> dict:
    return merge_sboms.merge("control-tower", "2027.01.01", list(boms))


def graph(doc: dict) -> dict[str, list[str]]:
    return {d["ref"]: d["dependsOn"] for d in doc["dependencies"]}


class Merge(unittest.TestCase):
    def test_the_root_is_the_repository_and_depends_on_what_each_input_root_depends_on(self):
        doc = merged(FIRST, SECOND)
        root = doc["metadata"]["component"]
        self.assertEqual((root["name"], root["version"], root["bom-ref"]),
                         ("control-tower", "2027.01.01", "control-tower@2027.01.01"))
        self.assertEqual((doc["bomFormat"], doc["specVersion"], doc["version"]), ("CycloneDX", "1.7", 1))
        self.assertEqual(graph(doc)[root["bom-ref"]], [X, Y])
        self.assertNotIn(ONE, graph(doc))
        self.assertNotIn(TWO, graph(doc))
        self.assertNotIn("serialNumber", doc)  # an input's names another document

    def test_components_and_entries_of_one_ref_become_one_with_their_dependencies_joined(self):
        doc = merged(FIRST, SECOND)
        self.assertEqual([c["bom-ref"] for c in doc["components"]], [A, B, X, Y])
        self.assertEqual(graph(doc)[X], [A, B])
        self.assertEqual([d["ref"] for d in doc["dependencies"]], ["control-tower@2027.01.01", A, B, X, Y])

    def test_the_dependencies_of_a_ref_that_one_input_repeats_are_joined(self):
        repeated = {**FIRST, "dependencies": [*FIRST["dependencies"], {"ref": X, "dependsOn": [Y]},
                                              {"ref": ONE, "dependsOn": [A]}]}
        doc = merged(repeated)
        self.assertEqual(graph(doc)[X], [A, Y])
        self.assertEqual(graph(doc)["control-tower@2027.01.01"], [A, X])

    def test_a_component_that_is_part_of_one_product_is_no_development_tool_whatever_the_order(self):
        for inputs in ((FIRST, SECOND), (SECOND, FIRST)):
            doc = merged(*inputs)
            x = next(c for c in doc["components"] if c["bom-ref"] == X)
            self.assertEqual(x, comp(X))
            tree = components.tree(json.dumps(doc).encode(), development_apart=True)
            self.assertEqual(tree["components"], [A, X])  # y and b are development tools

    def test_the_order_is_fixed(self):
        turned = {**FIRST, "components": FIRST["components"][::-1], "dependencies": FIRST["dependencies"][::-1]}
        self.assertEqual(json.dumps(merged(turned, SECOND)), json.dumps(merged(FIRST, SECOND)))

    def test_components_reads_the_direct_dependencies_from_the_merged_root(self):
        tree = components.tree(json.dumps(merged(FIRST, SECOND)).encode())
        self.assertTrue(tree["graph"])
        self.assertEqual(sorted(row["name"] for row in tree["direct"]), ["x", "y"])
        self.assertEqual(tree["totals"], {"direct": 2, "transitive": 2, "all": 4})

    def test_refuses_what_is_no_cyclonedx_has_no_root_in_its_graph_or_is_of_another_spec_version(self):
        no_root = {**SECOND, "dependencies": [d for d in SECOND["dependencies"] if d["ref"] != TWO]}
        for bad, why in (({"bomFormat": "SPDX"}, "CycloneDX"), ([], "CycloneDX"),
                         (no_root, "root"), ({**SECOND, "metadata": {}}, "root"),
                         ({**SECOND, "specVersion": "1.6"}, "specVersion")):
            with self.subTest(why), self.assertRaisesRegex(ValueError, why):
                merged(FIRST, bad)


class Main(unittest.TestCase):
    def run_script(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(Path(__file__).with_name("merge_sboms.py")), *args],
                              capture_output=True, text=True)

    def test_writes_the_merged_file_and_writes_nothing_for_a_refused_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            one, two, out = (Path(tmp) / name for name in ("one.json", "two.json", "out.json"))
            one.write_text(json.dumps(FIRST), encoding="utf-8")
            two.write_text(json.dumps(SECOND), encoding="utf-8")
            done = self.run_script("control-tower", "2027.01.01", str(out), str(one), str(two))
            self.assertEqual((done.returncode, done.stderr), (0, ""))
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), merged(FIRST, SECOND))
            out.unlink()
            two.write_text("not JSON", encoding="utf-8")
            done = self.run_script("control-tower", "2027.01.01", str(out), str(one), str(two))
            self.assertEqual(done.returncode, 1)
            self.assertIn("two.json", done.stderr)
            self.assertFalse(out.exists())
        self.assertEqual(self.run_script("control-tower").returncode, 2)


if __name__ == "__main__":
    unittest.main()
