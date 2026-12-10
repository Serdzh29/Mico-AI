"""Проверка локальной индексирующей логики на временной папке."""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import knowledge_base as K


class Store:
    def __init__(self): self.rows = {}; self.times = {}
    def file_index_mtimes(self): return dict(self.times)
    def replace_file_chunks(self, key, path, mtime, chunks):
        self.times[key] = mtime; self.rows[key] = (path, list(chunks))
    def load_file_chunks(self):
        return [(path, chunk) for path, chunks in self.rows.values() for chunk in chunks]
    def remove_file_chunks(self, key):
        self.rows.pop(key, None); self.times.pop(key, None)


def test_index_and_search():
    store=Store()
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "notes.txt"), "w", encoding="utf-8") as f:
            f.write("Mico AI умеет запускать браузерных агентов и автоматизировать задачи Windows.\n\n")
        with open(os.path.join(d, "secrets.json"), "w", encoding="utf-8") as f:
            f.write('{"api_key":"never index"}')
        with open(os.path.join(d, "personal_api_key_backup.txt"), "w", encoding="utf-8") as f:
            f.write("password=do not index")
        stats=K.index_folders([d], store)
        assert stats["updated"] == 1
        assert stats["skipped"] >= 2
        hits=K.search("браузерных агентов", store)
        assert hits and hits[0]["path"].endswith("notes.txt")
        assert "never index" not in str(store.load_file_chunks())


def test_remove_selected_folder_clears_only_its_index():
    store=Store()
    with tempfile.TemporaryDirectory() as root:
        a=os.path.join(root, "A"); b=os.path.join(root, "B")
        os.makedirs(a); os.makedirs(b)
        pa=os.path.join(a, "a.txt"); pb=os.path.join(b, "b.txt")
        with open(pa, "w", encoding="utf-8") as f: f.write("Текст из первой папки для поиска данных.")
        with open(pb, "w", encoding="utf-8") as f: f.write("Текст из второй папки для поиска данных.")
        K.index_folders([root], store)
        removed=K.remove_indexed_folder(a, store)
        assert removed == 1
        remaining=[p for p, _ in store.load_file_chunks()]
        assert remaining and all(os.path.abspath(p) == os.path.abspath(pb) for p in remaining)


def test_parse_explicit_query():
    assert K.parse_query("найди в базе знаний: Windows агент") == "Windows агент"
    assert K.parse_query("что ты умеешь?") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok ", name)
    print("OK mico_upgrade_knowledge")
