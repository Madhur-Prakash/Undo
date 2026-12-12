"""When automatic snapshots are due (snapshots.schedule and its options).

Two kinds of schedule:

* **Interval**: ``hourly``, ``custom`` (``snapshots.every``, e.g. ``90m``, ``6h``, ``2d``) and
  ``daily`` without a time: a new snapshot once the newest automatic one is that old.
* **Clock time**: ``daily`` with ``snapshots.at`` (``09:00``) and ``weekly`` (``snapshots.weekday``,
  at ``snapshots.at`` or midnight): one snapshot per scheduled time, in local time. A time that
  passed while the computer was off is caught up when the daemon next checks.

A folder's first automatic snapshot is taken at the first check (within 5 minutes), so there is
always a recent one; after that the schedule applies. The daemon checks every
CHECK_INTERVAL_SECONDS, so a snapshot can be up to that much after its time.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

CHECK_INTERVAL_SECONDS = 300
MIN_EVERY_SECONDS = 5 * 60
MAX_EVERY_SECONDS = 365 * 86_400
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

_EVERY = re.compile(r"^\s*(\d+)\s*([mhd])\s*$", re.IGNORECASE)
_AT = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")
_UNIT_SECONDS = {"m": 60, "h": 3600, "d": 86_400}
_UNIT_NAMES = {"m": "minute", "h": "hour", "d": "day"}


def parse_every(text: str) -> int:
    """Seconds in ``90m``, ``6h`` or ``2d``. Raises ValueError for anything else."""
    match = _EVERY.match(text or "")
    if not match:
        raise ValueError("use a number and m, h or d, e.g. 90m, 6h or 2d")
    seconds = int(match.group(1)) * _UNIT_SECONDS[match.group(2).lower()]
    if not MIN_EVERY_SECONDS <= seconds <= MAX_EVERY_SECONDS:
        raise ValueError("must be from 5 minutes (5m) to 365 days (365d)")
    return seconds


def normalize_every(text: str) -> str:
    parse_every(text)
    match = _EVERY.match(text)
    assert match is not None
    return f"{int(match.group(1))}{match.group(2).lower()}"


def parse_at(text: str) -> tuple[int, int] | None:
    """``"09:00"`` -> (9, 0); ``""`` -> None. Raises ValueError for anything else."""
    if not (text or "").strip():
        return None
    match = _AT.match(text)
    if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59:
        raise ValueError("use a 24-hour time like 09:00 or 21:30, or leave it empty")
    return int(match.group(1)), int(match.group(2))


def normalize_at(text: str) -> str:
    hm = parse_at(text)
    return "" if hm is None else f"{hm[0]:02d}:{hm[1]:02d}"


def _get(policy: Any, name: str, default: Any) -> Any:
    return getattr(policy, name, default)


def interval_seconds(policy: Any) -> int | None:
    """Seconds between snapshots for an interval schedule; None for a clock-time or off one."""
    schedule = _get(policy, "schedule", "off")
    if schedule == "hourly":
        return 3600
    if schedule == "custom":
        return parse_every(_get(policy, "every", "6h"))
    if schedule == "daily" and parse_at(_get(policy, "at", "")) is None:
        return 86_400
    return None


def _period(policy: Any) -> timedelta:
    return timedelta(days=7 if _get(policy, "schedule", "off") == "weekly" else 1)


def last_slot(policy: Any, now: datetime) -> datetime | None:
    """The most recent scheduled clock time at or before ``now`` (local), or None."""
    schedule = _get(policy, "schedule", "off")
    if schedule not in ("daily", "weekly"):
        return None
    hm = parse_at(_get(policy, "at", ""))
    if schedule == "daily" and hm is None:
        return None
    hour, minute = hm or (0, 0)
    # Work on the local wall clock without a fixed offset, then attach the offset that applies
    # on the slot's own day: across a daylight-saving change the slot stays at the set time
    # instead of moving by an hour.
    local = now.astimezone()
    wall = local.replace(tzinfo=None)
    slot = wall.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if schedule == "weekly":
        target = WEEKDAYS.index(_get(policy, "weekday", "mon"))
        slot -= timedelta(days=(wall.weekday() - target) % 7)
    if slot > wall:
        slot -= _period(policy)
    return slot.astimezone()


def _slack(interval: int) -> int:
    # A check up to this much early still counts, so the time does not drift later each round.
    return min(CHECK_INTERVAL_SECONDS * 2, interval // 10)


def is_due(policy: Any, last: datetime | None, now: datetime) -> bool:
    """True if a folder whose newest automatic snapshot is ``last`` needs a new one ``now``."""
    if _get(policy, "schedule", "off") == "off":
        return False
    if last is None:
        return True
    last = _aware(last)
    slot = last_slot(policy, now)
    if slot is not None:
        return last < slot
    interval = interval_seconds(policy)
    assert interval is not None
    return (now - last).total_seconds() >= interval - _slack(interval)


def next_run(policy: Any, last: datetime | None, now: datetime) -> datetime | None:
    """When the folder's next automatic snapshot is due (``now`` if it is due already)."""
    if _get(policy, "schedule", "off") == "off":
        return None
    if is_due(policy, last, now):
        return now
    assert last is not None
    slot = last_slot(policy, now)
    if slot is not None:
        return slot + _period(policy)
    interval = interval_seconds(policy)
    assert interval is not None
    return _aware(last) + timedelta(seconds=interval - _slack(interval))


def describe(policy: Any) -> str:
    """Plain words, e.g. "Every day at 09:00", "Every Monday at 21:30", "Every 6 hours"."""
    schedule = _get(policy, "schedule", "off")
    if schedule == "off":
        return "Off"
    if schedule == "hourly":
        return "Every hour"
    if schedule == "custom":
        match = _EVERY.match(_get(policy, "every", "6h"))
        assert match is not None
        n, unit = int(match.group(1)), _UNIT_NAMES[match.group(2).lower()]
        return f"Every {unit}" if n == 1 else f"Every {n} {unit}s"
    at = normalize_at(_get(policy, "at", ""))
    if schedule == "daily":
        return f"Every day at {at}" if at else "Every day (24 hours after the last one)"
    day = WEEKDAY_NAMES[WEEKDAYS.index(_get(policy, "weekday", "mon"))]
    return f"Every {day} at {at or '00:00'}"


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value
