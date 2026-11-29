"""Tracked roots: add, scan, pause/resume, skipped files, delete history, remove (deinit)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from rich.table import Table
from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, DataTable, Label
from undo_core.utils.errors import UndoError

from undo_cli.output.render import when
from undo_cli.tui.screens.forget import start_forget
from undo_cli.tui.widgets.common import ConfirmModal, DataPane, PromptModal


class RootsPane(DataPane):
    DEFAULT_CSS = """
    RootsPane Horizontal { height: 3; }
    RootsPane DataTable { height: 1fr; }
    """
    BINDINGS = [
        ("a", "add", "Add root"),
        ("s", "scan", "Scan"),
        ("e", "toggle_root", "Pause/resume"),
        ("X", "deinit", "Remove (deinit)"),
        ("f", "forget", "Delete history"),
        ("k", "skipped", "Skipped files"),
    ]

    def compose(self) -> ComposeResult:
        yield Label(
            "[bold]Tracked roots[/bold]  [dim]a add · s scan · e pause/resume · f delete history · k skipped files · X remove (deinit)[/dim]"
        )
        with Horizontal():
            yield Button("Add", id="add", variant="primary")
            yield Button("Scan", id="scan")
            yield Button("Deep scan", id="deep")
            yield Button("Pause/resume", id="toggle")
            yield Button("Skipped files", id="skipped")
            yield Button("Remove", id="deinit", variant="error")
        yield DataTable(id="roots", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        self.query_one(DataTable).add_columns(
            "ID", "Path", "State", "Files", "Deleted", "Versions", "Last scan", "Monitor"
        )
        super().on_mount()

    def fetch(self) -> Any:
        return self.backend.call("list_roots")

    def show(self, roots: list[dict[str, Any]]) -> None:
        table = self.query_one(DataTable)
        table.clear()
        self._roots = {str(r["id"]): r for r in roots}
        for r in roots:
            table.add_row(
                str(r["id"]),
                r["path"],
                "tracking" if r["enabled"] else "paused",
                str(r["file_count"]),
                str(r["deleted_file_count"]),
                str(r["version_count"]),
                when(r.get("last_scan_at")),
                r.get("watch_mode") or "-",
                key=str(r["id"]),
            )

    def _selected(self) -> dict[str, Any] | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return getattr(self, "_roots", {}).get(key)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        handler = {
            "add": self.action_add,
            "scan": self.action_scan,
            "deep": lambda: self.action_scan(True),
            "toggle": self.action_toggle_root,
            "skipped": self.action_skipped,
            "deinit": self.action_deinit,
        }.get(event.button.id or "")
        if handler:
            handler()

    def action_add(self) -> None:
        def done(values: dict[str, str] | None) -> None:
            if values and values["path"].strip():
                # Resolve here: the daemon has its own working directory, so "." or a relative
                # path sent as typed would name a different folder there.
                target = str(Path(values["path"].strip()).expanduser().resolve())
                self.run_op("add_root", f"Tracking {target}", path=target, scan=True)

        self.app.push_screen(
            PromptModal("Track a directory", [("path", "Directory path", "")], "Track"), done
        )

    def action_scan(self, deep: bool = False) -> None:
        root = self._selected()
        if root:
            self.run_op("scan", f"Scanning {root['path']} ...", target=root["id"], deep=deep)

    def action_toggle_root(self) -> None:
        root = self._selected()
        if root:
            paused = root["enabled"]
            self.run_op(
                "set_root_enabled",
                f"{'Paused' if paused else 'Resumed'} {root['path']}",
                ref=root["id"],
                enabled=not paused,
            )

    def action_deinit(self) -> None:
        root = self._selected()
        if not root:
            return

        def done(ok: bool | None) -> None:
            if ok:
                self.run_op(
                    "remove_root",
                    f"Removed {root['path']} and its history from Undo",
                    ref=root["id"],
                    purge=True,
                )

        self.app.push_screen(
            ConfirmModal(
                f"Remove {root['path']} from Undo?\n"
                f"Its {root.get('version_count', 0)} versions and its snapshots are deleted; your files "
                "are not touched.\nTo keep the history, pause it instead (e).",
                "Remove",
                "error",
            ),
            done,
        )

    def action_forget(self) -> None:
        root = self._selected()
        if root:
            start_forget(
                self,
                root["path"],
                title=f"Delete history in {root['path']}",
                ask_path=True,
                on_done=lambda _r: self.reload(),
            )

    def action_skipped(self) -> None:
        root = self._selected()
        if root:
            self.fetch_skipped(root)

    @work(thread=True, group="roots-skipped")
    def fetch_skipped(self, root: dict[str, Any]) -> None:
        """Files of this root that were not captured, and why (like `undo skipped --root`)."""
        try:
            items = self.backend.call("skipped_files", root_id=root["id"], limit=1000)
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        body: Any
        if items:
            body = Table(expand=True)
            for col in ("Path", "Reason", "Detail", "Last seen", "Count"):
                body.add_column(col, overflow="fold")
            for s in items:
                body.add_row(  # Text: a "[" in a file name is not markup
                    Text(s["relative_path"]),
                    Text(s["reason"]),
                    Text(s.get("detail") or ""),
                    when(s["last_seen"]),
                    str(s["count"]),
                )
        else:
            body = "Nothing skipped: every file in this folder was captured or excluded on purpose."
        from undo_cli.tui.screens.history import TextModal

        self.app.call_from_thread(
            self.app.push_screen, TextModal(f"Skipped files in {root['path']}", body)
        )

    @work(thread=True, group="roots-op")
    def run_op(self, op: str, message: str, **kwargs: Any) -> None:
        """Run ``op``. A message ending in "..." is shown first (progress); others on success."""
        progress = message.endswith("...")
        if progress:
            self.app.call_from_thread(self.app.notify, message)
        try:
            result = self.backend.call(op, **kwargs)
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        if not progress:
            self.app.call_from_thread(self.app.notify, message)
        if op == "scan" and result:
            r = result[0]
            self.app.call_from_thread(
                self.app.notify,
                f"Scan finished: {r['new']} new, {r['modified']} modified, {r['deleted']} deleted, {r['renamed']} moved",
            )
        self.app.call_from_thread(self.reload)
