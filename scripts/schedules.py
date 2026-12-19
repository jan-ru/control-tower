#!/usr/bin/env python3
"""The scheduled jobs of every repository in sources.toml, with their last run and state (docs/specs/collector.md).

    python3 scripts/schedules.py [HISTORY]

Writes HISTORY/schedules.json (default: history/): per repository, each GitHub Actions workflow whose file declares
`on.schedule[].cron`, its schedule in cron and in plain words, its latest completed scheduled run, its latest
successful one, and its state:

- `disabled`: GitHub does not run the workflow (turned off by hand, or for inactivity);
- `late`: no scheduled run for more than twice the longest gap its schedule allows (measured from when the workflow
  was added if it never ran);
- `failing`: its latest completed scheduled run failed, timed out or could not start;
- `ok`: otherwise.

Each entry of the repository's `.github/dependabot.yml` is a job too (#163): its schedule is the entry's, and its runs
are Dependabot's full update runs for that ecosystem and those directories, not the targeted ones that rebase or
recreate one pull request or open a security update. When not one of Dependabot's newest runs has a title that reads
as such a run for a configured ecosystem (#184), GitHub has changed the title, and every entry is `unrecognised`
rather than never run.

A workflow without a schedule is a job only when its source in sources.toml lists it under `watch` (#176): a list kept
here, as such a workflow declares no cadence; its latest run that failed, timed out or succeeded counts (skipped and
cancelled ones do not), on any branch, and it is never late. One that is not there is `missing`.

Otherwise what each repository declares is read, not a list kept here (ADR-0001). Jobs outside GitHub Actions are not
covered. A repository that cannot be read keeps its jobs from the run before, with the error, and the script exits 1
after writing; 0 otherwise. Reads with the collector's token (Actions: read, Contents: read). Standard library only.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.parse
from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import sources as sources_toml
from collect import GitHub, is_not_found
from timestamps import instant

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "schedules.json"
WORKFLOWS = ".github/workflows/"
FAILED = frozenset({"failure", "timed_out", "startup_failure"})
DAYS = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")

# `- cron: "..."`, quoted either way or not, with or without a trailing comment. `cron:` is a key only under
# `on.schedule` in a workflow, so no YAML parser is needed for it.
CRON_LINE = re.compile(r"""^\s*-?\s*cron:\s*(?:"([^"]*)"|'([^']*)'|([^#\s][^#]*?))\s*(?:#.*)?$""", re.MULTILINE)

# --- cron ------------------------------------------------------------------------------------------------------------

FIELDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))  # minute, hour, day of month, month, day of week (7 is Sunday)


def cron_lines(text: str) -> list[str]:
    """The cron lines of a workflow file, in their order."""
    return [next(g for g in m.groups() if g is not None).strip() for m in CRON_LINE.finditer(text)]


def _field(text: str, low: int, high: int) -> frozenset[int]:
    values: set[int] = set()
    for part in text.split(","):
        span, _, step_text = part.partition("/")
        step = int(step_text) if step_text else 1
        if span == "*":
            first, last = low, high
        elif "-" in span:
            first, last = (int(x) for x in span.split("-", 1))
        else:
            first = last = int(span)
            if step_text:
                last = high
        if not (low <= first <= last <= high) or step < 1:
            raise ValueError(f"{part!r} is outside {low}-{high}")
        values.update(range(first, last + 1, step))
    return frozenset(values)


def parse(line: str) -> tuple[list[frozenset[int]], bool, bool]:
    """The five fields' values, and whether day of month and day of week are `*`. ValueError on what is not read."""
    parts = line.split()
    if len(parts) != 5:
        raise ValueError(f"{line!r} does not have five fields")
    try:
        fields = [_field(p, low, high) for p, (low, high) in zip(parts, FIELDS)]
    except ValueError as error:  # also a name such as MON, which int() does not read
        raise ValueError(f"{line!r}: {error}") from None
    fields[4] = frozenset(d % 7 for d in fields[4])
    return fields, parts[2] == "*", parts[4] == "*"


def _fires_on(parsed: tuple[list[frozenset[int]], bool, bool], day: date) -> bool:
    (_, _, dom, months, dows), dom_any, dow_any = parsed
    if day.month not in months:
        return False
    on_dom, on_dow = day.day in dom, day.isoweekday() % 7 in dows
    if dom_any or dow_any:  # cron: when both are restricted, a day matching either fires
        return on_dom and on_dow
    return on_dom or on_dow


WINDOW_START, WINDOW_DAYS = date(2024, 1, 1), 5 * 366  # five years, two leap days among them


def longest_gap(lines: Sequence[str]) -> timedelta | None:
    """The longest time between two consecutive runs of a workflow with these cron lines; None when one is not read
    or they never fire."""
    try:
        parsed = [parse(line) for line in lines]
    except ValueError:
        return None
    previous: int | None = None  # minutes since the window's start of the last run seen
    longest = 0
    for offset in range(WINDOW_DAYS):
        day = WINDOW_START + timedelta(days=offset)
        minutes = sorted({h * 60 + m for p in parsed if _fires_on(p, day) for h in p[0][1] for m in p[0][0]})
        for minute in minutes:
            at = offset * 1440 + minute
            if previous is not None:
                longest = max(longest, at - previous)
            previous = at
    return timedelta(minutes=longest) if longest else None


def _names(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def cadence(line: str) -> str | None:
    """The cron line in plain words, for the schedules this system uses; None for one it has no short words for."""
    try:
        (minutes, hours, dom, _, dows), dom_any, dow_any = parse(line)
    except ValueError:
        return None
    if longest_gap([line]) is None:
        return None
    m, h, d, mon, w = line.split()
    if mon != "*":
        return None
    if h == "*" and d == "*" and w == "*":
        if m == "*":
            return "every minute"
        if re.fullmatch(r"\*/\d+", m):
            return f"every {m[2:]} minutes"
        if len(minutes) == 1:
            return f"hourly at :{min(minutes):02d}"
        return None
    if len(minutes) != 1 or h == "*" or "/" in h or "-" in h:
        return None
    at = _names([f"{hour:02d}:{min(minutes):02d}" for hour in sorted(hours)]) + " UTC"
    if dom_any and dow_any:
        return f"daily at {at}"
    if dom_any:
        days = [DAYS[x] for x in sorted(dows)]
        return f"weekly on {days[0]} at {at}" if len(days) == 1 else f"on {_names(days)} at {at}"
    if dow_any and len(dom) == 1:
        return f"monthly on day {min(dom)} at {at}"
    return None


# --- state -----------------------------------------------------------------------------------------------------------


def state(workflow_state: str, last_run: dict | None, created_at: str, gap: timedelta | None, now: datetime) -> str:
    """`disabled`, `late`, `failing` or `ok` (the module's docstring says when)."""
    if workflow_state != "active":
        return "disabled"
    since = instant(last_run["at"] if last_run else created_at)
    if gap is not None and now - since > 2 * gap:
        return "late"
    if last_run and last_run["conclusion"] in FAILED:
        return "failing"
    return "ok"


# --- Dependabot ------------------------------------------------------------------------------------------------------

DEPENDABOT_CONFIGS = (".github/dependabot.yml", ".github/dependabot.yaml")
DEPENDABOT_WORKFLOW = "dynamic/dependabot/dependabot-updates"
RUN_PAGES = 10  # of 100 runs: finance-tools has some 10 a day, the gap between two full runs is up to 17 days
SCHEDULE_KEYS = ("interval", "day", "time", "timezone", "cronjob")
# The name an ecosystem has in a run's title, where it differs from the configuration's beyond `-` for `_`
TITLE_ECOSYSTEM = {"npm": "npm_and_yarn"}
# A full run: `uv in /. - Update #1793529926`, `docker in /B2T/engine, /fintran - Update #1`. A targeted one says
# `for` and the dependencies: `npm_and_yarn in / for vite - Update #1798571521`.
RUN_TITLE = re.compile(r"^(\S+) in (.+?) - Update #\d+$")
RECENT = 5  # the newest runs that decide whether the titles are still recognised (#184)
NAMED = {  # interval -> (longest gap, words); daily is on weekdays only, so Friday to Monday is its longest gap
    "daily": (timedelta(days=3), "daily on weekdays"),
    "weekly": (timedelta(days=7), "weekly"),
    "monthly": (timedelta(days=31), "monthly"),
}


def _strip_comment(line: str) -> str:
    quote = None
    for i, char in enumerate(line):
        if quote:
            quote = None if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#" and (i == 0 or line[i - 1].isspace()):
            return line[:i].rstrip()
    return line.rstrip()


def _scalar(text: str) -> str:
    text = text.strip()
    return text[1:-1] if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'" else text


def dependabot_entries(text: str) -> list[dict]:
    """The `updates:` entries of a dependabot.yml: ecosystem, directories and schedule, read by indentation. Only the
    keys these need are read; the lists under `ignore:` and `groups:` are not directories."""
    entries: list[dict] = []
    in_updates, item_indent, entry, key = False, None, None, None
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line.strip():
            continue
        indent, body = len(line) - len(line.lstrip()), line.strip()
        if not in_updates:
            in_updates = indent == 0 and body.split(":")[0] == "updates"
            continue
        if body.startswith("- ") and indent == (indent if item_indent is None else item_indent):
            item_indent, entry, key = indent, {"directories": [], "schedule": {}}, None
            entries.append(entry)
            indent, body = indent + 2, body[2:].strip()
        elif indent == 0:
            break  # the next top-level key
        if entry is None:
            continue
        if indent == item_indent + 2:
            key, _, value = (part.strip() for part in body.partition(":"))
            if key == "package-ecosystem":
                entry["ecosystem"] = _scalar(value)
            elif key == "directory":
                entry["directories"].append(_scalar(value))
            elif key == "directories" and value.startswith("["):
                entry["directories"] += [_scalar(d) for d in value.strip("[]").split(",") if d.strip()]
        elif key == "directories" and body.startswith("- "):
            entry["directories"].append(_scalar(body[2:]))
        elif key == "schedule" and ":" in body:
            name, _, value = body.partition(":")
            if name.strip() in SCHEDULE_KEYS:
                entry["schedule"][name.strip()] = _scalar(value)
    return [{"ecosystem": e.get("ecosystem"), "directories": e["directories"], "schedule": e["schedule"]} for e in entries]


def dependabot_schedule(schedule: dict) -> tuple[list[str], timedelta | None, str | None]:
    """An entry's schedule as written, its longest gap and its cadence; an interval not known here has neither."""
    interval = schedule.get("interval", "")
    zone = schedule.get("timezone", "UTC")
    if interval == "cron":
        line = schedule.get("cronjob", "")
        words = cadence(line)
        return [line], longest_gap([line]), words and words.removesuffix(" UTC") + f" {zone}"
    if interval not in NAMED:
        return [interval] if interval else [], None, None
    gap, words = NAMED[interval]
    day = schedule.get("day", "").capitalize()
    if interval == "weekly" and day in DAYS:  # without one GitHub picks the day: .github's runs come on Sunday
        words += f" on {day}"
    if "time" in schedule:
        words += f" at {schedule['time']} {zone}"
    return [interval], gap, words


def _directory(text: str) -> str:
    text = "/" + text.strip().strip("/")
    return "/" if text in ("/", "/.") else text.removesuffix("/.")


def run_key(title: str) -> tuple[str, frozenset[str]] | None:
    """The ecosystem and directories a full Dependabot run names in its title; None for a targeted run or another."""
    match = RUN_TITLE.match(title)
    if not match or " for " in match[2]:
        return None
    return match[1], frozenset(_directory(d) for d in match[2].split(", "))


def _recognised(title: str, ecosystems: set[str]) -> bool:
    """A full or targeted run's title in the form RUN_TITLE reads, for one of the configuration's ecosystems."""
    match = RUN_TITLE.match(title)
    return bool(match) and match[1] in ecosystems


def _entry_key(entry: dict) -> tuple[str, frozenset[str]]:
    ecosystem = entry["ecosystem"]
    return TITLE_ECOSYSTEM.get(ecosystem, ecosystem.replace("-", "_")), frozenset(_directory(d) for d in entry["directories"])


def _run(found: dict | None, conclusion: bool = True) -> dict | None:
    if not found:
        return None
    return {"at": found["created_at"], **({"conclusion": found["conclusion"]} if conclusion else {}), "url": found["html_url"]}


def dependabot_jobs(api: Callable[..., bytes], repo: str, workflows: Sequence[dict], now: datetime) -> list[dict]:
    """A job per entry of the repository's dependabot.yml; none without one."""
    for config in DEPENDABOT_CONFIGS:
        try:
            text = api("-H", "Accept: application/vnd.github.raw+json", f"repos/{repo}/contents/{config}")
            break
        except subprocess.CalledProcessError as error:
            if not is_not_found(error):
                raise
    else:
        return []
    entries = [e for e in dependabot_entries(text.decode("utf-8", errors="replace")) if e["ecosystem"] and e["directories"]]
    workflow = next((w for w in workflows if w["path"] == DEPENDABOT_WORKFLOW), None)
    keys = {_entry_key(e) for e in entries}
    last: dict = dict.fromkeys(keys)
    success: dict = dict.fromkeys(keys)
    pages = RUN_PAGES if workflow and entries else 0  # no Dependabot workflow yet: no runs to read
    ecosystems = {key[0] for key in keys}
    newest: list[str] = []
    for page in range(1, pages + 1):
        runs = json.loads(api(f"repos/{repo}/actions/workflows/{workflow['id']}/runs?status=completed&per_page=100&page={page}"))
        listed = runs.get("workflow_runs") or []
        for found in listed:  # newest first
            title = found.get("display_title") or found.get("name") or ""
            if len(newest) < RECENT:
                newest.append(title)
            key = run_key(title)
            if key in last:
                last[key] = last[key] or found
                if found["conclusion"] == "success":
                    success[key] = success[key] or found
        if len(listed) < 100 or all(last.values()) and all(success.values()):
            break
    # Not one of the newest runs has a title in the form RUN_TITLE reads, for an ecosystem of the configuration: GitHub
    # changed it, and every entry would read as never run (and later as late) for a reason that is ours. Said instead
    # (#184). The newest decide, not any run read, as older runs keep the old form for months.
    unrecognised = bool(newest) and not any(_recognised(t, ecosystems) for t in newest)
    changed = None
    jobs = []
    for entry in entries:
        key = _entry_key(entry)
        if last[key] is None and changed is None:  # measured from when the configuration last changed
            commits = json.loads(api(f"repos/{repo}/commits?path={config}&per_page=1"))
            changed = commits[0]["commit"]["committer"]["date"] if commits else stamp(now)
        schedule, gap, words = dependabot_schedule(entry["schedule"])
        directories = [_directory(d) for d in entry["directories"]]
        name = f"dependabot {entry['ecosystem']} {directories[0]}" + (f" +{len(directories) - 1}" if len(directories) > 1 else "")
        last_run = _run(last[key])
        jobs.append({
            "workflow": name,
            "path": config,
            "schedule": schedule,
            "cadence": words,
            "interval_hours": round(gap.total_seconds() / 3600, 2) if gap else None,
            "last_run": last_run,
            "last_success": _run(success[key], conclusion=False),
            "state": "unrecognised" if unrecognised and workflow["state"] == "active"
                     else state(workflow["state"] if workflow else "active", last_run, changed or stamp(now), gap, now),
        })
    return jobs


# --- watched workflows -----------------------------------------------------------------------------------------------

WATCHED_CONCLUSIONS = ("failure", "timed_out", "success")  # a skipped or cancelled run says nothing about the workflow
ON_KEY = re.compile(r"""^(?:on|"on"|'on'|true):(.*)$""")  # top-level only; YAML 1.1 reads a bare `on` as true


def triggers(text: str) -> list[str]:
    """The events under a workflow's `on:`, in any of its three forms (a name, a list, a mapping); none without one."""
    lines = [_strip_comment(line) for line in text.splitlines()]
    for i, line in enumerate(lines):
        match = ON_KEY.match(line)
        if not match:
            continue
        if match[1].strip():
            return [_scalar(e) for e in match[1].strip().strip("[]").split(",") if e.strip()]
        events, indent = [], None
        for child in lines[i + 1:]:
            if not child.strip():
                continue
            depth = len(child) - len(child.lstrip())
            if depth == 0:
                break
            indent = depth if indent is None else indent
            if depth == indent:
                body = child.strip()
                events.append(_scalar(body[2:]) if body.startswith("- ") else body.split(":")[0].strip())
        return events
    return []


def watched_path(name: str) -> str:
    return name if name.startswith(WORKFLOWS) else WORKFLOWS + name


def watched_job(api: Callable[..., bytes], repo: str, path: str, workflow: dict | None, now: datetime) -> dict:
    """A declared workflow (#176) as a job: its latest run that failed, timed out or succeeded, on any branch and for
    any event; never late, as it has no interval. `missing` when GitHub does not list it or its file is gone."""
    job = {"workflow": Path(path).stem, "path": path, "schedule": [], "cadence": None, "interval_hours": None,
           "last_run": None, "last_success": None, "state": "missing", "watched": True}
    if workflow is None:
        return job
    try:
        text = api("-H", "Accept: application/vnd.github.raw+json", f"repos/{repo}/contents/{urllib.parse.quote(path)}")
    except subprocess.CalledProcessError as error:
        if is_not_found(error):
            return job
        raise
    latest = {}
    for conclusion in WATCHED_CONCLUSIONS:
        runs = json.loads(api(f"repos/{repo}/actions/workflows/{workflow['id']}/runs?status={conclusion}&per_page=1"))
        found = runs.get("workflow_runs") or []
        if found:
            latest[conclusion] = found[0]
    newest = max(latest.values(), key=lambda r: instant(r["created_at"]), default=None)
    last_run = _run(newest)
    return {**job, "schedule": triggers(text.decode("utf-8", errors="replace")), "last_run": last_run,
            "last_success": _run(latest.get("success"), conclusion=False),
            "state": state(workflow["state"], last_run, workflow["created_at"], None, now)}


# --- GitHub ----------------------------------------------------------------------------------------------------------


def _latest(api: Callable[..., bytes], repo: str, workflow_id: int, status: str) -> dict | None:
    runs = json.loads(api(f"repos/{repo}/actions/workflows/{workflow_id}/runs?event=schedule&status={status}&per_page=1"))
    found = runs.get("workflow_runs") or []
    return found[0] if found else None


def repo_jobs(api: Callable[..., bytes], repo: str, now: datetime, watch: Sequence[str] = ()) -> list[dict]:
    """The scheduled workflows of one repository, by path, then the workflows its source watches (those without a
    schedule), then its Dependabot entries. Raises what the API raises, except a file that is gone."""
    listing = json.loads(api(f"repos/{repo}/actions/workflows?per_page=100"))
    jobs = []
    for workflow in sorted(listing.get("workflows", []), key=lambda w: w["path"]):
        path = workflow["path"]
        if not path.startswith(WORKFLOWS):  # dynamic/...: Dependabot, CodeQL, Pages; no file to read
            continue
        try:
            text = api("-H", "Accept: application/vnd.github.raw+json", f"repos/{repo}/contents/{urllib.parse.quote(path)}")
        except subprocess.CalledProcessError as error:
            if is_not_found(error):  # deleted: GitHub keeps listing the workflow
                continue
            raise
        lines = cron_lines(text.decode("utf-8", errors="replace"))
        if not lines:
            continue
        completed = _latest(api, repo, workflow["id"], "completed")
        success = _latest(api, repo, workflow["id"], "success")
        last_run = completed and {"at": completed["created_at"], "conclusion": completed["conclusion"], "url": completed["html_url"]}
        gap = longest_gap(lines)
        words = [cadence(line) for line in lines]
        jobs.append({
            "workflow": Path(path).stem,
            "path": path,
            "schedule": lines,
            "cadence": "; ".join(w for w in words if w) if all(words) else None,
            "interval_hours": round(gap.total_seconds() / 3600, 2) if gap else None,
            "last_run": last_run,
            "last_success": success and {"at": success["created_at"], "url": success["html_url"]},
            "state": state(workflow["state"], last_run, workflow["created_at"], gap, now),
        })
    by_path = {w["path"]: w for w in listing.get("workflows", [])}
    scheduled = {j["path"] for j in jobs}
    for path in dict.fromkeys(watched_path(name) for name in watch):
        if path not in scheduled:
            jobs.append(watched_job(api, repo, path, by_path.get(path), now))
    return jobs + dependabot_jobs(api, repo, listing.get("workflows", []), now)


def stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect(repos: Sequence[str], history: Path, api: Callable[..., bytes], now: datetime,
            watch: dict[str, Sequence[str]] | None = None) -> tuple[dict, list[str]]:
    """schedules.json's content, and an error per repository that could not be read (its jobs kept from before)."""
    path = history / OUTPUT
    try:
        before = json.loads(path.read_text(encoding="utf-8")).get("repos", {})
    except (OSError, ValueError, AttributeError):
        before = {}
    doc: dict = {"checked_at": stamp(now), "repos": {}}
    errors = []
    for repo in dict.fromkeys(repos):
        try:
            doc["repos"][repo] = {"checked_at": stamp(now), "jobs": repo_jobs(api, repo, now, (watch or {}).get(repo, ()))}
        except Exception as error:  # noqa: BLE001 (one unreadable repository must not lose the others)
            old = before.get(repo) or {}
            doc["repos"][repo] = {"checked_at": old.get("checked_at"), "jobs": old.get("jobs", []), "error": str(error)}
            errors.append(f"{repo}: could not read its scheduled workflows: {error}")
    return doc, errors


def main(argv: Sequence[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    history = Path(args[0]).resolve() if args else ROOT / "history"
    sources = sources_toml.load(ROOT)["source"]
    watch: dict[str, list[str]] = {}
    for source in sources:
        watch.setdefault(source["repo"], []).extend(source.get("watch", []))
    doc, errors = collect([s["repo"] for s in sources], history, GitHub(), datetime.now(timezone.utc), watch)
    history.mkdir(parents=True, exist_ok=True)
    (history / OUTPUT).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    jobs = [j for r in doc["repos"].values() for j in r["jobs"]]
    states = ", ".join(f"{sum(j['state'] == s for j in jobs)} {s}" for s in ("ok", "late", "failing", "disabled", "missing", "unrecognised"))
    print(f"Wrote {history / OUTPUT}: {len(jobs)} scheduled jobs ({states})")
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
