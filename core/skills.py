"""Навыки Mico AI: под каждую задачу — свой набор инструментов (действий из win/osagent.CATALOG).

Модель не видит весь каталог сразу. Для просьбы выбираются только навыки, которые на неё похожи,
и только их инструменты попадают в подсказку. Так короче подсказка, меньше ошибок и меньше лишних действий.

Добавить навык — одна запись в SKILLS: имя, описание, инструменты и когда он активен.
Опасные навыки (службы, PowerShell) активны только по прямым словам, даже если просьба общая.
Чистая логика: без Qt и без Windows. Проверка — tests/test_skills_memory.py."""
import re
from collections import namedtuple

Skill = namedtuple("Skill", "name title about tools trigger danger")

_N = lambda p: re.compile(p, re.IGNORECASE)

SKILLS = [
    Skill("computer", "Программы и окна",
          "открыть программу, сайт или параметры Windows; перейти в окно, свернуть, развернуть или закрыть окно; полный экран",
          ("open_app", "open_url", "open_settings", "focus_window", "window_state", "new_tab", "close_window", "fullscreen"),
          _N(r"откр|запуст|зайд|перейд|сверни|разверни|закро|закрыть|окн|вкладк|полн\w*\s*экран|весь экран|параметр|настройк\w* windows"),
          False),
    Skill("system", "Звук, экран и тема",
          "громкость, яркость, тема Windows, музыка и пауза, следующий трек",
          ("set_volume", "set_brightness", "set_theme", "media"),
          _N(r"громк|звук|яркост|ярч|темне|светл|тём|тем[ауы]\b|тема|пауз|трек|музык|продолж|останов|стоп\b"),
          False),
    Skill("files", "Файлы",
          "найти файл или папку по имени в документах и загрузках; открыть файл или папку",
          ("search_files", "open_file"),
          _N(r"файл|папк|документ|найди|поищи|где (у меня )?(файл|документ|папк)"),
          False),
    Skill("video", "Видео",
          "включить видео на YouTube, Rutube, VK или Яндексе; управлять плеером; лайк, подписка, закрыть видео",
          ("video_open", "video_vote", "video_subscribe", "video_close", "player"),
          _N(r"видео|ролик|клип|ютуб|youtube|рутуб|rutube|субтитр|лайк|дизлайк|подпис|плеер|фильм|серия"),
          False),
    Skill("pc", "Компьютер: характеристики, обновления и настройки",
          "характеристики ПК; проверить, скачать, приостановить и снять паузу обновлений Windows; переключить настройки Windows из списка",
          ("pc_specs", "update_check", "update_download", "update_pause", "update_resume", "windows_settings", "windows_setting"),
          _N(r"характеристик|конфигураци|железо|процессор|видеокарт|оперативн|памят\w* пк|обновлени|гибернац|спящ\w* режим|настройк\w* windows|экран\w* через|приостанов|пауз\w* обновлен"),
          False),
    Skill("admin", "Службы и PowerShell",
          "включить или выключить службу Windows; выполнить команду PowerShell — только с подтверждением «да»",
          ("set_service", "run_powershell"),
          _N(r"служб|powershell|скрипт|команду powershell"),
          True),
]

# Если ни один навык не подошёл, даём безопасный набор: всё, кроме опасных навыков
FALLBACK = tuple(s.name for s in SKILLS if not s.danger)


def by_name(name):
    for s in SKILLS:
        if s.name == name:
            return s
    return None


def normalize(q):
    return (q or "").lower().replace("ё", "е")


def select(question):
    """Имена навыков, которые подходят к просьбе. Если ни один не подошёл — безопасный набор."""
    ql = normalize(question)
    picked = [s.name for s in SKILLS if s.trigger.search(ql)]
    if not picked:
        return FALLBACK
    return tuple(picked)


def tools_for(question):
    """Все действия, доступные в этом запросе, без повторов и в порядке каталога."""
    names = select(question)
    out = []
    for n in names:
        s = by_name(n)
        for t in s.tools:
            if t not in out:
                out.append(t)
    return tuple(out)


def describe_for_prompt(names):
    """Короткая строка о навыках для подсказки модели (без действий: они идут отдельно)."""
    return "; ".join(f"{s.title} — {s.about}" for s in (by_name(n) for n in names) if s)


def check_registry(catalog):
    """Список проблем реестра относительно каталога действий. Пустой список — всё в порядке."""
    problems, seen = [], set()
    names = set()
    for s in SKILLS:
        if s.name in names:
            problems.append(f"навык {s.name} записан дважды")
        names.add(s.name)
        for t in s.tools:
            if t not in catalog:
                problems.append(f"в навыке {s.name} нет действия {t}")
            seen.add(t)
    for t in catalog:
        if t not in seen:
            problems.append(f"действие {t} не входит ни в один навык")
    return problems
