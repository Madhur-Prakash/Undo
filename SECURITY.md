<div align="center" markdown>

# Security policy

**Undo stores copies of your files and can write files back on restore, so security problems matter. Thank you for reporting them responsibly.**

[![Latest release](https://img.shields.io/github/v/release/Madhur-Prakash/Undo?label=supported&color=2E7D32)](https://github.com/Madhur-Prakash/Undo/releases/latest)
![Reports](https://img.shields.io/badge/reports-private%20via%20GitHub-B22222)
![Reply](https://img.shields.io/badge/first%20reply-within%207%20days-6A5ACD)
![API](https://img.shields.io/badge/API-loopback%20%2B%20token-555)

[Contributing](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md) · [Architecture › Communication](docs/ARCHITECTURE.md#communication) · [Local API](docs/API.md) · [Recovery › Ransomware](docs/RECOVERY.md#ransomware) · [Documentation](docs/DOCUMENTATION.md)

</div>

---

**On this page**

* [Supported versions](#supported-versions)
* [Reporting a vulnerability](#reporting-a-vulnerability)
* [What counts as a vulnerability](#what-counts-as-a-vulnerability)
* [How Undo is protected](#how-undo-is-protected)

---

## Supported versions

| Version | Security fixes |
|---|---|
| 2.3.x (latest) | Yes |
| 2.2.x, 2.1.x, 2.0.x and 1.x | No: update to the [latest release](https://github.com/Madhur-Prakash/Undo/releases/latest) |

How to update: [Windows](docs/INSTALLATION.md#updating) · [Linux server](docs/INSTALLATION.md#updating-on-linux).

## Reporting a vulnerability

> **Caution:** Please do not open a public issue, discussion or pull request for a security problem.

Report it privately through GitHub:

1. Open the repository's **[Security tab](https://github.com/Madhur-Prakash/Undo/security)**.
2. Click **Report a vulnerability**.
3. Describe:
   * what an attacker can do, and what they need first (a local account, network access, a malicious file in a tracked folder, …);
   * steps to reproduce;
   * the Undo version (`undo --version`) and your OS;
   * a suggested fix, if you have one.

**What happens next:**

1. You get a reply within **7 days** saying whether the report is confirmed.
2. For confirmed problems, a fix is prepared privately and released as soon as practical. Serious issues are prioritised.
3. You are credited in the release notes and the advisory, unless you prefer not to be.

> **Important:** Please keep the details private until a fixed version is released.

## What counts as a vulnerability

**In scope**, for example:

* Another local user, a website, or a remote machine reading or changing your history, or restoring files, through the local API (a token or loopback bypass).
* A restore writing outside the destination you chose (path traversal), or overwriting a file without the overwrite confirmation.
* Corrupt or crafted stored data being written to your files without failing verification.
* The installer, the update scripts or autostart running something other than Undo, or weakening file permissions.
* The API token or the data directory being readable by other users where Undo set the permissions.

**Out of scope:**

* **Malware running as your own user account.** It can read and delete your files and Undo's data directory just like you can. Undo is not a backup and not an anti-ransomware tool: see [Recovery › Ransomware](docs/RECOVERY.md#ransomware).
* Turning on `api.allow_remote` and exposing the API to a network. That is unsupported, and the setting warns about it.
* Disk failure, theft, or loss of the data directory.
* Denial of service by filling the disk with huge files in a tracked folder (use exclusions, the maximum file size and the storage quota).

## How Undo is protected

| Protection | How |
|---|---|
| **Local API only** | The daemon listens on `127.0.0.1`. A non-loopback address needs `api.allow_remote`. |
| **Token** | Every API route except `/ping` needs a random token (32 bytes from Python's `secrets`), compared in constant time; so do the OpenAPI schema and the interactive docs (`?token=` is swapped at once for a cookie with a random docs-only session id, never the token, sent only to `/api/v1/docs`; so the token does not stay in the browser history, and other servers on 127.0.0.1 never receive it). `/ping` answers only `{"app": "undo"}`, no version. The token file is created with owner-only permissions before the token is written (`chmod 600` on Linux, an `icacls` rule for your account on Windows); if that fails, setup stops. |
| **Private data directory** | The data directory is restricted to your account (`chmod 700` on Linux; on Windows an `icacls` rule for your account's SID and SYSTEM), also when you choose a folder outside your profile, such as `D:\Undo`. A data directory from an older version is restricted once at the daemon's next start. Stored files are compressed, not encrypted. |
| **No internal details over the network** | An unexpected error returns its details only to clients on this computer; others get a generic message, and the details go to the log. |
| **Remote access warns** | `api.allow_remote` is plain HTTP: the daemon log, `undo settings set`, the TUI and the app say so. Use it only over a VPN or an SSH tunnel. |
| **Opening old scripts asks first** | *Open* on a stored `.bat`, `.ps1`, `.lnk`, `.sh` or other program file asks before running it (`undo open --yes` skips the question). |
| **Update link checked** | The app opens a release link only if it is an `https://github.com/` page of the Undo project. |
| **No silent overwrites** | Restores need explicit overwrite permission, and the current content is versioned first. |
| **Verified data** | Every stored object is verified by its BLAKE3 hash when it is written and again before every restore. |
| **Tracked files only** | Comparing a version with a file on disk, and merging, only read and write files inside tracked folders, so the API cannot be used to read arbitrary files. |
| **Per-user install** | The Windows installer and autostart need no administrator rights, and the daemon runs as you. |
| **No LocalSystem service** | The optional Windows service needs `--user` and refuses LocalSystem; its password is asked for, never passed on the command line. The Linux installer passes paths as arguments and escapes them for the unit file. |

Details: [Architecture › Communication](docs/ARCHITECTURE.md#communication) · [Local API › Authentication](docs/API.md#authentication).

---

<div align="center" markdown>

[Contributing](https://github.com/Madhur-Prakash/Undo/blob/main/CONTRIBUTING.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Documentation](docs/DOCUMENTATION.md)

</div>
