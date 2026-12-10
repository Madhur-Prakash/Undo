"""`undo open`: temporary read-only copies of versions, and their cleanup."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from helpers import write
from undo_core.config.defaults import OPENED_KEEP_SECONDS
from undo_core.recovery.opened import clear_opened, opened_dir
from undo_core.service import UndoService
from undo_core.utils.errors import InvalidInputError
from undo_core.versioning.capture import RootRef


def _versions(service: UndoService, path: Path) -> list[int]:
    return [v.id for v in service.file_history(path=str(path)).versions]  # newest first


def test_open_writes_a_read_only_copy_and_leaves_the_file_alone(
    service: UndoService, tracked: RootRef
) -> None:
    doc = write(tracked.path / "clip.bin", b"\x00\x01binary v1")
    service.scan()
    write(doc, b"\x00\x01binary v2")
    service.scan()
    old = _versions(service, doc)[-1]

    opened = service.open_version(old)
    copy = Path(opened.path)
    assert copy.name == "clip.bin"  # same name, so the right app opens it
    assert copy.read_bytes() == b"\x00\x01binary v1"
    assert opened.size == len(b"\x00\x01binary v1")
    assert copy.parent.parent == opened_dir(service.ctx.paths.data_dir)
    assert not os.access(copy, os.W_OK)  # read-only
    assert doc.read_bytes() == b"\x00\x01binary v2"  # the tracked file is untouched
    assert len(_versions(service, doc)) == 2  # opening records nothing


def test_open_refuses_a_deletion_marker(service: UndoService, tracked: RootRef) -> None:
    doc = write(tracked.path / "gone.txt", "x")
    service.scan()
    doc.unlink()
    service.scan()
    with pytest.raises(InvalidInputError):
        service.open_version(_versions(service, doc)[0])
    assert not any(opened_dir(service.ctx.paths.data_dir).glob("*"))


def test_clear_removes_everything_including_read_only_copies(
    service: UndoService, tracked: RootRef
) -> None:
    doc = write(tracked.path / "a.txt", "a")
    service.scan()
    vid = _versions(service, doc)[0]
    service.open_version(vid)
    service.open_version(vid)
    folder = opened_dir(service.ctx.paths.data_dir)
    (folder / "stray-file").write_text("not made by undo")

    result = service.clear_opened()
    assert result.removed == 3 and result.in_use == 0
    assert list(folder.iterdir()) == []


def test_expired_only_keeps_recent_copies(service: UndoService, tracked: RootRef) -> None:
    doc = write(tracked.path / "a.txt", "a")
    service.scan()
    recent = Path(service.open_version(_versions(service, doc)[0]).path).parent
    data_dir = service.ctx.paths.data_dir

    assert clear_opened(data_dir, older_than=OPENED_KEEP_SECONDS).removed == 0
    assert recent.exists()
    later = time.time() + OPENED_KEEP_SECONDS + 1
    assert clear_opened(data_dir, older_than=OPENED_KEEP_SECONDS, now=later).removed == 1
    assert not recent.exists()


def test_a_new_copy_removes_expired_ones(service: UndoService, tracked: RootRef) -> None:
    doc = write(tracked.path / "a.txt", "a")
    service.scan()
    folder = opened_dir(service.ctx.paths.data_dir)
    stale = folder / f"v1-{int(time.time()) - OPENED_KEEP_SECONDS - 60}-deadbeef"
    stale.mkdir(parents=True)
    (stale / "a.txt").write_text("old copy")

    service.open_version(_versions(service, doc)[0])
    assert not stale.exists()
    assert len(list(folder.iterdir())) == 1
