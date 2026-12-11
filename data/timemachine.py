"""«Машина времени рабочего дня» (локально и приватно):
- помнит открытые окна, документы, вкладки и папки без видеозаписи экрана;
- всё хранится локально и зашифровано (SQLite + Fernet + DPAPI в data/storage.py);
- исключает менеджеры паролей, инкогнито и банковские окна;
- отвечает на вопросы («что я вчера открывал по учёбе?», «где я видел про Python?»)
  и восстанавливает рабочие окна («верни окна, которые были до обеда»)."""
import os
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta

from core.fileindex import stem, tokens
from data import screenmem

DEFAULT_RETENTION_DAYS = 7
SNAPSHOT_INTERVAL_SEC = 180      # снимок набора открытых окон раз в 3 минуты (только если состав изменился)
MAX_SNAPSHOT_WINDOWS = 22

# Красивые названия популярных программ Windows
APP_LABELS = {
    "chrome.exe": "Google Chrome",
    "msedge.exe": "Microsoft Edge",
    "yandex.exe": "Яндекс Браузер",
    "browser.exe": "Яндекс Браузер",
    "firefox.exe": "Firefox",
    "opera.exe": "Opera",
    "brave.exe": "Brave",
    "code.exe": "VS Code",
    "pycharm64.exe": "PyCharm",
    "idea64.exe": "IntelliJ IDEA",
    "telegram.exe": "Telegram",
    "max.exe": "MAX",
    "discord.exe": "Discord",
    "explorer.exe": "Проводник",
    "winword.exe": "Word",
    "excel.exe": "Excel",
    "powerpnt.exe": "PowerPoint",
    "notepad.exe": "Блокнот",
    "notepad++.exe": "Notepad++",
    "obsidian.exe": "Obsidian",
    "figma.exe": "Figma",
    "photoshop.exe": "Photoshop",
    "spotify.exe": "Spotify",
    "vlc.exe": "VLC",
    "steam.exe": "Steam",
    "windowsterminal.exe": "Терминал",
    "wt.exe": "Терминал",
}

# Системные и опасные исполняемые файлы, которые никогда не перезапускаем при восстановлении снимка
UNSAFE_RESTORE_EXES = {
    "cmd.exe", "powershell.exe", "pwsh.exe", "regedit.exe", "taskmgr.exe", "mmc.exe",
    "msiexec.exe", "rundll32.exe", "wscript.exe", "cscript.exe", "mshta.exe",
    "schtasks.exe", "diskpart.exe", "format.com", "shutdown.exe", "mico.exe",
    "python.exe", "pythonw.exe", "conhost.exe", "svchost.exe", "dwm.exe",
}

# Синонимы для поиска по ленте рабочего дня
SEARCH_ALIASES = {
    "браузер": ("chrome", "edge", "yandex", "firefox", "opera", "brave"),
    "код": ("code", "vscode", "pycharm", "idea", "visual studio"),
    "телеграм": ("telegram",),
    "проводник": ("explorer", "проводник"),
    "ворд": ("winword", "word", "docx"),
    "эксель": ("excel", "xlsx"),
    "презентац": ("powerpnt", "powerpoint", "pptx"),
    "учеб": ("учеб", "лекц", "курс", "диплом", "реферат", "конспект", "домашк", "pdf", "word", "notion", "obsidian"),
}

_OPEN_UI_RE = re.compile(
    r"^(?:(?:открой|покажи|запусти)\s+)?машин\w*\s+времени(?:\s+рабочего\s+дня)?\W*$",
    re.IGNORECASE,
)
_SNAP_NOW_RE = re.compile(
    r"^(?:сохрани|сделай|запомни)\s+(?:снимок|точку)\s+(?:машины\s+времени|рабочего\s+дня|текущих\s+окон)\W*$",
    re.IGNORECASE,
)
_CLEAR_RE = re.compile(
    r"^(?:очисти|удали|сотри|забудь)\s+(?:историю\s+)?машин\w*\s+времени(?:\s+рабочего\s+дня)?\W*$",
    re.IGNORECASE,
)
_RESTORE_RE = re.compile(
    r"^(?:верни|восстанови|открой\s+обратно)\s+(?:все\s+)?(?:мои\s+)?(?:рабочие\s+|открытые\s+|вчерашние\s+)?"
    r"(?:окна|программы|сессию|всё|все)\s*,?\s*(?:котор\w+\s+был\w+\s+(?:открыт\w+\s+)?)?(.*)$",
    re.IGNORECASE,
)
_SUMMARY_RE = re.compile(
    r"^(?:что\s+я\s+(?:сегодня|вчера|позавчера|утром|днём|днем|вечером|до\s+обеда|после\s+обеда|за\s+неделю)\s+"
    r"(?:открывал\w*|делал\w*|смотрел\w*|работал\w*)"
    r"|история\s+(?:рабочего\s+дня|моих\s+окон|активности)"
    r"|какие\s+(?:окна|программы|папки|документы)\s+я\s+открывал\w*.*)$",
    re.IGNORECASE,
)
_SEARCH_RE = re.compile(
    r"^(?:что|где|когда|какую|какие)\s+(?:я\s+)?(?:(?:сегодня|вчера|позавчера|утром|вечером|на\s+прошлой\s+неделе|недавно)\s+)?"
    r"(?:открывал\w*|смотрел\w*|работал\w*|видел\w*)\s+(?:(?:по|про|о|об|с|в)\s+)?(.+)$"
    r"|^(?:найди|поищи)\s+в\s+(?:машине\s+времени|истории\s+(?:рабочего\s+дня|окон))\s+(?:(?:про|по|о|об)\s+)?(.+)$",
    re.IGNORECASE,
)
_STOP_WORDS = {
    "что", "где", "когда", "какой", "какую", "какие", "я", "сегодня", "вчера", "позавчера",
    "утром", "днем", "днём", "вечером", "до", "после", "обеда", "открывал", "открывала",
    "делал", "делала", "видел", "видела", "смотрел", "смотрела", "работал", "работала",
    "назад", "час", "часа", "часов", "минут", "неделю", "последнюю", "про", "по", "об", "на",
    "в", "за", "из", "окна", "программы", "файлы", "документы", "папки", "папку",
}


def app_label(proc_name):
    p = str(proc_name or "").strip().lower()
    if p in APP_LABELS:
        return APP_LABELS[p]
    base = os.path.splitext(os.path.basename(p))[0]
    return base.capitalize() if base else "Приложение"


def is_private(process, title, cfg=None):
    """True — окно приватное (пароли, инкогнито, банк, Mico), его НЕ сохраняем."""
    proc = str(process or "").strip().lower()
    ttl = str(title or "").strip()
    if not proc or proc in ("mico.exe", "python.exe", "pythonw.exe"):
        return True
    if proc in screenmem.EXCLUDED_APPS:
        return True
    if screenmem.EXCLUDED_TITLE.search(ttl):
        return True
    if cfg:
        bprocs = [str(x).lower() for x in (cfg.get("block_processes") or ()) if x]
        btitles = [str(x).lower() for x in (cfg.get("block_titles") or ()) if x]
        if any(x in proc for x in bprocs):
            return True
        tl = ttl.lower()
        if any(x in tl for x in btitles):
            return True
    return False


def parse_period(query, now=None):
    """Разбирает время из русской фразы → (t0, t1, target_ts, человеческая_подпись)."""
    now = float(time.time() if now is None else now)
    q = " ".join(str(query or "").lower().replace("ё", "е").split())
    dt_now = datetime.fromtimestamp(now)
    day_start = dt_now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_label = "сегодня"

    if "позавчера" in q:
        day_start = day_start - timedelta(days=2)
        day_label = "позавчера"
    elif "вчера" in q:
        day_start = day_start - timedelta(days=1)
        day_label = "вчера"

    # Относительное время: «час назад», «2 часа назад», «30 минут назад»
    m_rel = re.search(r"(?:(\d+)\s*)?(полчаса|час\w*|мин\w*)\s+назад", q)
    if m_rel:
        unit = m_rel.group(2)
        if unit == "полчаса":
            delta = 1800
            lbl = "полчаса назад"
        else:
            n = int(m_rel.group(1) or 1)
            delta = n * (60 if unit.startswith("мин") else 3600)
            lbl = f"{n} {'мин' if unit.startswith('мин') else 'ч'} назад"
        target = max(0.0, now - delta)
        return target - 1800, min(now, target + 1800), target, lbl

    # Точное время: «на 14:30», «в 11:00», «в 15 часов»
    m_clock = re.search(r"(?:в|на|около)\s+(\d{1,2})(?::(\d{2})|\s+час\w*)", q)
    if m_clock:
        hh = min(23, int(m_clock.group(1)))
        mm = min(59, int(m_clock.group(2) or 0))
        target_dt = day_start.replace(hour=hh, minute=mm)
        if day_label == "сегодня" and target_dt.timestamp() > now + 600:
            # Если сейчас 11:00, а просят «в 19:00» — вероятно, имели в виду вчерашний вечер
            target_dt = target_dt - timedelta(days=1)
            day_label = "вчера"
        target = target_dt.timestamp()
        return target - 2700, min(now, target + 2700), target, f"{day_label} около {hh:02d}:{mm:02d}"

    # Периоды дня
    if "до обеда" in q:
        t0 = day_start.replace(hour=7).timestamp()
        t1 = day_start.replace(hour=13, minute=15).timestamp()
        return t0, min(now, t1) if day_label == "сегодня" else t1, min(now, t1) if day_label == "сегодня" else t1, f"{day_label} до обеда"
    if "после обеда" in q:
        t0 = day_start.replace(hour=13).timestamp()
        t1 = day_start.replace(hour=18, minute=30).timestamp()
        return t0, min(now, t1) if day_label == "сегодня" else t1, (t0 + min(now, t1)) / 2, f"{day_label} после обеда"
    if "утром" in q or "утро" in q:
        t0 = day_start.replace(hour=6).timestamp()
        t1 = day_start.replace(hour=12).timestamp()
        return t0, min(now, t1) if day_label == "сегодня" else t1, (t0 + min(now, t1)) / 2, f"{day_label} утром"
    if "днем" in q:
        t0 = day_start.replace(hour=12).timestamp()
        t1 = day_start.replace(hour=17, minute=30).timestamp()
        return t0, min(now, t1) if day_label == "сегодня" else t1, (t0 + min(now, t1)) / 2, f"{day_label} днём"
    if "вечером" in q or "вечер" in q:
        t0 = day_start.replace(hour=17, minute=30).timestamp()
        t1 = (day_start + timedelta(days=1)).timestamp()
        return t0, min(now, t1) if day_label == "сегодня" else t1, min(now, t1) if day_label == "сегодня" else t1 - 3600, f"{day_label} вечером"
    if re.search(r"недел", q):
        return now - 7 * 86400, now, now - 3600, "за последние 7 дней"

    # Целый день (сегодня / вчера / позавчера)
    t0 = day_start.timestamp()
    t1 = now if day_label == "сегодня" else (day_start + timedelta(days=1)).timestamp()
    return t0, t1, t1, day_label


def parse_command(ql):
    """Распознаёт команды Машины времени → dict или None."""
    s = " ".join(str(ql or "").strip(" .!?").split())
    if not s or len(s) > 140:
        return None
    if _OPEN_UI_RE.match(s):
        return {"kind": "open_ui"}
    if _SNAP_NOW_RE.match(s):
        return {"kind": "snapshot_now"}
    if _CLEAR_RE.match(s):
        return {"kind": "clear"}
    m = _RESTORE_RE.match(s)
    if m:
        rest = (m.group(1) or "").strip()
        # Отсекаем чужие команды вроде «верни файлы обратно» (это sorter)
        if rest.lower().startswith(("обратно", "на место")) and not re.search(r"окн|программ|сесси", s, re.I):
            return None
        return {"kind": "restore", "period": rest or s}
    m = _SEARCH_RE.match(s)
    if m:
        raw_q = (m.group(1) or m.group(2) or "").strip()
        # Проверяем, есть ли реальная тема поиска, помимо слов времени
        q_words = [w for w in re.findall(r"[a-zа-яё0-9]+", raw_q.lower().replace("ё", "е")) if w not in _STOP_WORDS]
        if q_words:
            return {"kind": "search", "query": raw_q, "period": s}
    if _SUMMARY_RE.match(s):
        return {"kind": "summary", "period": s}
    return None


def _explorer_folders_by_hwnd():
    """Быстро сопоставляет HWND открытых окон Проводника с реальными путями папок на диске."""
    out = {}
    if os.name != "nt":
        return out
    try:
        import pythoncom
        import win32com.client
        from urllib.parse import unquote, urlparse
        pythoncom.CoInitialize()
        try:
            shell = win32com.client.Dispatch("Shell.Application")
            for w in shell.Windows():
                try:
                    hwnd = int(w.HWND)
                    url = str(w.LocationURL or "")
                    if url.lower().startswith("file:///"):
                        path = unquote(urlparse(url).path).lstrip("/").replace("/", "\\")
                        if os.path.isdir(path):
                            out[hwnd] = path
                except Exception:
                    continue
        finally:
            pythoncom.CoUninitialize()
    except Exception:
        pass
    return out


def capture_workspace(cfg=None):
    """Снимок открытых пользовательских окон без скриншотов и без приватных окон."""
    if os.name != "nt":
        return []
    try:
        from win import windowmgr
        wins = windowmgr._visible_windows()
    except Exception:
        return []
    if not wins:
        return []
    has_explorer = any(w.get("proc") == "explorer.exe" for w in wins)
    exp_folders = _explorer_folders_by_hwnd() if has_explorer else {}
    out = []
    seen = set()
    for w in wins:
        proc = str(w.get("proc") or "").lower()
        title = str(w.get("title") or "").strip()
        if is_private(proc, title, cfg):
            continue
        folder = exp_folders.get(w.get("hwnd"), "") if proc == "explorer.exe" else ""
        key = (proc, folder or title[:100])
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "proc": proc,
            "app": app_label(proc),
            "title": title[:160],
            "exe": str(w.get("exe") or "")[:260],
            "folder": folder[:260],
        })
        if len(out) >= MAX_SNAPSHOT_WINDOWS:
            break
    return out


def _snapshot_sig(windows):
    return tuple(sorted((w.get("proc", ""), (w.get("folder") or w.get("title", ""))[:80]) for w in (windows or ())))


class WorkdayRecorder:
    """Фоновый лёгкий сборщик снимков рабочего дня (без нагрузки на UI и без видео)."""

    def __init__(self, store, cfg, pause_fn=None):
        self.store = store
        self.cfg = cfg
        self._pause_fn = pause_fn
        self._last_sig = None
        self._last_purge = 0.0
        self._busy = False
        self._lock = threading.Lock()

    def enabled(self):
        if not self.cfg.get("timemachine_on", True):
            return False
        if self._pause_fn is not None:
            try:
                if self._pause_fn():
                    return False
            except Exception:
                pass
        return True

    def take_snapshot(self, force=False, now=None):
        """Делает снимок открытых окон и сохраняет его в зашифрованную БД (если состав окон изменился)."""
        if not force and not self.enabled():
            return None
        wins = capture_workspace(self.cfg)
        if not wins:
            return None
        sig = _snapshot_sig(wins)
        if not force and sig == self._last_sig:
            return None
        ts = int(now if now is not None else time.time())
        self.store.add_workday_snapshot(ts, wins)
        self._last_sig = sig
        # Раз в час тихо чистим снимки старше retention_days
        if ts - self._last_purge >= 3600:
            self._last_purge = ts
            days = max(1, int(self.cfg.get("timemachine_days", DEFAULT_RETENTION_DAYS)))
            self.store.purge_workday_snapshots(ts - days * 86400)
        return {"ts": ts, "windows": wins}

    def tick_async(self):
        if not self.enabled():
            return
        with self._lock:
            if self._busy:
                return
            self._busy = True

        def work():
            try:
                self.take_snapshot(force=False)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._busy = False

        threading.Thread(target=work, daemon=True).start()


def _fmt_time(ts):
    return time.strftime("%H:%M", time.localtime(ts))


def _fmt_day_time(ts, now=None):
    now = time.time() if now is None else now
    d_now = datetime.fromtimestamp(now).date()
    d_ts = datetime.fromtimestamp(ts).date()
    if d_ts == d_now:
        return _fmt_time(ts)
    if d_ts == d_now - timedelta(days=1):
        return "вчера " + _fmt_time(ts)
    return time.strftime("%d.%m %H:%M", time.localtime(ts))


def _fmt_mins(sec):
    m = int(round(sec / 60.0))
    if m < 1:
        return "< 1 мин"
    h, rm = divmod(m, 60)
    return f"{h} ч {rm} мин" if h else f"{rm} мин"


def summarize_period(store, t0, t1, label="сегодня"):
    """Собирает понятную сводку рабочего дня по локальной истории окон и снимкам."""
    events = store.between(t0, t1)
    snaps = store.workday_snapshots_between(t0, t1)
    by_app = {}
    recent_titles = []
    seen_titles = set()
    for s, e, proc, title in events:
        if not proc or title == "[скрыто]":
            continue
        dur = max(0, min(e, t1) - max(s, t0))
        lbl = app_label(proc)
        by_app[lbl] = by_app.get(lbl, 0) + dur
        t_clean = (title or "").strip()
        if t_clean and (lbl, t_clean[:70]) not in seen_titles:
            seen_titles.add((lbl, t_clean[:70]))
            recent_titles.append((e, lbl, t_clean[:90]))

    # Если Tracker ещё мало записал, дополняем данными из снимков
    folders = []
    seen_f = set()
    for sn in snaps:
        for w in sn["windows"]:
            if w.get("folder") and w["folder"] not in seen_f:
                seen_f.add(w["folder"])
                folders.append((sn["ts"], w["folder"]))
            lbl = w.get("app") or app_label(w.get("proc"))
            by_app.setdefault(lbl, 60)

    if not by_app and not snaps:
        return f"За период «{label}» записей в Машине времени пока нет 🕰 Как только поработаешь в программах, я запомню окна локально."

    lines = [f"Машина времени — {label}:"]
    top_apps = sorted(by_app.items(), key=lambda kv: -kv[1])[:6]
    if top_apps:
        lines.append("\nГлавные программы:")
        for lbl, sec in top_apps:
            lines.append(f"• {lbl} — {_fmt_mins(sec)}")

    if recent_titles:
        lines.append("\nПоследние окна и документы:")
        for ts, lbl, ttl in sorted(recent_titles, key=lambda x: -x[0])[:6]:
            lines.append(f"• {_fmt_time(ts)} · {lbl}: {ttl}")

    if folders:
        lines.append("\nОткрытые папки:")
        for ts, fpath in folders[-4:]:
            lines.append(f"• {_fmt_time(ts)} · {fpath}")

    if snaps:
        lines.append(f"\nСохранено снимков рабочего стола: {len(snaps)}. Скажи «верни окна {label}» или «открой машину времени».")
    return "\n".join(lines)


def _expand_query_stems(query):
    raw_words = [w for w in re.findall(r"[a-zа-яё0-9]+", str(query or "").lower().replace("ё", "е"))
                 if w not in _STOP_WORDS and len(w) >= 2]
    expanded = set()
    for w in raw_words:
        expanded.add(w)
        expanded.add(stem(w))
        for prefix, syns in SEARCH_ALIASES.items():
            if w.startswith(prefix):
                for syn in syns:
                    expanded.add(syn)
                    expanded.add(stem(syn))
    return expanded


def search_timeline(store, query, t0=None, t1=None, now=None, limit=8):
    """Ищет по окнам, документам и папкам в локальной Машине времени."""
    now = float(time.time() if now is None else now)
    if t0 is None or t1 is None:
        t0, t1, _target, _lbl = parse_period(query, now=now)
        # Если в запросе не указан конкретный день — ищем за последние 7 дней
        q_low = str(query or "").lower().replace("ё", "е")
        if not any(w in q_low for w in ("сегодня", "вчера", "позавчера", "утром", "вечером", "до обеда", "после обеда", "назад")):
            t0, t1 = now - DEFAULT_RETENTION_DAYS * 86400, now

    stems = _expand_query_stems(query)
    if not stems:
        return []

    hits = []
    seen = set()

    def _score_text(hay):
        hl = hay.lower().replace("ё", "е")
        words = re.findall(r"[a-zа-я0-9]+", hl)
        word_stems = {stem(w) for w in words} | set(words)
        score = 0
        for st in stems:
            if st in word_stems or (len(st) >= 4 and st in hl):
                score += 1
        return score

    for s, e, proc, title in store.between(t0, t1):
        if not proc or title == "[скрыто]":
            continue
        lbl = app_label(proc)
        sc = _score_text(f"{lbl} {proc} {title}")
        if sc > 0:
            key = (lbl, title[:70])
            if key not in seen:
                seen.add(key)
                hits.append({"score": sc, "ts": int(e), "app": lbl, "proc": proc,
                             "title": title, "folder": "", "exe": ""})

    for sn in store.workday_snapshots_between(t0, t1):
        for w in sn["windows"]:
            lbl = w.get("app") or app_label(w.get("proc"))
            ttl = w.get("title") or ""
            fld = w.get("folder") or ""
            sc = _score_text(f"{lbl} {w.get('proc', '')} {ttl} {fld}")
            if sc > 0:
                key = (lbl, (fld or ttl)[:70])
                if key not in seen:
                    seen.add(key)
                    hits.append({"score": sc, "ts": int(sn["ts"]), "app": lbl, "proc": w.get("proc", ""),
                                 "title": ttl, "folder": fld, "exe": w.get("exe", "")})

    hits.sort(key=lambda h: (-h["score"], -h["ts"]))
    return hits[:limit]


def format_search_hits(hits, query, now=None):
    if not hits:
        return f"В Машине времени ничего не нашлось по запросу «{query}» 🤔"
    lines = [f"Нашёл в Машине времени ({len(hits)}):"]
    for h in hits:
        extra = f" · {h['folder']}" if h.get("folder") else ""
        lines.append(f"• {_fmt_day_time(h['ts'], now)} — {h['app']}: {h['title'][:95]}{extra}")
    return "\n".join(lines)


def find_snapshot(store, t0, t1, target_ts=None):
    """Находит ближайший к target_ts снимок рабочего стола в интервале [t0, t1]."""
    snaps = store.workday_snapshots_between(t0, t1)
    if not snaps:
        return None
    if target_ts is None:
        return snaps[-1]
    return min(snaps, key=lambda sn: abs(sn["ts"] - target_ts))


def describe_snapshot(snap, now=None):
    if not snap or not snap.get("windows"):
        return "пустой снимок"
    names = []
    for w in snap["windows"]:
        lbl = w.get("app") or app_label(w.get("proc"))
        if lbl not in names:
            names.append(lbl)
    joined = ", ".join(names[:6]) + (f" и ещё {len(names) - 6}" if len(names) > 6 else "")
    return f"{_fmt_day_time(snap['ts'], now)} ({len(snap['windows'])} окон: {joined})"


def is_safe_to_launch(exe_path):
    """Разрешает повторно запускать только существующие пользовательские .exe (никаких cmd/powershell/системных утилит)."""
    if not exe_path or not isinstance(exe_path, str):
        return False
    base = os.path.basename(exe_path).lower()
    if not base.endswith(".exe") or base in UNSAFE_RESTORE_EXES:
        return False
    return os.path.isfile(exe_path)


def restore_snapshot(snap):
    """Восстанавливает окна из снимка: поднимает уже открытые, открывает сохранённые папки и запускает закрытые программы."""
    if not snap or not snap.get("windows"):
        return False, "В этом снимке нет окон для восстановления 🤔"
    windows = snap["windows"]
    opened = 0
    raised = 0
    skipped = 0

    running = []
    try:
        from win import windowmgr
        running = windowmgr._visible_windows()
    except Exception:
        running = []

    running_by_proc = {}
    for rw in running:
        running_by_proc.setdefault(str(rw.get("proc") or "").lower(), []).append(rw)

    launched_exes = set()
    opened_folders = set()

    for w in windows:
        proc = str(w.get("proc") or "").lower()
        folder = str(w.get("folder") or "").strip()
        exe = str(w.get("exe") or "").strip()

        # 1. Папки Проводника
        if folder and os.path.isdir(folder):
            if folder.lower() not in opened_folders:
                try:
                    os.startfile(folder)
                    opened_folders.add(folder.lower())
                    opened += 1
                except Exception:
                    skipped += 1
            continue

        # 2. Если программа уже открыта — просто поднимаем её окно
        if proc in running_by_proc and running_by_proc[proc]:
            try:
                import win32con, win32gui
                hwnd = running_by_proc[proc][0]["hwnd"]
                if win32gui.IsIconic(hwnd):
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
                raised += 1
            except Exception:
                pass
            continue

        # 3. Запускаем закрытую безопасную программу
        if is_safe_to_launch(exe) and exe.lower() not in launched_exes:
            try:
                subprocess.Popen([exe], close_fds=True)
                launched_exes.add(exe.lower())
                opened += 1
            except Exception:
                skipped += 1
        else:
            skipped += 1

    parts = []
    if opened:
        parts.append(f"запустил: {opened}")
    if raised:
        parts.append(f"вернул на экран: {raised}")
    if not parts:
        return False, "Не удалось восстановить окна из этого снимка (программы недоступны) 🤔"
    return True, f"Восстановил рабочую сессию ({', '.join(parts)}) 🕰"
