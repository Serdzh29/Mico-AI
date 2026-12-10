"""Управление Windows по команде: модель выбирает действие из списка, Mico AI проверяет его и выполняет.
Всё, что что-то меняет на компьютере, выполняется только после подтверждения «да».
Здесь чистая логика: разбор ответа модели, проверка аргументов и PowerShell, описание действия.
Сами действия (execute) вызывают winctl, commands и actions и работают только на Windows."""
import json, re, time

from win import winmcp                      # действия Windows-MCP (win_<Имя>) — см. win/winmcp.py
from win import winfeatures                 # характеристики ПК, обновления Windows, настройки Windows
from win import agent_policy as _policy  # политика агента: необратимое — только после «да»

READ, OPEN, CHANGE, DANGER = "read", "open", "change", "danger"
MAX_TEXT = 1500

CATALOG = {
    "open_app": {"risk": OPEN, "args": {"name": str},
                 "about": "открыть программу по названию, например «блокнот»"},
    "open_file": {"risk": OPEN, "args": {"path": str},
                  "about": "открыть файл или папку по полному пути"},
    "open_settings": {"risk": OPEN, "args": {"page": str},
                      "about": "открыть страницу параметров Windows, например bluetooth, display, network"},
    "set_volume": {"risk": CHANGE, "args": {"percent": int}, "about": "громкость от 0 до 100"},
    "search_files": {"risk": CHANGE, "args": {"query": str},
                     "about": "найти файлы и папки по имени в твоих документах и загрузках (содержимое не читаем)"},
    "player": {"risk": OPEN, "args": {"action": str},
               "about": "плеер видео: play_pause, fullscreen, subtitles_on, subtitles_off, mute, next, prev, theater"},
    "video_open": {"risk": OPEN, "args": {"site": str, "query": str, "count": int, "fullscreen": bool},
                   "about": "включить видео на youtube, rutube, vk или ya: count — какое по счёту из выдачи, fullscreen — сразу на весь экран"},
    "video_vote": {"risk": CHANGE, "args": {"action": str},
                   "about": "поставить лайк или дизлайк видео (like или dislike)"},
    "video_subscribe": {"risk": CHANGE, "args": {},
                        "about": "подписаться на канал текущего видео"},
    "video_close": {"risk": CHANGE, "args": {},
                    "about": "закрыть текущее видео (вкладку с ним)"},
    "set_brightness": {"risk": CHANGE, "args": {"percent": int}, "about": "яркость экрана от 0 до 100"},
    "set_theme": {"risk": CHANGE, "args": {"mode": str}, "about": "тема Windows: light или dark"},
    "close_window": {"risk": CHANGE, "args": {"title": str},
                     "about": "закрыть окно, в заголовке которого есть этот текст"},
    "set_service": {"risk": DANGER, "args": {"name": str, "on": bool},
                    "about": "включить или выключить службу Windows (нужны права администратора)"},
    "run_powershell": {"risk": DANGER, "args": {"script": str},
                       "about": "выполнить команду PowerShell, если ни одно другое действие не подходит"},
    # Вкладки, окна, полный экран и музыка: ничего не удаляют и не меняют в системе, поэтому без «да»
    "open_url": {"risk": OPEN, "args": {"url": str},
                 "about": "открыть сайт или страницу в браузере, например «ютуб» или «apple.com»"},
    "new_tab": {"risk": OPEN, "args": {},
                "about": "открыть новую пустую вкладку в браузере, которым пользуешься"},
    "focus_window": {"risk": OPEN, "args": {"title": str},
                     "about": "перейти в уже открытое окно, в заголовке которого есть этот текст"},
    "window_state": {"risk": OPEN, "args": {"state": str},
                     "about": "свернуть, развернуть или восстановить последнее окно: minimize, maximize или restore"},
    "fullscreen": {"risk": OPEN, "args": {"on": bool},
                   "about": "полноэкранный режим у последнего окна (видео, презентация): true — включить, false — выйти"},
    "media": {"risk": OPEN, "args": {"command": str},
              "about": "музыка или видео: play_pause — пауза или продолжить, next — следующий, prev — предыдущий, stop — остановить"},
}

CATALOG.update(winfeatures.ACTIONS)         # характеристики, обновления и настройки Windows — см. win/winfeatures.py

# Значения для новых действий: что модель может прислать и во что это превращается
WINDOW_STATES = {"minimize": 6, "maximize": 3, "restore": 9}          # коды ShowWindow Windows
WINDOW_STATE_ALIASES = {"свернуть": "minimize", "сверни": "minimize", "развернуть": "maximize",
                        "разверни": "maximize", "восстановить": "restore", "вернуть": "restore"}
MEDIA_KEYS = {"play_pause": "play", "next": "next", "prev": "prev", "stop": "stop"}   # клавиши мультимедиа Windows
MEDIA_ALIASES = {"pause": "play_pause", "play": "play_pause", "пауза": "play_pause", "продолжить": "play_pause",
                 "пауза/продолжить": "play_pause", "дальше": "next", "следующий": "next", "следующий трек": "next",
                 "назад": "prev", "предыдущий": "prev", "предыдущий трек": "prev", "остановить": "stop", "стоп": "stop"}

# Что в PowerShell не выполняем вообще. Это страховка, а не песочница: главная защита — подтверждение.
BLOCKED_PS = [
    (r"-enc(odedcommand)?\b", "закодированные команды нельзя проверить, поэтому не выполняю"),
    (r"\b(iex|invoke-expression)\b", "динамический запуск кода запрещён"),
    (r"downloadstring|downloadfile|invoke-webrequest|invoke-restmethod|start-bitstransfer|\bcurl\b|\bwget\b|\bcertutil\b|\bbitsadmin\b|\bmshta\b",
     "скачивание и запуск из интернета запрещены"),
    (r"add-mppreference|set-mppreference|disable-windowsdefender", "изменение параметров защитника Windows запрещено"),
    (r"format-volume|clear-disk|remove-partition|diskpart|bcdedit|\bformat\s+[a-z]:",
     "действия с дисками и загрузкой запрещены"),
    (r"remove-item(?=[^\n]*-recurse)(?=[^\n]*(?:c:\\windows|program files))", "массовое удаление системных папок запрещено"),
    (r"reg\s+delete\s+hklm|remove-itemproperty[^\n]*hklm", "удаление системного реестра запрещено"),
]


def risk(name, args=None):
    spec = CATALOG[name]
    if spec.get("mcp"):
        return winmcp.risk(spec["tool"], args, spec.get("server", "win"))
    return spec["risk"]


# Сколько раз пользователь отказался от действия, после которого открытие тоже спрашиваем заранее.
# Строже, а не свободнее: это только добавляет «да», никогда не убирает.
REJECT_LIMIT = 3

# Отмена — честно по каждому действию. Где обратного действия нет, пишем почему.
UNDO_NOTE = {
    "pc_specs": "ничего не меняет, отменять нечего",
    "update_check": "ничего не меняет, отменять нечего",
    "windows_settings": "ничего не меняет, отменять нечего",
    "update_download": "скачанные обновления остаются на ПК, пока их не удалят; Mico этого не делает",
    "update_pause": "обратное действие: снять паузу",
    "update_resume": "прежний срок паузы не запоминаю: поставить паузу снова можно командой «пауза обновлений на N дней»",
    "windows_setting": "прежнее значение не запоминаю: вернуть можно той же командой с обратным значением",
    "open_app": "программа закрывается вручную, обратной команды нет",
    "open_file": "файл или папка закрываются вручную",
    "open_settings": "окно параметров закрывается вручную",
    "set_volume": "прежнее значение не запоминаю: вернуть можно командой «громкость N»",
    "set_brightness": "прежнее значение не запоминаю: вернуть можно командой «яркость N»",
    "set_theme": "обратное действие: вторая тема",
    "close_window": "окно закрыто, восстановить нельзя",
    "set_service": "обратное действие: службу выключают или включают обратно",
    "run_powershell": "команда без обратного действия: отменить нельзя",
    "open_url": "страницу закрываешь вручную, обратной команды нет",
    "new_tab": "вкладку закрываешь вручную, обратной команды нет",
    "focus_window": "переход к окну ничего не меняет, отменять нечего",
    "window_state": "прежнее состояние окна не запоминаю: вернуть можно командой «восстанови окно»",
    "fullscreen": "полный экран отменяется командой с противоположным значением",
    "media": "музыку переключили — отменить нельзя: скажи «пауза» или «предыдущий трек»",
    "search_files": "поиск ничего не меняет — отменять нечего",
    "player": "переключение плеера отменять нечего",
    "video_open": "просмотр ничего не меняет — отменять нечего",
    "video_vote": "лайк убирается тем же нажатием",
    "video_subscribe": "отписаться можно на странице канала",
    "video_close": "видео закрыто, открыть можно поиском снова",
}


def needs_confirm(name, rejects=0, args=None):
    """Изменения и опасные действия — только после «да». Открытие и чтение — сразу, пока
    пользователь не отказывался от него несколько раз (rejects) — тогда тоже спрашиваем."""
    if _policy.is_governed(name) and _policy.decide(name, args)[0] == _policy.CONFIRM:
        return True
    return risk(name, args) in (CHANGE, DANGER) or rejects >= REJECT_LIMIT


def set_mcp_tools(tools, server="win"):
    """Регистрирует инструменты сервера (win_<Имя> или web_<Имя>). Старые записи этого сервера убираем.
    tools — записи из winmcp.spec_of(). Вызывается, когда сервер запустился; другой сервер не трогаем."""
    for name in [n for n, s in list(CATALOG.items()) if s.get("mcp") and s.get("server") == server]:
        CATALOG.pop(name, None)                                          # снимок: вызов может идти из другого потока
    for spec in tools:
        CATALOG[winmcp.prefix(server) + spec["tool"]] = spec


def mcp_names(server=None):
    """Имена действий внешних серверов, которые сейчас зарегистрированы. server=None — все серверы."""
    return [n for n, s in list(CATALOG.items()) if s.get("mcp") and server in (None, s.get("server"))]


# Встроенные действия, которые дублируют инструменты внешних серверов. Когда сервер готов, модель берёт
# инструмент сервера (он точнее: снимок страницы, дерево окон), а встроенное убираем из списка для агента.
DUPLICATES = {"open_url": "web", "new_tab": "web", "focus_window": "win", "close_window": "win", "open_app": "win"}


def prefer_external(names, servers_ready):
    """Убирает встроенные дубли, если сервер, который их заменяет, уже готов и зарегистрирован."""
    ready = set(servers_ready)
    snap = list(CATALOG.items())
    have = {s.get("server") for _n, s in snap if s.get("mcp")}
    out = []
    for n in names:
        srv = DUPLICATES.get(n)
        if srv and srv in ready and srv in have:
            continue
        out.append(n)
    return out


def is_mcp(name):
    return bool(CATALOG.get(name, {}).get("mcp"))


def inverse(name, args):
    """Обратное действие для отмены. None — отменить нельзя или прежнее значение не запоминается."""
    if name == "set_theme":
        return "set_theme", {"mode": "light" if args.get("mode") == "dark" else "dark"}
    if name == "set_service":
        return "set_service", {"name": args.get("name"), "on": not bool(args.get("on"))}
    if name == "fullscreen":                                   # задаём состояние явно, а не переключаем: отмена точная
        return "fullscreen", {"on": not bool(args.get("on"))}
    if name == "update_pause":                                 # отмена паузы — снять её
        return "update_resume", {}
    return None


def check_script(script):
    """None — скрипт можно показать и выполнить после «да»; иначе — причина отказа."""
    if len(script) > MAX_TEXT:
        return "команда слишком длинная"
    clean = str(script or "").replace("`", "")
    for pattern, reason in BLOCKED_PS:
        if re.search(pattern, clean, re.IGNORECASE):
            return reason
    return None


# Файлы, которые при открытии ЗАПУСКАЮТСЯ. Модель через open_file их не открывает: только вы сами.
EXEC_EXT = (".exe", ".bat", ".cmd", ".ps1", ".psm1", ".psd1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
            ".msi", ".msp", ".lnk", ".scr", ".com", ".pif", ".reg", ".hta", ".jar", ".appref-ms", ".url",
            ".cpl", ".msc", ".inf", ".scf", ".sh", ".py", ".pyw")


def is_unc_path(path):
    """Сетевой UNC-путь (\\\\server\\share или //server/share) — опасен утечкой NTLM-хэша."""
    s = str(path or "").strip()
    return s.startswith(("\\\\", "//"))


def has_ads_stream(path):
    """Альтернативный поток данных NTFS (C:\\file.txt:hidden.exe)."""
    s = str(path or "").strip()
    rest = s[2:] if len(s) >= 2 and s[1] == ":" else s
    return ":" in rest


def is_executable(path):
    return str(path).lower().rstrip(" .").endswith(EXEC_EXT)


BOOL_WORDS = {"true": True, "да": True, "on": True, "вкл": True, "включить": True,
              "false": False, "нет": False, "off": False, "выкл": False, "выключить": False}


def _as_bool(v):
    """true/false и «да»/«нет» — тоже ответ. Что непонятно — None."""
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return BOOL_WORDS.get(v.strip().lower())
    return None


def validate(obj):
    """Проверяет вызов из ответа модели и приводит аргументы к нужным типам. Возвращает (имя, аргументы)."""
    name = obj.get("action")
    if name not in CATALOG:
        raise ValueError("такого действия нет")
    args = obj.get("args") or {}
    if not isinstance(args, dict):
        raise ValueError("аргументы должны быть объектом")
    if CATALOG[name].get("mcp"):
        out = winmcp.validate_args(CATALOG[name], args)
        if CATALOG[name]["tool"] == "PowerShell":
            reason = check_script(str(out.get("command", "")))
            if reason:
                raise ValueError(reason)
        return name, out
    out = {}
    for key, typ in CATALOG[name]["args"].items():
        if key not in args:
            raise ValueError(f"не хватает параметра «{key}»")
        v = args[key]
        if name == "open_file" and key == "path":
            if is_unc_path(v) or has_ads_stream(v):
                raise ValueError("сетевые пути и скрытые потоки NTFS этим действием не открываю")
            if is_executable(v):
                raise ValueError("программы и скрипты этим действием не запускаю — запусти их сам")
        if typ is int:
            if isinstance(v, bool):
                raise ValueError(f"«{key}» должно быть числом")
            try:
                v = max(0, min(100, int(v)))
            except (TypeError, ValueError):
                raise ValueError(f"«{key}» должно быть числом")
        elif typ is bool:
            v = _as_bool(v)
            if v is None:
                raise ValueError(f"«{key}» должно быть да или нет")
        else:
            v = str(v).strip()
            if not v or len(v) > MAX_TEXT:
                raise ValueError(f"«{key}» пустое или слишком длинное")
        out[key] = v
    if name == "set_theme" and out["mode"] not in ("light", "dark"):
        raise ValueError("тема бывает light или dark")
    if name == "window_state":
        state = WINDOW_STATE_ALIASES.get(out["state"].lower(), out["state"].lower())
        if state not in WINDOW_STATES:
            raise ValueError("окно можно свернуть, развернуть или восстановить")
        out["state"] = state
    if name == "media":
        command = MEDIA_ALIASES.get(out["command"].lower(), out["command"].lower())
        if command not in MEDIA_KEYS:
            raise ValueError("музыка бывает: play_pause, next, prev или stop")
        out["command"] = command
    if name == "open_settings" and not re.fullmatch(r"[a-z-]{2,40}", out["page"]):
        raise ValueError("страница параметров задаётся словом, например bluetooth")
    if name == "set_service" and not re.fullmatch(r"[\w.-]{1,80}", out["name"]):
        raise ValueError("некорректное имя службы")
    if name == "run_powershell":
        reason = check_script(out["script"])
        if reason:
            raise ValueError(reason)
    return name, out


def _normalize_call_obj(obj):
    """Приводит популярные форматы JSON-вызова от разных LLM к единому {"action": name, "args": dict}.
    Поддерживает:
      1) {"action": "win_Click", "args": {...}}
      2) плоский {"action": "win_Click", "loc": [10, 20]}
      3) OpenAI/GigaChat {"name"/"tool"/"function": "win_Click", "arguments"/"args"/"parameters": {...}}
      4) компактный {"win_Click": {"loc": [10, 20]}} или {"set_brightness": 50}
    """
    if not isinstance(obj, dict):
        return None
    name = None
    name_key = None
    args = None
    for k in ("action", "name", "tool", "function"):
        v = obj.get(k)
        if isinstance(v, str) and v.strip():
            # Для ключей name/tool/function принимаем только реально существующее действие из каталога
            if k == "action" or v.strip() in CATALOG:
                name = v.strip()
                name_key = k
                break
    if name is not None:
        args_key = None
        for ak in ("args", "arguments", "parameters", "params", "input"):
            if ak in obj and obj[ak] is not None:
                args = obj[ak]
                args_key = ak
                break
        if args is None:
            # Плоский вызов: аргументы лежат рядом с "action" (исключаем только использованный ключ имени)
            skip = {name_key} | ({args_key} if args_key else set())
            args = {k: v for k, v in obj.items() if k not in skip}
        if isinstance(args, str):
            try:
                parsed_args = json.loads(args)
                if isinstance(parsed_args, dict):
                    args = parsed_args
            except Exception:
                pass
        return {"action": name, "args": args if args is not None else {}}
    if len(obj) == 1:
        only_name, value = next(iter(obj.items()))
        spec = CATALOG.get(only_name)
        if spec:
            if isinstance(value, dict):
                return {"action": only_name, "args": value}
            if len(spec["args"]) == 1:
                key = next(iter(spec["args"]))
                return {"action": only_name, "args": {key: value}}
    return None


def parse(text):
    """Ищет в ответе модели вызов действия. None — обычный ответ без действия.
    Устойчив к обёрткам ```json```, запятым в конце и альтернативным ключам (name/arguments, плоские поля)."""
    if not text:
        return None
    raw = str(text)
    # Убираем типовые запятые перед закрывающей скобкой (частая мелкая ошибка LLM в JSON)
    cleaned = re.sub(r",\s*([}\]])", r"\1", raw)
    decoder = json.JSONDecoder()
    for candidate in (raw, cleaned) if cleaned != raw else (raw,):
        for m in re.finditer(r"\{", candidate):
            try:
                obj, _ = decoder.raw_decode(candidate[m.start():])
            except ValueError:
                continue
            norm = _normalize_call_obj(obj)
            if norm is not None:
                return validate(norm)
    return None


def _kind_word(t):
    return {int: "целое число", float: "число (можно дробное)", bool: "да/нет", list: "список", dict: "объект"}.get(t, "текст")


def prompt(names=None):
    """Список действий для модели. Добавляется ТОЛЬКО к просьбам, похожим на команду для компьютера.
    names — только выбранные навыками действия (core/skills.py); без names — весь каталог."""
    lines = ["Команда для компьютера — ответь ТОЛЬКО JSON вида {\"action\": \"имя\", \"args\": {...}}, без пояснений.",
             "Во всех остальных случаях (вопрос, разговор, объяснение) — обычный текст, никогда не JSON.",
             "Действия:"]
    has_app = False
    has_win = False
    has_web = False
    for name, spec in list(CATALOG.items()):             # снимок: регистрация Windows-MCP может идти параллельно
        if names is not None and name not in names:
            continue
        req = spec.get("required")
        args = ", ".join(f"{k}{'' if req is None or k in req else '?'}: {_kind_word(t)}"
                         for k, t in spec["args"].items())
        lines.append(f"- {name}({args}) — {spec['about']}")
        if spec.get("mcp"):
            if spec.get("server") == "win":
                has_win = True
                has_app = has_app or (spec.get("tool") == "App")
            elif spec.get("server") == "web":
                has_web = True
    if has_app:
        lines.append("Правило App: для просьбы «открой Блокнот» используй ОДИН вызов "
                     '{"action":"win_App","args":{"mode":"launch","name":"Notepad"}}. '
                     "Не вызывай App повторно с другим режимом, если уже получил результат.")
    if has_win:
        lines.append("Правило Windows-MCP: после открытия приложения вызови win_Snapshot, чтобы увидеть элементы и координаты [x, y]. "
                     "В мессенджерах (Telegram, MAX, WhatsApp, Discord) для поиска контакта или чата лучше сначала использовать поиск "
                     "(win_Shortcut ['ctrl','f'] или ['ctrl','k']) или прокрутку списка (win_Scroll direction='down', wheel_times=5 с координатами списка). "
                     "Если поле ввода уже в фокусе, win_Type(text=..., press_enter=true) работает даже без loc/label. "
                     "Когда пишешь сообщение человеку по косвенной просьбе («напиши, что я не пошёл в школу», «поздравь с днём рождения», «спроси как дела»), "
                     "формулируй живой естественный текст от первого лица (например «Привет, я сегодня не пошёл в школу»), а не вводи буквально слово «что ...» или текст команды — "
                     "дословно пиши только если пользователь дал точную фразу в кавычках. "
                     "Выполняй задачу шаг за шагом до конца, пока реально не сделаешь всё, что просил пользователь.")
    if has_web:
        lines.append("Правило браузера (web_*): перед web_browser_click или web_browser_type обязательно "
                     "вызови web_browser_snapshot и передавай в ref ТОЛЬКО точный ref из снимка (например e14), "
                     "никогда не подставляй текст кнопки вместо ref.")
    return "\n".join(lines)


ACTION_HINT = re.compile(
    r"загугли|погугли|гугли|поищи|найди[^?]{0,20}(интернет|гугл|google|яндекс|в сети)|на ютуб|в ютуб|"
    r"откр|закр|запуст|включ|выключ|отключ|выруб|отруб|громк|звук|яркост|ярче|темнее|тём|тем[нау]|светл|"
    r"служб|powershell|скрипт|окн|приложен|программ|настро|параметр|файл|папк|режим|команд|"
    # новые действия — только в командных фразах: «какая твоя музыка?» или «что такое сайт» не должны вызывать каталог
    r"(откр|созд|добав|перейд|зайд)\w*\s+[^?]{0,30}?(сайт|страниц|вкладк)|нов\w*\s+вкладк|полн\w*\s*экран|весь экран|"
    r"выйди из|выйти из|сверни|разверни|пауз|останов|\bстоп\b|продолжи|возобнови|(следующ|предыдущ)\w*\s+(трек|песн|видео)|"
    r"пропусти|" + winfeatures.HINT)


def wants_action(q):
    """Похоже ли сообщение на просьбу сделать что-то на компьютере. Обычные вопросы и разговор — нет."""
    ql = (q or "").lower().replace("ё", "е")
    return bool(ACTION_HINT.search(ql))


def looks_like_call(text):
    """Модель пыталась вызвать действие (JSON есть), но разобрать его не удалось. Тогда даём ей исправиться."""
    t = str(text or "")
    if '"action"' in t:
        return True
    return any(f'"{name}"' in t for name in CATALOG)


def action_schema():
    """JSON-схема вызова действия. Служит для проверки ответа модели: повтор строго валиден,
    битый JSON невозможен в принципе — только имя действия из каталога."""
    return json.dumps({
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": sorted(CATALOG)},
            "args": {"type": "object", "additionalProperties": True},
        },
        "required": ["action"],
        "additionalProperties": False,
    }, ensure_ascii=False)


def repair_prompt(raw, reason):
    """Просьба исправить вызов действия: модель получает причину отказа и свой прежний ответ."""
    return (f"Твой ответ не прошёл проверку вызова действия: {reason}.\n"
            f"Твой прежний ответ:\n{str(raw)[:600]}\n\n"
            f"Ответь заново: ТОЛЬКО корректный JSON вида {{\"action\": \"имя\", \"args\": {{...}}}} "
            f"из списка действий, либо обычным текстом, если действие не нужно.")


# Чем должна подтверждаться просьба: без этих слов в самом сообщении действие не выполняем.
GROUND = {
    "open_app": r"откр|запуст|зайд|покаж|включ",
    "open_file": r"откр|покаж|файл|папк|документ",
    "open_settings": r"настро|параметр|откр|покаж",
    "set_volume": r"громк|звук",
    "search_files": r"найди|поищи|поиск|ищем|где (у меня )?(файл|документ|папк)",
    "player": r"субтитр|видео|ролик|фильм|плеер|пауз|звук|серия|смотр|ютуб|youtube|рутуб|rutube|вк видео|яндекс видео",
    "video_open": r"видео|ролик|клип|ютуб|youtube|рутуб|rutube|вк видео|яндекс видео",
    "video_vote": r"лайк|дизлайк|нравится|оцен",
    "video_subscribe": r"подпис",
    "video_close": r"закрой|закрыть|убер",
    "set_brightness": r"яркост|ярч|темн|экран",
    "set_theme": r"тем|режим",
    "set_service": r"служб",
    "run_powershell": r"powershell|скрипт|команд",
    # Для новых действий нужен глагол действия: «что такое вкладка» или «расскажи про музыку» — не команда
    "open_url": r"откр|зайд|перейд|покаж|запуст",
    "new_tab": r"(откр|созд|добав|нов\w*)[^?]{0,20}вкладк",
    "focus_window": r"переключ|перейд|перейди|смени",
    "window_state": r"сверни|разверни|восстанов|вернуть окно",
    "media": r"пауз|останов|стоп|продолж|возобнов|(следующ|предыдущ)\w*\s+(трек|песн|композиц|видео)|трек дальше|пропусти",
}
FS_TERM = re.compile(r"полноэкран|полный экран|весь экран|на весь|во весь")
FS_VERB = re.compile(r"включ|постав|сделай|переведи|выключ|выйд|выйти|выход|отключ|убер|на весь|во весь")
FS_OFF = re.compile(r"выйд|выйти|выход|выключ|отключ|убер|не на весь|из полн")


def grounded(name, args, q):
    """Проверка, что действие — ответ на просьбу, а не случайная выдумка модели.
    Иначе модель пишет «закрыть окно» на любой вопрос: такой вызов не выполняем."""
    ql = (q or "").lower().replace("ё", "е")
    if name in winfeatures.ACTIONS:                         # характеристики, обновления, настройки Windows
        return winfeatures.grounded(name, args, q)
    if CATALOG.get(name, {}).get("mcp"):                    # задача для агента: слова про экран, ввод, программы, сайты
        return winmcp.wants(q, CATALOG[name].get("server"))
    if name == "close_window":
        if not re.search(r"закр|закрой|закрыть", ql):
            return False
        words = [w for w in re.findall(r"[a-zа-я0-9]+", args.get("title", "").lower().replace("ё", "е"))
                 if len(w) >= 3]
        return bool(words) and any(w in ql for w in words)
    if name == "fullscreen":                                # направление тоже должно совпасть: «выйди» — не «включи»
        if not (FS_TERM.search(ql) and FS_VERB.search(ql)):
            return False
        return bool(args.get("on")) == (FS_OFF.search(ql) is None)
    pattern = GROUND.get(name)
    return bool(pattern and re.search(pattern, ql))


def describe(name, args, full=False):
    """Фраза для подтверждения: что именно Mico AI сделает. full=True показывает вводимый текст (без паролей)."""
    if CATALOG.get(name, {}).get("mcp"):
        return winmcp.describe(CATALOG[name]["tool"], args, full=full)
    if name in winfeatures.ACTIONS:
        return winfeatures.describe(name, args)
    if name == "open_app":
        return f"открыть «{args['name']}»"
    if name == "open_file":
        return f"открыть «{args['path']}»"
    if name == "open_settings":
        return f"открыть параметры Windows: {args['page']}"
    if name == "set_volume":
        return f"громкость {args['percent']}%"
    if name == "search_files":
        return f"поискать файлы по запросу «{args['query']}»"
    if name == "player":
        words = {"play_pause": "поставить на паузу или продолжить", "fullscreen": "полный экран",
                 "subtitles_on": "включить субтитры", "subtitles_off": "отключить субтитры",
                 "mute": "переключить звук", "next": "следующее видео", "prev": "предыдущее видео",
                 "theater": "режим кинотеатра"}
        return words.get(args["action"], args["action"])
    if name == "video_open":
        where = {"youtube": "на YouTube", "rutube": "на Rutube", "vk": "на VK Видео", "ya": "на Яндекс Видео"}
        return (f"включить {args.get('count') or 1}-е видео «{args.get('query') or 'без темы'}» "
                f"{where.get(args.get('site'), 'в интернете')}"
                + (" на весь экран" if args.get("fullscreen") else ""))
    if name == "video_vote":
        return "поставить лайк" if args.get("action") == "like" else "поставить дизлайк"
    if name == "video_subscribe":
        return "подписаться на канал"
    if name == "video_close":
        return "закрыть видео"
    if name == "set_brightness":
        return f"яркость {args['percent']}%"
    if name == "set_theme":
        return "тёмная тема" if args["mode"] == "dark" else "светлая тема"
    if name == "close_window":
        return f"закрыть окно «{args['title']}»"
    if name == "set_service":
        return f"{'включить' if args['on'] else 'выключить'} службу «{args['name']}»"
    if name == "run_powershell":
        return "выполнить команду PowerShell:\n" + args["script"]
    if name == "open_url":
        return f"открыть страницу «{args['url']}»"
    if name == "new_tab":
        return "открыть новую вкладку"
    if name == "focus_window":
        return f"перейти в окно «{args['title']}»"
    if name == "window_state":
        return {"minimize": "свернуть окно", "maximize": "развернуть окно",
                "restore": "восстановить окно"}[args["state"]]
    if name == "fullscreen":
        return "включить полноэкранный режим" if args["on"] else "выйти из полноэкранного режима"
    if name == "media":
        return {"play_pause": "пауза или продолжить музыку", "next": "следующий трек",
                "prev": "предыдущий трек", "stop": "остановить воспроизведение"}[args["command"]]
    return f"{name} {args}"


_WIN_APP_ALIASES = {
    "notepad": ("Блокнот", "notepad.exe"),
    "блокнот": ("Notepad", "notepad.exe"),
    "calculator": ("Калькулятор", "calc.exe"),
    "calc": ("Калькулятор", "calc.exe"),
    "калькулятор": ("Calculator", "calc.exe"),
    "paint": ("Paint", "mspaint.exe"),
    "mspaint": ("Paint", "mspaint.exe"),
    "пейнт": ("Paint", "mspaint.exe"),
    "explorer": ("Проводник", "explorer.exe"),
    "проводник": ("File Explorer", "explorer.exe"),
    "settings": ("Параметры", "ms-settings:"),
    "параметры": ("Settings", "ms-settings:"),
    "terminal": ("Терминал", "wt.exe"),
    "терминал": ("Windows Terminal", "wt.exe"),
    "cmd": ("Командная строка", "cmd.exe"),
    "word": ("Word", "winword.exe"),
    "ворд": ("Word", "winword.exe"),
    "excel": ("Excel", "excel.exe"),
    "эксель": ("Excel", "excel.exe"),
    "chrome": ("Google Chrome", "chrome.exe"),
    "хром": ("Google Chrome", "chrome.exe"),
    "edge": ("Microsoft Edge", "msedge.exe"),
    "telegram": ("Telegram", "Telegram Desktop", "telegram.exe"),
    "телеграм": ("Telegram", "Telegram Desktop", "telegram.exe"),
    "телеграмм": ("Telegram", "Telegram Desktop", "telegram.exe"),
    "whatsapp": ("WhatsApp",),
    "ватсап": ("WhatsApp",),
    "ватсапп": ("WhatsApp",),
    "вотсап": ("WhatsApp",),
    "max": ("MAX", "max.exe"),
    "макс": ("MAX", "max.exe"),
    "discord": ("Discord", "discord.exe"),
    "дискорд": ("Discord", "discord.exe"),
    "yandex": ("Yandex", "Яндекс Браузер", "browser.exe"),
    "яндекс": ("Yandex", "Яндекс Браузер", "browser.exe"),
    "firefox": ("Mozilla Firefox", "firefox.exe"),
    "spotify": ("Spotify", "spotify.exe"),
    "steam": ("Steam", "steam.exe"),
    "vscode": ("Visual Studio Code", "code.exe"),
    "vs code": ("Visual Studio Code", "code.exe"),
    "powerpoint": ("PowerPoint", "powerpnt.exe"),
    "obsidian": ("Obsidian",),
    "notion": ("Notion",),
    "teams": ("Microsoft Teams",),
    "zoom": ("Zoom",),
    "viber": ("Viber",),
    "task manager": ("Диспетчер задач", "taskmgr.exe"),
    "диспетчер задач": ("Task Manager", "taskmgr.exe"),
}

_APP_FAIL_MARKERS = ("not found", "could not", "cannot", "failed", "не найден", "ошибка", "error:")
_TOOL_FAIL_MARKERS = (
    "error calling tool", "either loc or label", "not found", "could not", "cannot",
    "failed", "invalid", "unable to", "error:", "exception", "timed out",
)

# Последнее не-Mico окно, с которым работал агент (чтобы вернуть фокус в Telegram/Блокнот/Word после «да» в чате Mico)
_LAST_TARGET_HWND = [0]


def _is_mico_hwnd(hwnd):
    if not hwnd:
        return True
    try:
        import os, win32process
        _, pid = win32process.GetWindowThreadProcessId(int(hwnd))
        return int(pid) == os.getpid()
    except Exception:
        return False


def _remember_target_window(last_hwnd=None):
    """Запоминает дескриптор целевого окна (не Mico), чтобы после подтверждения в чате вернуть фокус туда."""
    try:
        import win32gui
        fg = win32gui.GetForegroundWindow()
        if fg and not _is_mico_hwnd(fg):
            _LAST_TARGET_HWND[0] = int(fg)
            return int(fg)
    except Exception:
        pass
    try:
        cand = last_hwnd() if callable(last_hwnd) else last_hwnd
        if cand and not _is_mico_hwnd(cand):
            _LAST_TARGET_HWND[0] = int(cand)
            return int(cand)
    except Exception:
        pass
    return _LAST_TARGET_HWND[0]


def _refocus_target_window(last_hwnd=None):
    """Возвращает фокус целевому приложению (Telegram, Блокнот, Word и т.д.), если сейчас в фокусе окно Mico."""
    try:
        import win32gui
        fg = win32gui.GetForegroundWindow()
        if fg and not _is_mico_hwnd(fg):
            _LAST_TARGET_HWND[0] = int(fg)
            return True
        target = _LAST_TARGET_HWND[0]
        if not target or not win32gui.IsWindow(target) or _is_mico_hwnd(target):
            cand = last_hwnd() if callable(last_hwnd) else last_hwnd
            if cand and win32gui.IsWindow(int(cand)) and not _is_mico_hwnd(cand):
                target = int(cand)
                _LAST_TARGET_HWND[0] = target
        if target and win32gui.IsWindow(target):
            from win import system as winctl
            winctl.focus(target)
            time.sleep(0.14)
            return True
    except Exception:
        pass
    return False


_VK_MAP = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "backspace": 0x08, "back": 0x08, "delete": 0x2E, "del": 0x2E, "space": 0x20,
    "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B, "meta": 0x5B,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22,
}


def _send_vk_combo(keys):
    """Нажимает клавишу или сочетание (например ['ctrl', 'a'] или ['enter']) через user32.keybd_event."""
    import ctypes
    u32 = ctypes.windll.user32
    vks = []
    for raw in keys:
        k = str(raw or "").strip().lower()
        if not k:
            continue
        if k in _VK_MAP:
            vks.append(_VK_MAP[k])
        elif len(k) == 1:
            vks.append(ord(k.upper()))
        elif k.startswith("f") and k[1:].isdigit():
            n = int(k[1:])
            if 1 <= n <= 12:
                vks.append(0x6F + n)
    if not vks:
        return False
    for vk in vks:
        u32.keybd_event(vk, 0, 0, 0)
        time.sleep(0.015)
    for vk in reversed(vks):
        u32.keybd_event(vk, 0, 0x0002, 0)
        time.sleep(0.015)
    return True


def _send_unicode_text(text, clear=False, press_enter=False):
    """Универсальный ввод любого текста (русский, английский, эмодзи) в активное поле ЛЮБОГО окна Windows.
    Не зависит от раскладки клавиатуры: использует Win32 SendInput с KEYEVENTF_UNICODE (или буфер обмена для длинных строк)."""
    import ctypes
    from ctypes import wintypes

    s = str(text or "")
    if clear:
        _send_vk_combo(["ctrl", "a"])
        time.sleep(0.04)
        _send_vk_combo(["backspace"])
        time.sleep(0.04)

    if s:
        # Для длинного текста или текста с переносами используем быструю вставку через буфер (с восстановлением)
        used_paste = False
        if len(s) > 120 or "\n" in s:
            try:
                import win32clipboard, win32con
                old_clip = None
                try:
                    win32clipboard.OpenClipboard()
                    if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                        old_clip = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                    win32clipboard.EmptyClipboard()
                    win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, s)
                finally:
                    try:
                        win32clipboard.CloseClipboard()
                    except Exception:
                        pass
                time.sleep(0.03)
                _send_vk_combo(["ctrl", "v"])
                time.sleep(0.14)
                if old_clip is not None:
                    try:
                        win32clipboard.OpenClipboard()
                        win32clipboard.EmptyClipboard()
                        win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, old_clip)
                    finally:
                        try:
                            win32clipboard.CloseClipboard()
                        except Exception:
                            pass
                used_paste = True
            except Exception:
                used_paste = False

        if not used_paste:
            class KEYBDINPUT(ctypes.Structure):
                _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                            ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

            class MOUSEINPUT(ctypes.Structure):
                _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                            ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

            class _INPUT_U(ctypes.Union):
                _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

            class INPUT(ctypes.Structure):
                _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_U)]

            SendInput = ctypes.windll.user32.SendInput
            KEYEVENTF_UNICODE = 0x0004
            KEYEVENTF_KEYUP = 0x0002
            utf16 = s.encode("utf-16-le")
            units = [int.from_bytes(utf16[i:i + 2], "little") for i in range(0, len(utf16), 2)]
            for code in units:
                if code == 0x000D:
                    continue
                if code == 0x000A:
                    _send_vk_combo(["enter"])
                    continue
                arr = (INPUT * 2)()
                arr[0].type = 1
                arr[0].u.ki.wScan = code
                arr[0].u.ki.dwFlags = KEYEVENTF_UNICODE
                arr[1].type = 1
                arr[1].u.ki.wScan = code
                arr[1].u.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
                SendInput(2, arr, ctypes.sizeof(INPUT))
                time.sleep(0.006)

    if press_enter:
        time.sleep(0.08)
        _send_vk_combo(["enter"])
    return True


def _native_click_loc(loc, button="left", clicks=1):
    """Нативный клик по координатам [x, y], если Windows-MCP не смог выполнить Click."""
    if not isinstance(loc, (list, tuple)) or len(loc) < 2:
        return False
    try:
        import ctypes
        x, y = int(round(float(loc[0]))), int(round(float(loc[1])))
        u32 = ctypes.windll.user32
        u32.SetCursorPos(x, y)
        time.sleep(0.05)
        down, up = (0x0008, 0x0010) if str(button).lower() == "right" else (0x0002, 0x0004)
        for _ in range(max(1, min(3, int(clicks or 1)))):
            u32.mouse_event(down, 0, 0, 0, 0)
            time.sleep(0.035)
            u32.mouse_event(up, 0, 0, 0, 0)
            time.sleep(0.05)
        return True
    except Exception:
        return False


def _mcp_type_exec(call_args, last_hwnd):
    """Выполняет win_Type надёжно во всех приложениях (Telegram, WhatsApp, MAX, Блокнот, Word, браузер и др.):
    - если модель не передала loc/label (поле уже в фокусе) — возвращает фокус нужному окну и печатает напрямую;
    - если Windows-MCP вернул ошибку (например 'Either loc or label must be provided') — срабатывает нативный ввод."""
    text = str(call_args.get("text") or "")
    clear = bool(call_args.get("clear", False))
    press_enter = bool(call_args.get("press_enter", False))
    has_target = call_args.get("loc") is not None or call_args.get("label") is not None

    if not has_target:
        _refocus_target_window(last_hwnd)
        if _send_unicode_text(text, clear=clear, press_enter=press_enter):
            return "Написал текст и отправил." if press_enter else "Написал текст в активном окне."
        return "Не получилось ввести текст в активном окне."

    _refocus_target_window(last_hwnd)
    res = ""
    err_exc = None
    try:
        res = winmcp.call("Type", call_args, server="win")
    except Exception as e:
        err_exc = e
        res = str(e)

    low = str(res or "").casefold()
    if err_exc is None and res and not any(m in low for m in _TOOL_FAIL_MARKERS):
        _remember_target_window(last_hwnd)
        return res

    # Fallback: если указаны координаты — кликаем в них; затем печатаем напрямую через SendInput Unicode
    _refocus_target_window(last_hwnd)
    if isinstance(call_args.get("loc"), (list, tuple)) and len(call_args["loc"]) >= 2:
        _native_click_loc(call_args["loc"])
        time.sleep(0.08)
    try:
        if _send_unicode_text(text, clear=clear, press_enter=press_enter):
            return "Написал текст и отправил." if press_enter else "Написал текст."
    except Exception:
        pass
    if err_exc is not None:
        raise err_exc
    return res


def _target_window_center(last_hwnd=None):
    """Центр (или левая-средняя зона списка) целевого окна Windows для прокрутки без координат."""
    try:
        import win32gui
        hwnd = _LAST_TARGET_HWND[0]
        if not hwnd or not win32gui.IsWindow(hwnd) or _is_mico_hwnd(hwnd):
            fg = win32gui.GetForegroundWindow()
            if fg and not _is_mico_hwnd(fg):
                hwnd = int(fg)
        if not hwnd and callable(last_hwnd):
            cand = last_hwnd()
            if cand and win32gui.IsWindow(int(cand)) and not _is_mico_hwnd(cand):
                hwnd = int(cand)
        if hwnd and win32gui.IsWindow(hwnd):
            l, t, r, b = win32gui.GetWindowRect(hwnd)
            if r - l > 40 and b - t > 40:
                return [int((l + r) // 2), int((t + b) // 2)]
    except Exception:
        pass
    return None


def _native_scroll(loc, direction="down", wheel_times=5):
    """Нативная прокрутка колёсиком мыши в точке loc (работает во всех окнах Windows, включая Qt/Electron/MAX/Telegram)."""
    try:
        import ctypes
        u32 = ctypes.windll.user32
        if isinstance(loc, (list, tuple)) and len(loc) >= 2:
            u32.SetCursorPos(int(round(float(loc[0]))), int(round(float(loc[1]))))
            time.sleep(0.05)
        d = str(direction or "down").strip().lower()
        steps = max(1, min(15, int(wheel_times or 5)))
        if d in ("left", "right"):
            # Горизонтальное колесо: MOUSEEVENTF_HWHEEL = 0x01000
            delta = 120 if d == "right" else -120
            for _ in range(steps):
                u32.mouse_event(0x01000, 0, 0, delta & 0xFFFFFFFF, 0)
                time.sleep(0.03)
        else:
            # Вертикальное колесо: MOUSEEVENTF_WHEEL = 0x0800
            delta = 120 if d == "up" else -120
            for _ in range(steps):
                u32.mouse_event(0x0800, 0, 0, delta & 0xFFFFFFFF, 0)
                time.sleep(0.03)
        return True
    except Exception:
        return False


def _mcp_scroll_exec(call_args, last_hwnd):
    """Надёжная прокрутка в любом окне Windows (списки контактов, чаты, браузер, Проводник):
    возвращает фокус целевому окну, подставляет координаты окна если loc не задан, и делает нативный fallback."""
    a = dict(call_args or {})
    _refocus_target_window(last_hwnd)
    if a.get("loc") is None:
        center = _target_window_center(last_hwnd)
        if center is not None:
            a["loc"] = center
    direction = str(a.get("direction") or "down").strip().lower()
    wheel_times = a.get("wheel_times") or a.get("amount") or a.get("clicks") or 5
    res = ""
    err_exc = None
    try:
        res = winmcp.call("Scroll", a, server="win")
    except Exception as e:
        err_exc = e
        res = str(e)
    low = str(res or "").casefold()
    if err_exc is None and res and not any(m in low for m in _TOOL_FAIL_MARKERS):
        _remember_target_window(last_hwnd)
        return res
    if _native_scroll(a.get("loc"), direction=direction, wheel_times=wheel_times):
        _remember_target_window(last_hwnd)
        dir_ru = {"up": "вверх", "down": "вниз", "left": "влево", "right": "вправо"}.get(direction, "вниз")
        return f"Прокрутил {dir_ru}."
    if err_exc is not None:
        raise err_exc
    return res


def _mcp_click_fallback(call_args, res, last_hwnd):
    low = str(res or "").casefold()
    if not any(m in low for m in _TOOL_FAIL_MARKERS):
        _remember_target_window(last_hwnd)
        return res
    loc = call_args.get("loc")
    if isinstance(loc, (list, tuple)) and len(loc) >= 2:
        if _native_click_loc(loc, button=call_args.get("button", "left"), clicks=call_args.get("clicks", 1)):
            _remember_target_window(last_hwnd)
            return "Нажал на элемент в окне."
    return res


def _mcp_shortcut_fallback(call_args, res, last_hwnd):
    low = str(res or "").casefold()
    if not any(m in low for m in _TOOL_FAIL_MARKERS):
        return res
    keys = call_args.get("shortcut") or call_args.get("keys")
    if isinstance(keys, str):
        keys = [p.strip() for p in re.split(r"[+\s]+", keys) if p.strip()]
    if isinstance(keys, (list, tuple)) and keys:
        _refocus_target_window(last_hwnd)
        if _send_vk_combo(keys):
            return "Нажал сочетание клавиш."
    return res


def humanize_error(err_text):
    """Переводит технические английские ошибки MCP/инструментов в понятный русский текст без кодовых терминов."""
    s = " ".join(str(err_text or "").split())
    low = s.casefold()
    if not s:
        return "действие не сработало"
    if "either loc or label" in low:
        return "не удалось найти поле для ввода текста"
    if "not found" in low or "does not match any elements" in low or "no element" in low:
        return "нужный элемент или программа не найдены на экране"
    if "timed out" in low or "timeout" in low:
        return "программа не ответила вовремя"
    if "не запущен" in low:
        return s
    if any(ch in s for ch in ("Error calling tool", "Traceback", "Exception", "McpError", "Invalid argument")):
        return "приложение не приняло команду — попробуй открыть нужное окно и повторить"
    return s[:220]


def _focus_or_launch_app(app_name, notify=lambda t: None):
    """Переключается на уже открытое окно приложения или запускает его. Возвращает (ok, hwnd_or_0, title)."""
    from win import messenger, system as winctl, commands
    raw = str(app_name or "").strip()
    low = raw.lower().replace("ё", "е")
    aliases = list(_WIN_APP_ALIASES.get(low, ()))
    tokens = [raw] + [a for a in aliases if not a.endswith(".exe") and ":" not in a]
    title_shown = messenger.display_name(raw) if raw else raw
    if title_shown and title_shown not in tokens:
        tokens.insert(0, title_shown)
    try:
        found = winctl.find_windows(tokens)
        if found:
            hwnd, wtitle = found[0][0], found[0][1]
            winctl.focus(hwnd)
            _LAST_TARGET_HWND[0] = int(hwnd)
            time.sleep(0.35)
            return True, int(hwnd), wtitle or title_shown
    except Exception:
        pass
    # Запуск по известным путям мессенджеров (%APPDATA%\Telegram Desktop\Telegram.exe и т.д.)
    for path in messenger.launch_paths(raw):
        try:
            import subprocess
            subprocess.Popen([path])
            for _ in range(16):
                time.sleep(0.3)
                found = winctl.find_windows(tokens)
                if found:
                    hwnd, wtitle = found[0][0], found[0][1]
                    winctl.focus(hwnd)
                    _LAST_TARGET_HWND[0] = int(hwnd)
                    time.sleep(0.3)
                    return True, int(hwnd), wtitle or title_shown
            _remember_target_window()
            return True, _LAST_TARGET_HWND[0], title_shown
        except Exception:
            pass
    # Встроенный запуск Mico (меню «Пуск», Store-приложения, системные .exe)
    try:
        r = commands.handle(f"открой {raw}", notify, lambda: None)
        if r and r.text and not any(m in r.text.casefold() for m in ("не нашёл", "не нашел", "не получилось", "не удалось")):
            for _ in range(12):
                time.sleep(0.3)
                found = winctl.find_windows(tokens)
                if found:
                    hwnd, wtitle = found[0][0], found[0][1]
                    winctl.focus(hwnd)
                    _LAST_TARGET_HWND[0] = int(hwnd)
                    time.sleep(0.25)
                    return True, int(hwnd), wtitle or title_shown
            _remember_target_window()
            return True, _LAST_TARGET_HWND[0], title_shown
    except Exception:
        pass
    for cand in aliases:
        if cand.endswith(".exe"):
            try:
                import subprocess
                subprocess.Popen([cand])
                time.sleep(0.9)
                found = winctl.find_windows(tokens)
                if found:
                    hwnd, wtitle = found[0][0], found[0][1]
                    winctl.focus(hwnd)
                    _LAST_TARGET_HWND[0] = int(hwnd)
                    return True, int(hwnd), wtitle or title_shown
                _remember_target_window()
                return True, _LAST_TARGET_HWND[0], title_shown
            except Exception:
                pass
    return False, 0, title_shown


def open_messenger_chat(app, contact_query, notify=lambda t: None):
    """Быстро и надёжно открывает мессенджер (Telegram, WhatsApp, MAX, Discord, Viber, Teams),
    находит контакт через встроенный поиск (Ctrl+F / Ctrl+K) и открывает нужный чат — без облачной модели и без цензуры."""
    from win import messenger
    app_title = messenger.display_name(app)
    ok, hwnd, _title = _focus_or_launch_app(app, notify=notify)
    if not ok:
        return False, f"Не нашёл «{app_title}» на компьютере. Открой его вручную и повтори просьбу."
    # Сбрасываем старый поиск/выделение и открываем строку поиска мессенджера
    _send_vk_combo(["esc"])
    time.sleep(0.15)
    hk = [p.strip() for p in messenger.search_hotkey(app).split("+") if p.strip()]
    _send_vk_combo(hk)
    time.sleep(0.25)
    _send_unicode_text(contact_query, clear=True, press_enter=False)
    time.sleep(0.65)                                           # даём мессенджеру отфильтровать список чатов
    for key in messenger.pick_keys(app):
        _send_vk_combo([key])
        time.sleep(0.18)
    _remember_target_window(hwnd)
    return True, f"Открыл чат «{contact_query}» в {app_title}."


def send_messenger_text(app, text, notify=lambda t: None):
    """Возвращает фокус в окно мессенджера, вводит сообщение через Unicode SendInput и отправляет (Enter)."""
    from win import messenger
    app_title = messenger.display_name(app)
    if not _refocus_target_window():
        _focus_or_launch_app(app, notify=notify)
    time.sleep(0.12)
    if _send_unicode_text(text, clear=False, press_enter=True):
        return True, f"Отправил сообщение в {app_title} ✓"
    return False, f"Не получилось отправить сообщение в {app_title}."


def open_app_and_type(app, text, notify=lambda t: None):
    """Открывает программу (Блокнот, Word и т.д.) и сразу печатает текст через Unicode SendInput."""
    ok, _hwnd, title = _focus_or_launch_app(app, notify=notify)
    if not ok:
        return False, f"Не нашёл программу «{app}»."
    time.sleep(0.35)
    if _send_unicode_text(text, clear=False, press_enter=False):
        return True, f"Открыл «{title}» и написал текст ✓"
    return False, f"Открыл «{title}», но не смог ввести текст."


def _mcp_app_fallback(args, mcp_result, notify):
    """Если Windows-MCP не нашёл программу в русскоязычном меню «Пуск» (например, Notepad → Блокнот),
    пробуем локализованное имя, встроенный запуск Mico (commands.handle) и безопасные системные приложения."""
    low = str(mcp_result or "").casefold()
    if not any(m in low for m in _APP_FAIL_MARKERS):
        return mcp_result
    a = dict(args or {})
    mode = str(a.get("mode") or a.get("action") or "launch").strip().lower()
    raw_name = str(a.get("name") or a.get("app") or a.get("title") or "").strip()
    if not raw_name:
        return mcp_result
    aliases = _WIN_APP_ALIASES.get(raw_name.lower(), ())

    if mode in ("switch", "focus", "activate"):
        try:
            from win import system as winctl
            candidates = [raw_name] + [x for x in aliases if not x.endswith(".exe") and ":" not in x]
            found = winctl.find_windows(candidates)
            if found:
                winctl.focus(found[0][0])
                return f"Переключился на окно «{found[0][1] or raw_name}»."
        except Exception:
            pass
        return mcp_result

    if mode not in ("launch", "open", "start"):
        return mcp_result

    # 1. Пробуем локализованное имя через Windows-MCP (например «Блокнот» вместо «Notepad»)
    for cand in aliases:
        if cand.endswith(".exe") or ":" in cand:
            continue
        try:
            alt_args = dict(a)
            alt_args["mode"] = "launch"
            alt_args["name"] = cand
            alt_res = winmcp.call("App", alt_args, server="win")
            if alt_res and not any(m in str(alt_res).casefold() for m in _APP_FAIL_MARKERS):
                return alt_res
        except Exception:
            pass

    # 2. Пробуем встроенный запуск программ Mico (знает меню «Пуск», Store-приложения и русские названия)
    try:
        from win import commands
        for cand in [raw_name] + [x for x in aliases if not x.endswith(".exe") and ":" not in x]:
            r = commands.handle(f"открой {cand}", notify, lambda: None)
            if r and r.text and not any(m in r.text.casefold() for m in ("не нашёл", "не нашел", "не получилось", "не удалось")):
                time.sleep(0.5)
                return r.text
    except Exception:
        pass

    # 3. Прямой запуск безопасных стандартных утилит Windows (.exe / ms-settings:)
    for cand in aliases:
        if cand.startswith("ms-settings:"):
            try:
                from win import system as winctl
                winctl.open_path(cand)
                time.sleep(0.5)
                return f"Открыл «{raw_name}»."
            except Exception:
                pass
        elif cand.endswith(".exe"):
            try:
                import subprocess
                subprocess.Popen([cand])
                time.sleep(0.5)
                return f"Открыл «{raw_name}»."
            except Exception:
                pass
    return mcp_result


_WEB_LABEL_ALIASES = {
    "ok": ("ok", "ок", "окей", "принять", "хорошо", "готово", "подтвердить", "продолжить"),
    "ок": ("ок", "ok", "окей", "принять", "хорошо", "готово", "подтвердить"),
    "close": ("close", "закрыть", "отмена", "cancel"),
    "закрыть": ("закрыть", "close", "отмена"),
    "accept": ("accept", "принять", "согласиться", "разрешить", "ok", "ок"),
    "принять": ("принять", "accept", "согласиться", "разрешить", "ок", "ok"),
    "allow": ("allow", "разрешить", "принять", "да"),
    "send": ("send", "отправить"),
    "отправить": ("отправить", "send"),
    "search": ("search", "поиск", "найти"),
    "поиск": ("поиск", "search", "найти"),
    "login": ("login", "sign in", "войти", "вход"),
    "войти": ("войти", "вход", "login", "sign in"),
}


def _find_web_ref_in_snapshot(snapshot_text, query):
    """Ищет в accessibility-снимке Playwright строку с [ref=eNN], совпадающую с подписью кнопки/элемента."""
    q = str(query or "").strip().lower().replace("ё", "е")
    if not q or not snapshot_text:
        return None
    variants = list(_WEB_LABEL_ALIASES.get(q, (q,)))
    if q not in variants:
        variants.insert(0, q)
    ref_re = re.compile(r"\[ref=([A-Za-z0-9_-]+)\]")
    quoted_re = re.compile(r'"([^"]+)"')
    best = None
    best_score = 0
    for line in str(snapshot_text).splitlines():
        rm = ref_re.search(line)
        if not rm:
            continue
        ref_id = rm.group(1)
        low = line.lower().replace("ё", "е")
        labels = [m.group(1).strip().lower().replace("ё", "е") for m in quoted_re.finditer(line)]
        score = 0
        for v in variants:
            if any(lbl == v for lbl in labels):
                score = max(score, 100)
            elif any(v in lbl for lbl in labels):
                score = max(score, 70)
            elif v in low:
                score = max(score, 40)
        if score > best_score:
            best_score = score
            best = ref_id
    return best


def _mcp_web_ref_fallback(tool_name, call_args, mcp_result):
    """Если модель передала в Playwright текст кнопки (например ref='Ok') вместо реального ref из снимка,
    делаем browser_snapshot, находим настоящий [ref=eNN] по подписи элемента и повторяем действие."""
    low = str(mcp_result or "").lower()
    if not any(m in low for m in ("does not match any elements", "not found", "no element", "invalid ref")):
        return mcp_result
    label = str(call_args.get("element") or call_args.get("ref") or "").strip()
    if not label:
        return mcp_result
    try:
        snap = winmcp.call("browser_snapshot", {}, server="web")
    except Exception:
        return mcp_result
    real_ref = _find_web_ref_in_snapshot(snap, label)
    if not real_ref or real_ref == call_args.get("ref"):
        return mcp_result
    retry_args = dict(call_args)
    retry_args["ref"] = real_ref
    try:
        return winmcp.call(tool_name, retry_args, server="web")
    except Exception:
        return mcp_result


def execute(name, args, notify=lambda t: None, last_hwnd=lambda: None):
    """Выполняет действие. Возвращает текст ответа. Работает только на Windows.
    last_hwnd() — окно, с которым пользователь работал до Mico: вкладки, полный экран и окна относятся к нему."""
    if CATALOG.get(name, {}).get("mcp"):       # инструмент внешнего сервера (Windows-MCP, Playwright): вызов, результат — текстом
        tool_name = CATALOG[name]["tool"]
        server = CATALOG[name].get("server", "win")
        call_args = dict(args or {})
        if server == "win" and tool_name == "Type":
            return _mcp_type_exec(call_args, last_hwnd)
        if server == "win" and tool_name == "Scroll":
            return _mcp_scroll_exec(call_args, last_hwnd)
        if tool_name == "App" and str(call_args.get("mode") or "").strip().lower() in ("open", "start", ""):
            call_args["mode"] = "launch"
        if server == "win" and tool_name in ("Click", "Shortcut", "Scroll", "Move", "Key"):
            _refocus_target_window(last_hwnd)
        res = winmcp.call(tool_name, call_args, server=server)
        if tool_name == "App":
            out_res = _mcp_app_fallback(call_args, res, notify)
            time.sleep(0.15)
            _remember_target_window(last_hwnd)
            return out_res
        if server == "win" and tool_name == "Click":
            return _mcp_click_fallback(call_args, res, last_hwnd)
        if server == "win" and tool_name in ("Shortcut", "Key"):
            return _mcp_shortcut_fallback(call_args, res, last_hwnd)
        if server == "web" and tool_name in ("browser_click", "browser_type", "browser_hover", "browser_select_option"):
            return _mcp_web_ref_fallback(tool_name, call_args, res)
        return res
    if name in winfeatures.ACTIONS:                    # характеристики, обновления, настройки Windows — см. win/winfeatures.py
        return winfeatures.run(name, args, notify)
    from win import commands
    from win import actions
    from win import system as winctl
    if name == "search_files":                 # поиск по именам: содержимое файлов не читаем
        from win import filefind
        query = str(args.get("query") or "").strip()
        notify(f"Ищу файлы: {query}")
        return filefind.format_hits(filefind.search(filefind.user_roots(), query), query)
    if name in ("player", "video_vote", "video_subscribe", "video_close"):
        from win import videos, agentwin as agent_win
        from win import agent as agent_mod
        drv = agent_win.WinDriver(fallback=last_hwnd, notify=notify)
        snap = drv.snapshot()
        if not videos.looks_like_player(snap.get("title")):
            return "Сейчас не вижу открытого видео. Сначала открой видео и повтори команду."
        buttons = snap.get("buttons") or []
        if name == "player":
            action = str(args.get("action") or "")
            if action in ("subtitles_on", "subtitles_off"):
                want = action == "subtitles_on"
                if not videos.subtitles_press(want):
                    return f"Субтитры уже {'включены' if want else 'выключены'}."
                ok, msg = drv.do(agent_mod.PRESS, {"key": "c"})
                return f"Субтитры {'включил' if want else 'отключил'}." if ok else f"Не получилось: {msg}"
            key = videos.player_key(action)
            if not key:
                return f"Не знаю действия «{action}» для плеера."
            ok, msg = drv.do(agent_mod.PRESS, {"key": key})
            return "Готово 🎬" if ok else f"Не получилось: {msg}"
        if name == "video_vote":
            action = str(args.get("action") or "like")
            for label in videos.click_names(action):
                ok, _msg = drv.do(agent_mod.CLICK, {"name": label})
                if ok:
                    return "Лайк поставил 👍" if action == "like" else "Дизлайк поставил 👎"
            return "Не нашёл кнопку лайка на странице."
        if name == "video_subscribe":
            if videos.is_subscribed(buttons):
                return "Ты уже подписан на этот канал."
            for label in videos.click_names("subscribe"):
                ok, _msg = drv.do(agent_mod.CLICK, {"name": label})
                if ok:
                    return "Подписался на канал ✓"
            return "Не нашёл кнопку «Подписаться»."
        if name == "video_close":
            ok, msg = drv.do(agent_mod.PRESS, {"key": "ctrl+w"})
            return "Закрыл видео." if ok else f"Не получилось закрыть: {msg}"
    if name == "video_open":
        from win import videos, agentwin as agent_win
        from win import agent as agent_mod
        site = videos.service_key(args.get("site"))
        query = str(args.get("query") or "").strip()
        count = max(1, min(videos.MAX_VIDEOS, int(args.get("count") or 1)))
        notify(f"Ищу видео на {videos.SERVICES[site]['title']}…")
        winctl.open_url(videos.search_url(site, query))
        time.sleep(3)                                      # дать выдаче загрузиться
        drv = agent_win.WinDriver(fallback=last_hwnd, notify=notify)
        snap = drv.snapshot()
        pick = videos.pick_video(snap.get("buttons") or [], query, count)
        if not pick:
            return f"Не нашёл подходящего видео в выдаче {videos.SERVICES[site]['title']}. Попробуй другой запрос."
        ok, msg = drv.do(agent_mod.CLICK, {"name": pick})
        if not ok:
            return f"Нашёл «{pick[:60]}», но не смог нажать: {msg}"
        time.sleep(2)                                      # дать видео запуститься
        if args.get("fullscreen"):
            drv.do(agent_mod.PRESS, {"key": "f"})
        return f"Включаю «{pick[:60]}» на {videos.SERVICES[site]['title']} 🎬"
    if name == "open_url":
        url = commands.site_url(args["url"])
        if not url:
            return f"Не понял адрес «{args['url']}». Скажи адрес, например apple.com."
        winctl.open_url(url)
        return "Открыл страницу."
    if name == "new_tab":
        ok, msg = winctl.new_tab(last_hwnd())
        return msg
    if name == "focus_window":
        found = winctl.find_windows([args["title"]])
        if not found:
            return f"Не нашёл открытое окно «{args['title']}»."
        winctl.focus(found[0][0])
        return "Перешёл в окно."
    if name == "window_state":
        h = last_hwnd()
        if not h:
            return "Не вижу окна, которое можно поменять."
        winctl.show_window(h, WINDOW_STATES[args["state"]])
        return "Готово."
    if name == "fullscreen":
        ok, msg = winctl.set_fullscreen(last_hwnd(), args["on"])
        return msg
    if name == "media":
        winctl.press(MEDIA_KEYS[args["command"]])
        return "Готово."
    if name == "open_app":
        r = commands.handle(f"открой {args['name']}", notify, lambda: None)
        return r.text if r else f"Не нашёл программу «{args['name']}»."
    if name == "open_file":
        import os
        if is_unc_path(args["path"]) or has_ads_stream(args["path"]):
            return "Сетевые пути и скрытые потоки NTFS этим действием не открываю."
        if is_executable(args["path"]):
            return "Программы и скрипты этим действием не запускаю — запусти их сам."
        if not os.path.exists(args["path"]):
            return f"Не нашёл «{args['path']}»."
        os.startfile(args["path"])
        return "Открыл."
    if name == "open_settings":
        winctl.open_path(f"ms-settings:{args['page']}")
        return "Открыл параметры."
    if name == "set_volume":
        r = commands.handle(f"громкость {args['percent']}", notify, lambda: None)
        return r.text if r else "Не получилось поменять громкость."
    if name == "set_brightness":
        r = commands.handle(f"яркость {args['percent']}", notify, lambda: None)
        return r.text if r else "Не получилось поменять яркость."
    if name == "set_theme":
        r = commands.handle("включи тёмную тему" if args["mode"] == "dark" else "включи светлую тему",
                            notify, lambda: None)
        return r.text if r else "Не получилось поменять тему."
    if name == "close_window":
        hwnds = winctl.find_windows([args["title"]])
        if not hwnds:
            return f"Не нашёл окно «{args['title']}»."
        first = hwnds[0]
        hwnd = first[0] if isinstance(first, (tuple, list)) else first
        winctl.close_window(hwnd)
        return "Закрыл окно."
    if name == "set_service":
        res = winctl.set_service(args["name"], args["on"])
        ok, msg = res if isinstance(res, (tuple, list)) else (bool(res), "")
        if ok:
            return msg or "Готово."
        return msg or "Не получилось: нужны права администратора или службы нет."
    if name == "run_powershell":
        ok, out = winctl.ps(args["script"], timeout=120)
        return (out or ("Готово." if ok else "Команда не выполнилась."))[:1500]
    raise ValueError(f"неизвестное действие {name}")
