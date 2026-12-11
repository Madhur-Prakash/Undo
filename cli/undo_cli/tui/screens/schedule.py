"""Automatic-snapshot schedule form (Snapshots `s`, and the snapshots.* rows in Settings).

Two steps, like the app: first *when* (off, hourly, daily, weekly, custom); then a second form
with only what that choice needs (custom: the interval; daily: a time; weekly: a day and a
time; and how many to keep). Off is saved straight away.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from textual.app import App
from undo_core.utils.errors import UndoError

from undo_cli.tui.widgets.common import PromptModal

SCHEDULE_CHOICES = [
    ("Off (no automatic snapshots)", "off"),
    ("Every hour", "hourly"),
    ("Every day", "daily"),
    ("Every week", "weekly"),
    ("Custom interval", "custom"),
]
WEEKDAY_CHOICES = [
    ("Monday", "mon"),
    ("Tuesday", "tue"),
    ("Wednesday", "wed"),
    ("Thursday", "thu"),
    ("Friday", "fri"),
    ("Saturday", "sat"),
    ("Sunday", "sun"),
]
_LABELS = dict((v, k) for k, v in SCHEDULE_CHOICES)
_KEEP_LABEL = (
    "Keep per folder: the newest N automatic snapshots (1-1000); older automatic ones are "
    "deleted, yours never"
)


def open_schedule(app: App[Any], current: dict[str, Any], on_saved: Callable[[], object]) -> None:
    """Ask for the schedule (two steps) and save it. ``current``: snapshots.* settings."""

    def chose(values: dict[str, str] | None) -> None:
        if values is None:
            return
        schedule = values["schedule"]
        if schedule == "off":
            _save(app, {"schedule": "off"}, on_saved)
            return
        fields: list[tuple[str, str, str]] = []
        choices: dict[str, list[tuple[str, str]]] = {}
        if schedule == "custom":
            fields.append(
                (
                    "every",
                    "Every: a number and m, h or d, e.g. 90m, 6h, 2d (5m to 365d)",
                    str(current.get("every") or "6h"),
                )
            )
        if schedule == "weekly":
            fields.append(("weekday", "Day", str(current.get("weekday") or "mon")))
            choices["weekday"] = WEEKDAY_CHOICES
        if schedule in ("daily", "weekly"):
            empty = (
                "empty = 24 hours after the last one" if schedule == "daily" else "empty = midnight"
            )
            fields.append(
                (
                    "at",
                    f"Time, 24-hour, your computer's clock (09:00); {empty}",
                    str(current.get("at") or ""),
                )
            )
        fields.append(("keep", _KEEP_LABEL, str(current.get("keep") or 7)))

        def details(more: dict[str, str] | None) -> None:
            if more is not None:
                _save(
                    app, {"schedule": schedule, **{k: v.strip() for k, v in more.items()}}, on_saved
                )

        app.push_screen(
            PromptModal(
                f"Automatic snapshots: {_LABELS[schedule]}", fields, "Save", choices=choices
            ),
            details,
        )

    app.push_screen(
        PromptModal(
            "Automatic snapshots",
            [
                (
                    "schedule",
                    "When should Undo snapshot every tracked folder?",
                    str(current.get("schedule") or "off"),
                )
            ],
            "Next",
            choices={"schedule": SCHEDULE_CHOICES},
        ),
        chose,
    )


def _save(app: App[Any], changes: dict[str, Any], on_saved: Callable[[], object]) -> None:
    def work() -> None:
        backend = app.backend  # type: ignore[attr-defined]
        try:
            backend.call("update_settings", values={"snapshots": changes})
            s = backend.call("snapshot_schedule")
        except UndoError as exc:
            app.call_from_thread(app.notify, exc.message, severity="error", timeout=10)
            return
        app.call_from_thread(app.notify, f"Automatic snapshots: {s['summary']}")
        app.call_from_thread(on_saved)

    app.run_worker(work, thread=True, group="schedule")
