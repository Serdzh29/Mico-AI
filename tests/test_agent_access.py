"""Агент: соглашение, главный переключатель и раздельное включение Windows-MCP и Playwright. Без Qt и Windows.
Запуск: python tests/test_agent_access.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from win import agentaccess as A
from win import winmcp


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def test_nothing_runs_without_consent():
    cfg = {"agent_on": True}
    check(not A.accepted(cfg), "без записи соглашения оно не принято")
    check(not A.can_run(cfg), "без соглашения агент не работает, даже если включён")
    check(not winmcp.enabled({**cfg, "win_mcp_on": True, "web_mcp_on": True}, "win"), "Windows-MCP без соглашения выключен")
    check(not winmcp.enabled({**cfg, "web_mcp_on": True}, "web"), "Playwright без соглашения выключен")


def test_old_consent_version_does_not_count():
    cfg = {"agent_on": True, "agent_consent": {"version": A.CONSENT_VERSION - 1}}
    check(not A.accepted(cfg), "старая версия соглашения не действует")
    check(not A.can_run(cfg), "со старой версией агент не работает")


def test_accept_then_switch_on_enables_both_servers_separately():
    cfg = A.accept({"agent_on": True, "win_mcp_on": True, "web_mcp_on": False})
    check(A.accepted(cfg) and A.can_run(cfg), "после принятия и включения агент работает")
    check(winmcp.enabled(cfg, "win"), "Windows-MCP включён отдельно")
    check(not winmcp.enabled(cfg, "web"), "Playwright выключен, даже если агент включён")
    cfg["web_mcp_on"] = True
    cfg["win_mcp_on"] = False
    check(winmcp.enabled(cfg, "web") and not winmcp.enabled(cfg, "win"), "серверы не связаны между собой")


def test_master_switch_off_disables_both_servers():
    cfg = A.accept({"agent_on": True, "win_mcp_on": True, "web_mcp_on": True})
    cfg["agent_on"] = False
    check(not winmcp.enabled(cfg, "win") and not winmcp.enabled(cfg, "web"), "агент выключен — оба сервера выключены")


def test_revoke_turns_agent_off_and_forgets_consent():
    cfg = A.accept({"agent_on": True})
    A.revoke(cfg)
    check(not cfg.get("agent_on") and "agent_consent" not in cfg, "отзыв выключает агента и забывает соглашение")
    check(not A.can_run(cfg), "после отзыва агент не работает")


def test_consent_text_names_both_servers_and_stop_phrase():
    text = A.consent_text()
    check("Windows" in text and "стоп агент" in text, "соглашение называет сервер и способ остановки")
    check("openclaw" not in text.lower() and "OpenClaw" not in text, "в соглашении нет openclaw")
    check(len(A.consent_items()) >= 5, "пункты соглашения на месте")


def test_server_titles_and_gate_keys():
    check(winmcp.GATE == {"win": "win_mcp_on", "web": "web_mcp_on"}, winmcp.GATE)
    check(set(winmcp.SERVERS) == {"win", "web"}, "два сервера: Windows-MCP и Playwright")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK agent_access")
