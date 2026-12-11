"""Локальное распознавание текста с экрана (Windows OCR): работает на Windows 10/11 без интернета.

Использует встроенный WinRT OcrEngine через winsdk (или PowerShell-фолбэк, если winsdk недоступен).
Для смешанных русско-английских областей (код, ошибки, интерфейс) прогоняет оба языка (ru + en-US)
на одном декодированном кадре и построчно выбирает наиболее чистую строку, сохраняя переносы строк."""
import asyncio
import io
import os
import re
import subprocess
import tempfile

_CYR = re.compile(r"[А-Яа-яЁё]")
_LAT = re.compile(r"[A-Za-z]")
_MIXED_WORD = re.compile(r"[А-Яа-яЁё]+[A-Za-z]+|[A-Za-z]+[А-Яа-яЁё]+")
_CLEAN_WORD = re.compile(r"\b(?:[А-ЯЁ]?[а-яё]{2,}|[A-Z]?[a-z]{2,}|[A-Z]{2,}|[А-ЯЁ]{2,}|\d+)\b")
_GIBBERISH_WORD = re.compile(r"[A-Za-z]+\d+[A-Za-z]+|[A-Za-z][a-z]*[A-Z][a-z]*[A-Z]|[}\]{|\\~`^]")


def shot_to_png(shot):
    """Снимок mss -> PNG в памяти (на диск не пишем)."""
    from PIL import Image
    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _prepare_png(png, invert=False):
    """Увеличивает мелкие фрагменты (2x LANCZOS) и добавляет отступ по краям: WinRT OCR резко точнее читает мелкий UI."""
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(png)).convert("RGB")
        w, h = img.size
        if w < 1 or h < 1:
            return png, False
        # Определяем тёмный фон (для возможного запасного инвертированного прохода)
        thumb = img.resize((24, 24)).convert("L")
        avg_luma = sum(thumb.getdata()) / 576.0
        is_dark = avg_luma < 115.0
        if invert:
            img = ImageOps.invert(img)
        if w < 640 or h < 220:
            scale = min(2.0, 2200.0 / max(w, h))
            if scale > 1.05:
                img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
        pad = 14
        bg = (245, 245, 245) if (invert or not is_dark) else (24, 26, 32)
        padded = Image.new("RGB", (img.width + pad * 2, img.height + pad * 2), bg)
        padded.paste(img, (pad, pad))
        buf = io.BytesIO()
        padded.save(buf, format="PNG")
        return buf.getvalue(), is_dark
    except Exception:
        return png, False


def _line_quality(line):
    """Оценка естественности строки: награждает чистые русские/английские слова и строго штрафует
    артефакты чужого алфавита («ипрасК», «OUJV16Ka», «nOAKJ1}-oqeHVlR», «cepBepy»)."""
    s = (line or "").strip()
    if not s:
        return -999.0
    words = s.split()
    clean = len(_CLEAN_WORD.findall(s))
    mixed = len(_MIXED_WORD.findall(s))
    gib = len(_GIBBERISH_WORD.findall(s))
    weird_case = 0
    for w in words:
        letters = [c for c in w if c.isalpha()]
        if len(letters) >= 4:
            switches = sum(1 for a, b in zip(letters, letters[1:]) if a.isupper() != b.isupper())
            if switches >= 2:
                weird_case += 1
    return clean * 6.0 - mixed * 20.0 - gib * 14.0 - weird_case * 12.0


def _merge_lines(primary_lines, secondary_lines):
    """Построчно объединяет результаты ru и en OCR: для английского кода берёт чистый en, для русского — чистый ru."""
    if not secondary_lines:
        return "\n".join(primary_lines)
    if not primary_lines:
        return "\n".join(secondary_lines)
    if len(primary_lines) == len(secondary_lines):
        merged = []
        for a, b in zip(primary_lines, secondary_lines):
            qa, qb = _line_quality(a), _line_quality(b)
            merged.append(b if qb > qa + 2.0 else a)
        return "\n".join(merged)
    pa = sum(_line_quality(x) for x in primary_lines)
    pb = sum(_line_quality(x) for x in secondary_lines)
    return "\n".join(secondary_lines if pb > pa + 4.0 else primary_lines)


def _extract_lines(result):
    try:
        lines = [str(ln.text).strip() for ln in result.lines if str(ln.text).strip()]
        if lines:
            return lines
    except Exception:
        pass
    txt = str(getattr(result, "text", "") or "").strip()
    return [txt] if txt else []


async def _recognize(png, lang="auto"):
    from winsdk.windows.graphics.imaging import BitmapDecoder
    from winsdk.windows.media.ocr import OcrEngine
    from winsdk.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream.get_output_stream_at(0))
    writer.write_bytes(png)
    await writer.store_async()
    await writer.flush_async()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()

    primary = OcrEngine.try_create_from_user_profile_languages()
    if primary is None:
        return ""
    primary_tag = ""
    try:
        primary_tag = str(primary.recognizer_language.language_tag or "").lower()
    except Exception:
        pass

    res1 = await primary.recognize_async(bitmap)
    lines1 = _extract_lines(res1)

    if lang != "auto":
        return "\n".join(lines1)

    # Второй проход для парного языка (если основной ru — пробуем en-US, и наоборот)
    alt_engine = None
    try:
        want_prefix = "en" if primary_tag.startswith("ru") else "ru"
        for avail in OcrEngine.available_recognizer_languages:
            tag = str(avail.language_tag or "").lower()
            if tag.startswith(want_prefix):
                alt_engine = OcrEngine.try_create_from_language(avail)
                if alt_engine is not None:
                    break
    except Exception:
        alt_engine = None

    if alt_engine is None:
        return "\n".join(lines1)

    res2 = await alt_engine.recognize_async(bitmap)
    lines2 = _extract_lines(res2)
    return _merge_lines(lines1, lines2)


def _ps_ocr_png(png):
    """Запасной локальный OCR через встроенный Windows.Media.Ocr в PowerShell (если пакет winsdk не установлен)."""
    if os.name != "nt":
        return ""
    fd, tmp = tempfile.mkstemp(prefix="mico_ocr_", suffix=".png")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(png)
        ps = (
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]; "
            "$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]; "
            "$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]; "
            "$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { "
            "$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
            "Function Await($op, $t) { $m = $asTaskGeneric.MakeGenericMethod($t); $task = $m.Invoke($null, @($op)); $task.Wait(-1) | Out-Null; $task.Result }; "
            f"$sf = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{tmp.replace(chr(39), chr(39)*2)}')) ([Windows.Storage.StorageFile]); "
            "$st = Await ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream]); "
            "$dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder]); "
            "$bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]); "
            "$eng = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages(); "
            "if ($eng) { $res = Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult]); "
            "($res.Lines | ForEach-Object { $_.Text }) -join \"`n\" }"
        )
        r = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return (r.stdout or "").strip()
    except Exception:
        return ""
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def ocr_png(png, lang="auto"):
    """Распознаёт текст с PNG-байтов локально (без интернета). При тёмном фоне и пустом результате пробует инверсию."""
    if not png:
        return ""
    prepped, is_dark = _prepare_png(png, invert=False)
    try:
        txt = asyncio.run(_recognize(prepped, lang=lang))
        if len((txt or "").strip()) < 4 and is_dark:
            inv, _ = _prepare_png(png, invert=True)
            txt2 = asyncio.run(_recognize(inv, lang=lang))
            if len((txt2 or "").strip()) > len((txt or "").strip()):
                return txt2.strip()
        return (txt or "").strip()
    except Exception:
        return _ps_ocr_png(prepped)
