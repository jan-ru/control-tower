# Development-tool advisories apart: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The daily report shows advisories against a repository's development tools beside the product's, never in its count.

**Architecture:** `sources.toml` says per source whether to count development tools apart. `components.py` decides which components are tools; `advisories.py` splits what OSV answers and stores both counts in `advisories.json`; the report modules render both.

**Tech Stack:** Python 3.14, standard library only, `unittest`.

**Spec:** `docs/designs/222-development-advisories.md`

## Global Constraints

- Standard library only, Python 3.14 (`python3.14`). Lines at most 120 characters in Markdown, except tables.
- The property is `cdx:npm:package:development` = `true`; the setting is `development_apart`, true or false, false when left out.
- `advisories.json`: the existing `counts` stays the product's. A source without the setting writes and renders exactly what it does today.
- The label is `🔧 development tools: ` and "not measured" is `report_text.NM`.
- control-tower is public: fixtures and documents hold made-up data only.
- Commits end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

---

### Task 1: The setting, and the split in what is stored

**Files:**
- Modify: `scripts/sources.py`, `sources.toml`, `scripts/components.py`, `scripts/advisories.py`, `scripts/collect.py` (the summary, near line 455)
- Test: `scripts/test_sources.py`, `scripts/test_components.py`, `scripts/test_collect.py`

**Interfaces:**
- Produces: `components.development_tools(found: list[dict]) -> list[dict]`; `components.tree(content: bytes, development_apart: bool = False) -> dict`; `advisories.sbom_tools(content: bytes) -> tuple[int, set[str]]`.
- Produces, per release in `advisories.json`, only with the setting: `"development": {"components": int, "counts": {critical, high, medium, low, unscored, not_affected}}`, or `null` when no component is a tool; and `"development": true` on each advisory against a tool.

- [ ] **Step 1: Write the failing tests**

`scripts/test_sources.py`, in `Check`: add `RELEASE + 'development_apart = "yes"\n': "jan-ru/a: development_apart is not true or false",` to the cases of `test_values_have_their_type`, and:

```python
    def test_a_source_may_count_its_development_tools_apart(self):
        self.assertEqual(problems(RELEASE + "development_apart = true\n"), [])
```

`scripts/test_components.py`, in `Tree`:

```python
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
```

`scripts/test_collect.py`: import `components` if it is not yet imported, add next to `sbom`:

```python
def tool(purl) -> dict:
    """A component that pnpm marks as a development dependency."""
    return {"type": "library", "name": purl, "purl": purl, "bom-ref": purl,
            "properties": [{"name": components.DEV_PROPERTY, "value": "true"}]}
```

(`sbom` has a local variable called `components`; that shadows the module only inside `sbom`.) In `Advisories`:

```python
    APART = [{"repo": "jan-ru/cap-tools", "kind": "fake", "development_apart": True}]
    NONE = {"critical": 0, "high": 0, "medium": 0, "low": 0, "unscored": 0, "not_affected": 0}

    def test_development_tools_are_counted_apart_from_the_product(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        osv = FakeOsv({"pkg:npm/a@1.0": [vuln("GHSA-a", vector=HIGH)], "pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]})
        self.collect(api, osv, self.at_tag("v1"), sources=self.APART)
        entry = self.entry()
        self.assertEqual(entry["counts"], {**self.NONE, "high": 1})
        self.assertEqual(entry["development"], {"components": 1, "counts": {**self.NONE, "critical": 1}})
        self.assertEqual({a["id"]: a.get("development") for a in entry["advisories"]}, {"GHSA-t": True, "GHSA-a": None})
        self.assertEqual(entry["components"], 2)

    def test_without_the_setting_development_tools_count_as_product(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        self.collect(api, FakeOsv({"pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]}), self.at_tag("v1"))
        self.assertEqual(self.entry()["counts"], {**self.NONE, "critical": 1})
        self.assertNotIn("development", self.entry())
        self.assertNotIn("development", self.entry()["advisories"][0])

    def test_an_sbom_that_marks_no_development_tool_says_so(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0")})
        self.collect(api, FakeOsv(), self.at_tag("v1"), sources=self.APART)
        self.assertIsNone(self.entry()["development"])

    def test_a_not_affected_analysis_applies_to_a_development_tool(self):
        doc = json.loads(sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")]))
        doc["vulnerabilities"] = [not_affected("GHSA-t", "pkg:npm/t@1.0")]
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: json.dumps(doc).encode()})
        self.collect(api, FakeOsv({"pkg:npm/t@1.0": [vuln("GHSA-t", vector=CRITICAL)]}), self.at_tag("v1"), sources=self.APART)
        self.assertEqual(self.entry()["development"]["counts"], {**self.NONE, "not_affected": 1})
        self.assertEqual(self.entry()["counts"], self.NONE)

    def test_components_json_leaves_out_development_tools_counted_apart(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        self.collect(api, FakeOsv(), self.at_tag("v1"), sources=self.APART)
        self.assertEqual(self.components()["releases"][0]["components"], ["pkg:npm/a@1.0"])

    def test_the_summary_names_the_development_tools_counts(self):
        api = GhWithSboms(releases=[with_sbom("v1", 7)], sboms={7: sbom("pkg:npm/a@1.0", extra=[tool("pkg:npm/t@1.0")])})
        report = self.collect(api, FakeOsv({"pkg:npm/t@1.0": [vuln("GHSA-t", vector=HIGH)]}), self.at_tag("v1"),
                              sources=self.APART)
        self.assertIn("; development tools: 0 critical, 1 high, 0 medium", collect.summary(report))
```

For the last test, call the summary the way `test_the_summary_lists_the_counts` in the same class does.

- [ ] **Step 2: Run them and see them fail**

Run: `cd scripts && python3.14 -m unittest test_sources test_components test_collect 2>&1 | tail -40`
Expected: failures naming `development_apart`, `development_tools` and `development`; every older test passes.

- [ ] **Step 3: Implement**

`scripts/sources.py`: add `"development_apart"` to `COMMON`, extend its comment, and replace the `probe` check with:

```python
    for key in ("probe", "development_apart"):
        if key in source and not isinstance(source[key], bool):
            out.append(f"{repo}: {key} is not true or false")
```

`sources.toml`: under cap-tools' source add `development_apart = true`, and in the header after `probe`:

```toml
# development_apart (optional, true or false): the advisories against the components that the source's SBOM marks as
# development dependencies are counted apart from the product's (docs/adr/0049-development-tools-apart.md). Left out,
# every component counts as product: right for a repository whose development dependencies end up in what it ships.
```

`scripts/components.py`: split the test out of `_scope` and add the rule:

```python
def _marked(component: dict) -> bool:
    return any(isinstance(p, dict) and p.get("name") == DEV_PROPERTY and p.get("value") == "true"
               for p in component.get("properties") or [])


def _scope(component: dict) -> str:
    return "dev" if _marked(component) else "runtime"


def development_tools(found: list[dict]) -> list[dict]:
    """The components marked as development dependencies (docs/adr/0049-development-tools-apart.md).

    A version that is also listed without the mark is part of the product, so it is not among them.
    """
    product = {versioned(c.get("purl")) for c in found if not _marked(c)} - {None}
    return [c for c in found if _marked(c) and versioned(c.get("purl")) not in product]
```

`tree(content, development_apart=False)`: after `found = all_components(sbom)`:

```python
    tools = development_tools(found) if development_apart else []
    left_out = {id(c) for c in tools}
    found = [c for c in found if id(c) not in left_out]
    tool_refs = {c["bom-ref"] for c in tools if isinstance(c.get("bom-ref"), str)}
```

and after the loop that fills `graph`:

```python
    graph = {ref: [r for r in needs if r not in tool_refs] for ref, needs in graph.items() if ref not in tool_refs}
```

Say in its docstring that with `development_apart` the development tools are left out, also of the graph.

`scripts/advisories.py`, after `sbom_purls`:

```python
def sbom_tools(content: bytes) -> tuple[int, set[str]]:
    """(the components that are development tools, their purls to check); docs/adr/0049-development-tools-apart.md."""
    tools = components.development_tools(components.all_components(components.bom(content)))
    return len(tools), {p for c in tools if (p := checkable(c.get("purl")))}


def severity_counts(found: list[dict]) -> dict[str, int]:
    """The advisories per severity, those with an analysis apart as `not_affected` (ADR-0013)."""
    counts = {s: sum(1 for a in found if a["severity"] == s and "analysis" not in a) for s in SEVERITIES}
    return {**counts, "not_affected": sum(1 for a in found if "analysis" in a)}
```

In `advisories_status`: `apart = source.get("development_apart", False)`; store
`(*sbom_purls(content), sbom_analyses(content), sbom_tools(content) if apart else (0, set()))` in `read` and widen its
annotation; call `components.tree(content, development_apart=apart)`. Then:

```python
        n_components, release_purls, not_checked, analyses, (n_tools, tool_purls) = held
        found, excluded = release_advisories(release_purls, ids, vulns)
        ignored = apply_analyses(found, analyses)
        for a in found:
            if a["purl"] in tool_purls:
                a["development"] = True
        product = severity_counts([a for a in found if "development" not in a])
        tools = {"components": n_tools, "counts": severity_counts([a for a in found if "development" in a])} if n_tools else None
        entries.append({**head, "components": n_components, "not_checked": not_checked, "counts": product,
                        **({"development": tools} if apart else {}),
                        "ignored_analyses": ignored, "advisories": found,
                        **({"outside_stated_range": excluded} if excluded else {})})
```

`scripts/collect.py`, the summary: after `counts = …`:

```python
                if e.get("development"):
                    tools = e["development"]["counts"]
                    counts += "; development tools: " + ", ".join(f"{tools[s]} {s}" for s in (*SEVERITIES, "not_affected"))
```

- [ ] **Step 4: Run the tests again**

Run: `cd scripts && python3.14 -m unittest test_sources test_components test_collect test_third_party 2>&1 | tail -5`
Expected: OK. `test_the_latest_release_is_looked_up_and_stored_as_adr_0008_shows` passes unchanged.

- [ ] **Step 5: Commit** as `feat(collector): development tools' advisories are counted apart where a source says so (#222)`

---

### Task 2: The report

**Files:**
- Modify: `scripts/report_advisories.py`
- Test: `scripts/test_report.py` (the class that holds `store_advisories`)

**Interfaces:**
- Consumes: Task 1's `development` per release and per advisory.
- Produces: no new names outside the module. `current_short`, `current_long`, `advisories_table` and `current_flags` keep their signatures, so `report.py`, `report_security.py` and `report_repos.py` do not change.

- [ ] **Step 1: Write the failing tests**

```python
    def with_tools(self, *tools, advisories=(), **over) -> dict:
        """An entry whose development tools have these advisories, beside the product's `advisories`."""
        counts = {s: sum(1 for a in tools if a["severity"] == s and "analysis" not in a) for s in report_text.SEVERITIES}
        counts["not_affected"] = sum(1 for a in tools if "analysis" in a)
        entry = self.current(advisories=advisories, **over)
        return {**entry, "advisories": [*advisories, *({**a, "development": True} for a in tools)],
                "development": {"components": 120, "counts": counts}}

    def test_development_tools_stand_beside_the_product_and_leave_its_mark_alone(self):
        self.store(self.finance())
        for tools, text in (
            ([self.advisory("GHSA-t")], "✅ 0 critical, 0 high · 🔧 development tools: 1 high <sub>osv · 2026.11.29</sub>"),
            ([self.advisory("GHSA-c", "critical", 9.8), self.advisory("GHSA-t")],
             "✅ 0 critical, 0 high · 🔧 development tools: 1 critical, 1 high <sub>osv · 2026.11.29</sub>"),
            ([], "✅ 0 critical, 0 high · 🔧 development tools: 0 high <sub>osv · 2026.11.29</sub>"),
        ):
            with self.subTest(text):
                self.store_advisories("jan-ru/finance-tools", self.with_tools(*tools))
                page = self.render()
                self.assertIn(text, self.overview(page))
                self.assertIn(text, page.split("### Exposure")[1])

    def test_development_tools_that_the_sbom_does_not_mark_are_not_measured(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", {**self.current(), "development": None})
        page = self.render()
        self.assertIn("✅ 0 critical, 0 high · 🔧 development tools: _not measured_ <sub>osv", self.overview(page))
        self.assertIn("<br>🔧 development tools: _not measured_ |", page)

    def test_only_a_critical_in_the_development_tools_is_flagged(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(
            self.advisory("GHSA-c", "critical", 9.8), self.advisory("GHSA-old", published="2026-01-01T00:00:00Z")))
        flags = self.attention(self.render())
        self.assertIn("🔴 **finance-tools · finance**: 1 critical advisory in development tools against 2026.11.29 (osv)", flags)
        self.assertNotIn("1 critical advisory against", flags)
        self.assertNotIn("published more than", flags)

    def test_a_not_affected_critical_in_the_development_tools_is_not_flagged(self):
        analysis = {"state": "not_affected", "justification": "code_not_reachable", "detail": "never called"}
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(self.advisory("GHSA-c", "critical", 9.8, analysis=analysis)))
        page = self.render()
        self.assertNotIn("development tools", self.attention(page))
        self.assertIn("🔧 development tools: 0 high, 1 not affected <sub>", self.overview(page))

    def test_the_development_tools_have_a_list_of_their_own(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(self.advisory("GHSA-t"), advisories=[self.advisory("GHSA-p")]))
        text = self.render()
        product, tools = text.split("advisories against 2026.11.29: 1</summary>")[1].split(
            "advisories in development tools against 2026.11.29: 1</summary>")
        self.assertIn("GHSA-p", product)
        self.assertNotIn("GHSA-t", product)
        self.assertIn("GHSA-t", tools.split("</details>")[0])

    def test_the_repository_section_counts_the_development_tools_per_severity(self):
        self.store(self.finance())
        self.store_advisories("jan-ru/finance-tools", self.with_tools(self.advisory("GHSA-t")))
        self.assertIn("<br>🔧 development tools: 0 critical · 1 high · 0 medium · 0 low · 0 unscored |", self.render())
```

- [ ] **Step 2: Run them and see them fail**

Run: `cd scripts && python3.14 -m unittest test_report 2>&1 | tail -30`
Expected: the six new tests fail; the older ones pass.

- [ ] **Step 3: Implement** in `scripts/report_advisories.py`

```python
TOOLS = "🔧 development tools: "  # docs/adr/0049-development-tools-apart.md


def tools_short(c: Current) -> str:
    """The development tools' part of the short cell; nothing for a source that does not count them apart."""
    if "development" not in c:
        return ""
    if c["development"] is None:
        return f" · {TOOLS}{NM}"
    n = c["development"]["counts"]
    critical = f"{n['critical']} critical, " if n["critical"] else ""
    excused = f", {n['not_affected']} not affected" if n.get("not_affected") else ""
    return f" · {TOOLS}{critical}{n['high']} high{excused}"


def counts_long(counts: dict) -> str:
    text = " · ".join(f"{counts[s]} {s}" for s in SEVERITIES)
    return text + (f" · {counts['not_affected']} not affected" if counts.get("not_affected") else "")


def tools_long(c: Current) -> str:
    if "development" not in c:
        return ""
    return f"<br>{TOOLS}{counts_long(c['development']['counts']) if c['development'] else NM}"
```

- `current_short`: put `{tools_short(c)}` between `{excused}` and ` <sub>osv`.
- `current_long`: use `counts_long(c["counts"])`, and end the text with `{frozen}{tools_long(c)}`.
- `advisories_table`: move everything from `analysed = …` to the closing `</details>` into
  `details(found, unscored, title, c, now) -> list[str]`, which returns `[]` for no advisories, takes the unscored count
  as an argument instead of reading `c["counts"]`, and is called twice:

```python
def advisories_table(c: Current, now: datetime, name: str | None = None) -> list[str]:
    """The product's advisories, then those against development tools counted apart, each a collapsed list."""
    found = c.get("advisories") or []
    title = f"{name}: advisories" if name else "Advisories"
    out = details([a for a in found if not a.get("development")], (c.get("counts") or {}).get("unscored", 0), title, c, now)
    if c.get("development"):
        out += details([a for a in found if a.get("development")], c["development"]["counts"]["unscored"],
                       f"{title} in development tools", c, now)
    return [*out, *outside_range_lines(c, name)]
```

- `current_flags`: after the critical flag:

```python
        tools = (c.get("development") or {}).get("counts", {}).get("critical", 0)
        if tools:
            flags.append(f"🔴 **{name}**: {tools} critical {'advisory' if tools == 1 else 'advisories'} in development tools "
                         f"against {cell(c['tag'])} (osv)")
```

  and add `and not a.get("development")` to the condition of `late`.

- [ ] **Step 4: Run the whole suite**

Run: `python3.14 -m unittest discover -s scripts 2>&1 | tail -4`
Expected: OK.

- [ ] **Step 5: Commit** as `feat(report): development tools' advisories beside the product's (#222)`

---

### Task 3: The decision, the specs and a run on real data

**Files:**
- Create: `docs/adr/0049-development-tools-apart.md`
- Modify: `docs/adr/README.md`, `docs/adr/0008-current-advisories.md`, `docs/adr/0037-direct-dependencies-from-the-sboms-graph.md`, `docs/specs/advisory-checks.md`, `docs/specs/sbom-ingestion.md`, `docs/specs/third-party-dependencies.md`, `docs/specs/collector.md`, `features.toml`, `CHANGELOG.md`, the module docstrings of `scripts/collect.py` and `scripts/report.py` where they describe the counts

- [ ] **Step 1: ADR-0049**, status `Proposed`, in the form of ADR-0048: the context, the decision and the ruled-out alternatives from the design's sections 1, 2 and 7, and the consequences from its sections 4 and 5. It amends ADR-0008 (points 1 and 6) and ADR-0037 (point 4: the stored list leaves the tools out). Both keep their status and gain an `## Amended` section that names the points and ADR-0049, as `docs/adr/README.md` describes. Add its row to the index and to `adrs` of the features `advisory-checks`, `sbom-ingestion` and `third-party-dependencies`.
- [ ] **Step 2: The specs**, in the present tense. Each new behaviour is a statement that cites its test from Task 1 or 2 by full id. `collector.md` gets the row `development_apart | both`. `advisory-checks.md` gets the new fields in "Stored", and the cells and the flag in "Report". `sbom-ingestion.md` says what the property decides, and its cap-tools row says what is true today: written by cap-tools' own `code-quality.yml`, production dependencies only, development tools to follow.
- [ ] **Step 3: `CHANGELOG.md`**, under `[Unreleased]`, `### Added`: one entry with the visible change and `(#222, ADR-0049)`.
- [ ] **Step 4: Check**

Run: `python3.14 scripts/features.py` and `python3.14 -m unittest discover -s scripts 2>&1 | tail -4`
Expected: both succeed.
- [ ] **Step 5: Commit** as `docs: ADR-0049 and the specs for development tools' advisories (#222)`
- [ ] **Step 6: The run on real data** (the coordinator does this, not a subagent): cap-tools' full SBOM and its `--prod` SBOM go through `advisories_status` with OSV's real answers. The product's `counts` and advisory ids must be the same for both.

---

After the review of the whole branch: set ADR-0049 to `Accepted` in the file and the index, and remove both files in `docs/designs/`.
