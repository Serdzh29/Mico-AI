"""Локальная база знаний пользователя поверх уже зашифрованного хранилища Mico."""
import hashlib
import os
import time

from core import fileindex, reader

MAX_FILES = 2500
MAX_FILE_BYTES = 4 * 1024 * 1024
SKIP_NAMES = {".env", "id_rsa", "id_ed25519", "credentials.json", "token.json", "secrets.json",
              "api_keys.bin", "connectors.bin", "config.json", ".netrc", ".npmrc", ".pypirc"}
SENSITIVE_EXTS = (".pem", ".key", ".pfx", ".p12", ".kdbx", ".ovpn", ".ppk")
SENSITIVE_NAME_PARTS = ("secret", "credential", "token", "password", "passwd", "private_key", "api_key")


def _sensitive_filename(name):
    orig = str(name or "").strip().casefold()
    if orig in SKIP_NAMES or orig.endswith(SENSITIVE_EXTS) or orig.startswith(".env."):
        return True
    low = orig.replace("-", "_").replace(".", "_")
    return low in SKIP_NAMES or any(part in low for part in SENSITIVE_NAME_PARTS)


def _inside_root(root_real, target_path):
    try:
        target_real = os.path.realpath(target_path)
        return os.path.commonpath([root_real, target_real]).casefold() == root_real.casefold()
    except (OSError, ValueError):
        return False


def _key(path):
    return hashlib.sha1(os.path.normcase(os.path.abspath(path)).encode("utf-8", "replace")).hexdigest()


def normalize_folders(folders):
    out, seen = [], set()
    for folder in folders or []:
        path = os.path.abspath(os.path.expanduser(str(folder)))
        key = os.path.normcase(path)
        if os.path.isdir(path) and key not in seen:
            seen.add(key)
            out.append(path)
    return out


def index_folders(folders, store, max_files=MAX_FILES):
    if store is None:
        raise RuntimeError("Хранилище Mico не подключено.")
    folders = normalize_folders(folders)
    known = store.file_index_mtimes()
    scanned = updated = skipped = errors = 0
    processed_keys = set()
    limited = False
    for folder in folders:
        folder_real = os.path.realpath(folder)
        for root, dirs, names in os.walk(folder, followlinks=False):
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".")
                and d.lower() not in {"node_modules", ".git", "venv", ".venv", "__pycache__"}
                and not os.path.islink(os.path.join(root, d))
            ]
            for name in names:
                if scanned >= max_files:
                    limited = True
                    break
                if _sensitive_filename(name) or name.startswith("."):
                    skipped += 1
                    continue
                path = os.path.join(root, name)
                if os.path.islink(path) or not _inside_root(folder_real, path):
                    skipped += 1
                    continue
                if reader.kind(path) != "text":
                    skipped += 1
                    continue
                try:
                    stat = os.stat(path)
                except OSError:
                    errors += 1
                    continue
                scanned += 1
                if stat.st_size > MAX_FILE_BYTES:
                    skipped += 1
                    continue
                key = _key(path)
                if key in processed_keys:
                    continue
                processed_keys.add(key)
                mtime = int(getattr(stat, "st_mtime_ns", stat.st_mtime * 1_000_000_000))
                if known.get(key) == mtime:
                    continue
                try:
                    text = reader.read_text(path)
                    store.replace_file_chunks(key, path, mtime, fileindex.chunks(text) if text else [])
                    updated += 1
                except Exception:
                    errors += 1
            if limited:
                break
        if limited:
            break
    removed_stale = 0
    removed_keys = set()
    if folders and hasattr(store, "remove_file_chunks"):
        for path, _part in store.load_file_chunks():
            absolute = os.path.abspath(path)
            k = _key(absolute)
            if k in removed_keys:
                continue
            inside_selected = False
            for folder in folders:
                try:
                    if os.path.commonpath([folder, absolute]).casefold() == folder.casefold():
                        inside_selected = True
                        break
                except ValueError:
                    continue
            if inside_selected and (not os.path.isfile(absolute) or reader.kind(absolute) != "text" or _sensitive_filename(os.path.basename(absolute))):
                store.remove_file_chunks(k)
                removed_keys.add(k)
                removed_stale += 1
    return {"scanned": scanned, "updated": updated, "skipped": skipped, "errors": errors,
            "removed_stale": removed_stale, "limited": limited, "folders": folders}


def remove_indexed_folder(folder, store):
    """Удаляет из локального индекса только записи внутри явно убранной папки."""
    if store is None:
        return 0
    folder = os.path.abspath(os.path.expanduser(str(folder)))
    removed = set()
    for path, _part in store.load_file_chunks():
        absolute = os.path.abspath(path)
        try:
            inside = os.path.commonpath([folder, absolute]).casefold() == folder.casefold()
        except ValueError:
            inside = False
        if inside:
            key = _key(absolute)
            if key not in removed:
                store.remove_file_chunks(key)
                removed.add(key)
    return len(removed)


def search(query, store, limit=5):
    if store is None:
        return []
    index = fileindex.Index()
    grouped = {}
    for path, part in store.load_file_chunks():
        grouped.setdefault(path, []).append(part)
    for path, chunks in grouped.items():
        index.add(path, "\n".join(chunks))
    return index.search(str(query or "").strip(), k=max(1, min(10, int(limit))))


def source_lines(hits):
    return [f"{os.path.basename(h.get('path', 'файл'))} · {h.get('path', '')}: {h.get('snippet', '')}" for h in hits]


import re

_KB_QUERY = re.compile(r"^\s*(?:найди|поищи|поиск)\s+в\s+базе\s+знаний\s*[:,]?\s*(?P<query>.+?)\s*[.!?]*$", re.I | re.S)

def parse_query(text):
    match = _KB_QUERY.match(str(text or ""))
    return match.group("query").strip() if match else None
