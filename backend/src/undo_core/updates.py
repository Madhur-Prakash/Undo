"""Check GitHub for a newer Undo release.

Only the public "latest release" endpoint is asked; nothing about the user's files or settings
is sent. The daemon checks at most every CHECK_INTERVAL_SECONDS (when updates.check is on) and
keeps the answer in the database, so `undo status` and the app read it without going online.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

import httpx

from undo_core import __version__
from undo_core.domain import UpdateInfo

RELEASES_API = "https://api.github.com/repos/Madhur-Prakash/Undo/releases/latest"
RELEASES_PAGE = "https://github.com/Madhur-Prakash/Undo/releases"
CHECK_INTERVAL_SECONDS = 6 * 3600
META_KEY = "update_check"

_VERSION = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(.*)$")


def version_key(version: str) -> tuple[int, int, int, int] | None:
    """Sortable key: 2.2.0 > 2.2.0-dev.1 > 2.1.9. None if it is not a version number."""
    match = _VERSION.match(version.strip())
    if not match:
        return None
    major, minor, patch, rest = match.groups()
    # A pre-release ("-dev.1", ".dev1", "-rc.1") sorts before the release itself.
    return int(major), int(minor), int(patch), 0 if rest else 1


def is_newer(latest: str, current: str) -> bool:
    a, b = version_key(latest), version_key(current)
    return a is not None and b is not None and a > b


def fetch_latest(timeout: float = 10.0) -> UpdateInfo:
    """Ask GitHub now. Never raises: a failure is reported in ``error``."""
    now = datetime.now(UTC)
    try:
        resp = httpx.get(
            RELEASES_API,
            timeout=timeout,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"undo/{__version__}",
            },
            follow_redirects=True,
        )
        if resp.status_code == 404:
            return UpdateInfo(current=__version__, checked_at=now, error="no release published")
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        tag = str(data.get("tag_name") or "")
        latest = tag[1:] if tag.startswith("v") else tag
        if version_key(latest) is None:
            return UpdateInfo(current=__version__, checked_at=now, error=f"unexpected tag {tag!r}")
        return UpdateInfo(
            current=__version__,
            latest=latest,
            update_available=is_newer(latest, __version__),
            url=str(data.get("html_url") or RELEASES_PAGE),
            checked_at=now,
        )
    except (httpx.HTTPError, ValueError) as exc:
        return UpdateInfo(current=__version__, checked_at=now, error=str(exc) or type(exc).__name__)


def from_saved(saved: Any) -> UpdateInfo | None:
    """The saved result, re-compared with this version (Undo may have been updated since)."""
    if not isinstance(saved, dict):
        return None
    try:
        info = UpdateInfo.model_validate({**saved, "current": __version__})
    except ValueError:
        return None
    info.update_available = bool(info.latest) and is_newer(info.latest or "", __version__)
    return info
