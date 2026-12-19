"""GitHub through `gh api` or, with a token, straight over HTTPS (docs/specs/collector.md): the API client every
script that reads GitHub shares, and the one listing of a repository's releases. Split from collect.py (#185).
"""

from __future__ import annotations

import http.client
import json
import os
import ssl
import subprocess
import threading
import urllib.parse
import urllib.request
from typing import Callable

RELEASES_PER_PAGE = 100  # GitHub's largest page; a lower value only lets a test page a short list


class GhError(subprocess.CalledProcessError):
    """A failed `gh api` call whose message says why: CalledProcessError's own leaves gh's stderr out."""

    def __str__(self) -> str:
        stderr = self.stderr.decode(errors="replace") if isinstance(self.stderr, bytes) else str(self.stderr or "")
        endpoint = self.cmd[-1] if isinstance(self.cmd, (list, tuple)) and self.cmd else self.cmd  # the endpoint is the last argument
        return f"gh api {endpoint} failed ({self.returncode}): {stderr.strip() or 'no message'}"


def gh(*args: str) -> bytes:
    try:
        return subprocess.run(["gh", "api", *args], check=True, capture_output=True).stdout
    except subprocess.CalledProcessError as error:
        raise GhError(error.returncode, error.cmd, error.output, error.stderr) from None


class GitHub:
    """`gh api` as a callable with the same arguments and errors, over one HTTPS connection per thread."""

    def __init__(self, token: str | None = None, base: str = "https://api.github.com"):
        self.token = token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or gh_auth_token()
        self.base = urllib.parse.urlsplit(base)
        self.context = ssl.create_default_context()
        self.local = threading.local()
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        self.proxy = urllib.parse.urlsplit(proxy) if proxy and self.base.scheme == "https" else None

    def connection(self, fresh: bool = False) -> http.client.HTTPConnection:
        if fresh or getattr(self.local, "conn", None) is None:
            host, port = self.base.hostname, self.base.port
            if self.base.scheme == "http":  # tests only
                conn = http.client.HTTPConnection(host, port, timeout=60)
            elif self.proxy:  # CONNECT through the proxy, then TLS to GitHub inside the tunnel
                conn = http.client.HTTPSConnection(self.proxy.hostname, self.proxy.port or 80, context=self.context, timeout=60)
                conn.set_tunnel(host, port or 443)
            else:
                conn = http.client.HTTPSConnection(host, port, context=self.context, timeout=60)
            self.local.conn = conn
        return self.local.conn

    def __call__(self, *args: str) -> bytes:
        endpoint = args[-1]
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "control-tower-collect"}
        for i, arg in enumerate(args[:-1]):
            if arg == "-H":
                name, _, value = args[i + 1].partition(":")
                headers[name.strip()] = value.strip()
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        status, location, body = self.request(self.base.path.rstrip("/") + "/" + endpoint, headers)
        if status in (301, 302, 303, 307, 308) and location:
            # A download redirects to storage, which must not see the token.
            target = urllib.parse.urljoin(urllib.parse.urlunsplit(self.base), location)
            with urllib.request.urlopen(urllib.request.Request(target, headers={"Accept": headers["Accept"]}), timeout=60) as r:
                return r.read()
        if 200 <= status < 300:
            return body
        try:
            message = json.loads(body).get("message") or ""
        except ValueError:
            message = body.decode(errors="replace").strip()
        raise GhError(1, ["gh", "api", endpoint], b"", f"gh: {message} (HTTP {status})".encode())

    def request(self, path: str, headers: dict) -> tuple[int, str | None, bytes]:
        for attempt in (1, 2):  # a kept-alive connection the server closed meanwhile is opened again, once
            conn = self.connection(fresh=attempt == 2)
            try:
                conn.request("GET", path, headers=headers)
                response = conn.getresponse()
                return response.status, response.getheader("Location"), response.read()
            except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError, http.client.CannotSendRequest):
                conn.close()
                if attempt == 2:
                    raise
        raise AssertionError("unreachable")


def gh_auth_token() -> str | None:
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return result.stdout.strip() or None if result.returncode == 0 else None


def is_not_found(error: subprocess.CalledProcessError) -> bool:
    stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else str(error.stderr or "")
    return "HTTP 404" in stderr


def all_releases(api: Callable[..., bytes], repo: str) -> list[dict]:
    """Every release, newest first, page by page until a page is short: an artifact's newest one may be far back."""
    found: list[dict] = []
    page = 1
    while True:
        listed = json.loads(api(f"repos/{repo}/releases?per_page={RELEASES_PER_PAGE}&page={page}"))
        found += listed
        if len(listed) < RELEASES_PER_PAGE:
            return found
        page += 1
