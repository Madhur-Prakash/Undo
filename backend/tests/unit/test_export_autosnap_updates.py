"""2.2.0: zip export, automatic snapshots and the update check."""

from __future__ import annotations

import zipfile
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from helpers import write
from undo_core import updates
from undo_core.database.models import Snapshot, Version
from undo_core.service import UndoService
from undo_core.utils.errors import ConflictError, InvalidInputError, NotFoundError
from undo_core.versioning.capture import RootRef

# ------------------------------------------------------------------ export


def test_export_snapshot_writes_every_file(
    service: UndoService, tracked: RootRef, tmp_path: Path
) -> None:
    write(tracked.path / "a.txt", "alpha")
    write(tracked.path / "sub" / "b.txt", "beta")
    snap = service.create_snapshot(name="before", root=tracked.id)
    out = tmp_path / "out"
    out.mkdir()

    result = service.export_snapshot(snap.id, destination=str(out))

    assert Path(result.path) == out / "before.zip"
    assert result.file_count == 2
    with zipfile.ZipFile(result.path) as zf:
        assert sorted(zf.namelist()) == ["a.txt", "sub/b.txt"]
        assert zf.read("sub/b.txt") == b"beta"
    assert not list(out.glob(".undo-export-*")), "no temporary file is left behind"


def test_export_refuses_to_overwrite_unless_asked(
    service: UndoService, tracked: RootRef, tmp_path: Path
) -> None:
    write(tracked.path / "a.txt", "one")
    snap = service.create_snapshot(name="s", root=tracked.id)
    target = tmp_path / "backup.zip"
    service.export_snapshot(snap.id, destination=str(target))
    with pytest.raises(ConflictError):
        service.export_snapshot(snap.id, destination=str(target))
    service.export_snapshot(snap.id, destination=str(target), overwrite=True)


def test_export_destination_checks(service: UndoService, tracked: RootRef, tmp_path: Path) -> None:
    write(tracked.path / "a.txt", "one")
    snap = service.create_snapshot(name="s", root=tracked.id)
    with pytest.raises(InvalidInputError):
        service.export_snapshot(snap.id, destination="relative/dir")
    with pytest.raises(NotFoundError):
        service.export_snapshot(snap.id, destination=str(tmp_path / "missing-folder"))
    with pytest.raises(InvalidInputError):
        service.export_snapshot(snap.id, destination=str(service.ctx.paths.data_dir / "inside.zip"))


def test_export_version(service: UndoService, tracked: RootRef, tmp_path: Path) -> None:
    write(tracked.path / "report.txt", "first")
    service.scan(tracked.id)
    write(tracked.path / "report.txt", "second")
    service.scan(tracked.id)
    history = service.file_history(path=str(tracked.path / "report.txt"))
    oldest = history.versions[-1]

    result = service.export_version(oldest.id, destination=str(tmp_path))

    assert Path(result.path).name == f"report.txt.v{oldest.id}.zip"
    with zipfile.ZipFile(result.path) as zf:
        assert zf.read("report.txt") == b"first"


# ------------------------------------------------------------------ automatic snapshots


def _age_automatic(service: UndoService, hours: float) -> None:
    """Make every automatic snapshot, and every version, look ``hours`` older.

    Versions age too, so a version recorded before a snapshot stays older than it: only a
    change made after the snapshot counts as a change.
    """
    with service.db.write() as s:
        for snap in s.query(Snapshot).filter(Snapshot.automatic.is_(True)):
            snap.created_at = snap.created_at - timedelta(hours=hours)
        for version in s.query(Version):
            version.timestamp = version.timestamp - timedelta(hours=hours)


def test_schedule_off_takes_nothing(service: UndoService, tracked: RootRef) -> None:
    write(tracked.path / "a.txt", "x")
    assert service.run_scheduled_snapshots() == []


def test_automatic_snapshots_due_skip_and_prune(service: UndoService, tracked: RootRef) -> None:
    service.ctx.settings_store.update({"snapshots": {"schedule": "hourly", "keep": 2}})
    write(tracked.path / "a.txt", "1")

    first = service.run_scheduled_snapshots()
    assert len(first) == 1 and first[0].automatic
    assert service.run_scheduled_snapshots() == [], "not due again within the hour"

    _age_automatic(service, 2)
    assert service.run_scheduled_snapshots() == [], "due, but nothing changed"

    for n in range(3):
        write(tracked.path / "a.txt", f"change {n}")
        service.scan(tracked.id)
        _age_automatic(service, 2)
        assert len(service.run_scheduled_snapshots()) == 1

    automatic = [s for s in service.list_snapshots() if s.automatic]
    assert len(automatic) == 2, "pruned down to snapshots.keep"


def test_manual_snapshots_are_never_pruned(service: UndoService, tracked: RootRef) -> None:
    write(tracked.path / "a.txt", "1")
    service.create_snapshot(name="mine", root=tracked.id)
    service.ctx.settings_store.update({"snapshots": {"schedule": "daily", "keep": 1}})
    for n in range(2):
        write(tracked.path / "a.txt", f"v{n}")
        service.scan(tracked.id)
        with service.db.write() as s:
            # Computed in Python: SQLite would store "created_at - interval" as a number.
            for snap in s.query(Snapshot):
                snap.created_at = snap.created_at - timedelta(days=2)
        service.run_scheduled_snapshots()
    names = [s.name for s in service.list_snapshots()]
    assert "mine" in names
    assert sum(1 for s in service.list_snapshots() if s.automatic) == 1


# ------------------------------------------------------------------ updates


@pytest.mark.parametrize(
    ("latest", "current", "newer"),
    [
        ("2.2.1", "2.2.0", True),
        ("2.2.0", "2.2.0", False),
        ("2.2.0", "2.2.0-dev.1", True),
        ("2.1.9", "2.2.0", False),
        ("v3.0.0", "2.9.9", True),
        ("nonsense", "2.2.0", False),
    ],
)
def test_is_newer(latest: str, current: str, newer: bool) -> None:
    assert updates.is_newer(latest, current) is newer


def test_check_update_saves_and_reuses(
    service: UndoService, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def fake_get(url: str, **_: object) -> httpx.Response:
        calls.append(url)
        return httpx.Response(
            200,
            json={"tag_name": "v99.0.0", "html_url": "https://example.invalid/r"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(updates.httpx, "get", fake_get)
    info = service.check_update()
    assert info.latest == "99.0.0" and info.update_available
    assert service.check_update().latest == "99.0.0"
    assert len(calls) == 1, "a check from the last 6 hours is reused"
    service.check_update(force=True)
    assert len(calls) == 2
    status = service.status()
    assert status.update is not None and status.update.update_available

    service.ctx.settings_store.update({"updates": {"check": False}})
    assert service.status().update is None


def test_failed_check_keeps_last_answer(
    service: UndoService, monkeypatch: pytest.MonkeyPatch
) -> None:
    def ok(url: str, **_: object) -> httpx.Response:
        return httpx.Response(200, json={"tag_name": "v99.0.0"}, request=httpx.Request("GET", url))

    def down(url: str, **_: object) -> httpx.Response:
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(updates.httpx, "get", ok)
    service.check_update(force=True)
    monkeypatch.setattr(updates.httpx, "get", down)
    info = service.check_update(force=True)
    assert info.latest == "99.0.0"
    assert info.error and "offline" in info.error
