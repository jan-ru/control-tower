#!/usr/bin/env python3
"""Sends a repository's report.json to the receiver of the report app, as the last step of the shared workflow
(docs/specs/repository-report.md, docs/adr/0052-the-receiver-and-the-report-app.md).

Usage: send_report.py FILE

No key is stored: GitHub gives the run a signed token that says which repository, branch and run it is. That needs the
right `id-token: write`, which sets ACTIONS_ID_TOKEN_REQUEST_URL and ACTIONS_ID_TOKEN_REQUEST_TOKEN. A temporary fault is
tried again for more than a minute, because the receiver asks for GitHub's keys at most once a minute. Exits 0 when the
receiver holds this report or a newer one, 1 when it does not, 2 on a usage error.

What is printed is a state and one of the receiver's fixed words, never an answer's or an error's own text.

Standard library only, Python 3.14+.
"""

from __future__ import annotations

import http.client
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable, Mapping, Sequence
from urllib.error import HTTPError, URLError

RECEIVER = "https://intake.jrmuller.nl"  # the token's audience too: AUDIENCE in report-app/src/receiver.ts
SENDER = "jan-ru-control-tower-report/1"  # Cloudflare's bot protection refuses Python's default name
WAITS = (5, 15, 30, 60)  # seconds before each new attempt
TIMEOUT = 30  # seconds per request
WORDS = frozenset({"stored", "json", "token", "not-listed", "branch", "event", "workflow", "not-found", "method", "older-run",
                   "too-large", "content-type", "schema", "mismatch", "error", "keys"})  # STATUS in report-app/src/receiver.ts


class Refused(Exception):
    """It will not be otherwise in a minute."""


class Temporary(Exception):
    """Worth another attempt."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer, not followed: the token goes to the address it is for and nowhere else."""

    def redirect_request(self, *_: object) -> None:
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def ask(request: urllib.request.Request, what: str) -> tuple[int, bytes]:
    """The state and the first bytes of the answer, whatever the state."""
    try:
        try:
            with OPENER.open(request, timeout=TIMEOUT) as answer:
                return answer.status, answer.read(100_000)
        except HTTPError as error:
            with error:
                return error.code, error.read(100_000)
    except (OSError, http.client.HTTPException) as error:  # a refused, broken or silent connection
        cause = error.reason if isinstance(error, URLError) and isinstance(error.reason, Exception) else error
        raise Temporary(f"{what}: no answer ({type(cause).__name__})") from None
    except ValueError as error:  # a header or an address that cannot be: its text may hold the token
        raise Refused(f"{what}: not usable ({type(error).__name__})") from None


def passing(status: int) -> bool:
    return status == 429 or status >= 500


def signed_token(env: Mapping[str, str]) -> str:
    """GitHub's token about this run, for the receiver only. It lives five minutes, so each attempt asks for its own."""
    url, key = env.get("ACTIONS_ID_TOKEN_REQUEST_URL"), env.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not key:
        raise Refused("GitHub gives this run no token: the workflow and its caller need `id-token: write`")
    request = urllib.request.Request(f"{url}&audience={RECEIVER}", headers={"Authorization": f"Bearer {key}", "User-Agent": SENDER})
    status, body = ask(request, "GitHub's token")
    if status != 200:
        raise (Temporary if passing(status) else Refused)(f"GitHub's token: HTTP {status}")
    try:
        token = json.loads(body)["value"]
    except (ValueError, KeyError, TypeError):
        token = None
    if not isinstance(token, str) or not token:
        raise Refused("GitHub's token: not in the answer")
    return token


def put(report: bytes, token: str, receiver: str) -> str:
    """The receiver's word when it holds this report or a newer one."""
    request = urllib.request.Request(f"{receiver}/report", data=report, method="PUT", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": SENDER})
    status, body = ask(request, "the receiver")
    word = body.decode("ascii", errors="replace").strip()
    if word not in WORDS:  # not the receiver's: something before it answered, such as Cloudflare
        said = f"the receiver: HTTP {status}, not an answer of its own"
        raise (Temporary if passing(status) or status == 403 else Refused)(said)  # 403: the bot protection
    if (status, word) in ((200, "stored"), (409, "older-run")):
        return word
    raise (Temporary if passing(status) else Refused)(f"the receiver: HTTP {status}, {word}")


def send(report: bytes, env: Mapping[str, str], *, receiver: str = RECEIVER, sleep: Callable[[float], object] = time.sleep) -> str:
    for wait in (*WAITS, None):
        try:
            return put(report, signed_token(env), receiver)
        except Temporary as error:
            if wait is None:
                raise
            print(f"{error}; again in {wait} s", file=sys.stderr, flush=True)
            sleep(wait)
    raise AssertionError("unreachable")


def main(argv: Sequence[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if len(args) != 1:
        print("usage: send_report.py FILE", file=sys.stderr)
        return 2
    try:
        report = Path(args[0]).read_bytes()
    except OSError:
        print("Not sent: there is no report.json", file=sys.stderr)
        return 1
    try:
        word = send(report, os.environ)
    except (Refused, Temporary) as error:
        print(f"Not sent: {error}", file=sys.stderr)
        return 1
    print("Sent: the receiver stored it" if word == "stored" else "Not needed: the receiver has the report of a newer run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
