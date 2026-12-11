"""undo snapshot ..."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.table import Table
from rich.text import Text

from undo_cli import sorting
from undo_cli.commands.common import EXIT_CONFLICT, call, resolve_root, session
from undo_cli.output import render

snapshot_app = typer.Typer(help="Named, manual snapshots of a root.", no_args_is_help=True)


@snapshot_app.command("create")
def create(
    ctx: typer.Context,
    name: str = typer.Option(..., "--name", help="Unique name, e.g. before-upgrade"),
    root: str | None = typer.Option(
        None, "--root", help="Root id or path (optional with one root)"
    ),
    description: str | None = typer.Option(None, "--description", "-d"),
    no_scan: bool = typer.Option(
        False, "--no-scan", help="Skip the consistency scan before snapshotting"
    ),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Record the current state of every file in a root."""
    with session(ctx) as b:
        root_id = resolve_root(b, root)
        with render.console.status("Scanning and creating snapshot ..."):
            snap = b.call(
                "create_snapshot",
                name=name,
                root=root_id,
                description=description,
                scan=not no_scan,
            )
    if json_out:
        render.print_json(snap)
    else:
        render.success(
            f"Snapshot {snap['id']} '{snap['name']}': {snap['file_count']} files, {render.size(snap['total_size'])}"
        )


@snapshot_app.command("list")
def list_cmd(
    ctx: typer.Context,
    root: str | None = typer.Option(None, "--root"),
    sort: str = typer.Option(
        "created", "--sort", "-s", help=sorting.choices(sorting.SNAPSHOT_SORTS)
    ),
    reverse: bool = typer.Option(
        False, "--reverse", "-r", help="Flip the order (e.g. oldest first)"
    ),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """List snapshots."""
    if sort not in sorting.SNAPSHOT_SORTS:
        raise typer.BadParameter(
            f"choose one of: {sorting.choices(sorting.SNAPSHOT_SORTS)}", param_hint="--sort"
        )
    with session(ctx) as b:
        data = b.call("list_snapshots", root=resolve_root(b, root))
    data = sorting.sort_rows(data, sorting.SNAPSHOT_SORTS, sort, reverse)
    if json_out:
        render.print_json(data)
    elif not data:
        render.console.print(
            "No snapshots yet. Create one with [bold]undo snapshot create --name NAME[/bold]."
        )
    else:
        render.console.print(render.snapshots_table(data))


@snapshot_app.command("show")
def show(
    ctx: typer.Context,
    snapshot: str = typer.Argument(..., help="Snapshot id or name"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Show the files recorded in a snapshot."""
    data = call(ctx, "get_snapshot", ref=snapshot)
    if json_out:
        render.print_json(data)
        return
    s = data["snapshot"]
    render.console.print(
        render.kv_panel(
            f"Snapshot {s['id']}: {s['name']}",
            [
                ("created", render.when(s["created_at"])),
                ("root", s["root_path"]),
                ("files", s["file_count"]),
                ("size", render.size(s["total_size"])),
                ("description", s.get("description") or "-"),
            ],
        )
    )
    t = Table()
    for col in ("Path", "Version", "Size", "Hash"):
        t.add_column(col, overflow="fold")
    for e in data["entries"]:
        t.add_row(
            e["relative_path"],
            str(e["version_id"]),
            render.size(e["file_size"]),
            render.short_hash(e["blob_hash"]),
        )
    render.console.print(t)


def _pick_snapshot(snaps: list[dict], prompt: str, exclude: str | None = None) -> str:
    """Ask which snapshot to use: a numbered list, newest first. Returns its id."""
    choices = [s for s in snaps if str(s["id"]) != exclude]
    if not choices:
        render.error("Not enough snapshots to compare", "Create one with `undo snapshot create`.")
        raise typer.Exit(2)
    render.console.print(f"[bold]{prompt}[/bold]")
    for n, s in enumerate(choices, 1):
        auto = " [dim](auto)[/dim]" if s.get("automatic") else ""
        render.console.print(
            f"  [cyan]{n}[/cyan]  {s['name']}{auto}  [dim]{render.when(s['created_at'])} · "
            f"{s['root_path']} · {s['file_count']} files[/dim]"
        )
    while True:
        answer = typer.prompt("Number", default="1")
        if answer.isdigit() and 1 <= int(answer) <= len(choices):
            return str(choices[int(answer) - 1]["id"])
        render.warn(f"Type a number from 1 to {len(choices)}")


@snapshot_app.command("diff")
def diff(
    ctx: typer.Context,
    snapshot_a: str | None = typer.Argument(
        None, help="Older snapshot (id or name); asked for when left out"
    ),
    snapshot_b: str | None = typer.Argument(
        None, help="Newer snapshot (id or name); asked for when left out"
    ),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Compare two snapshots. Leave them out to pick from a list."""
    if snapshot_a is None or snapshot_b is None:
        if json_out:
            raise typer.BadParameter("give both snapshots with --json")
        snaps = call(ctx, "list_snapshots")
        if snapshot_b is None and snapshot_a is None:
            snapshot_b = _pick_snapshot(snaps, "Newer snapshot:")
            snapshot_a = _pick_snapshot(snaps, "Compare it with the older snapshot:", snapshot_b)
        elif snapshot_b is None:
            snapshot_b = _pick_snapshot(snaps, f"Compare {snapshot_a} with:", snapshot_a)
    d = call(ctx, "diff_snapshots", a=snapshot_a, b=snapshot_b)
    if json_out:
        render.print_json(d)
        return
    render.console.print(
        f"[bold]{d['a']['name']}[/bold] -> [bold]{d['b']['name']}[/bold]: "
        f"{len(d['added'])} added, {len(d['removed'])} removed, {len(d['modified'])} modified, {d['unchanged']} unchanged"
    )
    for label, items, style in (
        ("+", d["added"], "green"),
        ("-", d["removed"], "red"),
        ("~", d["modified"], "cyan"),
    ):
        for c in items:
            render.console.print(Text(f" {label} {c['relative_path']}", style=style))


@snapshot_app.command("restore")
def restore(
    ctx: typer.Context,
    snapshot: str = typer.Argument(...),
    to: str | None = typer.Option(
        None, "--to", help="Restore into this directory instead of the root"
    ),
    path: str | None = typer.Option(
        None, "--path", help="Only restore this sub-directory (relative to the root)"
    ),
    overwrite: bool = typer.Option(False, "--overwrite"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n"),
    yes: bool = typer.Option(False, "--yes", "-y"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Restore the files of a snapshot. Files not in the snapshot are left alone."""
    args = dict(
        ref=snapshot,
        destination=str(Path(to).absolute()) if to else None,
        prefix=path or "",
        overwrite=overwrite,
    )
    with session(ctx) as b:
        if overwrite and not dry_run and not yes and not json_out:
            plan = b.call("restore_snapshot", dry_run=True, **args)
            render.restore_result(plan)
            if plan["overwritten"] and not typer.confirm(
                f"Overwrite {plan['overwritten']} existing file(s)?"
            ):
                raise typer.Abort()
        with render.console.status("Restoring snapshot ..."):
            result = b.call("restore_snapshot", dry_run=dry_run, **args)
    if json_out:
        render.print_json(result)
    else:
        render.restore_result(result)
    if result["errors"]:
        raise typer.Exit(1)
    if result["conflicts"]:
        raise typer.Exit(EXIT_CONFLICT)


def schedule_rows(s: dict) -> list[tuple[str, object]]:
    """Rows describing the automatic-snapshot schedule (also used by `undo status`)."""
    rows: list[tuple[str, object]] = [("schedule", s["summary"])]
    if s["schedule"] != "off":
        if not s["daemon_running"]:
            rows.append(("next", Text("only while the daemon runs (undo start)", style="yellow")))
        elif s.get("next_run"):
            rows.append(("next", render.when(s["next_run"], seconds=False)))
        rows.append(("keep", f"{s['keep']} automatic snapshots per folder"))
        rows.append(
            (
                "last",
                render.when(s.get("last_run"), seconds=False) if s.get("last_run") else "none yet",
            )
        )
    return rows


@snapshot_app.command("schedule")
def schedule_cmd(
    ctx: typer.Context,
    schedule: str | None = typer.Argument(
        None, help="off, hourly, daily, weekly or custom; leave out to show the schedule"
    ),
    every: str | None = typer.Option(
        None, "--every", help="For custom: how often, e.g. 90m, 6h, 2d (5m to 365d)"
    ),
    at: str | None = typer.Option(
        None, "--at", help='For daily and weekly: local time, e.g. 09:00 ("" = no fixed time)'
    ),
    weekday: str | None = typer.Option(
        None, "--weekday", help="For weekly: mon, tue, wed, thu, fri, sat or sun"
    ),
    keep: int | None = typer.Option(
        None, "--keep", help="Automatic snapshots kept per folder (1-1000)"
    ),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Show or set when automatic snapshots are taken.

    Examples: `undo snapshot schedule daily --at 09:00`,
    `undo snapshot schedule weekly --weekday fri --at 18:00`,
    `undo snapshot schedule custom --every 6h --keep 20`, `undo snapshot schedule off`.
    """
    changes: dict[str, object] = {}
    if schedule is not None:
        changes["schedule"] = schedule.strip().lower()
    for key, value in (("every", every), ("at", at), ("weekday", weekday), ("keep", keep)):
        if value is not None:
            changes[key] = value.strip().lower() if isinstance(value, str) else value
    with session(ctx) as b:
        if changes:
            b.call("update_settings", values={"snapshots": changes})
        s = b.call("snapshot_schedule")
    if json_out:
        render.print_json(s)
        return
    if changes:
        render.success("Automatic snapshots updated")
    render.console.print(render.kv_panel("Automatic snapshots", schedule_rows(s)))


@snapshot_app.command("export")
def export(
    ctx: typer.Context,
    snapshot: str = typer.Argument(..., help="Snapshot id or name"),
    to: str = typer.Option(
        ...,
        "--to",
        help="An existing folder (the .zip is named after the snapshot) or a path ending in .zip",
    ),
    overwrite: bool = typer.Option(False, "--overwrite", help="Replace an existing .zip"),
    json_out: bool = typer.Option(False, "--json"),
) -> None:
    """Write every file of a snapshot into a .zip. Each file is checked against its hash."""
    r = call(
        ctx,
        "export_snapshot",
        ref=snapshot,
        destination=str(Path(to).expanduser().absolute()),
        overwrite=overwrite,
        spinner="Writing the .zip ...",
    )
    if json_out:
        render.print_json(r)
        return
    render.success(
        f"Exported {r['file_count']} file(s), {render.size(r['total_size'])} "
        f"({render.size(r['zip_size'])} zipped)"
    )
    typer.echo(r["path"])


@snapshot_app.command("rename")
def rename(
    ctx: typer.Context,
    snapshot: str = typer.Argument(..., help="Snapshot id or name"),
    new_name: str | None = typer.Argument(None, help="New name (quote names with spaces)"),
    description: str | None = typer.Option(
        None, "--description", "-d", help='New description ("" clears it)'
    ),
) -> None:
    """Rename a snapshot and/or change its description. Its contents are unchanged."""
    if new_name is None and description is None:
        raise typer.BadParameter("give a new name and/or --description")
    info = call(ctx, "rename_snapshot", ref=snapshot, name=new_name, description=description)
    render.success(f"Snapshot {info['id']} is now '{info['name']}'")


@snapshot_app.command("delete")
def delete(
    ctx: typer.Context,
    snapshot: str = typer.Argument(...),
    yes: bool = typer.Option(False, "--yes", "-y"),
) -> None:
    """Delete a snapshot (file versions remain; unreferenced data is reclaimed by gc)."""
    if not yes:
        typer.confirm(f"Delete snapshot {snapshot}?", abort=True)
    info = call(ctx, "delete_snapshot", ref=snapshot)
    render.success(f"Deleted snapshot {info['id']} '{info['name']}'")
