"""start, stop, restart, status, logs, service."""

from __future__ import annotations

import json
import time
from collections import deque
from pathlib import Path

import typer
from rich.text import Text
from undo_core.daemon import uptime
from undo_core.daemon.guardian import guardian_running
from undo_core.daemon.lifecycle import discover, start_background, stop_daemon
from undo_core.daemon.manager import DaemonManager
from undo_core.platform.service import autostart_status, install_autostart, uninstall_autostart
from undo_core.utils.errors import NotInitializedError
from undo_core.utils.logging import LOG_FILE_NAME

from undo_cli.commands.common import handle_errors, state
from undo_cli.output import render

service_app = typer.Typer(
    help="Install or remove automatic daemon startup (systemd / Windows).", no_args_is_help=True
)


def _update_text(info: dict) -> Text:
    """One line about the newest release, e.g. "Undo 2.2.1 is available (you have 2.2.0)"."""
    latest, current = info.get("latest"), info.get("current", "?")
    if info.get("update_available"):
        text = Text(f"Undo {latest} is available (you have {current})", style="bold yellow")
    elif latest:
        text = Text(f"up to date ({current})", style="green")
    else:
        text = Text("not checked yet", style="dim")
    if info.get("error"):
        text.append(f"  last check failed: {info['error']}", style="dim")
    return text


def _status_payload(ctx: typer.Context) -> dict:
    from undo_cli.client import Backend, LocalBackend, RemoteBackend

    st = state(ctx)
    paths = st.paths
    if not paths.is_initialized():
        raise NotInitializedError(f"Undo is not set up in {paths.data_dir}")
    found = discover(paths)
    backend: Backend
    if found:
        backend = RemoteBackend(*found)
    else:
        backend = LocalBackend(paths)
    try:
        status = backend.call("status")
        try:
            status["snapshot_schedule"] = backend.call("snapshot_schedule")
        except Exception:  # a daemon older than 2.2.1 has no schedule endpoint
            status["snapshot_schedule"] = None
    finally:
        backend.close()
    status["daemon_running"] = found is not None
    if "last_downtime" not in status:  # a daemon older than this version
        down = uptime.last_downtime(paths.data_dir)
        status["last_downtime"] = down.model_dump(mode="json") if down else None
    status["guardian_running"] = guardian_running(paths)
    return status


def _downtime_text(down: dict) -> str:
    """e.g. "12 Dec 12:23 to 12 Dec 15:37 (3 h 14 min), ended unexpectedly (sleep, ...)"."""
    start = render.when(down["started_at"], seconds=False)
    end = render.when(down["ended_at"], seconds=False)
    return f"{start} to {end} ({uptime.format_duration(down['seconds'])}), {down['reason']}"


def register(app: typer.Typer) -> None:
    @app.command()
    def start(
        ctx: typer.Context,
        foreground: bool = typer.Option(
            False, "--foreground", "-f", help="Run in this terminal (Ctrl+C stops)"
        ),
    ) -> None:
        """Start the background daemon."""
        st = state(ctx)
        with handle_errors():
            if not st.paths.is_initialized():
                raise NotInitializedError(f"Undo is not set up in {st.paths.data_dir}")
            if foreground:
                render.console.print(
                    f"Running daemon in the foreground for {st.paths.data_dir} (Ctrl+C to stop)"
                )
                raise typer.Exit(DaemonManager(st.paths.data_dir, console_log=True).run())
            found = discover(st.paths)
            if found:
                render.success(f"Daemon already running (pid {found[0].pid}, {found[0].base_url})")
                return
            with render.console.status("Starting daemon ..."):
                info = start_background(st.paths)
        render.success(f"Daemon started (pid {info.pid}, {info.base_url})")

    @app.command()
    def stop(ctx: typer.Context) -> None:
        """Stop the daemon gracefully."""
        st = state(ctx)
        with handle_errors(), render.console.status("Stopping daemon ..."):
            stopped = stop_daemon(st.paths)
        if stopped:
            render.success("Daemon stopped")
        else:
            render.console.print("Daemon was not running.")

    @app.command()
    def restart(ctx: typer.Context) -> None:
        """Restart the daemon."""
        st = state(ctx)
        with handle_errors():
            with render.console.status("Stopping daemon ..."):
                stop_daemon(st.paths)
            with render.console.status("Starting daemon ..."):
                info = start_background(st.paths)
        render.success(f"Daemon restarted (pid {info.pid}, {info.base_url})")

    @app.command()
    def status(ctx: typer.Context, json_out: bool = typer.Option(False, "--json")) -> None:
        """Show daemon state and a summary of what is protected."""
        with handle_errors():
            data = _status_payload(ctx)
        if json_out:
            render.print_json(data)
            return
        d = data.get("daemon")
        rows: list[tuple[str, object]] = [
            (
                "daemon",
                Text("running", style="green")
                if data["daemon_running"]
                else Text("stopped", style="yellow"),
            ),
        ]
        if data.get("guardian_running"):
            rows.append(("kept running", "yes, by the tray icon (restarts it after sleep)"))
        if data.get("last_downtime"):
            rows.append(("last down", _downtime_text(data["last_downtime"])))
        if d:
            rows += [
                ("pid / uptime", f"{d['pid']} / {int(d['uptime_seconds'])}s"),
                ("api", d.get("api_url") or "-"),
                (
                    "event queue",
                    f"{d['queue_depth']}/{d['queue_capacity']} (dropped {d['events_dropped']})",
                ),
                ("pending captures", d["pending_captures"]),
                ("reconciling", "yes" if d["reconciling"] else "no"),
                ("last full reconcile", render.when(d.get("last_reconcile_at"))),
                (
                    "captures",
                    ", ".join(f"{k}={v}" for k, v in sorted(d["captures"].items())) or "-",
                ),
            ]
            for w in d["watchers"]:
                rows.append(
                    (
                        f"watch #{w['root_id']}",
                        f"{w['mode']}{' - ' + w['error'] if w.get('error') else ''}  {w['path']}",
                    )
                )
        rows += [
            ("data directory", data["data_dir"]),
            (
                "roots / files / deleted",
                f"{data['root_count']} / {data['file_count']} / {data['deleted_file_count']}",
            ),
            ("versions / snapshots", f"{data['version_count']} / {data['snapshot_count']}"),
            (
                "stored / original",
                f"{render.size(data['stored_bytes'])} / {render.size(data['logical_bytes'])}",
            ),
            ("skipped files", data["skipped_count"]),
        ]
        auto = data.get("snapshot_schedule")
        if auto and auto["schedule"] != "off":
            text = auto["summary"]
            if auto.get("next_run") and data["daemon_running"]:
                text += f" · next {render.when(auto['next_run'], seconds=False)}"
            rows.append(("auto snapshots", text))
        update = data.get("update")
        if update:
            rows.append(("updates", _update_text(update)))
        render.console.print(
            render.kv_panel("Undo status", rows, "green" if data["daemon_running"] else "yellow")
        )
        if d and d.get("recent_errors"):
            render.console.print("[bold]Recent errors[/bold]")
            for e in d["recent_errors"][-5:]:
                render.console.print(f"  [red]{e}[/red]")

    @app.command("update-check")
    def update_check(
        ctx: typer.Context,
        json_out: bool = typer.Option(False, "--json"),
    ) -> None:
        """Ask GitHub now whether a newer Undo release is out.

        Only the public release list is read; nothing about your files is sent. The daemon also
        checks by itself at most every 6 hours (setting updates.check) for `undo status` and the app.
        """
        from undo_cli.commands.common import call

        info = call(ctx, "check_update", force=True, spinner="Checking GitHub ...")
        if json_out:
            render.print_json(info)
            return
        if info.get("error") and not info.get("latest"):
            render.error(f"Could not check for updates: {info['error']}")
            raise typer.Exit(1)
        render.console.print(_update_text(info))
        if info.get("update_available") and info.get("url"):
            typer.echo(info["url"])

    @app.command()
    def logs(
        ctx: typer.Context,
        lines: int = typer.Option(50, "--lines", "-n"),
        follow: bool = typer.Option(False, "--follow", "-f"),
        raw: bool = typer.Option(False, "--raw", help="Print JSON lines unchanged"),
    ) -> None:
        """Show the daemon log."""
        path: Path = state(ctx).paths.logs_dir / LOG_FILE_NAME
        if not path.exists():
            render.console.print(f"No log file yet at {path}")
            return

        def show(line: str) -> None:
            if raw:
                typer.echo(line.rstrip("\n"))
                return
            try:
                rec = json.loads(line)
            except ValueError:
                typer.echo(line.rstrip("\n"))
                return
            style = {"ERROR": "red", "WARNING": "yellow", "DEBUG": "dim"}.get(
                rec.get("level", ""), ""
            )
            extra = {
                k: v for k, v in rec.items() if k not in ("ts", "level", "logger", "msg", "exc")
            }
            text = Text(
                f"{rec.get('ts', '')} {rec.get('level', ''):<7} {rec.get('logger', '')}: {rec.get('msg', '')}",
                style=style,
            )
            if extra:
                text.append("  " + " ".join(f"{k}={v}" for k, v in extra.items()), style="dim")
            render.console.print(text)
            if rec.get("exc"):
                render.console.print(Text(rec["exc"], style="red dim"))

        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in deque(fh, maxlen=lines):
                show(line)
            if follow:
                try:
                    while True:
                        line = fh.readline()
                        if line:
                            show(line)
                        else:
                            time.sleep(0.5)
                except KeyboardInterrupt:
                    return

    @service_app.command("install")
    def service_install(
        ctx: typer.Context,
        system: bool = typer.Option(False, "--system", help="System-wide (Linux: needs root)"),
    ) -> None:
        """Start the daemon automatically (Linux: systemd unit; Windows: at sign-in, no admin needed)."""
        with handle_errors():
            result = install_autostart(state(ctx).paths, system=system)
        (render.success if result.ok else render.error)(
            result.message + (f" ({result.path})" if result.path else "")
        )
        if not result.ok:
            raise typer.Exit(1)

    @service_app.command("uninstall")
    def service_uninstall(
        ctx: typer.Context, system: bool = typer.Option(False, "--system")
    ) -> None:
        """Remove automatic startup."""
        with handle_errors():
            result = uninstall_autostart(system=system)
        (render.success if result.ok else render.error)(result.message)

    @service_app.command("status")
    def service_status(ctx: typer.Context) -> None:
        """Show whether automatic startup is installed."""
        render.console.print(autostart_status(state(ctx).paths))

    app.add_typer(service_app, name="service")
