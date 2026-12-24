<div align="center" markdown>

# Architecture

**How Undo is put together: the components, how the clients talk to the daemon, and the rules that keep data safe under concurrency.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI 0.165](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![SQLAlchemy 2.1](https://img.shields.io/badge/SQLAlchemy-2.1-D71F00?logo=sqlalchemy&logoColor=white)
![Pydantic 2.14](https://img.shields.io/badge/Pydantic-2.14-E92063?logo=pydantic&logoColor=white)
![SQLite WAL](https://img.shields.io/badge/SQLite-WAL-003B57?logo=sqlite&logoColor=white)
![Textual 8.2](https://img.shields.io/badge/Textual-8.2-5A4FCF)
![Flutter 3.47](https://img.shields.io/badge/Flutter-3.47-02569B?logo=flutter&logoColor=white)
![For](https://img.shields.io/badge/for-developers-B8860B)

[Docs home](README.md) · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · [CLI](CLI.md) · [Storage](STORAGE.md) · [Troubleshoot](TROUBLESHOOTING.md) · [API](API.md) · **Architecture** · [Develop](DEVELOPMENT.md)

</div>

---

* **One source of truth:** the Python backend (`backend/src/undo_core`).
* **Three clients with no business logic:**
  * the CLI (`cli/undo_cli`);
  * the Textual TUI (`cli/undo_cli/tui`);
  * the Flutter desktop app (`gui/undo_desktop`).

```text
                 ┌───────────────────────────── undo daemon (one per data directory) ─────────────────────────────┐
 Filesystem ───► │ WatcherManager ──► EventProcessor ──► CaptureEngine ──► BlobStore ──► blobs/, chunks/          │
                 │   (watchdog)        (queue, debounce,   (locks, retries,   (BLAKE3, zstd,                       │
                 │                      backpressure)       stability)         staging, verify)                    │
                 │        ▲                                      │                                                 │
                 │        │ ReconcileQueue ◄── Scheduler          ▼                                                 │
                 │        └── Reconciler (scans) ───────► version_manager ──► SQLite (WAL) undo.db                  │
                 │                                                                   ▲                             │
                 │                       UndoService (facade) ───────────────────────┘                             │
                 │                              ▲                                                                  │
                 │                    FastAPI app (127.0.0.1, bearer token)                                        │
                 └──────────────────────────────┼─────────────────────────────────────────────────────────────────┘
                                                │ HTTP /api/v1
                         ┌──────────────────────┼──────────────────────┐
                    undo CLI (Rich)        undo tui (Textual)     Flutter GUI (Riverpod, Dio)
```

**On this page**

* [Components](#components)
* [Communication](#communication)
* [Concurrency model](#concurrency-model)
* [Event flow](#event-flow)
* [Reconciliation](#reconciliation)
* [Scheduled jobs (daemon)](#scheduled-jobs-daemon)
* [Packaging](#packaging)
* [Keeping the daemon running](#keeping-the-daemon-running)

---

## Components

| Package | Responsibility |
|---|---|
| `config/` | Pydantic `Settings` persisted to `config.json` (atomic writes, validation, live reload); defaults; API token |
| `database/` | SQLAlchemy models, WAL engine with `BEGIN IMMEDIATE` writers, ordered migrations, query repositories |
| `storage/` | `BlobStore`, compression, deduplication, verification, garbage collection |
| `versioning/` | Capture, version bookkeeping, history, snapshots, retention, diff, forget, schedules |
| `filesystem/` | Exclusions, scanner, reconciler, event processor, watchers |
| `recovery/` | Safe restore, folder and snapshot restore, deleted files, merge, opened copies, export to `.zip` |
| `daemon/` | Process lock, health counters, scheduler, startup recovery and discovery (`lifecycle.py`), `DaemonManager` |
| `api/` | FastAPI app factory, auth dependency, request schemas, routes |
| `platform/` | Paths, permissions, autostart (systemd; Windows Run key) |
| `service.py` | `UndoService`: the only API the outside world uses; returns models from `domain.py` |
| `updates.py` | Update check: the newest release from GitHub's public API, compared with this version |
| `context.py` | Composition root wiring one data directory's components |

**Inside the packages:**

* `storage/`: `BlobStore` ingests, verifies and reads content, and pins it during restores; chunk deduplication accounting ([how storage works](STORAGE.md#capture-and-publishing)).
* `versioning/`:
  * `CaptureEngine`: safe capture;
  * `version_manager`: create, modify, delete and move bookkeeping;
  * `forget`: removing history on purpose;
  * `schedule`: when automatic snapshots are due (intervals, a time of day, a weekday), the next run, and the schedule in words.
* `filesystem/`: `Reconciler`, `EventProcessor`, `WatcherManager`; platform adapters `linux.py` (inotify limits) and `windows.py` (ReadDirectoryChangesW, USN probe).
* `recovery/`:
  * restore safety primitives, file and tree restore, point-in-time and snapshot resolution, deleted files;
  * `merge`: resolve a restore like a merge conflict;
  * `opened`: temporary read-only copies for `undo open`, removed after an hour and when the daemon starts or stops;
  * `export`: a snapshot or version written into a `.zip`, each file checked against its hash, written to a temporary file and renamed into place when complete.
* `database/migrations/`: ordered `mNNNN_*.py` files with `upgrade(conn)`, recorded in `schema_migrations`, applied every time a data directory is opened.

## Communication

**Daemon ↔ clients:**

* The daemon binds the API to `127.0.0.1` (a configurable loopback address; non-loopback needs `api.allow_remote`).
* Every route except `/api/v1/ping` needs `Authorization: Bearer <token>`.
* The token is generated at `undo setup` and stored in `<data>/api_token` with owner-only permissions (chmod 600 / icacls).
* The daemon writes `<data>/daemon.json` (pid, host, port) for discovery; clients ping it and read the token.
* Endpoints: [Local API](API.md).

**CLI without a daemon:**

* `undo_cli.client.get_backend()` returns a `RemoteBackend` when a daemon answers, otherwise a `LocalBackend` running `UndoService` in-process.
* Both expose `call(op, **kwargs)` with the same operation names and return identical JSON, so rendering code does not know which is used.
* A local *write* first takes the data-directory process lock. If a daemon owns it, the command is routed to the daemon instead, so two processes never write concurrently.

**GUI:**

* `Discovery` reads `daemon.json` and `api_token`.
* If no daemon answers and `daemon.autostart` is on, it starts one, once:
  * the installed app runs its bundled `backend\undo-daemon.exe --setup`, which creates the data directory on first use and opens no console window;
  * a development build runs `undo setup` + `undo start` (`$UNDO_CLI`, else `undo` on `PATH`).
* A watchdog re-checks the connection every 15 s.

**Path arguments** are resolved to absolute paths by the client before they are sent, because the daemon has its own working directory.

## Concurrency model

| Rule | How |
|---|---|
| **One daemon per data directory** | An OS-level exclusive lock (`fcntl.flock` / `msvcrt.locking`) on `undo.lock`, held for the daemon's lifetime. The kernel releases it when the process dies, so stale PID files can never block a restart; the PID is informational only. |
| **One writer to metadata** | Writes use `BEGIN IMMEDIATE` (serialised across processes by SQLite) plus an in-process lock. Readers use WAL snapshots and never block writers. |
| **No slow I/O inside write transactions** | Files are hashed and compressed before the short transaction that records the result. |
| **Per-file capture locks** | `KeyedLocks` make duplicate events for one file serialise; a per-hash lock makes concurrent captures of identical content store it once. |
| **Bounded resources** | Event queue (`monitor.event_queue_size`), capture workers (`capture.max_concurrent`), reconciliation workers, streaming I/O with 1 MiB buffers. |

## Event flow

1. watchdog delivers an event to `_Handler` → `RawEvent` → `EventProcessor.submit()`.
   * If the queue is full, the event is dropped, counted, and a reconciliation of the root is requested: backpressure without losing changes.
2. The dispatcher thread turns created and modified events into *pending captures* keyed by path.
   * New events slide the deadline by `capture.debounce_seconds`, capped at 30 s so continuously written files still get captured.
   * Deletes and moves update metadata directly.
   * A new or moved-in directory triggers a subtree reconciliation.
3. The debounce thread hands due captures to a bounded thread pool running `CaptureEngine.capture`.

## Reconciliation

`Reconciler.reconcile(root, prefix, deep)` brings the database in line with the folder:

* **Scans** the tree and compares it with the database.
* **Detects renames:** filesystem identity confirmed by name and size, then a unique content-hash match ([what users see](RECOVERY.md#renames-and-moves)).
* **Captures** new and changed files. Size + mtime is the cheap change detector; `deep` mode re-hashes everything.
* **Records deletions.**

!!! note "Important"
    If the root itself is missing (for example an unmounted drive), the scan aborts instead of recording mass deletions.

**It runs:**

* at daemon start (`monitor.initial_scan`);
* every `monitor.reconcile_interval_seconds`;
* after an event-queue overflow;
* for new or moved-in directories.

## Scheduled jobs (daemon)

| Job | Interval setting | Purpose |
|---|---|---|
| reconcile | `monitor.reconcile_interval_seconds` | full rescan of enabled roots |
| retention | `retention.interval_seconds` | apply policy (then GC if versions were removed) |
| gc | `daemon.gc_interval_seconds` | delete unreferenced data |
| verify | `daemon.verify_interval_seconds` (0 = off) | full integrity verification |
| maintenance | 30 s | restart dead observers, sync watches with roots, purge stale pins, delete expired opened copies |
| checkpoint | 10 min | WAL checkpoint (`TRUNCATE`), run outside any transaction |
| heartbeat | 1 min | write `daemon.heartbeat`, so the next start knows when and how the daemon last ended |
| snapshots | 5 min while `snapshots.schedule` is not `off` | take the automatic snapshots that are due (skipping folders with no changes), then prune to `snapshots.keep` |
| update-check | 1 h while `updates.check` is on | ask GitHub for the newest release; a check from the last 6 hours is reused, so GitHub is asked at most every 6 hours |

* Intervals are re-read every cycle, so settings changes apply live.
* Jobs run in two lanes, one thread each: `retention`, `gc` and `verify` in the *storage* lane, the rest in the main lane. A full verify that takes hours no longer holds up maintenance, automatic snapshots, checkpoints or the heartbeat; storage jobs still run one at a time.
* Daily and weekly retention count **local** calendar days and weeks. Weekly snapshot times stay at the set local time across daylight-saving changes.
* Due times are worked out from the stored data (the newest automatic snapshot, the time of the last update check), not from when the daemon started, so restarts do not delay or repeat them.
* What the settings mean for users: [CLI › Settings](CLI.md#settings).

## Packaging

**Windows** (`gui/installer/Undo.iss`, Inno Setup 7):

* Bundles the Flutter release build (`Undo.exe`) with a PyInstaller build of the backend (`Undo.spec`).
* The backend build has `undo.exe` (console: CLI + TUI) and `undo-daemon.exe` (windowless), sharing one `_internal/`.
* In a frozen build, `daemon_command()` points at `undo-daemon.exe`, for `undo start` and for autostart.
* Autostart is the per-user Run key value `Undo`, which runs `undo-daemon.exe --tray`.
* Build steps: [Installation › Building the installer](INSTALLATION.md#building-the-installer).

**Linux:**

* `uv tool install ./cli --with ./backend`, or the release archive from `scripts/build.py` (wheels + `installer/install.sh`).
* Autostart is a systemd user unit, or a system unit through `services/linux/install_service.sh --system`.

## Keeping the daemon running

* **Guardian** (`daemon/guardian.py`): `undo-daemon --tray` (Windows, with a tray icon from `platform/tray_windows.py`, plain Win32 through ctypes) or `--guard` (headless, any OS).
  * Checks every 15 seconds; on Windows also on `WM_POWERBROADCAST` resume and session unlock.
  * Starts the daemon with `start_background` when it does not answer and no process holds `undo.lock`.
  * Holds `guard.lock`, so one guardian runs per data directory.
  * Leaves the daemon stopped while `daemon.stopped` exists.
  * Backs off when starts fail, or the daemon ends within 2 minutes of starting: the next try waits 30 s, then twice as long each time, up to 30 min (state `waiting`). A start from the tray resets it.
* **Why:** Windows can end windowless background processes during Modern Standby or shutdown; a process with a tray icon keeps running and restarts the daemon. Linux suspend pauses processes instead, and systemd's `Restart=on-failure` covers crashes.
* **Uptime record** (`daemon/uptime.py`):
  * the daemon writes `daemon.heartbeat` every minute (`{seen, running, reason}`), and `running: false` when it stops cleanly;
  * at start, a gap of 90 s or more becomes `daemon.downtime.json`: *ended unexpectedly* if the last heartbeat still said running, otherwise *stopped by you* or *stopped*;
  * `/daemon/shutdown` (`undo stop`, the app, the tray) writes `daemon.stopped`; the next daemon start, or a new guardian at sign-in, removes it;
  * `StatusInfo.last_downtime` carries it to `undo status`, the TUI and the app.

!!! note "Note"
    Installed builds refuse to track Undo's own data directory and program folder.

---

<div align="center" markdown>

[← Previous: Local API](API.md) · [Docs home](README.md) · [Next: Development →](DEVELOPMENT.md)

</div>
