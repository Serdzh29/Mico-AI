"""Свои фразы-команды: «когда я пишу „работаю“, делай …». Шаги разделяются «;».

Две дорожки добавления:
1. Точная форма «когда я пишу …, делай …» — разбирается здесь же, без модели (parse_add).
2. Обычная просьба «хочу, чтобы когда я говорю работаю, включался не беспокоить» — модель составляет фразу
   и шаги, шаги проверяются по белому списку, Mico показывает результат и спрашивает «добавить?».
   Без «да» ничего не сохраняется."""
import json, re

MAX_PHRASES = 20
MAX_SAY, MAX_DO = 60, 300

# «когда я пишу „работаю“, делай открой блокнот» — добавление своей фразы прямо в чате
ADD = re.compile(r"^когда я пишу\s+[«\"']?(?P<say>[^»\"',:]{1,60})[»\"']?\s*[:,]?\s*делай\s+(?P<do>.+)$", re.I)

# Просьба составить фразу (не точная форма): «когда я говорю …», «хочу, чтобы когда я пишу …», «запомни фразу …»
_WANT = re.compile(r"когда я\s+(пиш|говор|скаж|напиш)", re.I)
# «добавь фразу …» — прямая просьба. «сделай/хочу команду …» — только вместе с «когда» или «чтобы»,
# иначе обычный вопрос вроде «сделай команду для git» превратился бы в составление фразы
_ASK_ADD = re.compile(r"\b(добавь|запомни|создай)\b.*\bфраз\w*|\b(сделай|хочу)\b.*\b(фраз\w*|команд\w*).*\b(когда|чтобы)\b", re.I)
_ACTION = re.compile(r"делай|делать|выполн|чтобы|включ|выключ|открой|открыв|запуск|закрыв|таймер|громкост|яркост|напомни|"
                     r"не беспокоить|пауза|тём|светл", re.I)

# Шаги, которые Mico не предлагает сам, но которые можно добавить с предупреждением: их спросят «да» при каждом запуске
_DANGER = re.compile(r"powershell|пауэршелл|командн\w* строк|cmd\b|служб|реестр|удали|форматир|перезагруз|"
                     r"выключи (пк|компьютер|систему|windows)|sfc|брандмауэр", re.I)

# Что понимают шаги фраз. Совпадает со списком действий плана (planner.ALLOWED): только то, что разбирает brain.
PHRASE_PROMPT = """Ты составляешь «свою фразу-команду» для помощника Mico AI на Windows. Человек описал, что хочет.
Ответь ТОЛЬКО JSON вида {{"say": "фраза, которую человек будет писать", "steps": ["шаг 1", "шаг 2"]}}
Каждый шаг — короткая команда по-русски только из этих видов: «открой <программа или сайт>», «громкость <число>»,
«яркость <число>», «включи тёмную тему», «включи светлую тему», «таймер на <N> минут», «напомни через <N> минут <текст>»,
«следующий трек», «пауза», «сверни все окна», «не беспокоить», «проверь обновления», «выключи звук».
Фраза — до 60 знаков. Не больше {max} шагов. Если просьба не про эти действия — верни пустой список шагов.

Просьба: {query}"""

PHRASE_MAX_STEPS = 5


def parse_add(ql):
    """«когда я пишу …, делай …» → (say, do) или None, если это не добавление фразы."""
    m = ADD.match(" ".join((ql or "").split()))
    if not m:
        return None
    say, do = m.group("say").strip(), m.group("do").strip()
    return (say, do) if valid(say, do) else None


def wants_phrase(q):
    """Просьба составить фразу-команду (не точная форма «когда я пишу …, делай …»)."""
    s = " ".join((q or "").split())
    if not s or parse_add(s):
        return False
    return bool((_WANT.search(s) and _ACTION.search(s)) or _ASK_ADD.search(s))


def norm(text):
    return " ".join(re.sub(r"[^\w\s]", " ", (text or "").lower().replace("ё", "е")).split())


def valid(say, do):
    say, do = (say or "").strip(), (do or "").strip()
    return bool(say and do) and len(say) <= MAX_SAY and len(do) <= MAX_DO


def steps(do):
    return [s.strip() for s in do.split(";") if s.strip()]


def find(ql, phrases):
    """Шаги для фразы, если она совпала с одной из своих; иначе None."""
    key = norm(ql)
    for p in phrases or []:
        if norm(p.get("say")) == key:
            return steps(p.get("do", ""))
    return None


# ---------- составление фразы моделью ----------

def build_prompt(query):
    return PHRASE_PROMPT.format(max=PHRASE_MAX_STEPS, query=query)


def parse_draft(raw):
    """(фраза, [шаги]) из ответа модели. ValueError, если JSON не читается или не в нужной форме."""
    m = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not m:
        raise ValueError("модель не вернула JSON")
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        raise ValueError("ответ модели не читается")
    if not isinstance(data, dict):
        raise ValueError("ответ модели не объект")
    say = str(data.get("say") or "").strip()
    raw_steps = data.get("steps")
    if not isinstance(raw_steps, list):
        raise ValueError("в ответе нет списка шагов")
    return say, [str(s).strip() for s in raw_steps if isinstance(s, str) and s.strip()]


def check_steps(step_list):
    """(разобранные шаги, предупреждения, непонятные шаги). Непонятные — с причиной.
    Понятность = шаг подходит под один из видов из PHRASE_PROMPT (planner.ALLOWED)."""
    from core import planner
    ok, warn, bad = [], [], []
    for s in step_list:
        if not planner.ALLOWED.match(s):
            bad.append(s)
            continue
        ok.append(s)
        if planner.is_danger(s) or _DANGER.search(s):
            warn.append(s)
    return ok, warn, bad


def draft(query, ask_model, phrases):
    """Фраза и шаги по просьбе. Возвращает dict {say, do, steps, danger}. ValueError — с понятной причиной для человека."""
    if ask_model is None:
        raise ValueError("Чтобы составить фразу, нужна модель Mico AI. Попробуй позже или запиши фразу в настройках.")
    try:
        say, step_list = parse_draft(ask_model(build_prompt(query)))
    except ValueError:
        raise ValueError("Не понял, что именно сделать. Опиши проще, например: «когда я пишу работаю, включи не беспокоить».")
    if not say or not step_list:
        raise ValueError("Не понял, какую фразу запомнить и что делать. Опиши проще, например: "
                         "«когда я пишу работаю, включи не беспокоить».")
    ok, warn, bad = check_steps(step_list)
    if bad:
        raise ValueError("Не понял шаги: " + "; ".join(f"«{s}»" for s in bad) +
                         ". Я умею открывать программы и сайты, менять громкость и яркость, тему, включать таймер, "
                         "напоминания и «не беспокоить». Опиши проще.")
    return _checked(say, ok, warn, phrases)


def _checked(say, ok, warn, phrases):
    """Общая проверка фразы и шагов: длина, лимит, дубликаты. Один путь и для составленной моделью, и для точной формы."""
    if len(ok) > PHRASE_MAX_STEPS:
        ok = ok[:PHRASE_MAX_STEPS]
    do = "; ".join(ok)
    if not valid(say, do):
        raise ValueError("Фраза или шаги получились слишком длинными. Скажи короче.")
    if len(phrases or []) >= MAX_PHRASES:
        raise ValueError(f"Можно добавить не больше {MAX_PHRASES} фраз. Удали лишнюю в ⚙ Настройки → Свои фразы.")
    if find(say, phrases) is not None:
        raise ValueError(f"Фраза «{say}» уже есть. Удали старую в ⚙ Настройки → Свои фразы.")
    return {"say": say, "do": do, "steps": ok, "danger": warn}


def draft_exact(say, do, phrases):
    """Фраза из точной формы «когда я пишу …, делай …» — без модели, но с той же проверкой шагов, что и у составленной."""
    ok, warn, bad = check_steps(steps(do))
    if bad:
        raise ValueError("Не понял шаги: " + "; ".join(f"«{s}»" for s in bad) + ". Опиши проще.")
    if not ok:
        raise ValueError("Не понял, что делать. Укажи хотя бы одно действие после «делай».")
    return _checked(say, ok, warn, phrases)


def request_reply(q, ask_model, cfg, save_cfg):
    """Ответ чата на просьбу «хочу, чтобы когда я …»: показываем фразу и спрашиваем «добавить?».
    Сохраняем только после «да» (подтверждение — общий механизм commands._ask)."""
    from win.actions import Reply
    from win import commands
    try:
        d = draft(q, ask_model, cfg.get("custom_phrases", []))
    except ValueError as e:
        return Reply(str(e), "curious")
    warn = ""
    if d["danger"]:
        warn = (" Внимание: в фразе есть опасное действие («" + "», «".join(d["danger"]) + "»). "
                "Mico каждый раз будет спрашивать «да» перед ним.")

    def save():
        cfg.setdefault("custom_phrases", []).append({"say": d["say"], "do": d["do"]})
        save_cfg()
        return Reply(f"Запомнил: когда ты пишешь «{d['say']}» — делаю {d['do']}.", "happy")

    return commands._ask(f"Составил фразу: когда ты пишешь «{d['say']}» — делаю: {d['do']}.{warn} Добавить?", save)
