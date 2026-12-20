"""The Non-conformances section of REPORT.md (#90): the accepted non-conformances of System Control Policy §7, which
step 5 of the weekly review reads, from index.json. Split like the other sections (#186).
"""

from __future__ import annotations

from report_text import NM, num

#: column title, the count in the repository's index metrics
COLUMNS = (("`untested` statements", "statements_untested"),
           ("Ratchet baselines", "baseline_entries"),
           ("Known test failures", "known_test_failures"))


def count_text(entry: dict, name: str) -> str:
    """One count with where it last moved: ▲ a rise, ▼ a fall, from the earlier value and the date; _not measured_
    when the index has no value, never 0 (principle 2)."""
    value = entry.get("metrics", {}).get(name)
    if value is None:
        return NM
    text = num(value)
    if name == "baseline_entries" and "baseline_files" in entry.get("metrics", {}):
        text += f" <sub>in {num(entry['metrics']['baseline_files'])} files</sub>"
    moved = entry.get("changes", {}).get(name)
    if moved:
        arrow = "▲" if value > moved["from"] else "▼"
        text += f" <sub>{arrow} {value - moved['from']:+,} since {moved['on']}</sub>"
    return text


def nonconformance_section(index: dict | None) -> list[str]:
    """The table of counts per repository, and the infrastructure list's size, which is control-tower's."""
    repos = (index or {}).get("repos", {})
    if not repos:
        return ["## Non-conformances", "", "No index yet.", ""]
    out = ["## Non-conformances", "",
           "| Repository | " + " | ".join(title for title, _ in COLUMNS) + " |",
           "|---|" + "---|" * len(COLUMNS)]
    for repo, entry in repos.items():
        out.append(f"| {repo.split('/')[1]} | " + " | ".join(count_text(entry, name) for _, name in COLUMNS) + " |")
    out.append("")
    for repo, entry in repos.items():
        if "infrastructure_not_in_code" in entry.get("metrics", {}):
            out += [f"Infrastructure not yet in code ({repo.split('/')[1]}): "
                    f"{count_text(entry, 'infrastructure_not_in_code')} entries. The list only shrinks.", ""]
    out += ["<sub>Accepted non-conformances (System Control Policy §7), read from each repository's files at the head "
            "of its default branch. A count that went up since its last move needs a recorded reason, or it is a fault "
            "(weekly review, step 5); ▲ and ▼ show the last move and stay until the next. Ratchet baselines are the "
            "entries of the repository's `*_baseline.txt` files; known test failures are the lines of "
            "`docs/known-test-failures.tsv`. A repository without that file is _not measured_ for the count, never 0. "
            "Recorded \"not affected\" analyses are counted under Advisories.</sub>", ""]
    return out
