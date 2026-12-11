"""Export a snapshot or a version as a .zip (snapshots `e`, file history `e`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from textual.app import App
from undo_core.utils.errors import ConflictError, UndoError

from undo_cli.output.render import size
from undo_cli.tui.widgets.common import ConfirmModal, PromptModal, typed_path


def default_export_dir() -> str:
    """Downloads if there is one, else the home folder."""
    downloads = Path.home() / "Downloads"
    return str(downloads if downloads.is_dir() else Path.home())


def start_export(app: App[Any], op: str, args: dict[str, Any], title: str) -> None:
    """Ask where to write the .zip, then write it in a worker thread."""

    def done(values: dict[str, str] | None) -> None:
        if values and values["to"].strip():
            destination = typed_path(values["to"])
            _run(app, op, {**args, "destination": destination}, overwrite=False)

    app.push_screen(
        PromptModal(
            title,
            [
                (
                    "to",
                    "Export to: an existing folder (the .zip is named for you), "
                    "or a full path ending in .zip",
                    default_export_dir(),
                )
            ],
            "Export",
        ),
        done,
    )


def _run(app: App[Any], op: str, args: dict[str, Any], *, overwrite: bool) -> None:
    def work() -> None:
        app.call_from_thread(app.notify, "Writing the .zip ...")
        try:
            r = app.backend.call(op, overwrite=overwrite, **args)  # type: ignore[attr-defined]
        except ConflictError as exc:
            app.call_from_thread(_ask_overwrite, app, op, args, exc.message)
            return
        except UndoError as exc:
            app.call_from_thread(app.notify, exc.message, severity="error")
            return
        app.call_from_thread(
            app.notify,
            f"Exported {r['file_count']} file(s), {size(r['total_size'])} "
            f"({size(r['zip_size'])} zipped) to {r['path']}",
            timeout=12,
        )

    app.run_worker(work, thread=True, group="export")


def _ask_overwrite(app: App[Any], op: str, args: dict[str, Any], message: str) -> None:
    def done(ok: bool | None) -> None:
        if ok:
            _run(app, op, args, overwrite=True)

    app.push_screen(ConfirmModal(f"{message}\n\nOverwrite it?", "Overwrite", "warning"), done)
