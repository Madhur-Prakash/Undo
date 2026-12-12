"""Settings editor and exclusion list."""

from __future__ import annotations

import json
from typing import Any

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Button, DataTable, Label
from undo_core.config.settings import REMOTE_API_WARNING
from undo_core.utils.errors import UndoError

from undo_cli.tui.widgets.common import DataPane, PromptModal, keep_place, typed_path

# Settings with a fixed set of values get a dropdown: (shown text, value).
CHOICES: dict[str, list[tuple[str, str]]] = {
    "snapshots.schedule": [
        ("off (no automatic snapshots)", "off"),
        ("hourly", "hourly"),
        ("daily", "daily"),
        ("weekly", "weekly"),
        ("custom (snapshots.every)", "custom"),
    ],
    "snapshots.weekday": [
        ("Monday", "mon"),
        ("Tuesday", "tue"),
        ("Wednesday", "wed"),
        ("Thursday", "thu"),
        ("Friday", "fri"),
        ("Saturday", "sat"),
        ("Sunday", "sun"),
    ],
    "daemon.log_level": [
        ("DEBUG (most detail)", "DEBUG"),
        ("INFO (default)", "INFO"),
        ("WARNING", "WARNING"),
        ("ERROR (least)", "ERROR"),
    ],
    "ui.theme": [("system", "system"), ("light", "light"), ("dark", "dark")],
}

HELP: dict[str, str] = {
    "snapshots.schedule": "How often to snapshot every tracked folder automatically "
    "(a folder with no changes is skipped)",
    "snapshots.keep": "Automatic snapshots kept per folder (1-1000); older ones are deleted. "
    "Your own snapshots are never deleted automatically",
    "snapshots.every": "For schedule custom: how often, a number and m, h or d "
    "(90m, 6h, 2d; 5m to 365d)",
    "snapshots.at": "For daily and weekly: local time of day, 24-hour (09:00). Empty: daily is "
    "24 hours after the last one, weekly is midnight",
    "snapshots.weekday": "For weekly: the day of the week",
    "api.allow_remote": "Not recommended. " + REMOTE_API_WARNING,
    "updates.check": "Check GitHub for the latest version of Undo "
    "(nothing about your files is sent)",
}


class SettingsPane(DataPane):
    DEFAULT_CSS = """
    SettingsPane #settings { height: 2fr; }
    SettingsPane #exclusions { height: 1fr; }
    SettingsPane Horizontal { height: 3; }
    """

    def compose(self) -> ComposeResult:
        yield Label(
            "[bold]Settings[/bold]  [dim]Enter edits the selected setting (validated by the backend)[/dim]"
        )
        yield DataTable(id="settings", cursor_type="row", zebra_stripes=True)
        with Horizontal():
            yield Label("[bold]Exclusions[/bold] ", classes="pane-status")
            yield Button("Add exclusion", id="ex-add", variant="primary")
            yield Button("Remove selected", id="ex-remove", variant="error")
        yield DataTable(id="exclusions", cursor_type="row", zebra_stripes=True)

    def on_mount(self) -> None:
        self.query_one("#settings", DataTable).add_columns("Key", "Value")
        self.query_one("#exclusions", DataTable).add_columns("Pattern", "Source", "Scope")
        super().on_mount()

    def fetch(self) -> Any:
        return {
            "settings": self.backend.call("get_settings"),
            "exclusions": self.backend.call("list_exclusions"),
        }

    def show(self, data: dict[str, Any]) -> None:
        settings = data["settings"]
        info = settings.pop("_info", {})
        table = self.query_one("#settings", DataTable)
        self._values: dict[str, Any] = {}
        with keep_place(table):  # stay on the setting just changed
            table.clear()
            table.add_row("(data directory)", info.get("data_dir", ""), key="_data_dir")
            for section, values in settings.items():
                for name, value in values.items():
                    key = f"{section}.{name}"
                    self._values[key] = value
                    shown = json.dumps(value) if isinstance(value, list | dict) else str(value)
                    table.add_row(key, shown, key=key)
        ex = self.query_one("#exclusions", DataTable)
        self._exclusions = data["exclusions"]
        with keep_place(ex):
            ex.clear()
            for i, e in enumerate(data["exclusions"]):
                ex.add_row(
                    e["pattern"],
                    e["source"],
                    f"root {e['root_id']}" if e.get("root_id") else "all roots",
                    key=str(i),
                )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        if (
            event.data_table.id != "settings"
            or not event.row_key.value
            or event.row_key.value.startswith("_")
        ):
            return
        key = event.row_key.value
        if key.startswith("snapshots."):
            # The schedule options belong together: one form asks for what the choice needs.
            from undo_cli.tui.screens.schedule import open_schedule

            schedule_now = {
                k.split(".", 1)[1]: v for k, v in self._values.items() if k.startswith("snapshots.")
            }
            open_schedule(self.app, schedule_now, self.reload)
            return
        value = self._values.get(key)
        current = (
            json.dumps(value)
            if isinstance(value, list | dict)
            else ("" if value is None else str(value))
        )

        def done(values: dict[str, str] | None) -> None:
            if values is not None:
                self.run_op("set_setting", f"{key} updated", key=key, value=values["value"])
                if key == "api.allow_remote" and values["value"].strip().lower() == "true":
                    self.app.notify(REMOTE_API_WARNING, severity="warning", timeout=20)

        options = CHOICES.get(key) or (
            [("true (on)", "true"), ("false (off)", "false")] if isinstance(value, bool) else []
        )
        if isinstance(value, bool):
            current = str(value).lower()
        label = HELP.get(key) or (
            "Choose a value" if options else "New value (sizes like 500MB accepted; 'none' clears)"
        )
        self.app.push_screen(
            PromptModal(
                f"Set {key}", [("value", label, current)], "Save", choices={"value": options}
            ),
            done,
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ex-add":

            def done(values: dict[str, str] | None) -> None:
                if values and values["pattern"].strip():
                    self.run_op(
                        "add_exclusion",
                        "Exclusion added",
                        pattern=values["pattern"].strip(),
                        root=typed_path(values["root"]),
                    )

            self.app.push_screen(
                PromptModal(
                    "Add exclusion",
                    [
                        ("pattern", "Pattern (build/, *.log, docs/drafts, /abs/path)", ""),
                        ("root", "Root id (empty = all roots)", ""),
                    ],
                    "Add",
                ),
                done,
            )
        elif event.button.id == "ex-remove":
            table = self.query_one("#exclusions", DataTable)
            if table.row_count == 0:
                return
            idx = int(table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value or 0)
            e = self._exclusions[idx]
            if e["source"] == "builtin":
                self.app.notify("Built-in exclusions cannot be removed", severity="warning")
                return
            self.run_op(
                "remove_exclusion", "Exclusion removed", pattern=e["pattern"], root=e.get("root_id")
            )

    @work(thread=True, group="settings-op")
    def run_op(self, op: str, message: str, **kwargs: Any) -> None:
        try:
            self.backend.call(op, **kwargs)
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error")
            return
        self.app.call_from_thread(self.app.notify, message)
        self.app.call_from_thread(self.reload)
