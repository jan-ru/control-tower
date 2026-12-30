"""Current advisories (docs/adr/0008-current-advisories.md) against each release's SBOM: OSV, CVSS, VEX analyses
and GitHub's stated range where OSV's is open (docs/adr/0014-github-stated-range.md); advisories.json. Split from
collect.py (#185).
"""

from __future__ import annotations

import json
import re
import threading
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import components
from releases import publishes_metrics, stored_at_tags
from timestamps import instant


SBOM_ASSET = "sbom.cdx.json"
OSV_API = "https://api.osv.dev"
OSV_BATCH = 1000  # the most queries OSV takes in one querybatch call
SEVERITIES = ("critical", "high", "medium", "low", "unscored")


def osv_api(path: str, body: dict | None = None) -> dict:
    """One call to api.osv.dev: a POST with `body` as JSON, or a GET without it. It sends nothing but `body`."""
    request = urllib.request.Request(
        OSV_API + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def roundup(value: float) -> float:
    """CVSS v3.1's Roundup: the smallest number with one decimal that is not below `value`, free of float noise."""
    whole = round(value * 100_000)
    return whole / 100_000 if whole % 10_000 == 0 else (whole // 10_000 + 1) / 10


CVSS3_WEIGHTS = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}
CVSS3_PR = {"U": {"N": 0.85, "L": 0.62, "H": 0.27}, "C": {"N": 0.85, "L": 0.68, "H": 0.5}}  # by scope


def cvss3_score(vector: str) -> float | None:
    """The base score of a CVSS v3.0 or v3.1 vector, by the FIRST specification's formula; None if it is not one."""
    parts = vector.strip().split("/")
    if not parts or parts[0] not in ("CVSS:3.0", "CVSS:3.1"):
        return None
    pairs = [p.split(":", 1) for p in parts[1:]]
    metrics = dict(p for p in pairs if len(p) == 2)
    if len(metrics) != len(pairs):  # a metric given twice, or a part that is no metric, makes the vector invalid
        return None
    try:
        scope = metrics["S"]
        w = {k: CVSS3_WEIGHTS[k][metrics[k]] for k in CVSS3_WEIGHTS}
        pr = CVSS3_PR[scope][metrics["PR"]]
    except KeyError:
        return None
    iss = 1 - (1 - w["C"]) * (1 - w["I"]) * (1 - w["A"])
    impact = 6.42 * iss if scope == "U" else 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    exploitability = 8.22 * w["AV"] * w["AC"] * pr * w["UI"]
    if impact <= 0:
        return 0.0
    total = impact + exploitability if scope == "U" else 1.08 * (impact + exploitability)
    return roundup(min(total, 10))


def band(score: float) -> str:
    """critical ≥ 9.0, high ≥ 7.0, medium ≥ 4.0, low > 0; a score of 0.0 is `none`, listed but not counted."""
    return "critical" if score >= 9 else "high" if score >= 7 else "medium" if score >= 4 else "low" if score > 0 else "none"


def severity_of(vuln: dict) -> tuple[str, float | None, str | None]:
    """(severity, score, why unscored): the highest CVSS v3.x score among the advisory's severity entries."""
    entries = list(vuln.get("severity") or []) + [s for a in vuln.get("affected") or [] for s in a.get("severity") or []]
    scores = [s for s in (cvss3_score(str(e.get("score", ""))) for e in entries if e.get("type") == "CVSS_V3") if s is not None]
    if scores:
        return band(max(scores)), max(scores), None
    return "unscored", None, "cvss_v4_only" if any(e.get("type") == "CVSS_V4" for e in entries) else "no_cvss"


def checkable(purl: object) -> str | None:
    """The purl as sent to OSV, without qualifiers or subpath; None when it is not a purl with a version."""
    return components.versioned(purl)


def sbom_purls(content: bytes) -> tuple[int, list[str], int]:
    """(components, the distinct purls to check, components not checked). ValueError when it is no CycloneDX JSON."""
    found = components.all_components(components.bom(content))
    purls = {p for c in found if (p := checkable(c.get("purl")))}
    return len(found), sorted(purls), sum(1 for c in found if checkable(c.get("purl")) is None)


def sbom_tools(content: bytes) -> tuple[int, set[str]]:
    """(the components that are development tools, their purls to check); docs/adr/0049-development-tools-apart.md."""
    tools = components.development_tools(components.all_components(components.bom(content)))
    return len(tools), {p for c in tools if (p := checkable(c.get("purl")))}


def severity_counts(found: list[dict]) -> dict[str, int]:
    """The advisories per severity, those with an analysis apart as `not_affected` (ADR-0013)."""
    counts = {s: sum(1 for a in found if a["severity"] == s and "analysis" not in a) for s in SEVERITIES}
    return {**counts, "not_affected": sum(1 for a in found if "analysis" in a)}


# CycloneDX's `analysis.justification` values (docs/adr/0013-recorded-not-affected-analyses.md).
JUSTIFICATIONS = frozenset({
    "code_not_present", "code_not_reachable", "requires_configuration", "requires_dependency", "requires_environment",
    "protected_by_compiler", "protected_at_runtime", "protected_at_perimeter", "protected_by_mitigating_control",
})


def sbom_analyses(content: bytes) -> list[dict]:
    """The `not_affected` entries of the SBOM's VEX, `vulnerabilities[]` (docs/adr/0013-recorded-not-affected-analyses.md).

    Each as {"ids": the advisory ids it names (`id` and `references[].id`), "purls": the checkable purls of the
    components its `affects[].ref` names by `bom-ref`, "analysis": what is stored beside the advisory, or None when the
    entry lacks a justification from CycloneDX's list or a detail}. An entry in another state changes nothing and is
    left out; one that is no JSON object counts as an analysis that applies to nothing. Called after sbom_purls, which
    has refused what is no CycloneDX JSON; ValueError when `vulnerabilities` is not a list.
    """
    bom = json.loads(content)
    refs: dict[str, str] = {}
    pending = list(bom.get("components") or [])
    while pending:
        component = pending.pop()
        pending += component.get("components") or []
        purl = checkable(component.get("purl"))
        if isinstance(component.get("bom-ref"), str) and purl:
            refs[component["bom-ref"]] = purl
    entries = bom.get("vulnerabilities") or []
    if not isinstance(entries, list):
        raise ValueError("vulnerabilities is not a list")
    found = []
    for entry in entries:
        if not isinstance(entry, dict):
            found.append({"ids": set(), "purls": set(), "analysis": None})
            continue
        analysis = entry.get("analysis") if isinstance(entry.get("analysis"), dict) else {}
        if analysis.get("state") != "not_affected":
            continue
        names = [entry.get("id"), *(r.get("id") for r in entry.get("references") or [] if isinstance(r, dict))]
        affects = [a.get("ref") for a in entry.get("affects") or [] if isinstance(a, dict)]
        detail = analysis.get("detail")
        valid = analysis.get("justification") in JUSTIFICATIONS and isinstance(detail, str) and detail.strip()
        found.append({
            "ids": {n for n in names if isinstance(n, str)},
            "purls": {refs[r] for r in affects if isinstance(r, str) and r in refs},
            "analysis": {"state": "not_affected", "justification": analysis["justification"], "detail": detail.strip()} if valid else None,
        })
    return found


def apply_analyses(found: list[dict], analyses: list[dict]) -> int:
    """Store each valid analysis beside the advisories it names (by id or alias) on the components it affects.

    Returns the analyses that applied to none: malformed, or naming no advisory found against those components.
    """
    used: set[int] = set()
    for adv in found:
        names = {adv["id"], *adv["aliases"]}
        matching = [i for i, a in enumerate(analyses) if a["analysis"] and adv["purl"] in a["purls"] and names & a["ids"]]
        if matching:
            adv["analysis"] = analyses[matching[0]]["analysis"]
            used.update(matching)
    return len(analyses) - len(used)


def affecting(purls: list[str], osv: Callable[..., dict]) -> dict[str, list[str]]:
    """purl -> the ids of the advisories OSV lists for it, every page of every batch."""
    found: dict[str, list[str]] = {p: [] for p in purls}
    pending = [(p, None) for p in purls]
    while pending:
        batch, pending = pending[:OSV_BATCH], pending[OSV_BATCH:]
        queries = [{"package": {"purl": p}, **({"page_token": t} if t else {})} for p, t in batch]
        results = osv("/v1/querybatch", {"queries": queries}).get("results", [])
        if len(results) != len(batch):
            raise ValueError(f"OSV answered {len(results)} results to {len(batch)} queries")
        for (purl, _), result in zip(batch, results):
            found[purl] += [v["id"] for v in result.get("vulns") or []]
            if result.get("next_page_token"):
                pending.append((purl, result["next_page_token"]))
    return found


def grouped(vulns: list[dict]) -> list[list[dict]]:
    """The advisories of one package, grouped so that ids that are aliases of each other count once."""
    groups: list[tuple[set[str], list[dict]]] = []
    for vuln in vulns:
        names = {vuln["id"], *(vuln.get("aliases") or [])}
        joined = [g for g in groups if g[0] & names]
        groups = [g for g in groups if not g[0] & names]
        groups.append((names.union(*[g[0] for g in joined]), [v for g in joined for v in g[1]] + [vuln]))
    return [members for _, members in groups]


def advisory(purl: str, members: list[dict]) -> dict:
    scored = [(severity_of(v), v) for v in members]
    ranked = sorted(scored, key=lambda sv: (sv[0][1] is None, -(sv[0][1] or 0), sv[1]["id"]))
    (severity, score, why), first = ranked[0]
    if why == "no_cvss" and any(s[2] == "cvss_v4_only" for s, _ in scored):
        why = "cvss_v4_only"
    ids = {v["id"] for v in members}
    entry = {
        "id": first["id"],
        "aliases": sorted((ids | {a for v in members for a in v.get("aliases") or []}) - {first["id"]}),
        "purl": purl,
        "severity": severity,
        "score": score,
        "published": min((v["published"] for v in members if v.get("published")), default=None, key=utc),
    }
    if why:
        entry["unscored"] = why
    return entry


def utc(timestamp: str) -> datetime:
    """An OSV timestamp as an aware instant; one without a zone (or a bare date) is taken as UTC."""
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


RANK = {s: i for i, s in enumerate(("critical", "high", "medium", "low", "none", "unscored"))}


# --- GitHub's stated range where OSV's is open (docs/adr/0014-github-stated-range.md) ---------------------------------

SEMVER = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?")
CONSTRAINT = re.compile(r"(<=|>=|<|>|=)?\s*(\S+)")


def semver(version: str) -> tuple | None:
    """A Semantic Versioning 2.0 version as a key that sorts by its precedence; None when it is not one."""
    match = SEMVER.fullmatch(version.strip())
    if not match:
        return None
    major, minor, patch, pre = match.groups()
    # A release sorts after its pre-releases; numeric identifiers sort below alphanumeric ones and by value.
    ids = tuple((0, int(i), "") if i.isdigit() else (1, 0, i) for i in pre.split(".")) if pre else ()
    return int(major), int(minor), int(patch), not pre, ids


def outside_stated_range(version: str, stated: str) -> bool:
    """Whether `version` lies outside a GitHub range such as `< 0.19.3` or `>= 7.0.0, < 11.0.1`.

    True only when the range ends in an exclusive upper bound, which names the first fixed version: past `<= X`
    nothing is known, so a version there is not taken as fixed. False whenever a part cannot be read.
    """
    key = semver(version)
    parts = [CONSTRAINT.fullmatch(p.strip()) for p in stated.split(",")]
    if key is None or not parts or not all(parts):
        return False
    bounds = [(m.group(1) or "=", semver(m.group(2))) for m in parts]
    if any(k is None for _, k in bounds) or not any(op == "<" for op, _ in bounds):
        return False
    holds = {"<": lambda k: key < k, "<=": lambda k: key <= k, ">": lambda k: key > k, ">=": lambda k: key >= k,
             "=": lambda k: key == k}
    return not all(holds[op](k) for op, k in bounds)


def purl_package(purl: str) -> tuple[str, str, str]:
    """(OSV ecosystem name for the purl type, package name, version): `pkg:npm/%40s/x@1.0` as `npm`, `@s/x`, `1.0`."""
    path, _, version = purl.removeprefix("pkg:").rpartition("@")
    kind, _, name = path.partition("/")
    return kind, urllib.parse.unquote(name), urllib.parse.unquote(version)


def stated_range(purl: str, vuln: dict) -> str | None:
    """GitHub's stated range when it shows that this npm version is not affected although OSV lists it; else None.

    GitHub publishes an advisory whose fix is not on the registry (SheetJS's xlsx ships from its own CDN) with an
    open OSV range, `introduced: 0` and nothing after it, and puts the advisory's range in
    `database_specific.last_known_affected_version_range`. OSV then matches every version. This returns that range
    only when every entry of the advisory for the package is such an open range, whose version list (OSV fills it from
    the registry) does not name this version, and the version lies outside it; any other shape keeps OSV's answer.
    """
    kind, name, version = purl_package(purl)
    if kind != "npm":  # the ranges are compared as SemVer, which is npm's ordering
        return None
    entries = [a for a in vuln.get("affected") or []
               if (a.get("package") or {}).get("ecosystem") == "npm" and (a.get("package") or {}).get("name") == name]
    stated = [str((a.get("database_specific") or {}).get("last_known_affected_version_range") or "") for a in entries]
    open_only = all(
        version not in (a.get("versions") or []) and a.get("ranges")
        and all(set(e) <= {"introduced"} for r in a["ranges"] for e in r.get("events") or [])
        for a in entries
    )
    if entries and open_only and all(s and outside_stated_range(version, s) for s in stated):
        return "; ".join(dict.fromkeys(stated))
    return None


def release_advisories(purls: list[str], ids: dict[str, list[str]], vulns: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """(the advisories that affect the purls, those OSV lists that GitHub's stated range excludes)."""
    found, excluded = [], []
    for purl in purls:
        live = [vulns[i] for i in dict.fromkeys(ids[purl]) if not vulns[i].get("withdrawn")]
        outside = {v["id"]: r for v in live if (r := stated_range(purl, v))}
        excluded += [{"id": i, "purl": purl, "range": r} for i, r in outside.items()]
        found += [advisory(purl, members) for members in grouped([v for v in live if v["id"] not in outside])]
    ranked = sorted(found, key=lambda a: (RANK[a["severity"]], -(a["score"] or 0), a["id"], a["purl"]))
    return ranked, sorted(excluded, key=lambda e: (e["purl"], e["id"]))


def sbom_asset(release: dict) -> dict | None:
    return next((a for a in release.get("assets", []) if a.get("name") == SBOM_ASSET), None)


def advisories_status(
    source: dict, history: Path, status: dict, releases: list[dict], api: Callable[..., bytes], osv: Callable[..., dict],
    vulns: dict[str, dict], now: datetime, by_assets: bool = False,
) -> tuple[dict | None, list[tuple[str, str]], dict[str, dict]]:
    """(advisories.json for the source, or None when none of its releases carries an SBOM; what of the SBOMs it could not
    read, `advisories` or `dependencies`, with the error;
    the tree of each SBOM read, by tag (docs/adr/0037-direct-dependencies-from-the-sboms-graph.md)).

    The latest release per artifact is the one in `status` (releases.json), so the SBOM comes from the release whose
    metrics.json names the artifact. `vulns` caches each advisory fetched in this run, across sources. An error from
    GitHub or OSV is raised, so the caller keeps the old file.

    `by_assets`: a release with a metrics.json in its list of files counts as measured for `missing_sbom` too, for a
    history that does not hold the file of every release.
    """
    repo = source["repo"]
    at_tags = stored_at_tags(history, repo)

    def measured(release: dict) -> bool:
        return release["tag_name"] in at_tags or (by_assets and publishes_metrics(release))

    stamped = [instant(r["published_at"]) for r in releases if measured(r) and sbom_asset(r)]
    if not stamped:
        return None, [], {}
    split_at = min(stamped)
    without_sbom = [
        {"tag": r["tag_name"], "published_at": r["published_at"], "url": r["html_url"]}
        for r in releases
        if measured(r) and not sbom_asset(r) and instant(r["published_at"]) >= split_at
    ]
    by_tag = {r["tag_name"]: r for r in releases}
    apart = source.get("development_apart", False)
    trees: dict[str, dict] = {}
    unreadable: list[tuple[str, str]] = []
    # tag -> what its SBOM holds, or why it could not be read
    read: dict[str, tuple[int, list[str], int, list[dict], tuple[int, set[str]]] | str] = {}
    for entry in status["releases"]:
        asset = sbom_asset(by_tag.get(entry["tag"], {}))
        if asset and entry["tag"] not in read:
            content = api("-H", "Accept: application/octet-stream", f"repos/{repo}/releases/assets/{asset['id']}")
            try:
                read[entry["tag"]] = (*sbom_purls(content), sbom_analyses(content),
                                      sbom_tools(content) if apart else (0, set()))
            except ValueError as error:
                read[entry["tag"]] = str(error)
            else:
                try:
                    trees[entry["tag"]] = components.tree(content, development_apart=apart)
                except Exception as error:  # noqa: BLE001 - the advisories of this release stand
                    unreadable.append(("dependencies", f"{repo}: components of {entry['tag']}: {error}"))
    purls = sorted({p for r in read.values() if not isinstance(r, str) for p in r[1]})
    ids = affecting(purls, osv)
    for vuln_id in sorted({i for found in ids.values() for i in found} - vulns.keys()):
        vulns[vuln_id] = osv(f"/v1/vulns/{urllib.parse.quote(vuln_id, safe='')}")
    entries = []
    for entry in status["releases"]:
        if entry["tag"] not in read:
            continue
        head = {**({"artifact": entry["artifact"]} if "artifact" in entry else {}), "tag": entry["tag"]}
        held = read[entry["tag"]]
        if isinstance(held, str):
            entries.append({**head, "error": f"{SBOM_ASSET} could not be read: {held}"})
            unreadable.append(("advisories", f"{repo}: {SBOM_ASSET} of {entry['tag']}: {held}"))
            continue
        n_components, release_purls, not_checked, analyses, (n_tools, tool_purls) = held
        found, excluded = release_advisories(release_purls, ids, vulns)
        ignored = apply_analyses(found, analyses)
        for a in found:
            if a["purl"] in tool_purls:
                a["development"] = True
        product = severity_counts([a for a in found if "development" not in a])
        tools = ({"components": n_tools, "counts": severity_counts([a for a in found if "development" in a])}
                 if n_tools else None)
        entries.append({**head, "components": n_components, "not_checked": not_checked, "counts": product,
                        **({"development": tools} if apart else {}),
                        "ignored_analyses": ignored, "advisories": found,
                        **({"outside_stated_range": excluded} if excluded else {})})
    doc = {"repo": repo, "checked_at": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "osv", "releases": entries}
    if without_sbom:
        doc["missing_sbom"] = sorted(without_sbom, key=lambda m: instant(m["published_at"]), reverse=True)
    return doc, unreadable, trees


class PrefetchingOsv:
    """OSV, fetching every advisory a querybatch names right away, side by side; advisories_status then asks for each in turn."""

    def __init__(self, osv: Callable[..., dict], pool: ThreadPoolExecutor):
        self.osv, self.pool, self.lock, self.pending = osv, pool, threading.Lock(), {}

    def path(self, vuln_id: str) -> str:
        return f"/v1/vulns/{urllib.parse.quote(vuln_id, safe='')}"

    def __call__(self, path: str, body: dict | None = None) -> dict:
        if body is not None:
            answer = self.osv(path, body)
            with self.lock:
                for result in answer.get("results", []):
                    for v in result.get("vulns") or []:
                        if self.path(v["id"]) not in self.pending:
                            self.pending[self.path(v["id"])] = self.pool.submit(self.osv, self.path(v["id"]))
            return answer
        with self.lock:
            future = self.pending.get(path)
        return future.result() if future else self.osv(path)
