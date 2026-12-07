#!/usr/bin/env python3
"""Check that the Rust collector (collector/) writes what scripts/collect.py writes, and time them.

    python3 collector/parity/parity.py record FIXTURES [--history H] [--sources S] [--osv-from H]
    python3 collector/parity/parity.py compare FIXTURES --history H [--rust BIN] [--sources S]
    python3 collector/parity/parity.py live --history H [--rust BIN] [--sources S]

record   runs scripts/collect.py against GitHub and OSV and saves every answer in FIXTURES (index.json plus one file
         per answer). Where api.osv.dev cannot be reached, --osv-from H answers OSV's querybatch from the ids in H's
         advisories.json files and reads each advisory from OSV's public bucket, which serves the same records.
compare  runs both collectors on two copies of H, answering from FIXTURES, with the same clock, and diffs every file
         they wrote and their summaries. No network.
live     the same against the real services; the two runs are seconds apart, so a release published in between
         shows as a difference.

Exits 1 when the outputs differ. Standard library only, as scripts/collect.py.
"""

from __future__ import annotations

import argparse
import difflib
import filecmp
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUST = ROOT / "collector" / "target" / "release" / "collector"


def load_collect():
    spec = importlib.util.spec_from_file_location("collect", ROOT / "scripts" / "collect.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["collect"] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


collect = load_collect()
sys.path.insert(0, str(ROOT / "scripts"))
import collect_fast  # noqa: E402  (imports `collect`, which load_collect registered)


# --- fixtures -----------------------------------------------------------------------------------------------------


class Recorder:
    """Wraps collect.py's `api` and `osv` (the real ones, or a test's fakes) and keeps each answer in a directory."""

    def __init__(self, out: Path, gh, osv):
        self.out, self.gh, self.inner_osv = out, gh, osv
        self.index = {"github": {}, "osv": {"ids": {}, "vulns": {}}}
        (out / "github").mkdir(parents=True, exist_ok=True)
        (out / "osv").mkdir(parents=True, exist_ok=True)

    def save(self, kind: str, content: bytes) -> str:
        name = f"{kind}/{len(list((self.out / kind).iterdir())):05d}"
        (self.out / name).write_bytes(content)
        return name

    def api(self, *args: str) -> bytes:
        endpoint = args[-1]
        try:
            content = self.gh(*args)
        except subprocess.CalledProcessError as error:
            status = 404 if collect.is_not_found(error) else 500
            self.index["github"][endpoint] = {"status": status, "file": self.save("github", str(error).encode())}
            raise
        self.index["github"][endpoint] = {"status": 200, "file": self.save("github", content)}
        return content

    def osv(self, path: str, body: dict | None = None) -> dict:
        answer = self.inner_osv(path, body)
        if body is not None:
            for query, result in zip(body["queries"], answer.get("results", [])):
                ids = self.index["osv"]["ids"].setdefault(query["package"]["purl"], [])
                ids += [v["id"] for v in result.get("vulns") or []]
        else:
            vuln_id = urllib.parse.unquote(path.rsplit("/", 1)[1])
            self.index["osv"]["vulns"][vuln_id] = self.save("osv", json.dumps(answer).encode())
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
    """collect.py's `api` and `osv`, answered from FIXTURES."""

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


def run_fast(sources: list[dict], history: Path, now: datetime, api, osv) -> tuple[str, float, int]:
    started = datetime.now()
    report = collect_fast.collect(sources, history, api, osv, now)
    return collect.summary(report), (datetime.now() - started).total_seconds(), 1 if report.failed else 0


def run_python(sources: list[dict], history: Path, now: datetime, api, osv) -> tuple[str, float, int]:
    fetchers = {"artifact": lambda s: collect.fetch_artifact(s, api), "release": lambda s: collect.fetch_releases(s, api)}
    started = datetime.now()
    report = collect.collect(sources, history, fetchers=fetchers, api=api, now=now, osv=osv)
    return collect.summary(report), (datetime.now() - started).total_seconds(), 1 if report.failed else 0


def rust_root(sources: Path, workdir: Path) -> Path:
    """A root for the Rust binary: the chosen sources.toml beside the repository's schema."""
    root = workdir / "root"
    (root / "schema").mkdir(parents=True)
    shutil.copy(sources, root / "sources.toml")
    shutil.copy(ROOT / "schema" / "metrics.v1.schema.json", root / "schema")
    return root


def run_rust(binary: Path, root: Path, history: Path, now: datetime, fixtures: Path | None) -> tuple[str, float, int]:
    command = [str(binary), str(history), "--root", str(root), "--now", now.strftime("%Y-%m-%dT%H:%M:%SZ")]
    if fixtures:
        command += ["--fixtures", str(fixtures)]
    started = datetime.now()
    result = subprocess.run(command, capture_output=True, text=True, env={k: v for k, v in __import__("os").environ.items() if k != "GITHUB_STEP_SUMMARY"})
    if result.returncode == 2:
        sys.exit(f"the Rust collector failed: {result.stderr}")
    return result.stdout.removesuffix("\n"), (datetime.now() - started).total_seconds(), result.returncode


RUN_FILE = "run.json"  # timings: never equal, so only its shape is compared (run_shape)


def run_shape(history: Path, sources: list[dict]) -> list[str]:
    """What is wrong with the run.json a collector's main wrote: its keys, and one entry per repository, in order."""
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


def differences(a: Path, b: Path, name: str) -> list[str]:
    found = []
    def walk(cmp: filecmp.dircmp, prefix: str) -> None:
        found.extend(f"only in python: {prefix}{n}" for n in cmp.left_only)
        found.extend(f"only in {name}: {prefix}{n}" for n in cmp.right_only)
        for file in cmp.common_files:
            left, right = Path(cmp.left, file), Path(cmp.right, file)
            if left.read_bytes() != right.read_bytes():
                diff = difflib.unified_diff(left.read_text().splitlines(), right.read_text().splitlines(), "python/" + prefix + file, f"{name}/" + prefix + file, lineterm="", n=1)
                found.append("\n".join(list(diff)[:40]))
        for sub_name, sub in cmp.subdirs.items():
            walk(sub, f"{prefix}{sub_name}/")
    walk(filecmp.dircmp(a, b, ignore=[".git", RUN_FILE]), "")
    return found


ERROR_SECTIONS = ("**Invalid, not stored**", "**Could not fetch**")


def normalized(summary: str) -> str:
    """The summary with each error cut after its kind (`repo: could not fetch`): the messages come from different
    libraries (gh and urllib against ureq, check-jsonschema against the jsonschema crate) and are not compared."""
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


def compare_runs(sources_path: Path, history: Path, rust: Path, fixtures: Path | None, api, osv, quiet: bool = False,
                 fast_api=None) -> int:
    """Runs collect.py, then the Rust port and collect_fast.py, each on its own copy of `history` with the same clock,
    and compares what each candidate wrote with what collect.py wrote."""
    failed = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for side in ("python", "rust", "fast"):
            shutil.copytree(history, work / side, ignore=shutil.ignore_patterns(".git"))
        now = datetime.now(timezone.utc).replace(microsecond=0)
        sources = sources_of(sources_path)
        reference = run_python(sources, work / "python", now, api, osv)
        candidates = {
            "rust": run_rust(rust, rust_root(sources_path, work), work / "rust", now, fixtures),
            "fast": run_fast(sources, work / "fast", now, fast_api or api, osv),
        }
        if not quiet:
            print(", ".join(f"{name} {seconds:.2f} s" for name, (_, seconds, _) in [("python", reference), *candidates.items()]),
                  "(one run each; use hyperfine for a benchmark)")
        for name, (text, _, code) in candidates.items():
            found = differences(work / "python", work / name, name)
            if name == "rust":  # its main writes run.json; collect.py's collect() leaves that to main()
                found += run_shape(work / name, sources)
            if normalized(reference[0]) != normalized(text):
                diff = difflib.unified_diff(normalized(reference[0]).splitlines(), normalized(text).splitlines(), "python summary", f"{name} summary", lineterm="")
                found.append("\n".join(diff))
            if reference[2] != code:
                found.append(f"exit codes differ: python {reference[2]}, {name} {code}")
            if found:
                failed = 1
                print(f"{name}: {len(found)} difference(s) from collect.py:\n")
                print("\n\n".join(found) + "\n")
            elif not quiet:
                print(f"{name}: identical to collect.py in every file, the summary (error wording aside) and the exit code")
    return failed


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
        p.add_argument("--rust", default=str(RUST))
        p.add_argument("--osv-from", type=Path)
    args = parser.parse_args()
    if args.command == "record":
        osv = KnownOsv(args.osv_from) if args.osv_from else collect.osv_api
        recorder = record(args.fixtures, sources_of(Path(args.sources)), args.history, collect.gh, osv)
        print(f"recorded {len(recorder.index['github'])} GitHub answers and {len(recorder.index['osv']['vulns'])} advisories in {args.fixtures}")
        return 0
    if args.command == "compare":
        replay = Replay(args.fixtures)
        return compare_runs(Path(args.sources), args.history, Path(args.rust), args.fixtures, replay.api, replay.osv)
    return compare_runs(Path(args.sources), args.history, Path(args.rust), None, collect.gh, collect.osv_api, fast_api=collect_fast.GitHub())


if __name__ == "__main__":
    sys.exit(main())
