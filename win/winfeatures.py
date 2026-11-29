"""Новые действия Mico: характеристики ПК, обновления Windows и настройки Windows.

Подключаются к win/osagent.py: записи в ACTIONS попадают в каталог действий (как и остальные), проверка просьбы
(grounded), описание для подтверждения и выполнение — здесь. Опасное (скачать, пауза, переключение) — только после «да».
"""
import re

from win import pcinfo, winsettings, wupdate

OPEN, CHANGE = "open", "change"             # те же значения, что в osagent

ACTIONS = {
    "pc_specs": {"risk": OPEN, "args": {},
                 "about": "характеристики этого ПК: процессор, память, видеокарта, диски, версия Windows"},
    "update_check": {"risk": OPEN, "args": {},
                     "about": "проверить обновления Windows и показать, что есть (ничего не скачивает и не ставит)"},
    "update_download": {"risk": CHANGE, "args": {},
                        "about": "скачать найденные обновления Windows (после проверки и «да»)"},
    "update_pause": {"risk": CHANGE, "args": {"days": int},
                     "about": "приостановить обновления Windows на N дней, до 35"},
    "update_resume": {"risk": CHANGE, "args": {},
                      "about": "снять паузу обновлений Windows"},
    "windows_settings": {"risk": OPEN, "args": {},
                         "about": "показать настройки Windows, которые можно переключить из Mico"},
    "windows_setting": {"risk": CHANGE, "args": {"name": str, "value": str},
                        "about": "переключить настройку Windows из списка windows_settings: value — on или off, "
                                 "для экрана и сна — число минут"},
}

# Фразы, по которым просьба похожа на эти действия. Подключаются к ACTION_HINT в osagent.
HINT = (r"обновлени\w*\s+windows|обновлени\w*\s+виндовс|проверь обновлени|проверить обновлени|"
        r"скачай обновлени|установи обновлени|приостанов\w* обновлени|пауз\w* обновлени|"
        r"возобнов\w* обновлени|характеристик|конфигураци\w* (пк|компьютер|ноут)|"
        r"какой у меня (процессор|компьютер|ноутбук)|видеокарт|оперативн\w* памят|"
        r"гибернац|спящ\w* режим|какие настройки windows|настройк\w* windows|экран\w* через")

GROUND = {
    "pc_specs": r"характеристик|конфигураци|железо|какой у меня (процессор|компьютер|ноутбук|пк)|"
                r"сколько (оперативн|памяти|озу)|видеокарт|процессор|спецификаци",
    "update_check": r"(провер|есть ли|какие|посмотр|есть)\w*[^?]{0,25}обновлен|обновлени\w*\s+(windows|виндовс|винды)",
    "update_download": r"(скач|установ)\w*\s+(эти\s+|все\s+|найден\w*\s+|обновлен)",
    "update_pause": r"(приостанов|пауз|останов)\w*[^?]{0,25}обновлен|обновлени\w*[^?]{0,25}(пауз|приостанов|останов)",
    "update_resume": r"(возобнов|продолж|сним)\w*[^?]{0,25}обновлен|обновлени\w*[^?]{0,25}(возобнов|продолж|сним)",
    "windows_settings": r"какие настройки|что (можно|умеешь)[^?]{0,30}(переключ|настро)|список настроек",
}

VERB = re.compile(r"включ|выключ|отключ|переключ|постав|сделай|измени|установи|вкл\b|выкл\b|убери|верни|сними")


def describe(name, args):
    """Фраза для подтверждения «Сделаю так: …»."""
    args = args or {}
    if name == "update_download":
        return "скачать обновления Windows"
    if name == "update_pause":
        return f"приостановить обновления Windows на {args.get('days')} дн."
    if name == "update_resume":
        return "снять паузу обновлений Windows"
    if name == "windows_setting":
        return f"изменить настройку Windows «{args.get('name')}» на {args.get('value')}"
    return name


def grounded(name, args, q):
    """Просьба действительно про это действие. Для настроек — нужно назвать именно её и глагол или число."""
    ql = (q or "").lower().replace("ё", "е")
    if name == "windows_setting":
        target = winsettings.match(ql)
        if target is None or str((args or {}).get("name", "")) != target:
            return False
        return bool(VERB.search(ql) or re.search(r"\d", ql) or "никогда" in ql)
    pattern = GROUND.get(name)
    return bool(pattern and re.search(pattern, ql))


def run(name, args, notify=lambda t: None):
    """Выполняет действие и возвращает текст для чата. Ошибки Windows — понятные строки, а не падение цикла."""
    args = args or {}
    try:
        if name == "pc_specs":
            return pcinfo.specs()
        if name == "update_check":
            return wupdate.describe_updates(wupdate.check())
        if name == "update_download":
            items = [i for i in wupdate.check() if not i["downloaded"]]
            if not items:
                return "Скачивать нечего: все найденные обновления уже скачаны или их нет."
            return wupdate.download(items, notify)
        if name == "update_pause":
            return wupdate.pause(args.get("days"))
        if name == "update_resume":
            return wupdate.resume()
        if name == "windows_settings":
            return winsettings.describe_all()
        if name == "windows_setting":
            return winsettings.apply(str(args.get("name") or ""), args.get("value", ""))
    except (wupdate.UpdateError, winsettings.SettingError, RuntimeError) as e:
        return f"Не получилось: {e}"
    raise RuntimeError(f"неизвестное действие: {name}")
