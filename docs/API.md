<div align="center" markdown>

# Local API (v1)

**The JSON API the daemon serves for the CLI, the dashboard and the app. Use it from your own scripts on the same machine.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=release&color=3D5A80)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![API](https://img.shields.io/badge/API-v1-6A5ACD)
![Binding](https://img.shields.io/badge/listens%20on-127.0.0.1-555)
![Auth](https://img.shields.io/badge/auth-Bearer%20token-B8860B)
[![OpenAPI](https://img.shields.io/badge/OpenAPI-schema-6BA539?logo=openapiinitiative&logoColor=white)](https://github.com/Madhur-Prakash/Undo/blob/main/API_OPENAPI.json)
![For](https://img.shields.io/badge/for-scripts%20%C2%B7%20developers-2E7D32)

[Docs home](README.md) · [Install](INSTALLATION.md) · [Recover](RECOVERY.md) · [CLI](CLI.md) · [Storage](STORAGE.md) · [Troubleshoot](TROUBLESHOOTING.md) · **API** · [Architecture](ARCHITECTURE.md) · [Develop](DEVELOPMENT.md)

</div>

---

**On this page**

* [Address](#address)
* [Authentication](#authentication)
* [Errors](#errors)
* [Interactive docs](#interactive-docs)
* [Endpoints](#endpoints)
* [Example](#example)

---

## Address

```text
http://127.0.0.1:<port>/api/v1
```

* Default port `47821`. If it is busy, the daemon picks a free one.
* The actual address is in `<data dir>/daemon.json` ([data directory](STORAGE.md#data-directory-layout)).
* **Loopback only.** `api.host` must be a loopback address unless `api.allow_remote` is on ([settings](CLI.md#settings)).

!!! warning "Caution"
    Do not turn on `api.allow_remote` unless you must.
    * The API has **no encryption** (plain HTTP): the token and the full contents of your files cross the network readable by anyone on the way.
    * Whoever has the token can read and restore any file.
    * Use it only over a VPN or an SSH tunnel. The daemon log, `undo settings set`, the TUI and the app warn when it is on.

## Authentication

* Every endpoint except `GET /ping` needs `Authorization: Bearer <token>` (or `X-Undo-Token: <token>`).
* The OpenAPI schema (`/api/v1/openapi.json`) and the interactive docs need the token too: as a header, or as `?token=` (a browser cannot send a header when it opens a page). The docs page loads its schema from `/api/v1/docs/openapi.json` with its session cookie.
* `GET /ping` answers only `{"app": "undo"}`: no version without the token.
* The token is created by `undo setup`, stored in `<data dir>/api_token` with owner-only permissions, compared in constant time, and never expires.

Read the token:

```sh
cat ~/.local/share/undo/api_token                    # Linux
```

```powershell
Get-Content $env:LOCALAPPDATA\Undo\api_token         # Windows (PowerShell)
```

Replace it: delete the file, then:

```sh
undo restart
```

How clients find the daemon and the token: [Architecture › Communication](ARCHITECTURE.md#communication).

## Errors

Every error has the same shape:

```json
{"error": {"code": "...", "message": "...", "details": {}}}
```

| HTTP status | `code` |
|---|---|
| 401 | `unauthorized` |
| 404 | `not_found` |
| 409 | `conflict`, `not_initialized` |
| 422 | `invalid_input`, `path_outside_root`, `unsafe_path` |
| 423 | `locked` |
| 500 | `storage_integrity`, `internal_error` |

* An `internal_error` (an unexpected exception) carries its details only for clients on this computer. Others get a generic message; the details are in the daemon log (`undo logs`).

* All timestamps are ISO-8601 in UTC.
* Long operations (scan, verify, snapshot creation, export) run synchronously: use generous timeouts.

## Interactive docs

1. Open in a browser:

   ```text
   http://127.0.0.1:47821/api/v1/docs?token=<token>
   ```

   Without the token the page answers `401`. Read the token as shown under [Authentication](#authentication).

   The page swaps the token in the URL for a cookie with a random docs-only session id (never the token itself, only sent to `/api/v1/docs`) and reloads as `/api/v1/docs`, so the token does not stay in the address bar or the browser history, and other servers on `127.0.0.1` never receive it. The session ends when the daemon stops.

2. Click **Authorize** and paste the token (without `Bearer`), so *Try it out* sends it too.
3. Use *Try it out*.

!!! warning "Warning"
    Requests really run. Keep `dry_run: true` on restores until you mean it.

* `http://127.0.0.1:47821/` itself returns `{"detail":"Not Found"}`: there is no page at the root.
* **Schemas:** request bodies are in `undo_core/api/schemas`, responses are the models in `undo_core/domain.py`.
* The full OpenAPI document is [API_OPENAPI.json](https://github.com/Madhur-Prakash/Undo/blob/main/API_OPENAPI.json). Regenerate it with:

```sh
make docs
```

## Endpoints

Paths are relative to `/api/v1`.

#### Status and daemon

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /ping` | (no auth) | `{app}`; the version is in `GET /health` |
| `GET /health` | | `HealthInfo` (pid, uptime, watchers, queue, captures, jobs, recovery, errors) |
| `GET /status` | | `StatusInfo`; its `update` field is the daemon's last update check (`null` when `updates.check` is off), and `last_downtime` the last time the daemon was down (`started_at`, `ended_at`, `seconds`, `reason`; `null` if never). Reading it never goes online |
| `GET /updates?force=bool` | | `UpdateInfo` (`current`, `latest`, `update_available`, `url`, `checked_at`, `error`): the newest release on GitHub. Reuses a check from the last 6 hours unless `force=true` |
| `GET /doctor` | | `DoctorCheck[]` |
| `POST /daemon/shutdown` | | `{status}` |

#### Roots and scanning

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /roots` | | `RootInfo[]` |
| `POST /roots` | `{path, scan}` | `AddRootResult` (201) |
| `GET /roots/{id}` · `PATCH /roots/{id}` | `{enabled}` | `RootInfo` |
| `DELETE /roots/{id}?purge=bool` | | `RootInfo` |
| `POST /scan` | `{target?, deep}` | `ReconcileReport[]` |

#### Files

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /files` | `root_id, query, include_deleted, deleted_only, prefix, limit, offset` | `FilePage` |
| `GET /files/{id}` · `GET /files/resolve?path=` | | `FileInfo` |
| `GET /files/deleted` | `root_id, path, limit` | `FileInfo[]` |
| `GET /files/skipped` | `root_id, limit` | `SkipInfo[]` |
| `GET /files/search?query=` | `limit` | `SearchHit[]` |

#### History and versions

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /history/files/{file_id}` · `GET /history/path?path=` | `limit` | `FileHistory` |
| `GET /history/log` | `limit, root_id, since` | `VersionInfo[]` |
| `GET /versions/{id}` | | `VersionDetail` |
| `GET /versions/{id}/preview` | `max_bytes` | `VersionContent` |
| `GET /versions/{id}/content` | | raw bytes (streamed) |
| `POST /versions/{id}/open` | | `OpenedVersion` (`path`, `size`, `expires_at`): a temporary read-only copy under `<data dir>/opened/`; the client opens it |
| `POST /versions/{id}/export` | `{destination, overwrite}` | `ExportResult` (`path`, `file_count`, `total_size`, `zip_size`): the version written into a `.zip`. `destination` is an existing folder (named `FILE.vID.zip`) or an absolute path ending in `.zip`; an existing `.zip` gives 409 unless `overwrite` |
| `DELETE /opened?expired_only=bool` | | `OpenedCleanup` (`removed`, `in_use`): delete temporary copies |
| `GET /versions/diff?a=&b=` | | `VersionDiff` (side-by-side `hunks`, unified `diff`) |
| `GET /versions/{id}/diff-file?path=` | path optional (default: the file's location) | `FileDiff`: the file on disk vs the version |
| `POST /history/forget` | `{path, before?, dry_run}` | `ForgetResult` |
| `POST /versions/delete` | `{version_ids, dry_run}` | `ForgetResult` |

#### Merging

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /versions/{id}/merge-source?path=` | | `MergeSource`: both sides as lines, hunks, `current_hash`, line ending, saved draft |
| `POST /merge/write` | `{path, text, version_id, expected_hash}` | `MergeWriteResult` (refused if the file changed since `expected_hash`) |
| `GET /merge/drafts` · `PUT /merge/draft` · `DELETE /merge/draft?path=` | `{path, version_id, text, choices, edited}` | saved merge progress |
| `PUT /merge/resolution` | `{path, version_id, text, choices, edited, expected_hash}` | `MergeDraft` with `resolved: true`; the next restore of that version writes it |

How merging works for users: [Recovery › Comparing and resolving conflicts](RECOVERY.md#comparing-and-resolving-conflicts).

#### Restore

| Method & path | Body / query | Returns |
|---|---|---|
| `POST /restore` | `{path, version_id?, at?, before_version_id?, destination?, overwrite, dry_run}` | `RestoreResult` |
| `POST /restore/version` | `{version_id, destination?, overwrite, dry_run}` | `RestoreResult` |
| `POST /restore/recover` | `{path, destination?, overwrite, dry_run}` | `RestoreResult` |

What a restore guarantees: [Recovery › Restore guarantees](RECOVERY.md#restore-guarantees).

#### Snapshots

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /snapshots?root=` · `POST /snapshots` | `{name, root?, description?, scan}` | `SnapshotInfo[]` / `SnapshotInfo`; `automatic` is true for snapshots taken on `snapshots.schedule` |
| `GET /snapshots/schedule` | | `SnapshotSchedule` (`schedule`, `every`, `at`, `weekday`, `keep`, `summary`, `next_run`, `last_run`, `automatic_count`, `folder_count`, `daemon_running`): automatic snapshots in words, and when the next is due. Change it with `PATCH /settings` (`{"snapshots": {...}}`) |
| `GET /snapshots/{ref}` | id or name | `SnapshotDetail` |
| `GET /snapshots/{a}/diff/{b}` | | `SnapshotDiff` |
| `POST /snapshots/{ref}/restore` | `{destination?, prefix, overwrite, dry_run}` | `RestoreResult` |
| `POST /snapshots/{ref}/export` | `{destination, overwrite}` | `ExportResult`: every file of the snapshot in a `.zip` (named after the snapshot when `destination` is a folder), each checked against its hash |
| `PATCH /snapshots/{ref}` | `{name?, description?}` | `SnapshotInfo` (rename; names unique per folder) |
| `DELETE /snapshots/{ref}` | | `SnapshotInfo` |

#### Storage

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /storage/stats` | | `StorageStats` |
| `POST /storage/verify` | `{full, repair}` | `VerifyReport` |
| `POST /storage/gc` | `{dry_run}` | `GCReport` |
| `POST /storage/retention` | `{dry_run}` | `RetentionReport` |

#### Settings and exclusions

| Method & path | Body / query | Returns |
|---|---|---|
| `GET /settings` | | settings object (+ `_info`) |
| `PUT /settings` | `{key, value}` | settings |
| `PATCH /settings` | partial settings object | settings |
| `GET /exclusions?root=` | | `ExclusionInfo[]` |
| `POST /exclusions` · `POST /exclusions/remove` | `{pattern, root?}` | `ExclusionInfo` |

Every setting and its meaning: [CLI › Settings](CLI.md#settings).

## Example

```sh
TOKEN=$(cat ~/.local/share/undo/api_token)
PORT=$(python -c "import json;print(json.load(open('$HOME/.local/share/undo/daemon.json'))['port'])")
curl -s -H "Authorization: Bearer $TOKEN" http://127.0.0.1:$PORT/api/v1/status
curl -s -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
     -d '{"path":"/home/me/notes.txt","at":"2h","dry_run":true}' http://127.0.0.1:$PORT/api/v1/restore
```

---

<div align="center" markdown>

[← Previous: Troubleshooting](TROUBLESHOOTING.md) · [Docs home](README.md) · [Next: Architecture →](ARCHITECTURE.md)

</div>
