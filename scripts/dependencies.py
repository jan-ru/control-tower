#!/usr/bin/env python3
"""Find how the repositories depend on each other (docs/adr/0015-dependency-graph.md).

    python3 scripts/dependencies.py [HISTORY]  # reads sources.toml and dependencies.toml, writes HISTORY/dependencies.json

The repositories read are those in sources.toml, those under `repos` in dependencies.toml and the `collector` itself.
Each is read at the head of its default branch, through gh (GH_TOKEN), and an edge is kept only when it points at
another of the maintainer's repositories: one whose owner owns a repository read here. Edges come from three places:

- **found** in a repository's files: a workflow or action step that `uses:` another repository's workflow or action
  (`.github/workflows/*`, `action.yml` anywhere), a package.json dependency on a GitHub repository, a pyproject.toml
  or requirements*.txt dependency on one (`git+https://github.com/...`, uv's `git = ...` sources), and a .gitmodules
  submodule;
- **collected**: the collector reads each source in sources.toml, `metrics.json` always and `sbom.cdx.json` when the
  source's advisories.json is in HISTORY (ADR-0008);
- **declared** in dependencies.toml (`[[edge]]`): what no file states, such as a repository whose content was drawn
  from another. A declared edge that is also found is listed in `redundant`, so it can be removed there.

Where each repository deploys is declared in dependencies.toml too (`[[deploy]]`, docs/adr/0039-deploy-targets.md), with
the workflow that deploys it. A deploy whose workflow is no longer among the repository's workflows is marked
`found: false`, so the report says to fix or drop it; `null` when the repository was never read.

Every edge points from the repository that depends to the one it depends on. A repository that cannot be read keeps the
edges found in it by the last run that could, with that run's date, and the run exits 1 after writing everything else.

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
import urllib.parse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Iterator

import sources as sources_toml
from github import gh

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "dependencies.json"

# owner/repo in a GitHub URL (https, ssh or npm's github: prefix), with an optional .git suffix.
GITHUB_URL = re.compile(r"(?:github\.com[/:]|^github:)([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?(?=[/#@?\s]|$)")
NPM_SHORTHAND = re.compile(r"^([A-Za-z0-9-]+)/([A-Za-z0-9._-]+)(?:#.*)?$")  # npm reads `owner/repo` as a GitHub repo
USES = re.compile(r"^\s*(?:-\s*)?uses:\s*[\"']?([^\s\"'#]+)", re.MULTILINE)
NPM_SECTIONS = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")


@dataclass(frozen=True)
class Deploy:
    repo: str  # the repository that deploys
    target: str  # where it runs: a platform or host, not a repository
    detail: str  # what is deployed
    workflow: str  # the workflow that deploys it, a path in repo
    url: str = ""  # the workflow on GitHub
    found: bool | None = None  # whether repo has that workflow; None when repo was never read


@dataclass(frozen=True)
class Edge:
    source: str  # the repository that depends
    target: str  # the repository it depends on
    kind: str  # workflow, action, npm, python, submodule, collects, declared
    detail: str = ""  # the file it was found in, what is collected, or the declared label
    url: str = ""  # where to see it


# --- parsing: pure, one function per kind of file ---------------------------------------------------------------


def github_repo(text: str) -> str | None:
    """owner/repo of the first GitHub repository URL in text, else None."""
    match = GITHUB_URL.search(text.strip())
    return f"{match[1]}/{match[2]}" if match else None


def from_uses(text: str) -> Iterator[tuple[str, str]]:
    """(owner/repo, kind) per `uses:` of another repository: a reusable workflow or an action."""
    for ref in USES.findall(text):
        if ref.startswith(("./", "docker://")) or "@" not in ref:
            continue
        parts = ref.split("@", 1)[0].split("/")
        if len(parts) >= 2:
            kind = "workflow" if re.search(r"\.ya?ml$", parts[-1]) else "action"
            yield f"{parts[0]}/{parts[1]}", kind


def from_package_json(text: str) -> Iterator[str]:
    data = json.loads(text)
    for section in NPM_SECTIONS:
        for spec in (data.get(section) or {}).values():
            if not isinstance(spec, str):
                continue
            shorthand = NPM_SHORTHAND.match(spec)
            repo = github_repo(spec) or (f"{shorthand[1]}/{shorthand[2]}" if shorthand else None)
            if repo:
                yield repo


def strings(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def from_pyproject(text: str) -> Iterator[str]:
    data = tomllib.loads(text)
    project, tool = data.get("project", {}), data.get("tool", {})
    sections = [project.get("dependencies"), project.get("optional-dependencies"), data.get("dependency-groups"),
                tool.get("uv", {}).get("sources"), tool.get("poetry", {}).get("dependencies")]
    for value in strings(sections):
        if repo := github_repo(value):
            yield repo


def from_requirements(text: str) -> Iterator[str]:
    for line in text.splitlines():
        line = line.split(" #", 1)[0].strip()
        if line and not line.startswith("#") and (repo := github_repo(line)):
            yield repo


def from_gitmodules(text: str) -> Iterator[str]:
    for line in text.splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "url" and (repo := github_repo(value)):
            yield repo


def is_workflow(path: str) -> bool:
    p = PurePosixPath(path)
    return p.parent.as_posix() == ".github/workflows" and p.suffix in (".yml", ".yaml")


def parser_for(path: str) -> Callable[[str], Iterator[tuple[str, str]]] | None:
    """How to read a file at path for edges, as (owner/repo, kind) pairs; None for a file that states none."""
    p = PurePosixPath(path)
    if is_workflow(path) or p.name in ("action.yml", "action.yaml"):
        return from_uses
    kinded: dict[str, tuple[Callable[[str], Iterator[str]], str]] = {
        "package.json": (from_package_json, "npm"),
        "pyproject.toml": (from_pyproject, "python"),
        ".gitmodules": (from_gitmodules, "submodule"),
    }
    if p.name in kinded or (p.name.startswith("requirements") and p.suffix == ".txt"):
        parse, kind = kinded.get(p.name, (from_requirements, "python"))
        return lambda text: ((repo, kind) for repo in parse(text))
    return None


def found_edges(repo: str, files: dict[str, str], known: dict[str, str], owners: set[str], url: str = "",
                unparsed: list[str] | None = None) -> list[Edge]:
    """The edges a repository's files state, to the maintainer's other repositories, one per target, kind and file.

    known maps lower-cased names to the spelling in the config; owners are lower-cased. `unparsed` is given the path of each file
    that cannot be parsed; without it such a file goes by without a word."""
    edges: set[Edge] = set()
    for path, text in files.items():
        parse = parser_for(path)
        try:
            pairs = list(parse(text)) if parse else []
        except Exception as error:  # an unparsable manifest states nothing we can trust
            if unparsed is None and not isinstance(error, ValueError):
                raise
            pairs = []
            if unparsed is not None:
                unparsed.append(path)
        for target, kind in pairs:
            target = known.get(target.lower(), target)
            if target.split("/")[0].lower() in owners and target.lower() != repo.lower():
                edges.add(Edge(repo, target, kind, path, f"{url}/{urllib.parse.quote(path)}" if url else ""))
    return sorted(edges, key=lambda e: (e.target, e.kind, e.detail))


def collected_edges(collector: str, sources: list[str], with_sbom: set[str]) -> list[Edge]:
    return [Edge(collector, repo, "collects", "metrics.json, sbom.cdx.json" if repo in with_sbom else "metrics.json",
                 f"https://github.com/{collector}/blob/main/sources.toml") for repo in sources if repo != collector]


def declared_edges(config: dict) -> list[Edge]:
    return [Edge(e["from"], e["to"], "declared", e.get("label", ""), e.get("url", "")) for e in config.get("edge", [])]


def deploys(config: dict, repos_read: dict[str, dict]) -> list[Deploy]:
    """The declared deploy targets, each checked against the workflows last read from its repository."""
    result = []
    for d in config.get("deploy", []):
        read = repos_read.get(d["repo"], {})
        found = d["workflow"] in read["workflows"] if "workflows" in read else None
        url = f"https://github.com/{d['repo']}/blob/HEAD/{urllib.parse.quote(d['workflow'])}"
        result.append(Deploy(d["repo"], d["target"], d.get("what", ""), d["workflow"], url, found))
    return sorted(result, key=lambda d: (d.repo.lower(), d.target.lower(), d.detail))


def redundant(declared: list[Edge], found: list[Edge]) -> list[Edge]:
    """Declared edges that a file or the collector now states, which dependencies.toml can drop."""
    pairs = {(e.source.lower(), e.target.lower()) for e in found}
    return [e for e in declared if (e.source.lower(), e.target.lower()) in pairs]


# --- reading the repositories ------------------------------------------------------------------------------------


def read_files(api: Callable[..., bytes], repo: str) -> tuple[str, dict[str, str]]:
    """The default branch and the text of every file at its head that parser_for reads."""
    branch = json.loads(api(f"repos/{repo}"))["default_branch"]
    tree = json.loads(api(f"repos/{repo}/git/trees/{urllib.parse.quote(branch, safe='')}?recursive=1"))
    if tree.get("truncated"):
        raise ValueError(f"the tree of {repo} is too large to list in one call")
    paths = [t["path"] for t in tree.get("tree", []) if t.get("type") == "blob" and parser_for(t["path"])]
    return branch, {p: api("-H", "Accept: application/vnd.github.raw",
                           f"repos/{repo}/contents/{urllib.parse.quote(p)}?ref={urllib.parse.quote(branch, safe='')}")
                    .decode("utf-8", errors="replace") for p in paths}


def scan(repos: list[str], api: Callable[..., bytes], previous: dict, now: datetime,
         unparsed: list[str] | None = None) -> dict[str, dict]:
    """Per repository: when it was read, its edges and, for one that could not be read, the error. `unparsed`: found_edges."""
    known = {r.lower(): r for r in repos}
    owners = {r.split("/")[0].lower() for r in repos}
    result = {}
    for repo in repos:
        try:
            branch, files = read_files(api, repo)
        except Exception as error:  # one unreadable repository must not hold back the others
            old = previous.get(repo, {})
            result[repo] = {"checked_at": old.get("checked_at"), "edges": old.get("edges", []), "error": str(error)}
            if "workflows" in old:
                result[repo]["workflows"] = old["workflows"]
            continue
        url = f"https://github.com/{repo}/blob/{urllib.parse.quote(branch, safe='')}"
        result[repo] = {"checked_at": f"{now:%Y-%m-%dT%H:%M:%SZ}",
                        "edges": [asdict(e) for e in found_edges(repo, files, known, owners, url, unparsed)],
                        "workflows": sorted(p for p in files if is_workflow(p))}
    return result


def build(sources: list[str], config: dict, history: Path, api: Callable[..., bytes], now: datetime) -> dict:
    collector = config["collector"]
    repos = list(dict.fromkeys([*sources, *config.get("repos", []), collector]))
    path = history / OUTPUT
    previous = json.loads(path.read_text(encoding="utf-8")).get("repos", {}) if path.exists() else {}
    repos_read = scan(repos, api, previous, now)
    with_sbom = {r for r in sources if (history / r / "advisories.json").exists()}
    found = [Edge(**e) for r in repos_read.values() for e in r["edges"]]
    collected = collected_edges(collector, sources, with_sbom)
    declared = declared_edges(config)
    return {
        "generated_at": f"{now:%Y-%m-%dT%H:%M:%SZ}",
        "repos": repos_read,
        "collected": [asdict(e) for e in collected],
        "declared": [asdict(e) for e in declared],
        "redundant": [asdict(e) for e in redundant(declared, found + collected)],
        "deploys": [asdict(d) for d in deploys(config, repos_read)],
    }


def main() -> int:
    history = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "history"
    sources = sources_toml.repos(sources_toml.load(ROOT))
    config = tomllib.loads((ROOT / "dependencies.toml").read_text(encoding="utf-8"))
    data = build(sources, config, history, gh, datetime.now(timezone.utc))
    history.mkdir(parents=True, exist_ok=True)
    (history / OUTPUT).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    failed = {r: v["error"] for r, v in data["repos"].items() if "error" in v}
    edges = sum(len(v["edges"]) for v in data["repos"].values())
    print(f"Wrote {history / OUTPUT}: {edges} found, {len(data['collected'])} collected, {len(data['declared'])} declared, "
          f"{len(data['deploys'])} deploys")
    for repo, error in failed.items():
        print(f"{repo}: not read, kept the edges of {data['repos'][repo]['checked_at'] or 'no earlier run'}: {error}",
              file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
