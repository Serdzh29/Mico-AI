"""Регрессии исправлений агента: Playwright без лишних «да», режим действия в политике, путь с кавычками,
остановленный сервер не поднимается сам, слово «word» не ловит «password». Запуск: python tests/test_agent_regressions.py"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from win import agent_policy as P, osagent as O, winmcp as W, mcpclient


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def test_playwright_reads_need_no_yes():
    for tool in ("browser_snapshot", "browser_take_screenshot", "browser_wait_for", "browser_find"):
        check(P.decide(f"web_{tool}", {})[0] == P.READ, tool)
    check(P.decide("web_browser_navigate", {"url": "https://a.ru"})[0] == P.ACT, "переход — обратимо")
    O.set_mcp_tools([W.spec_of({"name": "browser_snapshot", "inputSchema": {"type": "object"}}, "web")], "web")
    try:
        check(not O.needs_confirm("web_browser_snapshot", 0, {}), "снимок страницы — без «да»")
    finally:
        O.set_mcp_tools([], "web")


def test_playwright_input_is_guarded_like_windows_input():
    level, _ = P.decide("web_browser_click", {"element": "Войти"}, active_title="Сбербанк — вход")
    check(level == P.DENY, "клик в банковской вкладке запрещён")
    level, _ = P.decide("web_browser_type", {"text": "1"}, active_title="Банк — вход")
    check(level == P.DENY, "ввод в банковской вкладке запрещён")
    level, _ = P.decide("web_browser_click", {"element": "Оплатить"})
    check(level == P.CONFIRM, "кнопка оплаты — только после «да»")


def test_mode_argument_is_read_by_policy():
    check(P.decide("win_Process", {"mode": "kill", "name": "x"})[0] == P.CONFIRM, "kill процесса — не чтение")
    check(P.decide("win_Process", {"mode": "list"})[0] == P.READ, "список процессов — чтение")
    check(P.decide("win_Process", {})[0] == P.CONFIRM, "без режима — с «да»")
    check(P.decide("win_FileSystem", {"mode": "list"})[0] == P.READ, "список файлов — чтение")
    check(P.decide("win_FileSystem", {"mode": "delete", "path": "x"})[0] == P.CONFIRM, "удаление — с «да»")


def test_command_path_with_quotes():
    cmd = {"win_mcp_cmd": '"C:\\Program Files\\uv\\uvx.exe" --from windows-mcp serve'}
    argv = W.command(cmd, "win")
    check(argv[0] == "C:\\Program Files\\uv\\uvx.exe", argv[0])
    check(argv[1:] == ["--from", "windows-mcp", "serve"], argv)


def test_word_keyword_not_matched_inside_password():
    check(not W.wants("придумай хороший пароль"), "«пароль» — не задача агента по слову word")
    check(W.wants("открой ворд"), "«ворд» — задача агента")


def test_stopped_server_is_not_restarted_by_call():
    W.stop("web")
    try:
        try:
            W.call("browser_snapshot", {}, server="web")
            check(False, "после остановки вызов должен отказать")
        except mcpclient.McpError as e:
            check("не запущен" in str(e), str(e))
    finally:
        W.set_client(None, "web")


def test_builtin_duplicates_yield_to_ready_server():
    from core import agentloop as L
    names = ["open_url", "new_tab", "set_volume", "win_Snapshot", "web_browser_navigate"]
    check(O.prefer_external(names, []) == names, "сервер не готов — список не трогаем")
    O.set_mcp_tools([W.spec_of({"name": "browser_navigate", "inputSchema": {"type": "object"}}, "web")], "web")
    try:
        left = O.prefer_external(names, ["web"])
        check("open_url" not in left and "new_tab" not in left, left)
        check("set_volume" in left, "обычные действия остаются")
    finally:
        O.set_mcp_tools([], "web")


def test_agent_task_cannot_finish_with_text_before_any_action():
    from core import agentloop as L
    replies = iter(["Я не вижу содержимое страницы, и выдумывать не буду.", '{"action": "web_browser_snapshot", "args": {}}',
                    "На странице новости."])
    seen = []

    def ask(turns):
        seen.append(len(turns))
        return next(replies)

    def parse(raw):
        return ("web_browser_snapshot", {}) if "action" in raw else None

    out = L.run("агент, открой ya.ru и скажи, что на странице", ask, parse, lambda r: False,
                {"web_browser_snapshot"}, lambda *a: True, lambda n, a: "дерево страницы", lambda *a: False,
                must_act=True)
    check(out.raw == "На странице новости.", out)
    check(len(out.steps) == 1, out.steps)


def test_plain_question_still_answers_without_action():
    from core import agentloop as L
    out = L.run("что такое процесс", lambda t: "Процесс — это запущенная программа.", lambda r: None,
                lambda r: False, set(), lambda *a: True, lambda *a: "", lambda *a: False, must_act=False)
    check(out.raw and not out.steps, out)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
