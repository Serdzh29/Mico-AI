"""Этапы раздумья под запрос и заголовки чатов, которые придумывает ИИ. Чистая логика, без Qt и сети."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from assist import thinking
from core import title as chat_title


def icons(q):
    return [s[0] for s in thinking.steps_for(q)]


def texts(q):
    return [s[1] for s in thinking.steps_for(q)]


def test_what_is_topic_is_named_in_step():
    steps = texts("что такое бравл старс")
    assert "Проверяю информацию о «бравл старс»" in steps


def test_steps_depend_on_request():
    assert texts("сколько будет 12*7")[0] == "Считаю"
    assert texts("напиши стих про кота")[0] == "Подбираю идеи"
    assert texts("открой блокнот")[0] == "Понимаю, что сделать"
    assert texts("привет")[0] == "Понимаю, о чём речь"


def test_empty_question_uses_default_steps():
    assert thinking.steps_for("") == list(thinking.DEFAULT)


def test_every_step_has_icon_and_short_text():
    for q in ["что такое бравл старс", "курс доллара", "как настроить голос", "ошибка в коде python", "пусто"]:
        for icon, text in thinking.steps_for(q):
            assert icon and text and len(text) <= 48, (q, icon, text)


def test_long_topic_is_cut():
    steps = texts("что такое " + "очень длинное название игры " * 3)
    assert any(s.startswith("Проверяю информацию о «") and s.endswith("…»") for s in steps)


def test_model_title_is_cleaned():
    assert chat_title.clean_model_title("**Бравл Старс**\nпояснение", "x") == "Бравл Старс"
    assert chat_title.clean_model_title("Название: «Игры для детей».", "x") == "Игры для детей"


def test_model_title_falls_back_to_question():
    assert chat_title.clean_model_title("<think>хм</think>", "что такое бравл старс") == "Что такое бравл старс"
    assert chat_title.clean_model_title("", "как настроить голос") == "Как настроить голос"
    assert chat_title.clean_model_title("Вопрос: а что дальше? и ещё много слов тут", "x") == "X"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("OK thinking steps & titles")
