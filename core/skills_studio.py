"""Пользовательские навыки Mico Studio.

Навык — сохранённый сценарий с названием, описанием и списком шагов на естественном языке.
Выполнение не исполняет произвольный Python: цель передаётся существующему агентному циклу
Mico, поэтому действуют те же allowlist, проверки и подтверждения.
"""
import re
import unicodedata

MAX_SKILLS = 40
MAX_STEPS = 12
MAX_TITLE = 64
MAX_DESCRIPTION = 300
MAX_STEP = 240

RUN_RE = re.compile(
    r"^\s*(?:запусти|выполни|используй|активируй|начни)\s+(?:мой\s+)?(?:навык|скилл|сценарий)\s+[«\"']?(?P<name>.+?)[»\"']?\s*[.!?]*\s*$",
    re.IGNORECASE,
)
LIST_RE = re.compile(r"^\s*(?:мои\s+(?:навыки|сценарии)|список\s+(?:навыков|сценариев)|какие\s+у\s+меня\s+(?:навыки|сценарии))\s*[.!?]*$", re.I)


def slug(value):
    raw = str(value or "").strip()
    value = unicodedata.normalize("NFKD", raw.lower())
    value = "".join(c for c in value if c.isalnum() or c in " -_")
    s = re.sub(r"[-_\s]+", "-", value).strip("-")[:72]
    if not s and raw:
        import hashlib
        return "skill-" + hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:10]
    return s


def validate_skill(name, description, steps):
    name = " ".join(str(name or "").split())
    description = " ".join(str(description or "").split())
    if not name or len(name) > MAX_TITLE:
        raise ValueError(f"Название навыка должно быть от 1 до {MAX_TITLE} символов.")
    if len(description) > MAX_DESCRIPTION:
        raise ValueError(f"Описание должно быть не длиннее {MAX_DESCRIPTION} символов.")
    if isinstance(steps, str):
        steps = [line.strip(" •\t") for line in steps.splitlines() if line.strip(" •\t")]
    cleaned = [" ".join(str(s).split()) for s in (steps or []) if str(s).strip()]
    if not 1 <= len(cleaned) <= MAX_STEPS:
        raise ValueError(f"Добавь от 1 до {MAX_STEPS} шагов.")
    if any(len(s) > MAX_STEP for s in cleaned):
        raise ValueError(f"Каждый шаг должен быть не длиннее {MAX_STEP} символов.")
    # Навыки не являются исполняемыми скриптами. Не принимаем блоки кода и shell-команды.
    if any(s.startswith(("```", "powershell>", "cmd>")) for s in cleaned):
        raise ValueError("В навыках сохраняются обычные текстовые шаги, а не команды терминала или код.")
    return {"id": slug(name), "name": name, "description": description, "steps": cleaned}


def all_skills(cfg):
    result = []
    for item in (cfg or {}).get("user_skills", []) or []:
        try:
            result.append(validate_skill(item.get("name"), item.get("description", ""), item.get("steps", [])))
        except (AttributeError, TypeError, ValueError):
            continue
    return result


def get(cfg, name):
    key = slug(name)
    for skill in all_skills(cfg):
        if skill["id"] == key or skill["name"].casefold() == str(name).strip().casefold():
            return skill
    return None


def save(cfg, name, description, steps, previous_id=None):
    skill = validate_skill(name, description, steps)
    items = all_skills(cfg)
    if previous_id:
        items = [s for s in items if s["id"] != previous_id]
    duplicate = next((s for s in items if s["id"] == skill["id"]), None)
    if duplicate:
        raise ValueError("Навык с таким названием уже существует.")
    if len(items) >= MAX_SKILLS:
        raise ValueError(f"Можно сохранить не больше {MAX_SKILLS} навыков.")
    items.append(skill)
    cfg["user_skills"] = items
    return skill


def delete(cfg, name):
    key = slug(name)
    before = all_skills(cfg)
    after = [s for s in before if s["id"] != key and s["name"].casefold() != str(name).strip().casefold()]
    cfg["user_skills"] = after
    return len(after) != len(before)


def parse_run(text):
    match = RUN_RE.match(str(text or ""))
    if not match:
        return None
    return match.group("name").strip(" «»\"'")


def parse_list(text):
    return bool(LIST_RE.match(str(text or "")))


def describe(skill):
    lines = [f"Навык «{skill['name']}»"]
    if skill.get("description"):
        lines.append(skill["description"])
    lines.extend(f"{i}. {step}" for i, step in enumerate(skill.get("steps", []), 1))
    return "\n".join(lines)


def execution_prompt(skill):
    steps = "\n".join(f"{i}. {step}" for i, step in enumerate(skill["steps"], 1))
    return (
        f"Пользователь явно запустил сохранённый навык «{skill['name']}».\n"
        f"Описание: {skill.get('description') or 'не задано'}\n\n"
        f"План навыка:\n{steps}\n\n"
        "Выполни задачу через доступные инструменты Mico. Считай шаги планом, а не утверждением, что они уже выполнены. "
        "Проверяй результат каждого действия. Не пропускай шаг молча; если шаг не получается, объясни это. "
        "Запросы на изменение файлов, отправку сообщений, публикацию или изменение системных настроек "
        "должны проходить обычные подтверждения Mico. Не выполняй дополнительные действия, не описанные в задаче."
    )
