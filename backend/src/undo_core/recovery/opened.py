"""Temporary copies of stored versions, written so they can be opened in another app.

``undo open VERSION`` (and *Open* in the TUI and the app) writes the version's content to
``<data dir>/opened/v<version>-<created>-<random>/<file name>`` and the client opens that file
with the system's default app. The copy is read-only, and it is not a restore: the tracked
file is never touched.

Copies are temporary:

* each one is removed :data:`OPENED_KEEP_SECONDS` (1 hour) after it was made: by the daemon's
  maintenance job (every 30 s), and before every new copy is made;
* all of them are removed when the daemon starts and when it stops;
* ``undo open --clean`` removes all of them at once;
* a copy still held open by an app that locks it (common on Windows) is skipped and removed on
  a later pass.

The folder name carries its creation time, so age does not depend on file timestamps.
"""

from __future__ import annotations

import contextlib
import os
import secrets
import shutil
import stat
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from undo_core.config.defaults import OPENED_KEEP_SECONDS
from undo_core.storage.blob_store import BlobStore
from undo_core.utils.atomic import fsync_file

OPENED_DIR = "opened"


def opened_dir(data_dir: Path) -> Path:
    return data_dir / OPENED_DIR


@dataclass(frozen=True)
class ClearResult:
    removed: int  # copies deleted
    in_use: int  # copies kept because an app still holds them; removed on a later pass


def _created(entry: Path) -> float | None:
    """Creation time from a ``v<version>-<created>-<random>`` folder name."""
    parts = entry.name.split("-")
    if len(parts) == 3 and parts[0].startswith("v") and parts[1].isdigit():
        return float(parts[1])
    return None


def _make_writable(func: Callable[..., Any], path: str, _exc: Any) -> None:
    """rmtree error handler: clear the read-only flag (Windows refuses to delete it) and retry."""
    os.chmod(path, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
    func(path)


def _remove(entry: Path) -> bool:
    try:
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry, onexc=_make_writable)
        else:
            with contextlib.suppress(OSError):
                os.chmod(entry, stat.S_IWRITE | stat.S_IREAD)
            entry.unlink()
    except FileNotFoundError:
        return True
    except OSError:
        return False  # still open in an app (Windows locks it): try again later
    return True


def clear_opened(
    data_dir: Path, *, older_than: float | None = None, now: float | None = None
) -> ClearResult:
    """Delete opened copies; with ``older_than`` (seconds), only those at least that old.

    Anything in the folder that is not a copy made by Undo counts as old.
    """
    folder = opened_dir(data_dir)
    if not folder.is_dir():
        return ClearResult(0, 0)
    now = time.time() if now is None else now
    removed = in_use = 0
    for entry in folder.iterdir():
        created = _created(entry)
        if older_than is not None and created is not None and now - created < older_than:
            continue
        if _remove(entry):
            removed += 1
        else:
            in_use += 1
    return ClearResult(removed, in_use)


def _safe_name(name: str) -> str:
    name = Path(name.replace("\\", "/")).name.strip()
    if not name or name in (".", ".."):
        return "content"
    return name


def write_opened(
    data_dir: Path, store: BlobStore, *, version_id: int, digest: str, name: str
) -> tuple[Path, int]:
    """Write the verified content of ``digest`` to a new read-only copy; return (path, size).

    Expired copies are removed first. On any error nothing is left behind.
    """
    clear_opened(data_dir, older_than=OPENED_KEEP_SECONDS)
    folder = opened_dir(data_dir) / f"v{version_id}-{int(time.time())}-{secrets.token_hex(4)}"
    folder.mkdir(parents=True)
    target = folder / _safe_name(name)
    try:
        with store.pin(digest, "open"):
            tmp = folder / ".writing"
            with open(tmp, "wb") as handle:
                size = store.export_to(digest, handle)  # raises if the content fails its hash
                fsync_file(handle)
            os.replace(tmp, target)
        os.chmod(target, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)  # read-only: it's a copy
    except BaseException:
        _remove(folder)
        raise
    return target, size


__all__ = ["OPENED_DIR", "ClearResult", "clear_opened", "opened_dir", "write_opened"]


# Opening a copy of one of these runs it (a script, a program, a shortcut to one), with the
# original's name. The clients ask first. Keep in step with gui/.../util/launch.dart.
RUNS_AS_PROGRAM = frozenset(
    {
        ".bat", ".cmd", ".com", ".cpl", ".exe", ".hta", ".jar", ".js", ".jse", ".lnk", ".msc",
        ".msi", ".msp", ".pif", ".ps1", ".psm1", ".py", ".pyw", ".reg", ".scr", ".sh", ".url",
        ".vbe", ".vbs", ".ws", ".wsf", ".wsh", ".appimage", ".desktop", ".run", ".command",
        ".app", ".pl", ".rb",
    }
)  # fmt: skip


def runs_as_program(name: str) -> bool:
    """True if opening a file with this name would run it rather than show it."""
    return Path(name).suffix.lower() in RUNS_AS_PROGRAM
