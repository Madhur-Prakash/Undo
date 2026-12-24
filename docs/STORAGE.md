<div align="center" markdown>

# Storage

**What is inside the data directory, and how file contents are stored, deduplicated, kept and verified.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![BLAKE3-256](https://img.shields.io/badge/hash-BLAKE3--256-8B4513)
![Zstandard](https://img.shields.io/badge/compression-Zstandard-8B4513)
![Database](https://img.shields.io/badge/metadata-SQLite%20WAL-003B57?logo=sqlite&logoColor=white)
![For](https://img.shields.io/badge/for-users%20%C2%B7%20the%20curious-2E7D32)

[Docs home](README.md) · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · [CLI](CLI.md) · **Storage** · [Troubleshoot](TROUBLESHOOTING.md) · [API](API.md) · [Architecture](ARCHITECTURE.md) · [Develop](DEVELOPMENT.md)

</div>

---

**On this page**

* **Using it**
  * [Data directory layout](#data-directory-layout)
  * [Moving the data directory](#moving-the-data-directory)
  * [Photos, videos and other large files](#photos-videos-and-other-large-files)
  * [Opened copies](#opened-copies)
* **Keeping it tidy**
  * [Retention](#retention)
  * [Removing history on purpose](#removing-history-on-purpose)
  * [Garbage collection](#garbage-collection)
  * [Verification](#verification)
* **How it works**
  * [Hashing](#hashing)
  * [Capture and publishing](#capture-and-publishing)
  * [Compression](#compression)
  * [Deduplication](#deduplication)
  * [Metadata (SQLite)](#metadata-sqlite)

---

## Data directory layout

| OS | Default location |
|---|---|
| Windows | `%LOCALAPPDATA%\Undo` |
| Linux | `$XDG_DATA_HOME/undo`, or `~/.local/share/undo` |

Override with `UNDO_HOME` or `--data-dir`.

```text
undo-data/
├── config.json          settings (validated, atomically written)
├── undo.db (+ -wal)     SQLite metadata, WAL mode
├── api_token            local API token (owner-only permissions)
├── undo.lock            OS-level daemon/writer lock   (undo.owner: informational pid)
├── daemon.json          discovery info written by the running daemon
├── daemon.heartbeat     written every minute by the daemon (when it last ran, and whether it stopped cleanly)
├── daemon.downtime.json the last time the daemon was down, shown by `undo status`
├── daemon.stopped       present while you have stopped the daemon on purpose (the tray leaves it stopped)
├── guard.lock           held by the tray icon / guardian (one per data directory)
├── .secured             the folder's permissions were restricted (so it is done only once)
├── blobs/0a/0a92…zst    whole-file objects, sharded by the first two hex chars
├── chunks/1b/1b73…zst   chunk objects (only when chunking is enabled)
├── staging/             in-progress writes (cleaned at startup)
├── trash/               objects being removed by an in-flight garbage collection
├── quarantine/          corrupt objects replaced during repair
├── merge-drafts/        saved merges: progress and resolutions (deleted once the file is restored)
├── opened/              temporary read-only copies made by `undo open` (deleted after an hour)
├── logs/undo.log        JSON-lines log, rotated (10 MiB × 5)
└── logs/guardian.log    tray icon / guardian log: restarts, wake-ups (1 MB × 3)
```

* The data directory is private to your account: `chmod 700` on Linux; on Windows an `icacls` rule for your account (by its SID, which works for Microsoft and Azure AD accounts too) and SYSTEM only. It is applied by `undo setup`, also for a folder outside your profile such as `D:\Undo`. A data directory set up by an older version is restricted once, in the background, at the daemon's next start. Stored files are compressed, **not encrypted**.
* The data directory is always excluded from monitoring, even inside a tracked folder.
* Tracking the data directory, or a folder inside it, is refused. Installed builds also refuse Undo's program folder.

!!! note "Note"
    Removing history (`undo deinit`, retention) only deletes database rows. The space is freed by [garbage collection](#garbage-collection), so *stored* in `undo status` can stay high until the daemon's daily `gc` job runs, or until you run:

    ```sh
    undo storage gc
    ```

## Moving the data directory

Undo finds its data directory through the `UNDO_HOME` environment variable (or `--data-dir`). To keep it somewhere else, for example on a bigger drive:

!!! note "Important"
    * Move it only while the daemon is stopped: the database is open while it runs.
    * Pick a folder that is **not** inside a tracked folder.
    * Re-run `undo service install` afterwards: autostart stores the folder path when it is installed, so it would keep starting the daemon with the old one.

### Windows

1. Close the app, then stop the daemon:

   ```sh
   undo stop
   ```

2. Move the folder:

   ```powershell
   Move-Item "$env:LOCALAPPDATA\Undo" "D:\UndoData"
   ```

3. Set `UNDO_HOME` for your user:

   ```powershell
   [Environment]::SetEnvironmentVariable("UNDO_HOME", "D:\UndoData", "User")
   ```

   Or by hand: *Start* › type *environment variables* › *Edit environment variables for your account* › **New…**, name `UNDO_HOME`, value `D:\UndoData`.

4. Open a **new** terminal (old ones do not see the variable), then:

   ```sh
   undo service install      # autostart now uses the new folder
   undo status
   ```

5. Reopen the app. If it still shows the old folder, sign out and back in.

### Linux

1. Stop the daemon and move the folder:

   ```sh
   undo stop
   mv ~/.local/share/undo /data/undo
   ```

2. Set `UNDO_HOME` for your user:

   ```sh
   echo 'export UNDO_HOME=/data/undo' >> ~/.bashrc
   source ~/.bashrc
   ```

3. Rewrite the systemd unit with the new path, and restart:

   ```sh
   undo service install
   systemctl --user restart undo
   undo status
   ```

   With the [system service](INSTALLATION.md#option-a-system-service) instead:

   ```sh
   sudo sh ~/undo/services/linux/install_service.sh --system --user "$USER" --data-dir /data/undo
   ```

### Check it worked

```sh
undo config --path        # a path inside the new folder
```

* The app's **Settings** page shows the new folder.
* To use another folder for a single command, without moving anything:

```sh
undo --data-dir D:\UndoData status
```

## Photos, videos and other large files

| | What it means |
|---|---|
| **Tracked like any file** | every change is a new version you can restore |
| **Not compressed** | images, audio, video and archives are already compressed, so they are stored as they are ([Compression](#compression)) |
| **Every edit is a full copy** | re-saving a 2 GB video three times stores about 6 GB; limit it with [retention](#retention), or exclude the folder |
| **Duplicates are free** | the same file in ten folders is stored once |
| **Half-written files** | an export or copy still running is captured once its size and modification time stop changing |
| **Size limit** | files over 4 GiB are skipped (`too_large` in `undo skipped`) |

Raise the size limit:

```sh
undo settings set capture.max_file_size 20GB
```

**No preview inside Undo:** content preview and compare are for text. To watch or view an old version, open it in its app ([Opened copies](#opened-copies)); the original is not touched:

```sh
undo history "C:\Videos\intro.mp4"
undo open 12
```

* App: the open icon on a version (or *Open* in its details).
* TUI: `o`.

**Skip media you don't need versioned:**

```sh
undo exclude add "Raw Footage/"
undo exclude add "*.mov"
```

## Opened copies

`undo open VERSION` (TUI `o`, app *Open*) writes a temporary copy of a version and opens it in the system's default app.

* **Where:** `<data dir>/opened/v<version>-<time>-<random>/<file name>`. The file keeps its name, so the right app opens it.
* **Read-only:** it is a copy. Edits do not reach the tracked file; to get a version back, [restore it](RECOVERY.md#what-can-be-restored).
* **Verified:** the content is checked against its hash while it is written.
* **Nothing is recorded:** opening adds no version and changes no history.

**They are deleted completely**, folder and file:

| When | What is deleted |
|---|---|
| An hour after a copy was made | that copy (daemon check every 30 s, and before each new copy) |
| The daemon starts or stops | all copies |
| `undo open --clean`, app *Storage › Delete opened copies*, TUI *Storage › Clear opened* | all copies, now |

* A copy still open in an app that locks it (common on Windows) is skipped and deleted on a later pass; `--clean` reports how many are still in use.
* Without the daemon (local mode), expired copies are deleted the next time you open one, or with `undo open --clean`.

!!! warning "Warning"
    Copies take disk space until deleted: opening a 4 GB video writes 4 GB.

## Retention

Configured in `retention.*` ([settings](CLI.md#settings)). Applied by the daemon every `retention.interval_seconds`, or now with:

```sh
undo storage retention --dry-run     # preview
undo storage gc --retention          # apply retention, then collect
```

**Always kept:**

* the latest version of every file;
* the latest content of deleted files;
* every version referenced by a snapshot.

**Snapshots and retention:**

* Retention never deletes snapshots.
* Automatic snapshots ([CLI › Automatic snapshots](CLI.md#automatic-snapshots)) are pruned separately: each folder keeps its newest `snapshots.keep` (default 7), and the daemon deletes older ones after taking a new one.
* Snapshots you create yourself are never deleted automatically.
* Data that only a deleted snapshot used becomes free for garbage collection.

**Everything else:**

* With `keep_all = true` (the default), nothing else is removed unless `max_storage_bytes` is exceeded.
* With `keep_all = false`, a version survives if any of `keep_last`, `keep_days`, `daily_days` or `weekly_weeks` keeps it.
* The quota (`max_storage_bytes`) then removes the oldest remaining unprotected versions.
* Removing a version re-links `parent_version_id` to the nearest kept ancestor.
* Retention never deletes stored data directly; [garbage collection](#garbage-collection) does.

## Removing history on purpose

Besides retention, history can be removed by hand. Your files are never touched, and snapshot versions are always kept.

| What | CLI | App | TUI |
|---|---|---|---|
| A file's whole history | `undo forget FILE` | file history › **Delete history** › *All history* | file history › `f`, leave the date empty |
| A file's older versions | `undo forget FILE --before 30d` | file history › **Delete history** › *Only versions older than* | file history › `f`, enter `30d` |
| A folder's (or subfolder's) history | `undo forget FOLDER [--before 30d]` | *Overview* › folder › **Delete history** (bin icon) › *Choose subfolder* | *Roots* › `f`, edit the folder path |
| Single versions | `undo delete-versions ID...` | file history › bin icon on the version | file history › `x` |
| A whole tracked folder, and stop tracking it | `undo deinit FOLDER` | *Overview* › folder › remove icon | *Roots* › `X` |
| Old versions by the retention policy, now | `undo storage gc --retention` | *Storage* › **Apply retention now** | *Storage* › **Apply retention** |

* `--before` always keeps each file's latest version, so every file stays restorable.
* Removing a file's whole history removes its record. If the file still exists, the next scan captures it again as a new file.
* A file's latest version cannot be deleted on its own; use *All history* for that.
* Every removal is previewed first (`--dry-run`, **Preview**).
* The disk space is freed by [garbage collection](#garbage-collection): `undo storage gc`, or **Run garbage collection** on the *Storage* page.

## Garbage collection

```sh
undo storage gc --dry-run            # exactly what would be reclaimed
undo storage gc
```

**What it deletes:** blobs and chunks that are

* not referenced by any version or snapshot entry;
* not pinned (by an active restore in any process, or in-process);
* older than `daemon.gc_grace_seconds` (default 1 h).

**How it stays safe:**

* Inside one `BEGIN IMMEDIATE` transaction it re-computes the unreferenced set, deletes the rows (foreign keys refuse anything still referenced) and moves the object files into `trash/`.
* After the commit the trash is emptied; on rollback the files are moved back.
* Captures check that their object exists inside their own write transaction, so GC and capture can never interleave into a dangling reference.
* Orphan files (objects with no row, for example after a crash) and stale staging files are removed under the same rules.

## Verification

```sh
undo storage verify                  # full: decompress and re-hash everything
undo storage verify --quick          # existence only
```

It:

* decompresses and re-hashes every blob and chunk (`--quick` only checks that they exist);
* marks missing or corrupt objects in the database;
* runs `PRAGMA quick_check` and `foreign_key_check`;
* lists orphan files;
* repairs damaged blobs from live files whose current content still has the same hash.

What to do when it finds damage: [Recovery › Repairing damaged storage](RECOVERY.md#repairing-damaged-storage).

## Hashing

* Algorithm: **BLAKE3-256**, hex encoded (64 characters).
* The hash identifies the **original, uncompressed content**, so the address does not depend on compression settings.
* Files are streamed in 1 MiB blocks; nothing is loaded whole into memory.

## Capture and publishing

1. **Pass 1:** stream the file through BLAKE3; confirm size and mtime did not change.
2. **Dedup check:** if a healthy blob with that hash exists, reuse it; no data is written.
3. **Pass 2:** stream the file again into `staging/obj-*.part`, compressing and hashing at the same time. A different hash, size or mtime means the file changed during capture, so it is retried.
4. If zstd output is not smaller than the input, the object is rewritten raw.
5. `fsync` the staged file, then **decompress and re-hash it** (successful decompression alone is never taken as proof of integrity).
6. Publish atomically without overwriting: `os.link` + `unlink` on POSIX, `os.rename` (which fails if the target exists) on Windows; then fsync the directory (POSIX).
   * An object that already exists at that address and verifies: the new copy is discarded.
   * One that is corrupt: moved to `quarantine/` and replaced (repair).
7. Record the blob row in SQLite, checking inside the write transaction that the object file is present (see [garbage collection](#garbage-collection)), then the version row in a separate short transaction.

## Compression

| Setting | Default | Meaning |
|---|---|---|
| `compression.enabled` | `true` | Zstandard on/off |
| `compression.level` | `3` | 1 = fastest … 22 = smallest; 3 is a good default, 19+ for archival |
| `compression.min_size` | `64` | smaller files are stored raw |
| `compression.skip_extensions` | jpg, png, zip, mp4, docx, … | already-compressed formats stored raw |

* Each blob records `compression_algorithm` (`zstd`, `none` or `chunked`), the level used, the original size and the stored size.
* Frames are written with zstd content checksums.
* **Data that does not shrink** is stored raw even if its type is not in the list.
* **Where to change it:** app *Settings › Compression*; TUI *Settings* (`7`), select the key, `Enter`. Both show the current list, so you can add to it.

!!! warning "Warning"
    **Setting `skip_extensions` replaces the whole list.** To add a type, set the full list again:

    ```sh
    undo settings show compression
    undo settings set compression.skip_extensions '[".mp4", ".mov", ".zip", ".jpg", ".png", ".braw"]'
    ```

## Deduplication

**Whole-file** (always on):

* Identical content anywhere in any tracked root, in any version, is stored once.
* Renames and moves reuse the existing blob; no data is copied.

**Chunk-level** (`chunking.enabled`, off by default):

* Files of at least `chunking.min_file_size` (16 MiB) are split into fixed `chunking.chunk_size` (4 MiB) chunks.
* Each chunk is hashed, compressed and stored once in `chunks/`.
* The blob then has `storage_kind = chunked` and an ordered manifest in `blob_chunks`.
* On read, every chunk is verified against its own hash, and the reassembled stream against the whole-file hash.
* Fixed-size chunking helps with in-place edits (VM images, large binaries), not with insertions that shift data.
* It changes only how Undo stores its copies; your files on disk are never split.

| Helps | Rarely helps |
|---|---|
| VM disks (`.vhdx`, `.vmdk`, `.qcow2`) | re-exported video and photos (most bytes change) |
| databases (`.sqlite`, `.mdf`) | archives and Office files (`.zip`, `.docx`) |
| big files edited in place | text with insertions near the start |

Turn it on in the app (*Settings › Chunk deduplication*), or:

```sh
undo settings set chunking.enabled true
```

* **Cost:** more database rows; slightly slower capture and restore of big files.
* The public API is identical for both kinds: callers only see blob hashes.

## Metadata (SQLite)

| Table | Purpose |
|---|---|
| `roots` | tracked folders (`absolute_path`, `platform`, `enabled`, `last_scan_at`, `configuration`) |
| `files` | one row per tracked file: path, identity, deleted flag, latest version |
| `path_history` | every path a file has had (search by former names) |
| `versions` | every version: operation, content hash, size, time, previous version |
| `blobs` | `hash`, sizes, compression, `storage_kind`, `storage_path`, `status` (ok/missing/corrupt), `verified_at` |
| `chunks`, `blob_chunks` | chunk objects and per-blob manifests |
| `snapshots`, `snapshot_entries` | named snapshots (`automatic` marks those taken on `snapshots.schedule`) and the version of every file they captured |
| `exclusions` | user patterns (global or per root) |
| `skip_records` | why a path was not captured (excluded, too_large, permission_denied, …) |
| `blob_pins` | cross-process protection of blobs used by an in-flight restore |
| `meta_kv` | last GC / verify / retention times; the last update check (`update_check`) |
| `schema_migrations` | applied migrations |

* Foreign keys are enforced.
* `versions.blob_hash` and `snapshot_entries.blob_hash/version_id` use `ON DELETE RESTRICT`, so the database itself refuses to drop data that is still referenced.
* A partial unique index guarantees one *live* file per path and root.
* How the database is used concurrently: [Architecture › Concurrency model](ARCHITECTURE.md#concurrency-model).

---

<div align="center" markdown>

[← Previous: CLI reference](CLI.md) · [Docs home](README.md) · [Next: Troubleshooting →](TROUBLESHOOTING.md)

</div>
