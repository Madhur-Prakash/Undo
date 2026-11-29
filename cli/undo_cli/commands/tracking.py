"""init, pause, resume, deinit, roots, scan, skipped."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import typer
from rich.table import Table
from undo_core.utils.errors import InvalidInputError, NotFoundError

from undo_cli.commands.common import Backend, call, resolve_root, session
from undo_cli.output import render


def _tracked_folder(b: Backend, ref: str) -> dict[str, Any]:
    """The tracked folder named by id or by its own path.

    A path *inside* a tracked folder is refused: pause, resume and deinit act on the whole
    folder, so naming a subfolder by mistake must not pause or delete everything above it.
    """
    from undo_core.platform.paths import is_within, path_key, resolve_root_path

    roots = b.call("list_roots")
    if ref.isdigit():
        for r in roots:
            if int(r["id"]) == int(ref):
                return dict(r)
        raise NotFoundError(f"No tracked folder with id {ref} (see `undo roots`)")
    target = resolve_root_path(ref)
    for r in roots:
        if path_key(r["path"]) == path_key(str(target)):
            return dict(r)
    inside = [r for r in roots if is_within(str(target), r["path"])]
    if inside:
        parent = max(inside, key=lambda r: len(r["path"]))["path"]
        raise InvalidInputError(
            f"{target} is inside the tracked folder {parent}. Name that folder to act on all of "
            "it; to delete only this part's history use `undo forget`, to skip it use "
            "`undo exclude add`."
        )
    raise NotFoundError(f"{target} is not a tracked folder (see `undo roots`)")


def register(app: typer.Typer) -> None:
    @app.command("init")
    def init_root(
        ctx: typer.Context,
        path: Path = typer.Argument(
            ..., help="Folder to start tracking (required; use . for the current folder)"
        ),
        no_scan: bool = typer.Option(False, "--no-scan", help="Do not run the initial scan now"),
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Start tracking a folder and everything below it (captures its current state)."""
        # Resolve here: the daemon has its own working directory, so "." or a relative path
        # sent as typed would name a different folder there.
        target = path.expanduser().resolve()
        with session(ctx) as b:
            with render.console.status(f"Tracking {target} ..."):
                result = b.call("add_root", path=str(target), scan=not no_scan)
            mode = b.mode
        if json_out:
            render.print_json(result)
            return
        render.success(f"Tracking {result['root']['path']} (root {result['root']['id']})")
        if result.get("scan"):
            render.console.print(render.scan_report(result["scan"]))
        elif not no_scan and mode == "daemon":
            render.console.print(
                "[dim]The daemon is running the initial scan in the background.[/dim]"
            )
        if mode == "local":
            render.console.print(
                "[dim]Start the daemon (`undo start`) for continuous monitoring.[/dim]"
            )

    @app.command()
    def pause(
        ctx: typer.Context,
        path: str = typer.Argument(..., help="Tracked folder: its path or id (see `undo roots`)"),
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Pause a tracked folder: stop recording changes. Its history is kept."""
        with session(ctx) as b:
            root = _tracked_folder(b, path)
            result = b.call("set_root_enabled", ref=root["id"], enabled=False)
        if json_out:
            render.print_json(result)
            return
        render.success(f"Paused {result['path']} (history kept)")
        render.console.print(f'Resume with: [bold]undo resume "{result["path"]}"[/bold]')

    @app.command()
    def resume(
        ctx: typer.Context,
        path: str = typer.Argument(..., help="Tracked folder: its path or id (see `undo roots`)"),
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Resume a paused folder. It is rescanned, so changes made meanwhile are recorded."""
        with session(ctx) as b:
            root = _tracked_folder(b, path)
            result = b.call("set_root_enabled", ref=root["id"], enabled=True)
            mode = b.mode
        if json_out:
            render.print_json(result)
            return
        render.success(f"Resumed {result['path']}")
        if mode == "daemon":
            render.console.print("[dim]The daemon is rescanning it in the background.[/dim]")
        else:
            render.console.print(
                "[dim]Start the daemon (`undo start`) to record changes; it rescans on start.[/dim]"
            )

    @app.command("deinit")
    def deinit(
        ctx: typer.Context,
        path: str = typer.Argument(..., help="Tracked folder: its path or id (see `undo roots`)"),
        yes: bool = typer.Option(False, "--yes", "-y", help="Do not ask for confirmation"),
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Remove a folder from Undo: stop tracking it and delete its history and snapshots.

        Your files are not touched. To stop recording but keep the history, use `undo pause`.
        The disk space is freed by the next garbage collection (`undo storage gc`).
        """
        if json_out and not yes:
            render.error("--json cannot ask for confirmation", "Add -y to remove without asking.")
            raise typer.Exit(2)
        with session(ctx) as b:
            root = _tracked_folder(b, path)
            if not yes:
                render.console.print(
                    f"[bold]{root['path']}[/bold]: {root.get('version_count', 0)} versions of "
                    f"{root.get('file_count', 0)} files will be deleted from Undo (your files are not "
                    "touched). To keep them, use `undo pause` instead."
                )
                typer.confirm("Remove this folder and its history from Undo?", abort=True)
            result = b.call("remove_root", ref=root["id"], purge=True)
        if json_out:
            render.print_json(result)
            return
        render.success(f"Removed {result['path']} and its history from Undo")
        render.console.print("[dim]Free the disk space now with: undo storage gc[/dim]")

    @app.command()
    def roots(ctx: typer.Context, json_out: bool = typer.Option(False, "--json")) -> None:
        """List tracked roots."""
        data = call(ctx, "list_roots")
        if json_out:
            render.print_json(data)
        elif not data:
            render.console.print("No roots tracked yet. Use [bold]undo init PATH[/bold].")
        else:
            render.console.print(render.roots_table(data))

    @app.command()
    def scan(
        ctx: typer.Context,
        path: str | None = typer.Argument(
            None, help="Root, directory inside a root, or omit for all roots"
        ),
        deep: bool = typer.Option(
            False, "--deep", help="Re-hash every file instead of trusting size+mtime"
        ),
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Reconcile the database with the filesystem (finds missed changes)."""
        target = str(Path(path).absolute()) if path and not path.isdigit() else path
        reports = call(ctx, "scan", spinner="Scanning ...", target=target, deep=deep)
        if json_out:
            render.print_json(reports)
            return
        if not reports:
            render.console.print("No enabled roots to scan.")
        for rep in reports:
            render.console.print(render.scan_report(rep))
        if any(r["failed"] for r in reports):
            raise typer.Exit(1)

    @app.command()
    def skipped(
        ctx: typer.Context,
        root: str | None = typer.Option(None, "--root", help="Root id or path"),
        limit: int = typer.Option(200, "--limit", "-n"),
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Show files that were not captured, and why."""
        with session(ctx) as b:
            data = b.call("skipped_files", root_id=resolve_root(b, root), limit=limit)
        if json_out:
            render.print_json(data)
            return
        if not data:
            render.console.print("Nothing skipped.")
            return
        t = Table(title="Skipped files")
        for col in ("Root", "Path", "Reason", "Detail", "Last seen", "Count"):
            t.add_column(col, overflow="fold")
        for s in data:
            t.add_row(
                str(s["root_id"]),
                s["relative_path"],
                s["reason"],
                s.get("detail") or "",
                render.when(s["last_seen"]),
                str(s["count"]),
            )
        render.console.print(t)
