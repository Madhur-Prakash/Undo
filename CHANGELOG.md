# Changelog

All notable changes to Undo are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and Undo follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.3.1] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.3.1/Undo-Setup-2.3.1.exe) - 2026-12-13

A minor Windows tray fix.

Other release downloads: [Linux archive](https://github.com/Madhur-Prakash/Undo/releases/download/v2.3.1/undo-linux-2.3.1.tar.gz) · [all release files](https://github.com/Madhur-Prakash/Undo/releases/tag/v2.3.1).

### Fixed

- **Windows tray:** Daemon recovery after sleep no longer shows a toast notification.

## [2.3.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.3.0/Undo-Setup-2.3.0.exe) - 2026-12-12

Undo keeps running after Windows sleeps, shows when the daemon was last down, and fixes the
findings of a security and bug audit.

### Added

- **Undo's icon in the Windows system tray, which keeps the daemon running.** Windows can end
  background programs while the computer sleeps (Modern Standby) or shuts down; the daemon was
  then gone until the next sign-in or until you opened the app.
  - Autostart now runs `undo-daemon --tray`: the tray icon starts the daemon, checks it every
    15 seconds and right after waking or unlocking, and starts it again if it ended, with a
    notification.
  - A daemon you stopped on purpose (`undo stop`, *Stop* in the app or the tray) stays stopped.
  - A daemon that keeps failing (for example because of a broken setting) is retried less often
    each time, from 30 seconds up to every 30 minutes, instead of every 15 seconds forever.
    *Start daemon* in the tray tries at once.
  - Left-click opens the app; the right-click menu shows the state and the last downtime, and
    has Open Undo, Open terminal dashboard, Start / Stop / Restart daemon, Open log folder and
    Exit tray. See [Installation › The tray icon](docs/INSTALLATION.md#the-tray-icon).
  - Run `undo service install` once (or install this version) to switch an existing autostart
    to the tray; `undo service status` says whether the tray is running.
- **When the daemon was last down**: `undo status` (`last down`), the app's *Overview* (Daemon
  card) and the TUI dashboard show when it stopped, when it came back, for how long, and why:
  *ended unexpectedly (sleep, shutdown, or the process was ended)*, *stopped by you* or
  *stopped*. Restarts shorter than 90 seconds are not reported.
- **`undo-daemon --guard`**: the same guardian without an icon, on any OS, for Linux setups
  without systemd. With systemd nothing changes: the units already restart the daemon
  (`Restart=on-failure`).

### Fixed

- **Linux: folder operations also hit folders whose names differ only in case.** A prefix
  query for `docs/` also matched `Docs/...`, so `undo forget ~/proj/docs` also deleted the
  history of `~/proj/Docs`, deleting or renaming `docs` recorded changes for `Docs`, and
  recovering deleted files from `docs` listed files from `Docs`. Folder matching is now exact.
- **Restoring a folder typed in a different case put files in the wrong place** (Windows and
  macOS). `undo restore <root>\SRC --to out` wrote `out\src\a.txt` instead of `out\a.txt`;
  without `--to` it made an extra nested copy. `undo recover` on a folder had the same fault.
- **The TUI kept the data directory locked** in local mode (no daemon) after its first change,
  so `undo start`, other `undo` commands and the app's daemon start failed with "data directory
  is locked" until the TUI closed. The lock is now held only during each change.
- **A daemon could fail to start** when a check for the lock ran at the same moment, and that
  check could delete the running daemon's owner file. The check no longer touches the owner
  file, and taking the lock retries for half a second.
- **macOS:** checks whether a path is inside a folder now ignore case, like the rest of Undo.
- **Point-in-time restore after retention:** retention could delete a deletion marker, and a
  folder restore to a time after the deletion then brought the file back. Markers are kept
  while an older version of the file is kept.
- **Time zones:** daily and weekly retention count local days and weeks instead of UTC ones,
  and weekly snapshot times no longer move by an hour across a daylight-saving change.
- **A long storage verify no longer holds up other jobs:** retention, garbage collection and
  verify run in their own thread, so maintenance, automatic snapshots, database checkpoints
  and the heartbeat keep their schedule.
- **Chunk storage:** the table of per-chunk locks was cleared while locks could be held, which
  could let two threads store the same chunk at once (duplicate work, no corruption). It is now
  a fixed set of locks.
- **Two automatic snapshots in the same minute:** the fallback name could already be taken, and
  the snapshot was then skipped with only a warning in the log. Names now get a counter
  (`auto 2026-12-12 14:00 (2)`).
- **Tests:** two automatic-snapshot tests were wrong (one aged only the snapshots, the other
  did date arithmetic in SQL, which SQLite stores as a number).

### Security

- **Windows service: never as LocalSystem.** `services/windows/install_service.py` now requires
  `--user` and refuses LocalSystem. As LocalSystem, anyone with the API token could read and
  write any file on the computer. The password is asked for instead of passed as `--password`,
  where the process list and the shell history showed it. The installer's per-user autostart
  was never affected.
- **Remote API warning.** `api.allow_remote` is plain HTTP: the token and your files cross the
  network unencrypted. The daemon log, `undo settings set`, the TUI and the app now say so;
  use it only over a VPN or an SSH tunnel ([Local API](docs/API.md#address)).
- **Private data directory on Windows.** `undo setup` restricts the data directory to your
  account and SYSTEM, also when it is outside your profile (for example `D:\Undo`). Before,
  such a folder kept its parent's permissions, so other users could read the stored files.
  The account is named by its SID, so it also works for Microsoft and Azure AD accounts. A
  data directory set up by an older version is restricted once, in the background, at the
  daemon's next start, also for users who never run `undo setup` again.
- **API token never readable by others.** The token file is restricted before the token is
  written into it, and setup stops if it cannot be restricted (before, it was written first and
  restricted afterwards, and a failure was only logged).
- **Opening an old script asks first.** *Open* on a stored `.bat`, `.ps1`, `.lnk`, `.sh`, `.exe`
  or similar version runs it, so the app, the TUI and `undo open` now ask (`undo open --yes`
  skips the question).
- **Update link checked.** The app opens the *Download* link only if it is a GitHub page of the
  Undo project.
- **Fewer details over the network.** Unexpected errors return their details only to clients on
  this computer. `/ping` no longer returns the version, and the OpenAPI schema and the
  interactive docs need the token (open them as `/api/v1/docs?token=<token>`). The token is
  swapped at once for a cookie holding a random docs-only session id, never the token, sent
  only to `/api/v1/docs`: the token does not stay in the browser history, and other servers on
  127.0.0.1 (browsers send cookies to every port) never receive it.
- **Linux installer quoting.** `install_service.sh` passes `--data-dir` and `--python` as
  arguments and escapes them for the unit file, so a path with `'` or `#` no longer breaks it;
  invalid `--user` names are refused.

### Documentation

- The docs were rebuilt: short points instead of long paragraphs, and every command in its own
  copyable code block.
  - Every page has the same header (badges for the release, platforms and audience), a
    navigation bar, a contents list, and previous / next links, so the docs read in order from
    the [documentation index](docs/DOCUMENTATION.md).
  - No emojis: the README and the technical pages show badges with the versions Undo is built
    on (Python 3.12, FastAPI, SQLAlchemy, Textual, Flutter and others).
  - Pages link to the related sections of each other; tips and warnings stand out as callouts.
  - [Local API](docs/API.md) endpoints are grouped by area; [Troubleshooting](docs/TROUBLESHOOTING.md)
    gives every problem a cause, a fix and the command to run.
- Fixed: [Development](docs/DEVELOPMENT.md) showed the old `track` command (renamed `init` in
  2.0.0), and [Contributing](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md) recommended `make format`, which also reformats
  every Dart file.
- [CLI › Settings](docs/CLI.md#settings): `api.allow_remote` has its own row.
- The tray icon and the restart after sleep are documented:
  [Installation › The tray icon](docs/INSTALLATION.md#the-tray-icon), what happens on Linux
  ([After sleep, a crash, or a killed process](docs/INSTALLATION.md#after-sleep-a-crash-or-a-killed-process)),
  [Troubleshooting](docs/TROUBLESHOOTING.md#the-daemon-stopped-while-the-computer-slept-windows),
  the `undo-daemon` options in [CLI](docs/CLI.md), the guardian in
  [Architecture](docs/ARCHITECTURE.md#keeping-the-daemon-running), and the new data-directory
  files in [Storage](docs/STORAGE.md).
- [Security policy](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md) lists the new protections; [Local API](docs/API.md) explains
  plain HTTP with `api.allow_remote`, the token for the docs page and the error details;
  [Installation](docs/INSTALLATION.md#machine-wide-windows-service-optional-advanced) shows the
  service with the required `--user`; [CLI](docs/CLI.md) has `undo open --yes`;
  [Storage](docs/STORAGE.md) and [Architecture](docs/ARCHITECTURE.md#scheduled-jobs-daemon)
  describe the data-directory permissions and the job lanes.
- Every page's *On this page* index lists one section per line, with sub-sections indented
  below (Installation, Storage) and each Troubleshooting area followed by its problems. The
  Architecture index now includes *Keeping the daemon running*, and the Installation index
  *The tray icon*.

## [2.2.2] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.2.2/Undo-Setup-2.2.2.exe) - 2026-12-11

Bug fixes for automatic-snapshot settings.

### Fixed

- **Turning automatic snapshots off failed** with *"Invalid settings: snapshots.schedule: Input
  should be 'off', 'hourly', 'daily', 'weekly' or 'custom'"*, in the TUI, the app and
  `undo snapshot schedule off`. The word *off* was read as "false" for every setting; it now
  means false only for on/off settings (`off`, `no`, `false` still turn those off).
- **TUI: choosing a schedule now asks for its details**, like the app. *Snapshots* › `s`, or
  `Enter` on any `snapshots.*` row in *Settings*, first asks *when*. The button says *Save* when
  there is nothing more to set, and *Next* when a second step follows with only what that
  choice needs:

| Choice | Button | Second step asks for |
|---|---|---|
| Off | Save | (saved straight away) |
| Every hour | Save | (saved straight away; *keep* stays as it is) |
| Every day | Next | a time (empty: 24 hours after the last one) and how many to keep |
| Every week | Next | a day, a time and how many to keep |
| Custom interval | Next | the interval (`90m`, `6h`, `2d`) and how many to keep |

- **Settings stay where you were after a change.**
  - App: saving no longer scrolls *Settings* back to the top.
  - TUI: the cursor stays on the setting you changed, and the list keeps its scroll position.
    The same goes for *Snapshots* and *Exclusions* after a change.
- App: the snapshot *Time* is now two dropdowns, hour and minute (24-hour, every 5 minutes),
  instead of a clock dial. The first choice, *No fixed time* (daily) or *Midnight* (weekly),
  clears it.
- App: *Settings* › *Automatic snapshots* has its own *Save* button, and says *"Not saved yet"*
  while the card has changes that are not saved (it used to show the old *"Saved: off"* next to
  a new choice).

### Changed

- App: automatic snapshot times are chosen with a 24-hour time picker; *Clear* removes the fixed
  time (daily snapshots then run 24 hours after the previous one, and weekly snapshots run at
  midnight).

### Documentation

- [CLI › Terminal UI](docs/CLI.md#terminal-ui): the two-step schedule form, and `Enter` on
  `snapshots.*` settings.

### Updating

- Windows: install `Undo-Setup-2.2.2.exe` as usual.
- Linux: `bash ~/undo/scripts/update_linux.sh --pull`, or reinstall from
  `undo-linux-2.2.2.tar.gz`.
- No setting or data changes.

## [2.2.1] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.2.1/Undo-Setup-2.2.1.exe) - 2026-12-11

Choose exactly when automatic snapshots are taken: at a time of day, on a day of the week, or
every custom interval. See the schedule and the next run everywhere.

### Added

- New schedules and options (`snapshots.*` settings):

| Schedule | When a snapshot is taken |
|---|---|
| Every hour (`hourly`) | an hour after the folder's previous automatic snapshot |
| Every day (`daily`) at a time (`at`, e.g. `09:00`) | every day at that local time |
| Every day without a time | 24 hours after the previous one (as in 2.2.0) |
| Every week (`weekly`) | on `weekday` (default Monday) at `at` (default 00:00) |
| Custom interval (`custom`) | every `every`: e.g. `90m`, `6h`, `2d` (5 minutes to 365 days) |

- A time missed while the computer was off is caught up when the daemon next runs. Each
  folder's first automatic snapshot is still taken within 5 minutes.
- The schedule in words and the next run (*"Every day at 09:00 · next 12 Dec 09:00"*):

| App | TUI | CLI |
|---|---|---|
| *Settings* › *Automatic snapshots*: *When*, then *Every* (number + minutes/hours/days), *Day*, *Time* (time picker) and *Keep*, with a plain-words explanation; a line on *Snapshots* with *Change* | *Snapshots* › `s` (or *Schedule*) opens one form; the line above the buttons shows the schedule and next run; *Settings* has dropdowns for `snapshots.schedule` and `snapshots.weekday` | `undo snapshot schedule [off\|hourly\|daily\|weekly\|custom] [--at 09:00] [--weekday fri] [--every 6h] [--keep N]`; an `auto snapshots` line in `undo status` |

- Local API: `GET /snapshots/schedule`.
- Settings `snapshots.every`, `snapshots.at` and `snapshots.weekday`; invalid values (an
  interval under 5 minutes, a time like `25:00`) are refused with a message.

### Changed

- Automatic snapshots are described with the schedule, e.g. *"Taken automatically (every day at
  09:00)"*.
- App: *Settings* › *Updates* now reads *"Checks GitHub for the latest version of Undo"*. The TUI's
  help for `updates.check` says the same.

### Fixed

- App: the *Schedule* dropdown in *Settings* › *Automatic snapshots* stretched across the whole
  card with its text centred. Dropdowns are now as wide as their content.

### Documentation

- [CLI › Snapshots](docs/CLI.md#snapshots): `undo snapshot schedule`, a table of what each
  schedule does, when the first snapshot comes, and what *keep* means.
- Settings table, TUI keys, Local API, Troubleshooting (*No automatic snapshots appear*).
- Recovery, Storage and Architecture use `undo snapshot schedule` and describe the new
  `schedule` module.

### Updating

- Windows: install `Undo-Setup-2.2.1.exe` as usual.
- Linux: `bash ~/undo/scripts/update_linux.sh --pull`, or reinstall from
  `undo-linux-2.2.1.tar.gz`.
- Your schedule is kept: `daily` without a time works as before. Nothing else changes.

## [2.2.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.2.0/Undo-Setup-2.2.0.exe) - 2026-12-11

Automatic snapshots, export to .zip, an update check, and snapshot pickers. Long text is never
cut off with "…" any more. Everything is in the app, `undo tui` and the `undo` command.

### Added

#### Automatic snapshots

- New settings `snapshots.schedule` (`off`, `hourly`, `daily`, `weekly`; default `off`) and
  `snapshots.keep` (default 7). While the daemon runs, it snapshots every tracked folder on that
  schedule, named like `auto 2026-12-11 09:00`.
  - A folder with no changes since its last automatic snapshot is skipped.
  - Only automatic snapshots are deleted when a folder has more than `snapshots.keep`; snapshots
    you create yourself always stay.
  - The daemon checks every 5 minutes whether a folder is due, so a missed time (computer off)
    is caught up soon after it starts.
- Automatic snapshots are marked: *auto* badge (app), *Auto* column (TUI, `undo snapshot list`),
  "(auto)" in pickers and recent lists. Snapshot data now carries `"automatic": true|false`.
- Turn it on:

| App | TUI | CLI |
|---|---|---|
| *Settings* › *Automatic snapshots* | *Settings* › `snapshots.schedule` (dropdown) | `undo settings set snapshots.schedule daily` |

#### Export as .zip

- Export every file of a snapshot, or one version of a file, as a `.zip`. Each file is checked
  against its hash while it is written; the `.zip` appears under its name only when complete.
  - Give a folder (the `.zip` is named after the snapshot, or `FILE.vID.zip` for a version) or a
    full path ending in `.zip`. An existing `.zip` is replaced only when you confirm
    (`--overwrite` in the CLI).
  - Files keep their modification times inside the `.zip`.

| | App | TUI | CLI |
|---|---|---|---|
| Snapshot | *Snapshots* › archive icon | *Snapshots* › `e` | `undo snapshot export SNAPSHOT --to DIR` |
| Version | version details › *Export .zip*, or the archive icon in a file's history | file history › `e` | `undo export VERSION --to DIR` |

#### Update check

- Undo asks GitHub for the newest release, at most every 6 hours, and tells you when a newer one
  is out. Only the public release list is read; nothing about your files is sent.
  - App: a banner on *Overview* with *Download*; *Settings* › *Updates* › *Check now*.
  - TUI: a line on the dashboard and a *Check for updates* button.
  - CLI: an `updates` line in `undo status`; `undo update-check` checks right away.
- Turn it off with `updates.check` (*Settings* › *Updates* in the app).

#### Snapshot pickers

- App: *Compare* opens two dropdowns (older and newer snapshot) when you have not ticked two.
- TUI: *Compare* picks the other snapshot from a dropdown, starting on the previous one of the
  same folder, instead of asking you to type an id or name.
- CLI: `undo snapshot diff` with no snapshots (or only one) lists them and asks you to pick.
- TUI: *Settings* uses a dropdown for settings with fixed values (`snapshots.schedule`,
  `daemon.log_level`, `ui.theme`) and for on/off settings.

#### Documentation

- [CLI reference](docs/CLI.md): `undo snapshot export`, `undo export`, `undo update-check`, the
  `snapshot diff` picker, automatic snapshots, the new settings and TUI keys.
- [Storage › Retention](docs/STORAGE.md#retention): how automatic snapshots are pruned.
- [Troubleshooting › Snapshots, export and updates](docs/TROUBLESHOOTING.md#snapshots-export-and-updates):
  no automatic snapshots, export errors, a failed update check.
- [Architecture](docs/ARCHITECTURE.md): the `export` and `updates` modules, the `snapshots` and
  `update-check` daemon jobs. [Local API](docs/API.md): the new endpoints. Recovery: export
  snapshots to an offline disk.

#### Local API

- `POST /snapshots/{ref}/export`, `POST /versions/{id}/export`, `GET /updates?force=`.
- `/status` has an `update` field (the last check; never goes online itself).

### Fixed

- Text is never cut off with "…" any more, in the app, `undo tui` or the `undo` command; long
  text wraps onto the next line instead.
- App: *Snapshots* › *Create*: a long folder path in the **Root** dropdown ran past the edge of
  the dialog. It now wraps, in the field and in the list.
- App: *Files*: the root filter no longer grows as wide as the longest folder path. It is at most
  320 pixels wide, and a long path wraps.
- App: in a narrow window, a page's title was squeezed by its buttons until it wrapped almost
  letter by letter (and *Snapshots* overflowed its window). The buttons now wrap onto a second
  line instead.
- App: the chosen folder in a dropdown (*Create snapshot*, *Compare*, the *Files* filter) is
  shown in full on several lines; before, a long path was cut off at one line.
- App: full text, wrapped, instead of "…", in:
  - *Files*: file names and paths;
  - *History* and *Overview* › *Recent activity*: paths and names;
  - *Overview*: the watched folders;
  - card titles, column headers, the diff summary line, and the descriptions in *Settings*.
- TUI: *Settings* shows long values in full (they were cut at 120 characters).
- CLI:
  - every table column wraps long values instead of ending them with "…": recent activity,
    snapshots, settings, exclusions, `undo doctor`, `undo status` and `undo versions`;
  - `undo settings show` lists every item of a list setting (it stopped after 6);
  - side-by-side comparisons (`undo diff` and the TUI's compare views) keep all digits of line
    numbers past 99,999.

### Changed

- `scripts/release.py X.Y.Z-dev.N` sets a development version. It leaves the `VERSION=` line of
  the docs' download commands alone, since that version is not published.
- The Windows installer accepts a development version: Setup and its file name show it in full
  (`Undo-Setup-2.3.0-dev.1.exe`), and Windows' file version gets the numbers only (`2.3.0`).
- Database: migration `m0002` adds the `automatic` column to snapshots. It runs by itself the
  first time 2.2.0 opens the data directory; existing snapshots count as manual.

### Updating

- Windows: install `Undo-Setup-2.2.0.exe` as usual.
- Linux: `bash ~/undo/scripts/update_linux.sh --pull`, or reinstall from
  `undo-linux-2.2.0.tar.gz`.
- History, settings and tracked folders are kept. Automatic snapshots stay off until you turn
  them on; the update check is on (turn it off with `updates.check`).

## [2.1.2] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.1.2/Undo-Setup-2.1.2.exe) - 2026-12-11

Installing the Linux system service works again, and release files keep their version in
their name.

### Changed

- The Linux release archive is now named **`undo-linux-X.Y.Z.tar.gz`** (it was
  `undo-linux.tar.gz`), the same name from the build, through `releases/linux/`, to the GitHub
  release. The Windows installer was already named this way (`Undo-Setup-X.Y.Z.exe`).
  - `python3 scripts/build.py` writes `dist/undo-linux-X.Y.Z.tar.gz`. The folder inside is still
    `undo-linux/`.
  - The download command in the README and INSTALLATION.md names the version:

    ```sh
    VERSION=2.1.2
    curl -LO https://github.com/Madhur-Prakash/Undo/releases/download/v$VERSION/undo-linux-$VERSION.tar.gz
    ```

  - `scripts/release.py` updates that `VERSION=` line with the rest of the version bump.
  - The old link `releases/latest/download/undo-linux.tar.gz` no longer works: it always looks
    in the newest release, and from 2.1.2 on no release has a file by that name. Use the
    command above. Older versions still download by their own link, for example
    `releases/download/v2.1.1/undo-linux.tar.gz`.

### Fixed

- Linux: `sudo ~/undo/services/linux/install_service.sh --system ...` failed with
  `command not found`, because the shell scripts were not marked executable. They are now
  (`services/linux/*.sh`, `scripts/*.sh`, `packaging/linux/*.sh`, `make.sh`), and the docs run
  them with `sh`, which works either way.
- Linux: `install_service.sh --system` run with `sudo` now finds Undo installed with `uv tool`
  or `pipx`. `sudo` drops `~/.local/bin` from `PATH`, so the script now also looks in the
  `--user` account's `~/.local/bin` before falling back to `python3`.
- Shell scripts always have LF line endings, also when the repository is checked out on Windows
  (new `.gitattributes`). With CRLF endings, `sh` fails on Linux.

### Documentation

- [Installation › Linux server, step 5](docs/INSTALLATION.md#5-start-the-daemon-and-keep-it-running):
  the system service is now **Option A** and the user service **Option B**. Each says how to
  remove the other first, so only one daemon runs.
- *Stopping, restarting, logs*: a table with the commands for both options. *Updating* and
  *Removing Undo* give both too.
- [Development › Conventions](docs/DEVELOPMENT.md#conventions): how to add a new shell script
  (executable, LF line endings) and check it.
- [Development › Releasing](docs/DEVELOPMENT.md#releasing): each file's name when built, kept in
  `releases/` and uploaded; nothing is renamed. *Release file names* explains the rule and why
  older releases keep `undo-linux.tar.gz`.
- [Installation › Always the newest release](docs/INSTALLATION.md#always-the-newest-release): a
  download command that asks GitHub for the newest release, so no version needs to be set, and
  a table of the file names by version.

### Updating

- Windows: install `Undo-Setup-2.1.2.exe` as usual. Nothing changed for Windows besides the
  version.
- Linux: `bash ~/undo/scripts/update_linux.sh --pull`, or reinstall from
  `undo-linux-2.1.2.tar.gz`.
- To move from the user service to the system service:
  `undo service uninstall`, then
  `sudo sh ~/undo/services/linux/install_service.sh --system --user "$USER"`.
- No command or setting changed; history, settings and tracked folders are kept.

## [2.1.1] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.1.1/Undo-Setup-2.1.1.exe) - 2026-12-11

### Changed

- TUI: *Snapshots* › *Create* now picks the root from a dropdown of tracked folders, like the
  app, instead of asking you to type a root id or path. If the roots cannot be listed, the text
  box is shown as before.

### Updating

- Windows: install `Undo-Setup-2.1.1.exe` as usual.
- Linux: `bash ~/undo/scripts/update_linux.sh --pull`, or reinstall from `undo-linux.tar.gz`.
- No command or setting changed; history, settings and tracked folders are kept.

## [2.1.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.1.0/Undo-Setup-2.1.0.exe) - 2026-12-10

Open any old version in its app, without restoring it.

### Added

- `undo open VERSION`: opens a version in its default app (video player, image viewer, PDF
  reader, …). Undo writes a temporary **read-only** copy and opens that; the tracked file is not
  touched and nothing is recorded.
  - `-p` / `--print-path` makes the copy and prints its path; `--json` returns it.
  - On a Linux server or over SSH (no desktop) it prints the path instead of opening.
- `undo open --clean`: deletes all temporary copies now.
- Same actions in the TUI and the app:

| | App | TUI | CLI |
|---|---|---|---|
| Open a version | open icon on a version, or *Open* in its details | file history › `o` | `undo open ID` |
| Delete opened copies | *Storage* › *Delete opened copies* | *Storage* › *Clear opened* | `undo open --clean` |

- Local API: `POST /versions/{id}/open`, `DELETE /opened`.

### Temporary copies are deleted completely

- Each copy (its folder and file) is deleted an hour after it was made: by the daemon's check
  every 30 s, and before each new copy.
- All copies are deleted when the daemon starts and when it stops.
- A copy still open in an app that locks it (Windows) is deleted on a later pass.
- Copies live in `<data dir>/opened/`.

### Documentation

- [Storage › Opened copies](docs/STORAGE.md#opened-copies): where copies go and when they are
  deleted.
- CLI reference, Recovery, Troubleshooting (*printed a path instead of opening*, *changes to an
  opened file were not saved*, *opened copies are not deleted*), API, README.
- [Development › Releasing](docs/DEVELOPMENT.md#releasing): the full checklist, keeping finished
  files in `releases/`, and checking the archive's wheel versions before publishing.

### Changed

- `bash scripts/update_windows.sh --no-build` also finds installers kept in `releases/windows/`,
  not only a fresh build in `gui/installer/`.

### Updating

- Windows: install `Undo-Setup-2.1.0.exe` as usual.
- Linux: `bash ~/undo/scripts/update_linux.sh --pull`, or reinstall from `undo-linux.tar.gz`.
- No command or setting changed; history, settings and tracked folders are kept.

## [2.0.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.0.0/Undo-Setup-2.0.0.exe) - 2026-11-29

Clearer command names. **Breaking:** scripts that use the old names must be updated.

### Changed

| Before | Now | What it does |
|---|---|---|
| `undo init` | `undo setup` | Set Undo up: data directory, database, settings, API token |
| `undo track PATH` | `undo init PATH` | Start tracking a folder |
| `undo untrack PATH --purge` | `undo deinit PATH` | Remove a folder from Undo: stop tracking it and delete its history |
| `undo untrack PATH` | `undo pause PATH` | Stop recording a folder; history kept |

- The old names are **removed**: `undo track` and `undo untrack` now give *No such command*.
- `undo init` always needs a folder (`undo init .` for the current one). An old script that
  still runs plain `undo init` fails instead of tracking whatever folder it runs in.
- The Windows installer, `install.sh`, the update scripts and the desktop app run `undo setup`.
- The daemon's start-up flag is now `undo-daemon --setup` (was `--init`).
- New `undo resume PATH`: record a paused folder again (it is rescanned). The CLI can now pause
  and resume like the app and the TUI.
- `undo deinit` always deletes the folder's history (it asks first, showing how many versions);
  `--purge` is gone. Use `undo pause` to keep the history.
- `undo pause`, `undo resume` and `undo deinit` need the tracked folder itself (or its id): a
  path inside one is refused, so a typo cannot pause or delete a whole folder.
- `undo init` on a paused folder says to resume it.
- TUI *Roots*: `e` pause/resume, **`X` remove from Undo** (like the app's ⊖); the old `x`
  (which only paused) is gone.
- App: the pause/resume and remove buttons' tooltips name `undo pause`, `undo resume` and
  `undo deinit`.
- Health checks and skipped files are in all three now (before: CLI only):
  - `undo doctor`: app *Storage* › *Run checks*; TUI *Storage* › *Checks*.
  - `undo skipped`: app *Skipped files* card (all folders) and a folder's block icon; TUI
    *Roots* › `k`.
- Messages say "not set up" (run `undo setup`) instead of "not initialised".
- Development: `make setup`, `./make.sh setup`, `python scripts/dev.py setup` (was `init`).

### Fixed

- A snapshot named with digits only (for example "2024") can now be found by its name; before,
  the name was always read as an id.
- Saved merges whose version no longer exists (history deleted, or folder removed) are cleaned
  up instead of staying listed with a *Restore* that always failed.
- Checking a saved resolution before a restore no longer reads the whole file into memory when
  it has grown large since.
- `--json` output is pure JSON. `undo deinit`, `undo forget`, `undo delete-versions` and
  `undo storage gc` need `-y` with `--json`, instead of deleting without asking, mixing a table
  into the JSON or asking a question inside it.
- `undo storage gc --retention` asked "Proceed?" only *after* retention had already deleted
  versions. It now previews both and asks before anything is deleted.
- The TUI resolved typed relative paths (`.`, `../x`) in the daemon's folder instead of yours:
  adding a folder, restore destinations, delete history, exclusion and snapshot folders.
- The TUI showed "Removed …" or "Tracking …" before the action ran, even when it then failed.
  The *Roots* State column now says *tracking* / *paused*.
- The app kept using an old address and token after the daemon restarted (for example after an
  update), so every request failed until the app was reopened. It now follows the restarted
  daemon, and reconnects by itself when the daemon comes back.
- The app did not expand `~` in `UNDO_HOME` (the backend does), so it could look in another
  data folder.
- `undo service install` (Linux) restarts an already-running daemon, so a changed unit (for
  example a moved data folder) takes effect. Unit files quote paths with spaces and escape `%`.
- Saving a resolution over a read-only file failed on Windows.
- A file deleted right after being stored could make its capture fail with an unexpected error.
- `undo pause`, `undo resume` and `undo deinit` errors (unknown folder, a path inside one) show
  a clean message, without a *Usage:* line above it.

### Documentation

- [CLI › Pause, resume and deinit](docs/CLI.md#pause-resume-and-deinit): what each does, and
  where to find it in the app, the TUI and the CLI.
- CLI: destructive commands need `-y` with `--json`.
- [Recovery › Renames and moves](docs/RECOVERY.md#renames-and-moves): how renames are detected,
  and what happens when a file moves out of a tracked folder or onto an existing name.
- [Storage › Photos, videos](docs/STORAGE.md#photos-videos-and-other-large-files): tracked but
  not compressed, full copy per edit, no preview. Setting a list (`skip_extensions`) replaces it.
- Troubleshooting: overlapping folders; new entry for *"already tracked but paused"*.

### Updating

- Windows: install `Undo-Setup-2.0.0.exe` as usual; it runs `undo setup` for you.
- Linux: run the update script or reinstall.
- Then update your own scripts and aliases: `init` → `setup`, `track` → `init`,
  `untrack` → `pause`, `untrack --purge` → `deinit`.
- Scripts that run `deinit`, `forget`, `delete-versions` or `storage gc` with `--json` need `-y`
  (without it they exit with code 2).

## [1.2.1] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v1.2.1/Undo-Setup-1.2.1.exe) - 2026-11-26

### Fixed

- The desktop app shows **full file paths** instead of cutting them off with "…"; long paths
  wrap onto the next line. This applies to:
  - the restore preview (folder rollback, snapshot restore, single file);
  - the merge editor's title and the comparison window's labels;
  - *Overview* > *Saved merges*.
- The `undo` command no longer shortens long paths with "…" in its tables (restore plans, files,
  folders, snapshots, skipped files, saved merges); they wrap instead.
- The TUI's restore preview shows the selected item's full path and detail below the table.

### Documentation

- [Storage › Moving the data directory](docs/STORAGE.md#moving-the-data-directory): setting
  `UNDO_HOME` on Windows and Linux, step by step.
- How to check that autostart is enabled: `undo service status`, the Run key, Task Manager's
  *Startup apps* (Windows); `systemctl --user is-enabled undo` and linger (Linux).

## [1.2.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v1.2.0/Undo-Setup-1.2.0.exe) - 2026-11-26

Resolving a conflict no longer writes the file straight away. Resolve several files, then
restore them together.

### Changed

- **Save resolution replaces Save to file** in the merge editor (app, TUI `Ctrl+S`, CLI `w`).
  - The resolved text is kept by Undo; **the file is not changed**.
  - The next restore of that version writes the resolution instead of the stored version: a
    single file, a folder rollback or a snapshot restore.
  - Typical use: in a restore preview, resolve each conflicting file, then click **Restore**
    once.
- A resolution is written even without *Overwrite*, since you already decided. The file's
  current content is still saved as a version first, and its line endings are kept.
- If the file changed after it was resolved, the restore reports a **conflict** ("resolve it
  again") instead of overwriting the newer content.
- Restoring a different version of the file ignores the resolution. Resolutions are deleted once
  the file is restored.
- **Saved merges** (was *Unfinished merges*) lists both unfinished merges and resolutions:
  - App: *Overview* > *Saved merges*, with *Edit* and *Restore* for resolved files.
  - TUI: `u`. CLI: `undo merge-drafts` (new *State* and *Next step* columns).
- Restore previews mark resolved files: **RESOLVED** in the app, `(resolved)` in the TUI, and
  "resolved in the merge editor" in the CLI's detail column.

### Added

- `PUT /api/v1/merge/resolution` and `resolved` fields on `MergeDraft` and `RestoreItem`
  ([Local API](docs/API.md)). `POST /merge/write` is kept for scripts.

## [1.1.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v1.1.0/Undo-Setup-1.1.0.exe) - 2026-11-25

Resolve restores like merge conflicts, compare any version with the file on disk, and rename
snapshots. Everything is available in the desktop app, the `undo` command and `undo tui`.

### Added

#### Resolving restores like merge conflicts

- **Merge editor** in the app, the TUI and the CLI: for each difference between the file on disk
  and a stored version choose *keep disk*, *use version* or *both*, or edit the merged result by
  hand, then save it to the file.
  - The file's current content is saved as a version first, so a merge can itself be undone.
  - The file's line endings are kept.
  - Saving is refused if the file changed since the editor opened it.
  - Binary files and files over 2 MiB cannot be merged; restore them to another folder instead.
- Open it from:
  - App: *Resolve* on a conflict, error or overwrite in the restore preview, or *Edit and merge*
    in any comparison.
  - TUI: `m` in the restore preview or on a version in a file's history.
  - CLI: `undo merge VERSION [PATH]`, interactively (`--all disk|version` to answer every
    difference at once).
- **Save progress and resume later.** Leaving with unsaved changes asks: save progress, discard
  or keep editing. Unfinished merges are listed in the app (*Overview* > *Unfinished merges*), in
  the TUI (`u`) and by `undo merge-drafts`. Saved progress is stored in the data directory
  (`merge-drafts/`) and deleted once the file is merged or restored.

#### Comparing and restore previews

- Compare a stored version with the **file on disk**, side by side: what restoring it would
  change. App: the compare icon on a restore-preview item or on a version in a file's history.
  CLI: `undo diff-file VERSION [PATH]`. TUI: `c` in the restore preview and in a file's history.
- Restore previews can be **filtered by outcome** (conflicts, errors, overwrite, create,
  identical; chips in the app, `t` in the TUI) and list what needs attention first. Identical
  files can still be compared; the comparison just says they are identical.
- The version-to-version comparison in the app can merge the newer version into the file on disk.

#### Snapshots

- **Rename a snapshot** and change its description, without changing its contents: *Rename* on
  the app's *Snapshots* page, `n` in the TUI, `undo snapshot rename SNAPSHOT NEW_NAME
  [--description TEXT]`. Names stay unique within a folder.

#### Documentation

- `CONTRIBUTING.md` (reporting bugs, making a change, checks, the rules the code follows) and
  `SECURITY.md` (supported versions, reporting vulnerabilities privately, what is in scope),
  linked from the README, the documentation index and every page's navigation bar.
- [Recovery](docs/RECOVERY.md#comparing-and-resolving-conflicts) explains comparing and resolving
  conflicts; the CLI, API and storage docs cover the new commands, endpoints and `merge-drafts/`.

### Changed

- Snapshot names are matched ignoring case, spaces, `-` and `_`, so `try1` finds "try 1". An
  unknown name now lists the existing snapshots and shows how to quote names with spaces.
- Only 1.1.x receives security fixes (see `SECURITY.md`).

### Security

- Comparing with the disk and merging only read and write files inside tracked folders, so the
  local API cannot be used to read arbitrary files.

## [1.0.0] · [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v1.0.0/Undo-Setup-1.0.0.exe) - 2026-11-24

First release.

### Added

#### Version history

- Automatic version capture for tracked folders: every create, modify, rename, move and delete
  is recorded, from any application. Each version keeps size, timestamps, content hash and
  the operation.
- Changes are captured once a file has stopped changing, so a file still being written is not
  recorded half-done. Bursts of events are debounced, and the event queue is bounded so heavy
  activity cannot exhaust memory.
- Rename and move detection, so a file keeps one history across new names and folders.
- Named snapshots of a whole folder, which can be compared and restored.
- Retention rules that thin out old versions on a schedule (`retention.*` settings), with a
  preview before anything is deleted, and can be applied on demand (`undo storage gc --retention`,
  *Apply retention now* in the app, *Apply retention* in the TUI).
- Exclusion rules: built-in, default and your own (`undo exclude`). Hidden-file and file-size
  limits are configurable.
- Default exclusions for installed and built packages, which change constantly and are not
  your work: Python wheels and eggs (`*.whl`, `*.egg`, `*.egg-info/`, `.eggs/`), environments
  (`venv/`, `site-packages/`, `__pypackages__/`, `.nox/`), `*.pyc`/`*.pyo`; Node package stores
  (`.npm/`, `.pnpm-store/`, `.yarn/`, `bower_components/`, `jspm_packages/`); Rust build output
  and homes (`target/`, `.cargo/`, `.rustup/`, `*.crate`); log files (`*.log`). Later versions add new defaults to
  existing installs once, on upgrade (`exclusions.defaults_version`); a default you removed is
  never added back.
- Undo refuses to track its own data folder and, in installed builds, its program folder
  (`%LOCALAPPDATA%\Programs\Undo`).
- Side-by-side comparison of two versions in the app, `undo diff` and `undo tui`, like an editor's
  git diff: old on the left, new on the right, changed characters highlighted, `+added -removed`
  counts. The app can switch to an inline view; `undo diff -u` prints a unified diff. Lines are
  compared without their endings, so a CRLF/LF change is reported as a note instead of marking
  every line as changed.
- Sorting for files, history and snapshots in the app, `undo tui` and the CLI. Each sort key
  starts in its natural order (names A to Z, times newest first, sizes and counts largest first)
  and can be reversed. Files are sorted by the daemon before paging
  (`GET /files?sort=&descending=`).

#### Storage

- Content-addressed storage with BLAKE3 hashes: identical content is stored once, across all
  files and versions.
- Zstandard compression, with the raw bytes kept when compression would not save space.
- Optional fixed-size chunk deduplication for large files (off by default).
- Crash-safe writes: content goes to a staging file, is synced and verified, then published
  under its hash. Leftovers from a crash are cleaned up at the next start.
- `undo storage verify` checks stored content against its hashes. `undo storage gc` removes
  content no version uses, and is safe to run while files are being captured.
- SQLite metadata in WAL mode, with schema migrations.

#### Restore and recovery

- Restore a file or folder by version, by time (`--at 2h`, `--at 2024-05-01T09:00`) or to the
  version before a given one. Restore to the original place or to another folder (`--to`).
- Restores never overwrite silently. Replacing an existing file needs `--overwrite` or
  confirmation, and the current content is saved as a version first.
- Every restore is checked against its hash before it is written. Damaged content never reaches
  the destination, and no partial or temporary file is left behind.
- `--dry-run` shows exactly what a restore would do.
- Recover deleted files and folders (`undo recover`).
- Roll back a tracked folder (or a subfolder) to a point in time, with a preview first; no
  snapshot needed (`undo restore FOLDER --at TIME`, or *Roll back* on the app's *Overview*).
- Remove history on purpose: a file's or a folder's whole history, only versions older than a
  date (each file's latest version is kept), or single versions. Previewed first; snapshot
  versions are kept; files are never touched. Available everywhere: `undo forget` and
  `undo delete-versions`, *Delete history* and the per-version delete in the app, and `f` / `x`
  in the TUI.

#### Daemon

- Background daemon watching tracked folders: ReadDirectoryChangesW on Windows, inotify on
  Linux. It falls back to polling when native watching is unavailable or the inotify limit is
  reached.
- Periodic and startup rescans catch changes made while the daemon was stopped or events were
  missed.
- Only one daemon or writing command can own a data directory at a time. The lock is released by
  the OS if the process dies, so a crash never leaves a stale lock.
- Local HTTP API (FastAPI) on `127.0.0.1` only, protected by a token stored in the data
  directory. It is used by the CLI, the TUI and the desktop app.
- Health reporting: watcher state, queue depth, pending captures, recovery results (`undo status`,
  `undo doctor`, `undo logs`).
- Autostart: at sign-in on Windows (per-user Run key, no admin needed), or a systemd user or
  system unit on Linux
  (`undo service install`).

#### Command line and TUI

- `undo` command (Typer + Rich) with these command groups:
  - setup: `init`, `config`, `track`, `untrack`, `roots`, `scan`, `skipped`
  - daemon: `start`, `stop`, `restart`, `status`, `doctor`, `logs`, `service`
  - history: `history`, `versions`, `files`, `log`, `search`, `show`, `diff`, `cat`
  - recovery: `restore`, `recover`
  - groups of subcommands: `snapshot`, `storage`, `exclude`, `settings`
  
  Most commands take `--json` for scripts. Lists sort with `--sort KEY` and `--reverse`
  (`undo files`, `undo log`, `undo snapshot list`).
- The CLI talks to the daemon when one is running, and works directly on the data otherwise.
- `undo tui`: a full-screen terminal dashboard (Textual) with tracked folders, files, history,
  restore, snapshots, storage and settings. It works over SSH.

#### Desktop app

- Flutter desktop app for Windows and Linux (Riverpod, GoRouter, Dio, Material 3, light and dark
  themes). Its screens are Overview, Files, History, Snapshots, Storage and Settings, plus version
  details, preview, diff and a restore dialog that shows what will happen first.
- Starts the daemon automatically when it is not running (`daemon.autostart`).
- Click a tracked folder on *Overview* to see its files. *Pause* stops recording a folder and
  keeps its history; *Stop tracking* also deletes the folder's recorded history, after a
  confirmation that says how much (`undo untrack --purge`). Neither touches the files themselves.
- Native folder picker with no Flutter plugins, so Windows Developer Mode is not needed to build.
- App icon: a bold counter-clockwise arrow ring with a violet-to-blue gradient on a light tile
  (`gui/assets/undo.ico`, `gui/assets/undo.png`).

#### Installation and packaging

- Windows installer `Undo-Setup-1.0.0.exe`, built from `gui/installer/Undo.iss` (Inno Setup 7):
  - per user, with no admin rights or Python needed;
  - bundles the app, `undo.exe` and the windowless `undo-daemon.exe`;
  - options to start the daemon at sign-in and to add `undo` to `PATH`;
  - upgrades stop the daemon first; uninstalling asks before deleting history.
- Linux release archive with `installer/install.sh` / `uninstall.sh`. It installs the systemd user
  service and adds the app with a menu entry (`.desktop` file and icon).
- systemd unit and scripts for a system-wide Linux service. pywin32 wrapper for a machine-wide
  Windows service.
- Development tooling: uv workspace, `Makefile` and `make.sh`, `scripts/dev.py`, `build.py`,
  `release.py`.
- `scripts/update_linux.sh` and `scripts/update_windows.sh`: update Undo to the checked-out code
  (optionally `--pull` first) and restart the daemon, whichever way it runs (systemd user or
  system service, plain `undo start`; on Windows by building and silently running the
  installer).

#### Documentation

- `README.md`, plus guides in `docs/`: architecture, storage, CLI, API (with the generated
  OpenAPI file), installation, recovery and troubleshooting, with an index (`docs/DOCUMENTATION.md`)
  and a development guide (`docs/DEVELOPMENT.md`). Every page has the same navigation bar.

### Known limitations

- Undo is not a backup. History lives on the same disk as your files, so it does not survive
  disk failure, theft or ransomware that reaches the data directory. Keep independent backups.
- Tested on Windows 11. The Linux code paths (inotify, systemd, the Linux app build and install
  scripts) have not yet been run on Linux.
- The machine-wide Windows service (pywin32) has not been tested. The tested way to start at
  sign-in is `undo service install`.
- The Windows USN journal is only detected, not used, because it needs administrator rights.
  Missed changes are found by rescanning folders instead.
- Empty folders and symlinks themselves are not versioned, and symlinks are not followed by
  default.
- The desktop app cannot connect to a daemon on another machine: the API listens on `127.0.0.1`
  only. On servers, use `undo tui` over SSH.

[2.3.1]: https://github.com/Madhur-Prakash/Undo/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/Madhur-Prakash/Undo/compare/v2.2.2...v2.3.0
[2.2.2]: https://github.com/Madhur-Prakash/Undo/compare/v2.2.1...v2.2.2
[2.2.1]: https://github.com/Madhur-Prakash/Undo/compare/v2.2.0...v2.2.1
[2.2.0]: https://github.com/Madhur-Prakash/Undo/compare/v2.1.2...v2.2.0
[2.1.2]: https://github.com/Madhur-Prakash/Undo/compare/v2.1.1...v2.1.2
[2.1.1]: https://github.com/Madhur-Prakash/Undo/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/Madhur-Prakash/Undo/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/Madhur-Prakash/Undo/compare/v1.2.1...v2.0.0
[1.2.1]: https://github.com/Madhur-Prakash/Undo/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/Madhur-Prakash/Undo/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/Madhur-Prakash/Undo/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/Madhur-Prakash/Undo/releases/tag/v1.0.0
