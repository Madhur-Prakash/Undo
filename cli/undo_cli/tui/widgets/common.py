"""Reusable TUI widgets: stat cards, a data pane base class and modal dialogs."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, DataTable, Input, Label, Select, Static
from undo_core.utils.errors import UndoError


def typed_path(text: str | None) -> str | None:
    """A path typed by the user, made absolute here.

    The daemon has its own working directory, so a relative path sent as typed would name a
    different folder there. Ids (digits) are passed through; a trailing slash is kept, since it
    means "into this folder" for restores.
    """
    text = (text or "").strip()
    if not text or text.isdigit():
        return text or None
    resolved = str(Path(text).expanduser().resolve())
    return (
        resolved + os.sep
        if text.endswith(("/", "\\")) and not resolved.endswith(os.sep)
        else resolved
    )


@contextlib.contextmanager
def keep_place(table: DataTable[Any]) -> Iterator[None]:
    """Refill ``table`` inside this block without losing the user's place.

    The cursor goes back to the same row (by its key, else its number) and the view to the same
    scroll position, instead of jumping to the top after every change.
    """
    key = None
    if table.row_count:
        with contextlib.suppress(Exception):
            key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
    row, scroll_y = table.cursor_row, table.scroll_y
    yield
    if not table.row_count:
        return
    index = row
    if key is not None:
        with contextlib.suppress(Exception):
            index = table.get_row_index(key)
    table.move_cursor(row=min(index, table.row_count - 1), animate=False, scroll=False)
    table.call_after_refresh(table.scroll_to, y=scroll_y, animate=False)


class StatCard(Static):
    DEFAULT_CSS = """
    StatCard {
        width: 1fr;
        height: 5;
        border: round $primary-background-lighten-2;
        padding: 0 1;
        content-align: left middle;
    }
    """

    def __init__(self, title: str, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self.title = title
        self.set_value("…")

    def set_value(self, value: str, note: str = "") -> None:
        self.update(
            f"[dim]{self.title}[/dim]\n[bold]{value}[/bold]"
            + (f"\n[dim]{note}[/dim]" if note else "")
        )


class SortBar(Horizontal):
    """A sort-key dropdown and a Reverse checkbox (see undo_cli.sorting)."""

    DEFAULT_CSS = """
    SortBar { height: 3; width: auto; }
    SortBar Label { padding: 1 1 0 1; }
    SortBar Select { width: 28; }
    """

    def __init__(
        self, table: dict[str, tuple[Any, ...]], default: str, *, id: str | None = None
    ) -> None:
        super().__init__(id=id)
        self._options = [(entry[0], key) for key, entry in table.items()]
        self._default = default

    def compose(self) -> ComposeResult:
        yield Label("Sort")
        yield Select(self._options, value=self._default, allow_blank=False, id="sort-key")
        yield Checkbox("Reverse", id="sort-reverse")

    @property
    def key(self) -> str:
        return str(self.query_one("#sort-key", Select).value)

    @property
    def reverse(self) -> bool:
        return self.query_one("#sort-reverse", Checkbox).value


class DataPane(Vertical):
    """A pane that loads data in a worker thread and renders it on the UI thread."""

    DEFAULT_CSS = """
    DataPane { height: 1fr; }
    DataPane .pane-status { height: 1; color: $text-muted; }
    """

    def fetch(self) -> Any:
        raise NotImplementedError

    def show(self, data: Any) -> None:
        raise NotImplementedError

    @property
    def backend(self) -> Any:
        return self.app.backend  # type: ignore[attr-defined]

    def on_mount(self) -> None:
        self.reload()

    @work(thread=True, exclusive=True, group="pane-load")
    def reload(self) -> None:
        try:
            data = self.fetch()
        except UndoError as exc:
            self.app.call_from_thread(self.app.notify, exc.message, severity="error", title="Error")
            return
        except Exception as exc:
            self.app.call_from_thread(
                self.app.notify, str(exc), severity="error", title="Unexpected error"
            )
            return
        self.app.call_from_thread(self.show, data)


class ConfirmModal(ModalScreen[bool]):
    DEFAULT_CSS = """
    ConfirmModal { align: center middle; }
    ConfirmModal > Vertical { width: 70; height: auto; border: thick $warning; background: $surface; padding: 1 2; }
    ConfirmModal Horizontal { height: auto; margin-top: 1; align-horizontal: right; }
    ConfirmModal Button { margin-left: 1; }
    """
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(
        self, message: str, confirm_label: str = "Confirm", variant: str = "warning"
    ) -> None:
        super().__init__()
        self.message = message
        self.confirm_label = confirm_label
        self.variant = variant

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label(self.message)
            with Horizontal():
                yield Button("Cancel", id="cancel")
                yield Button(self.confirm_label, id="ok", variant=self.variant)  # type: ignore[arg-type]

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "ok")

    def action_cancel(self) -> None:
        self.dismiss(False)


class PromptModal(ModalScreen[dict[str, str] | None]):
    """Ask for one or more text values."""

    DEFAULT_CSS = """
    PromptModal { align: center middle; }
    PromptModal > Vertical { width: 80; height: auto; border: thick $primary; background: $surface; padding: 1 2; }
    PromptModal Input { margin-bottom: 1; }
    PromptModal Select { margin-bottom: 1; }
    PromptModal Horizontal { height: auto; align-horizontal: right; }
    PromptModal Button { margin-left: 1; }
    """
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(
        self,
        title: str,
        fields: list[tuple[str, str, str]],
        ok_label: str = "OK",
        choices: dict[str, list[tuple[str, str]]] | None = None,
    ) -> None:
        """fields: (key, label, default). choices: key -> [(shown text, value)] makes that
        field a dropdown instead of a text box (when the list is not empty)."""
        super().__init__()
        self.title_text = title
        self.fields = fields
        self.ok_label = ok_label
        self.choices = {k: v for k, v in (choices or {}).items() if v}

    def compose(self) -> ComposeResult:
        with Vertical():
            yield Label(f"[bold]{self.title_text}[/bold]")
            for key, label, default in self.fields:
                yield Label(label)
                options = self.choices.get(key)
                if options:
                    values = [value for _text, value in options]
                    yield Select(
                        options,
                        value=default if default in values else values[0],
                        allow_blank=False,
                        id=f"f-{key}",
                    )
                else:
                    yield Input(value=default, id=f"f-{key}")
            with Horizontal():
                yield Button("Cancel", id="cancel")
                yield Button(self.ok_label, id="ok", variant="primary")

    def _values(self) -> dict[str, str]:
        values: dict[str, str] = {}
        for key, _label, _default in self.fields:
            if key in self.choices:
                values[key] = str(self.query_one(f"#f-{key}", Select).value)
            else:
                values[key] = self.query_one(f"#f-{key}", Input).value
        return values

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(self._values() if event.button.id == "ok" else None)

    def on_input_submitted(self, _event: Input.Submitted) -> None:
        self.dismiss(self._values())

    def action_cancel(self) -> None:
        self.dismiss(None)
