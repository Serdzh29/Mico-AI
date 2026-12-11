"""Фоновый учёт активности: какое окно/процесс было активно и сколько времени."""
import ctypes, os, threading, time
import psutil, win32gui, win32process


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def idle_seconds() -> float:
    lii = _LII(ctypes.sizeof(_LII), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    # GetTickCount64 избегает переполнения каждые 49.7 дня; нижние 32 бита сопоставляем с dwTime по модулю 2^32
    try:
        fn = ctypes.windll.kernel32.GetTickCount64
        fn.restype = ctypes.c_uint64
        now32 = int(fn()) & 0xFFFFFFFF
    except Exception:
        now32 = int(ctypes.windll.kernel32.GetTickCount()) & 0xFFFFFFFF
    diff = (now32 - int(lii.dwTime)) & 0xFFFFFFFF
    return diff / 1000.0


class Tracker(threading.Thread):
    def __init__(self, store, cfg):
        super().__init__(daemon=True)
        self.store, self.cfg = store, cfg
        self.paused = False
        self.last_hwnd = None      # последнее НЕ-Mico окно
        self.last_blocked = False
        self._cur = None           # (key, start, process, title)

    def is_blocked(self, process, title):
        p, t = process.lower(), title.lower()
        return (any(x in p for x in self.cfg["block_processes"]) or
                any(x in t for x in self.cfg["block_titles"]))

    def _flush(self):
        if self._cur:
            _, start, proc, title = self._cur
            if time.time() - start >= 3:
                self.store.add(start, time.time(), proc, title)
        self._cur = None

    def run(self):
        my_pid = os.getpid()
        cached_hwnd, cached_pid, cached_proc = 0, 0, ""
        while True:
            time.sleep(2)
            try:
                if self.paused or idle_seconds() > 300:
                    self._flush()
                    continue
                hwnd = win32gui.GetForegroundWindow()
                if not hwnd:
                    continue
                if hwnd == cached_hwnd and cached_proc:
                    pid, proc = cached_pid, cached_proc
                else:
                    pid = win32process.GetWindowThreadProcessId(hwnd)[1]
                    if pid == my_pid:
                        continue
                    proc = psutil.Process(pid).name()
                    cached_hwnd, cached_pid, cached_proc = hwnd, pid, proc
                title = win32gui.GetWindowText(hwnd)
                blocked = self.is_blocked(proc, title)
                self.last_hwnd, self.last_blocked = hwnd, blocked
                if blocked:
                    title = "[скрыто]"
                key = (proc, title)
                if not self._cur or self._cur[0] != key:
                    self._flush()
                    self._cur = (key, time.time(), proc, title)
            except Exception:
                cached_hwnd, cached_pid, cached_proc = 0, 0, ""
