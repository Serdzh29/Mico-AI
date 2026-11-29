"""Mico Code и openclaw (Mico Flow) удалены. Этот тест не даёт им вернуться.
История версий (version.py, CHANGELOG.md, BACKLOG.md) — записи о прошлом, их не проверяем.
Запуск: python tests/test_removed_code_and_openclaw.py"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = {"setup/version.py", "CHANGELOG.md", "BACKLOG.md"}
GONE_FILES = [
    "ui/codepage.py", "ui/codeview.py", "ui/agentpage.py", "llm/codechat.py",
    "win/codework.py", "win/codeflow.py",
    "win/flow.py", "win/flow_guard.py", "win/flow_runtime.py", "win/flow_plugin_bundle.py",
    "win/flow_policy.py", "ui/flow_panel.py", "setup/build_flow_bundle.py",
]
BANNED = [
    r"openclaw", r"flow_plugin", r"flow_panel", r"flow_runtime", r"flow_guard",
    r"flow_policy", r"win import flow\b", r"codechat", r"codework", r"codeflow", r"codepage",
    r"codeview", r"agentpage", r"ModeSwitch", r"ChatPager", r"Mico Code", r"FLOW_IN_DEVELOPMENT",
]


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


def test_removed_files_are_gone():
    left = [f for f in GONE_FILES if os.path.exists(os.path.join(ROOT, f))]
    check(not left, left)
    check(not os.path.isdir(os.path.join(ROOT, "win", "flow_plugin")), "папка плагина openclaw осталась")


def test_no_references_to_removed_features():
    found = []
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".github", "tests", "node_modules", "build", "dist")]
        for name in files:
            path = os.path.join(root, name)
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            if rel in HISTORY or not name.endswith((".py", ".md", ".txt", ".spec")):
                continue
            text = open(path, encoding="utf-8", errors="replace").read()
            for pat in BANNED:
                if re.search(pat, text, re.IGNORECASE if pat == "openclaw" else 0):
                    found.append((rel, pat))
    check(not found, found)


def test_agent_tab_has_no_beta_label():
    src = open(os.path.join(ROOT, "ui", "agent_panel.py"), encoding="utf-8").read()
    check("BETA" not in src, "в панели агента нет пометки BETA")
    onb = open(os.path.join(ROOT, "ui", "onboarding.py"), encoding="utf-8").read()
    check("пока в BETA" not in onb and '"BETA"' not in onb, "в онбординге агента нет пометки BETA")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK removed_code_and_openclaw")
