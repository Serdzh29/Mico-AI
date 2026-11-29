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

# Окна, где ввод запрещён: банки, кошельки, менеджеры паролей. Проверяется по заголовку окна.
SENSITIVE_WINDOW = re.compile(
    r"сбер|sberbank|тинькофф|tinkoff|т-банк|т-bank|альфа|alfa|втб|vtb|банк|bank|"
    r"кошел|wallet|metamask|exodus|phantom|ledger|trezor|"
    r"госуслуг|gosuslugi|"
    r"1password|keepass|bitwarden|lastpass|dashlane|password|парол",
    re.IGNORECASE)

# Действия ввода: в банковском окне и в окне с паролями — запрещены.
INPUT_TOOLS = {"Click", "Type", "MultiEdit", "MultiSelect", "Shortcut", "Scroll", "Move"}
UI_INPUT_NAMES = {"player", "video_vote", "video_subscribe", "video_close"}   # уже не MCP, но тоже ввод

# Надписи кнопок, после которых нужно «да»: отправка, оплата, удаление, публикация.
IRREVERSIBLE_LABEL = re.compile(
    r"отправ|send|оплат|pay|купит|buy|заказ|order|удал|delete|remove|publish|опублик|подтверд|confirm|"
    r"перевест|transfer|подписат|subscribe|отписат", re.IGNORECASE)

# Во всём PowerShell: загрузка и немедленный запуск чужого кода — запрещено полностью.
PS_DENY = re.compile(
    r"(invoke-expression|\biex\b)|-encodedcommand|-enc\s|frombase64string|"
    r"(downloadstring|downloadfile|invoke-webrequest|iwr|start-bitstransfer|curl|wget)[^|\n]*\|\s*(iex|invoke-expression)",
    re.IGNORECASE)

# Во всём PowerShell: необратимые действия — только после «да».
PS_IRREVERSIBLE = re.compile(
    r"remove-item|\bdel\b|\brd\b|\brmdir\b|format-volume|clear-disk|diskpart|format\s+[a-z]:|bcdedit|"
    r"reg\s+delete|remove-itemproperty|shutdown|restart-computer|stop-computer|set-executionpolicy|"
    r"stop-process|taskkill|net\s+user|new-localuser|set-itemproperty|new-itemproperty|"
    r"invoke-webrequest|iwr\b|downloadfile|start-bitstransfer|curl|wget",
    re.IGNORECASE)

FS_READ = {"read", "list", "search", "get", "exists", "stat"}
REG_READ = {"read", "get", "list", "query"}


def _op(args):
    return str((args or {}).get("action") or (args or {}).get("operation") or "").strip().lower()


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


def decide(name, args=None, active_title=None):
    """Возвращает (уровень, причина). active_title — заголовок активного окна, если известен."""
    args = args or {}
    t = _tool_name(name)

    if name in UI_INPUT_NAMES or t in INPUT_TOOLS:
        if active_title and SENSITIVE_WINDOW.search(active_title):
            return DENY, f"Ввод в окне «{active_title[:60]}» запрещён: банки, кошельки и пароли не трогаем"
        if t == "Click" and IRREVERSIBLE_LABEL.search(str(args.get("name") or args.get("text") or "")):
            return CONFIRM, "Кнопка необратимая (отправка, оплата или удаление)"
        if name in UI_INPUT_NAMES and name in ("video_vote", "video_subscribe"):
            return ACT, "Лайк или подписка на видео — обратимо, спрашиваем по настройке osagent"
        return ACT, "Обратимый ввод"

    if t == "PowerShell":
        script = str(args.get("command") or args.get("script") or "")
        if PS_DENY.search(script):
            return DENY, "Скрипт загружает и запускает чужой код: не выполняю"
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
        if _op(args) in ("list", "get", ""):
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
