<div align="center">

<img src="assets/undo.png" alt="Undo logo" width="80" height="80">

# Undo desktop app

**Browse, compare and restore the version history of your tracked folders.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Flutter 3.47](https://img.shields.io/badge/Flutter-3.47-02569B?logo=flutter&logoColor=white)
![Material 3](https://img.shields.io/badge/design-Material%203-757575?logo=materialdesign&logoColor=white)
![Riverpod 3.5](https://img.shields.io/badge/Riverpod-3.5-00B8D4)
![GoRouter 18.1](https://img.shields.io/badge/GoRouter-18.1-0175C2?logo=dart&logoColor=white)
![Dio 5.11](https://img.shields.io/badge/Dio-5.11-0175C2?logo=dart&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Linux GTK](https://img.shields.io/badge/Linux-GTK-E95420?logo=linux&logoColor=white)
![Plugins](https://img.shields.io/badge/Flutter%20plugins-none-555)

[Undo](../../README.md) · [Docs home](../../docs/DOCUMENTATION.md) · [Install](../../docs/INSTALLATION.md) · [Recover](../../docs/RECOVERY.md) · [Develop](../../docs/DEVELOPMENT.md) · [Troubleshoot](../../docs/TROUBLESHOOTING.md#desktop-app-and-api)

</div>

---

* Built with Flutter (Material 3), Riverpod, GoRouter and Dio. Runs on Windows and Linux.
* The app is a window onto the Undo daemon: it never reads Undo's database or stored file contents itself.
* Every action goes through the daemon's [local API](../../docs/API.md) (`127.0.0.1`, bearer token).

**On this page**

* [Screens](#screens)
* [How it finds the daemon](#how-it-finds-the-daemon)
* [Run and build](#run-and-build)
* [Layout](#layout)

---

## Screens

| Screen | What you can do |
|---|---|
| **Overview** | Daemon status, tracked folders, storage, recent activity, saved merges; a banner with *Download* when a newer Undo is out |
| **Files** | Find a file and open its history |
| **History** | Recent changes in all tracked folders |
| **Snapshots** | Create, compare (tick two, or pick them in *Compare*), restore, export as .zip, rename and delete named snapshots of a folder; automatic ones carry an *auto* badge |
| **Storage** | Usage, verify, retention, garbage collection, health checks (`undo doctor`), delete opened copies |
| **Settings** | Every setting the CLI can change, including *Automatic snapshots* (every hour, day at a time, week on a day, or a custom interval; how many to keep; the next run) and *Updates* (check on/off, *Check now*) |

**On a tracked folder** (*Overview*):

* roll back to a point in time ([how](../../docs/RECOVERY.md#rolling-back-a-whole-folder));
* delete history;
* pause or resume (`undo pause` / `undo resume`);
* scan now;
* see skipped files and why (`undo skipped`);
* remove it from Undo with its history (`undo deinit`).

**On a file** (its history):

* open a version in its app (`undo open`);
* export a version as a `.zip`;
* restore a version;
* compare two versions, or a version with the file on disk;
* delete a version, or the file's older history.

**Restoring:**

* Always shows a preview first, filterable by outcome; conflicts and errors are listed first.
* Any item can be compared with the file on disk.
* Conflicts can be resolved in the merge editor: keep disk, use version, or both, or edit the result.
  * *Save resolution* keeps it with Undo; restoring the version applies it.
  * Unfinished merges can be saved and resumed.

> [!NOTE]
> A file is never overwritten without confirmation, and its current content is saved as a version first. More: [Recovery › Comparing and resolving conflicts](../../docs/RECOVERY.md#comparing-and-resolving-conflicts).

## How it finds the daemon

1. It reads `daemon.json` and `api_token` from the data directory:
   * Windows: `%LOCALAPPDATA%\Undo`;
   * Linux: `~/.local/share/undo`;
   * or `UNDO_HOME`, if set.
2. If no daemon answers and `daemon.autostart` is on (the default), it starts one:
   * installed with the Windows installer: `backend\undo-daemon.exe --setup` next to `Undo.exe` (no console window; `--setup` creates the data directory on first run);
   * otherwise: `undo setup` and `undo start`, using `UNDO_CLI` if set, else `undo` on `PATH`.

Not connecting? [Troubleshooting › Desktop app and API](../../docs/TROUBLESHOOTING.md#desktop-app-and-api).

## Run and build

**Run it in development**, from the repository root. The daemon comes from the `undo` command, so set it up first:

```sh
make setup
make gui            # or: ./make.sh gui   (flutter run -d windows / -d linux)
```

**Check and build**, from this folder:

```sh
flutter pub get
flutter analyze
flutter test
flutter build windows --release   # build/windows/x64/runner/Release/Undo.exe
flutter build linux --release     # build/linux/x64/release/bundle/undo_desktop
```

| Platform | Needs |
|---|---|
| Windows | Visual Studio 2022 with *Desktop development with C++*. No Flutter plugins are used, so Developer Mode is not needed. |
| Linux | `clang cmake ninja-build pkg-config libgtk-3-dev`. The folder picker uses `zenity` or `kdialog`, whichever is installed. |

> [!TIP]
> Check Dart changes with `flutter analyze` only. Do not run `dart format` over the whole app: it buries the real change in the diff.

**Ship it on Windows:**

* Compile [`../installer/Undo.iss`](../installer/Undo.iss) with Inno Setup 7 ([how](../../docs/INSTALLATION.md#building-the-installer)).
* It bundles this app with the backend (`undo.exe`, `undo-daemon.exe`) into one setup program.

## Layout

| Path | Contents |
|---|---|
| `lib/main.dart` | Entry point |
| `lib/app/` | App widget, routes (GoRouter), the sidebar shell |
| `lib/core/api/` | Finding and starting the daemon; the API client |
| `lib/core/models/` | Data classes for API responses |
| `lib/core/providers/` | Riverpod providers: the daemon connection and backend-backed data |
| `lib/core/theme/`, `lib/core/util/` | Light and dark themes; size, time and path formatting |
| `lib/features/` | One folder per screen, plus the dialogs |
| `lib/shared/` | Shared widgets, confirmation dialogs, the folder picker, the `.zip` export flow |
| `windows/runner/` | Native Windows host (see below) |
| `linux/` | Native Linux host |
| `assets/undo.png` | Sidebar logo (the app icon, 256 px) |
| `test/` | Unit and widget tests |

**Notes:**

* `lib/core/api/discovery.dart` finds the data directory and the daemon, and starts the daemon. `undo_api.dart` is the typed API client (Dio).
* `windows/runner/flutter_window.cpp` implements the native folder picker on the `undo/native` channel, so the app needs no Flutter plugins.
* `windows/runner/main.cpp` sets the window title and size, and holds the `UndoDesktopRunning` mutex the installer checks for.
* `lib/features/restore/merge_editor.dart` is the merge editor; `lib/features/history/diff_view.dart` the side-by-side comparison.

---

<div align="center">

[Undo README](../../README.md) · [Docs home](../../docs/DOCUMENTATION.md) · [Architecture](../../docs/ARCHITECTURE.md) · [Contributing](../../CONTRIBUTING.md) · [Security](../../SECURITY.md)

</div>
