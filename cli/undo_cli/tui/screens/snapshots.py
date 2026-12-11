"""Snapshot browser: create, compare, restore, delete."""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, Checkbox, DataTable, Label, Select, Static
from undo_core.utils.errors import UndoError

from undo_cli import sorting
from undo_cli.output.render import size, when
from undo_cli.tui.screens.history import TextModal
from undo_cli.tui.screens.restore import RestoreModal
from undo_cli.tui.widgets.common import ConfirmModal, DataPane, PromptModal, SortBar, typed_path

SCHEDULE_CHOICES = [
    ("Off (no automatic snapshots)", "off"),
    ("Every hour", "hourly"),
    ("Every day (at a time below, or 24 h after the last one)", "daily"),
    ("Every week (on a day and time below)", "weekly"),
    ("Custom interval (below)", "custom"),
]
WEEKDAY_CHOICES = [
    (name, key)
    for key, name in zip(
        ("mon", "tue", "wed", "thu", "fri", "sat", "sun"),
        ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
        strict=True,
    )
]


def schedule_line(s: dict[str, Any] | None) -> str:
    """'Automatic snapshots: Every day at 09:00 · next 12 Dec 09:00 · keep 7 per folder'."""
    if not s:
        return ""
    if s["schedule"] == "off":
        return "Automatic snapshots: off (press s to set a schedule)"
    parts = [f"Automatic snapshots: {s['summary']}"]
    if not s.get("daemon_running"):
        parts.append("[yellow]only while the daemon runs[/yellow]")
    elif s.get("next_run"):
        parts.append(f"next {when(s['next_run'])}")
    parts.append(f"keep {s['keep']} per folder")
    return " · ".join(parts)


class SnapshotsPane(DataPane):
    DEFAULT_CSS = """
    SnapshotsPane Horizontal { height: 3; }
    SnapshotsPane DataTable { height: 1fr; }
    SnapshotsPane #auto-line { height: auto; color: $text-muted; }
    """
    BINDINGS = [
        ("c", "create", "Create"),
        ("d", "diff", "Compare"),
        ("r", "restore", "Restore"),
        ("x", "delete", "Delete"),
        ("n", "rename", "Rename"),
        ("e", "export", "Export .zip"),
        ("s", "schedule", "Automatic snapshots"),
    ]

    def compose(self) -> ComposeResult:
        yield Label(
            "[bold]Snapshots[/bold]  [dim]c create · d compare · r restore · n rename · "
            "e export as .zip · x delete · s automatic snapshots[/dim]"
        )
        yield Static("", id="auto-line")
        with Horizontal():
            yield Button("Create", id="create", variant="primary")
            yield Button("Compare", id="diff")
            yield Button("Restore", id="restore", variant="warning")
            yield Button("Rename", id="rename")
            yield Button("Export", id="export")
            yield Button("Delete", id="delete", variant="error")
            yield Button("Schedule", id="schedule")
            yield SortBar(sorting.SNAPSHOT_SORTS, "created", id="sortbar")
        yield DataTable(id="snaps", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        self.query_one(DataTable).add_columns(
            "ID", "Name", "Created", "Root", "Files", "Size", "Auto", "Description"
        )
        super().on_mount()

    def fetch(self) -> Any:
        snaps = self.backend.call("list_snapshots")
        try:
            schedule = self.backend.call("snapshot_schedule")
        except Exception:  # a daemon older than 2.2.1
            schedule = None
        return {"snaps": snaps, "schedule": schedule}

    def show(self, data: dict[str, Any] | list[dict[str, Any]]) -> None:
        if isinstance(data, dict):
            self._schedule = data["schedule"]
            self.query_one("#auto-line", Static).update(schedule_line(self._schedule))
            snaps = data["snaps"]
        else:
            snaps = data
        self._rows = snaps
        self._snaps = {str(s["id"]): s for s in snaps}
        bar = self.query_one("#sortbar", SortBar)
        table = self.query_one(DataTable)
        table.clear()
        for s in sorting.sort_rows(snaps, sorting.SNAPSHOT_SORTS, bar.key, bar.reverse):
            table.add_row(
                str(s["id"]),
                s["name"],
                when(s["created_at"]),
                s["root_path"],
                str(s["file_count"]),
                size(s["total_size"]),
                "yes" if s.get("automatic") else "",
                s.get("description") or "",
                key=str(s["id"]),
            )

    def _selected(self) -> dict[str, Any] | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        return getattr(self, "_snaps", {}).get(
            table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        )

    def _resort(self) -> None:
        if hasattr(self, "_rows"):
            self.show(self._rows)

    def on_select_changed(self, _event: Select.Changed) -> None:
        self._resort()

    def on_checkbox_changed(self, _event: Checkbox.Changed) -> None:
        self._resort()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        getattr(self, f"action_{event.button.id}", lambda: None)()

    @work(thread=True, group="snap-op")
    def action_create(self) -> None:
        # Offer the tracked roots as a dropdown, like the desktop app; fall back to a text box
        # if they cannot be listed.
        try:
            roots = self.backend.call("list_roots")
        except Exception:
            roots = []
        self.app.call_from_thread(self._prompt_create, roots)

    def _prompt_create(self, roots: list[dict[str, Any]]) -> None:
        def done(values: dict[str, str] | None) -> None:
            if values and values["name"].strip():
                self.run_create(values)

        options = [(r["path"], str(r["id"])) for r in roots]
        self.app.push_screen(
            PromptModal(
                "Create snapshot",
                [
                    ("name", "Name", ""),
                    ("description", "Description (optional)", ""),
                    (
                        "root",
                        "Root"
                        if options
                        else "Root id or path (optional when one root is tracked)",
                        "",
                    ),
                ],
                "Create",
                choices={"root": options},
            ),
            done,
        )

    @work(thread=True, group="snap-op")
    def run_create(self, values: dict[str, str]) -> None:
        self.app.call_from_thread(self.app.notify, "Scanning and creating snapshot ...")
        try:
            snap = self.backend.call(
                "create_snapshot",
                name=values["name"].strip(),
                description=values["description"].strip() or None,
                root=typed_path(values["root"]),
                scan=True,
            )
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        self.app.call_from_thread(
            self.app.notify, f"Snapshot '{snap['name']}' created ({snap['file_count']} files)"
        )
        self.app.call_from_thread(self.reload)

    def action_diff(self) -> None:
        snap = self._selected()
        if not snap:
            return

        others = [s for s in getattr(self, "_rows", []) if s["id"] != snap["id"]]
        if not others:
            self.app.notify("There is no other snapshot to compare with", severity="warning")
            return
        # Start on the newest older snapshot of the same folder, if there is one.
        older = sorted(
            (
                s
                for s in others
                if s["root_id"] == snap["root_id"] and s["created_at"] < snap["created_at"]
            ),
            key=lambda s: s["created_at"],
            reverse=True,
        )
        default = str((older or others)[0]["id"])
        options = [
            (
                f"{s['name']}{' (auto)' if s.get('automatic') else ''} · {when(s['created_at'])} · "
                f"{s['root_path']} · {s['file_count']} files",
                str(s["id"]),
            )
            for s in others
        ]

        def done(values: dict[str, str] | None) -> None:
            if values and values["other"].strip():
                self.run_diff(values["other"].strip(), str(snap["id"]))

        self.app.push_screen(
            PromptModal(
                f"Compare '{snap['name']}' with ...",
                [("other", "Older snapshot", default)],
                "Compare",
                choices={"other": options},
            ),
            done,
        )

    def action_schedule(self) -> None:
        current = getattr(self, "_schedule", None) or {}

        def done(values: dict[str, str] | None) -> None:
            if values is not None:
                self.run_schedule(values)

        self.app.push_screen(
            PromptModal(
                "Automatic snapshots",
                [
                    ("schedule", "When", current.get("schedule", "off")),
                    (
                        "every",
                        "Custom: how often, a number and m, h or d (90m, 6h, 2d; 5m to 365d)",
                        current.get("every", "6h"),
                    ),
                    (
                        "at",
                        "Daily / weekly: local time, 24-hour (09:00); empty = daily is 24 h after "
                        "the last one, weekly is midnight",
                        current.get("at", ""),
                    ),
                    ("weekday", "Weekly: day", current.get("weekday", "mon")),
                    (
                        "keep",
                        "Automatic snapshots kept per folder (1-1000); yours are never deleted",
                        str(current.get("keep", 7)),
                    ),
                ],
                "Save",
                choices={"schedule": SCHEDULE_CHOICES, "weekday": WEEKDAY_CHOICES},
            ),
            done,
        )

    @work(thread=True, group="snap-op")
    def run_schedule(self, values: dict[str, str]) -> None:
        changes = {k: v.strip() for k, v in values.items()}
        try:
            self.backend.call("update_settings", values={"snapshots": changes})
            schedule = self.backend.call("snapshot_schedule")
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        self.app.call_from_thread(self.app.notify, f"Automatic snapshots: {schedule['summary']}")
        self.app.call_from_thread(self.reload)

    def action_export(self) -> None:
        snap = self._selected()
        if not snap:
            return
        from undo_cli.tui.screens.export import start_export

        start_export(
            self.app,
            "export_snapshot",
            {"ref": str(snap["id"])},
            f"Export snapshot '{snap['name']}' ({snap['file_count']} files) as a .zip",
        )

    @work(thread=True, group="snap-op")
    def run_diff(self, a: str, b: str) -> None:
        try:
            d = self.backend.call("diff_snapshots", a=a, b=b)
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        text = Text(
            f"{d['a']['name']} -> {d['b']['name']}: {len(d['added'])} added, {len(d['removed'])} removed, "
            f"{len(d['modified'])} modified, {d['unchanged']} unchanged\n\n"
        )
        for label, items, style in (
            ("+", d["added"], "green"),
            ("-", d["removed"], "red"),
            ("~", d["modified"], "cyan"),
        ):
            for c in items:
                text.append(f"{label} {c['relative_path']}\n", style=style)
        self.app.call_from_thread(self.app.push_screen, TextModal("Snapshot comparison", text))

    def action_restore(self) -> None:
        snap = self._selected()
        if snap:
            self.app.push_screen(
                RestoreModal(
                    f"Restore snapshot '{snap['name']}' ({snap['file_count']} files)",
                    "restore_snapshot",
                    {"ref": str(snap["id"])},
                )
            )

    def action_rename(self) -> None:
        snap = self._selected()
        if not snap:
            return

        def done(values: dict[str, str] | None) -> None:
            if not values:
                return
            name = values["name"].strip()
            description = values["description"].strip()
            changes: dict[str, str] = {}
            if name and name != snap["name"]:
                changes["name"] = name
            if description != (snap.get("description") or ""):
                changes["description"] = description
            if changes:
                self.run_rename(str(snap["id"]), changes)

        self.app.push_screen(
            PromptModal(
                f"Rename snapshot '{snap['name']}'",
                [
                    ("name", "Name", snap["name"]),
                    ("description", "Description (empty to clear)", snap.get("description") or ""),
                ],
                "Rename",
            ),
            done,
        )

    @work(thread=True, group="snap-op")
    def run_rename(self, ref: str, changes: dict[str, str]) -> None:
        try:
            info = self.backend.call("rename_snapshot", ref=ref, **changes)
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        self.app.call_from_thread(self.app.notify, f"Snapshot is now '{info['name']}'")
        self.app.call_from_thread(self.reload)

    def action_delete(self) -> None:
        snap = self._selected()
        if not snap:
            return

        def done(ok: bool | None) -> None:
            if ok:
                self.run_delete(str(snap["id"]))

        self.app.push_screen(
            ConfirmModal(
                f"Delete snapshot '{snap['name']}'? File versions are kept.", "Delete", "error"
            ),
            done,
        )

    @work(thread=True, group="snap-op")
    def run_delete(self, ref: str) -> None:
        try:
            self.backend.call("delete_snapshot", ref=ref)
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        self.app.call_from_thread(self.app.notify, "Snapshot deleted")
        self.app.call_from_thread(self.reload)
