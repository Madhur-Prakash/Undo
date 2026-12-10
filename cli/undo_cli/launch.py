"""Open a file with the system's default app (used by `undo open` and the TUI)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys


def can_launch() -> bool:
    """False where no desktop is available (e.g. a Linux server over SSH)."""
    if sys.platform in ("win32", "darwin"):
        return True
    has_display = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return has_display and _linux_opener() is not None


def _linux_opener() -> list[str] | None:
    if shutil.which("xdg-open"):
        return ["xdg-open"]
    if shutil.which("gio"):
        return ["gio", "open"]
    return None


def launch(path: str) -> str | None:
    """Open ``path`` in its default app. Returns None on success, else why it was not opened."""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
            return None
        if sys.platform == "darwin":
            command = ["open"]
        else:
            if not can_launch():
                return "no desktop session to open it in"
            command = _linux_opener() or []
        subprocess.Popen(
            [*command, path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        return str(exc)
    return None
