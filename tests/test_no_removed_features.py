"""Удалённые функции не должны вернуться: перевод текста, поиск файлов и программ, индекс компьютера.
История версий (version.py, CHANGELOG.md, BACKLOG.md) — это записи о прошлом, их не проверяем."""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORY = {
    "setup/version.py", "CHANGELOG.md", "BACKLOG.md",
    # Original locations remain allowed during archival migration.
    "AGENT_FIX_REPORT.md",
    "CHANGES_MICO_14.md",
    "CHANGES_MICO_3_5_ULTRA.md",
    "MICO_1128_UPGRADE_REPORT.md",
    "MICO_1130_UI_FLOW_TOOLS_REPORT.md",
    "docs/history/AGENT_FIX_REPORT.md",
    "docs/history/CHANGES_MICO_14.md",
    "docs/history/CHANGES_MICO_3_5_ULTRA.md",
    "docs/history/MICO_1128_UPGRADE_REPORT.md",
    "docs/history/MICO_1130_UI_FLOW_TOOLS_REPORT.md",
}
# «проиндексируй документы» в core/memory_hub.py — новый поиск по содержимому своих файлов (tests/test_knowledge_features.py),
# а не удалённый «Индекс компьютера»; для него запрещены только старые имена
ALLOWED = {"core/memory_hub.py": {r"проиндексируй", r"load_index"}}
BANNED = [
    r"Ctrl\+Alt\+T", r"переведи\s+буфер", r"Перевести буфер", r"гугл переводчик", r"translate_selection",
    r"def translate\b", r"hk_tr\b", r"Найти файл", r"find_files", r"\"find_file\"", r"def find_file\b",
    r"indexer", r"проиндексируй", r"найди телеграм", r"Индекс компьютера", r"## Индекс",
    r"index_on", r"replace_index", r"load_index", r"on_index_text", r"index_text", r"status_lbl",
    r"_idx\b", r"start_index", r"index_records",
]
found = []
for root, dirs, files in os.walk(ROOT):
    # тесты сами перечисляют запрещённое; node_modules, сборка, сайт и отдельный проект mico-ad — не код Mico
    dirs[:] = [d for d in dirs if d not in ("__pycache__", ".github", "tests", "node_modules", "build", "dist", "mico-ad", "site")]
    for name in files:
        path = os.path.join(root, name)
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")   # сравниваем с HISTORY по нормализованному пути
        # Имена архивных отчётов перечислены явно в HISTORY: это история, а не код.
        if rel in HISTORY or not name.endswith((".py", ".md", ".txt")):
            continue
        text = open(path, encoding="utf-8", errors="replace").read()
        for pat in BANNED:
            if pat in ALLOWED.get(rel, ()):
                continue
            if re.search(pat, text):
                found.append((os.path.relpath(path, ROOT), pat))
assert not found, found
assert not os.path.exists(os.path.join(ROOT, "indexer.py"))
assert not os.path.exists(os.path.join(ROOT, "tests", "test_index.py"))

if __name__ == "__main__":
    print("OK test_no_removed_features")
