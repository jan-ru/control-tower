"""report.json, the report a repository makes of itself (docs/adr/0051-the-report-format-version-1.md), from what the
scripts stored about it. Pure but for reading that directory; scripts/repository_report.py is the program.

It is built field by field: nothing that was read is copied whole, so what is not named here never leaves. A value the
schema would refuse is left out where its field is optional, so that one odd value does not cost the report. The patterns
and limits are the schema's own, read from it, so there is one place that says what a name or a version may look like.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

from components import several_versions
from flags import Flag
from jobs import kind_of
from report import read_measurements
from report_availability import days
from report_performance import delivery
from report_repos import inside, lines_in
from timestamps import instant

SCHEMA = Path(__file__).resolve().parent.parent / "schema" / "report.v1.schema.json"
FORMAT = json.loads(SCHEMA.read_text(encoding="utf-8"))
DEFS = FORMAT["$defs"]
EXTRA = FORMAT["properties"]["measurements"]["items"]["properties"]["extra"]
SEVERAL = FORMAT["properties"]["dependencies"]["items"]["properties"]["several_versions"]["items"]["properties"]["name"]
SCHEDULE = FORMAT["properties"]["jobs"]["items"]["properties"]["schedule"]["items"]

# What the schema's `text` refuses, and lone surrogates, which are no text at all.
HIDDEN = re.compile("[" + DEFS["text"]["pattern"].removeprefix("^[^").removesuffix("]+$") + "\ud800-\udfff]")

# The events GitHub documents for `on:`. scripts/schedules.py reads that key loosely, so another word may be a directory.
EVENTS = frozenset({
    "branch_protection_rule", "check_run", "check_suite", "create", "delete", "deployment", "deployment_status",
    "discussion", "discussion_comment", "fork", "gollum", "image_version", "issue_comment", "issues", "label", "merge_group",
    "milestone", "page_build", "public", "pull_request", "pull_request_review", "pull_request_review_comment",
    "pull_request_target", "push", "registry_package", "release", "repository_dispatch", "schedule", "status", "watch",
    "workflow_call", "workflow_dispatch", "workflow_run",
})
INTERVALS = frozenset({"daily", "weekly", "monthly", "quarterly", "semiannually", "yearly"})  # Dependabot's, beside cron

# Figures that come from features.toml: without that file they are not measured, though the index writes 0.
OF_THE_REGISTRY = ("features", "features_without_spec", "specs", "statements", "statements_untested", "tests_uncited",
                   "adrs_unnamed")
OF_THE_FILES = ("tests", "adrs", "baseline_files", "baseline_entries", "known_test_failures", "infrastructure_not_in_code",
                "loc", "open_issues")
SEVERITY_COUNTS = tuple(DEFS["severity_counts"]["required"])


def why(error: object) -> str:
    """The class of an error, never its text, which could carry anything: `HTTP 403` when it names a state."""
    states = re.findall(r"HTTP (?:Error )?([1-5][0-9]{2})\b", str(error))
    return f"HTTP {states[-1]}" if states else "not readable"


# --- values ----------------------------------------------------------------------------------------------------------


def present(**fields: object) -> dict:
    """The fields that have a value: what was not measured is left out."""
    return {name: value for name, value in fields.items() if value is not None}


def fits(name: str, value: object) -> str | None:
    """*value* when it is a text as the schema's `$defs` entry *name* describes it."""
    return matches(DEFS[name], value)


def matches(rule: dict, value: object) -> str | None:
    good = isinstance(value, str) and len(value) <= rule["maxLength"] and not HIDDEN.search(value)
    return value if good and re.fullmatch(rule["pattern"], value) else None


def line(value: object, limit: int) -> str | None:
    """A text for people on one line, without hidden characters, cut at the limit."""
    text = " ".join(HIDDEN.sub(" ", str(value)).split())
    return (text if len(text) <= limit else text[: limit - 1] + "…") or None


def without_paths(text: str) -> str:
    """For a gate's and a scanner's name, which the repository chooses: a word that holds a slash is taken for a source path."""
    return re.sub(r"[^\s,]*/[^\s,]*", "…", text)


def label(value: object) -> str | None:
    return line(value, DEFS["label"]["maxLength"])


def number(value: object) -> int | float | None:
    """JSON as Python reads it can hold NaN and Infinity, which are no JSON."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if isinstance(value, int) or math.isfinite(value) else None


def time(value: str | datetime) -> str:
    moment = instant(value) if isinstance(value, str) else value
    return f"{moment.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"


def numbers(read: dict | None, *names: str) -> dict:
    return present(**{name: number((read or {}).get(name)) for name in names})


# --- parts: each gives None when it was not read or does not apply ------------------------------------------------------


def stored(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def head(entry: dict) -> dict:
    """What an entry about one release starts with."""
    return present(artifact=entry.get("artifact"), tag=entry["tag"])


def measurement(d: dict) -> dict:
    quality, security, performance = (d.get(k) or {} for k in ("quality", "security", "performance"))
    scanned, scorecard = security.get("vulnerabilities"), security.get("scorecard")
    if scorecard and not fits("package_version", scorecard["version"]):
        scorecard = None  # a score is only comparable with its version
    extra = {k: v if isinstance(v, bool) else number(v) for k, v in (d.get("extra") or {}).items()
             if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", k)}
    extra = dict(sorted(present(**extra).items())[: EXTRA["maxProperties"]])
    return present(
        artifact=d.get("artifact"), commit=d["commit"], ref=d["ref"], measured_at=time(d["measured_at"]),
        gates=[{"name": label(without_paths(g["name"])) or "…", "passed": g["passed"]} for g in d.get("gates") or []] or None,
        quality=present(**numbers(quality, "coverage_pct", "lint_errors", "type_errors"),
                        tests=numbers(quality.get("tests"), "passed", "failed", "skipped") or None) or None,
        security=present(
            vulnerabilities=scanned and present(scanner=label(without_paths(scanned["scanner"])),
                                                **numbers(scanned, "critical", "high", "medium", "low")),
            secrets_found=number(security.get("secrets_found")),
            scorecard=scorecard and present(version=scorecard["version"], **numbers(scorecard, "score"),
                                            checks=numbers(scorecard.get("checks"), *(scorecard.get("checks") or {})) or None),
        ) or None,
        performance=present(lighthouse=numbers(performance.get("lighthouse"), "performance", "accessibility", "best_practices",
                                               "seo") or None) or None,
        extra=extra or None)


def measurements(history: Path) -> list[dict]:
    return [measurement(d) for d in read_measurements(history)[1]]


def bare(releases: list[dict]) -> list[dict]:
    return [{"tag": r["tag"], "published_at": time(r["published_at"])} for r in releases]


def releases(status: dict | None, advisories_read: dict | None) -> dict | None:
    if status is None:
        return None

    def latest(e: dict) -> dict:
        # Only a package that is no path is named; when the packages were counted, none was missing.
        unmatched = len(e["unmatched"]) if "unmatched" in e else 0 if e["counted"] == "paths" else None
        return present(**head(e), published_at=time(e["published_at"]), url=e["url"], commits_since=e["commits_since"],
                       counted=e["counted"], unmatched=unmatched)

    return present(last_change=time(status["last_change"]), latest=[latest(e) for e in status["releases"]],
                   without_metrics=bare(status.get("missing_metrics", [])),
                   without_sbom=None if advisories_read is None else bare(advisories_read.get("missing_sbom", [])))


def deliveries(read: dict | None, now: datetime, window_days: int, fix_days: int) -> list[dict] | None:
    by_artifact: dict[str | None, list[dict]] = {}
    for e in (read or {}).get("releases", []):
        by_artifact.setdefault(e.get("artifact"), []).append(e)

    def figures(artifact: str | None, entries: list[dict]) -> dict:
        f = delivery(entries, now, window_days, fix_days)
        return present(artifact=artifact, since=time(f["since"]), full=f["full"], releases=f["releases"], settled=f["settled"],
                       fix_releases=f["fixed"], commits=f["commits"],
                       lead_time_hours=None if f["lead"] is None else round(f["lead"], 2))

    # No release names an artifact: nothing was measured, which is not a list without releases.
    return [figures(a, entries) for a, entries in by_artifact.items()] or None


def advisory(a: dict) -> dict | None:
    """None for one that names no package as the schema takes it; the counts still have it."""
    if not (fits("advisory_id", a["id"]) and fits("purl", a["purl"])):
        return None
    reason = (a.get("analysis") or {}).get("justification")
    return present(id=a["id"], aliases=[x for x in a.get("aliases") or [] if fits("advisory_id", x)] or None, purl=a["purl"],
                   severity=a["severity"], score=number(a.get("score")),
                   published=time(a["published"]) if a.get("published") else None, unscored=a.get("unscored"),
                   development=True if a.get("development") else None, analysis={"justification": reason} if reason else None)


def advisories(read: dict | None) -> dict | None:
    if read is None:
        return None

    def release(e: dict) -> dict:
        if "error" in e:
            return {**head(e), "sbom": "unreadable"}
        tools = e.get("development")
        apart = tools and {"components": tools["components"], "counts": numbers(tools["counts"], *SEVERITY_COUNTS)}
        outside = [{"id": o["id"], "purl": o["purl"], "range": label(o["range"])} for o in e.get("outside_stated_range") or []
                   if fits("advisory_id", o["id"]) and fits("purl", o["purl"]) and label(o["range"])]
        return {**head(e), "sbom": "read", "components": e["components"], "not_checked": e["not_checked"],
                "ignored_analyses": e["ignored_analyses"], "counts": numbers(e["counts"], *SEVERITY_COUNTS),
                **({"development": apart} if "development" in e else {}),  # null: the SBOM marks no tools (ADR-0049)
                "found": [made for a in e["advisories"] if (made := advisory(a))],
                **present(outside_stated_range=outside or None)}

    return {"source": "osv", "releases": [release(e) for e in read["releases"]]}


def is_local(version: object) -> bool:
    """A version that names a place on the machine, so a source path: the dependency is left out with it."""
    return isinstance(version, str) and re.match(r"[./]|(file|link|workspace|portal):", version) is not None


def dependencies(read: dict | None) -> list[dict] | None:
    if read is None:
        return None

    def dependency(d: dict) -> dict:
        ecosystem = d["ecosystem"] if re.fullmatch(r"[a-z0-9.+-]{1,32}", d["ecosystem"]) else "unknown"
        return present(name=d["name"], version=fits("package_version", d.get("version")), ecosystem=ecosystem, scope=d["scope"],
                       footprint=d["footprint"])

    def several(purls: list[str]) -> list[dict]:
        rows = [(f"{ecosystem}/{name}", [v for v in dict.fromkeys(map(unquote, versions)) if fits("package_version", v)])
                for (name, ecosystem), versions in several_versions(purls).items() if fits("package_name", name)]
        return [{"name": name, "versions": versions} for name, versions in rows if len(versions) > 1 and matches(SEVERAL, name)]

    return [present(**head(r), totals=numbers(r["totals"], "direct", "transitive", "all"),
                    direct=[dependency(d) for d in r["direct"] if fits("package_name", d["name"]) and not is_local(d.get("version"))]
                    if r.get("graph") else None,
                    several_versions=several(r.get("components", [])) or None) for r in read["releases"]]


def public_jobs(jobs: list[dict]) -> list[dict]:
    """The jobs as they may leave the repository: a Dependabot entry's name holds its directories, so it becomes its
    ecosystem, numbered when there are several, and a schedule keeps only what is surely one."""
    seen: Counter[str] = Counter()
    made = []
    for job in jobs:
        kind, name = kind_of(job), job["workflow"]
        if kind == "dependabot":
            words = name.split()
            ecosystem = words[1] if len(words) > 1 and re.fullmatch(r"[a-z0-9-]+", words[1]) else ""
            name = f"dependabot {ecosystem}".rstrip()
            seen[name] += 1
            name += f" {seen[name]}" if seen[name] > 1 else ""
        words = {"watched": EVENTS, "dependabot": INTERVALS}.get(kind, frozenset())
        schedule = [s for s in job["schedule"] if s in words
                    or kind != "watched" and " " in s and len(s) <= SCHEDULE["maxLength"] and re.fullmatch(SCHEDULE["pattern"], s)]
        made.append({**job, "workflow": name, "schedule": schedule})
    return made


def scheduled(read: dict | None, repo: str) -> list[dict] | None:
    if read is None:
        return None

    def run(found: dict | None, conclusion: bool) -> dict | None:
        return found and {"at": time(found["at"]), **({"conclusion": found["conclusion"]} if conclusion else {}), "url": found["url"]}

    return [present(name=line(j["workflow"], 100), kind=kind_of(j), state=j["state"], schedule=j["schedule"],
                    last_run=run(j["last_run"], True), last_success=run(j["last_success"], False))
            for j in public_jobs(read["repos"][repo]["jobs"])]


def production(read: dict | None) -> list[dict] | None:
    """A page is a path on the site; what follows a `?` or a `#` is no part of it."""
    if read is None:
        return None
    result = []
    for day, run in days(read["runs"]).items():
        failed = [re.split(r"[?#]", p["path"])[0] for p in run["pages"] if p["outcome"] != "up"]
        result.append({"day": day, "passed": run["outcome"] == "ok", "pages": len(run["pages"]),
                       "failed_pages": [p for p in failed if len(p) <= 200 and re.fullmatch(r"/\S*", p) and not HIDDEN.search(p)]})
    return result


def counts(entry: dict, docs: list[dict]) -> dict | None:
    if "metrics" not in entry:
        return None
    modules = entry.get("modules", [])
    lines = {}
    for d in docs:
        paths = [p["name"] for p in d.get("packages") or []]
        if "artifact" in d and paths and all(any(inside(m["path"], p) for m in modules) for p in paths):
            lines[d["artifact"]] = lines_in(modules, paths)
    registry = {**numbers(entry["metrics"], *OF_THE_REGISTRY), "check_errors": len(entry["check_errors"])} if entry["registry"] else {}
    return {**registry, **numbers(entry["metrics"], *OF_THE_FILES), **present(loc_per_artifact=lines or None)} or None


def links_of(edges: list[dict] | None) -> list[dict] | None:
    if edges is None:
        return None
    pairs = dict.fromkeys((e["target"], e["kind"]) for e in edges if fits("repository_name", e["target"]))
    return [{"target": target, "kind": kind} for target, kind in pairs]


def flag(f: Flag) -> dict | None:
    text = line(f.plain(names=without_paths), DEFS["text"]["maxLength"])
    return text and present(level=f.level, area=f.area, artifact=f.artifact, text=text, url=fits("run_url", f.url))


# --- the document ------------------------------------------------------------------------------------------------------


def document(repo: str, history: Path, entry: dict, links: list[dict] | None, flags: list[Flag], not_read: list[dict],
             run: dict, now: datetime, *, window_days: int, fix_days: int) -> dict:
    """`entry`: the repository's entry of the index, or its branch, commit and private alone when the index was not read.
    `links`: its edges, None when they were not read. A part that cannot be made of what is stored goes to not_read."""
    base = history / repo
    unread = {n["part"] for n in not_read}
    parts: dict[str, Callable[[], object]] = {
        "measurements": lambda: measurements(history),
        "releases": lambda: releases(stored(base / "releases.json"), stored(base / "advisories.json")),
        "delivery": lambda: deliveries(stored(base / "deliveries.json"), now, window_days, fix_days),
        "advisories": lambda: advisories(stored(base / "advisories.json")),
        "dependencies": lambda: dependencies(stored(base / "components.json")),
        "jobs": lambda: scheduled(stored(history / "schedules.json"), repo),
        "production": lambda: production(stored(base / "probe.json")),
        "counts": lambda: counts(entry, read_measurements(history)[1]),
        "links": lambda: links_of(links),
    }
    made, failed = {}, []
    for part, make in parts.items():
        try:
            value = make()
            made[part] = None if value == [] and part in unread else value  # an empty list says it was read
        except Exception as error:  # noqa: BLE001 (one part must not cost the others)
            failed.append({"part": part, "why": why(error)})
    return {
        "format": 1,
        "made_at": time(now),
        "repository": {"name": repo, "id": run["repository_id"], "private": entry["private"], "default_branch": entry["branch"],
                       "commit": entry["commit"]},
        "run": present(id=run["id"], attempt=run["attempt"], url=run.get("url"), program=run["program"]),
        **present(**made),
        "flags": [made_flag for f in flags if (made_flag := flag(f))],
        "not_read": [{"part": n["part"], "why": n["why"]} for n in not_read] + failed,
    }
