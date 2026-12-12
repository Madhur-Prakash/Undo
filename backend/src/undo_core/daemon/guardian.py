"""Keep the daemon running: start it, and start it again when it ends.

``undo-daemon --guard`` (any OS) and ``undo-daemon --tray`` (Windows: the same, with an Undo
icon in the system tray) run a small supervisor beside the daemon:

* every CHECK_SECONDS it asks whether the daemon answers; if not, it starts it;
* Windows can end background processes during sleep (Modern Standby) or when they are ended in
  Task Manager. The guardian brings the daemon back within seconds of waking up;
* a daemon the user stopped on purpose (``undo stop``, *Stop daemon*) stays stopped until it is
  started again (see :mod:`undo_core.daemon.uptime`);
* only one guardian runs per data directory (an OS lock on ``guard.lock``);
* a daemon that keeps failing (it cannot start, or ends within STABLE_SECONDS of starting, for
  example because of a broken setting) is retried less and less often: after 30 s, 1 min,
  2 min, and so on up to MAX_BACKOFF_SECONDS. Starting it from the tray retries at once.

On Linux the systemd unit already restarts a daemon that fails (``Restart=on-failure``); the
guardian is for setups without systemd.
"""

from __future__ import annotations

import logging
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from undo_core.daemon import uptime
from undo_core.daemon.lifecycle import discover, start_background, stop_daemon
from undo_core.daemon.locking import ProcessLock, is_locked
from undo_core.platform.paths import UndoPaths
from undo_core.utils.errors import LockedError, UndoError

CHECK_SECONDS = 15
GUARD_LOCK = "guard.lock"
# A daemon that ran this long counts as started properly; ending sooner counts as a failure.
STABLE_SECONDS = 120
FIRST_BACKOFF_SECONDS = 30
MAX_BACKOFF_SECONDS = 30 * 60

log = logging.getLogger("undo.guardian")


def guard_lock_path(paths: UndoPaths) -> Path:
    return paths.data_dir / GUARD_LOCK


def guardian_running(paths: UndoPaths) -> bool:
    """True if a guardian (or tray) holds this data directory's guard lock."""
    return guard_lock_path(paths).exists() and is_locked(guard_lock_path(paths))


class Guardian:
    """What the tray and the headless guardian share: the daemon's state, start and stop."""

    def __init__(self, paths: UndoPaths) -> None:
        self.paths = paths
        self.state = "checking"  # running | stopped (by the user) | starting | error | waiting
        self.last_error: str | None = None
        self.restarts = 0
        self.failures = 0  # failed or short-lived starts in a row
        self._started_at: float | None = None  # monotonic time of our last successful start
        self._next_try = 0.0  # monotonic time before which no automatic start is tried
        self._busy = threading.Lock()
        # A new guardian (sign-in, an install) means "keep it running": forget an old stop.
        uptime.clear_user_stopped(paths.data_dir)

    def check(self) -> str:
        """Start the daemon if it should run and does not answer. Returns the new state."""
        if not self._busy.acquire(blocking=False):
            return self.state  # a start or stop is already in progress
        try:
            now = time.monotonic()
            if discover(self.paths) is not None:
                self.state, self.last_error = "running", None
                if self._started_at is not None and now - self._started_at >= STABLE_SECONDS:
                    self.failures, self._started_at = 0, None  # it stayed up: all is well
            elif uptime.user_stopped(self.paths.data_dir):
                self.state = "stopped"
            elif is_locked(self.paths.lock_path):
                self.state = "starting"  # starting up, or an `undo` command holds the lock
            else:
                if self._started_at is not None and now - self._started_at < STABLE_SECONDS:
                    self._failed(f"the daemon ended {int(now - self._started_at)} s after starting")
                if now < self._next_try:
                    self.state = "waiting"
                else:
                    self._start(reason="not running")
            return self.state
        finally:
            self._busy.release()

    def _failed(self, why: str) -> None:
        """Count a failed start and push the next automatic try further out."""
        self.failures += 1
        self._started_at = None
        delay = min(FIRST_BACKOFF_SECONDS * 2 ** (self.failures - 1), MAX_BACKOFF_SECONDS)
        self._next_try = time.monotonic() + delay
        self.last_error = why
        log.error(f"{why}; failed {self.failures} time(s) in a row, next try in {delay} s")

    @property
    def retry_in(self) -> int:
        """Seconds until the next automatic start, while waiting after failures."""
        return max(int(self._next_try - time.monotonic()), 0)

    def _start(self, *, reason: str) -> None:
        self.state = "starting"
        try:
            info = start_background(self.paths, timeout=60)
        except UndoError as exc:
            self.state = "error"
            self._failed(f"could not start the daemon: {exc.message}")
            return
        self.restarts += 1
        self._started_at = time.monotonic()
        self.state, self.last_error = "running", None
        log.info(f"started the daemon ({reason}), pid {info.pid}")

    def start(self) -> str:
        """Start on request (tray menu): also clears a previous stop."""
        with self._busy:
            uptime.clear_user_stopped(self.paths.data_dir)
            self.failures, self._next_try = 0, 0.0  # asked for: try at once
            if discover(self.paths) is None:
                self._start(reason="started from the tray")
            else:
                self.state = "running"
        return self.state

    def stop(self) -> str:
        """Stop on request (tray menu). The daemon marks it as stopped by the user."""
        with self._busy:
            try:
                stop_daemon(self.paths)
            except UndoError as exc:
                self.last_error = exc.message
                log.error(f"could not stop the daemon: {exc.message}")
            uptime.mark_user_stopped(self.paths.data_dir)  # also if it was not running
            self.state = "stopped"
            log.info("daemon stopped from the tray")
        return self.state

    def restart(self) -> str:
        self.stop()
        return self.start()


def _setup_log(paths: UndoPaths) -> None:
    paths.logs_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        paths.logs_dir / "guardian.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def run_guardian(data_dir: str | Path | None, *, tray: bool) -> int:
    paths = UndoPaths.resolve(data_dir)
    if not paths.is_initialized():
        print(f"undo-daemon: Undo is not set up in {paths.data_dir}; run `undo setup`")
        return 3
    lock = ProcessLock(guard_lock_path(paths))
    try:
        lock.acquire(purpose="guardian")
    except LockedError:
        return 0  # one is already running for this data directory: nothing to do
    _setup_log(paths)
    guardian = Guardian(paths)
    log.info("guardian started" + (" with tray icon" if tray else ""))
    try:
        import sys

        if tray and sys.platform == "win32":
            from undo_core.platform.tray_windows import run_tray

            return run_tray(guardian)
        return _run_headless(guardian)
    finally:
        log.info("guardian stopped")
        lock.release()


def _run_headless(guardian: Guardian) -> int:
    """Check every CHECK_SECONDS; a jump in the wall clock means the computer slept."""
    try:
        while True:
            wall, mono = time.time(), time.monotonic()
            guardian.check()
            time.sleep(CHECK_SECONDS)
            slept = (time.time() - wall) - (time.monotonic() - mono)
            if slept > CHECK_SECONDS:
                log.info(f"woke up after about {int(slept)} s")
    except KeyboardInterrupt:
        return 0
