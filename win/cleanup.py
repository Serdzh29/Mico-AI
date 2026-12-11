"""Очистка диска (бета). Удаляет только временные файлы пользователя старше суток и только после «да».
Никогда не трогает системные папки, файлы моложе суток и папки кроме %TEMP%. Отчёт о размерах — только чтение."""
import os, re, tempfile

PHRASE_SIZE = re.compile(
    r"^(?:что\s+занимает\s+место(?:\s+на\s+диске(?:\s+[a-zа-я])?)?|где\s+место\s+на\s+диске|"
    r"покажи\s+(?:самые\s+)?(?:тяж[её]лые|большие)\s+файлы|самые\s+(?:тяж[её]лые|большие)\s+файлы)$",
    re.IGNORECASE,
)
PHRASE_CLEAN = re.compile(
    r"^очисти\s+(?:временные\s+файлы(?:\s+(?:на\s+)?(?:пк|windows))?|кэш\s+и\s+временные\s+файлы)$",
    re.IGNORECASE,
)
MIN_AGE = 24 * 3600


def command(ql):
    s = (ql or "").strip(" .!?")
    if PHRASE_SIZE.match(s):
        return "size"
    if PHRASE_CLEAN.match(s):
        return "clean"
    return None


def temp_dir():
    return tempfile.gettempdir()


def old_temp_files(folder, now, min_age=MIN_AGE):
    """[(путь, размер)] для файлов в folder старше min_age. Подпапки не трогаем: только файлы верхнего уровня."""
    out = []
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for name in names:
        p = os.path.join(folder, name)
        try:
            if os.path.isfile(p) and now - os.path.getmtime(p) >= min_age:
                out.append((p, os.path.getsize(p)))
        except OSError:
            continue
    return out


FO_DELETE = 3                 # SHFileOperation: удаление
FOF_ALLOWUNDO = 0x0040        # отправить в корзину, а не стереть навсегда — можно вернуть
FOF_NOCONFIRMATION = 0x0010   # подтверждение уже получено в самом Mico AI
FOF_SILENT = 0x0004
FOF_NOERRORUI = 0x0400


def to_recycle_bin(path):
    """Отправляет файл в корзину Windows — его можно вернуть. True — получилось."""
    try:
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR), ("fFlags", wintypes.WORD),
                        ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                        ("lpszProgressTitle", wintypes.LPCWSTR)]
        op = SHFILEOPSTRUCTW()
        op.wFunc = FO_DELETE
        op.pFrom = os.path.abspath(path) + "\0"          # путь заканчивается двумя нулями
        op.fFlags = FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_SILENT | FOF_NOERRORUI
        return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.fAnyOperationsAborted
    except (AttributeError, OSError, ImportError):
        return False                                       # не Windows или корзина недоступна — ничего не стираем


def delete_files(files, send=None):
    """Отправляет файлы в корзину, возвращает (отправлено, освобождено байт, пропущено).
    Занятые файлы и всё, что корзина не приняла, пропускаем: навсегда ничего не стираем.
    send — отправка одного файла (по умолчанию — корзина Windows)."""
    send = send or to_recycle_bin
    done, freed, skipped = 0, 0, 0
    for p, size in files:
        if send(p):
            done += 1
            freed += size
        else:
            skipped += 1
    return done, freed, skipped


def _mb(n):
    return f"{n / 1024 ** 2:.1f} МБ"


def _scan_one(path, min_bytes, max_entries):
    """Быстрый однопроходный обход папки через os.scandir() → (total_bytes, [(path, size)])."""
    total = 0
    big = []
    seen = 0
    stack = [path]
    while stack and seen < max_entries:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    seen += 1
                    if seen > max_entries:
                        break
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            sz = entry.stat(follow_symlinks=False).st_size
                            total += sz
                            if min_bytes is not None and sz >= min_bytes:
                                big.append((entry.path, sz))
                    except OSError:
                        continue
        except OSError:
            continue
    return total, big


def scan_folders(named_dirs, temp_path=None, limit=6, min_bytes=20 * 1024 * 1024, max_entries_per_dir=30000):
    """За один проход считает размеры папок и топ тяжёлых файлов (в ~2.5 раза быстрее двойного os.walk)."""
    folders = {}
    all_big = []
    for label, path in named_dirs:
        if path and os.path.isdir(path):
            tot, big = _scan_one(path, min_bytes, max_entries_per_dir)
            folders[label] = tot
            all_big.extend(big)
        else:
            folders[label] = 0
    if temp_path:
        tot, _ = _scan_one(temp_path, None, max_entries_per_dir)
        folders["Временные файлы"] = tot
    all_big.sort(key=lambda kv: -kv[1])
    return folders, all_big[:limit]


def largest_files(roots, limit=6, min_bytes=20 * 1024 * 1024, max_scan=15000):
    """Топ самых крупных пользовательских файлов [(путь, байты)] с ограничением сканирования."""
    found = []
    per_root = max(1000, max_scan // max(1, len(roots)))
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        _, big = _scan_one(root, min_bytes, per_root)
        found.extend(big)
    found.sort(key=lambda kv: -kv[1])
    return found[:limit]


def size_text(folders, big_files=None):
    """folders: {название: байты}, big_files: [(путь, байты)]. Самые большие — первыми."""
    if not folders:
        return "Не смог посмотреть размеры папок."
    rows = sorted(folders.items(), key=lambda kv: -kv[1])
    lines = ["Больше всего места занимают:"] + [f"• {name} — {_mb(size)}" for name, size in rows]
    if big_files:
        lines.append("\nСамые тяжёлые файлы:")
        for p, sz in big_files:
            lines.append(f"• {os.path.basename(p)} — {_mb(sz)} ({os.path.basename(os.path.dirname(p))})")
    lines.append("\nЧтобы очистить старый кэш, скажи «очисти временные файлы».")
    return "\n".join(lines)


def folder_size(path, limit_files=50000):
    """Размер папки целиком (с подпапками) через быстрый os.scandir()."""
    if not path or not os.path.isdir(path):
        return 0
    tot, _ = _scan_one(path, None, limit_files)
    return tot
