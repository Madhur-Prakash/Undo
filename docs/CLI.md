<div align="center" markdown>

# CLI reference

**Every `undo` command, option, setting and terminal-dashboard key.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Command](https://img.shields.io/badge/command-undo-6A5ACD)
![Dashboard](https://img.shields.io/badge/dashboard-undo%20tui-6A5ACD)
![JSON](https://img.shields.io/badge/output-text%20%C2%B7%20--json-555)
![For](https://img.shields.io/badge/for-users%20%C2%B7%20scripts-2E7D32)

[Docs home](README.md) · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · **CLI** · [Storage](STORAGE.md) · [Troubleshoot](TROUBLESHOOTING.md) · [API](API.md) · [Architecture](ARCHITECTURE.md) · [Develop](DEVELOPMENT.md)

</div>

---

* Step-by-step recipes: [Recovery](RECOVERY.md).
* First-time setup: [Installation](INSTALLATION.md).
* The same operations over HTTP: [Local API](API.md).

**On this page**

* [Global options](#global-options)
* [Exit codes](#exit-codes)
* [Setup](#setup)
* [Tracking](#tracking)
* [Daemon](#daemon)
* [History](#history)
* [Restoration](#restoration)
* [Snapshots](#snapshots)
* [Storage](#storage)
* [Exclusions](#exclusions)
* [Settings](#settings)
* [Terminal UI](#terminal-ui)

---

## Global options

```text
undo [--data-dir DIR] [--local] COMMAND ...
```

| Option | Effect |
|---|---|
| `--data-dir DIR` (env `UNDO_HOME`) | Use this data directory |
| `--local` | Never talk to the daemon; writes then need the daemon to be stopped |
| `--json` (most commands) | Pure JSON output, for scripts |

* **With a daemon running**, commands go through its API.
* **Without one**, they run in-process and take the data-directory lock for writes.
* The output is identical either way.

!!! tip "Tip"
    `--json` never asks questions, so commands that would ask first (`deinit`, `forget`, `delete-versions`, `storage gc`) need `-y` with it:

    ```sh
    undo forget ./old-logs -y --json
    undo storage gc -y --json
    ```

## Exit codes

| Code | Meaning |
|---|---|
| `0` | success |
| `1` | general error, or failures during the operation |
| `2` | invalid input (bad option, invalid setting value) |
| `3` | not set up yet (`undo setup`) |
| `4` | not found |
| `5` | conflict (e.g. a restore destination exists; nothing was overwritten) |
| `6` | data directory locked by another process |
| `7` | daemon not running or unreachable |
| `8` | storage integrity problem (`undo storage verify` found damage) |
| `9` | API authentication failed |
| `130` | interrupted |

## Setup

| Command | Description |
|---|---|
| `undo setup` | Create the data directory, settings, database (migrations) and API token. Safe to run again. |
| `undo config [--path] [--json]` | Show data, settings and log locations, the daemon URL, the autostart state. |
| `undo doctor [--json]` | Health checks; exit `1` on errors. |

`undo doctor` checks: writability, database integrity, disk space, token permissions, roots, stored-data health, the monitoring backend, inotify limits.

## Tracking

| Command | Description |
|---|---|
| `undo init PATH [--no-scan]` | Track a folder and everything below it. |
| `undo pause PATH\|ID` | Stop recording changes in a tracked folder; history kept. |
| `undo resume PATH\|ID` | Record changes again (rescans first). |
| `undo deinit PATH\|ID [-y]` | Remove a folder from Undo: stop tracking and delete its history. |
| `undo roots` | List roots with file and version counts, last scan and monitoring mode. |
| `undo scan [PATH\|ID] [--deep]` | Reconcile now: all roots, one root, or a subfolder. `--deep` re-hashes every file. |
| `undo skipped [--root R] [-n N]` | Files not captured, and why. |

**`undo init`:**

* Relative paths such as `.` are resolved first.
* Refused: overlapping folders, the data directory, and (installed builds) Undo's program folder.
* With the daemon running, the first scan happens in the background; without it, in the terminal. `--no-scan` skips it.
* Choosing what to track: [Installation › Choosing what to track](INSTALLATION.md#choosing-what-to-track).

**`undo skipped` reasons:** `excluded:<pattern>`, `too_large`, `permission_denied`, `symlink_not_followed`, `temporarily_unavailable` ([what to do](TROUBLESHOOTING.md#capturing-changes)).

### Pause, resume and deinit

| | `undo pause PATH` | `undo deinit PATH` |
|---|---|---|
| New changes saved | no | no |
| History and snapshots | kept | **deleted** |
| Listed in `undo roots` | yes, *disabled* | no |
| Disk space | unchanged | freed by `undo storage gc` |
| Undo it | `undo resume PATH` | `undo init PATH` (new history) |

* `undo resume` rescans the folder, so changes made while it was paused are recorded then.
* `undo deinit` shows how many versions will be deleted and asks first (`-y` skips the question). Your files are never touched.
* A paused folder still counts as tracked: `undo init` on it says to resume it, and folders inside or around it are refused until it is removed with `undo deinit`.

!!! note "Important"
    `PATH` must be the tracked folder itself (or its id from `undo roots`). A path *inside* one is refused, so a typo cannot pause or delete a whole folder.
    * Delete only a subfolder's history: `undo forget SUBFOLDER`.
    * Stop recording a subfolder: `undo exclude add PATTERN`.

**The same actions everywhere:**

| | App (*Overview* › folder) | TUI (*Roots*) | CLI |
|---|---|---|---|
| Pause | pause icon | `e` | `undo pause PATH` |
| Resume | play icon | `e` | `undo resume PATH` |
| Delete history (all, or older than a date) | broom icon | `f` | `undo forget PATH` |
| Skipped files, and why | block icon (all folders: *Skipped files* card) | `k` | `undo skipped [--root PATH]` |
| Remove from Undo | remove icon (circle with a minus) | `X` | `undo deinit PATH` |

```sh
undo pause ~/projects/site
undo resume ~/projects/site
undo deinit ~/projects/old-site      # asks first
undo storage gc                      # frees the space
```

## Daemon

| Command | Description |
|---|---|
| `undo start [-f/--foreground]` | Start the background daemon (detached), or run it in this terminal. |
| `undo stop` | Graceful shutdown through the API. |
| `undo restart` | Stop and start. |
| `undo status [--json]` | Daemon state, queue, watchers, recent errors, totals, the automatic-snapshot schedule with its next run, whether a newer Undo is out, and when the daemon was last down (`last down`). Works without a daemon. |
| `undo update-check [--json]` | Ask GitHub now whether a newer Undo release is out. |
| `undo logs [-n N] [-f] [--raw]` | Show or follow the JSON log, pretty-printed. |
| `undo service install [--system]` | Start the daemon automatically, and now. |
| `undo service status` | Whether autostart is installed. Windows: the registered command, and whether the tray icon is running. Linux: `systemctl --user is-enabled undo`. |
| `undo service uninstall [--system]` | Remove autostart. A running daemon keeps running until `undo stop`. |

**`undo service install`:**

* Linux: a systemd user unit; `--system` (as root) installs a system unit ([both options](INSTALLATION.md#5-start-the-daemon-and-keep-it-running)).
* Windows: the value `Undo` in your per-user Run key; starts the [tray icon](INSTALLATION.md#the-tray-icon) at sign-in, which runs the daemon and starts it again after sleep. No admin needed ([details](INSTALLATION.md#starting-at-sign-in)).
* It also starts the daemon (and on Windows the tray icon) right away.

**`undo-daemon` options** (the daemon program itself; `python -m undo_core.daemon` from source):

| Option | What it does |
|---|---|
| `--data-dir DIR` | The data directory to use |
| `--tray` | Windows: the tray icon and guardian. Starts the daemon, checks it every 15 seconds and after waking from sleep, and starts it again if it ended. What autostart runs. |
| `--guard` | The same guardian without an icon, on any OS: for setups without systemd |

* A daemon that keeps failing is retried less often each time (30 s, 1 min, 2 min, up to 30 min); see `logs/guardian.log`.

* A daemon stopped on purpose (`undo stop`, *Stop* in the app or the tray) stays stopped until you start it.
* Only one guardian runs per data directory.

**Update check** (`undo update-check`, and the `updates` line of `undo status`):

* Only GitHub's public list of Undo releases is read; nothing about your files or settings is sent.
* The daemon checks by itself at most every 6 hours and saves the answer; `undo status` and the app show it without going online.
* `undo update-check` always asks now.

Turn the automatic check off:

```sh
undo settings set updates.check false
```

## History

| Command | Description |
|---|---|
| `undo history PATH [-n N]` | File summary, former paths and every version (operation, time, size, hash). |
| `undo versions PATH` | Compact list of version ids. |
| `undo files [QUERY] [--root R] [-d] [-s KEY] [-r]` | List tracked files. |
| `undo log [-n N] [--since 1d] [--root R] [-s KEY] [-r]` | Recent changes across roots, newest first. `--sort` by `time`, `path`, `size` or `operation`. |
| `undo search QUERY` | Match current and former paths. |
| `undo show VERSION` | Version details: hash, compression, storage, references, neighbours. |
| `undo merge VERSION [PATH] [--all disk\|version] [-y]` | Resolve a restore like a merge conflict. |
| `undo merge-drafts [--discard PATH]` | List saved merges (unfinished or resolved), or delete one. |
| `undo diff-file VERSION [PATH] [-u]` | Compare a version with the file on disk. |
| `undo diff A B [-u]` | Compare two versions side by side. |
| `undo cat VERSION` | Print a text version. |
| `undo open VERSION [-p] [-y] [--json]` | Open a version in its default app (video player, image viewer, PDF reader, …) through a temporary copy. |
| `undo open --clean` | Delete all temporary copies now. |
| `undo export VERSION --to DIR\|FILE.zip [--overwrite]` | Write one version of a file into a `.zip`, checked against its hash. |
| `undo forget PATH [--before TIME] [--dry-run] [-y]` | Remove a file's or folder's history. |
| `undo delete-versions ID... [-y]` | Delete single versions. Refuses a file's latest version (use `forget`) and versions in a snapshot. |

<details>
<summary><b>Details: files, diff, merge, open, export, forget</b></summary>

**`undo files --sort` (`-s`):** `path` (default), `modified`, `size`, `version` (latest change), `versions` (number of versions). `-r` reverses, `-d` includes deleted files.

**`undo diff` and `undo diff-file`:**

* Side by side, changed characters highlighted, with a `+added -removed` summary.
* `-u`, or a terminal under 100 columns, prints a unified diff.
* Line-ending changes (CRLF/LF) are ignored and reported in the summary.
* `undo diff-file`: left is the file now, right the version, i.e. what restoring it would change. Default path: the file's current location. Only files inside tracked folders.

**`undo merge`** ([the full workflow](RECOVERY.md#comparing-and-resolving-conflicts)):

* For each difference: `d` keep disk, `v` use version, `b` both. `--all disk|version` answers all at once.
* Then: `w` save the resolution (the file is not changed), show the result, edit it in your editor, save progress, or discard.
* Apply a resolution by restoring that version (or a folder or snapshot restore):

  ```sh
  undo restore PATH --version N
  ```

* Offers to resume saved progress.
* Tracked files only; not binary; at most 2 MiB.

**`undo open`** ([where copies go](STORAGE.md#opened-copies)):

* Writes a **read-only temporary copy** under `<data dir>/opened/` and opens that. The tracked file is not touched and no version is recorded.
* `-p` (`--print-path`) makes the copy and prints its path without opening it.
* A script or program (`.bat`, `.cmd`, `.ps1`, `.exe`, `.lnk`, `.sh`, `.py` and similar) **runs** when opened, so Undo asks first; answering no prints the path. `-y` (`--yes`) skips the question. The TUI and the app ask too.
* On a Linux server or over SSH (no desktop) it prints the path instead.
* Copies are deleted after an hour, when the daemon starts or stops, or with `--clean`. A copy still open in an app that locks it (Windows) is deleted on a later pass.
* A version that records a deletion has no content: open an earlier one.

**`undo export`:**

* `--to` is an existing folder (the `.zip` is named `FILE.vID.zip`, e.g. `report.docx.v42.zip`) or a full path ending in `.zip`.
* Each file is checked against its hash while it is written; the `.zip` appears under its name only when complete.
* An existing `.zip` is replaced only with `--overwrite`.
* The file keeps its modification time inside the `.zip`.

**`undo forget`:**

* `--before` (ISO, or relative such as `30d`, `2w`) removes only older versions and keeps each file's latest version.
* Shows a preview and asks first; snapshot versions are kept.
* Files that still exist start a new history.

</details>

## Restoration

| Command | Description |
|---|---|
| `undo restore PATH` | Latest stored content (file) or current state (folder). |
| `undo restore PATH --version ID` | A specific version. |
| `undo restore PATH --at TIME` | State at a time (ISO, or relative: `30m`, `2h`, `3d`, `1w`). Works for folders. |
| `undo restore PATH --before ID` | The version before the given one. |
| `undo restore PATH --to DEST` | Restore elsewhere (an existing folder, or a path ending in `/`). |
| `undo restore PATH --overwrite [-y]` | Replace existing files (plan shown, asks first unless `-y`). |
| `undo restore PATH --dry-run` | Show the plan only. |
| `undo recover` | List deleted files with recoverable content. |
| `undo recover PATH [--to DEST] [--overwrite] [--dry-run]` | Recover a deleted file, or all deleted files below a folder. |

Recipes, conflicts and guarantees: [Recovery](RECOVERY.md).

## Snapshots

| Command | Description |
|---|---|
| `undo snapshot create --name NAME [--root R] [-d TEXT] [--no-scan]` | Scan the root, then record every file's current version. |
| `undo snapshot list [--root R] [-s KEY] [-r]` | List snapshots, newest first. `--sort` by `created`, `name`, `root`, `files` or `size`. |
| `undo snapshot show ID\|NAME` | Files in the snapshot. |
| `undo snapshot diff [A] [B]` | Added, removed and modified between two snapshots. Leave them out (or give only A) to pick from a numbered list. |
| `undo snapshot schedule [off\|hourly\|daily\|weekly\|custom] [--at HH:MM] [--weekday DAY] [--every 6h] [--keep N]` | Show or set when automatic snapshots are taken. |
| `undo snapshot export ID\|NAME --to DIR\|FILE.zip [--overwrite]` | Write every file of a snapshot into a `.zip` (named after the snapshot when `--to` is a folder), each checked against its hash. |
| `undo snapshot restore ID\|NAME [--to DIR] [--path SUBDIR] [--overwrite] [--dry-run]` | Restore. |
| `undo snapshot rename ID\|NAME [NEW_NAME] [-d TEXT]` | Rename a snapshot and/or change its description (`-d ""` clears it). Names are unique per folder. |
| `undo snapshot delete ID\|NAME [-y]` | Delete (versions remain). |

**Snapshot names:**

* Matched ignoring case, spaces, `-` and `_`, so `try1` finds "try 1".
* Quote names with spaces, or use the id:

```sh
undo snapshot show "try 1"
undo snapshot show 1
```

### Automatic snapshots

```sh
undo snapshot schedule                                   # show it, with the next run
undo snapshot schedule daily --at 09:00                  # every day at 09:00 (local time)
undo snapshot schedule weekly --weekday fri --at 18:00   # every Friday at 18:00
undo snapshot schedule custom --every 6h                 # every 6 hours (90m, 2d, ...)
undo snapshot schedule hourly --keep 24                  # every hour, keep the last 24
undo snapshot schedule off
```

| Schedule | When a snapshot is taken |
|---|---|
| `off` | never (default) |
| `hourly` | an hour after the folder's previous automatic snapshot |
| `daily` with `--at HH:MM` | every day at that local time |
| `daily` without a time | 24 hours after the previous one |
| `weekly` | every `--weekday` (default Monday) at `--at` (default 00:00) |
| `custom` | every `--every`: a number and `m`, `h` or `d`, from `5m` to `365d` |

* Each folder's **first** automatic snapshot is taken within 5 minutes of turning it on; after that the schedule applies.
* The daemon checks every 5 minutes, so a snapshot comes up to 5 minutes after its time.
* A time missed while the computer was off is caught up soon after the daemon starts.
* A folder with **no changes** since its last automatic snapshot is skipped. Paused folders get none.
* Names look like `auto 2026-12-11 09:00`. `undo snapshot list` marks them in the *Auto* column; `--json` has `"automatic": true`.
* The same settings: `snapshots.schedule`, `snapshots.every`, `snapshots.at`, `snapshots.weekday`, `snapshots.keep` ([table](#settings)).

!!! note "Note"
    **Keep** (`--keep`, default 7): each folder keeps its newest *N* automatic snapshots; when a new one makes it *N + 1*, the oldest automatic one is deleted. Snapshots you create yourself are never deleted automatically and do not count.

!!! warning "Warning"
    No daemon, no automatic snapshots. Keep it running: [Installation › Starting at sign-in](INSTALLATION.md#starting-at-sign-in) (Windows) or [step 5](INSTALLATION.md#5-start-the-daemon-and-keep-it-running) (Linux).

## Storage

| Command | Description |
|---|---|
| `undo storage stats` | Sizes, savings by deduplication and compression, health, last maintenance. |
| `undo storage verify [--quick] [--no-repair]` | Integrity verification (exit `8` on damage). |
| `undo storage gc [--dry-run] [--retention] [-y]` | Garbage collection, optionally applying retention first. |
| `undo storage retention [--dry-run]` | Apply the retention policy only. |

How retention and garbage collection work: [Storage](STORAGE.md#retention).

## Exclusions

| Command | Description |
|---|---|
| `undo exclude add PATTERN [--root R]` | `name/` folder name, `*.ext` glob, `a/b` relative path, `/abs/path`. |
| `undo exclude remove PATTERN [--root R]` | Remove a user pattern, or a default one from `exclusions.defaults`. Built-ins cannot be removed. |
| `undo exclude list [--root R]` | All active rules with their source (builtin / default / user). |

## Settings

* Stored in `config.json` in the data directory.
* Every setting below is also on the app's **Settings** page; exclusion patterns are on its **Exclusions** card.

```sh
undo config --path                  # where config.json is
undo settings show [SECTION|KEY]    # current values
undo settings set KEY VALUE         # change one
```

* Sizes accept units (`500MB`, `2GiB`).
* Lists accept JSON or comma-separated values.
* `none` clears optional values.

!!! warning "Warning"
    **Setting a list replaces it** (`compression.skip_extensions`, `exclusions.defaults`). Show it first, then set the full list with your change:

    ```sh
    undo settings show exclusions.defaults
    ```

| Key | Default | |
|---|---|---|
| `compression.enabled` / `compression.level` | true / 3 | Zstandard |
| `compression.min_size` / `skip_extensions` | 64 B / archives, images, video … | stored uncompressed |
| `chunking.enabled` / `chunk_size` / `min_file_size` | false / 4 MiB / 16 MiB | chunk-level dedup |
| `capture.max_file_size` | 4 GiB | larger files are skipped (`too_large`) |
| `capture.debounce_seconds` / `stable_seconds` | 1.0 / 0.5 | event debounce / stability wait |
| `capture.retry_seconds` / `max_retries` | 2.0 / 5 | busy files |
| `capture.max_concurrent` | 2 | capture workers (CPU/IO budget) |
| `monitor.reconcile_interval_seconds` | 3600 | periodic full scan |
| `monitor.initial_scan` | true | reconcile at daemon start |
| `monitor.force_polling` / `polling_interval_seconds` | false / 10 | polling mode |
| `monitor.event_queue_size` | 10000 | bounded event queue |
| `monitor.follow_symlinks` / `exclude_hidden` | false / false | |
| `retention.keep_all` | true | keep every version (rules below off) |
| `retention.keep_last` / `keep_days` / `daily_days` / `weekly_weeks` | none | retention rules; a version is kept if any rule keeps it ([details](STORAGE.md#retention)) |
| `retention.max_storage_bytes` | none | storage quota, e.g. `50GB` |
| `retention.interval_seconds` | 86400 | how often retention runs (first run 10 min after the daemon starts) |
| `exclusions.defaults` | see below | default exclusion patterns |
| `exclusions.defaults_version` | 3 | internal: version of the default list (see below) |
| `api.host` / `api.port` | 127.0.0.1 / 47821 | loopback only unless `api.allow_remote` |
| `api.allow_remote` | false | allow a non-loopback `api.host`. Not recommended: plain HTTP, so the token and your files cross the network unencrypted, and whoever has the token can read and restore any file. Only over a VPN or an SSH tunnel; Undo warns when it is on |
| `daemon.autostart` | true | the app and TUI start the daemon when needed |
| `daemon.gc_interval_seconds` / `gc_grace_seconds` | 86400 / 3600 | |
| `daemon.verify_interval_seconds` | 0 | scheduled verification (0 = off) |
| `daemon.log_level` | INFO | |
| `ui.theme` | system | the app's theme |
| `snapshots.schedule` | off | automatic snapshots: `off`, `hourly`, `daily`, `weekly`, `custom` ([details](#automatic-snapshots)) |
| `snapshots.every` | 6h | for `custom`: how often (`90m`, `6h`, `2d`; 5m to 365d) |
| `snapshots.at` | (empty) | for `daily` / `weekly`: local time, `HH:MM`; empty: daily is 24 h after the last one, weekly is midnight |
| `snapshots.weekday` | mon | for `weekly`: `mon` … `sun` |
| `snapshots.keep` | 7 | automatic snapshots kept per folder (1–1000) |
| `updates.check` | true | check GitHub for a newer release, at most every 6 hours ([details](#daemon)) |

<details>
<summary><b>Default exclusions</b> (<code>exclusions.defaults</code>)</summary>

* Version control and tool caches: `.git/`, `.svn/`, `__pycache__/`, `.mypy_cache/`, …
* Temporary and log files: `*.tmp`, `*.swp`, `~$*`, `*.log`, …
* Python: `*.whl`, `*.egg-info/`, `site-packages/`, `venv/`, `.venv/`, `*.pyc`
* Node: `node_modules/`, `.npm/`, `.pnpm-store/`, `.yarn/`
* Rust: `target/`, `.cargo/`, `.rustup/`, `*.crate`

```sh
undo exclude list                   # all of them, with their source
undo exclude remove "target/"       # e.g. if your own folder is called target
```

* `exclusions.defaults_version` records which version of this list yours matches.
* New defaults are added once on upgrade; a default you removed never comes back.

</details>

## Terminal UI

`undo tui` opens a full-screen dashboard. It works over SSH.

```sh
undo tui
```

!!! tip "Tip"
    Restores always show a **Preview** first, and replacing existing files needs the *Overwrite* tick.

**Everywhere**

| Key | Action |
|---|---|
| `1`–`7` | switch tabs: Dashboard, Roots, Files, History, Snapshots, Storage, Settings |
| `u` | saved merges (`Enter` open, `x` discard) |
| `F5` / `Ctrl+R` | refresh |
| `q` | quit |

* Dashboard: *Check for updates* asks GitHub now; the line below the daemon details says whether a newer Undo is out.

**Roots**

| Key | Action |
|---|---|
| `a` | add a folder |
| `s` | scan |
| `e` | pause / resume |
| `f` | delete history of the folder or a subfolder (all, or older than e.g. `30d`) |
| `k` | skipped files: not captured, and why (`undo skipped --root`) |
| `X` | remove from Undo (deinit: deletes its history; asks first) |

**Files**

* Type to search · tick *Include deleted* · `Enter` opens the file's history.

**File history**

| Key | Action |
|---|---|
| `v` | view content |
| `o` | open in its app (like `undo open`) |
| `e` | export the version as a `.zip` (like `undo export`) |
| `i` | details |
| `r` | restore |
| `d` | compare with the previous version |
| `c` | compare with the file on disk |
| `m` | merge into the file |
| `x` | delete this version (not the latest) |
| `f` | delete the file's history |
| `Esc` | back |

**Snapshots**

| Key | Action |
|---|---|
| `c` | create |
| `d` | compare: pick the other snapshot from a dropdown (starts on the previous snapshot of the same folder) |
| `r` | restore |
| `n` | rename |
| `e` | export as `.zip`: type a folder (starts on your Downloads folder) or a path ending in `.zip`; asks before replacing an existing `.zip` |
| `s` | automatic snapshots (see below) |
| `x` | delete |

* The *Auto* column marks automatic snapshots.
* The line above the buttons shows the schedule and the next run.

**Automatic snapshots form** (`s`, or `Enter` on any `snapshots.*` row in *Settings*):

| Choice | Button | Then asks for |
|---|---|---|
| Off | Save | (saved straight away) |
| Every hour | Save | (saved straight away; to change *keep*, edit `snapshots.keep` in *Settings*) |
| Every day | Next | a time (empty: 24 hours after the last one) and how many to keep |
| Every week | Next | a day, a time and how many to keep |
| Custom interval | Next | the interval (`90m`, `6h`, `2d`) and how many to keep |

**Create snapshot form** (`c`):

| Field | What to enter |
|---|---|
| Name | Required. Must be unique within the folder. |
| Description | Optional. |
| Root | The folder to snapshot. Pick it from the list of tracked folders; the first one is selected to start with. |

Press *Create*: Undo scans the folder, then records every file's current version, the same as `undo snapshot create`.

**Restore preview**

| Key | Action |
|---|---|
| `c` | compare the selected file with the disk |
| `m` | resolve it in the merge editor |
| `t` | cycle the filter (all, conflict, error, overwrite, create, identical) |

* Conflicts and errors are listed first.

**Merge editor**

| Key | Action |
|---|---|
| `n` / `p` | next / previous difference |
| `1` / `2` / `3` | keep disk / use version / both |
| `a` / `v` | all disk / all version |
| `e` | edit the result (`Esc` back) |
| `Ctrl+S` | save resolution (the file is not changed; restoring the version applies it) |
| `Ctrl+D` | save progress |
| `q` | close (asks about unsaved changes) |

**Settings**

* `Enter` on a setting changes it. Settings with fixed values (`daemon.log_level`, `ui.theme`) and on/off settings use a dropdown.
* `Enter` on any `snapshots.*` row opens the [automatic snapshots form](#terminal-ui).
* After a change the cursor stays on the same setting; the list does not jump to the top.

**Storage**

* Buttons: Verify · GC preview · Run GC · Retention preview · Apply retention · Checks (`undo doctor`) · Clear opened (`undo open --clean`).

---

<div align="center" markdown>

[← Previous: Recovery](RECOVERY.md) · [Docs home](README.md) · [Next: Storage →](STORAGE.md)

</div>
