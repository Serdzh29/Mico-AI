"""Этапы первой загрузки агента Mico Flow: что сейчас делает сервер и сколько процентов готово.

Чистая логика без Qt: на вход — то, что отдаёт winmcp.progress() (этап клиента и строки вывода uvx/npx),
на выход — номер этапа, процент для шкалы и короткая подпись. Рисует всё это ui/agent_panel.py.

uvx и npx сами не сообщают процент, поэтому шкала собирается из признаков в их выводе:
  uvx: «Resolved 52 packages», «Downloading pydantic-core (1.9MiB)», «Downloaded …», «Prepared …», «Installed …»;
  npx: «… will be installed: @playwright/mcp», «added 12 packages».
Если признаков нет, шкала всё равно плавно ползёт внутри этапа и никогда не идёт назад."""
import math
import re
import time

# (ключ, подпись, значок из ui/chatlook._GLYPHS, доля шкалы: от, до)
STEPS = (
    ("prepare", "Подготовка", "bolt", 0, 4),
    ("download", "Скачивание пакетов", "download", 4, 62),
    ("install", "Установка", "box", 62, 76),
    ("start", "Запуск сервера", "rocket", 76, 90),
    ("tools", "Получение инструментов", "tools", 90, 99),
    ("ready", "Готово", "check", 100, 100),
)
KEYS = tuple(s[0] for s in STEPS)
INDEX = {k: i for i, k in enumerate(KEYS)}
# как быстро шкала ползёт внутри этапа, если признаков прогресса нет (секунды до ~63% этапа)
CREEP = {"prepare": 1.2, "download": 40.0, "install": 5.0, "start": 8.0, "tools": 2.0, "ready": 1.0}
QUIET_SEC = 6.0          # сервер молчит дольше — значит, uvx/npx скачивает пакеты (первый запуск)

_RESOLVED = re.compile(r"\bResolved\s+(\d+)\s+packages?", re.I)
_DOWNLOADING = re.compile(r"\bDownloading\s+(\S+)(?:\s+\(([^)]+)\))?", re.I)
_DOWNLOADED = re.compile(r"\bDownloaded\s+(\S+)", re.I)
_PREPARED = re.compile(r"\b(Prepared|Built|Building)\b", re.I)
_INSTALLED = re.compile(r"\bInstalled\s+(\d+)\s+packages?|\badded\s+(\d+)\s+packages?", re.I)
_NPM_PKG = re.compile(r"will be installed:?\s*(\S+)", re.I)
_NPM_FETCH = re.compile(r"will be installed|Need to install the following packages|npm (?:http )?fetch|\bnpm warn exec\b", re.I)
_PLUS = re.compile(r"^\s*[+]\s+\S+")


def _plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


class Tracker:
    """Следит за одним сервером. update() вызывается часто (несколько раз в секунду) с winmcp.progress(server)."""

    def __init__(self, launcher=""):
        self.launcher = launcher             # «uvx» или «npx»: для подписи первого этапа
        self.reset(0.0)

    def reset(self, t0):
        self.t0 = t0
        self.step = 0
        self.step_since = {0: t0 or time.time()}
        self.percent = 0.0
        self.seen = 0                        # сколько строк вывода уже разобрали (по счётчику total)
        self.resolved = 0
        self.started = 0                     # «Downloading …»
        self.done = 0                        # «Downloaded …»
        self.current = ""                    # что качается прямо сейчас
        self.package = ""                    # npx: какой пакет ставится
        self.installed = 0
        self.indeterminate = False
        self.failed = ""
        self.finished_at = 0.0

    # ---- разбор ----
    def _advance(self, key, now):
        i = INDEX[key]
        if i > self.step:
            for j in range(self.step + 1, i + 1):
                self.step_since[j] = now
            self.step = i

    def _feed(self, line, now):
        m = _RESOLVED.search(line)
        if m:
            self.resolved = int(m.group(1))
            self._advance("download", now)
            return
        m = _DOWNLOADED.search(line)
        if m:
            self.done += 1
            self._advance("download", now)
            return
        m = _DOWNLOADING.search(line)
        if m:
            self.started += 1
            name = m.group(1).strip("'\"")
            self.current = name + (f" · {m.group(2)}" if m.group(2) else "")
            self._advance("download", now)
            return
        m = _INSTALLED.search(line)
        if m:
            self.installed = int(m.group(1) or m.group(2) or 0)
            self._advance("start", now)              # пакеты на месте — дальше запускается сам сервер
            return
        if _PREPARED.search(line) or _PLUS.match(line):
            self._advance("install", now)
            return
        if _NPM_FETCH.search(line):
            m = _NPM_PKG.search(line)
            if m:
                self.package = m.group(1).strip(",;")
            self._advance("download", now)
            return
        if self.step < INDEX["start"]:
            self._advance("start", now)              # любой другой вывод — это уже сам сервер

    def update(self, prog, now=None):
        """prog — словарь winmcp.progress(). Возвращает self (для удобства)."""
        now = now or time.time()
        t0 = float(prog.get("t0") or 0.0)
        if t0 and t0 != self.t0:
            self.reset(t0)                           # новый запуск: всё с начала
        total = int(prog.get("total") or 0)
        lines = list(prog.get("lines") or prog.get("log") or [])
        if total < self.seen:
            self.seen = 0
        fresh = min(total - self.seen, len(lines))
        for line in (lines[-fresh:] if fresh > 0 else []):
            self._feed(str(line), now)
        self.seen = total
        stage = str(prog.get("stage") or "").lower()
        if "инструмент" in stage:
            self._advance("tools", now)
        if prog.get("ready"):
            self._advance("ready", now)
            self.failed = ""
            self.finished_at = self.finished_at or now
        elif prog.get("error") and not prog.get("starting"):
            self.failed = str(prog["error"])
            self.finished_at = self.finished_at or now
        elif "подключаюсь" in stage and self.step < INDEX["download"] and now - (self.t0 or now) > QUIET_SEC:
            self._advance("download", now)           # uvx/npx молчит, пока скачивает: так ведёт себя первый запуск
        self.indeterminate = KEYS[self.step] == "download" and not (self.resolved or self.started)
        self._recalc(now)
        return self

    # ---- шкала ----
    def _recalc(self, now):
        key, _label, _icon, lo, hi = STEPS[self.step]
        if key == "ready":
            self.percent = 100.0
            return
        if self.failed:
            return                                    # при ошибке шкала замирает там, где остановилась
        t = max(0.0, now - self.step_since.get(self.step, now))
        frac = 1.0 - math.exp(-t / CREEP[key])        # плавно, без рывков, но никогда не 100%
        if key == "download" and (self.resolved or self.started):
            want = max(self.resolved, self.started + 1, 1)
            frac = max(frac * 0.5, (self.done + 0.5 * max(0, self.started - self.done)) / want)
        frac = min(0.96, frac)
        self.percent = max(self.percent, lo + (hi - lo) * frac)

    # ---- подписи ----
    def label(self, i=None):
        return STEPS[self.step if i is None else i][1]

    def detail(self, tools=0):
        """Короткая строка под шкалой: что именно сейчас происходит."""
        key = KEYS[self.step]
        if self.failed:
            return self.failed
        if key == "prepare":
            return f"Запускаю {self.launcher}" if self.launcher else "Запускаю сервер"
        if key == "download":
            if self.current and self.resolved:
                return f"{self.current} — {self.done} из {self.resolved}"
            if self.current:
                return self.current
            if self.package:
                return f"Скачиваю {self.package}"
            return "Первый запуск: скачиваю пакеты, это займёт минуту-две"
        if key == "install":
            n = self.resolved or self.started
            return f"Устанавливаю {n} {_plural(n, 'пакет', 'пакета', 'пакетов')}" if n else "Устанавливаю пакеты"
        if key == "start":
            return "Жду, пока сервер ответит"
        if key == "tools":
            return "Получаю список инструментов"
        return f"Инструментов: {tools}" if tools else "Агент готов к работе"

    def state(self, i):
        """Состояние этапа i для рисования: done, active, error или todo."""
        if i < self.step or (i == self.step and KEYS[i] == "ready"):
            return "done"
        if i == self.step:
            return "error" if self.failed else "active"
        return "todo"
