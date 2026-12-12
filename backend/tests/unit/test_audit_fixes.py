"""Regression tests for the fixes from the security and bug audit."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from helpers import write
from sqlalchemy import Column, Integer, MetaData, String, Table, create_engine, insert, select
from undo_core.daemon.locking import ProcessLock, _owner_path, is_locked
from undo_core.database.prefix import key_prefix, key_under
from undo_core.recovery.opened import runs_as_program
from undo_core.service import UndoService
from undo_core.versioning.capture import RootRef
from undo_core.versioning.retention import _local_day


# ------------------------------------------------------------------ exact prefixes
@pytest.fixture
def paths_table() -> tuple[Table, object]:
    engine = create_engine("sqlite://")
    meta = MetaData()
    table = Table("t", meta, Column("id", Integer, primary_key=True), Column("k", String))
    meta.create_all(engine)
    with engine.begin() as c:
        c.execute(
            insert(table),
            [{"k": k} for k in ("docs", "docs/x.txt", "Docs/y.txt", "docs_old/z.txt", "d%cs/q")],
        )
    return table, engine


def _keys(engine: object, table: Table, clause: object) -> list[str]:
    with engine.connect() as c:  # type: ignore[attr-defined]
        return sorted(c.scalars(select(table.c.k).where(clause)))


def test_key_prefix_respects_case(paths_table: tuple[Table, object]) -> None:
    table, engine = paths_table
    # SQLite's LIKE would also return "Docs/y.txt".
    assert _keys(engine, table, key_prefix(table.c.k, "docs/")) == ["docs/x.txt"]
    assert _keys(engine, table, key_under(table.c.k, "docs")) == ["docs", "docs/x.txt"]


def test_key_prefix_treats_wildcards_literally(paths_table: tuple[Table, object]) -> None:
    table, engine = paths_table
    assert _keys(engine, table, key_prefix(table.c.k, "d%cs/")) == ["d%cs/q"]
    assert _keys(engine, table, key_prefix(table.c.k, "d_cs/")) == []


# ------------------------------------------------------------------ folder restore
@pytest.mark.skipif(sys.platform.startswith("linux"), reason="case-insensitive file systems")
def test_folder_restore_typed_in_other_case(
    service: UndoService, tracked: RootRef, tmp_path: Path
) -> None:
    write(tracked.path / "src" / "a.txt", "alpha")
    service.scan(tracked.id)
    out = tmp_path / "out"
    service.restore(str(tracked.path / "SRC"), destination=str(out))
    assert (out / "a.txt").read_text(encoding="utf-8") == "alpha"
    assert not (out / "src").exists()


# ------------------------------------------------------------------ locks
def test_probe_leaves_owner_file_alone(tmp_path: Path) -> None:
    lock_path = tmp_path / "undo.lock"
    owner = ProcessLock(lock_path)
    owner.acquire(purpose="daemon")
    try:
        assert is_locked(lock_path)
        assert _owner_path(lock_path).exists()
    finally:
        owner.release()
    assert not is_locked(lock_path)
    _owner_path(lock_path).write_text('{"pid": 1, "purpose": "x"}', encoding="utf-8")
    assert not is_locked(lock_path)
    assert _owner_path(lock_path).exists(), "a probe never deletes the owner file"


def test_lock_can_be_taken_again_after_release(tmp_path: Path) -> None:
    lock = ProcessLock(tmp_path / "undo.lock")
    for _ in range(3):
        lock.acquire()
        assert lock.held
        lock.release()
        assert not lock.held


# ------------------------------------------------------------------ retention
def test_retention_keeps_a_deletion_marker_with_older_versions(
    service: UndoService, tracked: RootRef
) -> None:
    from undo_core.config.settings import RetentionSettings
    from undo_core.database.models import Version
    from undo_core.versioning.retention import plan_retention

    f = tracked.path / "a.txt"
    write(f, "1")
    service.scan(tracked.id)
    write(f, "2")
    service.scan(tracked.id)
    service.create_snapshot(name="keep v2", root=tracked.id)  # protects version "2"
    f.unlink()
    service.scan(tracked.id)  # deletion marker
    write(f, "3")
    service.scan(tracked.id)
    with service.db.write() as s:
        versions = list(s.query(Version).order_by(Version.id))
        for v in versions[:-1]:
            v.timestamp = v.timestamp - timedelta(days=100)
        marker = next(v.id for v in versions if v.operation == "DELETE")
        first = versions[0].id
    with service.db.read() as s:
        plan = plan_retention(s, RetentionSettings(keep_all=False, keep_days=60))
    assert first in plan.remove
    assert marker not in plan.remove, "a restore to before '3' must still see the deletion"


def test_local_day_uses_local_time() -> None:
    stamp = datetime(2026, 6, 1, 23, 30)  # naive UTC, as stored
    from datetime import UTC

    assert _local_day(stamp) == stamp.replace(tzinfo=UTC).astimezone().date()


# ------------------------------------------------------------------ open
@pytest.mark.parametrize(
    ("name", "runs"),
    [("run.bat", True), ("x.PS1", True), ("a.lnk", True), ("photo.jpg", False), ("notes", False)],
)
def test_runs_as_program(name: str, runs: bool) -> None:
    assert runs_as_program(name) is runs


# ------------------------------------------------------------------ docs token
def test_docs_need_the_token_and_drop_it_from_the_url() -> None:
    from fastapi.testclient import TestClient
    from undo_core.api.app import DOCS_COOKIE, create_app

    client = TestClient(create_app(None, token="secret"))  # type: ignore[arg-type]
    assert client.get("/api/v1/ping").json() == {"app": "undo"}
    assert client.get("/api/v1/docs").status_code == 401
    assert client.get("/api/v1/openapi.json").status_code == 401
    assert client.get("/api/v1/docs?token=wrong", follow_redirects=False).status_code == 401
    r = client.get("/api/v1/docs?token=secret", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/api/v1/docs"
    cookie = r.headers["set-cookie"]
    assert "secret" not in cookie, "the cookie holds a session id, never the token"
    assert "Path=/api/v1/docs" in cookie and "HttpOnly" in cookie
    assert client.cookies.get(DOCS_COOKIE) not in (None, "secret")
    assert client.get("/api/v1/docs").status_code == 200  # the session cookie now
    assert client.get("/api/v1/docs/openapi.json").status_code == 200
    assert client.get("/api/v1/status").status_code == 401, "the cookie opens only the docs"
    headers = {"Authorization": "Bearer secret"}
    assert client.get("/api/v1/openapi.json", headers=headers).status_code == 200


# ------------------------------------------------------------------ snapshot names
def test_automatic_snapshots_in_the_same_minute_get_a_counter(
    service: UndoService, tracked: RootRef
) -> None:
    write(tracked.path / "a.txt", "1")
    names = []
    for n in range(3):
        write(tracked.path / "a.txt", f"v{n}")
        service.scan(tracked.id)
        names.append(service._take_automatic_snapshot(tracked.id, "Hourly").name)
    assert len(set(names)) == 3
    assert names[1].startswith(names[0]) or names[1].endswith(")")
