"""Tests for scripts/git_commits.py, over a repository made in a temporary directory: made-up data only."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import releases
from git_commits import GitCommits
from test_collect import NOW, FakeGh, release
from timestamps import instant

REPO = "jan-ru/cap-tools"


def git(checkout: Path, *args: str, date: str | None = None) -> str:
    env = {**os.environ, **({"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else {})}
    return subprocess.run(["git", "-C", str(checkout), *args], check=True, capture_output=True, text=True, env=env).stdout.strip()


class Checkout(unittest.TestCase):
    """v1, then on a side branch and on main a commit each, their merge (v2), a rename inside the package and a moved
    package. The branches are remote ones, as in a workflow's checkout, and the local main stays at v1."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = self.tmp / "checkout"
        environment = mock.patch.dict(os.environ, {
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "A Tester", "GIT_AUTHOR_EMAIL": "tester@example.test",
            "GIT_COMMITTER_NAME": "A Tester", "GIT_COMMITTER_EMAIL": "tester@example.test"})
        environment.start()
        self.addCleanup(environment.stop)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)

        first = self.commit("2026-11-10T09:00:00+01:00", add={"edu/a.py": "a = 1\n", "old/o.py": "o = 1\n"})
        git(self.repo, "tag", "v1")
        git(self.repo, "switch", "-q", "-c", "side")
        self.side = self.commit("2026-11-11T09:00:00+01:00", add={"edu/side.py": "s = 1\n"})
        git(self.repo, "switch", "-q", "main")
        self.other = self.commit("2026-11-12T09:00:00+01:00", add={"fin/f.py": "f = 1\n"})
        git(self.repo, "merge", "-q", "--no-ff", "-m", "merge side", "side", date="2026-11-13T09:00:00+01:00")
        self.merge = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "tag", "-a", "-m", "annotated", "v2", date="2026-11-13T10:00:00+01:00")
        self.renamed = self.commit("2026-11-14T09:00:00+01:00", move={"edu/a.py": "edu/renamed.py"})
        self.moved = self.commit("2026-11-15T09:00:00+01:00", move={"old/o.py": "new/o.py"})
        git(self.repo, "update-ref", "refs/remotes/origin/main", self.moved)
        git(self.repo, "reset", "-q", "--hard", first)
        self.commits = GitCommits(self.repo, "main")

    def commit(self, date: str, *, add: dict[str, str] | None = None, move: dict[str, str] | None = None) -> str:
        for name, content in (add or {}).items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text(content, encoding="utf-8")
            git(self.repo, "add", name)
        for old, new in (move or {}).items():
            (self.repo / new).parent.mkdir(parents=True, exist_ok=True)
            git(self.repo, "mv", old, new)
        git(self.repo, "commit", "-q", "-m", "change", date=date)
        return git(self.repo, "rev-parse", "HEAD")

    def fake_api(self, **over) -> FakeGh:
        """The same history as GitHub would tell it: oldest first, dates in UTC, a merge's files against its first parent."""
        given = {
            "releases": [release("v2", "2026-11-18T12:00:00Z"), release("v1", "2026-11-10T12:00:00Z")],
            "between": {("v1", "v2"): [(self.side, "2026-11-11T08:00:00Z"), (self.other, "2026-11-12T08:00:00Z"),
                                       (self.merge, "2026-11-13T08:00:00Z")]},
            "files": {self.side: ["edu/side.py"], self.other: ["fin/f.py"], self.merge: ["edu/side.py"]},
            "paths": {"edu", "fin"},
        }
        return FakeGh(**{**given, **over})

    def test_a_merge_commit_is_counted_once_with_the_files_that_differ_from_its_first_parent(self):
        ahead, found = self.commits.released("v1", "v2")
        self.assertEqual(ahead, 3)
        self.assertEqual([c for c, _ in found], [self.side, self.other, self.merge])
        self.assertTrue(self.commits.touches(self.merge, ["edu"]))
        self.assertFalse(self.commits.touches(self.merge, ["fin"]))  # fin was on main already, the first parent
        self.assertFalse(self.commits.touches(self.other, ["edu"]))

    def test_the_unreleased_commits_are_those_on_the_remote_branch_after_the_tag(self):
        for listing in (True, False):
            ahead, shas = self.commits.unreleased("v2", listing=listing)
            self.assertEqual(ahead, 2)
            self.assertLessEqual(set(shas), {self.renamed, self.moved})
        self.assertEqual(self.commits.unreleased("v2", listing=True), (2, [self.renamed, self.moved]))

    def test_a_file_renamed_inside_a_package_counts_for_its_new_path(self):
        self.commits.unreleased("v2", listing=True)
        self.assertTrue(self.commits.touches(self.renamed, ["edu"]))
        self.assertTrue(self.commits.touches(self.renamed, ["edu/renamed.py"]))
        self.assertFalse(self.commits.touches(self.renamed, ["edu/a.py"]))
        self.assertFalse(self.commits.touches(self.renamed, ["ed"]))

    def test_a_package_that_moved_after_the_release_is_found_at_the_tag_and_not_on_the_branch(self):
        self.assertTrue(self.commits.is_path("old", "v2"))
        self.assertFalse(self.commits.is_path("old"))
        self.assertTrue(self.commits.is_path("new"))
        self.assertFalse(self.commits.is_path("new", "v2"))

    def test_a_tag_or_branch_that_does_not_exist_raises(self):
        for call in (lambda: self.commits.unreleased("v9", listing=False), lambda: self.commits.released("v1", "v9"),
                     lambda: self.commits.released("v9", "v2"), lambda: self.commits.is_path("edu", "v9"),
                     lambda: GitCommits(self.repo, "gone").is_path("edu")):
            with self.assertRaises(subprocess.CalledProcessError):
                call()

    def test_a_tag_that_looks_like_an_option_is_only_a_name(self):
        git(self.repo, "update-ref", "refs/tags/--all", self.merge)
        self.assertEqual(self.commits.released("v1", "--all")[0], 3)
        self.assertEqual(self.commits.unreleased("--all", listing=False)[0], 2)

    def test_file_names_are_read_as_they_are(self):
        git(self.repo, "switch", "-q", "--detach", "refs/remotes/origin/main")
        odd = self.commit("2026-11-16T09:00:00+01:00", add={"edu/é \"x\".py": "x = 1\n"})
        git(self.repo, "update-ref", "refs/remotes/origin/main", odd)
        self.commits.unreleased("v2", listing=True)
        self.assertTrue(self.commits.touches(odd, ["edu/é \"x\".py"]))

    def test_released_equals_what_the_api_gives_for_the_same_commits(self):
        def instants(result):
            return result[0], [(c, instant(date)) for c, date in result[1]]

        looked_up = releases.Lookups(self.fake_api(), REPO, "main").released("v1", "v2")
        self.assertEqual(instants(self.commits.released("v1", "v2")), instants(looked_up))

    def test_both_implementations_give_the_same_deliveries(self):
        history = self.tmp / "history"
        for n, tag in enumerate(["v1", "v2"]):
            stored = history / REPO / "education" / f"{n}.json"
            stored.parent.mkdir(parents=True, exist_ok=True)
            stored.write_text(json.dumps({"ref": f"refs/tags/{tag}", "artifact": "education", "packages": [{"name": "edu"}],
                                          "measured_at": "2026-11-18T12:00:00Z"}), encoding="utf-8")

        def delivered(commits):
            api = self.fake_api()
            return releases.deliveries_status({"repo": REPO}, history, api.releases, "main", api, NOW, commits=commits)

        by_git = delivered(lambda repo, branch: GitCommits(self.repo, branch))
        self.assertEqual(by_git, delivered(None))
        self.assertEqual((by_git["releases"][1]["commits"], by_git["releases"][1]["counted"]), (2, "paths"))


if __name__ == "__main__":
    unittest.main()
