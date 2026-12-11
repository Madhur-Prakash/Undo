# Architecture

> **Undo docs** · [Index](README.md) · [Installation](INSTALLATION.md) · [CLI](CLI.md) · [Recovery](RECOVERY.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Development](DEVELOPMENT.md) · **Architecture** · [Storage](STORAGE.md) · [API](API.md) · [Contributing](../CONTRIBUTING.md) · [Security](../SECURITY.md)
How Undo is put together: the components, how the clients talk to the daemon, and the rules
that keep data safe under concurrency.

* **One source of truth:** the Python backend (`backend/src/undo_core`).
* **Three clients with no business logic:**
  * the CLI (`cli/undo_cli`),
  * the Textual TUI (`cli/undo_cli/tui`),
  * the Flutter desktop app (`gui/undo_desktop`).

```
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

## Components

| Package | Responsibility |
|---|---|
| `config/` | Pydantic `Settings` persisted to `config.json` (atomic writes, validation, live reload); defaults; API token |
| `database/` | SQLAlchemy models, WAL engine with `BEGIN IMMEDIATE` writers, ordered migrations, query repositories |
| `storage/` | `BlobStore`, compression, deduplication, verification, garbage collection |
| `versioning/` | Capture, version bookkeeping, history, snapshots, retention, diff, forget |
| `filesystem/` | Exclusions, scanner, reconciler, event processor, watchers |
| `recovery/` | Safe restore, folder and snapshot restore, deleted files, merge, opened copies, export to .zip |
| `daemon/` | Process lock, health counters, scheduler, startup recovery and discovery (`lifecycle.py`), `DaemonManager` |
| `api/` | FastAPI app factory, auth dependency, request schemas, routes |
| `platform/` | Paths, permissions, autostart (systemd; Windows Run key) |
| `service.py` | `UndoService`: the only API the outside world uses; returns models from `domain.py` |
| `updates.py` | Update check: the newest release from GitHub's public API, compared with this version |
| `context.py` | Composition root wiring one data directory's components |

Inside the packages:

* `storage/`: `BlobStore` ingests, verifies and reads content and pins it during restores; chunk
  deduplication accounting.
* `versioning/`: `CaptureEngine` (safe capture), `version_manager` (create, modify, delete and
  move bookkeeping), `forget` (removing history on purpose), `schedule` (when automatic
  snapshots are due: intervals, a time of day, a weekday; the next run and the schedule in
  words).
* `filesystem/`: `Reconciler`, `EventProcessor`, `WatcherManager`; platform adapters `linux.py`
  (inotify limits) and `windows.py` (ReadDirectoryChangesW, USN probe).
* `recovery/`: restore safety primitives, file and tree restore, point-in-time and snapshot
  resolution, deleted files, `merge` (resolve a restore like a merge conflict), `opened`
  (temporary read-only copies for `undo open`, removed after an hour and when the daemon starts
  or stops), `export` (a snapshot or version written into a `.zip`: each file checked against
  its hash, written to a temporary file and renamed into place when complete).

## Communication

* **Daemon ↔ clients.** The daemon binds the API to `127.0.0.1` (configurable loopback address;
  non-loopback requires `api.allow_remote`). Every route except `/api/v1/ping` requires
  `Authorization: Bearer <token>`, the token being generated at `undo setup` and stored in
  `<data>/api_token` with owner-only permissions (chmod 600 / icacls). The daemon writes
  `<data>/daemon.json` (pid, host, port) for discovery; clients ping it and read the token.
* **CLI without a daemon.** `undo_cli.client.get_backend()` returns a `RemoteBackend` when a
  daemon answers, otherwise a `LocalBackend` running `UndoService` in-process. Both expose
  `call(op, **kwargs)` with the same operation names and return identical JSON, so rendering
  code does not know which is used. A local *write* first takes the data-directory process lock;
  if a daemon owns it the command is routed to the daemon instead, so two processes never write
  concurrently.
* **GUI.** `Discovery` reads `daemon.json`/`api_token`. If no daemon answers and
  `daemon.autostart` is on, it starts one once. The installed app runs its bundled
  `backend\undo-daemon.exe --setup`, which creates the data directory on first use and opens no
  console window. A development build runs `undo setup` + `undo start` (`$UNDO_CLI`, else
  `undo` on `PATH`). A watchdog re-checks the connection every 15 s.
* **Path arguments** are resolved to absolute paths by the client before they are sent, because
  the daemon has its own working directory.

## Concurrency model

* **Single daemon per data directory**: an OS-level exclusive lock (`fcntl.flock` /
  `msvcrt.locking`) on `undo.lock`, held for the daemon's lifetime. The kernel releases it when the
  process dies, so stale PID files can never block a restart; the PID is informational only.
* **Single writer to metadata**: writes use `BEGIN IMMEDIATE` (serialised across processes by
  SQLite) plus an in-process lock. Readers use WAL snapshots and never block writers.
* **No slow I/O inside write transactions**: files are hashed and compressed before the short
  transaction that records the result.
* **Per-file capture locks** (`KeyedLocks`) make duplicate events for one file serialise; a
  per-hash lock makes concurrent captures of identical content store it once.
* **Bounded resources**: event queue (`monitor.event_queue_size`), capture workers
  (`capture.max_concurrent`), reconciliation workers, streaming I/O with 1 MiB buffers.

## Event flow

1. watchdog delivers an event to `_Handler` → `RawEvent` → `EventProcessor.submit()`.
   If the queue is full the event is dropped, counted, and a reconciliation of the root is
   requested (backpressure without losing changes).
2. The dispatcher thread turns created/modified events into *pending captures* keyed by path;
   new events slide the deadline by `capture.debounce_seconds` (capped at 30 s so continuously
   written files still get captured). Deletes and moves update metadata directly; a new or
   moved-in directory triggers a subtree reconciliation.
3. The debounce thread hands due captures to a bounded thread pool running `CaptureEngine.capture`.

## Reconciliation

`Reconciler.reconcile(root, prefix, deep)` brings the database in line with the folder:

* **Scans** the tree and compares it with the database.
* **Detects renames:** filesystem identity confirmed by name and size, then a unique content-hash
  match.
* **Captures** new and changed files. Size + mtime is the cheap change detector; `deep` mode
  re-hashes everything.
* **Records deletions.** If the root itself is missing (for example an unmounted drive), the scan
  aborts instead of recording mass deletions.

It runs:

* at daemon start (`monitor.initial_scan`),
* every `monitor.reconcile_interval_seconds`,
* after an event-queue overflow,
* for new or moved-in directories.

## Scheduled jobs (daemon)

| Job | Interval setting | Purpose |
|---|---|---|
| reconcile | `monitor.reconcile_interval_seconds` | full rescan of enabled roots |
| retention | `retention.interval_seconds` | apply policy (then GC if versions were removed) |
| gc | `daemon.gc_interval_seconds` | delete unreferenced data |
| verify | `daemon.verify_interval_seconds` (0 = off) | full integrity verification |
| maintenance | 30 s | restart dead observers, sync watches with roots, purge stale pins |
| checkpoint | 10 min | WAL checkpoint (`TRUNCATE`), run outside any transaction |
| snapshots | 5 min while `snapshots.schedule` is not `off` | take the automatic snapshots that are due (skipping folders with no changes), then prune to `snapshots.keep` |
| update-check | 1 h while `updates.check` is on | ask GitHub for the newest release; a check from the last 6 hours is reused, so GitHub is asked at most every 6 hours |

Due times are worked out from the stored data (the newest automatic snapshot, the time of the
last update check), not from when the daemon started, so restarts do not delay or repeat them.


## Packaging

**Windows** (`gui/installer/Undo.iss`, Inno Setup 7):

* Bundles the Flutter release build (`Undo.exe`) with a PyInstaller build of the backend
  (`Undo.spec`).
* The backend build has `undo.exe` (console: CLI + TUI) and `undo-daemon.exe` (windowless),
  sharing one `_internal/`.
* In a frozen build, `daemon_command()` points at `undo-daemon.exe`, for `undo start` and for
  autostart.
* Autostart is the per-user Run key value `Undo`.

**Linux:**

* `uv tool install ./cli --with ./backend`, or the release archive from `scripts/build.py`
  (wheels + `installer/install.sh`).
* Autostart is a systemd user unit, or a system unit through
  `services/linux/install_service.sh --system`.

Installed builds refuse to track Undo's own data directory and program folder.
---

Related: [Storage](STORAGE.md) · [Local API](API.md) · [Development](DEVELOPMENT.md)
