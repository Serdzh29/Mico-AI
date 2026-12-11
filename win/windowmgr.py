"""Умная работа с окнами и рабочим пространством Windows 11:
- тайловая раскладка окон фразой (слева, справа, сверху, снизу, центр, рядом с программой, второй монитор);
- закрепление окна поверх всех (Always on Top) и «закрой всё кроме X» (с подтверждением);
- именованные «Сцены окон» («сохрани сцену учёба», «режим учёбы», «режим игры», «режим работы», «режим монтажа»);
- режим фокуса с мягким контролем отвлечений (YouTube, игры, соцсети) на заданное время.

Чистая логика отделена от вызовов Win32, чтобы всё покрывалось автотестами без GUI."""
import os
import re
import subprocess
import time

SKIP_PROCS = {
    "explorer.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe",
    "textinputhost.exe", "applicationframehost.exe", "systemsettings.exe", "runtimebroker.exe",
    "sihost.exe", "taskmgr.exe", "lockapp.exe", "mico.exe", "python.exe", "pythonw.exe",
}

# Псевдонимы популярных программ для «рядом с ...» и «закрой всё кроме ...»
APP_ALIASES = {
    "браузер": ("msedge.exe", "chrome.exe", "browser.exe", "firefox.exe", "opera.exe", "brave.exe"),
    "яндекс": ("browser.exe",),
    "хром": ("chrome.exe",), "chrome": ("chrome.exe",),
    "эдж": ("msedge.exe",), "edge": ("msedge.exe",),
    "телеграм": ("telegram.exe",), "телеграмм": ("telegram.exe",), "telegram": ("telegram.exe",), "тг": ("telegram.exe",),
    "max": ("max.exe",), "макс": ("max.exe",),
    "дискорд": ("discord.exe",), "discord": ("discord.exe",),
    "блокнот": ("notepad.exe",), "notepad": ("notepad.exe",),
    "ворд": ("winword.exe",), "word": ("winword.exe",),
    "эксель": ("excel.exe",), "excel": ("excel.exe",),
    "код": ("code.exe",), "vscode": ("code.exe",), "vs code": ("code.exe",),
    "проводник": ("explorer.exe",),
    "спотифай": ("spotify.exe",), "spotify": ("spotify.exe",),
    "стим": ("steam.exe",), "steam": ("steam.exe",),
}

# Отвлечения в режиме фокуса (игры, соцсети, короткие видео)
DISTRACT_PROCS = {
    "steam.exe", "epicgameslauncher.exe", "cs2.exe", "dota2.exe", "valorant.exe", "gta5.exe",
    "minecraft.exe", "javaw.exe", "robloxplayerbeta.exe", "genshinimpact.exe",
    "telegram.exe", "discord.exe", "max.exe", "whatsapp.exe",
}
DISTRACT_TITLES = (
    "youtube", "tiktok", "twitch", "вконтакте", "vk.com", "reddit", "shorts", "reels", "пикабу", "pikabu",
)

# Встроенные пресеты сцен (если пользователь не сохранил свою с таким же именем)
SCENE_PRESETS = {
    "учёба": {"aliases": ("учеба", "учёбы", "учебы", "учиться"), "dnd": True, "tile_top2": True,
              "label": "Учёба", "desc": "разложил два рабочих окна рядом и включил «Не беспокоить»"},
    "работа": {"aliases": ("работы", "работать", "рабочий"), "dnd": True, "tile_top2": True,
               "label": "Работа", "desc": "разложил рабочие окна рядом и включил «Не беспокоить»"},
    "игры": {"aliases": ("игра", "игры", "игровой", "гейминг"), "dnd": True, "power": "performance",
             "label": "Игры", "desc": "включил «Не беспокоить» и режим высокой производительности"},
    "монтаж": {"aliases": ("монтажа", "видеомонтаж", "редактирование"), "dnd": True, "power": "performance",
               "tile_top2": True, "label": "Монтаж",
               "desc": "включил высокую производительность, «Не беспокоить» и разложил окна рядом"},
}


# ============================ Разбор команд ============================
_TILE_RE = re.compile(
    r"^(?:поставь|перемести|прижми|размести|сдвинь|окно|сделай)?\s*(?:это\s+|текущее\s+|активное\s+)?(?:окно\s+)?"
    r"(?:на\s+)?(?P<side>слева|влево|налево|левую\s+половину|справа|вправо|направо|правую\s+половину|"
    r"сверху|вверх|наверх|верхнюю\s+половину|снизу|вниз|нижнюю\s+половину|по\s+центру|в\s+центр)\W*$",
    re.IGNORECASE,
)
_BESIDE_RE = re.compile(
    r"^(?:поставь|размести|покажи)?\s*(?:(?:это|текущее|активное)\s+)?(?:окно\s+)?рядом\s+с(?:о)?\s+(?P<target>.+?)\W*$",
    re.IGNORECASE,
)
_MONITOR_RE = re.compile(
    r"^(?:перекинь|перемести|перенеси|отправь|передвинь)\s+(?:(?:это|текущее|активное)\s+)?(?:окно\s+)?"
    r"на\s+(?:второй|другой|следующий|соседний)\s+(?:монитор|экран)\W*$",
    re.IGNORECASE,
)
_TOPMOST_ON = re.compile(
    r"^(?:держи|закрепи|поставь|сделай)\s+(?:(?:это|текущее|активное)\s+)?(?:окно\s+)?(?:всегда\s+)?поверх(?:\s+всех(?:\s+окон)?)?\W*$",
    re.IGNORECASE,
)
_TOPMOST_OFF = re.compile(
    r"^(?:открепи\s+(?:(?:это|текущее|активное)\s+)?окно|убери\s+(?:(?:это|текущее|активное)\s+)?(?:окно\s+)?(?:из\s+)?поверх(?:\s+всех)?|не\s+держи\s+(?:окно\s+)?поверх)\W*$",
    re.IGNORECASE,
)
_CLOSE_EXCEPT = re.compile(
    r"^закрой\s+вс[её](?:\s+окна|\s+программы)?\s+кроме\s+(?P<keep>.+?)\W*$",
    re.IGNORECASE,
)
_SCENE_SAVE = re.compile(
    r"^(?:сохрани|запомни)\s+(?:сцену|режим(?:\s+окон)?)\s+(?P<name>.+?)\W*$",
    re.IGNORECASE,
)
_SCENE_OPEN = re.compile(
    r"^(?:(?:включи|открой|запусти|активируй)\s+)?(?:режим|сцену)\s+(?P<name>уч[её]б\w*|работ\w*|игр\w*|монтаж\w*|.+?)\W*$",
    re.IGNORECASE,
)
_SCENE_LIST = re.compile(r"^(?:какие|покажи|список)\s+(?:есть\s+)?сцен\w*(?:\s+окон)?\W*$", re.IGNORECASE)
_SCENE_DEL = re.compile(r"^удали\s+сцену\s+(?P<name>.+?)\W*$", re.IGNORECASE)

_FOCUS_ON = re.compile(
    r"^(?:(?:включи|запусти|начни)\s+)?(?:режим\s+)?фокус(?:а)?(?:\s+на\s+(?P<dur>\d+)\s*(?P<unit>мин\w*|час\w*|ч\b))?\W*$",
    re.IGNORECASE,
)
_FOCUS_OFF = re.compile(r"^(?:выключи|отключи|останови|заверши|хватит)\s+(?:режим\s+)?фокус(?:а)?\W*$", re.IGNORECASE)
_FOCUS_STATUS = re.compile(r"^(?:статус\s+фокуса|сколько\s+осталось\s+фокуса)\W*$", re.IGNORECASE)


def parse_command(ql):
    """Разбирает фразу управления окнами/сценами/фокусом → dict или None."""
    s = " ".join(str(ql or "").strip().split())
    if not s:
        return None
    m = _FOCUS_OFF.match(s)
    if m:
        return {"kind": "focus_off"}
    m = _FOCUS_STATUS.match(s)
    if m:
        return {"kind": "focus_status"}
    m = _FOCUS_ON.match(s)
    if m:
        mins = 25
        if m.group("dur"):
            n = int(m.group("dur"))
            unit = (m.group("unit") or "мин").lower()
            mins = n * 60 if unit.startswith(("час", "ч")) else n
        return {"kind": "focus_on", "minutes": max(1, min(240, mins))}
    m = _TOPMOST_ON.match(s)
    if m:
        return {"kind": "topmost", "on": True}
    m = _TOPMOST_OFF.match(s)
    if m:
        return {"kind": "topmost", "on": False}
    m = _MONITOR_RE.match(s)
    if m:
        return {"kind": "next_monitor"}
    m = _BESIDE_RE.match(s)
    if m:
        return {"kind": "beside", "target": m.group("target").strip()}
    m = _CLOSE_EXCEPT.match(s)
    if m:
        return {"kind": "close_except", "keep": m.group("keep").strip()}
    m = _TILE_RE.match(s)
    if m:
        raw = m.group("side").lower()
        side = ("left" if "лев" in raw else "right" if "прав" in raw
                else "top" if "верх" in raw else "bottom" if "низ" in raw or "нижн" in raw else "center")
        return {"kind": "tile", "side": side}
    m = _SCENE_LIST.match(s)
    if m:
        return {"kind": "scene_list"}
    m = _SCENE_DEL.match(s)
    if m:
        return {"kind": "scene_del", "name": m.group("name").strip().lower()}
    m = _SCENE_SAVE.match(s)
    if m:
        return {"kind": "scene_save", "name": m.group("name").strip().lower()}
    m = _SCENE_OPEN.match(s)
    if m:
        name = m.group("name").strip().lower().replace("ё", "е")
        explicit = bool(re.search(r"\bсцен\w*", s, re.IGNORECASE))
        # Не перехватываем системные режимы («режим сна», «режим не беспокоить», «режим производительности» и т.д.)
        if not explicit and re.search(r"\b(сна|не\s+беспоко|производительн|эконом|энергосб|сбалансир|тишин|фокус|агент|полет|полёт|самолет|ночн|свет|темн|планшет|разработ|инкогнит|ожидан)", name):
            return None
        return {"kind": "scene_open", "name": name, "explicit": explicit}
    return None


# ============================ Геометрия тайлинга ============================
def calc_tile_rect(work_area, side):
    """work_area: (left, top, right, bottom) → (x, y, w, h) для указанной стороны экрана."""
    l, t, r, b = work_area
    W, H = max(200, r - l), max(200, b - t)
    if side == "left":
        return (l, t, W // 2, H)
    if side == "right":
        return (l + W // 2, t, W - W // 2, H)
    if side == "top":
        return (l, t, W, H // 2)
    if side == "bottom":
        return (l, t + H // 2, W, H - H // 2)
    # center: аккуратные 76% × 82% по центру
    cw, ch = int(W * 0.76), int(H * 0.82)
    return (l + (W - cw) // 2, t + (H - ch) // 2, cw, ch)


def map_rect_to_monitor(rect, src_work, dst_work):
    """Переносит прямоугольник окна (l, t, r, b) на другой монитор с сохранением пропорций внутри dst_work."""
    rl, rt, rr, rb = rect
    sl, st, sr, sb = src_work
    dl, dt, dr, db = dst_work
    sw, sh = max(1, sr - sl), max(1, sb - st)
    dw, dh = max(200, dr - dl), max(200, db - dt)
    w = min(dw, max(320, int((rr - rl) * dw / sw)))
    h = min(dh, max(240, int((rb - rt) * dh / sh)))
    rel_x = max(0.0, min(1.0, (rl - sl) / sw))
    rel_y = max(0.0, min(1.0, (rt - st) / sh))
    nx = min(dr - w, max(dl, dl + int(rel_x * dw)))
    ny = min(db - h, max(dt, dt + int(rel_y * dh)))
    return (nx, ny, w, h)


def matches_app_query(query, proc, title):
    """Совпадает ли окно (proc, title) с названием программы из запроса пользователя."""
    q = " ".join(str(query or "").lower().replace("ё", "е").split()).strip("«»\"'.,!?")
    if not q:
        return False
    p = (proc or "").lower()
    t = (title or "").lower().replace("ё", "е")
    # Проверка псевдонимов и падежных корней («браузера» → «браузер», «телеграма» → «телеграм»)
    for key, procs in APP_ALIASES.items():
        if q == key or q.startswith(key) or (len(key) >= 4 and key.startswith(q[:max(4, len(q) - 1)])):
            if p in procs:
                return True
    stem = q[:-1] if len(q) >= 5 and q[-1] in "аеиуяы" else q
    return stem in p or stem in t


def resolve_preset(name):
    """Возвращает встроенный пресет сцены по имени или None."""
    n = (name or "").lower().replace("ё", "е").strip()
    for key, spec in SCENE_PRESETS.items():
        if n == key.replace("ё", "е") or n in spec["aliases"]:
            return key, spec
    return None, None


# ============================ Win32 операции с окнами ============================
def _list_monitors():
    import win32api
    out = []
    for hmon, _hdc, _rc in win32api.EnumDisplayMonitors():
        info = win32api.GetMonitorInfo(hmon)
        out.append(info["Work"])
    return out


def _window_work_area(hwnd):
    import win32api, win32con
    hmon = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
    return win32api.GetMonitorInfo(hmon)["Work"]


def _is_cloaked(hwnd):
    """Скрытые фоновые UWP-окна Windows 11 (Settings, Photos, Store), у которых IsWindowVisible == True."""
    try:
        import ctypes
        val = ctypes.c_int(0)
        hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            ctypes.c_void_p(hwnd), 14, ctypes.byref(val), ctypes.sizeof(val)
        )
        return hr == 0 and val.value != 0
    except Exception:
        return False


def _dwm_frame_margins(hwnd):
    """Невидимые тени-поля Windows 11 (обычно 7px слева/справа/снизу), чтобы окна вставали вплотную."""
    try:
        import ctypes
        from ctypes import wintypes
        import win32gui
        wr = win32gui.GetWindowRect(hwnd)
        ext = wintypes.RECT()
        hr = ctypes.windll.dwmapi.DwmGetWindowAttribute(
            ctypes.c_void_p(hwnd), 9, ctypes.byref(ext), ctypes.sizeof(ext)
        )
        if hr == 0:
            return (ext.left - wr[0], ext.top - wr[1], wr[2] - ext.right, wr[3] - ext.bottom)
    except Exception:
        pass
    return (0, 0, 0, 0)


def _move_window(hwnd, rect_xywh):
    """Перемещает окно в (x, y, w, h), предварительно снимая максимизацию и учитывая невидимые поля DWM."""
    import win32con, win32gui
    x, y, w, h = (int(v) for v in rect_xywh)
    try:
        if win32gui.IsZoomed(hwnd) or win32gui.IsIconic(hwnd):
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    except Exception:
        pass
    ml, mt, mr, mb = _dwm_frame_margins(hwnd)
    x -= ml
    y -= mt
    w += ml + mr
    h += mt + mb
    win32gui.SetWindowPos(
        hwnd, 0, x, y, max(160, w), max(120, h),
        win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW,
    )


def _enum_visible_hwnds():
    """Надёжный перебор видимых окон через ctypes user32.EnumWindows (64-битно безопасно, без сбоев pywin32)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    u.IsWindowVisible.argtypes = [wintypes.HWND]
    u.IsWindowVisible.restype = wintypes.BOOL
    u.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
    u.EnumWindows.restype = wintypes.BOOL
    hwnds = []

    @WNDENUMPROC
    def _cb(h, _lp):
        try:
            if u.IsWindowVisible(h):
                hwnds.append(int(h))
        except Exception:
            pass
        return True

    try:
        u.EnumWindows(_cb, 0)
    except Exception:
        pass
    return hwnds


def _visible_windows():
    """Все видимые пользовательские окна в Z-порядке: [{'hwnd', 'proc', 'exe', 'title', 'rect'}]."""
    import psutil, win32con, win32gui, win32process
    out = []
    my_pid = os.getpid()
    skip_classes = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow"}

    for hwnd in _enum_visible_hwnds():
        try:
            if win32gui.IsIconic(hwnd) or _is_cloaked(hwnd):
                continue
            title = (win32gui.GetWindowText(hwnd) or "").strip()
            if not title:
                continue
            cls = win32gui.GetClassName(hwnd) or ""
            if cls in skip_classes:
                continue
            ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            if ex & win32con.WS_EX_TOOLWINDOW:
                continue
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid == my_pid:
                continue
            p = psutil.Process(pid)
            proc = (p.name() or "").lower()
            if proc in SKIP_PROCS and not (proc == "explorer.exe" and cls == "CabinetWClass"):
                continue
            try:
                exe = p.exe() or ""
            except Exception:
                exe = ""
            rect = win32gui.GetWindowRect(hwnd)
            if rect[2] - rect[0] < 120 or rect[3] - rect[1] < 80:
                continue
            out.append({"hwnd": hwnd, "proc": proc, "exe": exe, "title": title, "rect": rect})
        except Exception:
            continue
    return out


def _resolve_hwnd(hwnd):
    """Проверяет переданный hwnd; если он пустой/системный/принадлежит Mico, берёт верхнее реальное окно пользователя."""
    try:
        import win32gui, win32process
        if hwnd and win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd) and not _is_cloaked(hwnd):
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            cls = win32gui.GetClassName(hwnd) or ""
            if pid != os.getpid() and cls not in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
                return int(hwnd)
    except Exception:
        pass
    wins = _visible_windows()
    return wins[0]["hwnd"] if wins else 0


def tile_window(hwnd, side):
    hwnd = _resolve_hwnd(hwnd)
    if not hwnd:
        return False, "Не вижу открытого окна для размещения 🤔 Открой нужную программу и повтори."
    work = _window_work_area(hwnd)
    _move_window(hwnd, calc_tile_rect(work, side))
    labels = {"left": "слева", "right": "справа", "top": "сверху", "bottom": "снизу", "center": "по центру"}
    return True, f"Поставил окно {labels.get(side, side)} 🪟"


def tile_beside(hwnd, target_query):
    wins = _visible_windows()
    hwnd = _resolve_hwnd(hwnd)
    other = next((w for w in wins if w["hwnd"] != hwnd and matches_app_query(target_query, w["proc"], w["title"])), None)
    if not other:
        other = next((w for w in wins if matches_app_query(target_query, w["proc"], w["title"])), None)
    if not other:
        return False, f"Не нашёл открытое окно «{target_query}» 🤔"
    cur = hwnd if hwnd and hwnd != other["hwnd"] else next((w["hwnd"] for w in wins if w["hwnd"] != other["hwnd"]), None)
    if not cur:
        return False, "Нет второго окна, чтобы поставить рядом 🤔"
    work = _window_work_area(cur)
    _move_window(cur, calc_tile_rect(work, "left"))
    _move_window(other["hwnd"], calc_tile_rect(work, "right"))
    return True, f"Разложил окно рядом с «{other['title'][:40]}» 🪟"


def move_to_next_monitor(hwnd):
    hwnd = _resolve_hwnd(hwnd)
    if not hwnd:
        return False, "Не вижу открытого окна для переноса 🤔"
    import win32gui
    mons = _list_monitors()
    if len(mons) < 2:
        return False, "Подключён только один монитор — переносить некуда 🖥"
    cur_work = _window_work_area(hwnd)
    try:
        idx = mons.index(cur_work)
    except ValueError:
        idx = 0
    dst_work = mons[(idx + 1) % len(mons)]
    rect = win32gui.GetWindowRect(hwnd)
    _move_window(hwnd, map_rect_to_monitor(rect, cur_work, dst_work))
    return True, f"Перекинул окно на монитор {(idx + 1) % len(mons) + 1} 🖥"


def set_topmost(hwnd, on=True):
    hwnd = _resolve_hwnd(hwnd)
    if not hwnd:
        return False, "Не вижу открытого окна 🤔"
    import win32con, win32gui
    flag = win32con.HWND_TOPMOST if on else win32con.HWND_NOTOPMOST
    win32gui.SetWindowPos(hwnd, flag, 0, 0, 0, 0,
                          win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW)
    return True, ("Закрепил окно поверх всех 📌" if on else "Открепил окно — теперь оно обычное 👌")


def plan_close_except(keep_query):
    """Список окон, которые будут закрыты, если оставить только keep_query."""
    wins = _visible_windows()
    return [w for w in wins if not matches_app_query(keep_query, w["proc"], w["title"])]


def close_windows(wins):
    from win import system as W
    closed = 0
    for w in wins:
        try:
            W.close_window(w["hwnd"])
            closed += 1
        except Exception:
            pass
    return closed


# ============================ Сцены окон ============================
def save_scene(cfg, name):
    wins = _visible_windows()[:8]
    if not wins:
        return False, "Не вижу открытых окон, чтобы сохранить сцену 🤔"
    scenes = cfg.setdefault("window_scenes", {})
    items = []
    for w in wins:
        l, t, r, b = w["rect"]
        items.append({"proc": w["proc"], "exe": w["exe"], "rect": [l, t, r - l, b - t]})
    scenes[name] = {"saved_at": time.time(), "windows": items}
    names = ", ".join(os.path.splitext(x["proc"])[0] for x in items[:5])
    return True, f"Сохранил сцену «{name}»: {names} ({len(items)} окон) 🗂"


def open_scene(cfg, name):
    """Открывает сохранённую пользователем сцену или встроенный пресет («учёба», «работа», «игры», «монтаж»)."""
    scenes = cfg.get("window_scenes") or {}
    if name in scenes:
        items = scenes[name].get("windows") or []
        opened, arranged = 0, 0
        wins = _visible_windows()
        by_proc = {}
        for w in wins:
            by_proc.setdefault(w["proc"], []).append(w)
        for it in items:
            proc = (it.get("proc") or "").lower()
            rect = it.get("rect")
            if by_proc.get(proc):
                w = by_proc[proc].pop(0)
                if rect and len(rect) == 4:
                    try:
                        _move_window(w["hwnd"], tuple(rect))
                        arranged += 1
                    except Exception:
                        pass
            elif it.get("exe") and os.path.isfile(it["exe"]):
                try:
                    subprocess.Popen([it["exe"]])
                    opened += 1
                except OSError:
                    pass
        return True, f"Запустил сцену «{name}» (открыто: {opened}, разложено: {arranged}) ✨"

    key, spec = resolve_preset(name)
    if spec is None:
        return False, f"Сцена «{name}» не найдена. Скажи «сохрани сцену {name}», чтобы запомнить текущие окна."
    from win import system as W
    if spec.get("dnd"):
        try:
            W.set_dnd(True)
        except Exception:
            pass
    if spec.get("power"):
        try:
            W.set_power_plan(spec["power"])
        except Exception:
            pass
    if spec.get("tile_top2"):
        wins = _visible_windows()
        if len(wins) >= 2:
            work = _window_work_area(wins[0]["hwnd"])
            try:
                _move_window(wins[0]["hwnd"], calc_tile_rect(work, "left"))
                _move_window(wins[1]["hwnd"], calc_tile_rect(work, "right"))
            except Exception:
                pass
    return True, f"Режим «{spec['label']}» включён: {spec['desc']} 🎯"


# ============================ Режим фокуса ============================
class FocusGuard:
    """Следит за временем фокуса и мягко реагирует, если пользователь отвлёкся на игры или соцсети."""

    def __init__(self):
        self.active = False
        self.until = 0.0
        self.minutes = 25
        self._distract_since = 0.0
        self._last_nudge = 0.0
        self.nudges = 0

    def start(self, minutes=25, now=None):
        t = now if now is not None else time.time()
        self.minutes = max(1, min(240, int(minutes)))
        self.until = t + self.minutes * 60
        self.active = True
        self._distract_since = 0.0
        self._last_nudge = 0.0
        self.nudges = 0
        return f"Режим фокуса включён на {self.minutes} мин 🎯 Я мягко напомню, если отвлечёшься на соцсети или игры."

    def stop(self):
        if not self.active:
            return "Режим фокуса сейчас не включён."
        self.active = False
        return "Режим фокуса остановлен 👌"

    def status(self, now=None):
        if not self.active:
            return "Режим фокуса сейчас выключен. Скажи «фокус на 25 минут», чтобы включить."
        left = max(0, int(round((self.until - (now if now is not None else time.time())) / 60)))
        return f"Режим фокуса активен: осталось ~{left} мин 🎯"

    @staticmethod
    def is_distraction(proc, title):
        p = (proc or "").lower()
        t = (title or "").lower()
        if p in DISTRACT_PROCS:
            return True
        return any(k in t for k in DISTRACT_TITLES)

    def tick(self, proc, title, now=None):
        """Вызывается периодически наблюдателем. Возвращает ('done'|'nudge', текст) или None."""
        if not self.active:
            return None
        t = now if now is not None else time.time()
        if t >= self.until:
            self.active = False
            return ("done", f"Фокус на {self.minutes} мин завершён! Отличная работа 🎯")
        if self.is_distraction(proc, title):
            if not self._distract_since:
                self._distract_since = t
            elif t - self._distract_since >= 8.0 and t - self._last_nudge >= 60.0:
                self._last_nudge = t
                self.nudges += 1
                left = max(1, int(round((self.until - t) / 60)))
                return ("nudge", f"Ты в режиме фокуса (осталось {left} мин) — кажется, ты отвлёкся. Вернёмся к делу? 🎯")
        else:
            self._distract_since = 0.0
        return None


FOCUS = FocusGuard()
