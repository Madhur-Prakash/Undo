"""Restricting access to the data directory and secrets (API token); file accessibility."""

from __future__ import annotations

import getpass
import os
import stat
import subprocess
from pathlib import Path

from undo_core.platform.paths import IS_WINDOWS
from undo_core.utils.logging import get_logger

log = get_logger(__name__)


def _principal() -> str:
    user = os.environ.get("USERNAME") or getpass.getuser()
    domain = os.environ.get("USERDOMAIN")
    return f"{domain}\\{user}" if domain else user


def _icacls(path: Path, *grants: str) -> bool:
    """Replace the ACL of ``path`` with ``grants`` only (inherited entries removed)."""
    args = ["icacls", str(path), "/inheritance:r"]
    for grant in grants:
        args += ["/grant:r", grant]
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("could not run icacls", extra={"path": str(path), "error": str(exc)})
        return False
    if result.returncode != 0:
        log.warning(
            "icacls could not restrict access",
            extra={"path": str(path), "stderr": result.stderr.strip()},
        )
        return False
    return True


def secure_file(path: Path) -> bool:
    """Make ``path`` readable/writable only by the current user. Returns True on success."""
    if not IS_WINDOWS:
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
            return True
        except OSError as exc:
            log.warning("could not chmod secret file", extra={"path": str(path), "error": str(exc)})
            return False
    return _icacls(path, f"{_principal()}:F")


def secure_dir(path: Path) -> bool:
    """Make the data directory private to the current user. Returns True on success.

    Windows: ``%LOCALAPPDATA%\\Undo`` is private already, but a folder chosen elsewhere
    (``D:\\Undo``) would keep its parent's permissions, letting other users of the computer
    read every stored file (compressed, not encrypted). The folder gets an ACL for the current
    user and SYSTEM only (SYSTEM: the machine-wide service, backup and antivirus tools), which
    files inside inherit.
    """
    if not IS_WINDOWS:
        try:
            os.chmod(path, stat.S_IRWXU)
            return True
        except OSError as exc:
            log.warning("could not chmod data dir", extra={"path": str(path), "error": str(exc)})
            return False
    return _icacls(path, f"{_principal()}:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F")


def describe_permissions(path: Path) -> str:
    try:
        st = path.stat()
    except OSError as exc:
        return f"unavailable ({exc.strerror})"
    if IS_WINDOWS:
        return "ACL (see icacls)"
    return oct(stat.S_IMODE(st.st_mode))


def can_read(path: Path) -> bool:
    return os.access(path, os.R_OK)
