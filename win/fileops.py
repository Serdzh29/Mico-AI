"""Быстрые действия с файлами и картинками в пользовательских папках:
- конвертация изображений (PNG/JPG/WEBP/BMP) в подпапку (оригиналы не трогаем);
- сжатие фото с показом сэкономленных МБ (оригиналы сохраняются);
- безопасная распаковка последнего ZIP-архива (с защитой от Zip Slip);
- объединение PDF-файлов из папки (через pypdf);
- переименование фото в папке по дате (с превью и откатом).

Все изменяющие операции сначала показывают план и ждут подтверждения «да/нет»."""
import os
import re
import time
import zipfile

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
FOLDER_ALIASES = {
    "загрузк": "Downloads", "downloads": "Downloads",
    "рабоч": "Desktop", "desktop": "Desktop",
    "изображен": "Pictures", "картинк": "Pictures", "фото": "Pictures", "pictures": "Pictures",
    "документ": "Documents", "documents": "Documents",
}
FOLDER_LABELS = {
    "Downloads": "Загрузки", "Desktop": "Рабочий стол",
    "Pictures": "Изображения", "Documents": "Документы",
}

_CONVERT_RE = re.compile(
    r"^(?:переведи|перевод|конвертируй|преобразуй|сделай)\s+(?:(?P<src>png|jpg|jpeg|webp|bmp)\s+|(?:все\s+)?(?:фото\w*|картинк\w*|изображени\w*)\s+)"
    r"(?:(?:в|из|на|с)\s+(?P<f0>загруз\w*|рабоч\w*\s+стол\w*|изображен\w*|документ\w*)\s+)?"
    r"в\s+(?P<dst>png|jpg|jpeg|webp|bmp)"
    r"(?:\s+(?:в|из|на|с)\s+(?P<f1>загруз\w*|рабоч\w*\s+стол\w*|изображен\w*|документ\w*))?\W*$",
    re.IGNORECASE,
)
_COMPRESS_RE = re.compile(
    r"^(?:сожми|уменьши|оптимизируй)\s+(?:все\s+)?(?:фото\w*|картинк\w*|изображени\w*)"
    r"(?:\s+(?:в|из|на|с)\s+(?P<folder>загруз\w*|рабоч\w*\s+стол\w*|изображен\w*|документ\w*))?\W*$",
    re.IGNORECASE,
)
_UNZIP_RE = re.compile(
    r"^(?:распакуй|разархивируй)\s+(?:последн\w+\s+)?(?:архив|zip)"
    r"(?:\s+(?:в|из|на|с)\s+(?P<folder>загруз\w*|рабоч\w*\s+стол\w*|документ\w*))?\W*$",
    re.IGNORECASE,
)
_MERGE_PDF_RE = re.compile(
    r"^(?:объедини|склей|собери)\s+(?:все\s+)?pdf(?:\s+файлы?)?"
    r"(?:\s+(?:в|из|на|с)\s+(?P<folder>загруз\w*|рабоч\w*\s+стол\w*|документ\w*))?\W*$",
    re.IGNORECASE,
)
_RENAME_DATE_RE = re.compile(
    r"^переименуй\s+(?:все\s+)?(?:фото\w*|картинк\w*|изображени\w*)"
    r"(?:\s+(?:в|из|на|с)\s+(?P<folder>загруз\w*|рабоч\w*\s+стол\w*|изображен\w*))?\s+по\s+дате\W*$",
    re.IGNORECASE,
)


def resolve_folder(raw, home=None):
    """Название папки пользователя → (полный_путь, русское_название). Учитывает OneDrive через known_folder()."""
    r = (raw or "").lower().replace("ё", "е").strip()
    key = "Downloads"
    for alias, folder in FOLDER_ALIASES.items():
        if alias in r:
            key = folder
            break
    if home is not None:
        return os.path.join(home, key), FOLDER_LABELS.get(key, key)
    try:
        from win import system as W
        return W.known_folder(key), FOLDER_LABELS.get(key, key)
    except Exception:
        return os.path.join(os.path.expanduser("~"), key), FOLDER_LABELS.get(key, key)


def parse_command(ql):
    s = " ".join(str(ql or "").strip().split())
    if not s:
        return None
    m = _CONVERT_RE.match(s)
    if m:
        src = (m.group("src") or "").lower()
        dst = m.group("dst").lower()
        if dst == "jpeg":
            dst = "jpg"
        return {"kind": "convert_images", "src_ext": ("." + src) if src else None,
                "dst_ext": "." + dst, "folder": m.group("f0") or m.group("f1") or "загрузки"}
    m = _COMPRESS_RE.match(s)
    if m:
        return {"kind": "compress_images", "folder": m.group("folder") or "загрузки"}
    m = _UNZIP_RE.match(s)
    if m:
        return {"kind": "unzip_latest", "folder": m.group("folder") or "загрузки"}
    m = _MERGE_PDF_RE.match(s)
    if m:
        return {"kind": "merge_pdfs", "folder": m.group("folder") or "загрузки"}
    m = _RENAME_DATE_RE.match(s)
    if m:
        return {"kind": "rename_by_date", "folder": m.group("folder") or "загрузки"}
    return None


def list_images(folder, src_ext=None, limit=80):
    if not os.path.isdir(folder):
        return []
    wanted = {src_ext} if src_ext else IMAGE_EXTS
    if src_ext == ".jpg":
        wanted = {".jpg", ".jpeg"}
    out = []
    try:
        for fn in sorted(os.listdir(folder)):
            p = os.path.join(folder, fn)
            if os.path.isfile(p) and os.path.splitext(fn)[1].lower() in wanted:
                out.append(p)
                if len(out) >= limit:
                    break
    except OSError:
        pass
    return out


def convert_images(files, dst_ext, folder):
    """Конвертирует изображения в подпапку Конвертировано_<EXT>, не изменяя оригиналы."""
    from PIL import Image
    fmt_map = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".bmp": "BMP"}
    fmt = fmt_map.get(dst_ext.lower(), "JPEG")
    out_dir = os.path.join(folder, f"Конвертировано_{dst_ext.lstrip('.').upper()}")
    os.makedirs(out_dir, exist_ok=True)
    done, failed = 0, 0
    for src in files:
        try:
            with Image.open(src) as im:
                if fmt == "JPEG" and im.mode in ("RGBA", "LA", "P"):
                    bg = Image.new("RGB", im.size, (255, 255, 255))
                    rgba = im.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[-1])
                    im = bg
                elif fmt == "JPEG" and im.mode != "RGB":
                    im = im.convert("RGB")
                base = os.path.splitext(os.path.basename(src))[0]
                dst = os.path.join(out_dir, base + dst_ext)
                save_kw = {"quality": 90, "optimize": True} if fmt in ("JPEG", "WEBP") else {}
                im.save(dst, format=fmt, **save_kw)
                done += 1
        except Exception:
            failed += 1
    return done, failed, out_dir


def compress_images(files, folder, max_side=1920, quality=80):
    """Сжимает фото в подпапку «Сжатые», возвращая (готово, сэкономлено_байт, папка)."""
    from PIL import Image
    out_dir = os.path.join(folder, "Сжатые")
    os.makedirs(out_dir, exist_ok=True)
    done, saved_bytes = 0, 0
    for src in files:
        try:
            orig_sz = os.path.getsize(src)
            with Image.open(src) as im:
                im.thumbnail((max_side, max_side))
                base = os.path.splitext(os.path.basename(src))[0]
                ext = os.path.splitext(src)[1].lower()
                if ext in (".jpg", ".jpeg"):
                    if im.mode != "RGB":
                        im = im.convert("RGB")
                    dst = os.path.join(out_dir, base + ".jpg")
                    im.save(dst, format="JPEG", quality=quality, optimize=True)
                elif ext == ".webp":
                    dst = os.path.join(out_dir, base + ".webp")
                    im.save(dst, format="WEBP", quality=quality)
                else:
                    dst = os.path.join(out_dir, base + ".jpg")
                    if im.mode in ("RGBA", "LA", "P"):
                        bg = Image.new("RGB", im.size, (255, 255, 255))
                        rgba = im.convert("RGBA")
                        bg.paste(rgba, mask=rgba.split()[-1])
                        im = bg
                    elif im.mode != "RGB":
                        im = im.convert("RGB")
                    im.save(dst, format="JPEG", quality=quality, optimize=True)
                new_sz = os.path.getsize(dst)
                saved_bytes += max(0, orig_sz - new_sz)
                done += 1
        except Exception:
            continue
    return done, saved_bytes, out_dir


def find_latest_zip(folder):
    if not os.path.isdir(folder):
        return None
    zips = []
    try:
        for fn in os.listdir(folder):
            p = os.path.join(folder, fn)
            if os.path.isfile(p) and fn.lower().endswith(".zip"):
                zips.append((os.path.getmtime(p), p))
    except OSError:
        return None
    if not zips:
        return None
    zips.sort(reverse=True)
    return zips[0][1]


def safe_unzip(zip_path, max_files=2000, max_total_bytes=1024 * 1024 * 1024):
    """Безопасная распаковка ZIP с защитой от Zip Slip и zip-бомб."""
    base = os.path.splitext(os.path.basename(zip_path))[0]
    out_dir = os.path.join(os.path.dirname(zip_path), base)
    n = 2
    while os.path.exists(out_dir):
        out_dir = os.path.join(os.path.dirname(zip_path), f"{base} ({n})")
        n += 1
    os.makedirs(out_dir, exist_ok=True)
    real_root = os.path.realpath(out_dir)
    extracted, total_bytes = 0, 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > max_files:
            raise ValueError(f"В архиве слишком много файлов ({len(infos)} > {max_files})")
        for info in infos:
            total_bytes += info.file_size
            if total_bytes > max_total_bytes:
                raise ValueError("Архив слишком большой для автоматической распаковки (> 1 ГБ)")
            target = os.path.realpath(os.path.join(real_root, info.filename))
            if not (target == real_root or target.startswith(real_root + os.sep)):
                raise ValueError(f"Опасный путь в архиве (Zip Slip): {info.filename}")
        for info in infos:
            zf.extract(info, real_root)
            extracted += 1
    return extracted, out_dir


def list_pdfs(folder, limit=50):
    if not os.path.isdir(folder):
        return []
    out = []
    try:
        for fn in sorted(os.listdir(folder)):
            p = os.path.join(folder, fn)
            if os.path.isfile(p) and fn.lower().endswith(".pdf") and not fn.startswith("Объединённый_"):
                out.append(p)
                if len(out) >= limit:
                    break
    except OSError:
        pass
    return out


def merge_pdfs(pdf_files, folder):
    """Объединяет PDF-файлы в один новый файл в той же папке."""
    from pypdf import PdfWriter
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(folder, f"Объединённый_{stamp}.pdf")
    writer = PdfWriter()
    added = 0
    for p in pdf_files:
        try:
            writer.append(p)
            added += 1
        except Exception:
            continue
    if added < 2:
        raise ValueError("Не удалось прочитать минимум 2 PDF-файла для объединения.")
    with open(out_path, "wb") as f:
        writer.write(f)
    writer.close()
    return added, out_path


def plan_rename_by_date(files):
    """Строит безопасный план переименования [(src, dst)] в формат YYYY-MM-DD_001.ext."""
    moves = []
    used = set()
    by_day = {}
    for src in files:
        folder = os.path.dirname(src)
        ext = os.path.splitext(src)[1].lower()
        try:
            day = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(src)))
        except OSError:
            day = time.strftime("%Y-%m-%d")
        idx = by_day.get(day, 0) + 1
        while True:
            dst = os.path.join(folder, f"{day}_{idx:03d}{ext}")
            if dst.lower() == src.lower() or (not os.path.exists(dst) and dst.lower() not in used):
                break
            idx += 1
        by_day[day] = idx
        used.add(dst.lower())
        if dst != src:
            moves.append((src, dst))
    return moves


def apply_renames(moves):
    done = []
    for src, dst in moves:
        try:
            os.rename(src, dst)
            done.append((src, dst))
        except OSError:
            continue
    return done
