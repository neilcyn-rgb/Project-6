"""Tz-aware time helpers.

Storage convention: all datetimes are stored as UTC. Source-original
timezone is preserved in `SourceRef` payloads (raw_text + headline) for
the detail drawer.
"""
from __future__ import annotations

from datetime import datetime, timezone

from dateutil import parser as _dateutil_parser


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse(value: str) -> datetime:
    """Parse a heterogeneous string into UTC.

    Naive timestamps are interpreted as UTC. Source feeds typically
    publish RFC822/ISO8601 strings; the few that don't are best-effort
    parsed via dateutil.
    """
    return to_utc(_dateutil_parser.parse(value))
