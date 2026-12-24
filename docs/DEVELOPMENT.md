<div align="center" markdown>

# Development

**Set up a checkout, run each part, check your changes, try them on a real install, and release.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![uv 0.12](https://img.shields.io/badge/uv-0.12-DE5FE9?logo=uv&logoColor=white)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flutter 3.47](https://img.shields.io/badge/Flutter-3.47-02569B?logo=flutter&logoColor=white)
![ruff 0.17](https://img.shields.io/badge/ruff-0.17-D7FF64?logo=ruff&logoColor=black)
![mypy 2.4](https://img.shields.io/badge/mypy-2.4-2A6DB2)
![pytest 9.2](https://img.shields.io/badge/pytest-9.2-0A9EDC?logo=pytest&logoColor=white)
![Inno Setup 7](https://img.shields.io/badge/Inno%20Setup-7-264DE4)
![For](https://img.shields.io/badge/for-contributors-B8860B)

[Docs home](index.md) · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · [CLI](CLI.md) · [Storage](STORAGE.md) · [Troubleshoot](TROUBLESHOOTING.md) · [API](API.md) · [Architecture](ARCHITECTURE.md) · **Develop**

</div>

---

* Reporting bugs and opening pull requests: [CONTRIBUTING.md](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md).
* Security problems: [SECURITY.md](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md).
* How the code fits together: [Architecture](ARCHITECTURE.md).

**On this page**

* [Repository layout](#repository-layout)
* [Setup](#setup)
* [Running each part](#running-each-part)
* [Checks before you commit](#checks-before-you-commit)
* [Trying your changes on a real install](#trying-your-changes-on-a-real-install)
* [Releasing](#releasing)
* [Conventions](#conventions)

---

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | `undo_core`: storage, versioning, file watching, restore, the daemon and its API. Tests in `backend/tests/`. |
| `cli/` | `undo_cli`: the `undo` command (Typer + Rich) and the terminal dashboard (Textual) |
| `gui/undo_desktop/` | The Flutter desktop app ([its README](https://github.com/Madhur-Prakash/Undo/blob/main/gui/undo_desktop/README.md)) |
| `gui/installer/` | Windows installer: `Undo.iss` (Inno Setup 7), `Undo.spec` (PyInstaller), entry points |
| `gui/assets/` | The app icon (`undo.ico`, `undo.png`) |
| `services/` | systemd unit and scripts (Linux), pywin32 service (Windows) |
| `packaging/linux/` | Linux release-archive installer and `.desktop` entry |
| `scripts/` | Task runner, build, release and update scripts (below) |
| `docs/` | This documentation |

!!! note "Note"
    The backend is the only place with logic. The CLI, the dashboard and the app all call the same operations: in-process, or through the daemon's [API](API.md).

## Setup

**You need:**

* [uv](https://docs.astral.sh/uv/). It installs Python 3.12 from `.python-version`.
* For the app: [Flutter](https://flutter.dev).
* On Windows: Visual Studio 2022 with *Desktop development with C++*.

```sh
git clone https://github.com/Madhur-Prakash/Undo.git && cd Undo
make setup            # or: ./make.sh setup   (Git Bash / no make)   or: python scripts/dev.py setup
```

`make setup`:

* runs `uv sync --all-packages`, which creates `.venv` with the backend, CLI and dev tools;
* sets up a **separate development data directory**, `.dev-home/`;
* runs `flutter pub get`.

!!! tip "Tip"
    All `make` targets that run Undo use `UNDO_HOME=.dev-home`, so development never touches the history of an Undo you have installed.

Every target works three ways: `make <target>`, `./make.sh <target>` (Git Bash on Windows) and `python scripts/dev.py <target>`.

| Target | What it does |
|---|---|
| `setup` | `uv sync`, set up `.dev-home/`, `flutter pub get` |
| `backend` | Run the daemon in the foreground with logs on the console (`.dev-home`) |
| `cli ARGS="…"` | Run `undo …` against `.dev-home`, e.g. `make cli ARGS="status"` |
| `tui` | The terminal dashboard against `.dev-home` |
| `gui` | `flutter run` the desktop app against `.dev-home` |
| `test` | Unit and integration tests (no stress) |
| `test-unit` · `test-integration` · `test-stress` | One group of tests |
| `lint` · `format` · `typecheck` | ruff (+ `flutter analyze`) · ruff format (+ `dart format`) · mypy |
| `install` | Put an **editable** `undo` on your `PATH` with `uv tool` (follows the checkout) |
| `build` | Wheels, desktop build, and on Linux the release archive ([scripts/build.py](https://github.com/Madhur-Prakash/Undo/blob/main/scripts/build.py)) |
| `docs` | Regenerate [API_OPENAPI.json](https://github.com/Madhur-Prakash/Undo/blob/main/API_OPENAPI.json) from the FastAPI app |
| `clean` | Remove caches and build outputs |

## Running each part

Start the daemon in one terminal and use it from another:

```sh
make backend                       # daemon, console logs, data in .dev-home/
make cli ARGS="init ~/scratch"     # a throwaway folder to experiment with
make cli ARGS="status"
make tui
make gui
```

Without `make`, run the same things with an explicit data directory:

```sh
export UNDO_HOME="$PWD/.dev-home"          # PowerShell: $env:UNDO_HOME = "$PWD\.dev-home"
uv run undo setup
uv run python -m undo_core.daemon --console-log
uv run undo init ~/scratch
```

!!! warning "Warning"
    Use a throwaway folder such as `~/scratch` while developing, not your real documents.

## Checks before you commit

To build the documentation site, install its dependencies with `python -m pip install -r requirements-docs.txt`, then run `python -m mkdocs build --strict`.

```sh
make format        # ruff format + autofix, dart format
make lint          # ruff check, flutter analyze
make typecheck     # mypy on backend and CLI (untyped functions are checked too)
make test          # unit + integration (about 1.5 minutes)
make test-stress   # optional: concurrency and GC/capture races
cd gui/undo_desktop && flutter test
```

| Folder | What it tests |
|---|---|
| `backend/tests/unit/` | Hashing, blob store, exclusions, settings, versioning, schedules, export, update check, retention and GC, restore safety, autostart, checkpoint |
| `backend/tests/integration/` | A real daemon (watcher, API, auth, ownership, restart), the CLI, the TUI |
| `backend/tests/filesystem/` | Event processing, symlinks, case sensitivity, permissions |
| `backend/tests/recovery/` | Crash recovery |
| `backend/tests/stress/` | Many files, concurrent captures, GC racing with capture |
| `gui/undo_desktop/test/` | Widget tests: formatting, models, toolbar layout, the snapshot, export, update and settings screens |

* Tests that cannot run on a platform skip themselves with a reason.
* For example, symlink tests need Developer Mode on Windows, and POSIX-permission tests need Linux.
* CI runs the full Python suite, including stress tests, on Linux and Windows; Flutter analysis/tests on both; Python lint/type checks and a strict documentation build. Docs deploy after CI passes on `main`.

## Trying your changes on a real install

* Tests run against throwaway data directories.
* To see a change working on a **real installation**, use the update scripts: they cover autostart, the real data directory, the installed app, and the server's systemd service.
* The scripts install **whatever code is checked out**: a local branch as well as `git pull`.

### On Windows (Git Bash)

```sh
bash scripts/update_windows.sh                # build Undo-Setup-<version>.exe from this checkout, install it silently
bash scripts/update_windows.sh --no-build     # reinstall the installer you built last (seconds)
bash scripts/update_windows.sh --dev          # for a `uv tool install` setup instead of the installer
bash scripts/update_windows.sh --pull         # git pull first
```

The default mode tests exactly what users get (the frozen `undo.exe` and `undo-daemon.exe`, the Flutter release build, the installer's steps). It:

1. builds the installer (logs in `gui/installer/build/`);
2. closes the app and stops the daemon;
3. installs silently with *start at sign-in* and *add to PATH*;
4. prints `undo --version`, `undo status` and `undo service status`.

Then open a **new** terminal and try your change with `undo …`, or open the app.

### On a Linux server

```sh
cd ~/undo
git fetch && git checkout my-branch           # or: git pull
bash scripts/update_linux.sh                  # reinstall from this checkout, restart the daemon
bash scripts/update_linux.sh --editable       # editable install (see below)
bash scripts/update_linux.sh --pull           # git pull first
```

The script:

* detects how the daemon runs: systemd user service, system service, `undo start`, or not running;
* stops it and reinstalls;
* applies migrations and new default settings (`undo setup`);
* restarts the daemon, waits until it answers, and prints `undo status`.

**`--editable`** installs the checkout itself rather than a copy:

* After that, Python edits on the server need only a daemon restart, not a reinstall:

  ```sh
  systemctl --user restart undo
  ```

* Handy while iterating on a server.
* Switch back to a normal install with a plain run:

  ```sh
  bash scripts/update_linux.sh
  ```

### What to check after an update

```sh
undo --version
undo status              # daemon running, no "Recent errors", counts going up
undo service status      # autostart still installed
undo logs -n 50          # anything unexpected at startup
```

* A schema migration or a new settings default is applied on the first start of the new code.
* Data written by an older version stays readable.

## Releasing

!!! note "Important"
    Finished files go in `releases/` (git-ignored), one per version, with the same name from the build to the release page. Nothing is renamed.

1. **Changelog.** Move the *Unreleased* entries in [CHANGELOG.md](https://github.com/Madhur-Prakash/Undo/blob/main/CHANGELOG.md) under a new version heading, with a compare link at the bottom.

2. **Version.** Set it everywhere: both Python packages, `__version__`, the Flutter `pubspec.yaml`, `uv.lock`, and the `VERSION=` line of the Linux download commands in README.md and INSTALLATION.md:

   ```sh
   uv run python scripts/release.py X.Y.Z --no-build
   uv run python scripts/dev.py docs          # regenerates docs/API_OPENAPI.json
   ```

   Then update by hand: the supported version in [SECURITY.md](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md), and the `undo --version` example in [INSTALLATION.md](INSTALLATION.md).

3. **Windows installer.** Run the checks above, then build it ([how](INSTALLATION.md#building-the-installer)). It is written to `gui/installer/Undo-Setup-X.Y.Z.exe`. This builds it and installs it on this computer:

   ```sh
   bash scripts/update_windows.sh
   ```

4. **Linux archive**, on a Linux machine (any one with uv and the checkout; with Flutter it also contains the desktop app, without it the archive is server-only):

   ```sh
   cd ~/undo
   git pull
   python3 scripts/build.py                    # writes dist/undo-linux-X.Y.Z.tar.gz
   sha256sum dist/undo-linux-X.Y.Z.tar.gz      # line for SHA256SUMS.txt
   ```

5. **Copy the archive** to the computer you publish from (run this **there**, in the checkout):

   ```sh
   scp user@server:~/undo/dist/undo-linux-X.Y.Z.tar.gz releases/linux/
   ```

   Or upload it from the Linux machine:

   ```sh
   gh release upload vX.Y.Z dist/undo-linux-X.Y.Z.tar.gz
   ```

6. **Keep the finished files** in `releases/`, and leave nothing in `gui/installer/` or `dist/`:

   | Built as | Kept as | Uploaded as |
   |---|---|---|
   | `gui/installer/Undo-Setup-X.Y.Z.exe` | `releases/windows/Undo-Setup-X.Y.Z.exe` | `Undo-Setup-X.Y.Z.exe` |
   | `dist/undo-linux-X.Y.Z.tar.gz` (on Linux) | `releases/linux/undo-linux-X.Y.Z.tar.gz` | `undo-linux-X.Y.Z.tar.gz` |

7. **Check the archive** before publishing: its wheels must be `undo_cli-X.Y.Z` and `undo_core-X.Y.Z`.

   ```sh
   tar -tzf releases/linux/undo-linux-X.Y.Z.tar.gz | grep whl
   ```

8. **Optional checksums**, one line per file, so people can check downloads:

   ```sh
   sha256sum Undo-Setup-X.Y.Z.exe undo-linux-X.Y.Z.tar.gz > SHA256SUMS.txt
   ```

9. **Publish.** Commit, tag `vX.Y.Z`, push, and create a GitHub release. Attach `Undo-Setup-X.Y.Z.exe` and `undo-linux-X.Y.Z.tar.gz` exactly as they are named in `releases/`, plus `SHA256SUMS.txt` if made.

   ```sh
   git tag -a vX.Y.Z -m "Undo X.Y.Z"
   git push origin main vX.Y.Z
   ```

!!! warning "Warning"
    The Linux download commands in the README and INSTALLATION.md link to `releases/download/vX.Y.Z/undo-linux-X.Y.Z.tar.gz`, so the uploaded name must match exactly.

### Release file names

* From 2.1.2 on, every release file carries its version: `Undo-Setup-X.Y.Z.exe` and `undo-linux-X.Y.Z.tar.gz`. The name is the same when built, in `releases/`, and on GitHub.
* Do not rename files of releases already published. 1.0.0 to 2.1.1 have `undo-linux.tar.gz`, and their changelog entries and old links use that name.
* There is no fixed "latest" file name, so `releases/latest/download/...` links do not work for the Linux archive. The docs give two download commands instead ([Installation › Linux server](INSTALLATION.md#2-install-undo)):
  * one with a `VERSION=X.Y.Z` line, which `scripts/release.py` updates on each bump;
  * one that asks GitHub's API for the newest release ([Always the newest release](INSTALLATION.md#always-the-newest-release)). It finds the archive by the pattern `undo-linux-*.tar.gz`, so keep that name pattern.

## Conventions

| Area | Rule |
|---|---|
| Python | 3.12+, type-annotated and checked with mypy, formatted and linted with ruff |
| Logic | All business logic lives in `undo_core`. Clients only call `UndoService` operations, through `LocalBackend` or the API. |
| Writes | Every write goes through a short `BEGIN IMMEDIATE` transaction; slow work (hashing, compression) happens before it ([Concurrency model](ARCHITECTURE.md#concurrency-model)) |
| Safety | Never write file content without verifying it, and never overwrite a user's file without versioning it first ([Restore guarantees](RECOVERY.md#restore-guarantees)) |
| Changes | New behaviour gets a test. User-visible changes get a [CHANGELOG](https://github.com/Madhur-Prakash/Undo/blob/main/CHANGELOG.md) entry and, if needed, a docs update. |
| Database | A schema change is a new `backend/src/undo_core/database/migrations/mNNNN_*.py` with `upgrade(conn)`; it runs by itself when a data directory is opened |

**Shell scripts** (`*.sh`) are executable and use LF line endings:

* [`.gitattributes`](https://github.com/Madhur-Prakash/Undo/blob/main/.gitattributes) keeps them LF, also on Windows.
* Git attributes cannot set the executable bit. Add a new script with:

  ```sh
  git add --chmod=+x path/to/script.sh
  ```

* Then check: each line must start with `100755`.

  ```sh
  git ls-files -s -- '*.sh'
  ```

* In the docs, run scripts with `sh` or `bash` (`sudo sh services/linux/install_service.sh`), so they work even from a copy that lost the executable bit.

---

<div align="center" markdown>

[← Previous: Architecture](ARCHITECTURE.md) · [Docs home](index.md) · [Contributing →](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md)

</div>
