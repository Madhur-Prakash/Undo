<div align="center" markdown>

# Troubleshooting

**Each problem below has its cause and a fix you can copy and run.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-server%20%7C%20desktop-FCC624?logo=linux&logoColor=black)
![For](https://img.shields.io/badge/for-users-2E7D32)
[![Issues](https://img.shields.io/badge/still%20stuck%3F-open%20an%20issue-B22222)](https://github.com/Madhur-Prakash/Undo/issues)

[Docs home](README.md) · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · [CLI](CLI.md) · [Storage](STORAGE.md) · **Troubleshoot** · [API](API.md) · [Architecture](ARCHITECTURE.md) · [Develop](DEVELOPMENT.md)

</div>

---

## First, look

These three commands answer most questions:

```sh
undo status        # is the daemon running, what is tracked, recent errors
undo doctor        # checks permissions, database, disk space, token, inotify limit
undo logs -n 200   # the daemon's log, pretty-printed
```

| CLI | App | TUI |
|---|---|---|
| `undo doctor` | *Storage › Run checks* | *Storage › Checks* |
| `undo skipped` | *Skipped files* card, or a folder's block icon | *Roots* › `k` |

**On this page**

* [Installing and starting](#installing-and-starting): command not found, autostart, data directory in use, old behaviour after an update
* [Tracking](#tracking): wrong folder, overlapping folders, paused folders, slow or huge first scan
* [Capturing changes](#capturing-changes): changes missing, inotify limit, skipped files, high CPU
* [Restoring](#restoring): conflicts, damaged data, no history, opened copies
* [Snapshots, export and updates](#snapshots-export-and-updates): no automatic snapshots, export errors, update check
* [Storage and disk space](#storage-and-disk-space): space not freed, growing usage, database errors
* [Desktop app and API](#desktop-app-and-api): not connected, API page, busy port
* [Building the installer](#building-the-installer): compile errors, antivirus, Flutter, missing icons
* [Logs and resetting](#logs-and-resetting): reading logs, starting over

!!! tip "Tip"
    Still stuck? [Open an issue](https://github.com/Madhur-Prakash/Undo/issues) with the output of `undo status` and `undo doctor`. For a security problem, follow the [security policy](https://github.com/Madhur-Prakash/Undo/blob/main/SECURITY.md) instead.

---

## Installing and starting

### `undo` is not recognised (Windows)

**Cause:** the terminal was opened before Setup added `undo` to `PATH`.

**Fix:** open a new terminal (in VS Code, close and reopen VS Code), then:

```powershell
undo --version
```

**Or** use the full path, which always works:

```powershell
& "$env:LOCALAPPDATA\Programs\Undo\backend\undo.exe" status
```

### `undo: command not found` (Linux)

**Cause:** `~/.local/bin` is not on `PATH`.

**Fix:**

```sh
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
undo --version
```

### `Undo is not set up`

**Cause:** no data directory yet, or `--data-dir` / `UNDO_HOME` points somewhere else.

**Fix:**

```sh
undo setup
undo config        # shows which data directory is used
```

### `undo service install` says *"schtasks failed: Access is denied"* (Windows)

**Cause:** older builds used a scheduled task, which Windows only lets administrators create.

**Fix:** [update Undo](INSTALLATION.md#updating). Autostart now uses the per-user Run key and needs no admin. Then:

```powershell
undo service install
undo service status      # autostart at sign-in: installed
```

### `undo service status` says *not installed*

**Cause:** the *Start at sign-in* option was unticked in Setup, or an older build.

**Fix:**

```sh
undo service install
undo service status
```

### The daemon does not start at sign-in (Windows), but `undo service status` says *installed*

**Cause:** *Undo* is disabled in Task Manager's startup list, or the registered command points at an old data directory or program folder.

**Check:**

```powershell
undo service status
reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v Undo
```

**Fix:**

1. *Task Manager › Startup apps › Undo › **Enable***.
2. Re-register it with the current folders:

```sh
undo service install
```

More: [Installation › Starting at sign-in](INSTALLATION.md#starting-at-sign-in).

### The daemon stopped while the computer slept (Windows)

**Cause:** Windows can end background programs during sleep (Modern Standby) or shutdown. The daemon is then gone until something starts it again.

**Check:**

```powershell
undo status               # last down  <start> to <end> (<duration>), ended unexpectedly (sleep, ...)
undo service status       # tray icon and restart after sleep: running
```

**Fix:** the [tray icon](INSTALLATION.md#the-tray-icon) starts the daemon again within seconds of waking. If `undo service status` says the tray is *not running*, or the registered command has no `--tray`:

```powershell
undo service install
```

* Changes made while the daemon was down are found by the rescan it runs when it starts.
* Linux: systemd restarts the daemon (`Restart=on-failure`); see [Installation › After sleep](INSTALLATION.md#after-sleep-a-crash-or-a-killed-process).

### Undo uses the old data directory after moving it

**Cause:** `UNDO_HOME` is not visible yet (an old terminal or app session), or autostart still has the old path.

**Fix:** open a new terminal, re-run autostart, and check the path:

```sh
undo service install
undo config --path
```

Full steps: [Storage › Moving the data directory](STORAGE.md#moving-the-data-directory).

### Linux service stops when you log out, or does not start at boot

**Cause:** linger is off, so systemd only runs user services while you are logged in.

**Check:**

```sh
loginctl show-user "$USER" -p Linger      # Linger=no means off
```

**Fix:**

```sh
sudo loginctl enable-linger "$USER"
```

!!! tip "Tip"
    The [system service](INSTALLATION.md#option-a-system-service) starts at boot and needs no linger.

### `systemctl is-enabled undo` says *"could not be found"*

**Cause:** that command checks the **system** service, but `undo service install` installs a **user** service.

**Fix:** add `--user`:

```sh
systemctl --user is-enabled undo
systemctl --user status undo
```

### *"The Undo data directory is in use by another process"* (exit 6)

**Cause:** the daemon, or another `undo` command, holds the data directory. After `kill`, the daemon is still finishing its current step.

**Fix (Linux):** stop it through systemd and wait until it is inactive:

```sh
systemctl --user stop undo
systemctl --user is-active undo           # repeat until: inactive
```

If it hangs, force it. This is safe for your data: writes are crash-safe.

```sh
systemctl --user kill -s KILL undo
```

**Fix (Windows, or no systemd):**

```sh
undo stop
```

### *"Daemon exited during startup"*

**Cause:** the daemon hit an error before it could answer.

**Fix:** run it in the foreground to see the error:

```sh
undo start --foreground
undo logs -n 50
```

### Behaviour is still the old one after an update

**Cause:** the old build is still installed.

**Fix (Windows, Git Bash, in the repository):**

```sh
bash scripts/update_windows.sh
```

**Fix (Linux):**

```sh
bash ~/undo/scripts/update_linux.sh
```

**Check:**

```sh
undo --version
undo status
```

---

## Tracking

### `undo init .` tracked your home folder, or said *"Cannot track Undo's own data directory"*

**Cause:** older builds sent `.` as typed, and the daemon resolved it from its own working directory.

**Fix:** update Undo, or pass a full path:

```sh
undo init ~/project                 # Linux
undo init "$PWD"                    # PowerShell or bash: the current folder
```

**Remove the wrong folder** and free its space:

```sh
undo roots                          # find the wrong path
undo deinit /home/you -y            # replace with that path
undo storage gc
```

### *"is inside Undo's program folder"*

**Cause:** you picked `…\Programs\Undo` in the folder picker.

**Fix:** choose the folder that holds your files, for example:

```powershell
undo init "$env:USERPROFILE\Documents"
```

### *"… is inside tracked root …"* or *"… contains tracked root …"*

**Cause:** tracked folders cannot overlap: a tracked folder already covers everything below it. A *paused* folder counts too.

**Fix:** keep the parent only. Remove the other folder (pausing it is not enough):

```sh
undo roots
undo deinit /path/to/inner/folder
```

!!! warning "Warning"
    This deletes that folder's history. To keep it, leave both folders as they are, and exclude what you don't need:

    ```sh
    undo exclude add PATTERN
    ```

### `undo init` says *"… is already tracked but paused"*

**Cause:** the folder was paused. It is still in `undo roots` as *disabled*, with its history.

**Fix:** resume it (the app's play icon, or `e` on *Roots* in the TUI):

```sh
undo resume /path/to/folder
```

**Or** start over without its history:

```sh
undo deinit /path/to/folder
undo init /path/to/folder
```

### `undo init` shows *"Tracking …"* for a long time

**Cause:** with no daemon running, the first scan happens in your terminal and prints nothing until it ends. Large trees take minutes.

**Fix:** press **Ctrl+C**. That is safe: the folder stays tracked. Then let the daemon scan in the background:

```sh
undo roots                           # the folder is listed
systemctl --user start undo          # Linux; on Windows: undo start
undo status                          # "reconciling yes", counts going up
```

**Next time**, skip the scan in the terminal:

```sh
undo init ~/project --no-scan
```

### The first scan is huge

**Cause:** generated or downloaded files in the folder. Package folders (`node_modules/`, `venv/`, `target/`, …) are already skipped; build outputs and data are not.

**Fix:** find what is big, exclude it, then scan:

```sh
du -sh ~/project/* ~/project/.[!.]* 2>/dev/null | sort -h | tail -15
undo exclude add "dist/"
undo exclude add "*.csv"
undo scan ~/project
```

More: [Installation › Choosing what to track](INSTALLATION.md#choosing-what-to-track).

---

## Capturing changes

### Changes are not captured

**Check** that the daemon runs and the folder is enabled, and see what was skipped and why:

```sh
undo status
undo roots
undo skipped | head -20
```

**Fix:** reconcile now:

```sh
undo scan
```

### *"inotify watch limit reached … using polling"* (Linux)

**Cause:** the folder tree needs more inotify watches than the system allows. Undo then polls, which still captures changes, only later.

**Fix:** raise the limit once, then restart the daemon:

```sh
echo fs.inotify.max_user_watches=524288 | sudo tee /etc/sysctl.d/90-undo.conf
sudo sysctl --system
systemctl --user restart undo
undo status                          # watch shows "inotify", no recent error
```

### Files skipped as `temporarily_unavailable`

**Cause:** another program holds an exclusive lock: common on Windows for databases, Outlook PST files and VM disks. Undo retries `capture.max_retries` times.

**Fix:** close that program, or exclude those files:

```sh
undo exclude add "*.pst"
```

### Files skipped as `permission_denied`

**Cause:** the daemon's account cannot read the file.

**Fix:** run the daemon as the user who owns the files: the per-user service, or on Linux:

```sh
sudo sh services/linux/install_service.sh --system --user OWNER
```

### Files skipped as `too_large`

**Cause:** the file is larger than `capture.max_file_size` (default 4 GiB).

**Fix:**

```sh
undo settings set capture.max_file_size 20GB
undo scan
```

### High CPU during the first scan

**Cause:** expected once: every file is hashed and compressed. Later scans only look at changed files.

**Fix (small machines):**

```sh
undo settings set capture.max_concurrent 1
undo settings set compression.level 1
```

---

## Restoring

### Restore reports `conflict` (exit 5)

**Cause:** the destination exists with different content, and Undo never overwrites silently.

**Fix:** replace it (its current content is saved as a version first), or restore elsewhere:

```sh
undo restore FILE --version 42 --overwrite
undo restore FILE --version 42 --to /tmp/
```

Or compare and merge the two: [Recovery › Comparing and resolving conflicts](RECOVERY.md#comparing-and-resolving-conflicts).

### *"stored data failed verification"*

**Cause:** that stored version is damaged. Other versions are unaffected.

**Fix:** verify and repair. Repair works when a tracked file still has the same content.

```sh
undo storage verify
```

More: [Recovery › Repairing damaged storage](RECOVERY.md#repairing-damaged-storage).

### `undo storage verify` exits 8

**Cause:** damaged or missing objects remain after repair (they are listed).

**Fix:** restore those files from your independent backup.

### *"No history for PATH"*

**Cause:** the path was never inside a tracked folder, or it is excluded.

**Fix:** search by any current or former name:

```sh
undo search report
undo roots
undo exclude list
```

### `undo open` printed a path instead of opening the file

**Cause:** no desktop to open it in: a Linux server, SSH, or no `xdg-open`.

**Fix:** copy the file from that path, or restore the version where you can open it:

```sh
undo open 12 -p                                    # just make the copy and print its path
undo restore PATH --version 12 --to ~/old-copies   # a lasting copy
```

### Changes to an opened file were not saved

**Cause:** `undo open` opens a temporary **read-only copy**, deleted after an hour. It is not your tracked file.

**Fix:** to get that version back, restore it (add `--to DIR` to keep the current file):

```sh
undo restore PATH --version ID
```

### Opened copies are not deleted

**Cause:** an app still has the copy open, and Windows locks it.

**Fix:** close the app, then:

```sh
undo open --clean
```

* Copies are also deleted an hour after they were made (while the daemon runs), and all of them when the daemon starts or stops.
* They live in `<data dir>/opened/` ([details](STORAGE.md#opened-copies)).

---

## Snapshots, export and updates

### No automatic snapshots appear

**Cause:** one of:

* `snapshots.schedule` is `off` (the default);
* the daemon is not running;
* nothing changed in the folder since its last automatic snapshot (it is then skipped on purpose);
* the folder is paused.

**Check:**

```sh
undo snapshot schedule            # the schedule in words, and the next run (not "Off")
undo status                       # daemon: running
```

**Fix:** set a schedule ([all options](CLI.md#automatic-snapshots)):

```sh
undo snapshot schedule daily --at 09:00
```

* The daemon checks every 5 minutes: the first one appears within about 5 minutes of turning it on, later ones up to 5 minutes after their time.
* `daily` with `--at` uses the computer's local time; a time missed while it was off is caught up when the daemon next runs.

### Export says *"already exists"* or *"is not a folder"*

| Message | Cause | Fix |
|---|---|---|
| *"already exists"* | a `.zip` with that name is there | choose another name, or replace it: `--overwrite` in the CLI; the app and TUI ask you |
| *"is not a folder"* | `--to` is neither an existing folder nor a path ending in `.zip` | give an existing folder, or a full path ending in `.zip` |
| *"outside Undo's data directory"* | the destination is inside the data directory | exports are never written there; pick another folder |

### The update check says *"last check failed"* or *"not checked yet"*

**Cause:** GitHub could not be reached (offline, proxy, firewall), or GitHub refused the request (60 an hour per address without signing in). Until the first check has run, `undo status` shows nothing about updates.

**Fix:** try again. The last good answer is kept and shown meanwhile.

```sh
undo update-check
```

To turn the check off:

```sh
undo settings set updates.check false
```

---

## Storage and disk space

### *stored* is larger than *original* in `undo status`

**Cause:** removed history (`undo deinit`, retention) only frees space after garbage collection.

**Fix:**

```sh
undo storage gc --dry-run            # what would be freed
undo storage gc
undo status
```

### Disk usage keeps growing

**Cause:** by default every version is kept (`retention.keep_all`).

**Fix:** set a retention policy, then collect ([how retention works](STORAGE.md#retention)):

```sh
undo settings set retention.keep_all false
undo settings set retention.keep_days 30
undo storage gc --retention
```

**Or** cap the total size:

```sh
undo settings set retention.max_storage_bytes 50GB
undo storage gc --retention
```

!!! note "Note"
    Automatic snapshots keep the data they reference. With a schedule on, lower `snapshots.keep` to keep fewer of them.

### *"job checkpoint failed … database table is locked"*

**Cause:** a bug in older builds. It never affected data, because SQLite also checkpoints on its own.

**Fix:** update Undo: [Windows](INSTALLATION.md#updating) · [Linux](INSTALLATION.md#updating-on-linux).

### Database errors after a crash

**Cause:** the daemon or the machine stopped mid-write.

**Fix:** restart the daemon. [Startup recovery](RECOVERY.md#crash-recovery) runs automatically.

```sh
undo restart
undo doctor                          # includes SQLite quick_check
```

---

## Desktop app and API

### The app shows *"Not connected"*

**Fix:** click **Start daemon** in the app, or:

```sh
undo start
undo status
```

**Still not connected:**

* The installed app starts `backend\undo-daemon.exe` itself.
* A development build needs `undo` on `PATH`, or `UNDO_CLI` set to its full path.
* The app and the CLI must use the same data directory (`UNDO_HOME`).

### `127.0.0.1:47821` shows `{"detail":"Not Found"}`

**Cause:** that is the daemon, and it has no page at `/`.

**Fix:** open the interactive API docs instead:

```text
http://127.0.0.1:47821/api/v1/docs
```

Then click **Authorize** and paste the token from the data directory ([how](API.md#authentication)).

### Port 47821 is busy

**Cause:** another program uses the default port. The daemon then picks a free one.

**Check** which port it uses:

```sh
undo status                          # the "api" line
```

**Or** choose a fixed port:

```sh
undo settings set api.port 48000
undo restart
```

---

## Building the installer

How the build works: [Installation › Building the installer](INSTALLATION.md#building-the-installer).

### The compile fails

**Fix:** read the log the error names:

```sh
tail -40 gui/installer/build/uv.log
tail -40 gui/installer/build/pyinstaller.log
tail -40 gui/installer/build/flutter.log
```

### *"EndUpdateResource failed, try excluding the Output folder from your antivirus"*

**Cause:** an antivirus scan briefly locked the new setup file.

**Fix:** compile again (`scripts/update_windows.sh` retries by itself):

```sh
MSYS_NO_PATHCONV=1 "/c/Program Files/Inno Setup 7/ISCC.exe" /DBuildApp=0 gui/installer/Undo.iss
```

### *"Flutter could not build the desktop app"*, and `flutter.log` shows `MSB3073` / *"cannot find …native_assets/windows"*

**Cause:** `gui/undo_desktop/build/` was deleted by hand while Flutter's cache in `.dart_tool/` was kept. `Undo.iss` now recreates the missing folder.

**Fix (if it still happens):**

```sh
cd gui/undo_desktop
flutter clean
flutter pub get
cd ../..
bash scripts/update_windows.sh
```

!!! tip "Tip"
    Next time, clean with `make clean` (it runs `flutter clean`), not by deleting `build/`.

### *"The Flutter directory is not a clone"* while compiling

**Cause:** `flutter.bat` was run by a bare name, which breaks its path detection.

**Fix:** `Undo.iss` finds the full path on `PATH`. If Flutter is not on `PATH`, pass it:

```sh
MSYS_NO_PATHCONV=1 "/c/Program Files/Inno Setup 7/ISCC.exe" /DFlutter=C:\\flutter\\bin\\flutter.bat gui/installer/Undo.iss
```

### A button in the app has a tooltip but no icon

**Cause:** a release build keeps only the icons it finds, and an incremental rebuild reused an older, smaller icon font, so newly added icons were missing.

**Fix:** the installer and `scripts/build.py` now build with `--no-tree-shake-icons`, which ships the whole icon font. Rebuild and reinstall:

```sh
bash scripts/update_windows.sh
```

### `flutter build windows` fails about symlinks

**Cause:** only happens if a Flutter plugin is added. The app uses none.

**Fix:** enable Developer Mode:

```powershell
start ms-settings:developers
```

---

## Logs and resetting

### Reading the logs

```sh
undo logs -n 100                     # last 100 lines, pretty-printed
undo logs -f                         # follow
undo logs --raw | jq .               # raw JSON lines
journalctl --user -u undo -n 50      # Linux: systemd's own log
```

* The log file is `logs/undo.log` in the data directory: JSON lines with `ts`, `level`, `logger` and `msg`.

For more detail:

```sh
undo settings set daemon.log_level DEBUG
undo restart
```

### Starting over

!!! warning "Caution"
    **This deletes all history.** Your tracked files are not touched.

Linux:

```sh
systemctl --user stop undo
rm -rf ~/.local/share/undo
undo setup
```

Windows (PowerShell):

```powershell
undo stop
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\Undo"
undo setup
```

---

<div align="center" markdown>

[← Previous: Storage](STORAGE.md) · [Docs home](README.md) · [Next: Local API →](API.md)

</div>
