"""Exact prefix matching for path columns.

SQLite's ``LIKE`` (which SQLAlchemy's ``startswith`` uses) ignores ASCII case. Path keys are
already case-folded where the file system ignores case (Windows, macOS), so matching them with
``LIKE`` on Linux also hit folders whose names differ only in case: a prefix query for ``docs/``
returned ``Docs/...`` too, and ``undo forget docs`` deleted ``Docs`` history as well.

``key_prefix`` compares the exact leading characters instead. The range test lets SQLite use the
index on the column; the ``substr`` test makes the match exact.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, func

from undo_core.platform.paths import CASE_INSENSITIVE

_MAX_CHAR = "\U0010ffff"  # sorts after every other character in SQLite's binary collation


def key_prefix(column: Any, prefix: str) -> Any:
    """``column`` starts with ``prefix``, comparing case exactly (for case-folded path keys)."""
    return and_(
        column >= prefix,
        column < prefix + _MAX_CHAR,
        func.substr(column, 1, len(prefix)) == prefix,
    )


def key_under(column: Any, folder_key: str) -> Any:
    """``column`` is ``folder_key`` itself or a path below it."""
    folder_key = folder_key.rstrip("/")
    return (column == folder_key) | key_prefix(column, folder_key + "/")


def relative_prefix(column: Any, prefix: str) -> Any:
    """A prefix test for a column holding paths as written (not case-folded).

    Where the file system ignores case the match ignores case too (``LIKE``); elsewhere it is
    exact.
    """
    if CASE_INSENSITIVE:
        return column.startswith(prefix, autoescape=True)
    return key_prefix(column, prefix)
