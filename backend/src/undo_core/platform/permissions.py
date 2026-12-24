"""Restricting access to the data directory and secrets (API token); file accessibility."""

from __future__ import annotations

import contextlib
import getpass
import os
import stat
import subprocess
from pathlib import Path

from undo_core.platform.paths import IS_WINDOWS
from undo_core.utils.logging import get_logger

log = get_logger(__name__)


def _current_user_sid() -> str | None:
    """The SID of the account this process runs as (``S-1-5-21-...``), or None."""
    import ctypes
    from ctypes import wintypes as wt

    # WinDLL is only present on Windows; this helper is used by the Windows ACL path.
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel32.GetCurrentProcess.restype = wt.HANDLE
    advapi32.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [
        wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD),
    ]  # fmt: skip
    advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.LPWSTR)]
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    token_query, token_user = 0x0008, 1
    token = wt.HANDLE()
    if not advapi32.OpenProcessToken(
        kernel32.GetCurrentProcess(), token_query, ctypes.byref(token)
    ):
        return None
    try:
        size = wt.DWORD()
        advapi32.GetTokenInformation(token, token_user, None, 0, ctypes.byref(size))
        buf = ctypes.create_string_buffer(size.value)
        if not advapi32.GetTokenInformation(token, token_user, buf, size, ctypes.byref(size)):
            return None
        sid_ptr = ctypes.c_void_p.from_buffer(buf).value  # TOKEN_USER.User.Sid
        text = wt.LPWSTR()
        if not advapi32.ConvertSidToStringSidW(sid_ptr, ctypes.byref(text)):
            return None
        try:
            return text.value
        finally:
            kernel32.LocalFree(text)
    finally:
        kernel32.CloseHandle(token)


def _principal() -> str:
    """Who gets access, for icacls: the account's SID when it can be read.

    A SID always resolves; a ``DOMAIN\\user`` name built from USERDOMAIN and USERNAME may not
    (Microsoft and Azure AD accounts), which made restricting the data directory fail.
    """
    try:
        sid = _current_user_sid()
    except (OSError, AttributeError, ValueError):
        sid = None
    if sid:
        return f"*{sid}"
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


SECURED_MARKER = ".secured"


def secure_dir_once(path: Path) -> None:
    """Restrict the data directory if this version has not done it yet.

    ``undo setup`` (which the installer runs) always restricts it. This covers a data directory
    set up by an older version and never set up again, for example by a CLI-only user: the
    daemon does it once at its next start. Only once, because on Windows the new ACL is applied
    to every stored file, which takes a while on a big store.
    """
    marker = path / SECURED_MARKER
    if marker.exists():
        return
    if secure_dir(path):
        with contextlib.suppress(OSError):
            marker.write_text("1", encoding="utf-8")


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
