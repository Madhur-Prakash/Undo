<div align="center" markdown>

# Recovery

**Getting files back, and exactly what Undo promises when it writes them.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Interfaces](https://img.shields.io/badge/works%20in-app%20%C2%B7%20TUI%20%C2%B7%20CLI-6A5ACD)
![Safety](https://img.shields.io/badge/restores-verified%20%C2%B7%20never%20silent-2E7D32)
![For](https://img.shields.io/badge/for-users-2E7D32)

[Docs home](README.md) · [Install](INSTALLATION.md) · **Recover** · [CLI](CLI.md) · [Storage](STORAGE.md) · [Troubleshoot](TROUBLESHOOTING.md) · [API](API.md) · [Architecture](ARCHITECTURE.md) · [Develop](DEVELOPMENT.md)

</div>

---

* Command details: [CLI › Restoration](CLI.md#restoration).
* The dashboard way: [CLI › Terminal UI](CLI.md#terminal-ui).
* Something went wrong: [Troubleshooting › Restoring](TROUBLESHOOTING.md#restoring).

**On this page**

* [A typical restore](#a-typical-restore)
* [Comparing and resolving conflicts](#comparing-and-resolving-conflicts)
* [Rolling back a whole folder](#rolling-back-a-whole-folder)
* [What can be restored](#what-can-be-restored)
* [Renames and moves](#renames-and-moves)
* [Restore guarantees](#restore-guarantees)
* [Crash recovery](#crash-recovery)
* [Repairing damaged storage](#repairing-damaged-storage)
* [Ransomware](#ransomware)

---

## A typical restore

```sh
undo history ~/project/config.yml                 # find the version (first column is its id)
undo cat 42                                       # look at it
undo diff 41 42                                   # what changed
undo restore ~/project/config.yml --version 42 --dry-run
undo restore ~/project/config.yml --version 42 --overwrite
```

!!! tip "Tip"
    Just want to look at an old video, photo or PDF without restoring it? Open a temporary read-only copy: `undo open ID` ([details](STORAGE.md#opened-copies)).

## Comparing and resolving conflicts

* A restore never replaces a file that changed: it reports a **conflict**.
* Before deciding, you can see exactly what differs, and merge the two like a merge conflict.

**Filter the preview:**

* App: chips above the list show each outcome with its count (*Conflicts*, *Errors*, *Overwrite*, *Create*, *Identical*).
* TUI: `t` cycles the filter.
* Conflicts and errors are listed first.

**Compare** an item with the file on disk, side by side. Left is the file now, right is what the restore would write.

| App | TUI | CLI |
|---|---|---|
| the compare icon on the item, or on a version in a file's history | `c` on the item in the restore preview | `undo diff-file VERSION [PATH]` |

**Resolve** opens the merge editor, in all three interfaces:

| App | TUI | CLI |
|---|---|---|
| *Resolve* on a conflict, error or overwrite in the restore preview, or *Edit and merge* in any comparison | `m` in the restore preview, or on a version in a file's history | `undo merge VERSION [PATH]`: asks for each difference, then what to do with the result |

**In the editor:**

1. Each difference shows the disk on the left and the version on the right. Choose **Keep disk**, **Use version** or **Both**, or *Keep disk for all* / *Use version for all*.
2. The **Result** below updates from your choices. You can also edit it by hand.
3. **Save resolution** keeps the result with Undo.
4. **Restore** applies it: the next restore of that version writes your resolution instead of the stored version.
5. **Save progress** keeps an unfinished merge. Closing with unsaved changes asks: *Save progress*, *Discard* or *Keep editing*. Opening the same file's merge again offers to **Resume**.

!!! note "Important"
    **Save resolution does not change the file.** Only a restore of that version writes it.

**Resolving several files, then restoring once:**

1. In the restore preview, **Resolve** each conflicting file and **Save resolution**.
2. The preview refreshes; resolved files are marked **RESOLVED**.
3. Click **Restore**. Every resolved file gets its resolution; the rest restore as usual.

The same from the command line:

```sh
undo merge 42                          # resolve, then [w] save resolution
undo restore ./notes.txt --version 42  # applies it
```

**How a resolution is applied:**

* Works for a single file, a folder rollback and a snapshot restore.
* Written even without *Overwrite*: you already decided.
* The file's current content is saved as a version first, so it can be undone.
* The file's line endings are kept.
* If the file changed after you resolved it, the restore marks it a **conflict**: resolve it again.
* Restoring a different version of that file ignores the resolution.

**Saved merges:**

* Listed in the app (*Overview › Saved merges*, with *Restore* for resolved files), the TUI (`u`) and by `undo merge-drafts`.
* Stored in the data directory (`merge-drafts/`), and deleted once the file is restored.

!!! note "Note"
    * Identical files have nothing to resolve; their comparison just says so.
    * Binary files and files over 2 MiB cannot be merged. Restore them to another folder instead.

## Rolling back a whole folder

Puts every file in a folder back the way it was at a point in time. No snapshot is needed: every saved version is already in the history.

* Files created later are left alone, and **nothing is deleted**.
* Files that changed since then are only replaced with *overwrite*; their current content is saved as a version first, so the rollback itself can be undone.

**In the app:** *Overview › Tracked folders* › the **Roll back** button on a folder. Then:

1. keep the whole folder or choose a subfolder;
2. pick a time (15 minutes ago … 1 week ago, or an exact date and time);
3. **Preview** shows every file that would be restored, overwritten or skipped;
4. optionally restore into another folder, tick *Overwrite*, then **Restore**.

**On the command line:**

```sh
undo restore ~/project --at 2h --dry-run          # preview
undo restore ~/project --at 2h --overwrite        # roll back
undo restore ~/project --at 2026-11-24T14:00 --to ~/project-as-of-2pm   # into another folder
```

## What can be restored

| Situation | Command |
|---|---|
| Latest stored version of a file | `undo restore PATH` |
| A specific version | `undo restore PATH --version ID` (ids from `undo versions PATH`) |
| State at a time | `undo restore PATH --at 2024-05-01T13:00`, or `--at 2h` / `3d` |
| The version before a change | `undo restore PATH --before ID` |
| A deleted file | `undo recover PATH` (list them with `undo recover`) |
| All deleted files below a folder | `undo recover FOLDER` |
| A folder at a point in time | `undo restore FOLDER --at TIME` |
| A snapshot | `undo snapshot restore NAME [--path SUBDIR]` |
| A snapshot or version as a `.zip` | `undo snapshot export NAME --to DIR`, `undo export ID --to DIR` ([details](CLI.md#snapshots)) |
| Anything, somewhere else | add `--to DIR` |
| Preview only | add `--dry-run` |
| Just look at an old version (video, photo, PDF, …) | `undo open ID`: a temporary read-only copy in its app ([details](STORAGE.md#opened-copies)) |

* `PATH` may be a file's current path or any former path: renames and moves are tracked.
* Times without an offset are local time; relative times count back from now.

## Renames and moves

A renamed or moved file keeps its whole history. Undo records a **RENAME** (same folder) or **MOVE** (another folder) version that points at the content already stored, so no data is copied.

* **Moving a folder** moves the history of every file inside it.
* **Find it by any name:** `undo search OLD-NAME` matches former paths; `undo history` lists them.
* **Restore from either path:** the old one or the new one.

**How Undo notices:**

* **Daemon running:** the operating system reports the move and Undo records it at once.
* **Missed** (daemon stopped, events dropped): the next scan pairs each vanished file with a new one:
  1. by file ID (NTFS file index on Windows, inode on Linux), if the name or size also matches;
  2. else by identical content and size, if exactly one file matches;
  3. no match: a deletion of the old path and a new file. Both histories stay recoverable.

**Edge cases:**

| You do | Undo records |
|---|---|
| Rename and edit at once | the rename, then the edit as a new version |
| Move onto an existing file name | the file that was there as deleted ("replaced by move"); its history is kept |
| Move out of the tracked folder, or into an excluded one | a deletion; the last version stays recoverable |

## Restore guarantees

| # | Guarantee | What it means |
|---|---|---|
| 1 | **No silent overwrite** | A destination that exists with different content is a *conflict* and is left untouched (exit code 5). `--overwrite` is required to replace it, and the CLI shows the plan and asks first unless `--yes`. |
| 2 | **Overwritten content is preserved** | Before replacing a file inside a tracked folder, Undo captures its current content as a new version. If that capture fails for a reason other than "excluded" or "too large", the overwrite is refused. |
| 3 | **Verified data only** | Content is rebuilt into a temporary file (`.undo-restore-*.tmp`) in the destination folder while being hashed. A mismatch with the BLAKE3 address aborts that item; the destination is not touched and the temp file is removed. |
| 4 | **Atomic placement** | After `fsync`, the temp file is moved into place with an atomic rename (`os.replace` for overwrite; no-clobber link or rename for new files, so a file that appears meanwhile is not overwritten). |
| 5 | **Identical files are skipped** | Reported as `identical`. |
| 6 | **Folder restores touch only files that existed then** | Files created later are left alone; nothing is deleted. |
| 7 | **Metadata is reported honestly** | Restored: modification time, permission bits (POSIX) or the read-only flag (Windows), ownership only when running as root on Linux. Not captured, so never claimed: ACLs, extended attributes, alternate data streams. |
| 8 | **Data in use is pinned** | Blobs used by a restore are pinned, so a concurrent garbage collection cannot remove them. |

## Crash recovery

At every daemon start (`startup_recovery`), while holding the exclusive lock:

* incomplete staging files are deleted (with retries for handles a killed process left open);
* objects in `trash/` from an interrupted garbage collection are moved back if their row still exists, otherwise deleted;
* object files that were published but never recorded (a crash between publish and commit) are removed: nothing references them;
* every referenced whole-file object is checked for existence; missing ones are marked `missing` and reported;
* `PRAGMA quick_check` and `foreign_key_check` run, and `latest_version_id` pointers are repaired;
* then every enabled root is reconciled, which captures changes made while the daemon was down.

See the result in the app's daemon card, or:

```sh
undo status --json            # the daemon.recovery field
```

**Writes are crash-safe by construction:**

* Data is written to staging, fsynced, verified and atomically published **before** the metadata transaction commits.
* So a crash at any point leaves either the previous consistent state or the new one.
* SQLite in WAL mode with `synchronous=NORMAL` can lose the last committed transaction on power loss, but never corrupts. The next reconciliation re-captures such a change from the live file.

## Repairing damaged storage

```sh
undo storage verify            # full check; repairs from live files when possible
undo storage verify --quick    # existence only
```

* A missing or corrupt object is repaired automatically if a tracked file still has exactly that content.
* Otherwise the affected versions are reported as unrecoverable.
* Restoring them fails with a verification error and never writes bad data.

More: [Storage › Verification](STORAGE.md#verification) · [Troubleshooting › Restoring](TROUBLESHOOTING.md#restoring).

## Ransomware

!!! warning "Caution"
    Local version history is **not** a reliable defence against ransomware.

* Malware running as your user can read and delete `~/.local/share/undo` or `%LOCALAPPDATA%\Undo` just like any of your files.
* Malware that only encrypts documents is *captured* by Undo as new versions; the previous versions stay restorable as long as the data directory survives.
* Retention could eventually remove the good versions; snapshots are always protected.

**To improve your chances:**

1. **Keep independent, offline or append-only backups:** an external disk you disconnect, a NAS with snapshots, cloud backup with versioning and object lock. This is the real protection.
2. **Run the daemon under a separate account** that owns the data directory, with read access to the tracked folders. Then your normal account cannot delete history.
   * Linux:

     ```sh
     sudo sh services/linux/install_service.sh --system --user undo-svc
     ```

   * Windows: install the [machine-wide service](INSTALLATION.md#machine-wide-windows-service-optional-advanced) with `--user`.
3. **Copy the data directory to protected storage** now and then (with the daemon stopped, or after `undo snapshot create`). It is self-contained: `undo.db` plus `blobs/`.
4. **Take a named snapshot before risky operations**; snapshots are exempt from retention. Turn on automatic snapshots so there is always a recent one:

   ```sh
   undo snapshot schedule daily --at 09:00     # or every few hours: custom --every 6h
   ```

5. **Export important snapshots as a `.zip`** to a disk you then disconnect: a plain archive that needs no Undo to open.

   ```sh
   undo snapshot export NAME --to /media/backup
   ```

---

<div align="center" markdown>

[← Previous: Installation](INSTALLATION.md) · [Docs home](README.md) · [Next: CLI reference →](CLI.md)

</div>
