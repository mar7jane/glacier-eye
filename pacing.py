"""Frame pacing: waits for the monitor refresh and measures frame times."""

import ctypes
import sys
import time
from collections import deque
from ctypes import wintypes

import numpy as np

import config as cfg


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("monitor", wintypes.RECT),
        ("work", wintypes.RECT),
        ("flags", wintypes.DWORD),
        ("name", wintypes.WCHAR * 32),
    ]


class OpenAdapter(ctypes.Structure):
    _fields_ = [
        ("name", wintypes.WCHAR * 32),
        ("adapter", wintypes.UINT),
        ("luid_low", wintypes.DWORD),
        ("luid_high", wintypes.LONG),
        ("source", wintypes.UINT),
    ]


class WaitForBlank(ctypes.Structure):
    _fields_ = [
        ("adapter", wintypes.UINT),
        ("device", wintypes.UINT),
        ("source", wintypes.UINT),
    ]


class FramePacer:
    """Shows one frame per monitor refresh.

    OpenGL vsync is ignored on some laptops with two GPUs, so this asks
    Windows for the refresh signal. Without it a timer keeps TARGET_FPS.
    """

    def __init__(self):
        self._blank = None
        self._next = time.perf_counter()

    def follow(self, x: int, y: int):
        """Use the monitor that contains this desktop point."""
        self.close()
        if sys.platform != "win32":
            return
        user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        user.MonitorFromPoint.restype = wintypes.HMONITOR
        user.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
        user.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.c_void_p)
        nearest = 2
        info = MonitorInfo(size=ctypes.sizeof(MonitorInfo))
        user.GetMonitorInfoW(
            user.MonitorFromPoint(wintypes.POINT(x, y), nearest), ctypes.byref(info)
        )
        found = OpenAdapter(name=info.name)
        if gdi.D3DKMTOpenAdapterFromGdiDisplayName(ctypes.byref(found)) == 0:
            self._blank = WaitForBlank(found.adapter, 0, found.source)

    def wait(self):
        if self._blank is not None:
            wait = ctypes.windll.gdi32.D3DKMTWaitForVerticalBlankEvent
            if wait(ctypes.byref(self._blank)) == 0:
                return
            self.close()
        self._sleep()

    def _sleep(self):
        left = self._next - time.perf_counter()
        if left > 0.0015:
            time.sleep(left - 0.001)
        while time.perf_counter() < self._next:
            pass
        self._next = max(self._next + 1.0 / cfg.TARGET_FPS, time.perf_counter())

    def close(self):
        if self._blank is not None:
            adapter = wintypes.UINT(self._blank.adapter)
            ctypes.windll.gdi32.D3DKMTCloseAdapter(ctypes.byref(adapter))
            self._blank = None


class FrameStats:
    """Time between frames as they reach the screen."""

    def __init__(self, maxlen=None):
        self.frames = deque(maxlen=maxlen)

    def add(self, seconds: float):
        self.frames.append(seconds)

    @property
    def fps(self) -> float:
        return len(self.frames) / sum(self.frames) if self.frames else 0.0

    def report(self) -> str:
        ms = np.array(self.frames) * 1e3
        median, slow = np.percentile(ms, (50, 99))
        late = int((ms > 1.5 * median).sum())
        return (
            f"avg {self.fps:.1f} FPS, 1% low {1e3 / slow:.1f} | "
            f"frame: median {median:.2f} ms, p99 {slow:.2f}, max {ms.max():.2f} | "
            f"late {late} of {len(ms)}"
        )
