from __future__ import annotations

from fastapi import APIRouter, Depends

from undo_core.api.dependencies import get_service
from undo_core.api.schemas import (
    CreateSnapshotRequest,
    ExportRequest,
    RenameSnapshotRequest,
    SnapshotRestoreRequest,
)
from undo_core.domain import (
    ExportResult,
    RestoreResult,
    SnapshotDetail,
    SnapshotDiff,
    SnapshotInfo,
    SnapshotSchedule,
)
from undo_core.service import UndoService

router = APIRouter(tags=["snapshots"])


@router.get("/snapshots", response_model=list[SnapshotInfo])
def list_snapshots(
    root: str | None = None, service: UndoService = Depends(get_service)
) -> list[SnapshotInfo]:
    return service.list_snapshots(root=root)


@router.post("/snapshots", response_model=SnapshotInfo, status_code=201)
def create_snapshot(
    body: CreateSnapshotRequest, service: UndoService = Depends(get_service)
) -> SnapshotInfo:
    return service.create_snapshot(
        name=body.name, root=body.root, description=body.description, scan=body.scan
    )


@router.get("/snapshots/schedule", response_model=SnapshotSchedule)
def snapshot_schedule(service: UndoService = Depends(get_service)) -> SnapshotSchedule:
    """The automatic-snapshot schedule in words, and when the next one is due."""
    return service.snapshot_schedule()


@router.get("/snapshots/{a}/diff/{b}", response_model=SnapshotDiff)
def diff_snapshots(a: str, b: str, service: UndoService = Depends(get_service)) -> SnapshotDiff:
    return service.diff_snapshots(a, b)


@router.get("/snapshots/{ref}", response_model=SnapshotDetail)
def get_snapshot(ref: str, service: UndoService = Depends(get_service)) -> SnapshotDetail:
    return service.get_snapshot(ref)


@router.post("/snapshots/{ref}/restore", response_model=RestoreResult)
def restore_snapshot(
    ref: str, body: SnapshotRestoreRequest, service: UndoService = Depends(get_service)
) -> RestoreResult:
    return service.restore_snapshot(
        ref,
        destination=body.destination,
        prefix=body.prefix,
        overwrite=body.overwrite,
        dry_run=body.dry_run,
    )


@router.post("/snapshots/{ref}/export", response_model=ExportResult)
def export_snapshot(
    ref: str, body: ExportRequest, service: UndoService = Depends(get_service)
) -> ExportResult:
    """Write every file of the snapshot into a .zip (checked against its hash)."""
    return service.export_snapshot(ref, destination=body.destination, overwrite=body.overwrite)


@router.patch("/snapshots/{ref}", response_model=SnapshotInfo)
def rename_snapshot(
    ref: str, body: RenameSnapshotRequest, service: UndoService = Depends(get_service)
) -> SnapshotInfo:
    """Rename a snapshot and/or change its description."""
    return service.rename_snapshot(ref, name=body.name, description=body.description)


@router.delete("/snapshots/{ref}", response_model=SnapshotInfo)
def delete_snapshot(ref: str, service: UndoService = Depends(get_service)) -> SnapshotInfo:
    return service.delete_snapshot(ref)
