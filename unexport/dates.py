"""Date range filtering for ``unexport convert --since/--until``."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone

from .models import Item


def _parse_iso(value: str) -> date | datetime | None:
    text = value.strip()
    if not text:
        return None
    if len(text) == 10:
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_since(value: str, flag: str = "--since") -> datetime:
    """Parse a lower bound. A bare date means the start of that day (UTC)."""
    parsed = _parse_iso(value)
    if parsed is None:
        raise ValueError(f"{flag} must be YYYY-MM-DD or an ISO 8601 datetime, got {value!r}")
    if isinstance(parsed, datetime):
        return parsed.astimezone(timezone.utc)
    return datetime.combine(parsed, time.min, tzinfo=timezone.utc)


def parse_until(value: str, flag: str = "--until") -> datetime:
    """Parse an upper bound. A bare date covers the whole day (UTC), inclusive."""
    parsed = _parse_iso(value)
    if parsed is None:
        raise ValueError(f"{flag} must be YYYY-MM-DD or an ISO 8601 datetime, got {value!r}")
    if isinstance(parsed, datetime):
        return parsed.astimezone(timezone.utc)
    return datetime.combine(parsed + timedelta(days=1), time.min, tzinfo=timezone.utc) - timedelta(microseconds=1)


def _moment(item: Item) -> datetime | None:
    raw = item.created_at
    if not isinstance(raw, str) or not raw.strip():
        return None
    parsed = _parse_iso(raw)
    if parsed is None:
        return None
    if isinstance(parsed, datetime):
        return parsed.astimezone(timezone.utc)
    return datetime.combine(parsed, time.min, tzinfo=timezone.utc)


def filter_items(
    items: Iterable[Item],
    since: datetime | None = None,
    until: datetime | None = None,
) -> list[Item]:
    """Keep items whose ``created_at`` falls inside the bounds.

    Bounds are inclusive. Items without a readable date are dropped whenever a
    bound is given, and kept untouched when both bounds are None.
    """
    items = list(items)
    if since is None and until is None:
        return items
    kept: list[Item] = []
    for item in items:
        moment = _moment(item)
        if moment is None:
            continue
        if since is not None and moment < since:
            continue
        if until is not None and moment > until:
            continue
        kept.append(item)
    return kept
