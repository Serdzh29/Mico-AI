"""Полные тесты релиза Mico AI 2612:
1. «Живая линза» (Mico Lens): разбор команд, метаданные, промпты, двуязычный локальный OCR и Qt-интерфейс.
2. «Машина времени рабочего дня»: парсер периодов, приватность, шифрованные снимки, поиск, безопасный запуск и диалог.
3. Обновление до 2612: сайт и version.json отдают 2612, старая 2512 получает требование обновиться.
4. Исправления PC-функций: дробные таймеры, очистка ПК, сортировка папки Загрузки, статическая иконка."""
import io
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def test_lens_command_parsing_and_prompts():
    from PIL import Image
    from core import lens

    assert lens.parse_command("живая линза") == {"cmd": "open_lens", "mode": "explain"}
    assert lens.parse_command("открой живую линзу") == {"cmd": "open_lens", "mode": "explain"}
    assert lens.parse_command("Mico Lens") == {"cmd": "open_lens", "mode": "explain"}
    assert lens.parse_command("переведи через живую линзу") == {"cmd": "open_lens", "mode": "translate"}
    assert lens.parse_command("распознай текст с экрана") == {"cmd": "open_lens", "mode": "ocr"}
    assert lens.parse_command("реши через линзу") == {"cmd": "open_lens", "mode": "solve"}
    assert lens.parse_command("расскажи про линзы для очков в оптике") is None

    dark_img = Image.new("RGB", (320, 120), (20, 22, 28))
    light_img = Image.new("RGB", (320, 120), (242, 244, 248))
    assert lens.describe_image_meta(dark_img)["theme"] == "тёмная"
    assert lens.describe_image_meta(light_img)["theme"] == "светлая"
    assert lens.detect_script("Привет мир") == "ru"
    assert lens.detect_script("TypeError cannot unpack") == "en"
    assert lens.detect_script("12345") == "none"

    p_tr_en = lens.build_prompt("translate", "Connection refused", app_name="Code.exe")
    assert "на естественный русский язык" in p_tr_en and "Connection refused" in p_tr_en
    p_tr_ru = lens.build_prompt("translate", "Ошибка подключения к серверу")
    assert "на английский язык" in p_tr_ru
    p_custom = lens.build_prompt("explain", "CPU 95%", question="почему так много?")
    assert "почему так много?" in p_custom and "CPU 95%" in p_custom


def test_bilingual_ocr_line_merging():
    from win import ocr

    # Чистый тест объединения строк ru + en без зависимости от ОС
    ru_pass = ["TypeError: cannot ипрасК non-iterable NoneType", "Ошибка подключения к серверу Mico AI 2612"]
    en_pass = ["TypeError: cannot unpack non-iterable NoneType", "OUJV16Ka nOAKJ1}-oqeHVlR K cepBepy Mico Al 2612"]
    merged = ocr._merge_lines(ru_pass, en_pass)
    lines = merged.splitlines()
    assert len(lines) == 2
    assert lines[0] == "TypeError: cannot unpack non-iterable NoneType"
    assert lines[1] == "Ошибка подключения к серверу Mico AI 2612"


def test_timemachine_parsing_privacy_and_storage():
    import data.storage as st_mod
    from data import timemachine as tm

    assert tm.parse_command("машина времени") == {"kind": "open_ui"}
    assert tm.parse_command("открой машину времени рабочего дня") == {"kind": "open_ui"}
    assert tm.parse_command("сохрани снимок рабочего дня") == {"kind": "snapshot_now"}
    assert tm.parse_command("очисти машину времени") == {"kind": "clear"}
    assert tm.parse_command("что я сегодня открывал?")["kind"] == "summary"
    assert tm.parse_command("что я вчера открывал по учёбе?")["kind"] == "search"
    assert tm.parse_command("верни окна, которые были до обеда")["kind"] == "restore"
    assert tm.parse_command("верни файлы обратно") is None  # остаётся у core/sorter.py

    # Периоды дня
    base = datetime(2026, 12, 11, 16, 0, 0).timestamp()
    t0, t1, _target, lbl = tm.parse_period("до обеда", now=base)
    assert "до обеда" in lbl and t0 < t1 < base
    t0y, t1y, _, lbly = tm.parse_period("вчера вечером", now=base)
    assert "вчера вечером" in lbly and t1y <= datetime(2026, 12, 11, 0, 0, 0).timestamp()
    t0h, t1h, _, lblh = tm.parse_period("2 часа назад", now=base)
    assert "2 ч назад" in lblh and abs((t0h + t1h) / 2 - (base - 7200)) < 1800

    # Приватность и безопасность перезапуска
    assert tm.is_private("keepass.exe", "My Vault") is True
    assert tm.is_private("chrome.exe", "Тинькофф — личный кабинет") is True
    assert tm.is_private("msedge.exe", "InPrivate window") is True
    assert tm.is_private("mico.exe", "Mico AI") is True
    assert tm.is_private("code.exe", "mico.py - Mico AI") is False
    assert tm.is_safe_to_launch(r"C:\Windows\System32\cmd.exe") is False
    assert tm.is_safe_to_launch(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe") is False
    assert tm.is_safe_to_launch(r"C:\no\such\file.exe") is False

    # Шифрованное хранение снимков, поиск и очистка
    old_dir = st_mod.APPDIR
    with tempfile.TemporaryDirectory() as td:
        st_mod.APPDIR = td
        store = st_mod.Store()
        try:
            store.add(base - 5400, base - 3600, "Code.exe", "mico.py - Mico AI")
            store.add(base - 3500, base - 1800, "chrome.exe", "Лекция по Python и нейросетям")
            store.add_workday_snapshot(base - 4000, [
                {"proc": "code.exe", "app": "VS Code", "title": "mico.py - Mico AI", "exe": "", "folder": ""},
                {"proc": "explorer.exe", "app": "Проводник", "title": "Mico AI", "exe": "", "folder": ROOT},
            ])
            snaps = store.workday_snapshots_between(base - 7200, base)
            assert len(snaps) == 1 and len(snaps[0]["windows"]) == 2
            summ = tm.summarize_period(store, base - 7200, base, "сегодня")
            assert "VS Code" in summ and "Google Chrome" in summ
            hits = tm.search_timeline(store, "что я открывал по учёбе?", now=base)
            assert any("Python" in h["title"] for h in hits)
            sn = tm.find_snapshot(store, base - 7200, base, target_ts=base - 3900)
            assert sn is not None and "VS Code" in tm.describe_snapshot(sn, now=base)
            store.clear_workday_snapshots()
            assert store.workday_snapshots_between(0, base + 10) == []
        finally:
            store.db.close()
            st_mod.APPDIR = old_dir


def test_version_2612_and_update_gate_for_2512():
    from setup import sitecheck, version

    assert version.USER_VERSION == "2612"
    assert version.UPDATE_BUILD == 2612
    assert version.APP_VERSION == "M26.12.11"
    # Старая 2512 должна получить требование обновиться при ответе сайта 2612
    gate = sitecheck.check(local=2512, fetch=lambda: 2612)
    assert gate is not None and gate["latest"] == 2612 and gate["local"] == 2512
    # Новая 2612 пускает в работу без блокировки
    assert sitecheck.check(local=2612, fetch=lambda: 2612) is None

    site_dir = Path(ROOT).parent / "Mico Site"
    if site_dir.is_dir():
        vj = (site_dir / "version.json").read_text(encoding="utf-8")
        idx = (site_dir / "index.html").read_text(encoding="utf-8")
        assert sitecheck.parse_build(vj) == 2612
        assert sitecheck.parse_build(idx) == 2612


def test_pc_suite_fixes_and_static_appicon():
    from core import sorter
    from win import cleanup, smartpower

    assert smartpower.parse_command("усыпи компьютер через 1.5 часа") == {"kind": "timed", "action": "sleep", "secs": 5400}
    assert smartpower.parse_command("выключи пк через полтора часа") == {"kind": "timed", "action": "shutdown", "secs": 5400}
    assert smartpower.parse_command("статус таймера выключения") == {"kind": "status"}
    assert cleanup.command("очисти временные файлы пк") == "clean"
    assert cleanup.command("очисти временные файлы на пк") == "clean"
    assert sorter.command("разбери папку загрузки") == "sort"

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    from ui import appicon
    _app = QApplication.instance() or QApplication([])
    ic1 = appicon.blob_icon("#FFCFA3")
    ic2 = appicon.blob_icon("#9FD3FF")
    assert not ic1.isNull() and ic1 is ic2
    pm1 = appicon.blob_pixmap(48, "#FFCFA3")
    pm2 = appicon.blob_pixmap(48, "#9FD3FF")
    assert pm1 is not None and pm1.toImage() == pm2.toImage()


def test_mico_routines_engine_and_ui():
    from core import routines as R

    cfg = {}
    items = R.load_list(cfg)
    assert len(items) == len(R.DEFAULT_ROUTINES)
    assert R.parse_command("Mico Routines", items) == {"kind": "list"}
    assert R.parse_command("мои рутины", items) == {"kind": "list"}
    hit = R.parse_command("вечер", items)
    assert hit and hit["kind"] == "run" and hit["routine"]["id"] == "evening"
    hit2 = R.parse_command("запусти рутину кино", items)
    assert hit2 and hit2["kind"] == "run" and hit2["routine"]["id"] == "cinema"
    assert R.parse_command("какая сегодня погода вечером?", items) is None
    assert R.is_safe_step("включи тёмную тему") is True
    assert R.is_safe_step("powershell rm -rf") is False

    rep = R.execute_routine(
        {"id": "t1", "name": "Тест", "trigger": "тест", "steps": ["яркость 40", "powershell bad"]},
        lambda s: (True, f"OK: {s}"),
    )
    assert rep["total"] == 2 and rep["done"] == 1
    assert rep["results"][0]["ok"] is True and rep["results"][1]["ok"] is False

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    from ui.routines_ui import RoutinesSettingsPane
    from ui.chatcards import MicoRoutineChatCard
    app = QApplication.instance() or QApplication([])
    pane = RoutinesSettingsPane({"color": "#FFCFA3", "theme": "dark"})
    pane.show()
    app.processEvents()
    pane._add_step("громкость 25")
    saved = pane.routines_data()
    assert any("громкость 25" in r["steps"] for r in saved)
    pane.close()

    c1 = MicoRoutineChatCard({"mode": "list", "routines": items}, accent="#FFCFA3", dark=True)
    c2 = MicoRoutineChatCard({"mode": "report", "report": rep}, accent="#FFCFA3", dark=True)
    c1.show()
    c2.show()
    app.processEvents()
    c1.close()
    c2.close()


def test_lens_and_timemachine_qt_widgets():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PIL import Image
    from PyQt6.QtCore import QRect
    from PyQt6.QtWidgets import QApplication
    import data.storage as st_mod
    from ui.lens_ui import LensOverlay, LensResultCard
    from ui.timemachine_ui import TimeMachineDialog

    app = QApplication.instance() or QApplication([])
    cfg = {"color": "#FFCFA3", "theme": "dark"}
    img = Image.new("RGB", (240, 120), (24, 26, 32))

    ov = LensOverlay(img, QRect(0, 0, 240, 120), accent="#FFCFA3")
    ov.show()
    app.processEvents()
    ov.close()

    card = LensResultCard(img, QRect(50, 50, 180, 90), cfg, lambda p, cb: "OK", ("Code.exe", "test.py"), "ocr")
    card.show()
    app.processEvents()
    card.close()

    old_dir = st_mod.APPDIR
    with tempfile.TemporaryDirectory() as td:
        st_mod.APPDIR = td
        store = st_mod.Store()
        try:
            from ui.chatcards import MicoLensChatCard, TimeMachineChatCard
            lens_card = MicoLensChatCard(
                {"pil_crop": img, "mode": "ocr", "window_info": ("Code.exe", "test.py")},
                accent="#FFCFA3", dark=True,
                ask_fn=lambda p, cb: "OK",
            )
            lens_card.show()
            app.processEvents()
            lens_card.close()

            tm_card = TimeMachineChatCard(
                {"store": store, "cfg": cfg, "period_key": "today"},
                accent="#FFCFA3", dark=True,
            )
            tm_card.show()
            app.processEvents()
            tm_card.close()

            dlg = TimeMachineDialog(store, cfg)
            dlg.show()
            app.processEvents()
            dlg.close()
        finally:
            store.db.close()
            st_mod.APPDIR = old_dir


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("OK", name)
    print("ALL 2612 TESTS PASSED")
