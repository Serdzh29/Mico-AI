"""Окно Mico Flow показывает, что делает сервер при запуске: этапы и строки вывода (скачивание uvx/npx).
Проверяем на настоящем процессе-заглушке: он пишет в stderr, как uvx или npx, и говорит протоколом MCP.
Запуск: python tests/test_agent_progress.py"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from win import mcpclient, winmcp


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def _wait(pred, sec=20):
    end = time.time() + sec
    while time.time() < end:
        if pred():
            return True
        time.sleep(0.05)
    return False


def _launcher():
    """Команда запуска, как её задаёт настройка win_mcp_cmd: пишет строки «скачивания» и запускает заглушку."""
    return [sys.executable, "-I", os.path.join(ROOT, "tests", "fake_stderr_launcher.py")]


def _launcher_cmd():
    """Команда одной строкой для win_mcp_cmd: пути с пробелами (например C:\\Mico AI) берём в кавычки."""
    import subprocess
    return subprocess.list2cmdline(_launcher())


def test_stages_and_stderr_reach_progress():
    """Клиент создаёт сам warm_up (с проводкой этапов и строк вывода). Платформу подменяем, чтобы он не отказал на Linux."""
    winmcp.stop("win")
    winmcp.set_client(None, "win")
    real = winmcp.sys.platform
    winmcp.sys.platform = "win32"                       # warm_up на Linux без клиента не запускает сервер
    try:
        cfg = {"win_mcp_cmd": _launcher_cmd()}
        winmcp.warm_up(cfg, server="win")
        check(_wait(lambda: winmcp.ready("win")), winmcp.last_error("win"))
        check(winmcp.tool_count("win") > 0, "инструменты пришли")
        prog = winmcp.progress("win")
        check(any("Downloading windows-mcp" in line for line in prog["log"]), prog["log"])
        check(prog["stage"] == "готово", prog["stage"])
    finally:
        winmcp.sys.platform = real
        winmcp.stop("win")


def test_stderr_is_drained_not_lost_in_client_tail():
    client = mcpclient.StdioClient(_launcher())
    try:
        client.start()
        check(any("Downloading" in l for l in client.log_tail), list(client.log_tail))
    finally:
        client.stop()


def test_no_log_hook_errors_break_startup():
    def boom(_line):
        raise RuntimeError("окно упало")
    client = mcpclient.StdioClient(_launcher(), on_log=boom)
    try:
        tools = client.start()
        check(tools, "запуск не сорвался из-за ошибки в окне")
    finally:
        client.stop()


def test_missing_program_gives_install_hint_with_server_name():
    """npx или uvx не установлены: вместо «WinError 2» — понятный текст с названием сервера и подсказкой."""
    client = mcpclient.StdioClient(["npx", "-y", "pkg"], label="Playwright (браузер Edge)", env={"PATH": ""})
    try:
        client.start()
        check(False, "несуществующая команда не должна запускаться")
    except mcpclient.McpError as e:
        msg = str(e)
        check("Playwright" in msg and "npx" in msg, msg)
        check("Node.js" in msg, msg)
        check("WinError" not in msg and "Windows-MCP" not in msg, msg)
    finally:
        client.stop()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK agent_progress")
