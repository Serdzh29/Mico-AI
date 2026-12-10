"""Агентный цикл, навыки и описание Mico: чистая логика, без Qt, Windows и модели (фейки вместо модели и действий).
Запуск: python tests/test_agent_shell.py"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import agentloop as L
from core import skills as S
from core import identity
from win import osagent as O


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def _call(name, args=None):
    import json
    return json.dumps({"action": name, "args": args or {}}, ensure_ascii=False)


class Fake:
    """Модель-сценарий: отдаёт заранее заготовленные ответы и запоминает, что ей показывали."""

    def __init__(self, replies):
        self.replies, self.seen = list(replies), []

    def __call__(self, turns):
        self.seen.append(list(turns))
        return self.replies.pop(0) if self.replies else "готово"


def _run(replies, q="открой блокнот", allowed=("open_app", "set_volume"), needs=lambda n, a: False,
         execute=None, grounded=lambda n, a, q: True, max_steps=L.MAX_STEPS):
    model = Fake(replies)
    ran = []

    def ex(name, args):
        ran.append((name, args))
        return execute(name, args) if execute else f"{name} готово"

    out = L.run(q, model, O.parse, O.looks_like_call, set(allowed), grounded, ex, needs,
                max_steps=max_steps)
    return out, ran, model


def test_chain_of_two_actions_then_text_answer():
    out, ran, model = _run([_call("open_app", {"name": "блокнот"}),
                            _call("set_volume", {"percent": 30}),
                            "Открыл блокнот и поставил громкость 30."], q="открой блокнот и громкость 30",
                           grounded=lambda n, a, q: True)
    check([n for n, _ in ran] == ["open_app", "set_volume"], ran)
    check(out.text is None and out.raw.startswith("Открыл блокнот"), out)
    check(len(out.steps) == 2, out.steps)


def test_model_sees_result_of_previous_action():
    out, ran, model = _run([_call("open_app", {"name": "блокнот"}), "готово"],
                           execute=lambda n, a: "открыт Блокнот")
    second_call_turns = model.seen[1]
    last = second_call_turns[-1]["content"]
    check("Результат действия «open_app»" in last and "открыт Блокнот" in last, last)
    check(second_call_turns[-2]["role"] == "assistant", "в истории есть предыдущий вызов модели")


def test_plain_answer_without_actions_ends_at_once():
    out, ran, model = _run(["Вот ответ на вопрос."], q="что такое блокнот")
    check(ran == [] and out.raw == "Вот ответ на вопрос.", out)
    check(len(model.seen) == 1, "одна попытка модели, без цикла")


def test_change_action_waits_for_yes_and_does_not_run():
    out, ran, _ = _run([_call("set_volume", {"percent": 10})], q="громкость 10",
                       needs=lambda n, a: n == "set_volume")
    check(ran == [] and out.pending == ("set_volume", {"percent": 10}), out)
    check(out.stopped == "confirm", out.stopped)


def test_action_outside_chosen_skills_is_refused_inside_loop():
    out, ran, model = _run([_call("run_powershell", {"script": "Get-Date"}), "Не могу этим заняться."],
                           allowed=("open_app",))
    check(ran == [], "PowerShell не выполняется, если навык не выбран")
    check(model.seen[1][-1]["content"] == L.NOT_IN_TURN, model.seen[1][-1])


def test_ungrounded_action_stops_with_plain_reason():
    out, ran, _ = _run([_call("open_app", {"name": "блокнот"})], q="как дела?",
                       grounded=lambda n, a, q: False)
    check(ran == [] and out.stopped == "grounding" and out.text == L.NOT_GROUNDED_TEXT, out)


def test_step_limit_is_respected():
    replies = [_call("open_app", {"name": f"п{i}"}) for i in range(20)]
    out, ran, model = _run(replies, max_steps=4)
    check(len(ran) == 4 and out.stopped == "limit", (len(ran), out))
    check(out.text == L.STEP_LIMIT_TEXT, out.text)
    check(len(model.seen) == 4, "модель не вызывается сверх лимита")


def test_progress_events_include_step_results_and_final_status():
    model = Fake([_call("open_app", {"name": "блокнот"}), "Открыл Блокнот."])
    events = []
    out = L.run("открой блокнот", model, O.parse, O.looks_like_call, {"open_app"},
                lambda n, a, q: True, lambda n, a: "Блокнот запущен", lambda n, a: False,
                on_progress=events.append, task_id="task-42", max_steps=4)
    kinds = [event["type"] for event in events]
    check(kinds[0] == "task_started" and "step_started" in kinds and "step_completed" in kinds, kinds)
    check(kinds[-1] == "task_finished" and events[-1]["status"] == "finished", events[-1])
    done = next(e for e in events if e["type"] == "step_completed")
    check(done["task_id"] == "task-42" and done["result"] == "Блокнот запущен", done)


def test_progress_marks_step_limit_as_partial():
    events = []
    model = Fake([_call("open_app", {"name": "one"}), _call("open_app", {"name": "two"})])
    L.run("открой два приложения", model, O.parse, O.looks_like_call, {"open_app"},
          lambda n, a, q: True, lambda n, a: "готово", lambda n, a: False,
          max_steps=2, on_progress=events.append, task_id="partial-task")
    assert events[-1]["type"] == "task_finished" and events[-1]["status"] == "partial"


def test_default_limit_is_six():
    check(L.MAX_STEPS == 6, "по умолчанию не больше 6 шагов")


def test_execution_error_ends_loop_with_message():
    def boom(name, args):
        raise RuntimeError("служба недоступна")
    out, ran, _ = _run([_call("open_app", {"name": "блокнот"}), "никогда"], execute=boom)
    check(out.stopped == "error" and "служба недоступна" in out.text, out)



def test_failed_verification_stops_agent_instead_of_claiming_success():
    model = Fake([_call("open_app", {"name": "блокнот"}),
                  _call("open_app", {"name": "notepad.exe"}),
                  "Блокнот открыт."])
    ran, events = [], []
    out = L.run("открой блокнот и напиши привет", model, O.parse, O.looks_like_call,
                {"open_app"}, lambda n, a, q: True,
                lambda n, a: ran.append((n, a)) or "Application not found",
                lambda n, a: False, verify=lambda n, a, r: {"status": "failed", "detail": "Application not found"},
                on_progress=events.append, max_steps=5)
    check(len(ran) == 1, ran)
    check(out.stopped == "error" and "не получилось" in out.text.lower() and "open_app" not in out.text, out)
    check(len(model.seen) == 1, "после неудачной проверки модель не должна повторять тот же шаг")
    check(any(e["type"] == "step_failed" for e in events), events)

def test_broken_call_is_repaired_once_or_reported():
    fixed = {"n": 0}

    def repair(raw, reason):
        fixed["n"] += 1
        return ("open_app", {"name": "блокнот"})
    out, ran, _ = _run(['{"action": "open_app", "args": {}}', "Готово."], q="открой блокнот",
                       execute=None)
    # без repair: ValueError (не хватает параметра «name») → текст об ошибке
    check(out.stopped == "error" and "не хватает" in out.text, out)
    model = Fake(['{"action": "open_app", "args": {}}', "Готово."])
    out2 = L.run("открой блокнот", model, O.parse, O.looks_like_call, {"open_app"}, lambda *a: True,
                 lambda n, a: "ok", lambda n, a: False, repair=repair)
    check(fixed["n"] == 1 and out2.raw == "Готово.", (fixed, out2))


def test_observation_is_short_and_one_line():
    msg = L.observation("open_app", "строка\nс переносом " + "x" * 2000)
    check(msg["role"] == "user" and "\n" not in msg["content"], msg)
    check(len(msg["content"]) < 700, len(msg["content"]))


def test_skills_cover_every_action_and_registry_is_valid():
    check(S.check_registry(O.CATALOG) == [], S.check_registry(O.CATALOG))
    check(len(S.SKILLS) >= 4, "минимум четыре встроенных навыка")


def test_skill_selection_follows_the_request():
    check("set_volume" in S.tools_for("громкость 30"), S.tools_for("громкость 30"))
    check("video_open" in S.tools_for("включи видео про котиков на ютубе"), S.tools_for("включи видео"))
    check("search_files" in S.tools_for("найди файл отчёт"), S.tools_for("найди файл"))


def test_dangerous_skills_only_by_direct_words():
    general = S.tools_for("открой блокнот")
    check("run_powershell" not in general and "set_service" not in general, general)
    check("run_powershell" in S.tools_for("выполни команду PowerShell"), S.tools_for("powershell"))
    check("set_service" in S.tools_for("выключи службу Spooler"), S.tools_for("служба"))


def test_fallback_has_no_dangerous_tools():
    check(S.select("а какой сегодня день недели у японцев") == S.FALLBACK, "нет совпадения — безопасный набор")
    unknown = S.tools_for("а какой сегодня день недели у японцев")
    check(unknown and "run_powershell" not in unknown and "set_service" not in unknown, unknown)


def test_prompt_lists_only_chosen_tools():
    text = O.prompt(["set_volume"])
    check("set_volume(" in text and "open_app(" not in text, text[:200])
    check("open_app(" in O.prompt(), "без списка — весь каталог")


def test_identity_describes_real_features_only():
    about = identity.about()
    for word in ("Windows 11", "шагами из навыков", "до 6", "«да»", "напоминан", "погода", "заметки"):
        check(word in about, f"в описании должно быть: {word}")
    check(len(about) < 560, "описание короткое, чтобы поместиться в подсказку")
    for banned in ("Letta", "облако Mico API ключ"):
        check(banned not in about, banned)


def test_knowledge_has_identity_articles():
    from core import knowledge
    items = knowledge.load(os.path.join(ROOT, "knowledge"))
    titles = {it["title"] for it in items}
    for t in ("Кто такой Mico и чем он занимается", "Как устроена работа Mico", "Навыки Mico",
              "Что Mico помнит между разговорами"):
        check(t in titles, f"нет статьи: {t}")


def _brain_stub(replies, cfg=None, executed=None, confirm_names=()):
    """Brain без Qt и без модели: сам метод _agent_shell из core/brain.py, остальное подменено."""
    import stubs_for_tests
    stubs_for_tests.install()
    from core import brain as B
    b = B.Brain.__new__(B.Brain)
    b.cfg = cfg if cfg is not None else {"agent_rejects": {}, "text_model": "stub"}
    model = Fake(replies)
    b._chat = lambda user, model_name=None, **kw: model(kw.get("turns") or [])
    b._active_app_note = lambda q: ""
    b._repair_call = lambda raw, reason: None
    b.saved = []
    executed = executed if executed is not None else []

    def run_action(name, args):
        executed.append((name, args))
        return B.Reply(f"{name} выполнено", None)

    def agent_call(name, args, then=None, on_no=None):  # then — продолжение; on_no — уведомление карточки при отказе
        return B.Reply(f"Сделаю так: {name}. Скажи «да» или «нет».", "worried")
    b._run_action = run_action
    b._agent_call = agent_call
    return b, model, executed


def test_brain_shell_runs_steps_then_answers():
    b, model, executed = _brain_stub([_call("open_app", {"name": "блокнот"}), "Блокнот открыт."])
    r = b._agent_shell("открой блокнот")
    check(executed == [("open_app", {"name": "блокнот"})], executed)
    check(r.text == "Блокнот открыт.", r.text)


def test_brain_shell_asks_before_change_and_keeps_steps_in_text():
    b, model, executed = _brain_stub([_call("open_app", {"name": "блокнот"}),
                                      _call("set_volume", {"percent": 20})])
    r = b._agent_shell("открой блокнот и громкость 20")
    check([n for n, _ in executed] == ["open_app"], executed)
    check("Уже сделал:" in r.text and "Скажи «да»" in r.text, r.text)


def test_brain_shell_refuses_tool_not_in_chosen_skills():
    b, model, executed = _brain_stub([_call("run_powershell", {"script": "Get-Date"}), "Ок."])
    r = b._agent_shell("открой блокнот")
    check(executed == [], "PowerShell не выполняется в обычной просьбе")
    check(r.text == "Ок.", r.text)


def test_brain_shell_plain_question_is_one_model_call():
    b, model, executed = _brain_stub(["Это текстовый ответ."])
    r = b._agent_shell("открой блокнот")
    check(r.text == "Это текстовый ответ." and executed == [], r.text)
    check(len(model.seen) == 1, model.seen)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK agent_shell")
