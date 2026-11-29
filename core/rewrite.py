"""Переписать выделенный текст: короче, вежливее, проще, официально, по-английски, исправить ошибки.

Здесь только логика: распознать просьбу, собрать запрос, почистить ответ модели.
Модель передаётся функцией ask(промпт) -> текст, выделение и буфер обмена — снаружи (win/selection.py)."""
import re

STYLES = {
    "short": "Сделай текст короче, сохрани смысл и важные факты.",
    "polite": "Перепиши вежливо и доброжелательно, сохрани смысл.",
    "simple": "Перепиши простыми словами и короткими предложениями, без канцелярита.",
    "formal": "Перепиши в официальном деловом стиле, сохрани смысл.",
    "english": "Переведи на английский язык, сохрани смысл и тон.",
    "fix": "Исправь орфографию, пунктуацию и грамматику, не меняя смысл.",
}
LABELS = {"short": "короче", "polite": "вежливее", "simple": "проще", "formal": "официальнее",
          "english": "по-английски", "fix": "исправить ошибки"}
_PATTERNS = [
    ("english", r"англ|english"),
    ("short", r"коротк|короче|сократ|кратко|ужми"),
    ("polite", r"вежлив"),
    ("formal", r"официальн|деловой|формальн"),
    ("simple", r"прост|понятн"),
    ("fix", r"исправ|ошибк|опечат|грамот"),
]
MAX_INPUT = 4000
_PREAMBLE = re.compile(r"^\s*(вот|конечно|хорошо|переписанный текст|исправленный текст|перевод|here is|sure)[^\n:]{0,40}:\s*",
                       re.IGNORECASE)


def detect(text):
    """Какой стиль просит человек: 'short', 'polite'… или None."""
    s = " ".join(str(text or "").lower().replace("ё", "е").split())
    for key, pat in _PATTERNS:
        if re.search(pat, s):
            return key
    return None


def build_prompt(text, style):
    return (f"{STYLES[style]}\nВерни ТОЛЬКО результат: без пояснений, заголовков и кавычек.\n\nТекст:\n{text}")


def check_input(text):
    t = (text or "").strip()
    if not t:
        raise ValueError("Выдели текст, который нужно переписать.")
    if len(t) > MAX_INPUT:
        raise ValueError(f"Выделено слишком много: максимум {MAX_INPUT} знаков.")
    return t


def clean(output, original):
    """Ответ модели -> готовый текст. None, если пусто или результат подозрительно разросся."""
    t = _PREAMBLE.sub("", str(output or "").strip(), count=1).strip()
    m = re.match(r"^[«\"'](.*?)[»\"'](\W*)$", t, re.S)      # «…» или "…" вокруг всего ответа
    if m and m.group(1).strip():
        t = m.group(1).strip() + m.group(2)
    if not t or len(t) > 3 * len(original) + 200:
        return None
    return t


def rewrite_text(text, style, ask):
    """Полный путь: проверка, запрос к модели, очистка. Понятная ошибка — в ValueError."""
    t = check_input(text)
    out = clean(ask(build_prompt(t, style)), t)
    if out is None:
        raise ValueError("Не получилось переписать. Попробуй текст покороче.")
    return out
