"""Чистая логика «Живой линзы» (Mico Lens): разбор команд, режимы, метаданные области и промпты.
Без Qt и без Windows-вызовов — полностью покрывается юнит-тестами."""
import re

MODES = (
    ("explain", "Объяснить"),
    ("translate", "Перевести"),
    ("ocr", "Текст"),
    ("solve", "Решить"),
)
MODE_IDS = tuple(m for m, _ in MODES)
MODE_LABELS = dict(MODES)

_LENS_RE = re.compile(
    r"^(?:(?:включи|открой|запусти|покажи)\s+)?(?:жив\w*\s+линз\w*|линз\w*(?:\s+экрана|\s+mico|\s+мико)?|mico\s+lens)\W*$"
    r"|^(?:обведи|выдели)\s+(?:область|часть|кусок|фрагмент)\s+экрана\W*$"
    r"|^(?:переведи|объясни|распознай|прочитай|реши)\s+(?:(?:через|с\s+помощью)\s+)?(?:жив\w*\s+)?линз\w*(?:\s+экрана)?\W*$"
    r"|^(?:распознай|скопируй|вытащи)\s+текст\s+(?:с\s+экрана|из\s+области(?:\s+экрана)?)\W*$",
    re.IGNORECASE,
)


def parse_command(ql):
    """Распознаёт запрос в чате на запуск Живой линзы → {'cmd': 'open_lens', 'mode': ...} или None."""
    s = " ".join(str(ql or "").lower().replace("ё", "е").strip().split())
    if not s or len(s) > 90:
        return None
    if not _LENS_RE.match(s):
        return None
    mode = "explain"
    if "перевед" in s:
        mode = "translate"
    elif any(w in s for w in ("распознай", "скопируй", "вытащи", "прочитай")):
        mode = "ocr"
    elif "реши" in s:
        mode = "solve"
    return {"cmd": "open_lens", "mode": mode}


def describe_image_meta(pil_img):
    """Быстрое локальное описание выделенной области (размер, тема) без отправки картинки в облако."""
    if pil_img is None:
        return {"width": 0, "height": 0, "theme": "неизвестна"}
    try:
        w, h = pil_img.size
        thumb = pil_img.convert("L").resize((24, 24))
        luma = sum(thumb.getdata()) / 576.0
        theme_label = "тёмная" if luma < 110 else ("светлая" if luma > 165 else "смешанная")
        return {"width": int(w), "height": int(h), "theme": theme_label}
    except Exception:
        return {"width": 0, "height": 0, "theme": "неизвестна"}


def detect_script(text):
    """Определяет преобладающий язык текста ('ru' | 'en' | 'mixed' | 'none')."""
    s = str(text or "")
    cyr = sum(1 for c in s if "а" <= c.lower() <= "я" or c.lower() == "ё")
    lat = sum(1 for c in s if "a" <= c.lower() <= "z")
    if cyr == 0 and lat == 0:
        return "none"
    if cyr >= lat * 1.5:
        return "ru"
    if lat >= cyr * 1.5:
        return "en"
    return "mixed"


def build_prompt(mode, ocr_text, *, question="", window_title="", app_name="", meta=None):
    """Собирает точный, лаконичный промпт для облачной модели по локально распознанному фрагменту экрана."""
    mode = mode if mode in MODE_IDS else "explain"
    clean_ocr = (ocr_text or "").strip()[:3500]
    ctx_parts = []
    if app_name:
        ctx_parts.append(f"программа: {app_name}")
    if window_title:
        ctx_parts.append(f"окно: {window_title[:120]}")
    if meta and meta.get("width") and meta.get("height"):
        ctx_parts.append(f"область: {meta['width']}×{meta['height']} px ({meta.get('theme', '')})")
    ctx = ("Контекст: " + ", ".join(ctx_parts) + ".\n") if ctx_parts else ""

    q = " ".join(str(question or "").split())[:400]
    if q:
        task = f"Пользователь выделил область экрана с помощью Mico Lens и спрашивает: «{q}»."
    elif mode == "translate":
        script = detect_script(clean_ocr)
        target = "на английский язык" if script == "ru" else "на естественный русский язык"
        task = f"Переведи текст с выделенной области экрана {target}. Сохрани структуру, не добавляй лишних вступлений."
    elif mode == "solve":
        task = ("Пользователь выделил ошибку, задачу, код или таблицу на экране. "
                "Сразу дай точное решение или пошаговое исправление. Если это код — напиши готовый исправленный фрагмент.")
    else:
        task = ("Коротко и понятно объясни, что показано в выделенной области экрана: суть, значение кнопок/терминов, "
                "причину ошибки или главный вывод.")

    privacy = "Пароли, номера карт и секретные токены не повторяй. Не выдумывай то, чего нет в распознанном тексте."
    body = f"Распознанный текст из выделенной области:\n\"\"\"\n{clean_ocr}\n\"\"\"" if clean_ocr else (
        "Локальный OCR не нашёл читаемого текста в выделенной области (возможно, это картинка, график или иконка без надписей)."
    )
    return f"{task}\n{ctx}{privacy}\n\n{body}"


def no_text_notice(mode):
    """Дружелюбное сообщение, если на выделенном участке вообще нет текста."""
    if mode == "ocr":
        return "Текст в этой области не распознался — попробуй выделить участок чуть крупнее и чётче."
    if mode == "translate":
        return "В выделенной области не нашлось текста для перевода. Попробуй обвести надпись целиком."
    return ("Локальный OCR не обнаружил читаемого текста в этой области (вероятно, это картинка или значок без текста). "
            "Опиши коротко в поле ниже, что именно подсказать, или обведи участок с надписью.")
