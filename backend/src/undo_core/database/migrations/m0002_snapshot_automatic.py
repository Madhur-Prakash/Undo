"""Mark snapshots taken automatically (snapshots.schedule), so only those are pruned.

A data directory created by this version already has the column: m0001 builds the tables from
the current models. Older ones get it here, with every existing snapshot marked manual.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import text


def upgrade(conn: Any) -> None:
    columns = {row[1] for row in conn.execute(text("PRAGMA table_info(snapshots)"))}
    if "automatic" not in columns:
        conn.execute(text("ALTER TABLE snapshots ADD COLUMN automatic BOOLEAN NOT NULL DEFAULT 0"))
