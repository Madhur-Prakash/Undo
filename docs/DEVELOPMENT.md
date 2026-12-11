# Development

> **Undo docs** · [Index](README.md) · [Installation](INSTALLATION.md) · [CLI](CLI.md) · [Recovery](RECOVERY.md) · [Troubleshooting](TROUBLESHOOTING.md) · **Development** · [Architecture](ARCHITECTURE.md) · [Storage](STORAGE.md) · [API](API.md) · [Contributing](../CONTRIBUTING.md) · [Security](../SECURITY.md)
How to work on Undo: set up a checkout, run each part, check your changes, and try them on a real
installation with the update scripts. For how to report bugs and open pull requests, see
[CONTRIBUTING.md](../CONTRIBUTING.md); for security problems, [SECURITY.md](../SECURITY.md).

**On this page:**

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
| `gui/undo_desktop/` | The Flutter desktop app ([its README](../gui/undo_desktop/README.md)) |
| `gui/installer/` | Windows installer: `Undo.iss` (Inno Setup 7), `Undo.spec` (PyInstaller), entry points |
| `gui/assets/` | The app icon (`undo.ico`, `undo.png`) |
| `services/` | systemd unit and scripts (Linux), pywin32 service (Windows) |
| `packaging/linux/` | Linux release-archive installer and `.desktop` entry |
| `scripts/` | Task runner, build, release, update scripts (below) |
| `docs/` | This documentation |

The backend is the only place with logic. The CLI, the dashboard and the app all call the same
operations: in-process, or through the daemon's API. See [Architecture](ARCHITECTURE.md).

## Setup

You need:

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

All `make` targets that run Undo use `UNDO_HOME=.dev-home`, so development never touches the
history of an Undo you have installed.

Every target works three ways: `make <target>`, `./make.sh <target>` (Git Bash on Windows) and
`python scripts/dev.py <target>`.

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
| `build` | Wheels, desktop build, and on Linux the release archive ([scripts/build.py](../scripts/build.py)) |
| `docs` | Regenerate [API_OPENAPI.json](API_OPENAPI.json) from the FastAPI app |
| `clean` | Remove caches and build outputs |

## Running each part

Start the daemon in one terminal and use it from another:

```sh
make backend                       # daemon, console logs, data in .dev-home/
make cli ARGS="track ~/scratch"    # a throwaway folder to experiment with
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

Use a throwaway folder such as `~/scratch` while developing, not your real documents.

## Checks before you commit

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
| `backend/tests/unit/` | Hashing, blob store, exclusions, settings, versioning, retention and GC, restore safety, autostart, checkpoint |
| `backend/tests/integration/` | A real daemon (watcher, API, auth, ownership, restart), the CLI, the TUI |
| `backend/tests/filesystem/` | Event processing, symlinks, case sensitivity, permissions |
| `backend/tests/recovery/` | Crash recovery |
| `backend/tests/stress/` | Many files, concurrent captures, GC racing with capture |

Tests that cannot run on a platform skip themselves with a reason. For example, symlink tests
need Developer Mode on Windows, and POSIX-permission tests need Linux.

## Trying your changes on a real install

* Tests run against throwaway data directories.
* To see a change working on a **real installation**, use the update scripts. That covers
  autostart, the real data directory, the installed app, and the server's systemd service.
* The scripts install **whatever code is checked out**: a local branch as well as `git pull`.

### On Windows (Git Bash)

```sh
bash scripts/update_windows.sh                # build Undo-Setup-<version>.exe from this checkout, install it silently
bash scripts/update_windows.sh --no-build     # reinstall the installer you built last (seconds)
bash scripts/update_windows.sh --dev          # for a `uv tool install` setup instead of the installer
bash scripts/update_windows.sh --pull         # git pull first
```

The default mode tests exactly what users get: the frozen `undo.exe` and `undo-daemon.exe`, the
Flutter release build and the installer's steps. It:

1. builds the installer (logs in `gui/installer/build/`),
2. closes the app and stops the daemon,
3. installs silently with *start at sign-in* and *add to PATH*,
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

* detects how the daemon runs: systemd user service, system service, `undo start`, or not
  running;
* stops it and reinstalls;
* applies migrations and new default settings (`undo setup`);
* restarts the daemon, waits until it answers, and prints `undo status`.

**`--editable`** installs the checkout itself rather than a copy. After that, Python edits on the
server only need a daemon restart (`systemctl --user restart undo`), not a reinstall. That is
handy while iterating on a server; switch back with a plain `update_linux.sh` run.

### What to check after an update

```sh
undo --version
undo status              # daemon running, no "Recent errors", counts going up
undo service status      # autostart still installed
undo logs -n 50          # anything unexpected at startup
```

A schema migration or a new settings default is applied on the first start of the new code.
Data written by an older version stays readable.

## Releasing

1. Move the *Unreleased* entries in [CHANGELOG.md](../CHANGELOG.md) under a new version heading,
   with a compare link at the bottom.
2. Set the version everywhere: `uv run python scripts/release.py X.Y.Z --no-build`. This updates
   both Python packages, `__version__`, the Flutter `pubspec.yaml`, `uv.lock`, and the
   `VERSION=` line of the Linux download commands in README.md and INSTALLATION.md. Then:
   * `uv run python scripts/dev.py docs` regenerates `docs/API_OPENAPI.json`;
   * update the supported version in [SECURITY.md](../SECURITY.md) and the `undo --version`
     example in [INSTALLATION.md](INSTALLATION.md).
3. Run the checks above, then build the Windows installer
   ([how](INSTALLATION.md#building-the-installer)). It is written to
   `gui/installer/Undo-Setup-X.Y.Z.exe`; `bash scripts/update_windows.sh` builds it and installs it
   on this computer.
4. Build the Linux release archive **on a Linux machine** (any one with uv and the checkout; with
   Flutter installed it also contains the desktop app, without it the archive is server-only):

```sh
cd ~/undo
git pull
python3 scripts/build.py                    # writes dist/undo-linux-X.Y.Z.tar.gz
sha256sum dist/undo-linux-X.Y.Z.tar.gz      # line for SHA256SUMS.txt
```

5. Copy the archive to the computer you publish from (run this **there**, in the checkout), or
   upload it from the Linux machine with `gh release upload vX.Y.Z dist/undo-linux-X.Y.Z.tar.gz`:

```sh
scp user@server:~/undo/dist/undo-linux-X.Y.Z.tar.gz releases/linux/
```

6. Keep the finished files in `releases/` (git-ignored), one per version, and leave nothing in
   `gui/installer/` or `dist/`. Every file keeps the same name from the build to the release
   page; nothing is renamed:

| Built as | Kept as | Uploaded as |
|---|---|---|
| `gui/installer/Undo-Setup-X.Y.Z.exe` | `releases/windows/Undo-Setup-X.Y.Z.exe` | `Undo-Setup-X.Y.Z.exe` |
| `dist/undo-linux-X.Y.Z.tar.gz` (on Linux) | `releases/linux/undo-linux-X.Y.Z.tar.gz` | `undo-linux-X.Y.Z.tar.gz` |

7. Check the archive before publishing: its wheels must be `undo_cli-X.Y.Z` and `undo_core-X.Y.Z`.

```sh
tar -tzf releases/linux/undo-linux-X.Y.Z.tar.gz | grep whl
```

8. Optional: write `SHA256SUMS.txt` with one line per file
   (`sha256sum Undo-Setup-X.Y.Z.exe undo-linux-X.Y.Z.tar.gz > SHA256SUMS.txt`) so people can
   check downloads.
9. Commit, tag `vX.Y.Z`, push, and create a GitHub release. Attach `Undo-Setup-X.Y.Z.exe` and
   `undo-linux-X.Y.Z.tar.gz` exactly as they are named in `releases/`, plus `SHA256SUMS.txt` if
   made. The Linux download commands in the README and INSTALLATION.md link to
   `releases/download/vX.Y.Z/undo-linux-X.Y.Z.tar.gz`, so the name must match.

### Release file names

* From 2.1.2 on, every release file carries its version: `Undo-Setup-X.Y.Z.exe` and
  `undo-linux-X.Y.Z.tar.gz`. The name is the same when built, in `releases/`, and on GitHub.
* Do not rename files of releases already published. 1.0.0 to 2.1.1 have `undo-linux.tar.gz`,
  and their changelog entries and old links use that name.
* There is no fixed "latest" file name, so `releases/latest/download/...` links do not work
  for the Linux archive. The docs give two download commands instead
  ([Installation › Linux server](INSTALLATION.md#2-install-undo)):
  * one with a `VERSION=X.Y.Z` line, which `scripts/release.py` updates on each bump;
  * one that asks GitHub's API for the newest release
    ([Always the newest release](INSTALLATION.md#always-the-newest-release)). It finds the
    archive by the pattern `undo-linux-*.tar.gz`, so keep that name pattern.

## Conventions

* Python 3.12+, type-annotated and checked with mypy, formatted and linted with ruff.
* All business logic lives in `undo_core`. Clients only call `UndoService` operations, through
  `LocalBackend` or the API.
* Every write goes through a short `BEGIN IMMEDIATE` transaction. Slow work (hashing,
  compression) happens before it. See [Architecture › Concurrency model](ARCHITECTURE.md#concurrency-model).
* Never write file content without verifying it, and never overwrite a user's file without
  versioning it first. See [Recovery › Restore guarantees](RECOVERY.md#restore-guarantees).
* New behaviour gets a test. User-visible changes get a [CHANGELOG](../CHANGELOG.md) entry and,
  if needed, a docs update.
* Shell scripts (`*.sh`) are executable and use LF line endings:
  * [`.gitattributes`](../.gitattributes) keeps them LF, also on Windows.
  * Git attributes cannot set the executable bit. Add a new script with
    `git add --chmod=+x path/to/script.sh`, then check with `git ls-files -s -- '*.sh'`: each
    line must start with `100755`.
  * In the docs, run scripts with `sh` or `bash` (`sudo sh services/linux/install_service.sh`), so
    they work even from a copy that lost the executable bit.

---

Related: [Architecture](ARCHITECTURE.md) · [Installation › Building the installer](INSTALLATION.md#building-the-installer) · [Troubleshooting](TROUBLESHOOTING.md)
