"""Ответы из памяти, которые чат пробует первыми: память экрана, поиск по своим файлам, переписывание текста.

Если ни одно правило не подошло, route() возвращает None и чат отвечает как обычно.
Объект базы и модель подключает mico.py через set_store() и set_ask()."""
import os
import re
import time

from core import fileindex, rewrite
from data import screenmem

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_FILES = 2000
FOLDERS = ("Documents", "Downloads", "Desktop")      # только личные папки пользователя

_store = None
_ask = None
_index = None            # индекс файлов в памяти: строится из базы при первом поиске

SCREEN_Q = re.compile(r"\b(что|где|когда|какую?|какой|какие)\b.*\b(видел|видела|видели|читал|читала|смотрел|смотрела|"
                      r"открывал|открывала)\b|\bгде\s+я\s+видел", re.IGNORECASE)
FILES_Q = re.compile(r"\b(?:найди|поищи|поиск)\s+в\s+(?:моих\s+)?(?:файлах|документах)\s*[:,]?\s*(?P<q>.+)$|"
                     r"\bгде\s+я\s+(?:писал|писала|описывал|описывала|упоминал|упоминала)\s+(?P<q2>.+)$",
                     re.IGNORECASE)
INDEX_Q = re.compile(r"\b(?:проиндексируй|индексируй)\s+(?:мои\s+)?(?:документы|файлы)\b", re.IGNORECASE)
REWRITE_Q = re.compile(r"^\s*(?:перепиши|переделай|перефразируй)\b(?P<style>[^:]*):\s*(?P<text>.+)$",
                       re.IGNORECASE | re.DOTALL)


def set_store(store):
    global _store, _index
    _store = store
    _index = None


def set_ask(fn):
    global _ask
    _ask = fn


def route(ql):
    """Ответ из памяти или None, если фраза не про память, файлы или переписывание."""
    s = " ".join(str(ql or "").split())
    m = REWRITE_Q.match(s)
    if m:
        return _rewrite(m.group("style"), m.group("text"))
    if INDEX_Q.search(s):
        return _index_files()
    m = FILES_Q.search(s)
    if m:
        return _search_files(m.group("q") or m.group("q2"))
    if SCREEN_Q.search(s):
        return _screen(s)
    return None


def _reply(text, mood):
    from win.actions import Reply
    return Reply(text, mood)


# ---------- переписывание ----------
def _rewrite(style_text, text):
    style = rewrite.detect(style_text)
    if style is None:
        names = ", ".join(rewrite.LABELS.values())
        return _reply(f"Скажи, как переписать: {names}. Например: «перепиши короче: …»", "curious")
    if _ask is None:
        return _reply("Модель ещё не готова, попробуй через минуту.", "worried")
    try:
        return _reply(rewrite.rewrite_text(text, style, _ask), "happy")
    except ValueError as e:
        return _reply(str(e), "worried")


# ---------- память экрана ----------
def _screen(s):
    if _store is None:
        return _reply("Память экрана пока не подключена.", "worried")
    now = time.time()
    period = screenmem.parse_time(s, now)
    t0, t1 = period if period else (now - 7 * 86400, now)
    recs = _store.screen_between(t0, t1)
    if not recs:
        return _reply("За это время в памяти экрана пусто. Она включается в настройках и по умолчанию выключена.",
                      "curious")
    hits = screenmem.search(recs, s, limit=3)
    if not hits:
        return _reply("Такого в памяти экрана за это время не нашёл.", "curious")
    lines = []
    for rec, snip in hits:
        when = time.strftime("%d.%m %H:%M", time.localtime(rec["ts"]))
        lines.append(f"{when} · {rec['app'] or 'программа'}: {snip}")
    return _reply("Вот где это могло быть:\n" + "\n".join(lines), "happy")


# ---------- файлы ----------
def _load_index():
    global _index
    if _index is None:
        idx = fileindex.Index()
        if _store is not None:
            grouped = {}
            for path, text in _store.load_file_chunks():
                grouped.setdefault(path, []).append(text)
            for path, parts in grouped.items():
                idx.add(path, "\n".join(parts))
        _index = idx
    return _index


def _folders():
    home = os.path.expanduser("~")
    return [os.path.join(home, f) for f in FOLDERS if os.path.isdir(os.path.join(home, f))]


def _index_files():
    global _index
    from core import reader
    if _store is None:
        return _reply("Хранилище не подключено, индексировать нечего.", "worried")
    known = _store.file_index_mtimes()
    seen = added = 0
    for folder in _folders():
        for root, _dirs, files in os.walk(folder):
            for name in files:
                if seen >= MAX_FILES:
                    break
                path = os.path.join(root, name)
                if reader.kind(path) != "text":
                    continue
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                if st.st_size > MAX_FILE_BYTES:
                    continue
                seen += 1
                key = _key(path)
                if known.get(key) == int(st.st_mtime):
                    continue
                text = reader.read_text(path)
                _store.replace_file_chunks(key, path, int(st.st_mtime), fileindex.chunks(text) if text else [])
                added += 1
    _index_clear()
    return _reply(f"Проиндексировал файлы: просмотрел {seen}, обновил {added}. Теперь можно спрашивать: "
                  "«где я писал про …».", "happy")


def _key(path):
    import hashlib
    return hashlib.sha1(path.encode("utf-8", "replace")).hexdigest()


def _index_clear():
    global _index
    _index = None


def _search_files(query):
    q = (query or "").strip(" .?!")
    if not q:
        return _reply("Что искать в файлах?", "curious")
    hits = _load_index().search(q, k=3)
    if not hits:
        return _reply("В файлах ничего похожего не нашёл. Если давно не индексировал, скажи «проиндексируй документы».",
                      "curious")
    lines = [f"{os.path.basename(h['path'])} ({os.path.dirname(h['path'])}): {h['snippet']}" for h in hits]
    return _reply("Нашёл в файлах:\n" + "\n".join(lines), "happy")
