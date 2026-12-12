"""Install the Undo Windows service (run from an elevated prompt).

    python services/windows/install_service.py --data-dir D:\\Undo --user .\\me

--user is required: the service runs as that account, never as LocalSystem. The daemon can
read and restore any path its account can, so as LocalSystem anyone with the API token would
control the whole computer. The password is asked for (never on the command line, where it
would show in the process list and the shell history).

Requires: pip install "undo-core[windows-service]" (pywin32), then once
``python -m pywin32_postinstall -install`` if pywin32's DLLs are not registered.
For per-user use without administrator rights prefer ``undo service install``.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
import winreg
from pathlib import Path

import win32service  # type: ignore[import-not-found]
import win32serviceutil  # type: ignore[import-not-found]

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service_wrapper import DESCRIPTION, DISPLAY_NAME, SERVICE_NAME


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--data-dir", required=True, help="Undo data directory the service should own"
    )
    parser.add_argument(
        "--user",
        required=True,
        help="Run the service as this account (e.g. .\\alice or DOMAIN\\alice); never LocalSystem",
    )
    parser.add_argument("--manual", action="store_true", help="Manual start instead of automatic")
    args = parser.parse_args()
    if args.user.strip().lower() in {
        "localsystem",
        "system",
        "nt authority\\system",
        ".\\localsystem",
    }:
        print(
            "Refusing to run the Undo service as LocalSystem; pass your own account",
            file=sys.stderr,
        )
        return 2

    data_dir = str(Path(args.data_dir).expanduser().resolve())
    if not (Path(data_dir) / "config.json").exists():
        print(
            f'{data_dir} is not set up; run `undo --data-dir "{data_dir}" setup` first',
            file=sys.stderr,
        )
        return 3

    password = getpass.getpass(f"Password for {args.user}: ")
    wrapper = Path(__file__).resolve().parent / "service_wrapper.py"
    win32serviceutil.InstallService(
        pythonClassString=f"{wrapper.with_suffix('')}.UndoService",
        serviceName=SERVICE_NAME,
        displayName=DISPLAY_NAME,
        description=DESCRIPTION,
        startType=win32service.SERVICE_DEMAND_START
        if args.manual
        else win32service.SERVICE_AUTO_START,
        userName=args.user,
        password=password,
        exeName=sys.executable,
        exeArgs=f'"{wrapper}"',
    )
    key = winreg.CreateKey(
        winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Services\{SERVICE_NAME}\Parameters"
    )
    winreg.SetValueEx(key, "DataDir", 0, winreg.REG_SZ, data_dir)
    winreg.CloseKey(key)
    os.environ.setdefault("UNDO_HOME", data_dir)
    win32serviceutil.StartService(SERVICE_NAME)
    print(f"Service {SERVICE_NAME} installed and started for {data_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
