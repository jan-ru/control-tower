"""A scheduled job as schedules.json holds it: one shape for all, and its kind said, not inferred (#183).

A job is a scheduled GitHub Actions workflow (`schedule`), an entry of the repository's dependabot.yml (`dependabot`,
#163) or a workflow its source watches (`watched`, #176). scripts/schedules.py writes them; report.py and worse.py
read them, and a file written before `kind` existed (#176's `watched` flag, a dependabot.yml path) still reads right.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

KINDS = ("schedule", "dependabot", "watched")
TEXT = {"schedule": "scheduled job", "dependabot": "scheduled job", "watched": "watched workflow"}
DEPENDABOT_FILES = ("dependabot.yml", "dependabot.yaml")


@dataclass(frozen=True)
class Job:
    kind: str
    workflow: str
    path: str
    schedule: list[str]
    cadence: str | None
    interval_hours: float | None
    last_run: dict | None
    last_success: dict | None
    state: str

    def as_json(self) -> dict:
        return {"workflow": self.workflow, "path": self.path, "schedule": self.schedule, "cadence": self.cadence,
                "interval_hours": self.interval_hours, "last_run": self.last_run, "last_success": self.last_success,
                "state": self.state, "kind": self.kind}


def kind_of(job: Mapping) -> str:
    """The job's `kind`; for one written before it, what it had: #176's `watched` flag, or a dependabot.yml path."""
    if job.get("kind") in KINDS:
        return job["kind"]
    if job.get("watched"):
        return "watched"
    return "dependabot" if PurePosixPath(job.get("path", "")).name in DEPENDABOT_FILES else "schedule"


def kind_text(job: Mapping) -> str:
    """How the report and the what-got-worse issue name the job: `scheduled job` or `watched workflow`."""
    return TEXT[kind_of(job)]
