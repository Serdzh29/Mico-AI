"""Внешние MCP-серверы как агент Mico. Два сервера:
  win — Windows-MCP: окна, клики, ввод текста, PowerShell, файлы, реестр, процессы (имена win_<Инструмент>);
  web — Playwright MCP: браузер Edge через установленный Edge, страницы, формы, вкладки (имена web_<Инструмент>).

Инструменты берутся у сервера при запуске (tools/list), а не из списка в коде. Риск каждого инструмента
задаёт таблица здесь; неизвестный инструмент — опасный, пока его не разберём.

Разрешения те же, что у всех действий Mico (win/osagent.py):
  open   — без «да» (снимки, чтение списков, переход по адресу);
  change — только после «да» (клики, ввод, окна, буфер);
  danger — только после «да»; для PowerShell скрипт проверяется заранее (запрещённое не выполняем).

Серверы запускаются отдельными процессами и получают от Mico только вызовы. Телеметрия Windows-MCP выключена.
Node.js (для npx) и uv (для uvx) Mico скачивает сама в свою папку — см. win/runtime.py.
Работают только при включённом агенте и принятом соглашении (win/agentaccess.py); каждый сервер включается отдельно.
Чистая логика проверяется на любой машине; запуск и работа на Windows — проверка владельца."""
import re, shlex, sys, threading, time

from win import agentaccess, mcpclient, runtime

OPEN, CHANGE, DANGER = "open", "change", "danger"        # те же значения, что в osagent
RESULT_MAX = 6000               # результат, который видит модель (дерево элементов и страницы — длинные)
VALUE_MAX = 4000                # самое длинное значение аргумента
ABOUT_MAX = 160                 # описание инструмента в подсказке модели, в символах
CONFIRM_TEXT_MAX = 300          # сколько вводимого текста показываем в вопросе «да/нет»
NAME_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,40}")

SERVERS = {
    "win": {"prefix": "win_", "cmd": "uvx --from windows-mcp==0.9.0 windows-mcp serve", "cfg": "win_mcp_cmd",
            "title": "Windows-MCP"},
    "web": {"prefix": "web_", "cmd": "npx -y @playwright/mcp@0.0.86 --browser msedge --isolated", "cfg": "web_mcp_cmd",
            "title": "Playwright (браузер Edge)"},
}

WIN_RISK = {
    "Snapshot": OPEN, "Screenshot": OPEN, "DisplayInventory": OPEN,
    "ControlStatus": OPEN, "Wait": OPEN, "WaitFor": OPEN,
    # Scrape сам ходит в интернет по адресу от модели: через адрес можно унести данные — только после «да»
    "Scrape": CHANGE,
    "Scroll": OPEN, "Move": OPEN,
    "Click": CHANGE, "Type": CHANGE, "Shortcut": CHANGE,
    "MultiSelect": CHANGE, "MultiEdit": CHANGE, "Notification": CHANGE, "Clipboard": CHANGE, "App": CHANGE,
    "PowerShell": DANGER, "FileSystem": DANGER, "Registry": DANGER, "Process": DANGER,
}
# Режимы, которые только читают: без «да». Остальные режимы — по таблице выше.
WIN_OPEN_MODES = {"FileSystem": {"list", "info", "search"}, "Registry": {"get", "list"},
                  "Process": {"list"}, "App": {"launch"}}
# Ограниченный список безопасных приложений, которые можно запустить без дополнительного «да».
# Произвольные EXE, оболочки и любые пути по-прежнему требуют подтверждения.
SAFE_APP_EXECUTABLES = {"notepad.exe", "calc.exe", "mspaint.exe", "explorer.exe"}
DANGEROUS_APP_NAMES = {"cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe",
                       "wt", "wt.exe", "windows terminal", "terminal", "mshta", "mshta.exe",
                       "regedit", "regedit.exe", "wscript", "wscript.exe", "cscript", "cscript.exe",
                       "command prompt", "командная строка"}

WEB_RISK = {
    "browser_snapshot": OPEN, "browser_take_screenshot": OPEN, "browser_navigate": OPEN,
    "browser_navigate_back": OPEN, "browser_wait_for": OPEN, "browser_console_messages": OPEN,
    "browser_resize": OPEN, "browser_network_requests": OPEN, "browser_find": OPEN,
    "browser_click": CHANGE, "browser_type": CHANGE, "browser_fill_form": CHANGE,
    "browser_select_option": CHANGE, "browser_press_key": CHANGE, "browser_hover": CHANGE,
    "browser_drag": CHANGE, "browser_drop": CHANGE, "browser_handle_dialog": CHANGE, "browser_close": CHANGE,
    "browser_mouse_click_xy": CHANGE, "browser_mouse_drag_xy": CHANGE, "browser_mouse_move_xy": CHANGE,
    "browser_pdf_save": CHANGE, "browser_emulate_media": CHANGE,
    "browser_file_upload": DANGER, "browser_evaluate": DANGER, "browser_run_code_unsafe": DANGER,
    "browser_network_request": DANGER,
}

# Аргументы, которые нельзя печатать в журнале (текст может быть паролем).
HIDDEN_ARGS = {"text", "content", "value", "values", "fields", "command", "script", "password"}

# Фразы, по которым просьба похожа на задачу для агента (как wants_action в osagent).
WIN_HINT = re.compile(
    r"нажм|кликн|щелкн|щёлкн|введи|впиши|напиш\w* (в|во|на)\b|напечата|заполни|отправь|скопируй|вставь|"
    r"перетащи|прокрути|листни|скриншот|снимок экрана|сделай снимок|переключись|перейди в окно|"
    r"запусти|установи|удали|переименуй|создай (файл|папку)|скачай|выполни|реестр|процесс|"
    r"\bворд\w*|\bword\b|excel|эксель|блокнот|телеграм|telegram|проводник|в окне|на экране|в программе|в приложении")
WEB_HINT = re.compile(
    r"сайт|браузер|вкладк|страниц|ссылк|ютуб|youtube|яндекс\w* (почт|диск|маркет)|гугл\w* (форм|почт|таблиц)|"
    r"открой\w* (в )?(браузер|сайт)|зайди на|зайди в|на сайте|веб-?форм")


def prefix(server="win"):
    return SERVERS[server]["prefix"]


def wants(q, server=None):
    """Похожа ли просьба на задачу для агента. server=None — любой из серверов."""
    ql = (q or "").lower().replace("ё", "е")
    if server in (None, "win") and WIN_HINT.search(ql):
        return True
    return server in (None, "web") and bool(WEB_HINT.search(ql))


def risk(tool, args=None, server="win"):
    """Разрешение для вызова инструмента с этими аргументами."""
    args = args or {}
    if server == "web":
        if tool == "browser_tabs":                          # список вкладок — без «да», остальное меняет окна
            return OPEN if args.get("action") in (None, "list") else CHANGE
        return WEB_RISK.get(tool, DANGER)
    if tool == "App" and args.get("mode") == "launch":
        target = str(args.get("name") or args.get("executable") or "").strip().strip('"').lower()
        if target in DANGEROUS_APP_NAMES or any(d in target for d in ("powershell", "cmd.exe", "mshta", "regedit")):
            return DANGER
    if tool in WIN_OPEN_MODES and args.get("mode") in WIN_OPEN_MODES[tool]:
        return OPEN
    if tool == "App" and args.get("mode") == "launch_executable":
        executable = str(args.get("executable") or "").strip().strip('"')
        # Только короткое имя из белого списка. Путь/аргументы/неизвестный exe требуют «да».
        import ntpath
        base = ntpath.basename(executable).lower()
        if executable and base == executable.lower() and base in SAFE_APP_EXECUTABLES and not args.get("args"):
            return OPEN
    return WIN_RISK.get(tool, DANGER)


def _py_type(prop):
    t = prop.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), None)
    if t is None:
        options = prop.get("anyOf") or prop.get("oneOf") or []
        types = [o.get("type") for o in options if isinstance(o, dict) and o.get("type") not in (None, "null")]
        t = types[0] if types else None
    return {"string": str, "integer": int, "number": float, "boolean": bool,
            "array": list, "object": dict}.get(t, str)


def _enum_of(prop):
    if isinstance(prop.get("enum"), list):
        return [str(v) for v in prop["enum"]]
    for opt in (prop.get("anyOf") or prop.get("oneOf") or []):
        if isinstance(opt, dict) and isinstance(opt.get("enum"), list):
            return [str(v) for v in opt["enum"]]
    return None


def spec_of(tool, server="win"):
    """Запись каталога для инструмента сервера. None — имя не подходит."""
    name = tool.get("name")
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        return None
    schema = tool.get("inputSchema") or {}
    props = schema.get("properties") or {}
    about = " ".join(str(tool.get("description") or name).split())[:ABOUT_MAX]
    if server == "win" and name == "App":
        about = ("Запуск приложения. Предпочитай один вызов mode=launch, name='Notepad' для Блокнота. "
                 "Для EXE используй только mode=launch_executable, executable='notepad.exe'. "
                 "Не смешивай name и executable, не пробуй несколько вариантов подряд.")
    elif server == "win" and name == "Type":
        about = ("Ввод текста в окно. Передай text и при необходимости loc/label и press_enter=true. "
                 "Если поле ввода уже в фокусе (например, после клика по чату), достаточно передать text и press_enter.")
    return {
        "mcp": True, "server": server, "tool": name, "risk": risk(name, None, server),
        "args": {k: _py_type(v if isinstance(v, dict) else {}) for k, v in props.items()},
        "required": [k for k in (schema.get("required") or []) if k in props],
        "enums": {k: _enum_of(v) for k, v in props.items() if isinstance(v, dict) and _enum_of(v)},
        "about": about[:ABOUT_MAX],
    }


def _as_bool(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "да", "1", "yes"):
        return True
    if s in ("false", "нет", "0", "no"):
        return False
    return None


def _normalize_mcp_aliases(spec, args):
    """Исправляет частые мелкие неточности LLM в аргументах Windows-MCP и Playwright:
    x/y → loc:[x,y], element/id → label, enter/submit → press_enter, 'ctrl+f' ↔ ['ctrl','f']."""
    props = spec.get("args") or {}
    if "loc" in props and args.get("loc") is None:
        if args.get("x") is not None and args.get("y") is not None:
            try:
                args["loc"] = [int(round(float(args["x"]))), int(round(float(args["y"])))]
            except (TypeError, ValueError):
                pass
        else:
            for alt in ("coords", "coordinates", "point", "pos", "position"):
                if args.get(alt) is not None:
                    args["loc"] = args[alt]
                    break
    if "label" in props and args.get("label") is None:
        for alt in ("element_id", "id", "index"):
            if args.get(alt) is not None:
                args["label"] = args[alt]
                break
    if "press_enter" in props and args.get("press_enter") is None:
        for alt in ("enter", "submit", "send"):
            if args.get(alt) is not None:
                args["press_enter"] = args[alt]
                break
    if "text" in props and args.get("text") is None:
        for alt in ("value", "message", "content", "input"):
            if args.get(alt) is not None:
                args["text"] = args[alt]
                break
    for key_field in ("shortcut", "keys"):
        if key_field in props:
            if args.get(key_field) is None:
                for alt in ("shortcut", "keys", "hotkey", "combo", "key"):
                    if alt != key_field and args.get(alt) is not None:
                        args[key_field] = args[alt]
                        break
            val = args.get(key_field)
            if props[key_field] is list and isinstance(val, str):
                parts = [p.strip() for p in re.split(r"[+\s]+", val.strip()) if p.strip()]
                if parts:
                    args[key_field] = parts
            elif props[key_field] is str and isinstance(val, (list, tuple)):
                args[key_field] = "+".join(str(p).strip() for p in val if str(p).strip())
    return args


def validate_args(spec, args):
    """Проверка и нормализация аргументов перед отправкой серверу."""
    if not isinstance(args, dict):
        raise ValueError("аргументы должны быть объектом")
    args = _normalize_mcp_aliases(spec, dict(args))
    if spec.get("server") == "win" and spec.get("tool") == "App":
        mode = str(args.get("mode") or "").strip().lower()
        # Модель иногда передаёт executable в режиме launch. Приводим такую форму к корректному режиму.
        if mode == "launch" and not args.get("name") and args.get("executable"):
            args["mode"] = "launch_executable"
            mode = "launch_executable"
        elif mode == "launch" and args.get("name"):
            args.pop("executable", None)  # name — единственный допустимый параметр для Start-меню
        if mode == "launch_executable":
            if not args.get("executable") and args.get("name"):
                args["executable"] = args["name"]
            args.pop("name", None)
    out = {}
    for key, typ in spec["args"].items():
        if args.get(key) is None:
            if key in spec["required"]:
                raise ValueError(f"не хватает параметра «{key}»")
            continue
        v = args[key]
        if typ is bool:
            b = _as_bool(v)
            if b is None:
                raise ValueError(f"«{key}» должно быть да или нет")
            v = b
        elif typ in (int, float):
            if isinstance(v, bool):
                raise ValueError(f"«{key}» должно быть числом")
            try:
                v = int(v) if typ is int else float(v)
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"«{key}» должно быть числом")
            if typ is float and not __import__("math").isfinite(v):
                raise ValueError(f"«{key}» должно быть конечным числом")
        elif typ is list:
            if isinstance(v, (list, tuple)):
                v = list(v)
            elif isinstance(v, str):
                v = v.strip()                       # сервер сам разбирает строки вида «[10, 20]»
            else:
                raise ValueError(f"«{key}» должно быть списком")
        elif typ is dict:
            if not isinstance(v, dict):
                raise ValueError(f"«{key}» должно быть объектом")
        else:
            v = str(v)
            if len(v) > VALUE_MAX:
                raise ValueError(f"«{key}» слишком длинное")
            allowed = spec["enums"].get(key)
            if allowed:
                match = next((a for a in allowed if a.lower() == v.strip().lower()), None)
                if match is None:
                    raise ValueError(f"«{key}» может быть: {', '.join(allowed)}")
                v = match
        out[key] = v
    return out


def _clip_text(val, limit=CONFIRM_TEXT_MAX):
    text = str(val or "")
    more = f" (и ещё {len(text) - limit} симв.)" if len(text) > limit else ""
    return f"«{text[:limit]}»{more}"


def describe(tool, args, full=False):
    """Понятная русская фраза для пользователя и журнала (без технических английских названий и сырых параметров).
    full=True — вопрос «да/нет»: показываем вводимый текст (до 300 символов), кроме паролей.
    full=False — журнал и сводка: вводимый текст скрыт."""
    a = dict(args or {})
    if tool == "PowerShell":
        return "выполнить команду PowerShell в Windows:\n" + str(a.get("command") or a.get("script") or "")
    if tool == "App":
        mode = str(a.get("mode") or "launch").strip().lower()
        target = str(a.get("name") or a.get("executable") or a.get("title") or "").strip()
        if mode in ("switch", "focus", "activate"):
            return f"переключиться на «{target}»" if target else "переключиться на окно"
        if mode in ("resize", "move"):
            return f"изменить окно «{target}»" if target else "изменить размер окна"
        return f"открыть «{target}»" if target else "открыть приложение"
    if tool in ("Snapshot", "Screenshot", "DisplayInventory", "ControlStatus"):
        return "посмотреть, что на экране"
    if tool in ("Wait", "WaitFor"):
        return "подождать немного"
    if tool == "Click":
        el = str(a.get("name") or a.get("element") or "").strip()
        btn = str(a.get("button") or "left").strip().lower()
        clicks = int(a.get("clicks") or 1) if str(a.get("clicks") or "1").isdigit() else 1
        verb = "дважды нажать" if clicks >= 2 else ("нажать правой кнопкой" if btn == "right" else "нажать")
        if el and not el.isdigit():
            return f"{verb} на «{el[:60]}»"
        return f"{verb} на элемент в окне"
    if tool == "Type":
        raw_text = a.get("text")
        enter = bool(a.get("press_enter"))
        tail = " и отправить" if enter else ""
        if full and raw_text is not None:
            return f"написать {_clip_text(raw_text)}{tail}"
        n = len(str(raw_text or ""))
        return f"ввести текст (скрыто, {n} симв.){tail}"
    if tool == "MultiEdit":
        return "заполнить поля в окне"
    if tool == "MultiSelect":
        return "выбрать элементы в окне"
    if tool == "Shortcut":
        keys = a.get("shortcut") or a.get("keys") or ""
        combo = "+".join(str(k).upper() for k in keys) if isinstance(keys, (list, tuple)) else str(keys).upper()
        return f"нажать сочетание {combo}" if combo else "нажать сочетание клавиш"
    if tool in ("Key", "browser_press_key"):
        key = str(a.get("key") or "").strip()
        return f"нажать клавишу {key}" if key else "нажать клавишу"
    if tool == "Scroll":
        d = str(a.get("direction") or "").strip().lower()
        dir_ru = {"down": "вниз", "up": "вверх", "left": "влево", "right": "вправо"}.get(d, "")
        return f"прокрутить {dir_ru}".strip()
    if tool == "Move":
        return "навести курсор"
    if tool == "Clipboard":
        mode = str(a.get("mode") or "").strip().lower()
        return "скопировать в буфер обмена" if mode in ("set", "write", "copy") else "прочитать буфер обмена"
    if tool == "Notification":
        return "показать уведомление"
    if tool == "Scrape":
        url = str(a.get("url") or "").strip()
        return f"прочитать страницу «{url[:70]}»" if url else "прочитать веб-страницу"
    if tool == "FileSystem":
        op = str(a.get("mode") or a.get("action") or "").strip().lower()
        path = str(a.get("path") or a.get("source") or "").strip()
        if op in ("list", "info", "search", "read", "get"):
            return f"посмотреть файлы в «{path[:60]}»" if path else "посмотреть файлы"
        if op in ("delete", "remove"):
            return f"удалить «{path[:60]}»" if path else "удалить файл"
        return f"изменить файл «{path[:60]}»" if path else "выполнить действие с файлами"
    if tool == "Process":
        op = str(a.get("mode") or a.get("action") or "").strip().lower()
        name = str(a.get("name") or a.get("pid") or "").strip()
        if op in ("list", "get"):
            return "посмотреть запущенные программы"
        return f"завершить программу «{name[:50]}»" if name else "управлять процессами"
    if tool == "Registry":
        op = str(a.get("mode") or a.get("action") or "").strip().lower()
        return "проверить параметр в реестре" if op in ("get", "list", "read") else "изменить параметр в реестре"
    if tool == "browser_navigate":
        url = str(a.get("url") or "").strip()
        return f"открыть сайт «{url[:70]}»" if url else "открыть страницу в браузере"
    if tool == "browser_navigate_back":
        return "вернуться на предыдущую страницу"
    if tool in ("browser_snapshot", "browser_take_screenshot", "browser_wait_for", "browser_find"):
        return "посмотреть страницу в браузере"
    if tool in ("browser_click", "browser_mouse_click_xy"):
        el = str(a.get("element") or "").strip()
        return f"нажать на «{el[:60]}» на странице" if el else "нажать на элемент на странице"
    if tool == "browser_type":
        raw_text = a.get("text")
        enter = bool(a.get("submit") or a.get("press_enter"))
        tail = " и отправить" if enter else ""
        if full and raw_text is not None:
            return f"написать {_clip_text(raw_text)} на странице{tail}"
        return f"ввести текст на странице (скрыто, {len(str(raw_text or ''))} симв.){tail}"
    if tool == "browser_fill_form":
        return "заполнить поля формы на странице"
    if tool == "browser_select_option":
        return "выбрать вариант в списке на странице"
    if tool == "browser_tabs":
        return "управлять вкладками браузера"
    if tool == "browser_close":
        return "закрыть вкладку браузера"
    # Запасной вариант для любых других инструментов (без сырого английского мусора)
    return "выполнить действие на компьютере"


# --- запуск серверов и их состояние (по одному на сервер) ---

# t0 — когда начался запуск, total — сколько строк вывода пришло всего (в log хранится только хвост):
# по ним окно агента считает этапы и шкалу скачивания (win/agentsetup.py).
# own — клиент создан здесь (а не подставлен тестом): перед запуском готовим Node.js или uv (win/runtime.py)
_state = {s: {"client": None, "tools": None, "error": "", "starting": False, "stage": "", "log": [], "t0": 0.0,
              "total": 0, "run": 0, "own": False} for s in SERVERS}
LOG_SHOWN = 8                    # сколько последних строк вывода показываем в окне агента
_lock = threading.Lock()


def command(cfg, server="win"):
    """Команда запуска: из настроек или стандартная. Пустая строка в настройках — стандартная."""
    raw = str((cfg or {}).get(SERVERS[server]["cfg"]) or "").strip()
    return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'" else t
            for t in shlex.split(raw or SERVERS[server]["cmd"], posix=False)]   # кавычки вокруг пути с пробелами снимаем


GATE = {"win": "win_mcp_on", "web": "web_mcp_on"}     # переключатель каждого сервера в настройках


def enabled(cfg, server="win"):
    """Сервер доступен агенту: агент включён и соглашение принято (win/agentaccess.py), и этот сервер включён.
    Windows-MCP и Playwright включаются по отдельности; оба работают только вместе с включённым агентом."""
    return agentaccess.can_run(cfg or {}) and bool((cfg or {}).get(GATE[server], False))


def set_client(client, server="win"):
    """Подставляет клиент (тесты или своя команда). Сбрасывает список инструментов. Такой клиент не готовим."""
    with _lock:
        _state[server].update(client=client, tools=None, error="", own=False, stopped=False)


def last_error(server="win"):
    return _state[server].get("error", "")


def warm_up(cfg, on_ready=None, on_error=None, server="win"):
    """Запускает сервер в фоне и отдаёт его инструменты в on_ready(список записей). Повторный вызов ничего не делает,
    если сервер уже запущен или запускается. На не-Windows без подставленного клиента Windows-MCP не запускается."""
    st = _state[server]
    with _lock:
        if st["tools"] is not None or st["starting"]:
            return
        if st["client"] is None:
            if server == "win" and sys.platform != "win32":
                st["error"] = "Windows-MCP работает только в Windows"
                if on_error:
                    on_error(st["error"])
                return
            st["client"] = mcpclient.StdioClient(command(cfg, server), label=SERVERS[server]["title"],
                                                 on_stage=lambda t, s=server: _set_stage(s, t),
                                                 on_log=lambda l, s=server: _add_log(s, l))
            st["own"] = True
        st.update(starting=True, error="", stage="запускаю", log=[], t0=time.time(), total=0, stopped=False)
        st["run"] += 1
        run_id = st["run"]
        client = st["client"]
        own = bool(st.get("own"))
        launch = command(cfg, server) if own else None   # каждый раз из настроек: команду могли поменять

    def _callback(fn, arg):
        """Ошибка в колбэке (например, окно настроек уже закрыто) не должна помечать сервер как сломанный."""
        if fn:
            try:
                fn(arg)
            except Exception:
                pass

    def run():
        tools, err = None, ""
        try:
            if own:                     # свой процесс: найти или скачать Node.js и uv (первый раз — минута)
                argv, paths = runtime.prepare(launch, on_stage=lambda t: _set_stage(server, t),
                                              on_log=lambda l: _add_log(server, l))
                with _lock:
                    stopped = st["run"] != run_id
                if stopped:
                    return                              # пока качали, сервер выключили: процесс не запускаем
                env = runtime.env(mcpclient.server_env(), paths)
                if server == "win":
                    # Отключаем встроенное окно подтверждения Windows-MCP («AI is about to take control...»):
                    # согласие и политика безопасности уже управляются самим Mico AI.
                    env["WINDOWS_MCP_CONTROL"] = "false"
                client.argv, client.env = argv, env
            tools = [s for s in (spec_of(t, server) for t in client.start()) if s]
        except Exception as e:
            err = str(e) or e.__class__.__name__
        with _lock:
            current = st["run"] == run_id               # сервер не остановили и не перезапустили, пока он стартовал
            if current:
                st["starting"] = False
                if err:
                    st["error"] = err
                else:
                    st["tools"] = tools
        if not current:
            return                                      # остановленный запуск молчит: ни «готово», ни ошибки «закрылся»
        if err:
            _callback(on_error, err)
        else:
            _callback(on_ready, tools)

    threading.Thread(target=run, daemon=True).start()


def ready(server="win"):
    return _state[server].get("tools") is not None


def _set_stage(server, text):
    _state[server]["stage"] = text


def _add_log(server, line):
    st = _state[server]
    with _lock:
        st["log"].append(line)
        del st["log"][:-200]                       # помним немного: окну нужен только хвост
        st["total"] = st.get("total", 0) + 1       # счётчик всех строк: по нему видно, какие строки новые


def progress(server="win"):
    """Что сейчас происходит при запуске: этап и последние строки вывода сервера (скачивание uvx/npx)."""
    st = _state[server]
    with _lock:
        lines = list(st.get("log") or [])
        return {"stage": st.get("stage") or "", "log": lines[-LOG_SHOWN:], "lines": lines,
                "total": int(st.get("total") or 0), "t0": float(st.get("t0") or 0.0),
                "starting": bool(st.get("starting")), "ready": st.get("tools") is not None,
                "error": st.get("error") or ""}


def starting(server="win"):
    """Сервер сейчас запускается (первый запуск через uvx или npx идёт минуты)."""
    return bool(_state[server].get("starting"))


def tool_count(server="win"):
    """Сколько инструментов сервер отдал Mico при запуске."""
    return len(_state[server].get("tools") or [])


def call(tool, args, server="win"):
    """Выполняет инструмент сервера. Ошибки — McpError с понятным текстом."""
    client = _state[server].get("client")
    if client is None or (_state[server].get("stopped") and _state[server].get("tools") is None):
        # остановленный сервер не поднимаем тихо заново: поднимает его только warm_up (включён агент)
        raise mcpclient.McpError(f"{SERVERS[server]['title']} не запущен: включи режим агента и подожди, пока запустится")
    return client.call(tool, args)


def stop(server=None):
    """Останавливает один сервер или оба (server=None)."""
    for name in ([server] if server else list(SERVERS)):
        st = _state[name]
        with _lock:
            st["run"] += 1                             # запуск, который ещё идёт, больше не считается текущим
            client = st["client"]
            own = bool(st.get("own"))
            st.update(tools=None, starting=False, error="", stage="", log=[], total=0, t0=0.0, stopped=True)
            if own:
                st["client"] = None
                st["own"] = False
        if client is not None:
            client.stop()
