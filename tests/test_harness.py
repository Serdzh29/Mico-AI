"""Харнес (постоянное состояние): чистая логика без сети, Qt и Windows."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import harness as H


def _h():
    return H.Harness(os.path.join(tempfile.mkdtemp(), "state.json"))


def test_memory_survives_restart_and_commands_work():
    h = _h()
    assert h.command("запомни, что я работаю по вечерам").startswith("Запомнил")
    assert "по вечерам" in H.Harness(h.path).context("когда я работаю вечером")      # новый объект читает тот же файл
    assert "вечерам" in h.command("что ты помнишь")
    assert h.command("забуду ли я") is None
    assert h.command("забудь 1").startswith("Забыл") and h.state["facts"] == []


def test_secrets_are_not_remembered():
    h = _h()
    assert "не запоминаю" in h.command("запомни, что мой пароль 12345")
    assert "не запоминаю" in h.command("запомни токен 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw")
    assert h.state["facts"] == []


def test_tasks_and_journal_compaction():
    h = _h()
    assert "№1" in h.command("добавь задачу сделать отчёт")
    assert "отчёт" in h.command("мои задачи") and "выполненной" in h.command("задача выполнена 1")
    for i in range(H.MAX_JOURNAL + 10):
        h.record(f"запрос {i}", "ок", [("open_app", {"app": "chrome"}, "готово")])
    assert len(h.state["journal"]) <= H.MAX_JOURNAL and "запрос 0" in h.state["summary"]
    h.begin("не закончил")
    assert H.Harness(h.path).unfinished()["request"] == "не закончил"


def test_context_is_bounded_and_guard_stops_loops():
    h = _h()
    for i in range(50):
        h.remember(f"факт номер {i} про разные вещи и дела")
    assert len(h.context("факт")) <= H.CONTEXT_BUDGET
    g = H.make_guard(5)
    assert g("open_app", {"a": 1}) is None and g("open_app", {"a": 1}) is None
    assert "повторяется" in g("open_app", {"a": 1})
    g2 = H.make_guard(2)
    g2("a", {}); g2("b", {})
    assert "лимита" in g2("c", {})
    app = H.make_guard(8)
    assert app("win_App", {"mode": "launch", "name": "Notepad"}) is None
    assert "уже пытались запустить" in app("win_App", {"mode": "launch_executable", "executable": "notepad.exe"})


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
