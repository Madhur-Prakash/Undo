# CLI reference

> **Undo docs** · [Index](README.md) · [Installation](INSTALLATION.md) · **CLI** · [Recovery](RECOVERY.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Development](DEVELOPMENT.md) · [Architecture](ARCHITECTURE.md) · [Storage](STORAGE.md) · [API](API.md) · [Contributing](../CONTRIBUTING.md) · [Security](../SECURITY.md)
Every `undo` command, option and setting. For step-by-step recipes see
[Recovery](RECOVERY.md); for first-time setup see [Installation](INSTALLATION.md).

`undo [--data-dir DIR] [--local] COMMAND ...`

* `--data-dir` (env `UNDO_HOME`) selects the data directory.
* `--local` never talks to the daemon; writes then need the daemon to be stopped.
* When a daemon is running, commands go through its API; otherwise they run in-process and take the
  data-directory lock for writes. Output is identical either way.
* Most commands accept `--json` for automation. Its output is pure JSON, so commands that would
  ask first (`deinit`, `forget`, `delete-versions`, `storage gc`) need `-y` with `--json`:

```sh
undo forget ./old-logs -y --json
undo storage gc -y --json
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | general error / failures during the operation |
| 2 | invalid input (bad option, invalid setting value) |
| 3 | not set up yet (`undo setup`) |
| 4 | not found |
| 5 | conflict (e.g. restore destination exists; nothing was overwritten) |
| 6 | data directory locked by another process |
| 7 | daemon not running / unreachable |
| 8 | storage integrity problem (`undo storage verify` found damage) |
| 9 | API authentication failed |
| 130 | interrupted |

## Setup

| Command | Description |
|---|---|
| `undo setup` | Create data directory, settings, database (migrations) and API token. Idempotent. |
| `undo config [--path] [--json]` | Show data/settings/log locations, daemon URL, autostart state. |
| `undo doctor [--json]` | Health checks; exit 1 on errors (details below). |

## Tracking

| Command | Description |
|---|---|
| `undo init PATH [--no-scan]` | Track a folder and everything below it (details below). |
| `undo pause PATH\|ID` | Stop recording changes in a tracked folder; history kept. |
| `undo resume PATH\|ID` | Record changes again (rescans first). |
| `undo deinit PATH\|ID [-y]` | Remove a folder from Undo: stop tracking and delete its history. |
| `undo roots` | List roots with file/version counts, last scan and monitoring mode. |
| `undo scan [PATH\|ID] [--deep]` | Reconcile now (all roots, one root, or a sub-directory). `--deep` re-hashes every file. |
| `undo skipped [--root R] [-n N]` | Files not captured, and why. |

**Details:**

* `undo init`:
  * relative paths such as `.` are resolved first;
  * overlapping folders, the data directory and (installed builds) Undo's program folder are
    refused;
  * with the daemon running, the first scan happens in the background; without it, in the
    terminal (`--no-scan` skips it).
* `undo pause`, `undo resume`, `undo deinit`: see [Pause, resume and deinit](#pause-resume-and-deinit).
* `undo skipped` reasons: `excluded:<pattern>`, `too_large`, `permission_denied`,
  `symlink_not_followed`, `temporarily_unavailable`.
* `undo doctor` checks: writability, database integrity, disk space, token permissions, roots,
  stored-data health, monitoring backend, inotify limits.

### Pause, resume and deinit

| | `undo pause PATH` | `undo deinit PATH` |
|---|---|---|
| New changes saved | no | no |
| History and snapshots | kept | **deleted** |
| Listed in `undo roots` | yes, *disabled* | no |
| Disk space | unchanged | freed by `undo storage gc` |
| Undo it | `undo resume PATH` | `undo init PATH` (new history) |

* `undo resume` rescans the folder, so changes made while it was paused are recorded then.
* `undo deinit` shows how many versions will be deleted and asks first (`-y` skips the question).
  Your files are never touched.
* `PATH` must be the tracked folder itself (or its id from `undo roots`). A path *inside* one is
  refused, so a typo cannot pause or delete a whole folder:
  * delete only a subfolder's history: `undo forget SUBFOLDER`;
  * stop recording a subfolder: `undo exclude add PATTERN`.
* A paused folder still counts as tracked: `undo init` on it says to resume it, and folders
  inside or around it are refused until it is removed with `undo deinit`.

The same actions everywhere:

| | App (*Overview* › folder) | TUI (*Roots*) | CLI |
|---|---|---|---|
| Pause | pause icon | `e` | `undo pause PATH` |
| Resume | play icon | `e` | `undo resume PATH` |
| Delete history (all, or older than a date) | broom icon | `f` | `undo forget PATH` |
| Skipped files, and why | block icon (all folders: *Skipped files* card) | `k` | `undo skipped [--root PATH]` |
| Remove from Undo | ⊖ icon | `X` | `undo deinit PATH` |

```sh
undo pause ~/projects/site
undo resume ~/projects/site
undo deinit ~/projects/old-site      # asks first
undo storage gc                      # frees the space
```

## Daemon

| Command | Description |
|---|---|
| `undo start [-f/--foreground]` | Start the background daemon (detached) or run it in this terminal. |
| `undo stop` | Graceful shutdown via the API. |
| `undo restart` | Stop and start. |
| `undo status [--json]` | Daemon state, queue, watchers, recent errors, totals, the automatic-snapshot schedule with its next run, and whether a newer Undo is out (the last update check). Works without a daemon. |
| `undo update-check [--json]` | Ask GitHub now whether a newer Undo release is out (details below). |
| `undo logs [-n N] [-f] [--raw]` | Show / follow the JSON log, pretty-printed. |
| `undo service install [--system]` | Start the daemon automatically, and now (details below). |
| `undo service status` | Whether autostart is installed. Windows: the registered command. Linux: `systemctl --user is-enabled undo`. |
| `undo service uninstall [--system]` | Removes autostart. A running daemon keeps running until `undo stop`. |

**`undo service install`:**

* Linux: a systemd user unit; `--system` (as root) installs a system unit.
* Windows: the value `Undo` in your per-user Run key; starts at sign-in, no admin needed.
* It also starts the daemon right away.

**Update check** (`undo update-check`, the `updates` line of `undo status`):

* Only GitHub's public list of Undo releases is read; nothing about your files or settings is
  sent.
* The daemon checks by itself at most every 6 hours and saves the answer; `undo status` and the
  app show it without going online. `undo update-check` always asks now.
* Turn the automatic check off with `undo settings set updates.check false`.

## History

| Command | Description |
|---|---|
| `undo history PATH [-n N]` | File summary, former paths and every version (operation, time, size, hash). |
| `undo versions PATH` | Compact list of version ids. |
| `undo files [QUERY] [--root R] [-d] [-s KEY] [-r]` | List tracked files (sorting below). |
| `undo log [-n N] [--since 1d] [--root R] [-s KEY] [-r]` | Recent changes across roots, newest first. `--sort` by `time`, `path`, `size` or `operation`. |
| `undo search QUERY` | Match current and former paths. |
| `undo show VERSION` | Version details: hash, compression, storage, references, neighbours. |
| `undo merge VERSION [PATH] [--all disk\|version] [-y]` | Resolve a restore like a merge conflict (details below). |
| `undo merge-drafts [--discard PATH]` | List saved merges (unfinished or resolved), or delete one. |
| `undo diff-file VERSION [PATH] [-u]` | Compare a version with the file on disk. |
| `undo diff A B [-u]` | Compare two versions side by side. |
| `undo cat VERSION` | Print a text version. |
| `undo open VERSION [-p] [--json]` | Open a version in its default app (video player, image viewer, PDF reader, …) via a temporary copy. |
| `undo open --clean` | Delete all temporary copies now. |
| `undo export VERSION --to DIR\|FILE.zip [--overwrite]` | Write one version of a file into a `.zip`, checked against its hash. |
| `undo forget PATH [--before TIME] [--dry-run] [-y]` | Remove a file's or folder's history (details below). |
| `undo delete-versions ID... [-y]` | Delete individual versions. Refuses a file's latest version (use `forget`) and versions in a snapshot. |

**Details:**

* `undo files --sort` (`-s`): `path` (default), `modified`, `size`, `version` (latest change),
  `versions` (number of versions). `-r` reverses, `-d` includes deleted files.
* `undo diff` and `undo diff-file`:
  * side by side, changed characters highlighted, with a `+added -removed` summary;
  * `-u`, or a terminal under 100 columns, prints a unified diff;
  * line-ending changes (CRLF/LF) are ignored and reported in the summary.
* `undo diff-file`: left is the file now, right the version, i.e. what restoring it would change.
  Default path: the file's current location. Only files inside tracked folders.
* `undo merge`:
  * for each difference: `d` keep disk, `v` use version, `b` both (`--all disk|version` answers
    all at once);
  * then: `w` save the resolution (the file is not changed), show the result, edit it in your
    editor, save progress, or discard;
  * apply a resolution by restoring that version: `undo restore PATH --version N` (or a folder
    or snapshot restore);
  * offers to resume saved progress;
  * tracked files only; not binary; at most 2 MiB.
* `undo open`:
  * writes a **read-only temporary copy** under `<data dir>/opened/` and opens that; the
    tracked file is not touched and no version is recorded;
  * `-p` (`--print-path`) makes the copy and prints its path without opening it;
  * on a Linux server or over SSH (no desktop) it prints the path instead;
  * copies are deleted after an hour, when the daemon starts or stops, or with `--clean`;
    a copy still open in an app that locks it (Windows) is deleted on a later pass;
  * a version that records a deletion has no content: open an earlier one.
* `undo export`:
  * `--to` is an existing folder (the `.zip` is named `FILE.vID.zip`, e.g. `report.docx.v42.zip`)
    or a full path ending in `.zip`;
  * each file is checked against its hash while it is written; the `.zip` appears under its name
    only when it is complete;
  * an existing `.zip` is replaced only with `--overwrite`;
  * the file keeps its modification time inside the `.zip`.
* `undo forget`:
  * `--before` (ISO, or relative such as `30d`, `2w`) removes only older versions and keeps each
    file's latest version;
  * shows a preview and asks first; snapshot versions are kept;
  * files that still exist start a new history.

## Restoration

| Command | Description |
|---|---|
| `undo restore PATH` | Latest stored content (file) or current state (directory). |
| `undo restore PATH --version ID` | Specific version. |
| `undo restore PATH --at TIME` | State at a time (ISO or relative: `30m`, `2h`, `3d`, `1w`). Works for directories. |
| `undo restore PATH --before ID` | Version before the given one. |
| `undo restore PATH --to DEST` | Restore elsewhere (an existing directory or a path ending in `/`). |
| `undo restore PATH --overwrite [-y]` | Replace existing files (plan shown, confirmation asked unless `-y`). |
| `undo restore PATH --dry-run` | Show the plan only. |
| `undo recover` | List deleted files with recoverable content. |
| `undo recover PATH [--to DEST] [--overwrite] [--dry-run]` | Recover a deleted file or all deleted files below a folder. |

## Snapshots

| Command | Description |
|---|---|
| `undo snapshot create --name NAME [--root R] [-d TEXT] [--no-scan]` | Scan the root, then record every file's current version. |
| `undo snapshot list [--root R] [-s KEY] [-r]` | List snapshots, newest first. `--sort` by `created`, `name`, `root`, `files` or `size`. |
| `undo snapshot show ID\|NAME` | Files in the snapshot. |
| `undo snapshot diff [A] [B]` | Added / removed / modified between two snapshots. Leave them out (or give only A) to pick from a numbered list. |
| `undo snapshot schedule [off\|hourly\|daily\|weekly\|custom] [--at HH:MM] [--weekday DAY] [--every 6h] [--keep N]` | Show or set when automatic snapshots are taken (details below). |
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

**Automatic snapshots** (`undo snapshot schedule`):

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

* Each folder's **first** automatic snapshot is taken within 5 minutes of turning it on; after
  that the schedule applies.
* The daemon checks every 5 minutes, so a snapshot comes up to 5 minutes after its time. A time
  missed while the computer was off is caught up soon after the daemon starts. No daemon, no
  automatic snapshots.
* A folder with **no changes** since its last automatic snapshot is skipped. Paused folders get
  none.
* **Keep** (`--keep`, default 7): each folder keeps its newest *N* automatic snapshots; when a
  new one makes it *N + 1*, the oldest automatic one is deleted. Snapshots you create yourself
  are never deleted automatically and do not count.
* Names look like `auto 2026-12-11 09:00`. `undo snapshot list` marks them in the *Auto* column;
  `--json` has `"automatic": true`.
* The same settings: `snapshots.schedule`, `snapshots.every`, `snapshots.at`,
  `snapshots.weekday`, `snapshots.keep` (`undo settings set ...`).

## Storage

| Command | Description |
|---|---|
| `undo storage stats` | Sizes, savings by deduplication and compression, health, last maintenance. |
| `undo storage verify [--quick] [--no-repair]` | Integrity verification (exit 8 on damage). |
| `undo storage gc [--dry-run] [--retention] [-y]` | Garbage collection, optionally applying retention first. |
| `undo storage retention [--dry-run]` | Apply the retention policy only. |

## Exclusions

| Command | Description |
|---|---|
| `undo exclude add PATTERN [--root R]` | `name/` directory name, `*.ext` glob, `a/b` relative path, `/abs/path`. |
| `undo exclude remove PATTERN [--root R]` | Removes a user pattern, or a default one from `exclusions.defaults`. Built-ins cannot be removed. |
| `undo exclude list [--root R]` | All active rules with their source (builtin / default / user). |

## Settings

* Settings are stored in `config.json` in the data directory.
* Every setting below can also be changed on the app's **Settings** page; exclusion patterns are
  on its **Exclusions** card.

```sh
undo config --path        # where config.json is
```

`undo settings show [SECTION|KEY]` and `undo settings set KEY VALUE`. Sizes accept units
(`500MB`, `2GiB`), lists accept JSON or comma-separated values, `none` clears optional values.

* **Setting a list replaces it** (`compression.skip_extensions`, `exclusions.defaults`). Run
  `undo settings show KEY` first and set the full list with your change.

| Key | Default | |
|---|---|---|
| `compression.enabled` / `compression.level` | true / 3 | Zstandard |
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
| `compression.min_size` / `skip_extensions` | 64 B / archives, images, video … | stored uncompressed |
| `exclusions.defaults` | see below | default exclusion patterns |
| `exclusions.defaults_version` | 3 | internal: version of the default list (see below) |
| `api.host` / `api.port` | 127.0.0.1 / 47821 | loopback only unless `api.allow_remote` |
| `api.allow_remote` | false | allow a non-loopback `api.host`; not recommended: anyone who can reach the port and has the token could read and restore your files |
| `daemon.autostart` | true | GUI/TUI start the daemon when needed |
| `daemon.gc_interval_seconds` / `gc_grace_seconds` | 86400 / 3600 | |
| `daemon.verify_interval_seconds` | 0 | scheduled verification (0 = off) |
| `daemon.log_level` | INFO | |
| `ui.theme` | system | GUI theme |
| `snapshots.schedule` | off | automatic snapshots: `off`, `hourly`, `daily`, `weekly`, `custom` ([details](#snapshots)) |
| `snapshots.every` | 6h | for `custom`: how often (`90m`, `6h`, `2d`; 5m to 365d) |
| `snapshots.at` | (empty) | for `daily` / `weekly`: local time, `HH:MM`; empty: daily is 24 h after the last one, weekly is midnight |
| `snapshots.weekday` | mon | for `weekly`: `mon` … `sun` |
| `snapshots.keep` | 7 | automatic snapshots kept per folder (1–1000) |
| `updates.check` | true | check GitHub for a newer release, at most every 6 hours ([details](#daemon)) |

**Default exclusions** (`exclusions.defaults`):

* Version control and tool caches: `.git/`, `.svn/`, `__pycache__/`, `.mypy_cache/`, …
* Temporary and log files: `*.tmp`, `*.swp`, `~$*`, `*.log`, …
* Python: `*.whl`, `*.egg-info/`, `site-packages/`, `venv/`, `.venv/`, `*.pyc`
* Node: `node_modules/`, `.npm/`, `.pnpm-store/`, `.yarn/`
* Rust: `target/`, `.cargo/`, `.rustup/`, `*.crate`

```sh
undo exclude list                   # all of them, with their source
undo exclude remove "target/"       # e.g. if your own folder is called target
```

`exclusions.defaults_version` records which version of this list yours matches. New defaults
are added once on upgrade; a default you removed never comes back.

## Terminal UI

`undo tui` opens a full-screen dashboard; it works over SSH.

**Everywhere**

* `1`–`7` switch tabs: Dashboard, Roots, Files, History, Snapshots, Storage, Settings
* Dashboard: *Check for updates* asks GitHub now; the line below the daemon details says whether
  a newer Undo is out
* `u` saved merges (Enter open, `x` discard)
* `F5` / `Ctrl+R` refresh · `q` quit

**Roots**

* `a` add · `s` scan · `e` pause / resume
* `X` remove from Undo (deinit: deletes its history; asks first)
* `f` delete history of the folder or a subfolder (all, or older than e.g. `30d`)
* `k` skipped files: not captured, and why (`undo skipped --root`)

**Files**

* type to search · tick *Include deleted* · `Enter` opens the file's history

**File history**

* `v` view content · `o` open in its app (like `undo open`) · `i` details · `r` restore
* `e` export the version as a `.zip` (like `undo export`)
* `d` compare with the previous version · `c` compare with the file on disk
* `m` merge into the file
* `x` delete this version (not the latest) · `f` delete the file's history
* `Esc` back

**Snapshots**

* `c` create · `d` compare · `r` restore · `n` rename · `e` export as `.zip` · `x` delete
* *Compare* (`d`): pick the other snapshot from a dropdown; it starts on the previous snapshot of
  the same folder
* `s` automatic snapshots: first *when* (off, every hour, every day, every week, custom
  interval). *Off* and *Every hour* are saved right there (the button says *Save*). The others
  say *Next* and ask only what they need: custom the interval (`90m`, `6h`, `2d`), daily a time,
  weekly a day and a time, and how many to keep. The line above the buttons shows the schedule
  and the next run. (To change *keep* for every hour: `snapshots.keep` in *Settings*.)
* *Export* (`e`): type a folder (it starts on your Downloads folder) or a path ending in `.zip`;
  if the `.zip` exists, you are asked before it is replaced
* The *Auto* column marks automatic snapshots (`snapshots.schedule`)

Creating a snapshot (`c`) opens a form with three fields:

| Field | What to enter |
|---|---|
| Name | Required. Must be unique within the folder. |
| Description | Optional. |
| Root | The folder to snapshot. Pick it from the list of tracked folders; the first one is selected to start with. |

Press *Create*: Undo scans the folder, then records every file's current version, the same as
`undo snapshot create`.

**Restore preview**

* `c` compare the selected file with the disk
* `m` resolve it in the merge editor
* `t` cycle the filter (all, conflict, error, overwrite, create, identical)
* conflicts and errors are listed first

**Merge editor**

* `n` / `p` next / previous difference
* `1` keep disk · `2` use version · `3` both · `a` / `v` all disk / all version
* `e` edit the result (`Esc` back)
* `Ctrl+S` save resolution (the file is not changed; restoring the version applies it)
* `Ctrl+D` save progress · `q` close (asks about unsaved changes)

**Settings**

* `Enter` on a setting changes it. Settings with fixed values (`daemon.log_level`, `ui.theme`)
  and on/off settings use a dropdown.
* `Enter` on any `snapshots.*` row opens the same two-step schedule form as *Snapshots* › `s`.
* After a change the cursor stays on the same setting; the list does not jump to the top.

**Storage**

* buttons: Verify · GC preview · Run GC · Retention preview · Apply retention · Checks
  (`undo doctor`) · Clear opened (`undo open --clean`)

Restores always show a **Preview** first, and replacing existing files needs the *Overwrite* tick.

---

Related: [Recovery](RECOVERY.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Local API](API.md)
