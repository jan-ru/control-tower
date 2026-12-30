"""A line under Needs attention, as data (#229): the page adds escaping and Markdown, and the report document takes the
plain text. A flag's parts keep apart what needs that: the program's own wording (a str), a value that was read, code and
a link.
"""

from __future__ import annotations

from dataclasses import dataclass

from report_text import cell, label


@dataclass(frozen=True)
class Value:
    """Data: escaped in Markdown, unchanged in plain text."""

    text: str


@dataclass(frozen=True)
class Code:
    text: str


@dataclass(frozen=True)
class Link:
    text: str
    url: str


Part = str | Value | Code | Link  # a str is the program's own wording


LEVELS = {"🔴": "critical", "❌": "failed", "🟠": "high", "⏰": "late", "⏳": "stale", "⚪": "note", "❓": "unknown"}


AREAS = ("advisories", "secrets", "quality", "measurement", "releases", "jobs", "production")


def _plain(part: Part) -> str:
    return part if isinstance(part, str) else part.text


def _markdown(part: Part) -> str:
    match part:
        case Value(text):
            return cell(text)
        case Code(text):
            return f"`{text}`"
        case Link(text, url):
            return f"[{text}]({url})"
        case _:
            return part


@dataclass(frozen=True)
class Flag:
    mark: str  # a key of LEVELS
    area: str  # one of AREAS
    repo: str  # owner/name
    artifact: str | None
    parts: tuple[Part, ...]

    def __post_init__(self) -> None:
        if self.mark not in LEVELS:
            raise ValueError(f"unknown mark: {self.mark!r}")
        if self.area not in AREAS:
            raise ValueError(f"unknown area: {self.area!r}")

    @property
    def level(self) -> str:
        return LEVELS[self.mark]

    @property
    def url(self) -> str | None:
        return next((p.url for p in self.parts if isinstance(p, Link)), None)

    def plain(self) -> str:
        """The parts only: no mark, no subject, no Markdown."""
        return "".join(map(_plain, self.parts))

    def markdown(self) -> str:
        """The page's line, without its leading "- "."""
        artifact = {} if self.artifact is None else {"artifact": self.artifact}
        subject = label({"repo": self.repo, **artifact})
        return f"{self.mark} **{subject}**: {''.join(map(_markdown, self.parts))}"
