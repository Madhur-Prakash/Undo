"""Export a snapshot or a single version as a .zip file.

Every file is read from the blob store and checked against its hash while it is written; a
mismatch stops the export and leaves no .zip behind. The archive is written to a temporary file
next to the destination and renamed into place only when it is complete, so a half-written
.zip never appears under the final name.
"""

from __future__ import annotations

import contextlib
import os
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from undo_core.platform.paths import is_within
from undo_core.storage.blob_store import BlobStore
from undo_core.storage.content_addressing import new_hasher
from undo_core.utils.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    StorageIntegrityError,
)

# Characters Windows does not allow in file names (and "/" everywhere), plus control characters.
_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_ZIP_MIN_TIME = (1980, 1, 1, 0, 0, 0)  # the earliest time a .zip entry can hold


@dataclass(frozen=True)
class ExportEntry:
    relative_path: str  # path inside the .zip, "/"-separated
    blob_hash: str
    size: int
    modified: datetime | None = None  # local time stamped on the entry


def safe_file_name(name: str, fallback: str = "export") -> str:
    """A name usable as a file name on Windows, macOS and Linux."""
    cleaned = _UNSAFE.sub("_", name).strip().strip(".")
    return cleaned or fallback


def resolve_destination(
    destination: str, default_name: str, *, data_dir: Path, overwrite: bool
) -> Path:
    """The .zip to write: ``destination`` itself if it ends in .zip, else a file inside it.

    A folder must exist already. The data directory is refused, so an export never mixes
    with Undo's own files.
    """
    if not destination.strip():
        raise InvalidInputError("Give a folder or a .zip file name to export to")
    target = Path(destination).expanduser()
    if not target.is_absolute():
        raise InvalidInputError(f"Give an absolute path to export to, not {destination!r}")
    if target.suffix.lower() != ".zip":
        if not target.is_dir():
            raise NotFoundError(
                f"{target} is not a folder. Give an existing folder, or a file name ending in .zip"
            )
        target = target / f"{safe_file_name(default_name)}.zip"
    if not target.parent.is_dir():
        raise NotFoundError(f"The folder {target.parent} does not exist")
    if is_within(target, data_dir):
        raise InvalidInputError(f"Export somewhere outside Undo's data directory ({data_dir})")
    if target.exists() and not overwrite:
        raise ConflictError(f"{target} already exists; choose another name or overwrite it")
    return target


def _zip_time(value: datetime | None) -> tuple[int, int, int, int, int, int]:
    if value is None:
        return _ZIP_MIN_TIME
    local = value.astimezone() if value.tzinfo else value
    stamp = (local.year, local.month, local.day, local.hour, local.minute, local.second)
    return max(stamp, _ZIP_MIN_TIME)


def write_zip(store: BlobStore, entries: list[ExportEntry], target: Path) -> int:
    """Write ``entries`` into ``target`` (verified, atomic). Returns the size of the .zip."""
    if not entries:
        raise InvalidInputError("There is nothing to export: no files with stored content")
    temp = target.with_name(f".undo-export-{os.getpid()}-{target.name}.tmp")
    try:
        with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            for entry in entries:
                info = zipfile.ZipInfo(entry.relative_path, date_time=_zip_time(entry.modified))
                info.compress_type = zipfile.ZIP_DEFLATED
                hasher = new_hasher()
                with zf.open(info, "w", force_zip64=entry.size > 2**31) as out:
                    for block in store.iter_content(entry.blob_hash):
                        hasher.update(block)
                        out.write(block)
                if hasher.hexdigest() != entry.blob_hash:
                    raise StorageIntegrityError(
                        f"Stored content of {entry.relative_path} failed verification; "
                        "run `undo storage verify`"
                    )
        os.replace(temp, target)
    except BaseException:
        with contextlib.suppress(OSError):
            temp.unlink()
        raise
    return target.stat().st_size
