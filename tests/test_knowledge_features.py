"""Память экрана, поиск по своим файлам, переписывание выделенного, скриншот без Mico.
Чистая логика: без Qt, без Windows, без модели. Окна, буфер и OCR проверяются на ПК владельца."""
import os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from win import capture_guard, selection
from core import rewrite, fileindex, memory_hub
from data import screenmem


def check(cond, msg):
    assert cond, msg


# ---------- скриншот без Mico ----------
def test_capture_hides_then_shows_in_order():
    log = []
    capture_guard.set_handlers(lambda: (log.append("hide"), ["блоб"])[1],
                               lambda t: log.append(f"show {t}"))
    out = capture_guard.around(lambda: (log.append("capture"), "кадр")[1], settle=0, sleep=lambda s: log.append("wait"))
    capture_guard.set_handlers(None, None)
    check(out == "кадр", "захват должен вернуть результат")
    check(log == ["hide", "wait", "capture", "show ['блоб']"], f"порядок: {log}")


def test_capture_restores_even_on_error():
    log = []
    capture_guard.set_handlers(lambda: "x", lambda t: log.append(f"show {t}"))
    try:
        capture_guard.around(lambda: 1 / 0, settle=0, sleep=lambda s: None)
    except ZeroDivisionError:
        pass
    capture_guard.set_handlers(None, None)
    check(log == ["show x"], "окна Mico должны вернуться даже при ошибке захвата")


def test_capture_without_handlers_just_captures():
    capture_guard.set_handlers(None, None)
    check(capture_guard.around(lambda: 42) == 42, "без обработчиков — обычный захват")


# ---------- переписывание ----------
def test_detect_style_words():
    check(rewrite.detect("короче") == "short", "короче")
    check(rewrite.detect("сделай вежливее") == "polite", "вежливее")
    check(rewrite.detect("по-английски") == "english", "по-английски")
    check(rewrite.detect("исправь ошибки") == "fix", "исправь ошибки")
    check(rewrite.detect("какая сегодня погода") is None, "не стиль — None")


def test_check_input_rejects_empty_and_huge():
    for bad in ("", "   "):
        try:
            rewrite.check_input(bad)
            check(False, "пустой ввод должен отказывать")
        except ValueError:
            pass
    try:
        rewrite.check_input("а" * (rewrite.MAX_INPUT + 1))
        check(False, "слишком длинный ввод должен отказывать")
    except ValueError:
        pass


def test_clean_removes_preamble_and_quotes():
    original = "Привет, мне нужно обсудить отчёт за квартал."
    check(rewrite.clean("Вот переписанный текст: «Привет, обсудим отчёт».", original) == "Привет, обсудим отчёт.",
          "убирает вступление и кавычки")
    check(rewrite.clean("", original) is None, "пустой ответ — None")
    check(rewrite.clean("х" * 2000, original) is None, "разросшийся ответ — None")


def test_rewrite_text_uses_model_and_checks_result():
    seen = []
    out = rewrite.rewrite_text("Здравствуйте, пожалуйста, пришлите отчёт.", "short",
                               lambda p: (seen.append(p), "Пришлите отчёт.")[1])
    check(out == "Пришлите отчёт.", "результат модели")
    check("Сделай текст короче" in seen[0] and "пришлите" in seen[0], "в запросе есть стиль и текст")
    try:
        rewrite.rewrite_text("текст", "short", lambda p: "")
        check(False, "пустой ответ модели — ошибка для человека")
    except ValueError:
        pass


# ---------- индекс файлов ----------
def test_chunks_split_long_text_and_keep_short_one():
    long_text = "\n\n".join(f"Абзац номер {i} с каким-то содержанием." * 3 for i in range(60))
    parts = fileindex.chunks(long_text)
    check(len(parts) > 1 and all(len(p) <= fileindex.CHUNK + 5 for p in parts), "длинный текст режется")
    check(fileindex.chunks("Коротко, но достаточно длинно для индекса файла.") != [], "короткий текст не теряется")
    check(fileindex.chunks("   ") == [], "пустой текст — пусто")


def test_search_matches_inflected_forms():
    idx = fileindex.Index()
    idx.add("C:/Docs/a.txt", "Договор аренды квартиры подписан в марте. Арендная плата 40 тысяч.")
    idx.add("C:/Docs/b.txt", "Список покупок: молоко, хлеб, яйца, сыр.")
    hits = idx.search("где договора аренды")
    check(hits and hits[0]["path"] == "C:/Docs/a.txt", "словоформы «договора» находят «Договор»")
    check("аренд" in hits[0]["snippet"].lower(), "фрагмент содержит нужное слово")
    check(idx.search("погода") == [], "нет совпадений — пусто")
    check(idx.search("") == [], "пустой запрос — пусто")


def test_index_replace_and_remove():
    idx = fileindex.Index()
    idx.add("p.txt", "старый текст про бюджет на год")
    idx.add("p.txt", "новый текст про отпуск в июле")
    check(idx.search("бюджет") == [], "переиндексация заменяет старое содержимое")
    check(idx.search("отпуск") != [], "новое содержимое найдено")
    idx.remove("p.txt")
    check(idx.items == [], "удаление убирает файл")


# ---------- память экрана ----------
def test_policy_blocks_passwords_banks_private_and_disabled():
    p = screenmem.Policy(enabled=True)
    check(not p.allowed("keepass.exe", "База"), "менеджер паролей — нельзя")
    check(not p.allowed("chrome.exe", "Вход — Сбербанк Онлайн"), "банк в заголовке — нельзя")
    check(not p.allowed("chrome.exe", "Новая вкладка (инкогнито)"), "приватное окно — нельзя")
    check(p.allowed("word.exe", "Отчёт.docx"), "обычная программа — можно")
    check(not screenmem.Policy(enabled=False).allowed("word.exe", "Отчёт"), "выключено — нельзя")
    check(not screenmem.Policy(enabled=True, paused=True).allowed("word.exe", "Отчёт"), "пауза — нельзя")
    check(not screenmem.Policy(enabled=True, extra_words=["зарплата"]).allowed("excel.exe", "Зарплата 2026"),
          "свои слова-исключения работают")


def test_make_record_skips_empty_screens():
    check(screenmem.make_record(1, "a.exe", "t", "  ") is None, "пустой экран не сохраняем")
    rec = screenmem.make_record(5, "word.exe", "Отчёт", "Таблица с ценами на июнь " * 3)
    check(rec and rec["ts"] == 5 and len(rec["text"]) <= screenmem.MAX_TEXT, "нормальная запись")


def test_parse_time_phrases():
    now = time.mktime(time.strptime("2026-11-26 15:00", "%Y-%m-%d %H:%M"))
    t0, t1 = screenmem.parse_time("что я видел вчера", now)
    check(abs((t1 - t0) - 86400) < 5, "вчера — ровно сутки")
    check(t1 <= now, "вчера заканчивается не позже сейчас")
    t0, _ = screenmem.parse_time("сегодня", now)
    check(now - t0 < 86400, "сегодня — с полуночи")
    check(screenmem.parse_time("какая погода", now) is None, "без времени — None")


def test_screen_search_finds_words_and_recent_when_only_time():
    now = time.time()
    recs = [screenmem.make_record(now - 60, "excel.exe", "Цены", "Таблица: молоко 90 рублей, хлеб 50 рублей"),
            screenmem.make_record(now - 120, "chrome.exe", "Статья", "Как выбрать ноутбук для работы и учёбы")]
    recs = [r for r in recs if r]
    hits = screenmem.search(recs, "где я видел таблицу с ценами на молоко")
    check(hits and hits[0][0]["app"] == "excel.exe", "слова запроса находят нужную запись")
    recent = screenmem.search(recs, "что я видел сегодня")
    check(recent and recent[0][0]["ts"] >= recent[-1][0]["ts"], "только время — самые свежие первыми")


# ---------- выделенный текст ----------
def test_selection_grab_restores_clipboard():
    clip = {"v": "мой прежний текст"}
    out = selection.grab(send_copy=lambda: clip.update(v="выделенная фраза"),
                         read_clip=lambda: clip["v"], write_clip=lambda t: clip.update(v=t),
                         settle=0, sleep=lambda s: None)
    check(out == "выделенная фраза", "берём выделение")
    check(clip["v"] == "мой прежний текст", "буфер возвращается на место")


def test_selection_grab_empty_when_nothing_selected():
    clip = {"v": "было"}
    out = selection.grab(send_copy=lambda: None, read_clip=lambda: clip["v"], write_clip=lambda t: clip.update(v=t),
                         settle=0, sleep=lambda s: None)
    check(out == "" and clip["v"] == "было", "ничего не выделено — пусто, буфер цел")


# ---------- маршрутизатор ответов из памяти ----------
def test_router_ignores_unrelated_and_routes_known():
    memory_hub._reply = lambda text, mood: ("R", text, mood)
    memory_hub.set_store(None)
    memory_hub.set_ask(None)
    check(memory_hub.route("какая сегодня погода") is None, "не про память — None")
    kind, text, _ = memory_hub.route("перепиши короче: Здравствуйте, пришлите отчёт пожалуйста.")
    check(kind == "R" and "нужна" not in text.lower(), "переписывание маршрутизируется")
    check("Модель ещё не готова" in memory_hub.route("перепиши короче: текст")[1], "без модели — понятный ответ")
    check("не подключена" in memory_hub.route("что я видел вчера")[1], "без базы — понятный ответ")


def test_router_searches_files_with_fake_store():
    class FakeStore:
        def load_file_chunks(self):
            return [("C:/Users/x/Documents/dogovor.txt", "Договор аренды квартиры подписан в марте.")]

        def file_index_mtimes(self):
            return {}

    memory_hub._reply = lambda text, mood: ("R", text, mood)
    memory_hub.set_store(FakeStore())
    kind, text, _ = memory_hub.route("найди в моих файлах договор аренды")
    check("dogovor.txt" in text, "файл найден по словам из запроса")
    check("Договор" in text or "аренд" in text, "в ответе фрагмент")
    memory_hub.set_store(None)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("OK", name)
    print("ALL OK knowledge features")
