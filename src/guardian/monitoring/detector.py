"""Windows foreground window detection without reading window titles."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from pathlib import Path

from guardian.monitoring.models import DetectedWindow


class ForegroundWindowDetector:
    """Resolve the foreground window to a process name using Windows APIs."""

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    def __init__(self) -> None:
        if os.name != "nt":
            self._user32 = None
            self._kernel32 = None
            self._process_id = os.getpid()
            return

        self._process_id = os.getpid()
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        self._user32.GetForegroundWindow.argtypes = []
        self._user32.GetForegroundWindow.restype = wintypes.HWND
        self._user32.GetWindowThreadProcessId.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(wintypes.DWORD),
        ]
        self._user32.GetWindowThreadProcessId.restype = wintypes.DWORD

        self._kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        self._kernel32.OpenProcess.restype = wintypes.HANDLE
        self._kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        self._kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self._kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel32.CloseHandle.restype = wintypes.BOOL

    def detect(self) -> DetectedWindow | None:
        """Return foreground window and app identity, or None if unavailable."""
        if self._user32 is None or self._kernel32 is None:
            raise OSError("Foreground application monitoring currently requires Windows.")
        window = self._user32.GetForegroundWindow()
        if not window:
            return None

        process_id = wintypes.DWORD()
        thread_id = self._user32.GetWindowThreadProcessId(
            window, ctypes.byref(process_id)
        )
        if not thread_id or not process_id.value or process_id.value == self._process_id:
            return None

        process = self._kernel32.OpenProcess(
            self.PROCESS_QUERY_LIMITED_INFORMATION,
            False,
            process_id.value,
        )
        if not process:
            return None

        try:
            buffer = ctypes.create_unicode_buffer(32768)
            buffer_size = wintypes.DWORD(len(buffer))
            success = self._kernel32.QueryFullProcessImageNameW(
                process, 0, buffer, ctypes.byref(buffer_size)
            )
            if not success:
                return None
            executable_name = Path(buffer.value[: buffer_size.value]).stem
        finally:
            self._kernel32.CloseHandle(process)

        if not executable_name:
            return None
        return DetectedWindow(
            window_handle=int(window),
            process_id=int(process_id.value),
            app_name=executable_name[:100],
        )
