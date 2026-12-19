"""The cells and figures every section of REPORT.md writes the same way: escaping, numbers, ages, and the text of a
measured value (tests, coverage, gates, Lighthouse). Split from report.py (#186).
"""

from __future__ import annotations

from datetime import datetime, timedelta


NM = "_not measured_"


SEVERITIES = ("critical", "high", "medium", "low", "unscored")


def cell(value: object) -> str:
    """A value from a file, safe inside a Markdown table cell."""
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def osv_cell(value: object) -> str:
    """A value from OSV, safe in a table cell, as link text and inside <sub>."""
    return cell(value).replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;").replace(">", "&gt;")


def num(n: int) -> str:
    return f"{n:,}"


def label(data: dict) -> str:
    name = data["repo"].split("/")[1]
    return f"{name} · {data['artifact']}" if "artifact" in data else name


def tests_text(quality: dict) -> str:
    t = quality.get("tests")
    if t is None:
        return NM
    mark = "✅" if t["failed"] == 0 else "❌"
    skipped = f", {num(t['skipped'])} skipped" if t.get("skipped") else ""
    return f"{mark} {num(t['passed'])} passed, {num(t['failed'])} failed{skipped}"


def coverage_text(quality: dict) -> str:
    return NM if "coverage_pct" not in quality else f"{quality['coverage_pct']:.1f} %"


def count_text(quality: dict, key: str) -> str:
    return NM if key not in quality else num(quality[key])


def gates_text(gates: list | None) -> str:
    if not gates:
        return NM
    passed = sum(g["passed"] for g in gates)
    return f"{'✅' if passed == len(gates) else '❌'} {passed} of {len(gates)} passed"


def lighthouse_short(performance: dict) -> str:
    lh = performance.get("lighthouse", {})
    return NM if "performance" not in lh else f"{lh['performance']:.2f}"


def lighthouse_long(performance: dict) -> str:
    lh = performance.get("lighthouse")
    if lh is None:
        return NM
    return " · ".join(f"{k.replace('_', ' ')} {v:.2f}" for k, v in lh.items())


def extra_text(extra: dict) -> str:
    return ", ".join(f"{cell(k)} {cell(v)}" for k, v in extra.items())


def days_text(days: int) -> str:
    return f"{days} day" if days == 1 else f"{days} days"


def frozen_text(checked_at: datetime, now: datetime) -> str:
    """A status the collector has not refreshed in over a day is frozen, and its age and counts look current."""
    return f" <sub>checked {days_text((now - checked_at).days)} ago</sub>" if now - checked_at > timedelta(days=1) else ""
