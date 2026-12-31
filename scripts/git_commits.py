"""The commits of a release read from a checkout with every branch and tag, instead of one API request per commit
(scripts/releases.py asks either). Branches are the remote ones, as actions/checkout leaves them.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

# -z and --name-only: file names as they are. A merge counts once, with what differs from its first parent, as GitHub
# lists its files; a renamed file counts for its new path.
LOG = ("log", "-z", "--format=%x01%H %cI", "--name-only", "-M", "--diff-merges=first-parent")


class GitCommits:
    """releases.Commits over a checkout. A tag or branch is looked up in its full ref form, and after that only its
    SHA is passed on, so no name from outside can be read as an option."""

    def __init__(self, checkout: Path, branch: str):
        self.checkout, self.branch = checkout, branch
        self.shas: dict[str, str] = {}  # full ref -> the commit it names
        self.files: dict[str, list[str]] = {}  # commit -> the files it touches, as the logs read so far list them

    def git(self, *args: str) -> str:
        output = subprocess.run(["git", "-C", str(self.checkout), *args], check=True, capture_output=True).stdout
        return output.decode("utf-8", errors="surrogateescape")

    def resolve(self, ref: str) -> str:
        if ref not in self.shas:
            self.shas[ref] = self.git("rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        return self.shas[ref]

    def at(self, tag: str | None) -> str:
        return self.resolve(f"refs/remotes/origin/{self.branch}" if tag is None else f"refs/tags/{tag}")

    def log(self, base: str, head: str) -> list[tuple[str, str]]:
        """The (SHA, committer date) of each commit in `head` and not in `base`, oldest first as GitHub lists them."""
        found = []
        for block in self.git(*LOG, f"{base}..{head}", "--").split("\x01")[1:]:
            first, *names = block.split("\0")
            commit, date = first.split(" ")
            if names:
                names[0] = names[0].removeprefix("\n")
            self.files[commit] = [n for n in names if n]
            found.append((commit, date))
        return found[::-1]

    def unreleased(self, tag: str, *, listing: bool) -> tuple[int, list[str]]:
        shas = [commit for commit, _ in self.log(self.at(tag), self.at(None))]  # listing costs nothing here
        return len(shas), shas

    def released(self, base: str, head: str) -> tuple[int, list[tuple[str, str]]]:
        commits = self.log(self.at(base), self.at(head))
        return len(commits), commits

    def is_path(self, name: str, tag: str | None = None) -> bool:
        rev = self.at(tag)  # raises for a tag or branch that does not exist, which is not the same as a missing path
        try:
            self.git("cat-file", "-e", f"{rev}:{name}")
        except subprocess.CalledProcessError:
            return False
        return True

    def touches(self, commit: str, names: list[str]) -> bool:
        return any(f == n or f.startswith(n + "/") for f in self.files[commit] for n in names)
