"""Ownership locking.

* :class:`ProcessLock` - OS-level exclusive lock (``fcntl.flock`` / ``msvcrt.locking``)
  on ``undo.lock``. Held by the daemon for its lifetime and by CLI commands that
  write while no daemon runs. The kernel drops the lock when the process dies,
  so a stale PID file can never block startup. The PID is written to a separate
  info file purely for display.
* :class:`KeyedLocks` - per-file in-process locks so concurrent watcher events
  for one file never produce conflicting captures.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import threading
import time
from collections.abc import Hashable, Iterator
from pathlib import Path
from typing import IO, Any

from undo_core.utils.errors import LockedError

IS_WINDOWS = sys.platform == "win32"

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl


# A probe (is_locked) holds the lock for a moment; retrying this long keeps a real
# acquire that collides with one from failing.
_RETRY_SECONDS = 0.5
_RETRY_STEP = 0.05


def _try_lock(path: Path) -> IO[bytes] | None:
    """Open and lock ``path`` without waiting. Returns the open handle, or None if held."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+b")  # noqa: SIM115 - kept open while locked
    try:
        if sys.platform == "win32":
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def _unlock(handle: IO[bytes]) -> None:
    try:
        if sys.platform == "win32":
            handle.seek(0)
            with contextlib.suppress(OSError):
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    finally:
        handle.close()


class ProcessLock:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._handle: IO[bytes] | None = None
        self._guard = threading.Lock()

    @property
    def held(self) -> bool:
        return self._handle is not None

    def acquire(self, *, purpose: str = "undo") -> None:
        with self._guard:
            if self._handle is not None:
                return
            deadline = time.monotonic() + _RETRY_SECONDS
            handle = _try_lock(self.path)
            while handle is None and time.monotonic() < deadline:
                time.sleep(_RETRY_STEP)
                handle = _try_lock(self.path)
            if handle is None:
                holder = read_lock_owner(self.path)
                raise LockedError(
                    "The Undo data directory is in use by another process"
                    + (f" ({holder.get('purpose')}, pid {holder.get('pid')})" if holder else ""),
                    details={"holder": holder},
                )
            self._handle = handle
            _write_owner(self.path, purpose)

    def release(self) -> None:
        with self._guard:
            if self._handle is None:
                return
            handle, self._handle = self._handle, None
            # Remove the owner file while still holding the lock, so it can never delete the
            # file of the next owner.
            with contextlib.suppress(OSError):
                _owner_path(self.path).unlink()
            _unlock(handle)

    def __enter__(self) -> ProcessLock:
        self.acquire()
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


def _owner_path(lock_path: Path) -> Path:
    return lock_path.with_suffix(".owner")


def _write_owner(lock_path: Path, purpose: str) -> None:
    with contextlib.suppress(OSError):
        _owner_path(lock_path).write_text(
            json.dumps({"pid": os.getpid(), "purpose": purpose}), encoding="utf-8"
        )


def read_lock_owner(lock_path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(_owner_path(lock_path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def is_locked(lock_path: Path) -> bool:
    """True if some process currently holds the lock.

    Takes the lock for an instant and gives it back at once, without touching the owner file.
    A real acquire that collides with the probe retries briefly (``_RETRY_SECONDS``).
    """
    handle = _try_lock(lock_path)
    if handle is None:
        return True
    _unlock(handle)
    return False


class KeyedLocks:
    """Reference-counted per-key re-entrant locks."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._locks: dict[Hashable, tuple[threading.RLock, int]] = {}

    @contextlib.contextmanager
    def hold(self, key: Hashable) -> Iterator[None]:
        with self._guard:
            lock, count = self._locks.get(key, (threading.RLock(), 0))
            self._locks[key] = (lock, count + 1)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()
            with self._guard:
                lock2, count2 = self._locks[key]
                if count2 <= 1:
                    del self._locks[key]
                else:
                    self._locks[key] = (lock2, count2 - 1)

    def active(self) -> int:
        with self._guard:
            return len(self._locks)
