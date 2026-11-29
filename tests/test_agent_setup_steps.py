"""Шкала и этапы первой загрузки агента (win/agentsetup.py) и исправления этого раунда.
Без Windows: сервер — процесс-заглушка, Qt не нужен. Запуск: python tests/test_agent_setup_steps.py"""
import os
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from win import agentsetup as A, mcpclient, winmcp


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


class Feed:
    """Имитация winmcp.progress(): строки копятся, счётчик total растёт, как в настоящем сервере."""

    def __init__(self, t0=1000.0):
        self.t0, self.lines = t0, []

    def __call__(self, stage, extra=(), ready=False, error="", starting=True):
        self.lines += list(extra)
        return {"stage": stage, "lines": self.lines[-200:], "log": self.lines[-8:], "total": len(self.lines),
                "t0": self.t0, "ready": ready, "error": error, "starting": starting}


def test_uvx_first_run_goes_through_all_steps_and_never_back():
    tr, f = A.Tracker("uvx"), Feed()
    seen, last = [], -1.0
    for now, prog in [
        (1000.1, f("запускаю")),
        (1000.5, f("подключаюсь к серверу")),
        (1002, f("подключаюсь к серверу", ["Resolved 50 packages in 1.2s", "Downloading cpython-3.13 (25.6MiB)"])),
        (1010, f("подключаюсь к серверу", ["Downloaded cpython-3.13"] + [f"Downloaded p{i}" for i in range(20)])),
        (1020, f("подключаюсь к серверу", ["Prepared 50 packages in 3s"])),
        (1021, f("подключаюсь к серверу", ["Installed 50 packages in 1s", " + windows-mcp==0.9.0"])),
        (1030, f("получаю список инструментов")),
        (1031, f("готово", ready=True, starting=False)),
    ]:
        tr.update(prog, now)
        check(tr.percent >= last, f"шкала не идёт назад: {last} → {tr.percent}")
        last = tr.percent
        seen.append(A.KEYS[tr.step])
    check(seen[0] == "prepare" and "download" in seen and "install" in seen and "start" in seen and "tools" in seen,
          seen)
    check(seen[-1] == "ready" and tr.percent == 100.0, (seen, tr.percent))
    check(all(tr.state(i) == "done" for i in range(len(A.STEPS))), "в конце все этапы пройдены")


def test_download_detail_names_package_and_counts():
    tr, f = A.Tracker("uvx"), Feed()
    tr.update(f("подключаюсь к серверу", ["Resolved 40 packages", "Downloading pydantic-core (1.9MiB)"]), 1001)
    d = tr.detail()
    check("pydantic-core" in d and "1.9MiB" in d and "из 40" in d, d)
    check(A.KEYS[tr.step] == "download" and not tr.indeterminate, "с числом пакетов шкала точная")


def test_quiet_npx_is_shown_as_download_with_moving_bar():
    """npx -y ничего не пишет, пока качает: через несколько секунд тишины показываем «Скачивание пакетов»."""
    tr, f = A.Tracker("npx"), Feed()
    tr.update(f("подключаюсь к серверу"), 1001)
    check(A.KEYS[tr.step] == "prepare" and "npx" in tr.detail(), tr.detail())
    tr.update(f("подключаюсь к серверу"), 1000 + A.QUIET_SEC + 1)
    check(A.KEYS[tr.step] == "download" and tr.indeterminate, "долгая тишина — скачивание без точного процента")
    p1 = tr.percent
    tr.update(f("подключаюсь к серверу"), 1060)
    check(p1 < tr.percent < A.STEPS[A.INDEX["download"]][4], "шкала ползёт, но не выходит за этап")


def test_error_freezes_bar_and_marks_step():
    tr, f = A.Tracker("npx"), Feed()
    tr.update(f("подключаюсь к серверу", ["npm warn exec The following package was not found and will be installed: "
                                          "@playwright/mcp@0.0.86"]), 1002)
    check("@playwright/mcp" in tr.detail(), tr.detail())
    p = tr.percent
    tr.update(f("подключаюсь к серверу", error="«Playwright» не запустился", starting=False), 1100)
    check(tr.percent == p and tr.state(tr.step) == "error" and "не запустился" in tr.detail())


def test_new_run_resets_tracker():
    tr = A.Tracker("uvx")
    tr.update(Feed(1000.0)("готово", ready=True, starting=False), 1001)
    check(tr.percent == 100.0)
    tr.update(Feed(2000.0)("запускаю"), 2000.2)
    check(tr.step == 0 and tr.percent < 5, "новый запуск начинается с нуля")


def test_progress_reports_counters_for_the_window():
    winmcp.stop("win")
    for i in range(250):
        winmcp._add_log("win", f"line {i}")
    p = winmcp.progress("win")
    check(p["total"] == 250 and len(p["lines"]) == 200 and len(p["log"]) == winmcp.LOG_SHOWN, (p["total"], len(p["lines"])))
    winmcp.stop("win")
    check(winmcp.progress("win")["total"] == 0 and not winmcp.progress("win")["lines"], "остановка чистит прошлый запуск")


def _launcher():
    return [sys.executable, "-I", os.path.join(ROOT, "tests", "fake_stderr_launcher.py")]


def test_callback_error_does_not_mark_server_broken():
    """Окно настроек закрыли, пока сервер грузился: ошибка в on_ready не должна превращаться в «не запустился»."""
    winmcp.stop("web")
    winmcp.set_client(mcpclient.StdioClient(_launcher(), label="Playwright"), "web")
    done = threading.Event()

    def boom(_tools):
        done.set()
        raise RuntimeError("wrapped C/C++ object has been deleted")
    try:
        winmcp.warm_up({}, server="web", on_ready=boom)
        check(done.wait(20), winmcp.last_error("web"))
        time.sleep(0.2)
        check(winmcp.ready("web") and not winmcp.last_error("web"), winmcp.last_error("web"))
    finally:
        winmcp.stop("web")
        winmcp.set_client(None, "web")


def test_stop_during_start_does_not_block_and_stays_silent():
    """Сервер «качает» (долго молчит): остановка не ждёт 4 минуты и не оставляет ошибку «закрылся»."""
    slow = [sys.executable, "-c", "import time; time.sleep(60)"]
    winmcp.stop("web")
    winmcp.set_client(mcpclient.StdioClient(slow, label="Playwright"), "web")
    errors = []
    try:
        winmcp.warm_up({}, server="web", on_error=errors.append)
        time.sleep(0.5)
        check(winmcp.starting("web"), "запуск идёт")
        t = time.time()
        winmcp.stop("web")
        check(time.time() - t < 6, f"остановка заняла {time.time() - t:.1f} с")
        time.sleep(0.5)
        check(not winmcp.starting("web") and not winmcp.last_error("web") and not errors, (winmcp.last_error("web"), errors))
    finally:
        winmcp.stop("web")
        winmcp.set_client(None, "web")


def test_errors_name_the_real_server():
    client = mcpclient.StdioClient([sys.executable, "-c", "import sys; sys.exit(0)"], label="Playwright (браузер Edge)")
    try:
        client.start()
        check(False, "сервер сразу закрылся — должна быть ошибка")
    except mcpclient.McpError as e:
        check("Playwright" in str(e) and "Windows-MCP" not in str(e), str(e))
    finally:
        client.stop()


def test_profile_note_reaches_the_model():
    """Тон, обращение и «о себе» из настроек попадают в системную подсказку обычного разговора."""
    import stubs_for_tests
    stubs_for_tests.install()
    from core import brain as B
    from llm import cloud as cloud_api
    seen = {}
    b = B.Brain.__new__(B.Brain)
    b.cfg = {"user_name": "Аня", "user_tone": "playful", "user_about": "учусь на дизайнера"}
    b.conv_summary = ""
    b.dialog = type("D", (), {"messages": lambda self, limit=12: []})()
    b.harness = type("H", (), {"context": lambda self, q, local=False: ""})()
    b._profile = lambda: B.user_profile.empty()
    b._save_profile = lambda prof: None
    real = cloud_api.generate
    cloud_api.generate = lambda provider, key, messages, **kw: (seen.update(system=messages[0]["content"]), "Ок")[1]
    try:
        b._chat("привет", None, use_history=True)
        check("Аня" in seen["system"] and "юмор" in seen["system"] and "дизайнера" in seen["system"], seen["system"][-400:])
        b._chat("сводка", None, use_history=False)
        check("Аня" not in seen["system"], "фоновые запросы (сводки) без профиля")
    finally:
        cloud_api.generate = real


def test_model_answer_reports_fallback():
    from core import modelname
    from llm import cloud
    cfg = {"cloud_model": "mico4"}
    cloud.LAST.update({"mode": "pro3", "model": "GigaChat-3-Pro", "downgraded": True})
    try:
        text = modelname.answer("какая модель сейчас отвечает", cfg)
        check("Mico-4" in text and "Mico-3-Pro" in text, text)
    finally:
        cloud.LAST.update({"mode": "", "model": "", "downgraded": False})


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK agent_setup_steps")
