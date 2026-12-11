"""2.2.1: automatic-snapshot schedules (snapshots.schedule, every, at, weekday)."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from undo_core.config.settings import SnapshotSettings
from undo_core.versioning import schedule


def policy(**kw: object) -> SimpleNamespace:
    base = {"schedule": "off", "every": "6h", "at": "", "weekday": "mon"}
    return SimpleNamespace(**{**base, **kw})


def local(*args: int) -> datetime:
    """A local, timezone-aware time (schedules use the computer's clock)."""
    return datetime(*args).astimezone()  # type: ignore[arg-type]


def test_off_is_never_due() -> None:
    assert not schedule.is_due(policy(), None, local(2026, 12, 11, 9, 0))
    assert schedule.next_run(policy(), None, local(2026, 12, 11, 9, 0)) is None


def test_first_snapshot_is_taken_right_away() -> None:
    now = local(2026, 12, 11, 8, 0)
    assert schedule.is_due(policy(schedule="daily", at="09:00"), None, now)


@pytest.mark.parametrize(
    ("kw", "age", "due"),
    [
        ({"schedule": "hourly"}, timedelta(minutes=30), False),
        ({"schedule": "hourly"}, timedelta(minutes=58), True),  # a check a little early counts
        ({"schedule": "custom", "every": "90m"}, timedelta(minutes=60), False),
        ({"schedule": "custom", "every": "90m"}, timedelta(minutes=91), True),
        ({"schedule": "custom", "every": "2d"}, timedelta(days=1), False),
        ({"schedule": "daily"}, timedelta(hours=23), False),  # no time: 24 h after the last
        ({"schedule": "daily"}, timedelta(hours=24), True),
    ],
)
def test_interval_schedules(kw: dict[str, str], age: timedelta, due: bool) -> None:
    now = local(2026, 12, 11, 12, 0)
    assert schedule.is_due(policy(**kw), now - age, now) is due


def test_daily_at_a_time() -> None:
    p = policy(schedule="daily", at="09:00")
    yesterday_9 = local(2026, 12, 10, 9, 0)
    assert not schedule.is_due(p, yesterday_9, local(2026, 12, 11, 8, 59))
    assert schedule.is_due(p, yesterday_9, local(2026, 12, 11, 9, 0))
    # computer was off at 09:00: caught up later the same day
    assert schedule.is_due(p, yesterday_9, local(2026, 12, 11, 17, 30))
    # taken today at 09:02: next is tomorrow 09:00
    today = local(2026, 12, 11, 9, 2)
    assert schedule.next_run(p, today, local(2026, 12, 11, 10, 0)) == local(2026, 12, 12, 9, 0)


def test_weekly_on_a_day() -> None:
    p = policy(schedule="weekly", weekday="fri", at="18:00")
    # 2026-12-11 is a Friday
    last_week = local(2026, 12, 4, 18, 1)
    assert not schedule.is_due(p, last_week, local(2026, 12, 11, 17, 0))
    assert schedule.is_due(p, last_week, local(2026, 12, 11, 18, 0))
    assert schedule.next_run(p, local(2026, 12, 11, 18, 3), local(2026, 12, 12, 0, 0)) == local(
        2026, 12, 18, 18, 0
    )


@pytest.mark.parametrize(
    ("kw", "text"),
    [
        ({"schedule": "off"}, "Off"),
        ({"schedule": "hourly"}, "Every hour"),
        ({"schedule": "daily", "at": "09:00"}, "Every day at 09:00"),
        ({"schedule": "daily"}, "Every day (24 hours after the last one)"),
        ({"schedule": "weekly", "weekday": "fri", "at": "18:00"}, "Every Friday at 18:00"),
        ({"schedule": "weekly"}, "Every Monday at 00:00"),
        ({"schedule": "custom", "every": "90m"}, "Every 90 minutes"),
        ({"schedule": "custom", "every": "1d"}, "Every day"),
    ],
)
def test_describe(kw: dict[str, str], text: str) -> None:
    assert schedule.describe(policy(**kw)) == text


def test_settings_validation() -> None:
    s = SnapshotSettings(schedule="custom", every=" 6H ", at="9:05")
    assert (s.every, s.at) == ("6h", "09:05")
    assert SnapshotSettings(at=None).at == ""  # type: ignore[arg-type]
    for bad in ({"every": "4m"}, {"every": "6x"}, {"every": "400d"}, {"at": "25:00"}, {"at": "9"}):
        with pytest.raises(ValueError):
            SnapshotSettings(**bad)  # type: ignore[arg-type]


def test_off_is_text_for_schedule_but_false_for_switches(tmp_path: object) -> None:
    """2.2.2: "off" turned snapshots.schedule into False ("Input should be 'off', ...")."""
    from pathlib import Path

    from undo_core.config.settings import SettingsStore

    store = SettingsStore(Path(str(tmp_path)) / "config.json")
    store.set_value("snapshots.schedule", "custom")
    store.set_value("snapshots.schedule", "off")
    assert store.get_value("snapshots.schedule") == "off"
    store.update({"snapshots": {"schedule": "off"}})  # what the app and the TUI send
    assert store.get_value("snapshots.schedule") == "off"
    store.set_value("updates.check", "off")
    assert store.get_value("updates.check") is False
    store.set_value("updates.check", "yes")
    assert store.get_value("updates.check") is True
