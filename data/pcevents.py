"""Живые реакции Mico на события ПК (тихо и без нагрузки на CPU):
- низкий заряд батареи ноутбука (<= 15% без зарядки);
- мало свободного места на системном диске (< 5 ГБ);
- окончание крупной сетевой загрузки (трафик был >= 2 МБ/с и стих);
- мягкий контроль отвлечений во время режима фокуса (win/windowmgr.py).

Чистая логика check() отделена от системных вызовов, чтобы всё проверялось юнит-тестами."""
import os
import time


class PCEventWatcher:
    LOW_BATTERY_PCT = 15
    LOW_DISK_GB = 5.0
    DL_HIGH_BPS = 2 * 1024 * 1024      # >= 2 МБ/с — считаем, что идёт крупное скачивание
    DL_LOW_BPS = 150 * 1024            # < 150 КБ/с — скачивание стихло

    def __init__(self):
        self._bat_warned = False
        self._disk_warned = False
        self._prev_net = None
        self._prev_t = 0.0
        self._dl_high_ticks = 0
        self._dl_low_ticks = 0
        self._dl_active = False
        self._poll_count = 0
        self._cached_disk_gb = None

    def check(self, battery=None, disk_free_gb=None, net_bytes_recv=None,
              fg_proc="", fg_title="", quiet=False, now=None, focus_guard=None):
        """Принимает текущий снимок состояния ПК → список событий [(text, mood)]."""
        t = now if now is not None else time.time()
        events = []

        # 1. Контроль режима фокуса (работает всегда, пока фокус включён)
        if focus_guard is not None and focus_guard.active:
            ev = focus_guard.tick(fg_proc, fg_title, now=t)
            if ev is not None:
                kind, msg = ev
                events.append((msg, "happy" if kind == "done" else "curious"))

        if quiet:
            return events

        # 2. Низкий заряд батареи ноутбука
        if battery is not None:
            pct, plugged = battery
            if plugged or pct > self.LOW_BATTERY_PCT + 5:
                self._bat_warned = False
            elif pct <= self.LOW_BATTERY_PCT and not plugged and not self._bat_warned:
                self._bat_warned = True
                events.append((f"Заряд батареи упал до {int(round(pct))}% 🔋 Подключи зарядку, чтобы ничего не пропало.", "worried"))

        # 3. Мало места на системном диске
        if disk_free_gb is not None:
            if disk_free_gb >= self.LOW_DISK_GB + 1.5:
                self._disk_warned = False
            elif disk_free_gb < self.LOW_DISK_GB and not self._disk_warned:
                self._disk_warned = True
                events.append((f"На диске C осталось мало места ({disk_free_gb:.1f} ГБ) 💾 Скажи «что занимает место», и я покажу самые тяжёлые файлы.", "worried"))

        # 4. Окончание крупной загрузки
        if net_bytes_recv is not None:
            if self._prev_net is not None and t > self._prev_t:
                rate = max(0, net_bytes_recv - self._prev_net) / max(1.0, t - self._prev_t)
                if rate >= self.DL_HIGH_BPS:
                    self._dl_high_ticks += 1
                    self._dl_low_ticks = 0
                    if self._dl_high_ticks >= 2:
                        self._dl_active = True
                elif self._dl_active and rate < self.DL_LOW_BPS:
                    self._dl_low_ticks += 1
                    if self._dl_low_ticks >= 2:
                        self._dl_active = False
                        self._dl_high_ticks = 0
                        self._dl_low_ticks = 0
                        events.append(("Похоже, крупная загрузка завершилась ✅", "happy"))
            self._prev_net = net_bytes_recv
            self._prev_t = t

        return events

    def poll_system(self, quiet=False, focus_guard=None):
        """Собирает лёгкий снимок psutil + активного окна и возвращает [(text, mood)]."""
        battery = None
        disk_free_gb = None
        net_recv = None
        fg_proc, fg_title = "", ""
        try:
            import psutil
            b = psutil.sensors_battery()
            if b is not None:
                battery = (float(b.percent), bool(b.power_plugged))
            if self._poll_count % 4 == 0 or self._cached_disk_gb is None:
                drive = os.environ.get("SystemDrive", "C:") + "\\"
                self._cached_disk_gb = psutil.disk_usage(drive).free / (1024 ** 3)
            self._poll_count += 1
            disk_free_gb = self._cached_disk_gb
            net = psutil.net_io_counters()
            if net is not None:
                net_recv = int(net.bytes_recv)
        except Exception:
            pass
        if focus_guard is not None and focus_guard.active:
            try:
                import psutil, win32gui, win32process
                hwnd = win32gui.GetForegroundWindow()
                if hwnd:
                    fg_title = win32gui.GetWindowText(hwnd) or ""
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    fg_proc = psutil.Process(pid).name() or ""
            except Exception:
                pass
        return self.check(battery=battery, disk_free_gb=disk_free_gb, net_bytes_recv=net_recv,
                          fg_proc=fg_proc, fg_title=fg_title, quiet=quiet, focus_guard=focus_guard)
