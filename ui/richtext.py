"""Оформление ответов Mico AI: жирный, курсив, подчёркнутый, зачёркнутый, цитата, код.

Модель часто пишет разметку в духе Markdown (**жирный**, *курсив*, `код`, > цитата). Раньше звёздочки
выводились как есть. Здесь разметка переводится в HTML, который понимает QLabel.
Порядок важен: сначала экранируем текст (чтобы ответ модели не мог вставить свой HTML), потом переводим разметку.

Поддерживается:
  **жирный**  или  ***жирный курсив***
  *курсив*  или  _курсив_
  __подчёркнутый__   (не путать с Markdown, там это жирный; у Mico — подчёркивание)
  ~~зачёркнутый~~
  > цитата (строки подряд)
  `код` внутри строки — тёмный чип
  ```язык блок кода``` — тёмная плашка с подписью языка, отступы сохраняются
  # Заголовок  → жирным
  * пункт / - пункт → точка
"""
import html
import re

QUOTE_COLOR = "#8E8E93"
MONO = "font-family:Consolas,'Courier New',monospace;"

# плашка блока кода: верхняя полоска с подписью языка и тело кода
CODE_HEAD_BG = "#2A2D36"
CODE_BODY_BG = "#1C1E24"
CODE_FG = "#E4E7EE"
CODE_LABEL = "#9AA3B2"
CHIP_BG = "#2A2D36"
CHIP_FG = "#F1C27D"

# ```язык\nкод```  или  ```код```. Язык забираем только если за ним стоит перенос строки.
_CODE_BLOCK = re.compile(r"```(?:([A-Za-z0-9_+#.\-]{1,20})[ \t]*\n)?(.*?)```", re.S)
_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_HEAD = re.compile(r"(?m)^#{1,6}[ \t]+(.+)$")
_BULLET = re.compile(r"(?m)^[ \t]*[*-][ \t]+")
_QUOTE = re.compile(r"(?m)^&gt;[ \t]?")
_BOLD_ITAL = re.compile(r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*", re.S)
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", re.S)
_UNDER = re.compile(r"__(?=\S)(.+?)(?<=\S)__", re.S)
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~", re.S)
_ITAL_STAR = re.compile(r"(?<![*\w])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![*\w])")
_ITAL_UNDER = re.compile(r"(?<!\w)_(?=\S)([^_\n]+?)(?<=\S)_(?!\w)")
_PLACE = re.compile("\x00(\\d+)\x00")


def _indent_line(line):
    """Ведущие пробелы строки кода — неразрывные, иначе Qt схлопывает отступы."""
    body = line.lstrip(" ")
    return "&nbsp;" * (len(line) - len(body)) + html.escape(body, quote=False)


def code_block_html(lang, body):
    """Блок кода: тёмная плашка, сверху — язык (или «код»), ниже — сам код моноширинным шрифтом."""
    label = html.escape((lang or "").strip() or "код", quote=False)
    text = str(body or "").strip("\n").rstrip()
    code = "<br>".join(_indent_line(l) for l in text.split("\n"))
    return (f'<table cellspacing="0" cellpadding="0" width="100%" style="margin:6px 0;">'
            f'<tr><td bgcolor="{CODE_HEAD_BG}" style="padding:4px 10px;">'
            f'<span style="color:{CODE_LABEL};font-size:small;">{label}</span></td></tr>'
            f'<tr><td bgcolor="{CODE_BODY_BG}" style="padding:10px 12px;">'
            f'<span style="{MONO}color:{CODE_FG};">{code}</span></td></tr></table>')


def rich_html(text, quote_color=QUOTE_COLOR):
    """Текст ответа → HTML для QLabel с RichText. Переносы строк становятся <br>."""
    src = str(text or "")
    keep = []                                   # готовые куски HTML (код), на них не действуем дальше

    def stash(fragment):
        keep.append(fragment)
        return f"\x00{len(keep) - 1}\x00"

    # 1. Блоки и строки кода уходят в отдельные куски: внутри них разметка не применяется
    src = _CODE_BLOCK.sub(lambda m: stash(code_block_html(m.group(1), m.group(2))), src)
    src = _INLINE_CODE.sub(lambda m: stash(
        f"<span style=\"{MONO}background-color:{CHIP_BG};color:{CHIP_FG};\">&nbsp;"
        f"{html.escape(m.group(1), quote=False)}&nbsp;</span>"), src)

    # 2. Экранируем всё остальное: ответ не может вставить свой HTML
    s = html.escape(src, quote=False)

    # 3. Структура строк: заголовки, пункты, цитаты
    s = _HEAD.sub(r"<b>\1</b>", s)
    s = _BULLET.sub("• ", s)
    s = _QUOTE.sub(f"<span style=\"color:{quote_color}\">▍</span> ", s)

    # 4. Начертание. Жирный раньше курсива, чтобы ***x*** стало жирным курсивом
    s = _BOLD_ITAL.sub(r"<b><i>\1</i></b>", s)
    s = _BOLD.sub(r"<b>\1</b>", s)
    s = _UNDER.sub(r"<u>\1</u>", s)
    s = _STRIKE.sub(r"<s>\1</s>", s)
    s = _ITAL_STAR.sub(r"<i>\1</i>", s)
    s = _ITAL_UNDER.sub(r"<i>\1</i>", s)

    # 5. Переносы; плашки кода уже содержат свои <br>, их не трогаем
    s = s.replace("\n", "<br>")
    return _PLACE.sub(lambda m: keep[int(m.group(1))], s)
