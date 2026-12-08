# -*- coding: utf-8 -*-
"""用到的几个 Windows 接口，都包成「拿不到就给个安全的默认值」（非 Windows 也能导入）。

    mouse_down()          左键或右键现在是不是按着（全局）
    idle_seconds()        你多久没碰鼠标键盘了
    fullscreen_at(x, y)   有没有程序全屏盖住了 (x, y) 那块屏幕
    free_edges(sw)        主屏哪几条边外面没有别的屏幕
"""

import ctypes
import os
from ctypes import wintypes

# 桌面、任务栏：它们「盖满屏幕」不算全屏
SHELL_CLASSES = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd")
MONITOR_DEFAULTTONEAREST = 2


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def _user32():
    """自己的一份 user32（设了 64 位句柄的返回类型），不去改全局 windll.user32 的函数原型。"""
    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = wintypes.HWND
    u.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
    u.MonitorFromWindow.restype = wintypes.HMONITOR
    u.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
    u.MonitorFromPoint.restype = wintypes.HMONITOR
    u.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MONITORINFO))
    u.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    u.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    u.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    return u


try:
    _u = _user32()
    _k = ctypes.WinDLL("kernel32")
    _k.GetTickCount64.restype = ctypes.c_ulonglong
except Exception:                                                  # noqa: BLE001  非 Windows
    _u = _k = None


def mouse_down():
    """左键或右键现在是不是按着（全局，不管点在哪个程序上）。"""
    if _u is None:
        return False
    try:
        return bool(_u.GetAsyncKeyState(0x01) & 0x8000 or _u.GetAsyncKeyState(0x02) & 0x8000)
    except Exception:                                              # noqa: BLE001
        return False


def idle_seconds():
    """你多久没碰鼠标键盘了（秒）。拿不到就当你在。
    GetLastInputInfo 给的是 32 位的毫秒数，开机超过 49.7 天会绕回去，所以按 32 位取差。"""
    if _u is None:
        return 0.0
    try:
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        _u.GetLastInputInfo(ctypes.byref(info))
        return ((_k.GetTickCount64() & 0xFFFFFFFF) - info.dwTime) % (1 << 32) / 1000.0
    except Exception:                                              # noqa: BLE001
        return 0.0


def fullscreen_at(x, y):
    """前台窗口是不是全屏盖住了 (x, y) 所在的那块屏幕。桌面、任务栏、她自己的窗口不算。

    最大化的普通窗口不算（它让开了任务栏，盖不满整块屏幕）。拿不到信息就当不是。
    """
    if _u is None:
        return False
    try:
        hwnd = _u.GetForegroundWindow()
        if not hwnd:
            return False
        pid = wintypes.DWORD()
        _u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return False
        buf = ctypes.create_unicode_buffer(64)
        _u.GetClassNameW(hwnd, buf, 64)
        if buf.value in SHELL_CLASSES:
            return False
        mon = _u.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
        # 别的屏幕在全屏，她这块屏幕不用躲
        if mon != _u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), MONITOR_DEFAULTTONEAREST):
            return False
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        if not _u.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return False
        r = wintypes.RECT()
        _u.GetWindowRect(hwnd, ctypes.byref(r))
        m = mi.rcMonitor
        return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
    except Exception:                                              # noqa: BLE001
        return False


def free_edges(sw):
    """主屏哪几条边外面没有别的屏幕（虚拟桌面的范围和主屏比）。拿不到就当只有一块屏。"""
    if _u is None:
        return ["left", "right", "top"]
    try:
        vx, vy, vw = (_u.GetSystemMetrics(i) for i in (76, 77, 78))
    except Exception:                                              # noqa: BLE001
        return ["left", "right", "top"]
    edges = []
    if vx >= 0:
        edges.append("left")
    if vx + vw <= sw:
        edges.append("right")
    if vy >= 0:
        edges.append("top")
    return edges or ["right"]
