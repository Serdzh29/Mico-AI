"""Текст с картинки через Windows OCR: встроен в Windows 10 и 11, работает без интернета.

Нужен пакет winsdk. Любая ошибка возвращает пустую строку: память экрана просто пропускает кадр.
ВНИМАНИЕ: написано без проверки на Windows. Первым делом проверить на ПК владельца."""
import asyncio
import io


def shot_to_png(shot):
    """Снимок mss -> PNG в памяти (на диск не пишем)."""
    from PIL import Image
    image = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


async def _recognize(png):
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
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        return ""
    result = await engine.recognize_async(bitmap)
    return result.text or ""


def ocr_png(png):
    try:
        return asyncio.run(_recognize(png))
    except Exception:
        return ""
