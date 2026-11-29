"""Поиск по своим файлам: текст делится на куски, куски ищутся по словам (BM25) с учётом окончаний.

Чистая логика без Qt и Windows. Тексты берёт core/reader.py, хранение — в Store (зашифровано)."""
import math
import re
from collections import Counter

CHUNK = 700        # примерная длина куска, знаков
MIN_CHUNK = 40     # короче — не индексируем
K1, B = 1.5, 0.75
STOP = set("и в во не что он на я с со как а то все она так его но да ты к у же вы за бы по только мне было вот от "
           "меня еще нет о из ему когда даже ну если уже или ни был до вас есть надо для мы тебя их чем сам это этот "
           "той том можно при после над про всего них нас очень ведь just the and of to in is for on with a an it".split())
_WORD = re.compile(r"[a-zа-я0-9]+")


def stem(word):
    """Грубая основа слова: «отчёт», «отчёта», «отчёту» -> одно и то же."""
    w = word.lower().replace("ё", "е")
    return w[:5] if len(w) >= 6 else w


def tokens(text):
    out = []
    for w in _WORD.findall(str(text or "").lower().replace("ё", "е")):
        if len(w) >= 2 and w not in STOP:
            out.append(stem(w))
    return out


def chunks(text):
    """Куски текста: по абзацам, длинные абзацы режутся, мелкие склеиваются до CHUNK знаков."""
    text = re.sub(r"[ \t]+", " ", str(text or "")).strip()
    if not text:
        return []
    pieces = []
    for para in re.split(r"\n\s*\n|\n", text):
        para = para.strip()
        for i in range(0, len(para), CHUNK):
            if para[i:i + CHUNK].strip():
                pieces.append(para[i:i + CHUNK].strip())
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) + 1 > CHUNK:
            out.append(cur)
            cur = p
        else:
            cur = (cur + "\n" + p).strip()
    if cur:
        out.append(cur)
    kept = [c for c in out if len(c) >= MIN_CHUNK]
    return kept or [text[:CHUNK]]


def snippet(text, query_stems, width=200):
    """Фрагмент текста вокруг первого совпадения со словами запроса."""
    text = str(text or "")
    for m in _WORD.finditer(text.lower().replace("ё", "е")):
        if stem(m.group(0)) in query_stems:
            start = max(0, m.start() - width // 2)
            end = min(len(text), m.end() + width)
            part = " ".join(text[start:end].split())
            return ("…" if start > 0 else "") + part + ("…" if end < len(text) else "")
    return " ".join(text[:width].split())


class Index:
    """Индекс кусков: добавить файл, удалить, искать. Хранится в памяти, из Store загружается при запуске."""

    def __init__(self):
        self.items = []          # [(path, n, text, Counter(основы))]

    def add(self, path, text):
        self.remove(path)
        for n, c in enumerate(chunks(text)):
            self.items.append((path, n, c, Counter(tokens(c))))

    def remove(self, path):
        self.items = [it for it in self.items if it[0] != path]

    def search(self, query, k=5):
        qs = list(dict.fromkeys(tokens(query)))
        if not qs or not self.items:
            return []
        n_docs = len(self.items)
        avg = sum(sum(c.values()) for *_, c in self.items) / n_docs or 1.0
        df = {q: sum(1 for *_, c in self.items if c[q]) for q in qs}
        scored = []
        for path, n, text, tf in self.items:
            dl = sum(tf.values()) or 1
            score = 0.0
            for q in qs:
                f = tf[q]
                if not f or not df[q]:
                    continue
                idf = math.log(1 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
                score += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / avg))
            if score > 0:
                scored.append((score, path, n, text))
        scored.sort(key=lambda x: -x[0])
        return [{"path": p, "n": n, "score": round(s, 3), "snippet": snippet(t, set(qs))}
                for s, p, n, t in scored[:k]]
