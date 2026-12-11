"""Умные таймеры питания Windows:
- выключение / сон / перезагрузка через заданное время («выключи ПК через 40 минут», «усыпи через час»);
- выключение или сон по условию — когда закончится скачивание («усыпи компьютер, когда закончится загрузка»).
Всегда требуют подтверждения перед запуском, предупреждают заранее и отменяются фразой «отмени выключение / сон»."""
import re
import threading
import time

_TIMED_RE = re.compile(
    r"^(?P<act>выключи\w*|выруби\w*|усыпи\w*|переведи\s+в\s+сон|перезагрузи\w*)\s+"
    r"(?:(?:пк|компьютер\w*|комп|ноутбук\w*|систему)\s+)?через\s+"
    r"(?P<dur>(?:\d+(?:[.,]\d+)?\s*(?:сек\w*|мин\w*|час\w*|ч\b)\s*)+|полтора\s+часа|полчаса|час)\W*$",
    re.IGNORECASE,
)
_ON_IDLE_DL_RE = re.compile(
    r"^(?P<act>выключи\w*|выруби\w*|усыпи\w*|переведи\s+в\s+сон)\s+"
    r"(?:(?:пк|компьютер\w*|комп|ноутбук\w*|систему)\s*,?\s+)?"
    r"(?:(?:когда|как\s+только|после\s+того\s+как)\s+(?:закончится|завершится|докачается|скачается)|после\s+окончания)\s*"
    r"(?:загрузк\w*|скачивани\w*|файл\w*)?\W*$",
    re.IGNORECASE,
)
_CANCEL_RE = re.compile(
    r"^(?:отмени\w*|останови\w*|сбрось)\s+(?:таймер\s+)?(?:выключени\w*|перезагрузк\w*|сон|усыплени\w*)\W*$",
    re.IGNORECASE,
)
_STATUS_RE = re.compile(
    r"^(?:статус\s+(?:таймера\s+)?(?:выключени\w*|перезагрузк\w*|сна)|когда\s+(?:выключится|усн[её]т|перезагрузится)\s+(?:пк|компьютер\w*|комп))\W*$",
    re.IGNORECASE,
)


def parse_duration(text):
    s = (text or "").strip().lower().replace(",", ".")
    if s == "полчаса":
        return 1800
    if s == "полтора часа":
        return 5400
    if s == "час":
        return 3600
    pairs = re.findall(r"(\d+(?:\.\d+)?)\s*(сек\w*|мин\w*|час\w*|ч\b)", s)
    if not pairs:
        return 0
    return int(round(sum(float(n) * (1 if u.startswith("сек") else 60 if u.startswith("мин") else 3600) for n, u in pairs)))


def _act_key(raw):
    r = (raw or "").lower()
    if "перезагруз" in r:
        return "reboot"
    if "усып" in r or "сон" in r:
        return "sleep"
    return "shutdown"


def act_label(action):
    return {"sleep": "усыпить ПК", "reboot": "перезагрузить ПК", "shutdown": "выключить ПК"}.get(action, "выключить ПК")


def fmt_dur(secs):
    h, rest = divmod(int(max(0, secs)), 3600)
    m, s = divmod(rest, 60)
    return " ".join(p for p in (f"{h} ч" if h else "", f"{m} мин" if m else "", f"{s} сек" if s and not h else "") if p) or "0 сек"


def parse_command(ql):
    s = " ".join(str(ql or "").strip().split())
    if not s:
        return None
    if _CANCEL_RE.match(s):
        return {"kind": "cancel"}
    if _STATUS_RE.match(s):
        return {"kind": "status"}
    m = _ON_IDLE_DL_RE.match(s)
    if m:
        return {"kind": "on_download_done", "action": _act_key(m.group("act"))}
    m = _TIMED_RE.match(s)
    if m:
        secs = parse_duration(m.group("dur"))
        if 10 <= secs <= 24 * 3600:
            return {"kind": "timed", "action": _act_key(m.group("act")), "secs": secs}
    return None


class SmartPowerManager:
    """Управляет отложенным выключением/сном и ожиданием завершения загрузки (сеть + диск)."""

    QUIET_BYTES_PER_SEC = 150 * 1024     # ниже 150 КБ/с считаем, что скачивание завершилось
    QUIET_NEEDED_TICKS = 6               # 6 проверок по 5 с = 30 секунд тишины подряд

    def __init__(self):
        self._lock = threading.Lock()
        self._stop_ev = None
        self._mode = None        # "timed" | "download"
        self._action = None      # "sleep" | "shutdown" | "reboot"
        self._fire_at = 0.0

    def active(self):
        with self._lock:
            return self._mode is not None

    def status_text(self, now=None):
        with self._lock:
            if not self._mode:
                return "Запланированного выключения или сна нет 👌"
            lbl = act_label(self._action)
            if self._mode == "timed":
                left = max(0, int(self._fire_at - (now if now is not None else time.time())))
                return f"Запланировано: {lbl} через {fmt_dur(left)} ⏳ (скажи «отмени выключение», чтобы сбросить)"
            return f"Жду окончания загрузки, чтобы {lbl} ⏳ (скажи «отмени сон», чтобы сбросить)"

    def cancel(self):
        with self._lock:
            had = self._mode is not None
            if self._stop_ev is not None:
                self._stop_ev.set()
            self._stop_ev = None
            self._mode = None
            self._action = None
            self._fire_at = 0.0
        return had

    def _execute_action(self, action):
        from win import system as W
        if action == "sleep":
            W.sleep_pc()
        elif action == "reboot":
            W.shutdown(True, 5)
        else:
            W.shutdown(False, 5)

    def schedule_timed(self, action, secs, notify):
        self.cancel()
        ev = threading.Event()
        with self._lock:
            self._stop_ev = ev
            self._mode = "timed"
            self._action = action
            self._fire_at = time.time() + secs

        def worker():
            warn_at = max(0, secs - 30)
            if warn_at > 0:
                if ev.wait(warn_at):
                    return
                try:
                    notify(f"Через 30 секунд выполню: {act_label(action)}. Скажи «отмени выключение», если передумал ⏰")
                except Exception:
                    pass
                if ev.wait(secs - warn_at):
                    return
            else:
                if ev.wait(secs):
                    return
            with self._lock:
                self._mode = None
                self._stop_ev = None
            self._execute_action(action)

        threading.Thread(target=worker, daemon=True).start()
        return f"Хорошо! Выполню «{act_label(action)}» через {fmt_dur(secs)} ⏳ Передумаешь — скажи «отмени выключение»."

    def schedule_on_download_done(self, action, notify, sample_fn=None, poll_sec=5.0):
        """Следит за сетевой загрузкой и записью на диск; после 30 с тишины предупреждает и выполняет действие."""
        self.cancel()
        ev = threading.Event()
        with self._lock:
            self._stop_ev = ev
            self._mode = "download"
            self._action = action
            self._fire_at = 0.0

        def _default_sample():
            import psutil
            n = psutil.net_io_counters()
            d = psutil.disk_io_counters()
            return (n.bytes_recv if n else 0), (d.write_bytes if d else 0)

        sampler = sample_fn or _default_sample

        def worker():
            try:
                prev_net, prev_disk = sampler()
            except Exception:
                prev_net, prev_disk = 0, 0
            quiet = 0
            saw_active = False
            while not ev.wait(poll_sec):
                try:
                    cur_net, cur_disk = sampler()
                except Exception:
                    continue
                rate = max(0, (cur_net - prev_net) + (cur_disk - prev_disk)) / max(0.5, poll_sec)
                prev_net, prev_disk = cur_net, cur_disk
                if rate >= self.QUIET_BYTES_PER_SEC:
                    saw_active = True
                    quiet = 0
                else:
                    quiet += 1
                    needed = self.QUIET_NEEDED_TICKS if saw_active else self.QUIET_NEEDED_TICKS * 2
                    if quiet >= needed:
                        try:
                            notify(f"Загрузка завершилась ✅ Через 20 секунд выполню: {act_label(action)}. Скажи «отмени сон», если передумал.")
                        except Exception:
                            pass
                        if ev.wait(20.0):
                            return
                        with self._lock:
                            self._mode = None
                            self._stop_ev = None
                        self._execute_action(action)
                        return

        threading.Thread(target=worker, daemon=True).start()
        return f"Слежу за загрузкой 👀 Как только скачивание завершится, предупрежу и выполню «{act_label(action)}»."


MANAGER = SmartPowerManager()
