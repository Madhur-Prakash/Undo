"""When the daemon was last down, and whether the user stopped it on purpose.

Three small files in the data directory (no database writes, so they work while the database
is busy and from any process):

* ``daemon.heartbeat``: written by the running daemon every minute, and once more when it
  stops cleanly. If the process is killed (Windows sleep or shutdown, Task Manager, a crash)
  the last heartbeat still says it was running, so the next start knows it ended unexpectedly
  and roughly when.
* ``daemon.downtime.json``: the last downtime, worked out at the next start; shown by
  ``undo status``, the app and the TUI.
* ``daemon.stopped``: present while the user has stopped the daemon on purpose (``undo stop``,
  the app's or the tray's *Stop daemon*). The tray and the guardian leave it stopped.
"""

from __future__ import annotations

import contextlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from undo_core.domain import Downtime
from undo_core.utils.atomic import atomic_write_text

HEARTBEAT = "daemon.heartbeat"
DOWNTIME = "daemon.downtime.json"
STOPPED = "daemon.stopped"
HEARTBEAT_SECONDS = 60
# A restart quicker than this (an update, `undo restart`) is not worth reporting.
_MIN_DOWNTIME_SECONDS = 90

REASON_KILLED = "ended unexpectedly (sleep, shutdown, or the process was ended)"
REASON_USER = "stopped by you"
REASON_STOPPED = "stopped"


def _now() -> datetime:
    return datetime.now(UTC)


def write_heartbeat(data_dir: Path, *, running: bool = True, reason: str | None = None) -> None:
    payload = {"seen": _now().isoformat(), "running": running, "reason": reason}
    with contextlib.suppress(OSError):
        atomic_write_text(data_dir / HEARTBEAT, json.dumps(payload))


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def record_downtime_on_start(data_dir: Path) -> Downtime | None:
    """Called once when the daemon starts: save and return the downtime since the last run."""
    beat = _read_json(data_dir / HEARTBEAT)
    if beat is None:
        return None  # first start, or a data directory from before heartbeats
    try:
        seen = datetime.fromisoformat(str(beat["seen"]))
    except (KeyError, ValueError):
        return None
    now = _now()
    seconds = (now - seen).total_seconds()
    if seconds < _MIN_DOWNTIME_SECONDS:
        return None
    if beat.get("running", True):
        reason = REASON_KILLED
    else:
        reason = REASON_USER if beat.get("reason") == "user" else REASON_STOPPED
    downtime = Downtime(started_at=seen, ended_at=now, seconds=round(seconds), reason=reason)
    with contextlib.suppress(OSError):
        atomic_write_text(data_dir / DOWNTIME, downtime.model_dump_json())
    return downtime


def last_downtime(data_dir: Path) -> Downtime | None:
    data = _read_json(data_dir / DOWNTIME)
    if data is None:
        return None
    try:
        return Downtime.model_validate(data)
    except ValueError:
        return None


def mark_user_stopped(data_dir: Path) -> None:
    with contextlib.suppress(OSError):
        (data_dir / STOPPED).write_text(_now().isoformat(), encoding="utf-8")


def clear_user_stopped(data_dir: Path) -> None:
    with contextlib.suppress(OSError):
        (data_dir / STOPPED).unlink(missing_ok=True)


def user_stopped(data_dir: Path) -> bool:
    return (data_dir / STOPPED).exists()


def format_duration(seconds: float) -> str:
    """A downtime in words: "45 s", "12 min", "3 h 14 min", "4 days"."""
    if seconds < 60:
        return f"{int(seconds)} s"
    minutes = int(seconds // 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    return f"{hours // 24} days"
