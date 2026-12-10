"""Свои фразы через ИИ: «хочу, чтобы когда я говорю …» → Mico составляет фразу и шаги, проверяет их,
показывает и сохраняет только после «да». Модель подменяется функцией."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stubs_for_tests
stubs_for_tests.install()

from core import custom


def _model(answer):
    return lambda prompt: answer


def test_request_is_recognised_but_exact_form_is_not():
    assert custom.wants_phrase("хочу, чтобы когда я говорю работаю, включался не беспокоить")
    assert custom.wants_phrase("добавь фразу, которая открывает телеграм")
    assert not custom.wants_phrase("когда я пишу работаю, делай открой блокнот"), "точная форма — отдельный путь"
    assert not custom.wants_phrase("что будет, когда я выключу компьютер?")
    assert not custom.wants_phrase("открой блокнот")


def test_draft_builds_phrase_and_steps():
    d = custom.draft("когда я говорю работаю, включи не беспокоить и открой телеграм", _model(
        '{"say": "работаю", "steps": ["не беспокоить", "открой телеграм"]}'), [])
    assert d["say"] == "работаю"
    assert d["do"] == "не беспокоить; открой телеграм"
    assert d["danger"] == []
    assert custom.valid(d["say"], d["do"])


def test_unknown_step_is_refused_with_reason():
    try:
        custom.draft("сделай что-нибудь странное", _model('{"say": "тест", "steps": ["установи вирус"]}'), [])
    except ValueError as e:
        assert "установи вирус" in str(e), "человек видит, какой шаг не понят"
    else:
        assert False, "шаг вне белого списка не должен попадать в фразу"


def test_dangerous_step_is_kept_only_with_warning():
    d = custom.draft("когда я пишу чистка, открой powershell", _model(
        '{"say": "чистка", "steps": ["открой powershell"]}'), [])
    assert d["danger"] == ["открой powershell"], "опасный шаг помечается, чтобы человек его увидел"


def test_empty_or_broken_answer_is_explained():
    for bad in ('{"say": "", "steps": []}', '{"say": "тест", "steps": []}', "просто текст", '{"say": "x", "steps": "нет"}'):
        try:
            custom.draft("когда я говорю тест, сделай", _model(bad), [])
        except ValueError as e:
            assert "Опиши проще" in str(e) or "Не понял" in str(e) or "не читается" in str(e) or "JSON" in str(e), str(e)
        else:
            assert False, f"ответ {bad!r} должен давать объяснение"


def test_no_model_is_explained():
    try:
        custom.draft("когда я говорю тест, сделай", None, [])
    except ValueError as e:
        assert "модель" in str(e)
    else:
        assert False


def test_duplicate_and_limit_are_checked():
    existing = [{"say": "работаю", "do": "пауза"}]
    try:
        custom.draft("x", _model('{"say": "Работаю", "steps": ["пауза"]}'), existing)
    except ValueError as e:
        assert "уже есть" in str(e)
    else:
        assert False, "фраза с тем же текстом (без регистра) не добавляется дважды"
    full = [{"say": f"фраза {i}", "do": "пауза"} for i in range(custom.MAX_PHRASES)]
    try:
        custom.draft("x", _model('{"say": "новая", "steps": ["пауза"]}'), full)
    except ValueError as e:
        assert str(custom.MAX_PHRASES) in str(e)
    else:
        assert False


def test_request_reply_saves_only_after_yes():
    from win import commands
    cfg = {"custom_phrases": []}
    saved = []
    reply = custom.request_reply("хочу, чтобы когда я говорю работаю, включался не беспокоить",
                                 _model('{"say": "работаю", "steps": ["не беспокоить"]}'),
                                 cfg, lambda: saved.append(True))
    assert "Добавить?" in reply.text and "работаю" in reply.text
    assert cfg["custom_phrases"] == [] and saved == [], "до «да» ничего не сохраняем"
    commands._pending("нет")
    assert cfg["custom_phrases"] == [] and saved == []
    custom.request_reply("хочу, чтобы когда я говорю работаю, включался не беспокоить",
                         _model('{"say": "работаю", "steps": ["не беспокоить"]}'),
                         cfg, lambda: saved.append(True))
    done = commands._pending("да")
    assert done is not None and cfg["custom_phrases"] == [{"say": "работаю", "do": "не беспокоить"}]
    assert saved == [True]
    assert "Запомнил" in done.text


def test_request_reply_explains_refusal():
    from win import commands
    reply = custom.request_reply("когда я говорю тест, сделай ерунду", _model('{"say": "тест", "steps": ["сломай всё"]}'),
                                 {"custom_phrases": []}, lambda: None)
    assert "Не понял" in reply.text
    assert commands._pending("да") is None, "при отказе подтверждать нечего: ничего не ждём"


if __name__ == "__main__":
    for n, fn in sorted(list(globals().items())):
        if n.startswith("test_") and callable(fn):
            fn()
            print("OK", n)
    print("ALL OK custom ai")
