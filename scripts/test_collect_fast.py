"""Tests for scripts/collect_fast.py: it must write what collect.py writes. Standard library only.

The differential scenarios (collector/parity/scenarios.py) compare it with collect.py over many more cases; these
cover its own I/O: the batched schema check, the HTTP client and the run against a fake GitHub.
"""

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import collect
import collect_fast
from test_collect import HIGH, NOW, FakeOsv, GhWithSboms, measurement, sbom, sha, vuln

REPO = "jan-ru/cap-tools"


class Gh(GhWithSboms):
    """GhWithSboms that also answers collect.py's metrics listing (`per_page` without `page`)."""

    def __call__(self, *args):
        endpoint = args[-1]
        if endpoint.startswith(f"repos/{REPO}/releases?") and "&page=" not in endpoint:
            return json.dumps(self.releases[: int(endpoint.split("per_page=")[1])]).encode()
        return super().__call__(*args)


def release(tag, published_at, *assets):
    return {"tag_name": tag, "published_at": published_at, "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
            "draft": False, "assets": [{"id": i, "name": n, "browser_download_url": f"https://example.test/{i}"} for i, n in assets]}


def fake_gh():
    at = lambda tag, n, **over: json.dumps(measurement(ref=f"refs/tags/{tag}", commit=sha(900 + n), **over)).encode()  # noqa: E731
    return Gh(repo=REPO, releases=[release("v2", "2026-11-18T00:00:00Z", (2, "metrics.json"), (7, "sbom.cdx.json")),
                                   release("v1", "2026-11-10T00:00:00Z", (1, "metrics.json"), (3, "metrics.json"))],
              sboms={1: at("v1", 1, packages=[{"name": "edu"}]), 2: at("v2", 2, packages=[{"name": "edu"}]),
                     3: json.dumps(measurement(repo="jan-ru/other")).encode(), 7: sbom("pkg:pypi/a@1.0")},
              between={("v1", "v2"): [(sha(1), "2026-11-17T12:00:00Z"), (sha(2), "2026-11-17T00:00:00Z")]},
              unreleased={"v2": [sha(3)]}, files={sha(1): ["edu/x"], sha(2): ["docs/y"], sha(3): ["edu/z"]}, paths={"edu"})


def files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class SameFilesAsCollect(unittest.TestCase):
    def test_a_run_writes_the_same_files_summary_and_errors(self):
        sources = [{"repo": REPO, "kind": "release", "releases": 10}]
        db = {"pkg:pypi/a@1.0": [vuln("GHSA-1", aliases=["CVE-1"], vector=HIGH), vuln("CVE-1")]}
        with tempfile.TemporaryDirectory() as tmp:
            slow, fast = Path(tmp) / "slow", Path(tmp) / "fast"
            gh = fake_gh()
            fetchers = {"release": lambda s: collect.fetch_releases(s, gh)}
            expected = collect.collect(sources, slow, fetchers, lambda _d: None, api=gh, now=NOW, osv=FakeOsv(db))
            got = collect_fast.collect(sources, fast, fake_gh(), FakeOsv(db), NOW, schemas=lambda ds: [None] * len(ds))
            self.assertEqual(files(fast), files(slow))
            self.assertEqual(collect.summary(got), collect.summary(expected))
            self.assertIn("counted", json.loads((fast / REPO / "releases.json").read_text())["releases"][0])
            self.assertEqual(len(got.invalid), 1)
            self.assertEqual(list(got.timings), list(expected.timings))
            self.assertEqual(sorted(got.timings[REPO]), ["metrics", "status"])

    def test_a_source_that_cannot_be_listed_fails_both_stages_and_not_the_others(self):
        class Broken(Gh):
            def __call__(self, *args):
                if args[-1].startswith("repos/jan-ru/broken/"):
                    raise collect.GhError(1, ["gh", "api", args[-1]], b"", b"gh: Server Error (HTTP 500)")
                return super().__call__(*args)

        sources = [{"repo": "jan-ru/broken", "kind": "release"}, {"repo": REPO, "kind": "release"}]
        with tempfile.TemporaryDirectory() as tmp:
            report = collect_fast.collect(sources, Path(tmp), Broken(repo=REPO, releases=[]), FakeOsv(), NOW, schemas=lambda ds: [None] * len(ds))
        self.assertEqual([e.split(": ")[1] for e in report.errors], ["could not fetch", "could not read releases"])
        self.assertEqual(report.empty, [REPO])


class SchemaBatch(unittest.TestCase):
    FAKE_CHECK = """
import json, sys
bad = [f for f in sys.argv[3:] if json.load(open(f)).get("bad")]
for f in bad:
    print(f"  {f}::$.bad: not allowed")
sys.exit(1 if bad else 0)
"""

    def check(self, datas, script=FAKE_CHECK):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(script)
        try:
            with mock.patch.dict(os.environ, {"CHECK": f"{sys.executable} {f.name}"}):
                return collect_fast.check_schemas(datas)
        finally:
            os.unlink(f.name)

    def test_one_process_says_which_files_fail(self):
        self.assertEqual(self.check([{"a": 1}, {"bad": True}, {"b": 2}]), [None, "<file 1>::$.bad: not allowed", None])
        self.assertEqual(self.check([{"a": 1}]), [None])
        self.assertEqual(self.check([]), [])

    def test_a_check_that_fails_without_naming_a_file_fails_every_file(self):
        self.assertEqual(self.check([{"a": 1}, {"b": 1}], "import sys; print('crashed'); sys.exit(2)"), ["crashed", "crashed"])


class Handler(BaseHTTPRequestHandler):
    seen: list[tuple[str, str | None]] = []

    def do_GET(self):
        Handler.seen.append((self.path, self.headers.get("Authorization")))
        if self.path == "/repos/o/r":
            self.reply(200, b'{"default_branch": "main"}')
        elif self.path == "/repos/o/r/releases/assets/1":
            self.send_response(302)
            self.send_header("Location", "/storage/1")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif self.path == "/storage/1":
            self.reply(200, b"bytes")
        else:
            self.reply(404, b'{"message": "Not Found"}')

    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


class Client(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.gh = collect_fast.GitHub(token="t0ken", base=f"http://127.0.0.1:{cls.server.server_port}")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_answers_reuse_one_connection_and_carry_the_token(self):
        Handler.seen.clear()
        self.assertEqual(json.loads(self.gh("repos/o/r")), {"default_branch": "main"})
        self.assertEqual(json.loads(self.gh("repos/o/r")), {"default_branch": "main"})
        self.assertEqual(Handler.seen, [("/repos/o/r", "token t0ken")] * 2)

    def test_a_404_reads_as_not_found_and_names_the_endpoint(self):
        with self.assertRaises(collect.GhError) as caught:
            self.gh("repos/o/r/contents/x?ref=main")
        self.assertTrue(collect.is_not_found(caught.exception))
        self.assertIn("repos/o/r/contents/x?ref=main", str(caught.exception))

    def test_a_download_follows_the_redirect_without_the_token(self):
        Handler.seen.clear()
        self.assertEqual(self.gh("-H", "Accept: application/octet-stream", "repos/o/r/releases/assets/1"), b"bytes")
        self.assertEqual(Handler.seen, [("/repos/o/r/releases/assets/1", "token t0ken"), ("/storage/1", None)])


if __name__ == "__main__":
    unittest.main()
