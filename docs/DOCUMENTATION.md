<div align="center" markdown>

<img src="https://raw.githubusercontent.com/Madhur-Prakash/Undo/main/gui/assets/undo.png" alt="Undo logo" width="96" height="96">

# Undo documentation

**Everything about installing, using, understanding and developing Undo.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-server%20%7C%20desktop-FCC624?logo=linux&logoColor=black)
![Interfaces](https://img.shields.io/badge/use%20it%20from-app%20%C2%B7%20TUI%20%C2%B7%20CLI-6A5ACD)
[![licence MIT](https://img.shields.io/badge/licence-MIT-2E7D32)](https://github.com/Madhur-Prakash/Undo/blob/main/LICENSE)

**[Project home](index.md)** · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · [CLI](CLI.md) · [Storage](STORAGE.md) · [Troubleshoot](TROUBLESHOOTING.md) · [API](API.md) · [Architecture](ARCHITECTURE.md) · [Develop](DEVELOPMENT.md)

</div>

---

## Start here

| I want to… | Read |
|---|---|
| Install Undo | [Installation](INSTALLATION.md) |
| Choose what to track | [Installation › Choosing what to track](INSTALLATION.md#choosing-what-to-track) |
| Get a file back | [Recovery](RECOVERY.md) |
| Resolve a conflict | [Recovery › Comparing and resolving](RECOVERY.md#comparing-and-resolving-conflicts) |
| Open an old version in its app (video, photo, PDF) | [Storage › Opened copies](STORAGE.md#opened-copies) |
| Take snapshots automatically | [CLI › Snapshots](CLI.md#snapshots) |
| Export a snapshot or version as a `.zip` | [CLI › Snapshots](CLI.md#snapshots), [CLI › History](CLI.md#history) |
| Look up a command or setting | [CLI reference](CLI.md) |
| Fix a problem | [Troubleshooting](TROUBLESHOOTING.md) |
| Check that Undo starts automatically | [Windows](INSTALLATION.md#starting-at-sign-in) · [Linux](INSTALLATION.md#5-start-the-daemon-and-keep-it-running) |
| Update Undo | [Windows](INSTALLATION.md#updating) · [Linux server](INSTALLATION.md#updating-on-linux) |
| Move the data directory | [Storage › Moving the data directory](STORAGE.md#moving-the-data-directory) |
| Know how renames and moves are kept | [Recovery › Renames and moves](RECOVERY.md#renames-and-moves) |
| Track photos and videos | [Storage › Photos, videos and other large files](STORAGE.md#photos-videos-and-other-large-files) |
| Script against the daemon | [Local API](API.md) |
| See how it works inside | [Architecture](ARCHITECTURE.md) · [Storage](STORAGE.md) |
| Work on the code | [Development](DEVELOPMENT.md) |
| Report a bug or open a pull request | [Contributing](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md) |
| Report a security problem | [Security policy](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md) |

## All documents

Read them in this order, or jump straight to what you need. Every page links to the next one.

| # | Document | What is in it |
|---|---|---|
| 1 | [Installation](INSTALLATION.md) | Windows, Linux server, Linux desktop, from source; updating and removing |
| 2 | [Recovery](RECOVERY.md) | Restoring files and folders, resolving conflicts, renames, crash recovery |
| 3 | [CLI reference](CLI.md) | Every command, setting and TUI key |
| 4 | [Storage](STORAGE.md) | The data directory, retention, garbage collection, opened copies |
| 5 | [Troubleshooting](TROUBLESHOOTING.md) | Problems and how to fix them |
| 6 | [Local API](API.md) | Endpoints and examples ([OpenAPI schema](https://github.com/Madhur-Prakash/Undo/blob/main/API_OPENAPI.json)) |
| 7 | [Architecture](ARCHITECTURE.md) | Components, concurrency, scheduled jobs, packaging |
| 8 | [Development](DEVELOPMENT.md) | Setup, checks, testing on a real install, releasing |

**Elsewhere in the repository:**

| Document | What is in it |
|---|---|
| [README](https://github.com/Madhur-Prakash/Undo/blob/main/README.md) | What Undo is, quick start |
| [Desktop app](https://github.com/Madhur-Prakash/Undo/blob/main/gui/undo_desktop/README.md) | The app's screens and code |
| [Windows installer script](https://github.com/Madhur-Prakash/Undo/blob/main/gui/installer/Undo.iss) | How the installer is built |
| [Contributing](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md) | Bugs, ideas, pull requests |
| [Security policy](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md) | Reporting a vulnerability |
| [Changelog](https://github.com/Madhur-Prakash/Undo/blob/main/CHANGELOG.md) | What changed in each version |
| [License](https://github.com/Madhur-Prakash/Undo/blob/main/LICENSE) | MIT |

## Undo in one minute

* **The daemon** (`undo-daemon`) runs in the background:
  * watches your tracked folders;
  * saves a version of every file when it changes;
  * takes [automatic snapshots](CLI.md#snapshots) if you turn them on;
  * serves a [local API](API.md) on `127.0.0.1`.
* **Three ways to use it**, all talking to that daemon:
  * the **desktop app** ([screens](https://github.com/Madhur-Prakash/Undo/blob/main/gui/undo_desktop/README.md));
  * the **`undo` command** ([reference](CLI.md));
  * the **terminal dashboard**, `undo tui` ([keys](CLI.md#terminal-ui)).
* **The data directory** holds everything Undo stores ([details](STORAGE.md)):
  * Windows: `%LOCALAPPDATA%\Undo`;
  * Linux: `~/.local/share/undo`;
  * the database, the compressed file contents, the settings and the API token.

!!! note "Note"
    Your tracked files are never moved or changed, except when you restore.

---

<div align="center" markdown>

[Next: Installation →](INSTALLATION.md)

</div>
