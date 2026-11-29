"""Разбор текста модели для чата: убирает рассуждения и метку настроения.
Используется облачным ответом (GigaChat): живой ответ идёт через ReplyFilter, итог — через clean_reply.
Чистая логика, без Qt и сети."""
import re

NO_ANSWER = "[thinking] Я задумался слишком долго и не успел ответить. Спроси ещё раз, покороче."
MOOD_TAGS = ("happy|love|sad|surprised|laugh|curious|worried|scared|angry|shy|confused|excited|proud|"
             "playful|thinking|sleepy|idle")
_REASONING_START = re.compile(r"^\s*(thinking( process)?|reasoning|analysis)\s*[:.\n]", re.I)
_ENGLISH_REASONING = re.compile(r"^\s*(the user|okay|ok,|let me|i need to|alright|hmm|so the|first,)", re.I)
_MOOD_LINE = re.compile(r"^[ \t]*(?:[*\-\u2022][ \t]*)?(\[(?:%s)\])[ \t]*(?=[\u0410-\u042f\u0430-\u044f\u0401\u0451])" % MOOD_TAGS,
                        re.M | re.I)


def _is_reasoning(text):
    return bool(_REASONING_START.match(text) or _ENGLISH_REASONING.match(text))


def _answer_in(text):
    """Ответ внутри рассуждения: последняя строка, где модель написала метку настроения и русский текст."""
    last = None
    for m in _MOOD_LINE.finditer(text):
        last = m
    return text[last.start(1):].strip() if last else ""


def clean_reply(text):
    """Убирает рассуждения модели. Некоторые шаблоны сами ставят открывающий <think>, поэтому в ответе
    может быть только закрывающий </think> — всё до него тоже рассуждение. Если рассуждение обрезано
    лимитом и закрывающего тега нет, ответ ищем по метке настроения; если ответа нет — говорим честно."""
    text = str(text or "")
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    if "<think>" in text:                        # открыли, но не закрыли: всё после — рассуждение
        text = text.split("<think>", 1)[0]
    text = text.strip()
    if not text:
        return NO_ANSWER
    if _is_reasoning(text):                      # «Thinking Process: …» без тегов
        return _answer_in(text) or NO_ANSWER
    return text


_MOOD_HEAD = re.compile(r"^\[(?:%s)\]" % MOOD_TAGS, re.I)


class ReplyFilter:
    """Фильтр живого (потокового) ответа: по мере прихода текста убирает рассуждения и метку
    настроения, чтобы человек видел сразу чистый ответ. Начало немного держим, пока непонятно,
    метка это или текст. Финальная версия всё равно проходит clean_reply — здесь предпросмотр."""

    HOLD_TAG = 16                                # столько символов начала держим: метка не бывает длиннее

    def __init__(self):
        self._mode = "start"                     # start -> text / thinking / reasoning
        self._head = ""

    def feed(self, delta):
        """Кусочек модели -> кусочек чистого текста для показа (может быть пустым)."""
        self._head += str(delta or "")
        out = []
        while self._head:
            if self._mode == "thinking":                        # внутри рассуждения держим до закрытия
                if "</think>" in self._head:
                    self._head = self._head.split("</think>", 1)[1]
                    self._mode = "start"          # после рассуждения начало решаем заново: вдруг там метка
                else:
                    self._head = ""
            elif self._mode == "reasoning":                     # «Thinking Process: ...» без тегов
                m = _MOOD_LINE.search(self._head)               # ответ спрятан за меткой настроения
                if m:
                    self._head = self._head[m.end(1):]
                    self._mode = "text"
                else:
                    self._head = ""
            else:
                h = self._head.lstrip(" \n\t")
                if not h:
                    self._head = ""
                elif self._mode == "start" and "</think>" in h:
                    self._head = h.split("</think>", 1)[1]        # шаблон сам поставил закрывающий тег
                elif self._mode == "start" and _is_reasoning(h):
                    self._mode, self._head = "reasoning", ""
                elif "<think>" in h:
                    pre, _tail = h.split("<think>", 1)
                    self._mode = "thinking"
                    if pre.strip():
                        out.append(pre)
                    self._head = ""
                elif self._mode == "start" and h.startswith("["):
                    end = h.find("]")
                    if end < 0 and len(h) <= self.HOLD_TAG:
                        self._head = h            # подождём: возможно, это метка настроения
                        break
                    if 0 <= end <= self.HOLD_TAG and _MOOD_HEAD.match(h):
                        h = h[h.find("]") + 1:].lstrip(" ")   # метку убираем, текст показываем
                    self._mode, self._head = "text", ""
                    if h:
                        out.append(h)
                else:
                    self._mode, self._head = "text", ""
                    out.append(h)
        return "".join(out)

# Глубокие вопросы: объяснения, планы и код — умной моделью; быстрые — лёгкой.
DEEP_ASK = re.compile(r"почему|объясни|подробно|как работает|напиши|сочини|сделай план|расскажи|сравни|проанализ",
                      re.I)
