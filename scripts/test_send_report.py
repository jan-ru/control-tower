"""The step that sends a report, against a made-up GitHub and receiver on this machine (docs/specs/repository-report.md)."""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

import send_report

ROOT = Path(__file__).resolve().parent.parent
REPORT = b'{"made": "up"}'
KEY, TOKEN = "made-up-key", "made-up-token"
GOOD_TOKEN = (200, json.dumps({"value": TOKEN}))
BREAK = object()  # closes the connection without an answer
GARBAGE = object()  # answers what is no HTTP


class Server(HTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.tokens: list = []  # what GitHub answers, in turn; the last one stays
        self.answers: list = []  # what the receiver answers, in the same way
        self.asked: list[tuple[str, str, dict, bytes]] = []


class Handler(BaseHTTPRequestHandler):
    server: Server

    def answer(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.asked.append((self.command, self.path, dict(self.headers), body))
        plan = self.server.answers if self.path.startswith("/report") else self.server.tokens
        reply = plan.pop(0) if len(plan) > 1 else plan[0]
        if reply is BREAK:
            self.close_connection = True
            return
        if reply is GARBAGE:
            self.wfile.write(b"no such protocol\r\n\r\n")
            self.close_connection = True
            return
        status, text, *location = reply
        self.send_response(status)
        if location:
            self.send_header("Location", location[0])
        self.send_header("Content-Length", str(len(text.encode())))
        self.end_headers()
        self.wfile.write(text.encode())

    do_GET = do_PUT = answer

    def log_message(self, *_: object) -> None:
        pass


class Send(unittest.TestCase):
    def setUp(self) -> None:
        self.server = Server()
        self.server.tokens, self.server.answers = [GOOD_TOKEN], [(200, "stored\n")]
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.env = {"ACTIONS_ID_TOKEN_REQUEST_URL": f"{self.base}/token?v=1", "ACTIONS_ID_TOKEN_REQUEST_TOKEN": KEY}
        self.waited: list[float] = []

    def run_it(self, *answers: object, report: bytes | None = REPORT, env: dict | None = None) -> tuple[int, str]:
        """The program's exit code and all it printed."""
        if answers:
            self.server.answers = list(answers)
        real, printed = send_report.send, io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "report.json")
            if report is not None:
                file.write_bytes(report)
            with (mock.patch.dict("os.environ", self.env if env is None else env, clear=True),
                  mock.patch.object(send_report, "send", lambda r, e: real(r, e, receiver=self.base, sleep=self.waited.append)),
                  contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed)):
                code = send_report.main([str(file)])
        return code, printed.getvalue()

    def puts(self) -> list:
        return [asked for asked in self.server.asked if asked[0] == "PUT"]

    def test_the_report_goes_out_as_it_was_written_with_the_run_s_token_and_a_name_of_its_own(self):
        self.assertEqual(self.run_it(), (0, "Sent: the receiver stored it\n"))
        (get, path, asked, _), (method, where, headers, body) = self.server.asked
        self.assertEqual((get, path), ("GET", "/token?v=1&audience=https://intake.jrmuller.nl"))
        self.assertEqual(asked["Authorization"], f"Bearer {KEY}")
        self.assertEqual((method, where, body), ("PUT", "/report", REPORT))
        self.assertEqual(headers["Authorization"], f"Bearer {TOKEN}")
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(headers["User-Agent"], "jan-ru-control-tower-report/1")

    def test_a_newer_report_at_the_receiver_is_no_failure(self):
        code, printed = self.run_it((409, "older-run\n"))
        self.assertEqual((code, len(self.puts())), (0, 1))
        self.assertIn("newer run", printed)

    def test_a_temporary_fault_is_tried_again_with_a_new_token(self):
        for fault in (BREAK, (429, "slow down"), (500, "error\n"), (503, "keys\n"), (502, "<html>"), (403, "<title>Just a moment...</title>")):
            with self.subTest(fault):
                self.server.asked.clear()
                self.assertEqual(self.run_it(fault, (200, "stored\n"))[0], 0)
                self.assertEqual([method for method, *_ in self.server.asked], ["GET", "PUT", "GET", "PUT"])

    def test_it_keeps_trying_for_more_than_a_minute_and_then_fails(self):
        code, printed = self.run_it((503, "keys\n"))
        self.assertEqual((code, len(self.puts())), (1, 5))
        self.assertGreater(sum(self.waited), 60)
        self.assertTrue(printed.endswith("Not sent: the receiver: HTTP 503, keys\n"), printed)

    def test_a_refusal_by_the_receiver_fails_at_once_and_is_named(self):
        for status, word in ((400, "json"), (401, "token"), (403, "not-listed"), (403, "event"), (413, "too-large"), (422, "schema")):
            with self.subTest(word):
                self.server.asked.clear()
                self.assertEqual(self.run_it((status, f"{word}\n")), (1, f"Not sent: the receiver: HTTP {status}, {word}\n"))
                self.assertEqual(len(self.puts()), 1)

    def test_only_the_receiver_s_own_stored_counts_as_sent(self):
        for answer in ((200, "<h1>Welcome</h1>"), (200, ""), (200, "older-run\n"), (404, "stored\n")):
            with self.subTest(answer):
                self.assertEqual(self.run_it(answer)[0], 1)

    def test_a_redirect_is_not_followed(self):
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status):
                self.server.asked.clear()
                self.assertEqual(self.run_it((status, "", f"{self.base}/elsewhere"))[0], 1)
                self.assertEqual([path for method, path, *_ in self.server.asked if method == "PUT" or "token" not in path], ["/report"])

    def test_the_key_for_the_token_does_not_follow_a_redirect_either(self):
        self.server.tokens = [(302, "", f"{self.base}/elsewhere"), GOOD_TOKEN]
        self.assertEqual(self.run_it(), (1, "Not sent: GitHub's token: HTTP 302\n"))
        self.assertEqual([path.split("?")[0] for _, path, *_ in self.server.asked], ["/token"])

    def test_a_token_or_an_address_that_cannot_be_used_fails_without_its_text(self):
        self.server.tokens = [(200, json.dumps({"value": f"{TOKEN}\nX: y"}))]
        self.assertEqual(self.run_it(), (1, "Not sent: the receiver: not usable (ValueError)\n"))
        self.server.tokens = [(200, json.dumps({"value": f"{TOKEN}\u20ac"}))]
        self.assertEqual(self.run_it(), (1, "Not sent: the receiver: not usable (UnicodeEncodeError)\n"))

    def test_an_answer_that_is_not_http_is_tried_again(self):
        self.assertEqual(self.run_it(GARBAGE, (200, "stored\n"))[0], 0)

    def test_without_the_right_to_a_token_it_says_which_right_and_sends_nothing(self):
        code, printed = self.run_it(env={})
        self.assertEqual((code, self.server.asked), (1, []))
        self.assertIn("id-token: write", printed)

    def test_a_token_github_does_not_give_now_is_asked_for_again_and_one_it_refuses_is_not(self):
        self.server.tokens = [(500, ""), BREAK, GOOD_TOKEN]
        self.assertEqual(self.run_it()[0], 0)
        self.waited.clear()
        for answer in ((403, "no"), (200, "no json"), (200, "{}"), (200, "[]"), (200, '{"value": ""}')):
            with self.subTest(answer):
                self.server.tokens = [answer]
                self.server.asked.clear()
                self.assertEqual((self.run_it()[0], self.puts(), self.waited), (1, [], []))

    def test_nothing_that_was_received_and_no_secret_is_printed(self):
        for answer in ((500, "secret text"), (403, "secret text"), (418, "secret text"), BREAK):
            with self.subTest(answer):
                _, printed = self.run_it(answer)
                for hidden in ("secret text", KEY, TOKEN, "127.0.0.1", "made"):
                    self.assertNotIn(hidden, printed)

    def test_without_a_report_nothing_is_sent_and_it_fails(self):
        self.assertEqual(self.run_it(report=None), (1, "Not sent: there is no report.json\n"))
        self.assertEqual(self.server.asked, [])

    def test_the_wrong_number_of_arguments_is_a_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual((send_report.main([]), send_report.main(["a", "b"])), (2, 2))


class Contract(unittest.TestCase):
    def test_a_real_run_sends_to_the_receiver_and_waits_for_no_answer_for_ever(self):
        asked: list = []

        def opened(request, timeout=None):
            asked.append((request.full_url, timeout))
            return contextlib.nullcontext(mock.Mock(status=200, read=lambda _: b"stored" if request.get_method() == "PUT" else GOOD_TOKEN[1].encode()))

        env = {"ACTIONS_ID_TOKEN_REQUEST_URL": "https://github.example/token?v=1", "ACTIONS_ID_TOKEN_REQUEST_TOKEN": KEY}
        with (tempfile.NamedTemporaryFile() as file, mock.patch.object(send_report.OPENER, "open", opened),
              mock.patch.dict("os.environ", env, clear=True), contextlib.redirect_stdout(io.StringIO())):
            self.assertEqual(send_report.main([file.name]), 0)
        self.assertEqual(asked, [("https://github.example/token?v=1&audience=https://intake.jrmuller.nl", 30),
                                 ("https://intake.jrmuller.nl/report", 30)])

    def test_the_address_and_the_words_are_those_of_the_receiver(self):
        receiver = (ROOT / "report-app/src/receiver.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'AUDIENCE = "([^"]+)"', receiver)[1], send_report.RECEIVER)
        words = re.search(r"const STATUS = \{(.*?)\}", receiver, re.DOTALL)[1]
        self.assertEqual(set(re.findall(r'"([a-z-]+)": \d+', words)), send_report.WORDS)


if __name__ == "__main__":
    unittest.main()
