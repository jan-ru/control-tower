"""A line under Needs attention, as data (#229): the page adds escaping and Markdown, and the report document takes the
plain text. A flag's parts keep apart what needs that: the program's own wording (a str), a value that was read, code and
a link.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from report_text import cell, label


@dataclass(frozen=True)
class Value:
    """Data: escaped in Markdown, unchanged in plain text."""

    text: str


@dataclass(frozen=True)
class Name(Value):
    """A name of the repository's own choosing, a gate's or a scanner's: it can hold a path, which may not leave."""


@dataclass(frozen=True)
class Code:
    text: str


@dataclass(frozen=True)
class Link:
    """In Markdown a link in brackets behind the words; not in plain text, where the flag's `url` is the link."""

    text: str
    url: str


Part = str | Value | Code | Link  # a str is the program's own wording


LEVELS = {"🔴": "critical", "❌": "failed", "🟠": "high", "⏰": "late", "⏳": "stale", "⚪": "note", "❓": "unknown"}


AREAS = ("advisories", "secrets", "quality", "measurement", "releases", "jobs", "production")


def _plain(part: Part, names: Callable[[str], str]) -> str:
    match part:
        case Name(text):
            return names(text)
        case Link():
            return ""
        case Value(text) | Code(text):
            return text
        case _:
            return part


def _markdown(part: Part) -> str:
    match part:
        case Value(text):
            return cell(text)
        case Code(text):
            return f"`{text}`"
        case Link(text, url):
            return f" ([{text}]({url}))"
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

    def plain(self, names: Callable[[str], str] = str) -> str:
        """The parts only: no mark, no subject, no Markdown, no link. `names` changes the text of each Name."""
        return "".join(_plain(p, names) for p in self.parts)

    def markdown(self) -> str:
        """The page's line, without its leading "- "."""
        artifact = {} if self.artifact is None else {"artifact": self.artifact}
        subject = label({"repo": self.repo, **artifact})
        return f"{self.mark} **{subject}**: {''.join(map(_markdown, self.parts))}"
