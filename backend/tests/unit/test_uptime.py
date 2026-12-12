"""Heartbeat, last downtime and the stopped-by-you marker; the guardian's decisions."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from undo_core.daemon import guardian as guardian_mod
from undo_core.daemon import uptime
from undo_core.platform.paths import UndoPaths


def _beat(data_dir: Path, *, ago: float, running: bool, reason: str | None = None) -> None:
    seen = datetime.now(UTC) - timedelta(seconds=ago)
    payload = {"seen": seen.isoformat(), "running": running, "reason": reason}
    (data_dir / uptime.HEARTBEAT).write_text(json.dumps(payload), encoding="utf-8")


def test_first_start_has_no_downtime(tmp_path: Path) -> None:
    assert uptime.record_downtime_on_start(tmp_path) is None
    assert uptime.last_downtime(tmp_path) is None


def test_killed_daemon_is_reported(tmp_path: Path) -> None:
    _beat(tmp_path, ago=3 * 3600, running=True)  # last beat said running: it was killed
    down = uptime.record_downtime_on_start(tmp_path)
    assert down is not None
    assert down.reason == uptime.REASON_KILLED
    assert 3 * 3600 - 5 <= down.seconds <= 3 * 3600 + 5
    assert uptime.last_downtime(tmp_path) == down


def test_stopped_by_user_and_plain_stop(tmp_path: Path) -> None:
    _beat(tmp_path, ago=600, running=False, reason="user")
    down = uptime.record_downtime_on_start(tmp_path)
    assert down is not None and down.reason == uptime.REASON_USER
    _beat(tmp_path, ago=600, running=False)
    down = uptime.record_downtime_on_start(tmp_path)
    assert down is not None and down.reason == uptime.REASON_STOPPED


def test_quick_restart_keeps_the_previous_downtime(tmp_path: Path) -> None:
    _beat(tmp_path, ago=7200, running=True)
    first = uptime.record_downtime_on_start(tmp_path)
    _beat(tmp_path, ago=10, running=False)  # `undo restart`: too short to report
    assert uptime.record_downtime_on_start(tmp_path) is None
    assert uptime.last_downtime(tmp_path) == first


def test_bad_files_are_ignored(tmp_path: Path) -> None:
    (tmp_path / uptime.HEARTBEAT).write_text("not json", encoding="utf-8")
    assert uptime.record_downtime_on_start(tmp_path) is None
    (tmp_path / uptime.DOWNTIME).write_text("[]", encoding="utf-8")
    assert uptime.last_downtime(tmp_path) is None


def test_heartbeat_round_trip(tmp_path: Path) -> None:
    uptime.write_heartbeat(tmp_path, running=False, reason="user")
    data = json.loads((tmp_path / uptime.HEARTBEAT).read_text(encoding="utf-8"))
    assert data["running"] is False and data["reason"] == "user"


def test_user_stopped_marker(tmp_path: Path) -> None:
    assert not uptime.user_stopped(tmp_path)
    uptime.mark_user_stopped(tmp_path)
    assert uptime.user_stopped(tmp_path)
    uptime.clear_user_stopped(tmp_path)
    assert not uptime.user_stopped(tmp_path)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (45, "45 s"),
        (600, "10 min"),
        (3600, "1 h"),
        (3 * 3600 + 14 * 60, "3 h 14 min"),
        (5 * 86400, "5 days"),
    ],
)
def test_format_duration(seconds: float, text: str) -> None:
    assert uptime.format_duration(seconds) == text


# ------------------------------------------------------------------ guardian decisions
class _Fake:
    def __init__(self) -> None:
        self.running = False
        self.locked = False
        self.starts = 0


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[guardian_mod.Guardian, _Fake]:
    state = _Fake()

    def discover(paths: Any) -> Any:
        return ("info", "token") if state.running else None

    def start_background(paths: Any, timeout: float = 20.0) -> Any:
        state.starts += 1
        state.running = True
        return type("Info", (), {"pid": 1234})()

    def stop_daemon(paths: Any) -> bool:
        was, state.running = state.running, False
        return was

    monkeypatch.setattr(guardian_mod, "discover", discover)
    monkeypatch.setattr(guardian_mod, "start_background", start_background)
    monkeypatch.setattr(guardian_mod, "stop_daemon", stop_daemon)
    monkeypatch.setattr(guardian_mod, "is_locked", lambda path: state.locked)
    paths = UndoPaths.resolve(tmp_path / "data")
    paths.data_dir.mkdir(parents=True)
    return guardian_mod.Guardian(paths), state


def test_guardian_starts_a_missing_daemon(fake: tuple[guardian_mod.Guardian, _Fake]) -> None:
    g, state = fake
    assert g.check() == "running"
    assert state.starts == 1 and g.restarts == 1
    assert g.check() == "running" and state.starts == 1  # already running: nothing to do


def test_guardian_leaves_a_user_stop_alone(fake: tuple[guardian_mod.Guardian, _Fake]) -> None:
    g, state = fake
    g.check()
    g.stop()
    assert uptime.user_stopped(g.paths.data_dir)
    assert g.check() == "stopped" and state.starts == 1
    g.start()
    assert g.state == "running" and state.starts == 2
    assert not uptime.user_stopped(g.paths.data_dir)


def test_guardian_waits_while_the_lock_is_held(fake: tuple[guardian_mod.Guardian, _Fake]) -> None:
    g, state = fake
    state.locked = True  # a daemon starting up, or an `undo` command working
    assert g.check() == "starting" and state.starts == 0


def test_new_guardian_forgets_an_old_stop(tmp_path: Path) -> None:
    paths = UndoPaths.resolve(tmp_path / "data")
    paths.data_dir.mkdir(parents=True)
    uptime.mark_user_stopped(paths.data_dir)
    guardian_mod.Guardian(paths)  # sign-in: keep it running again
    assert not uptime.user_stopped(paths.data_dir)


def test_guardian_backs_off_after_failed_starts(
    fake: tuple[guardian_mod.Guardian, _Fake], monkeypatch: pytest.MonkeyPatch
) -> None:
    from undo_core.utils.errors import UndoError

    g, state = fake
    calls = []

    def broken(paths: Any, timeout: float = 20.0) -> Any:
        calls.append(1)
        raise UndoError("Daemon exited during startup")

    monkeypatch.setattr(guardian_mod, "start_background", broken)
    assert g.check() == "error" and len(calls) == 1
    assert g.check() == "waiting" and len(calls) == 1, "no retry before the back-off ends"
    assert 0 < g.retry_in <= guardian_mod.FIRST_BACKOFF_SECONDS
    g._next_try = 0.0  # the back-off ended
    g.check()
    assert len(calls) == 2 and g.failures == 2
    assert g.retry_in > guardian_mod.FIRST_BACKOFF_SECONDS, "each failure waits longer"
    monkeypatch.setattr(
        guardian_mod,
        "start_background",
        lambda paths, timeout=20.0: (
            setattr(state, "running", True) or type("Info", (), {"pid": 1})()
        ),
    )
    assert g.start() == "running" and g.failures == 0, "starting from the tray retries at once"


def test_guardian_counts_a_daemon_that_dies_right_away(
    fake: tuple[guardian_mod.Guardian, _Fake],
) -> None:
    g, state = fake
    assert g.check() == "running"
    state.running = False  # ended seconds after starting
    assert g.check() == "waiting"
    assert g.failures == 1 and state.starts == 1
