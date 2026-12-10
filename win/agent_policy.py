"""Политика действий агента (Windows-MCP и Playwright). Чистая логика (без Qt, сети и Windows) — проверяется на Linux.

Каждое действие получает один из уровней:
  READ     — только читает; выполняется сразу
  ACT      — меняет что-то обратимо и локально; выполняется сразу
  CONFIRM  — может необратимо изменить систему; только после «да»
  DENY     — не выполняется никогда (банки, кошельки, менеджеры паролей, загрузка и запуск чужих скриптов)

Правила применяются к инструментам Windows-MCP (win_*, web_*), к PowerShell и к действиям ввода.
Остальные команды Mico решает прежняя логика osagent.risk — её не трогаем.

Журнал (agent/audit.jsonl) пишется для каждого решения: что, когда, почему, результат.
Содержимое введённого текста и скриптов в журнал не попадает: только длина и хэш.
"""
import datetime
import hashlib
import json
import os
import re

READ, ACT, CONFIRM, DENY = "read", "act", "confirm", "deny"

# Окна, где ввод запрещён: банки, кошельки, платёжные шлюзы, криптобиржи, менеджеры паролей. Проверяется по заголовку окна.
SENSITIVE_WINDOW = re.compile(
    r"сбер|sberbank|тинькофф|tinkoff|т-банк|т-bank|\btbank\b|альфа-?банк|alfabank|альфа|alfa|"
    r"втб|\bvtb\b|газпромбанк|gazprombank|райффайзен|raiffeisen|совкомбанк|открытие банк|почта банк|"
    r"озон банк|ozon bank|яндекс пэй|yandex pay|юmoney|yoomoney|qiwi|paypal|stripe|сбп|\bsbp\b|"
    r"binance|bybit|\bokx\b|coinbase|kraken|кошел|wallet|metamask|exodus|phantom|ledger|trezor|"
    r"банк|bank|оплата заказа|checkout|payment|касса|"
    r"госуслуг|gosuslugi|налог\.ру|nalog\.ru|"
    r"1password|keepass|bitwarden|lastpass|dashlane|password|парол|sign in|log in|авторизац|вход в аккаунт",
    re.IGNORECASE)

# Адреса, по которым агент не переходит и не скрейпит: банки, платёжки, крипто, госуслуги, локальные файлы и внутренняя сеть.
SENSITIVE_URL = re.compile(
    r"(?:^file://|^javascript:|^data:|"
    r"://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|"
    r"169\.254\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)(?::\d+)?(?:/|$)|"
    r"sberbank|online\.sberbank|tbank\.ru|tinkoff\.ru|alfabank|vtb\.ru|gazprombank|raiffeisen|"
    r"yoomoney|pay\.yandex|paypal\.com|stripe\.com|binance\.com|bybit\.com|okx\.com|coinbase\.com|"
    r"gosuslugi\.ru|esia\.gosuslugi|nalog\.gov\.ru|1password\.com|bitwarden\.com|lastpass\.com)",
    re.IGNORECASE)

# Поля ввода с чувствительными секретами (пароль, CVV, PIN, номер карты, seed-фраза, одноразовый код).
SENSITIVE_FIELD = re.compile(
    r"password|passwd|парол|cvv|cvc|pin-?code|пин-?код|номер\s+карты|card\s*number|"
    r"seed\s*phrase|сид-?фраз|secret\s*key|private\s*key|секретн\w*\s+ключ|код\s+из\s+смс|\botp\b|2fa",
    re.IGNORECASE)

# Действия ввода: в банковском окне и в окне с паролями — запрещены.
INPUT_TOOLS = {"Click", "Type", "MultiEdit", "MultiSelect", "Shortcut", "Scroll", "Move"}
UI_INPUT_NAMES = {"player", "video_vote", "video_subscribe", "video_close"}   # уже не MCP, но тоже ввод

# Надписи кнопок, после которых нужно «да»: отправка, оплата, удаление, публикация, лайк, коммент.
IRREVERSIBLE_LABEL = re.compile(
    r"отправ|send|оплат|pay|купит|buy|заказ|order|удал|delete|remove|publish|опублик|подтверд|confirm|"
    r"перевест|transfer|подписат|subscribe|отписат|лайк|\blike\b|коммент|comment|репост|repost", re.IGNORECASE)

# Во всём PowerShell: загрузка и немедленный запуск чужого кода, обход Defender/политик — запрещено полностью.
PS_DENY = re.compile(
    r"(invoke-expression|\biex\b)|-encodedcommand|-enc\s|frombase64string|"
    r"(downloadstring|downloadfile|invoke-webrequest|iwr|start-bitstransfer|curl|wget)[^|\n]*\|\s*(iex|invoke-expression)|"
    r"add-mppreference|set-mppreference|disable-windowsdefender|\bcertutil\b|\bbitsadmin\b|\bmshta\b",
    re.IGNORECASE)

# Во всём PowerShell: необратимые действия — только после «да».
PS_IRREVERSIBLE = re.compile(
    r"remove-item|\bdel\b|\brd\b|\brmdir\b|format-volume|clear-disk|diskpart|format\s+[a-z]:|bcdedit|"
    r"reg\s+delete|remove-itemproperty|shutdown|restart-computer|stop-computer|set-executionpolicy|"
    r"stop-process|taskkill|net\s+user|new-localuser|set-itemproperty|new-itemproperty|"
    r"invoke-webrequest|iwr\b|downloadfile|start-bitstransfer|curl|wget",
    re.IGNORECASE)

FS_READ = {"read", "list", "search", "get", "exists", "stat", "info"}
REG_READ = {"read", "get", "list", "query"}

# Playwright (web_browser_*): чтение страницы — без «да»; ввод — как ввод Windows-MCP; остальное — по умолчанию.
WEB_READ = {"browser_snapshot", "browser_take_screenshot", "browser_wait_for", "browser_console_messages",
            "browser_network_requests", "browser_find"}
WEB_ACT = {"browser_navigate", "browser_navigate_back", "browser_resize"}
WEB_INPUT = {"browser_click", "browser_type", "browser_fill_form", "browser_select_option", "browser_press_key",
             "browser_hover", "browser_drag", "browser_drop", "browser_handle_dialog",
             "browser_mouse_click_xy", "browser_mouse_drag_xy", "browser_mouse_move_xy"}


def _op(args):
    # Windows-MCP называет режим «mode» (FileSystem, Registry, Process); старые записи — «action» или «operation»
    a = args or {}
    return str(a.get("mode") or a.get("action") or a.get("operation") or "").strip().lower()


def _tool_name(name):
    """win_Click -> Click; web_Scrape -> Scrape; run_powershell -> PowerShell (старое имя)."""
    for pre in ("win_", "web_"):
        if name.startswith(pre):
            return name[len(pre):]
    if name in ("run_powershell",):
        return "PowerShell"
    return name


def is_governed(name):
    """Попадает ли действие под эту политику. Остальные решает osagent."""
    t = _tool_name(name)
    return name.startswith(("win_", "web_")) or t == "PowerShell" or name in UI_INPUT_NAMES


def _deobfuscate_ps(script):
    """Снимает PowerShell-экранирование обратным апострофом (`), которым обходят фильтры ключевых слов."""
    return str(script or "").replace("`", "")


def _iter_titles(active_title, active_titles=None):
    out = []
    if active_title:
        out.append(str(active_title))
    for item in (active_titles or ()):
        if item and str(item) not in out:
            out.append(str(item))
    return out


def decide(name, args=None, active_title=None, active_titles=None, active_url=None):
    """Возвращает (уровень, причина). Проверяет активное окно, окно под координатами клика, URL и чувствительные поля."""
    args = args or {}
    t = _tool_name(name)
    titles = _iter_titles(active_title, active_titles)
    target_url = str(args.get("url") or args.get("href") or active_url or "").strip()

    # Навигация и скрейпинг по банковским/платёжным/внутренним адресам запрещены всегда.
    if (name.startswith("web_") and t in ("browser_navigate",)) or t == "Scrape":
        if target_url and SENSITIVE_URL.search(target_url):
            return DENY, "Переход и чтение банковских, платёжных, государственных и локальных адресов запрещены"

    if name.startswith("web_") and t in WEB_READ:
        if active_url and SENSITIVE_URL.search(str(active_url)):
            return DENY, "Чтение банковских, платёжных или защищённых страниц запрещено"
        return READ, "Только чтение страницы"
    if name.startswith("web_") and t in WEB_ACT:
        return ACT, "Переход по адресу или размер окна браузера — обратимо"
    if name.startswith("web_") and t in WEB_INPUT:
        t = "Click" if t not in ("browser_type", "browser_fill_form") else "Type"   # ввод в браузере — как ввод Windows

    if name in UI_INPUT_NAMES or t in INPUT_TOOLS:
        for title in titles:
            if SENSITIVE_WINDOW.search(title):
                return DENY, f"Ввод в окне «{title[:60]}» запрещён: банки, кошельки и пароли не трогаем"
        if active_url and SENSITIVE_URL.search(str(active_url)):
            return DENY, "Ввод на банковских, платёжных и защищённых страницах запрещён"
        label = " ".join(str(args.get(k) or "") for k in ("name", "text", "element", "label", "ref", "field", "fields"))
        if t == "Type" and SENSITIVE_FIELD.search(label):
            return DENY, "Ввод паролей, кодов карт, PIN и одноразовых кодов запрещён"
        if t == "Click" and IRREVERSIBLE_LABEL.search(label):
            return CONFIRM, "Кнопка необратимая (отправка, оплата, удаление или реакция)"
        if name in UI_INPUT_NAMES and name in ("video_vote", "video_subscribe"):
            return ACT, "Лайк или подписка на видео — обратимо, спрашиваем по настройке osagent"
        return ACT, "Обратимый ввод"

    if t == "PowerShell":
        script = _deobfuscate_ps(args.get("command") or args.get("script") or "")
        if PS_DENY.search(script):
            return DENY, "Скрипт загружает и запускает чужой код или отключает защиту: не выполняю"
        if PS_IRREVERSIBLE.search(script):
            return CONFIRM, "Скрипт меняет систему необратимо (удаление, перезапуск, загрузка файлов)"
        return CONFIRM, "Любой PowerShell — только после «да»"

    if t == "FileSystem":
        op = _op(args)
        if op in FS_READ:
            return READ, "Чтение файлов"
        return CONFIRM, "Запись, перенос или удаление файлов — только после «да»"

    if t == "Registry":
        op = _op(args)
        if op in REG_READ:
            return READ, "Чтение реестра"
        return CONFIRM, "Изменение реестра — только после «да»"

    if t == "Process":
        if _op(args) in ("list", "get"):
            return READ, "Список процессов"
        return CONFIRM, "Завершение процесса — только после «да»"

    if t in ("Screenshot", "Snapshot", "WaitFor", "Wait", "Scrape"):
        return READ, "Только чтение экрана или страницы"

    if t in ("App", "Clipboard", "Notification"):
        return ACT, "Обратимое действие"

    return CONFIRM, "Неизвестное действие — только после «да»"


def summarize_args(name, args):
    """То, что попадает в журнал: без текста и скриптов, только длина и хэш."""
    safe = {}
    for k, v in (args or {}).items():
        s = str(v)
        if k in ("text", "value", "command", "script", "content"):
            safe[k] = {"len": len(s), "sha256": hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()[:16]}
        else:
            safe[k] = s[:120]
    return safe


def audit(appdir, name, args, level, reason, outcome=""):
    """Одна строка журнала на решение. Ошибки записи журнала не должны ломать действие."""
    try:
        folder = os.path.join(appdir, "agent")
        os.makedirs(folder, exist_ok=True)
        rec = {
            "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "action": name,
            "args": summarize_args(name, args),
            "level": level,
            "reason": reason,
            "outcome": str(outcome)[:200],
        }
        with open(os.path.join(folder, "audit.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except (OSError, ValueError):
        pass


def dry_run_lines(steps):
    """План для показа до выполнения: [(название, описание)] -> нумерованные строки."""
    return [f"{i}. {desc}" for i, (_name, desc) in enumerate(steps, 1)]


def foreground_title():
    """Заголовок активного окна: по нему проверяем банки и менеджеры паролей. Вне Windows — пусто."""
    try:
        import win32gui
        return win32gui.GetWindowText(win32gui.GetForegroundWindow()) or ""
    except Exception:
        return ""


def window_title_at(loc):
    """Заголовок корневого окна под координатами клика [x, y] — ловит клик в неактивное окно банка."""
    if not isinstance(loc, (list, tuple)) or len(loc) < 2:
        return ""
    try:
        import ctypes
        import win32gui
        x, y = int(loc[0]), int(loc[1])
        hwnd = win32gui.WindowFromPoint((x, y))
        if not hwnd:
            return ""
        root = ctypes.windll.user32.GetAncestor(hwnd, 2) or hwnd   # GA_ROOT = 2
        return win32gui.GetWindowText(root) or win32gui.GetWindowText(hwnd) or ""
    except Exception:
        return ""
