<div align="center" markdown>

<img src="https://raw.githubusercontent.com/Madhur-Prakash/Undo/main/gui/assets/undo.png" alt="Undo logo" width="128" height="128">

<h1>Undo</h1>

<p><strong>Local-first file version history for Windows and Linux.</strong><br>
Every version of every file in the folders you choose, kept automatically.</p>

<p>
  <a href="https://github.com/Madhur-Prakash/Undo/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80"></a>
  <a href="https://github.com/Madhur-Prakash/Undo/blob/main/LICENSE"><img alt="licence MIT" src="https://img.shields.io/badge/licence-MIT-2E7D32"></a>
  <img alt="platform Windows 10 | 11" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6?logo=windows&logoColor=white">
  <img alt="platform Linux · systemd" src="https://img.shields.io/badge/platform-Linux%20%C2%B7%20systemd-E95420?logo=linux&logoColor=white">
  <img alt="storage local-first" src="https://img.shields.io/badge/storage-local--first-6A5ACD">
  <img alt="API loopback + token" src="https://img.shields.io/badge/API-loopback%20%2B%20token-555555">
  <img alt="interfaces app · TUI · CLI" src="https://img.shields.io/badge/interfaces-app%20%C2%B7%20TUI%20%C2%B7%20CLI-8250DF">
</p>

<p>
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI 0.165" src="https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white">
  <img alt="SQLAlchemy 2.1" src="https://img.shields.io/badge/SQLAlchemy-2.1-D71F00?logo=sqlalchemy&logoColor=white">
  <img alt="Pydantic 2.14" src="https://img.shields.io/badge/Pydantic-2.14-E92063?logo=pydantic&logoColor=white">
  <img alt="SQLite WAL" src="https://img.shields.io/badge/SQLite-WAL-003B57?logo=sqlite&logoColor=white">
  <img alt="BLAKE3 hashing" src="https://img.shields.io/badge/BLAKE3-hashing-8B4513">
  <img alt="Zstandard compression" src="https://img.shields.io/badge/Zstandard-compression-8B4513">
  <img alt="Textual 8.2" src="https://img.shields.io/badge/Textual-8.2-5A4FCF">
  <img alt="Rich 15" src="https://img.shields.io/badge/Rich-15-FAD000">
  <img alt="Typer 0.29" src="https://img.shields.io/badge/Typer-0.29-000000?logo=typer&logoColor=white">
  <img alt="Flutter 3.47" src="https://img.shields.io/badge/Flutter-3.47-02569B?logo=flutter&logoColor=white">
  <img alt="Riverpod 3.5" src="https://img.shields.io/badge/Riverpod-3.5-00B8D4">
  <img alt="Dio 5.11" src="https://img.shields.io/badge/Dio-5.11-0175C2?logo=dart&logoColor=white">
</p>

<p>
  <img alt="uv 0.12" src="https://img.shields.io/badge/uv-0.12-DE5FE9?logo=uv&logoColor=white">
  <img alt="ruff 0.17" src="https://img.shields.io/badge/ruff-0.17-D7FF64?logo=ruff&logoColor=black">
  <img alt="mypy 2.4" src="https://img.shields.io/badge/mypy-2.4-2A6DB2">
  <img alt="pytest 9.2" src="https://img.shields.io/badge/pytest-9.2-0A9EDC?logo=pytest&logoColor=white">
  <img alt="Inno Setup 7" src="https://img.shields.io/badge/Inno%20Setup-7-264DE4">
  <img alt="PyInstaller Windows build" src="https://img.shields.io/badge/PyInstaller-Windows%20build-4B8BBE">
</p>

[Install](docs/INSTALLATION.md) · [Quick start](#quick-start) · [Recover](docs/RECOVERY.md) · [CLI](docs/CLI.md) · [Desktop app](https://github.com/Madhur-Prakash/Undo/blob/main/gui/undo_desktop/README.md) · [Docs](docs/DOCUMENTATION.md) · [Changelog](https://github.com/Madhur-Prakash/Undo/blob/main/CHANGELOG.md) · [Report an issue](https://github.com/Madhur-Prakash/Undo/issues)

</div>

https://github.com/user-attachments/assets/431bc210-3eb3-4a3e-a2ca-49c993f0bfa2

---

**Undo** watches the folders you choose and keeps every version of every file, automatically: no commits, no staging. Think of Git, but for ordinary files, running quietly in the background.

* Recover a file you overwrote.
* Bring back a file you deleted.
* Put a whole folder back the way it was last Tuesday.

> **Warning:** **Undo is not a backup.** It keeps history on the *same machine*. Disk failure, theft or ransomware that reaches the Undo data directory destroys the history too. Keep an independent backup as well. See [Limitations](#limitations).

**On this page**

* [Features](#features)
* [Installation](#installation)
* [Quick start](#quick-start)
* [CLI examples](#cli-examples)
* [Desktop app](#desktop-app)
* [Recovery examples](#recovery-examples)
* [How it works](#how-it-works)
* [Limitations](#limitations)
* [Documentation](#documentation)
* [Development](#development)

---

## Features

| Feature | What it does |
|---|---|
| **Automatic versioning** | A background daemon captures every content change (inotify / ReadDirectoryChangesW, with a polling fallback). |
| **Never miss a change** | Tracked folders are rescanned periodically and at startup, catching anything missed while the daemon was stopped. |
| **Safe capture** | Debouncing, stability checks, change-during-capture detection, bounded retries; multi-GB files are streamed, never loaded into RAM. |
| **Content-addressed storage** | BLAKE3-256 hashes, Zstandard compression, whole-file and optional chunk deduplication ([how](docs/STORAGE.md)). |
| **Integrity first** | Every stored object is verified after writing and on every restore; atomic publishing, crash recovery, safe garbage collection. |
| **Recovery** | Latest version, a specific version, a point in time, the version before a change; deleted files; whole folders. Dry runs everywhere ([guide](docs/RECOVERY.md)). |
| **Safe restore** | Never overwrites silently: overwriting needs an explicit flag, and the content being replaced is versioned first. |
| **Open any old version** | In its own app (video, image, PDF) without restoring it: a temporary read-only copy, deleted after an hour. |
| **Renames and moves** | Keep their history. Search by current *or former* path. |
| **Snapshots** | Named checkpoints of a whole folder; compare and restore them. Take them automatically every hour, day (at a set time), week (on a set day) or a custom interval, keeping the last N. |
| **Export as .zip** | A whole snapshot or one version of a file, every file checked against its hash. |
| **Update check** | The app, the TUI and `undo status` say when a newer Undo is out. Nothing about your files is sent; `updates.check` turns it off. |
| **Retention** | Keep everything, the last N versions, N days, daily/weekly thinning, or a storage quota. Snapshots and the last content of deleted files are always protected. |
| **Remove history on purpose** | A file's or folder's whole history, versions older than a date, or single versions; always previewed first. |
| **Three interfaces, one backend** | `undo` CLI (Rich), `undo tui` (Textual) and a Flutter desktop app, all on the same authenticated local API. |

**Supported platforms**

| Platform | Monitoring | Autostart | Interface |
|---|---|---|---|
| Windows 10/11 | ReadDirectoryChangesW (polling fallback) | at sign-in with a tray icon that restarts it after sleep, no admin needed; or a Windows service (pywin32) | app · CLI · TUI |
| Ubuntu / mainstream Linux | inotify (polling fallback) | systemd user or system unit (restarts it if it ends) | app (GTK) · CLI · TUI |
| Headless Linux servers | inotify / polling | systemd | CLI · TUI over SSH |

The Windows installer bundles everything. On Linux and from source, Undo needs Python 3.12+, which uv installs for you.

## Installation

Downloads are on the **[latest release](https://github.com/Madhur-Prakash/Undo/releases/latest)**. Step by step, with a check after every step: **[docs/INSTALLATION.md](docs/INSTALLATION.md)**.

### Windows 10/11

* Download and run the [Windows installer (.exe)](https://github.com/Madhur-Prakash/Undo/releases/download/v2.3.1/Undo-Setup-2.3.1.exe).
* No admin rights or Python needed.
* It installs the desktop app, the `undo` command and the background service, and can start the service at sign-in.

### Linux server

```sh
VERSION=2.3.1
curl -LO https://github.com/Madhur-Prakash/Undo/releases/download/v$VERSION/undo-linux-$VERSION.tar.gz
tar xzf undo-linux-$VERSION.tar.gz
cd undo-linux
./installer/install.sh --no-desktop
```

* `VERSION` is the newest release when this README was last updated. For another version, change it; all versions are on the [releases page](https://github.com/Madhur-Prakash/Undo/releases).
* Release files carry their version in their name (`undo-linux-X.Y.Z.tar.gz`, `Undo-Setup-X.Y.Z.exe`). The folder inside the archive is always `undo-linux`.
* Always the newest release, without setting `VERSION`: [Installation › Always the newest release](docs/INSTALLATION.md#always-the-newest-release).

Then track a folder, and keep the service running after you log out:

```sh
undo init ~/my-project
sudo loginctl enable-linger "$USER"
```

> **Tip:** On a server, use `undo tui` over SSH. To start at boot without linger, use the [system service](docs/INSTALLATION.md#option-a-system-service).

### Linux desktop

* Build the release archive on Linux with Flutter installed:

  ```sh
  python3 scripts/build.py
  ```

* Unpack it and run `./installer/install.sh`. It adds the app to your menu and installs the service.
* Not yet tested.

### From source

Development checkout (needs [uv](https://docs.astral.sh/uv/)):

```sh
git clone https://github.com/Madhur-Prakash/Undo.git && cd Undo
uv sync --all-packages           # creates .venv with backend + CLI + dev tools
uv run undo --help
```

Install the `undo` command for your user:

```sh
uv tool install --editable ./cli --with-editable ./backend     # or: make install
```

## Quick start

```sh
undo setup                        # create the data directory, database and API token
undo init ~/Documents             # start tracking a folder (captures its current state)
undo start                        # start the background daemon
undo status
```

Now edit, overwrite or delete files in `~/Documents` as usual. When you need something back, see [Recovery examples](#recovery-examples).

## CLI examples

```sh
undo history ~/Documents/report.docx          # every version, rename and deletion
undo restore ~/Documents/report.docx --version 42 --to ~/Desktop/
undo restore ~/Documents/report.docx --at "2h"          # state two hours ago
undo restore ~/Documents/report.docx --at 2024-05-01T09:00 --overwrite
undo recover                                   # list deleted files
undo recover ~/Documents/old-notes.txt         # bring one back
undo restore ~/Documents/project --at 3d --dry-run   # preview a folder restore
undo snapshot create --name before-cleanup
undo snapshot diff before-cleanup after-cleanup
undo snapshot diff                              # pick both snapshots from a list
undo snapshot export before-cleanup --to ~/Desktop   # every file of it in a .zip
undo export 42 --to ~/Desktop                   # one version in a .zip
undo snapshot schedule daily --at 09:00         # automatic snapshots, last 7 kept
undo update-check                               # is a newer Undo out?
undo search invoice                             # matches former paths too
undo log --since 1d
undo storage stats
undo storage verify
undo storage gc --dry-run
undo exclude add "*.iso"
undo pause ~/Documents                          # stop recording; history kept
undo resume ~/Documents                         # record again (rescans first)
undo deinit ~/Documents                         # remove from Undo and delete its history
undo settings set capture.max_file_size 2GB
undo history notes.txt --json                   # machine-readable output
undo tui                                        # interactive dashboard
```

Every command and option: [docs/CLI.md](docs/CLI.md).

## Desktop app

Full details: [desktop app guide](https://github.com/Madhur-Prakash/Undo/blob/main/gui/undo_desktop/README.md). Run it from a checkout:

```sh
make gui            # or ./make.sh gui    (flutter run -d windows|linux)
```

* Finds the daemon through the data directory (`daemon.json` + `api_token`).
* **Starts the daemon automatically** when it is not running (`daemon.autostart`, on by default):
  * the installed app runs its bundled `backend\undo-daemon.exe`;
  * a development build uses the `undo` command (set `UNDO_CLI` if `undo` is not on `PATH`).
* Every button calls the real backend.

| Screen | What you can do |
|---|---|
| **Overview** | daemon status, totals, savings, tracked folders (add, scan, pause/resume, remove), recent changes and snapshots, a banner when a newer Undo is out |
| **Files** | search live and deleted files, open a file's full history, restore or compare any version |
| **History** | every change in order; click for version details (hash, compression, restore, compare, preview, export as .zip) |
| **Snapshots** | create, compare (tick two, or pick them in *Compare*), restore with preview, export as .zip, rename, delete; automatic snapshots carry an *auto* badge |
| **Storage** | usage, dedup and compression savings, verify integrity, garbage collection and retention previews |
| **Settings** | compression, retention, monitoring, exclusions, performance, autostart, automatic snapshots, update check, theme |

* The video at the top shows the CLI (`undo history`, `undo recover`) and the terminal UI in action.
* Screenshots of the desktop app are not committed to the repository; run it to see it.
* Building the Windows installer: [Installation › Building the installer](docs/INSTALLATION.md#building-the-installer).

## Recovery examples

```sh
# I overwrote a file an hour ago
undo restore budget.xlsx --at 1h --overwrite      # current content is saved as a version first

# I deleted a folder
undo recover ~/Documents/thesis                    # recovers every deleted file below it

# Put a folder back as it was yesterday, into a separate folder for inspection
undo restore ~/code/site --at 1d --to /tmp/site-yesterday

# Undo a bulk change using a snapshot taken before it
undo snapshot restore before-cleanup --overwrite
```

Guarantees and failure handling: [docs/RECOVERY.md](docs/RECOVERY.md).

## How it works

```text
Filesystem ──► Watcher (watchdog: inotify / ReadDirectoryChangesW / polling)
                 │
                 ▼
           Event processor (bounded queue, debounce, backpressure) ◄── Reconciler (periodic scans)
                 │
                 ▼
           Capture engine ──► BLAKE3 ──► dedup ──► zstd ──► staging ──► verify ──► blobs/
                 │
                 ▼
           SQLite (WAL) metadata ──► UndoService ──► FastAPI (127.0.0.1, token) ──► CLI / TUI / GUI
```

* **Stored once:** each distinct file content is stored once, at `blobs/<first two hex chars>/<blake3>.zst`.
* **Content-addressed:** the hash is of the **original** content, so identical files, or a file changed back to an earlier state, cost nothing extra.
* **Compressed:** Zstandard, level 3 by default (1 for speed, up to 22 for archival). Already-compressed formats (`.jpg`, `.zip`, `.mp4`, …) and data that does not shrink are stored raw.
* **Verified:** every object is decompressed and re-hashed before it is published, and again on every restore.
* More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/STORAGE.md](docs/STORAGE.md).

## Limitations

> **Caution:**
> * **Not a backup.** History lives on the same disk as your data. Use a separate backup (another disk, NAS or offsite) for hardware failure, theft and disasters.
> * **Ransomware.** Malware running as your user can usually also delete or encrypt the Undo data directory. Undo may help with ransomware that only touches documents, but cannot guarantee it. Hardening: [docs/RECOVERY.md › Ransomware](docs/RECOVERY.md#ransomware).

* Files written continuously (databases, VM disks, mail stores) may be captured in an internally inconsistent state; snapshot them with their own tools, or exclude them.
* Files held with exclusive locks on Windows are reported as *temporarily unavailable* and retried.
* Only file **content**, modification time and permission bits are versioned. ACLs, ownership (except as root on Linux), extended attributes and alternate data streams are not, and restore output says so.
* Empty directories and symlinks themselves are not versioned. Symlinks are not followed by default, and never outside the tracked folder.
* A snapshot is consistent at the metadata level; the scan before it is not an atomic filesystem snapshot of files that change while it runs.
* The Windows USN journal is only probed (it needs administrator rights). Reconciliation uses directory scanning, which works everywhere.

## Documentation

Start at the **[documentation index](docs/DOCUMENTATION.md)**: it says where to look for each task.

| Document | About |
|---|---|
| [Installation](docs/INSTALLATION.md) | Installing, updating, removing |
| [Recovery](docs/RECOVERY.md) | Getting files back; resolving conflicts |
| [CLI reference](docs/CLI.md) | Every command, option, setting and TUI key |
| [Storage](docs/STORAGE.md) | How file contents are stored and kept |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Problems and fixes |
| [Local API](docs/API.md) | The daemon's HTTP API |
| [Architecture](docs/ARCHITECTURE.md) | How the parts fit together |
| [Development](docs/DEVELOPMENT.md) | Working on the code, releasing |
| [Desktop app](https://github.com/Madhur-Prakash/Undo/blob/main/gui/undo_desktop/README.md) | The app's screens and code |
| [Contributing](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md) | Bugs, ideas, pull requests |
| [Security](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md) | Reporting a vulnerability |
| [Changelog](https://github.com/Madhur-Prakash/Undo/blob/main/CHANGELOG.md) | Changes in each version |

## Development

```sh
make setup       # or ./make.sh setup: uv sync, a separate .dev-home/ data directory, flutter pub get
make backend     # run the daemon in the foreground against .dev-home/
make test        # unit + integration (make test-stress for stress tests)
make lint typecheck
```

Try your changes on a **real installation** (the installer build on Windows, the systemd service on a server):

```sh
bash scripts/update_windows.sh      # Windows (Git Bash): build the installer from this checkout and install it
bash scripts/update_linux.sh        # Linux: reinstall from this checkout and restart the daemon
```

| Script | Does |
|---|---|
| [scripts/dev.py](https://github.com/Madhur-Prakash/Undo/blob/main/scripts/dev.py) | Task runner behind `make` and `./make.sh` |
| [scripts/build.py](https://github.com/Madhur-Prakash/Undo/blob/main/scripts/build.py) | Wheels, app build, Linux release archive |
| [scripts/release.py](https://github.com/Madhur-Prakash/Undo/blob/main/scripts/release.py) | Sets the version everywhere |
| [scripts/update_linux.sh](https://github.com/Madhur-Prakash/Undo/blob/main/scripts/update_linux.sh) | Updates a Linux install from the checkout |
| [scripts/update_windows.sh](https://github.com/Madhur-Prakash/Undo/blob/main/scripts/update_windows.sh) | Builds and installs the Windows installer |

* Full guide: **[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)**.
* Before opening a pull request: **[CONTRIBUTING.md](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md)**.
* Security problems: **[SECURITY.md](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md)** (report them privately, not as issues).

---

<div align="center" markdown>

MIT licensed ([LICENSE](https://github.com/Madhur-Prakash/Undo/blob/main/LICENSE)) · Changes in each version: [CHANGELOG.md](https://github.com/Madhur-Prakash/Undo/blob/main/CHANGELOG.md)

</div>
