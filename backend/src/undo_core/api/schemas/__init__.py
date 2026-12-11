"""Request bodies for the local API. Responses use the models in :mod:`undo_core.domain`."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from undo_core.domain import *  # noqa: F403  (re-export response models)


class AddRootRequest(BaseModel):
    path: str
    scan: bool = True


class UpdateRootRequest(BaseModel):
    enabled: bool


class ScanRequest(BaseModel):
    target: str | int | None = None
    deep: bool = False


class RestoreRequest(BaseModel):
    path: str | None = Field(None, description="Current or historical path of a file or directory")
    version_id: int | None = None
    at: str | None = Field(None, description="ISO time or relative (2h, 3d)")
    before_version_id: int | None = None
    destination: str | None = None
    overwrite: bool = False
    dry_run: bool = False


class RestoreVersionRequest(BaseModel):
    version_id: int
    destination: str | None = None
    overwrite: bool = False
    dry_run: bool = False


class RecoverRequest(BaseModel):
    path: str
    destination: str | None = None
    overwrite: bool = False
    dry_run: bool = False


class CreateSnapshotRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    root: str | int | None = None
    description: str | None = None
    scan: bool = True


class SnapshotRestoreRequest(BaseModel):
    destination: str | None = None
    prefix: str = ""
    overwrite: bool = False
    dry_run: bool = False


class VerifyRequest(BaseModel):
    full: bool = True
    repair: bool = True


class DryRunRequest(BaseModel):
    dry_run: bool = True


class ExportRequest(BaseModel):
    destination: str = Field(
        ...,
        description="An existing folder (the .zip is named after the snapshot or file), "
        "or a full path ending in .zip",
    )
    overwrite: bool = Field(False, description="Replace a .zip that already exists")


class RenameSnapshotRequest(BaseModel):
    name: str | None = Field(None, description="New name (unique within the folder)")
    description: str | None = Field(None, description="New description; empty string clears it")


class ForgetRequest(BaseModel):
    path: str = Field(
        ..., description="A file (current or former path) or a folder inside a tracked root"
    )
    before: str | None = Field(
        None,
        description="Only remove versions older than this (ISO or relative: 30d). Latest is kept.",
    )
    dry_run: bool = False


class DeleteVersionsRequest(BaseModel):
    version_ids: list[int] = Field(..., min_length=1)
    dry_run: bool = False


class MergeWriteRequest(BaseModel):
    path: str
    text: str
    version_id: int
    expected_hash: str | None = Field(
        None, description="current_hash from merge-source; refused if the file changed since"
    )


class MergeDraftRequest(BaseModel):
    path: str
    version_id: int
    text: str
    choices: dict[str, str] = Field(default_factory=dict)
    edited: bool = False


class MergeResolutionRequest(MergeDraftRequest):
    expected_hash: str | None = None


class ExclusionRequest(BaseModel):
    pattern: str
    root: str | int | None = None


class SettingRequest(BaseModel):
    key: str
    value: Any


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorBody
