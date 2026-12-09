#!/usr/bin/env python3
"""Check that the Effect collector (collector-effect/) writes what scripts/collect.py writes.

    python3 collector-effect/parity/parity.py record FIXTURES [--history H] [--sources S] [--osv-from H]
    python3 collector-effect/parity/parity.py compare FIXTURES --history H [--sources S]
    python3 collector-effect/parity/parity.py live --history H [--sources S]

record   runs scripts/collect.py against GitHub and OSV and saves every answer in FIXTURES (index.json plus one file
         per answer). Where api.osv.dev cannot be reached, --osv-from H answers OSV's querybatch from the ids in H's
         advisories.json files and reads each advisory from OSV's public bucket, which serves the same records.
compare  runs both collectors on two copies of H, answering from FIXTURES, with the same clock, and diffs every file
         they wrote, their summaries and exit codes. No network.
live     the same against the real services; the two runs are seconds apart, so a release published in between
         shows as a difference.

Exits 1 when the outputs differ. Standard library only, as scripts/collect.py. Revived from the Rust port's harness
(control-tower#38), with the Effect collector as the one candidate.
"""

from __future__ import annotations

import argparse
import difflib
import filecmp
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import tomllib
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPLAY = ROOT / "collector-effect" / "parity" / "replay.ts"
EFFECT = ROOT / "collector-effect" / "src" / "bin.ts"
RUN_FILE = "run.json"  # timings: never equal, so only its shape is compared (run_shape)


def load_collect():
    spec = importlib.util.spec_from_file_location("collect", ROOT / "scripts" / "collect.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["collect"] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


collect = load_collect()


# --- fixtures -----------------------------------------------------------------------------------------------------


class Recorder:
    """Wraps collect.py's `api` and `osv` (the real ones, or a test's fakes) and keeps each answer in a directory."""

    def __init__(self, out: Path, gh, osv):
        self.out, self.gh, self.inner_osv = out, gh, osv
        self.index = {"github": {}, "osv": {"ids": {}, "vulns": {}}}
        self.count, self.lock = {"github": 0, "osv": 0}, threading.Lock()
        (out / "github").mkdir(parents=True, exist_ok=True)
        (out / "osv").mkdir(parents=True, exist_ok=True)

    def save(self, kind: str, content: bytes) -> str:
        with self.lock:  # collect.py calls from several threads
            name = f"{kind}/{self.count[kind]:05d}"
            self.count[kind] += 1
        (self.out / name).write_bytes(content)
        return name

    def api(self, *args: str) -> bytes:
        endpoint = args[-1]
        try:
            content = self.gh(*args)
        except subprocess.CalledProcessError as error:
            status = 404 if collect.is_not_found(error) else 500
            saved = {"status": status, "file": self.save("github", str(error).encode())}
            with self.lock:
                self.index["github"][endpoint] = saved
            raise
        saved = {"status": 200, "file": self.save("github", content)}
        with self.lock:
            self.index["github"][endpoint] = saved
        return content

    def osv(self, path: str, body: dict | None = None) -> dict:
        answer = self.inner_osv(path, body)
        if body is not None:
            with self.lock:
                for query, result in zip(body["queries"], answer.get("results", [])):
                    ids = self.index["osv"]["ids"].setdefault(query["package"]["purl"], [])
                    ids += [v["id"] for v in result.get("vulns") or []]
        else:
            vuln_id = urllib.parse.unquote(path.rsplit("/", 1)[1])
            saved = self.save("osv", json.dumps(answer).encode())
            with self.lock:
                self.index["osv"]["vulns"][vuln_id] = saved
        return answer

    def finish(self) -> None:
        (self.out / "index.json").write_text(json.dumps(self.index, indent=2) + "\n", encoding="utf-8")


class KnownOsv:
    """OSV where api.osv.dev cannot be reached: querybatch answers the ids an earlier run stored in advisories.json,
    and each advisory comes from OSV's public bucket, which serves the same records as the API."""

    ECOSYSTEMS = {"npm": "npm", "pypi": "PyPI", "cargo": "crates.io", "golang": "Go", "maven": "Maven", "nuget": "NuGet"}

    def __init__(self, history: Path):
        self.known = osv_ids(history)

    def __call__(self, path: str, body: dict | None = None) -> dict:
        if body is not None:
            return {"results": [{"vulns": [{"id": i} for i in self.known[q["package"]["purl"]]]} if self.known.get(q["package"]["purl"]) else {}
                                for q in body["queries"]]}
        vuln_id = urllib.parse.unquote(path.rsplit("/", 1)[1])
        purl = next(p for p, ids in self.known.items() if vuln_id in ids)
        return bucket_record(vuln_id, self.ECOSYSTEMS[purl[4:].split("/")[0]])


def osv_ids(history: Path) -> dict[str, list[str]]:
    """purl -> the advisory ids an earlier run stored for it, counted or outside GitHub's stated range."""
    found: dict[str, list[str]] = {}
    for path in sorted(history.glob("*/*/advisories.json")):
        for release in json.loads(path.read_text(encoding="utf-8"))["releases"]:
            for a in release.get("advisories", []) + release.get("outside_stated_range", []):
                ids = found.setdefault(a["purl"], [])
                if a["id"] not in ids:
                    ids.append(a["id"])
    return found


def bucket_record(vuln_id: str, ecosystem: str) -> dict:
    url = f"https://osv-vulnerabilities.storage.googleapis.com/{ecosystem}/{vuln_id}.json"
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


class Replay:
    """collect.py's `api` and `osv`, answered from FIXTURES (replay.ts answers the Effect collector the same way)."""

    def __init__(self, fixtures: Path):
        self.dir = fixtures
        self.index = json.loads((fixtures / "index.json").read_text(encoding="utf-8"))

    def api(self, *args: str) -> bytes:
        endpoint = args[-1]
        recorded = self.index["github"].get(endpoint)
        if recorded is None:
            raise collect.GhError(1, ["gh", "api", endpoint], b"", b"no recorded response")
        content = (self.dir / recorded["file"]).read_bytes()
        if recorded["status"] != 200:
            raise collect.GhError(1, ["gh", "api", endpoint], b"", f"{content.decode()} (HTTP {recorded['status']})".encode())
        return content

    def osv(self, path: str, body: dict | None = None) -> dict:
        if body is not None:
            ids = self.index["osv"]["ids"]
            return {"results": [{"vulns": [{"id": i} for i in ids[q["package"]["purl"]]]} if ids.get(q["package"]["purl"]) else {}
                                for q in body["queries"]]}
        vuln_id = urllib.parse.unquote(path.rsplit("/", 1)[1])
        return json.loads((self.dir / self.index["osv"]["vulns"][vuln_id]).read_text(encoding="utf-8"))


# --- running both ---------------------------------------------------------------------------------------------------


def sources_of(path: Path) -> list[dict]:
    return tomllib.loads(path.read_text(encoding="utf-8"))["source"]


def run_python(sources: list[dict], history: Path, now: datetime, api, osv) -> tuple[str, float, int]:
    started = datetime.now()
    report = collect.collect(sources, history, api=api, now=now, osv=osv)
    return collect.summary(report), (datetime.now() - started).total_seconds(), 1 if report.failed else 0


def effect_root(sources: Path, workdir: Path) -> Path:
    """A root for the Effect collector: the chosen sources.toml (it reads ROOT/sources.toml)."""
    root = workdir / "root"
    root.mkdir(parents=True)
    shutil.copy(sources, root / "sources.toml")
    return root


def run_effect(root: Path, history: Path, now: datetime, fixtures: Path | None) -> tuple[str, float, int]:
    if fixtures:
        command = ["node", str(REPLAY), str(history), "--root", str(root), "--now", now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "--fixtures", str(fixtures)]
    else:  # live: bin.ts reads the repository's own sources.toml, and stamps with its own clock
        command = ["node", str(EFFECT), str(history)]
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_STEP_SUMMARY"}
    started = datetime.now()
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    if result.returncode not in (0, 1):
        sys.exit(f"the Effect collector failed ({result.returncode}): {result.stderr}")
    return result.stdout.removesuffix("\n"), (datetime.now() - started).total_seconds(), result.returncode


def run_shape(history: Path, sources: list[dict]) -> list[str]:
    """What is wrong with the run.json the Effect collector wrote: its keys, and one entry per repository, in order."""
    path = history / RUN_FILE
    if not path.exists():
        return [f"no {RUN_FILE}"]
    record = json.loads(path.read_text(encoding="utf-8"))
    repos = list(dict.fromkeys(s["repo"] for s in sources))
    found = []
    if not {"started", "finished", "seconds", "sources"} <= record.keys():
        found.append(f"{RUN_FILE} has the keys {sorted(record)}")
    if [(e.get("repo"), sorted(e)) for e in record.get("sources", [])] != [(r, ["metrics", "repo", "status"]) for r in repos]:
        found.append(f"{RUN_FILE} lists {record.get('sources')}, not each of {repos} with metrics and status")
    return found


def differences(a: Path, b: Path, ignore_checked_at: bool = False) -> list[str]:
    found = []

    def text(path: Path) -> list[str]:
        lines = path.read_text(encoding="utf-8").splitlines()
        return [l for l in lines if not (ignore_checked_at and l.strip().startswith('"checked_at"'))]

    def walk(cmp: filecmp.dircmp, prefix: str) -> None:
        found.extend(f"only in python: {prefix}{n}" for n in cmp.left_only)
        found.extend(f"only in effect: {prefix}{n}" for n in cmp.right_only)
        for file in cmp.common_files:
            left, right = Path(cmp.left, file), Path(cmp.right, file)
            if left.read_bytes() != right.read_bytes() and text(left) != text(right):
                diff = difflib.unified_diff(text(left), text(right), "python/" + prefix + file, "effect/" + prefix + file, lineterm="", n=1)
                found.append("\n".join(list(diff)[:40]))
        for sub_name, sub in cmp.subdirs.items():
            walk(sub, f"{prefix}{sub_name}/")

    walk(filecmp.dircmp(a, b, ignore=[".git", RUN_FILE]), "")
    return found


ERROR_SECTIONS = ("**Invalid, not stored**", "**Could not fetch**")


def normalized(summary: str) -> str:
    """The summary with each error cut after its kind (`repo: could not fetch`). Both collectors word their own
    errors alike, but an error from the network or the HTTP library (urllib against undici) is worded by it."""
    lines, in_errors = [], False
    for line in summary.splitlines():
        if line.startswith("**"):
            in_errors = line.startswith(ERROR_SECTIONS)
        if in_errors and line.startswith("- "):
            line = ": ".join(line.split(": ")[:2]) + ": …"
        elif in_errors and line:
            continue  # a message's own further lines
        lines.append(line)
    return "\n".join(lines)


def compare_runs(sources_path: Path, history: Path, fixtures: Path | None, api, osv, quiet: bool = False,
                 exact_summary: bool = True) -> int:
    """Runs collect.py, then the Effect collector, each on its own copy of `history` with the same clock (live: their
    own clocks, so `checked_at` is not compared), and compares what each wrote."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for side in ("python", "effect"):
            shutil.copytree(history, work / side, ignore=shutil.ignore_patterns(".git"))
        now = datetime.now(timezone.utc).replace(microsecond=0)
        sources = sources_of(sources_path)
        reference = run_python(sources, work / "python", now, api, osv)
        candidate = run_effect(effect_root(sources_path, work), work / "effect", now, fixtures)
        if not quiet:
            print(f"python {reference[1]:.2f} s, effect {candidate[1]:.2f} s (one run each; use hyperfine for a benchmark)")
        found = differences(work / "python", work / "effect", ignore_checked_at=fixtures is None)
        found += run_shape(work / "effect", sources)
        left, right = (reference[0], candidate[0]) if exact_summary else (normalized(reference[0]), normalized(candidate[0]))
        if left != right:
            found.append("\n".join(difflib.unified_diff(left.splitlines(), right.splitlines(), "python summary", "effect summary", lineterm="")))
        if reference[2] != candidate[2]:
            found.append(f"exit codes differ: python {reference[2]}, effect {candidate[2]}")
        if found:
            print(f"effect: {len(found)} difference(s) from collect.py:\n")
            print("\n\n".join(found) + "\n")
            return 1
        if not quiet:
            print("effect: identical to collect.py in every file, the summary and the exit code")
    return 0


def record(fixtures: Path, sources: list[dict], history: Path | None, gh, osv, now: datetime | None = None) -> Recorder:
    """Runs collect.py on a copy of `history` (or none), keeping every answer it got in `fixtures`."""
    recorder = Recorder(fixtures, gh, osv)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "history"
        if history:
            shutil.copytree(history, work, ignore=shutil.ignore_patterns(".git"))
        try:
            run_python(sources, work, now or datetime.now(timezone.utc), recorder.api, recorder.osv)
        finally:
            recorder.finish()
    return recorder


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("record", "compare", "live"):
        p = sub.add_parser(name)
        if name != "live":
            p.add_argument("fixtures", type=Path)
        p.add_argument("--history", type=Path, required=name != "record")
        p.add_argument("--sources", default=str(ROOT / "sources.toml"))
        p.add_argument("--osv-from", type=Path)
    args = parser.parse_args()
    if args.command == "record":
        osv = KnownOsv(args.osv_from) if args.osv_from else collect.osv_api
        recorder = record(args.fixtures, sources_of(Path(args.sources)), args.history, collect.GitHub(), osv)
        print(f"recorded {len(recorder.index['github'])} GitHub answers and {len(recorder.index['osv']['vulns'])} advisories in {args.fixtures}")
        return 0
    if args.command == "compare":
        replay = Replay(args.fixtures)
        return compare_runs(Path(args.sources), args.history, args.fixtures, replay.api, replay.osv)
    # Live: the errors of two HTTP clients are worded by them, so the summaries are compared up to each error's kind.
    return compare_runs(Path(args.sources), args.history, None, collect.GitHub(), collect.osv_api, exact_summary=False)


if __name__ == "__main__":
    sys.exit(main())
