"""Timestamps as GitHub, OSV and metrics.json write them, read the same way everywhere (#182)."""

from __future__ import annotations

from datetime import datetime, timezone


def instant(timestamp: str) -> datetime:
    """An ISO 8601 timestamp, `Z` or an offset, as a moment in UTC; one without an offset is taken as UTC."""
    moment = datetime.fromisoformat(timestamp)
    return moment.astimezone(timezone.utc) if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
