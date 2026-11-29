"""Постоянная память «запомни, что …» и её связь с навыками: факт переживает перезапуск, подмешивается по смыслу,
удаляется по команде. Без Qt и модели; база — во временной папке (настоящий профиль не трогаем).
Запуск: python tests/test_skills_memory.py"""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["APPDATA"] = tempfile.mkdtemp()          # настоящий профиль пользователя не трогаем

from data import profile as U
from data import storage


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def _remember(p, q):
    stated = U.parse_self_statement(q)
    check(stated is not None, f"должно запомниться: {q}")
    text, explicit = stated
    return U.add_self_fact(p, U.self_fact(text, explicit))


def test_explicit_remember_is_stored_as_confirmed_fact():
    text, explicit = U.parse_self_statement("запомни, что мой кот зовут Барсик")
    check(explicit is True, explicit)
    check(text.startswith("Мой кот зовут Барсик"), text)
    p = _remember(U.empty(), "запомни, что мой кот зовут Барсик")
    f = p["facts"][0]
    check(f["status"] == U.CONFIRMED and "explicit" in f["tags"] and "self" in f["tags"], f)


def test_other_remember_forms_are_not_taken_as_facts():
    for q in ("запомни: купить хлеб", "запомни заметку купить хлеб", "запомни цепочку утро: погода",
              "запомни рабочее место", "запомни, что завтра у меня встреча", "запомни, что сегодня среда"):
        check(U.parse_self_statement(q) is None, f"не должно быть фактом о человеке: {q}")


def test_sensitive_explicit_facts_are_refused():
    for q in ("запомни, что мой пароль 1234", "запомни, что я болею астмой",
              "запомни, что ты умеешь петь", "запомни, что мой адрес на улице Ленина"):
        check(U.parse_self_statement(q) is None, f"нельзя запоминать: {q}")


def test_explicit_fact_comes_back_only_when_question_is_about_it():
    p = _remember(U.empty(), "запомни, что мой кот зовут Барсик")
    picked = U.relevant(p, "как там мой кот?")
    check(len(picked) == 1, picked)
    check("барсик" in U.prompt_line(picked).lower(), "в подсказке есть факт")
    check(U.relevant(p, "какая завтра погода?") == [], "о другом — не подмешиваем")


def test_explicit_fact_survives_restart_and_is_encrypted():
    st = storage.Store()
    p = _remember(U.empty(), "запомни, что я пишу диплом по истории")
    st.save_profile(p)
    st.db.close()
    again = storage.Store()                              # «перезапуск» программы
    loaded = again.load_profile()
    again.db.close()
    check(any("диплом" in f["text"] for f in loaded["facts"]), loaded)
    with open(os.path.join(storage.APPDIR, "timeline.db"), "rb") as fh:
        blob = fh.read()
    check(b"diplom" not in blob and "диплом".encode() not in blob, "в файле базы факт зашифрован")


def test_user_can_see_and_forget_explicit_fact():
    p = _remember(U.empty(), "запомни, что у меня собака Рекс")
    check("рекс" in U.describe_list(p).lower(), U.describe_list(p))
    p, reply = U.apply_command(p, "forget", 1)
    check(p["facts"] == [] and "Забыл" in reply, reply)
    check(U.relevant(p, "как там моя собака?") == [], "забытый факт не возвращается сам")


def test_explicit_fact_is_not_duplicated_on_repeat():
    p = _remember(U.empty(), "запомни, что мой кот зовут Барсик")
    p = _remember(p, "запомни, что мой кот зовут Барсик")
    check(len(p["facts"]) == 1, p["facts"])


def test_self_statements_without_request_still_work_as_before():
    text, explicit = U.parse_self_statement("я работаю программистом")
    check(explicit is False and "программистом" in text, text)
    p = _remember(U.empty(), "меня зовут Сергей")
    check(len(U.relevant(p, "какая завтра погода?")) == 1, "обычный факт о себе — всегда в подсказке")


def test_skill_tools_respect_memory_question_independently():
    from core import skills as S
    check("set_volume" in S.tools_for("громкость 30"), "навыки и память не мешают друг другу")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK skills_memory")
