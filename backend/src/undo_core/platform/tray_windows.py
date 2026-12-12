"""Undo's icon in the Windows system tray (notification area), with the guardian behind it.

Plain Win32 through ctypes, so no GUI library is needed. A hidden window receives:

* clicks on the icon (left: open the app; right: the menu);
* a timer every CHECK_SECONDS, and wake-up (``WM_POWERBROADCAST``) and unlock
  (``WM_WTSSESSION_CHANGE``) messages: each makes the guardian check that the daemon runs and
  start it if not. Windows can end background programs during sleep (Modern Standby); a
  program with a tray icon, like this one, keeps running and brings the daemon back;
* ``TaskbarCreated``, sent when Explorer restarts, to put the icon back.

Checks, starts and stops run in worker threads so the menu never freezes; they post
WM_APP_REFRESH back to update the tooltip.
"""

from __future__ import annotations

import ctypes
import logging
import os
import subprocess
import sys
import threading
from ctypes import wintypes as wt
from datetime import datetime
from pathlib import Path

from undo_core.daemon import uptime
from undo_core.daemon.guardian import CHECK_SECONDS, Guardian

log = logging.getLogger("undo.guardian")

user32 = ctypes.WinDLL("user32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

WM_DESTROY = 0x0002
WM_NULL = 0x0000
WM_TIMER = 0x0113
WM_POWERBROADCAST = 0x0218
WM_WTSSESSION_CHANGE = 0x02B1
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_CONTEXTMENU = 0x007B
WM_APP = 0x8000
WM_APP_TRAY = WM_APP + 1
WM_APP_REFRESH = WM_APP + 2
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012
WTS_SESSION_LOGON = 0x5
WTS_SESSION_UNLOCK = 0x8
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO = 0x1, 0x2, 0x4, 0x10
NIIF_INFO = 0x1
IMAGE_ICON = 1
LR_LOADFROMFILE, LR_DEFAULTSIZE = 0x10, 0x40
IDI_APPLICATION = 32512
MF_STRING, MF_GRAYED, MF_SEPARATOR = 0x0, 0x1, 0x800
TPM_RIGHTBUTTON, TPM_RETURNCMD, TPM_NONOTIFY = 0x2, 0x100, 0x80
CREATE_NEW_CONSOLE = 0x10
TIMER_CHECK, TIMER_SOON = 1, 2

CMD_OPEN_APP, CMD_OPEN_TUI = 10, 11
CMD_START, CMD_STOP, CMD_RESTART = 20, 21, 22
CMD_LOGS = 30
CMD_EXIT = 99


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wt.DWORD),
        ("Data2", wt.WORD),
        ("Data3", wt.WORD),
        ("Data4", wt.BYTE * 8),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("hWnd", wt.HWND),
        ("uID", wt.UINT),
        ("uFlags", wt.UINT),
        ("uCallbackMessage", wt.UINT),
        ("hIcon", wt.HICON),
        ("szTip", wt.WCHAR * 128),
        ("dwState", wt.DWORD),
        ("dwStateMask", wt.DWORD),
        ("szInfo", wt.WCHAR * 256),
        ("uVersion", wt.UINT),
        ("szInfoTitle", wt.WCHAR * 64),
        ("dwInfoFlags", wt.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wt.HICON),
    ]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE),
        ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
    ]


def _prototypes() -> None:
    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wt.ATOM
    user32.CreateWindowExW.argtypes = [
        wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
    ]  # fmt: skip
    user32.CreateWindowExW.restype = wt.HWND
    user32.DestroyWindow.argtypes = [wt.HWND]
    user32.LoadImageW.argtypes = [
        wt.HINSTANCE,
        wt.LPCWSTR,
        wt.UINT,
        ctypes.c_int,
        ctypes.c_int,
        wt.UINT,
    ]
    user32.LoadImageW.restype = wt.HANDLE
    user32.LoadIconW.argtypes = [wt.HINSTANCE, wt.LPVOID]
    user32.LoadIconW.restype = wt.HICON
    user32.CreatePopupMenu.restype = wt.HMENU
    user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
    user32.TrackPopupMenu.argtypes = [
        wt.HMENU,
        wt.UINT,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wt.HWND,
        wt.LPVOID,
    ]
    user32.TrackPopupMenu.restype = wt.BOOL
    user32.DestroyMenu.argtypes = [wt.HMENU]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, wt.LPVOID]
    user32.SetTimer.restype = ctypes.c_size_t
    user32.KillTimer.argtypes = [wt.HWND, ctypes.c_size_t]
    user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.GetMessageW.restype = wt.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
    user32.RegisterWindowMessageW.restype = wt.UINT
    shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wt.BOOL
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wt.HMODULE
    wtsapi32.WTSRegisterSessionNotification.argtypes = [wt.HWND, wt.DWORD]
    wtsapi32.WTSUnRegisterSessionNotification.argtypes = [wt.HWND]


def _icon_path() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / "undo.ico"


def _app_exe() -> Path | None:
    """Undo.exe of the installed app: <app>\\Undo.exe beside <app>\\backend\\undo-daemon.exe."""
    if not getattr(sys, "frozen", False):
        return None
    exe = Path(sys.executable).resolve().parent.parent / "Undo.exe"
    return exe if exe.exists() else None


def _cli_command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable).resolve().with_name("undo.exe"))]
    python = Path(sys.executable).with_name("python.exe")  # pythonw has no console
    return [str(python if python.exists() else sys.executable), "-m", "undo_cli"]


def _when(value: datetime) -> str:
    local = value.astimezone()
    return local.strftime("%d %b %H:%M")


class Tray:
    def __init__(self, guardian: Guardian) -> None:
        self.guardian = guardian
        self.paths = guardian.paths
        self.hwnd: int | None = None
        self.icon = None
        self._taskbar_created = 0
        self._shown_once = False
        self._wndproc = WNDPROC(self._on_message)  # keep a reference: Windows calls it

    # ------------------------------------------------------------------ window + icon
    def create(self) -> None:
        _prototypes()
        hinst = kernel32.GetModuleHandleW(None)
        cls = WNDCLASSW()
        cls.lpfnWndProc = self._wndproc
        cls.hInstance = hinst
        cls.lpszClassName = "UndoTrayWindow"
        user32.RegisterClassW(ctypes.byref(cls))
        # A hidden top-level window (not message-only), so it also gets power broadcasts.
        self.hwnd = user32.CreateWindowExW(
            0, "UndoTrayWindow", "Undo", 0, 0, 0, 0, 0, None, None, hinst, None
        )
        if not self.hwnd:
            raise OSError(f"CreateWindowExW failed ({ctypes.get_last_error()})")
        self._taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")
        wtsapi32.WTSRegisterSessionNotification(self.hwnd, 0)
        icon_file = _icon_path()
        self.icon = user32.LoadImageW(
            None, str(icon_file), IMAGE_ICON, 0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE
        )
        if not self.icon:
            self.icon = user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))
        self._notify(NIM_ADD)
        user32.SetTimer(self.hwnd, TIMER_CHECK, CHECK_SECONDS * 1000, None)
        self._check_soon(0)

    def _data(self, flags: int) -> NOTIFYICONDATAW:
        data = NOTIFYICONDATAW()
        data.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        data.hWnd = self.hwnd
        data.uID = 1
        data.uFlags = flags
        data.uCallbackMessage = WM_APP_TRAY
        data.hIcon = self.icon
        data.szTip = self._tooltip()[:127]
        return data

    def _notify(self, action: int) -> None:
        data = self._data(NIF_MESSAGE | NIF_ICON | NIF_TIP)
        if not shell32.Shell_NotifyIconW(action, ctypes.byref(data)) and action == NIM_ADD:
            log.warning("could not add the tray icon (is Explorer running?)")

    def _balloon(self, title: str, text: str) -> None:
        data = self._data(NIF_INFO)
        data.szInfoTitle = title[:63]
        data.szInfo = text[:255]
        data.dwInfoFlags = NIIF_INFO
        shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(data))

    def _tooltip(self) -> str:
        return {
            "running": "Undo: running, recording changes",
            "stopped": "Undo: stopped (right-click to start it)",
            "starting": "Undo: starting",
            "error": "Undo: could not start the daemon (right-click for details)",
            "waiting": f"Undo: the daemon keeps stopping; next try in {self._retry_text()}",
        }.get(self.guardian.state, "Undo")

    def _retry_text(self) -> str:
        seconds = self.guardian.retry_in
        return f"{seconds} s" if seconds < 60 else f"{seconds // 60} min"

    # ------------------------------------------------------------------ checks
    def _check_soon(self, delay_ms: int) -> None:
        if delay_ms <= 0:
            self._run(self.guardian.check, automatic=True)
        else:
            user32.SetTimer(self.hwnd, TIMER_SOON, delay_ms, None)

    def _run(self, action, *, automatic: bool = False) -> None:  # type: ignore[no-untyped-def]
        before = self.guardian.restarts

        def work() -> None:
            try:
                action()
            except Exception as exc:  # never let a worker kill the tray
                log.exception("tray action failed")
                self.guardian.state, self.guardian.last_error = "error", str(exc)
            restarted = automatic and self.guardian.restarts > before and self._shown_once
            self._shown_once = True
            user32.PostMessageW(self.hwnd, WM_APP_REFRESH, 1 if restarted else 0, 0)

        threading.Thread(target=work, name="undo-tray-action", daemon=True).start()

    # ------------------------------------------------------------------ menu
    def _menu(self) -> None:
        menu = user32.CreatePopupMenu()
        state = self.guardian.state
        header = {
            "running": "Undo is running and recording changes",
            "stopped": "Undo is stopped",
            "starting": "Undo is starting",
            "error": f"Undo could not start: {self.guardian.last_error or 'see the log'}",
            "waiting": f"The daemon keeps stopping ({self.guardian.last_error}); "
            f"next try in {self._retry_text()}",
        }.get(state, "Undo")
        user32.AppendMenuW(menu, MF_STRING | MF_GRAYED, 1, header)
        down = uptime.last_downtime(self.paths.data_dir)
        if down is not None:
            user32.AppendMenuW(
                menu,
                MF_STRING | MF_GRAYED,
                2,
                f"Last down: {_when(down.started_at)} to {_when(down.ended_at)} "
                f"({uptime.format_duration(down.seconds)}), {down.reason}",
            )
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        if _app_exe() is not None:
            user32.AppendMenuW(menu, MF_STRING, CMD_OPEN_APP, "Open Undo")
        user32.AppendMenuW(menu, MF_STRING, CMD_OPEN_TUI, "Open terminal dashboard")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        if state == "running":
            user32.AppendMenuW(menu, MF_STRING, CMD_STOP, "Stop daemon")
            user32.AppendMenuW(menu, MF_STRING, CMD_RESTART, "Restart daemon")
        else:
            user32.AppendMenuW(menu, MF_STRING, CMD_START, "Start daemon")
        user32.AppendMenuW(menu, MF_STRING, CMD_LOGS, "Open log folder")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, CMD_EXIT, "Exit tray (the daemon keeps running)")
        point = wt.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        user32.SetForegroundWindow(self.hwnd)  # so the menu closes when you click elsewhere
        cmd = user32.TrackPopupMenu(
            menu,
            TPM_RIGHTBUTTON | TPM_RETURNCMD | TPM_NONOTIFY,
            point.x,
            point.y,
            0,
            self.hwnd,
            None,
        )
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        self._command(cmd)

    def _command(self, cmd: int) -> None:
        if cmd == CMD_OPEN_APP:
            self._open_app()
        elif cmd == CMD_OPEN_TUI:
            subprocess.Popen(
                [*_cli_command(), "--data-dir", str(self.paths.data_dir), "tui"],
                creationflags=CREATE_NEW_CONSOLE,
                close_fds=True,
            )
        elif cmd == CMD_START:
            self._run(self.guardian.start)
        elif cmd == CMD_STOP:
            self._run(self.guardian.stop)
        elif cmd == CMD_RESTART:
            self._run(self.guardian.restart)
        elif cmd == CMD_LOGS:
            os.startfile(self.paths.logs_dir)  # type: ignore[attr-defined]
        elif cmd == CMD_EXIT:
            user32.DestroyWindow(self.hwnd)

    def _open_app(self) -> None:
        exe = _app_exe()
        if exe is None:
            self._menu()
            return
        subprocess.Popen([str(exe)], close_fds=True)

    # ------------------------------------------------------------------ messages
    def _on_message(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        try:
            if msg == WM_APP_TRAY:
                event = lparam & 0xFFFF
                if event == WM_LBUTTONUP:
                    self._open_app()
                elif event in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._menu()
                return 0
            if msg == WM_TIMER:
                if wparam == TIMER_SOON:
                    user32.KillTimer(hwnd, TIMER_SOON)
                self._run(self.guardian.check, automatic=True)
                return 0
            if msg == WM_POWERBROADCAST:
                if wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                    log.info("computer woke up; checking the daemon")
                    self._check_soon(3000)  # give the network and disks a moment
                return 1
            if msg == WM_WTSSESSION_CHANGE:
                if wparam in (WTS_SESSION_UNLOCK, WTS_SESSION_LOGON):
                    self._check_soon(2000)
                return 0
            if msg == WM_APP_REFRESH:
                self._notify(NIM_MODIFY)
                if wparam == 1:
                    self._balloon(
                        "Undo is recording again",
                        "The daemon had stopped (for example while the computer slept). "
                        "Undo started it again; changes made meanwhile are found by its scan.",
                    )
                return 0
            if msg == self._taskbar_created and self._taskbar_created:
                self._notify(NIM_ADD)  # Explorer restarted: put the icon back
                return 0
            if msg == WM_DESTROY:
                user32.KillTimer(hwnd, TIMER_CHECK)
                wtsapi32.WTSUnRegisterSessionNotification(hwnd)
                data = self._data(0)
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(data))
                user32.PostQuitMessage(0)
                return 0
        except Exception:  # a Python error must not unwind through Windows
            log.exception("tray message failed")
            return 0
        return int(user32.DefWindowProcW(hwnd, msg, wparam, lparam))

    def loop(self) -> int:
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        return 0


def run_tray(guardian: Guardian) -> int:
    tray = Tray(guardian)
    try:
        tray.create()
    except OSError as exc:
        log.error(f"no tray icon ({exc}); keeping the daemon running without one")
        from undo_core.daemon.guardian import _run_headless

        return _run_headless(guardian)
    return tray.loop()
