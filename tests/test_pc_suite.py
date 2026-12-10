"""Тесты нового пакета PC-функций Mico AI 2512:
1. win/windowmgr.py — тайлинг, мониторы, Always on Top, сцены окон, FocusGuard.
2. core/sorter.py, win/cleanup.py, win/hogs.py — разборка Загрузок/Рабочего стола, тяжёлые файлы, автозагрузка.
3. win/audiomixer.py — разбор команд микшера, сопоставление процессов и аудиоустройств.
4. win/smartpower.py — таймеры выключения/сна и по окончанию загрузки.
5. win/fileops.py — конвертация/сжатие фото, безопасная распаковка ZIP (Zip Slip), склейка PDF, переименование по дате.
6. data/pcevents.py + data/clipbuf.py — живые реакции на события ПК и расширенный поиск по буферу обмена.
"""
import io
import os
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import sorter
from data import clipbuf, pcevents
from win import audiomixer, cleanup, fileops, hogs, smartpower, windowmgr


class WindowMgrTests(unittest.TestCase):
    def test_parse_tiling_and_window_ops(self):
        self.assertEqual(windowmgr.parse_command("поставь окно слева"), {"kind": "tile", "side": "left"})
        self.assertEqual(windowmgr.parse_command("сдвинь окно вправо"), {"kind": "tile", "side": "right"})
        self.assertEqual(windowmgr.parse_command("размести окно по центру"), {"kind": "tile", "side": "center"})
        self.assertEqual(windowmgr.parse_command("поставь окно рядом с браузером"), {"kind": "beside", "target": "браузером"})
        self.assertEqual(windowmgr.parse_command("перекинь окно на второй монитор"), {"kind": "next_monitor"})
        self.assertEqual(windowmgr.parse_command("держи окно поверх всех"), {"kind": "topmost", "on": True})
        self.assertEqual(windowmgr.parse_command("открепи окно"), {"kind": "topmost", "on": False})
        self.assertEqual(windowmgr.parse_command("закрой всё кроме браузера"), {"kind": "close_except", "keep": "браузера"})

    def test_parse_scenes_and_no_system_clash(self):
        self.assertEqual(windowmgr.parse_command("сохрани сцену работа"), {"kind": "scene_save", "name": "работа"})
        self.assertEqual(windowmgr.parse_command("режим учёбы"), {"kind": "scene_open", "name": "учебы", "explicit": False})
        self.assertEqual(windowmgr.parse_command("открой сцену дизайн"), {"kind": "scene_open", "name": "дизайн", "explicit": True})
        self.assertEqual(windowmgr.parse_command("какие есть сцены"), {"kind": "scene_list"})
        self.assertEqual(windowmgr.parse_command("удали сцену работа"), {"kind": "scene_del", "name": "работа"})
        # Системные режимы не должны перехватываться как сцены окон
        for sys_phrase in ("включи режим сна", "включи режим не беспокоить", "включи режим полёта",
                           "включи режим высокой производительности", "включи режим тишины"):
            self.assertIsNone(windowmgr.parse_command(sys_phrase), sys_phrase)

    def test_geometry_and_matching(self):
        self.assertEqual(windowmgr.calc_tile_rect((0, 0, 1920, 1040), "left"), (0, 0, 960, 1040))
        self.assertEqual(windowmgr.calc_tile_rect((0, 0, 1920, 1040), "right"), (960, 0, 960, 1040))
        self.assertEqual(windowmgr.calc_tile_rect((0, 0, 1920, 1040), "top"), (0, 0, 1920, 520))
        self.assertEqual(windowmgr.calc_tile_rect((0, 0, 1920, 1040), "bottom"), (0, 520, 1920, 520))
        x, y, w, h = windowmgr.map_rect_to_monitor((100, 100, 900, 700), (0, 0, 1920, 1080), (1920, 0, 3840, 1080))
        self.assertGreaterEqual(x, 1920)
        self.assertEqual((w, h), (800, 600))
        self.assertTrue(windowmgr.matches_app_query("браузера", "msedge.exe", "Google - Edge"))
        self.assertTrue(windowmgr.matches_app_query("телеграм", "telegram.exe", "Telegram"))
        self.assertIsNotNone(windowmgr.resolve_preset("учебы")[1])

    def test_focus_guard_lifecycle(self):
        self.assertEqual(windowmgr.parse_command("фокус на 30 минут"), {"kind": "focus_on", "minutes": 30})
        self.assertEqual(windowmgr.parse_command("режим фокуса на 1 час"), {"kind": "focus_on", "minutes": 60})
        self.assertEqual(windowmgr.parse_command("выключи фокус"), {"kind": "focus_off"})
        self.assertEqual(windowmgr.parse_command("статус фокуса"), {"kind": "focus_status"})

        fg = windowmgr.FocusGuard()
        fg.start(10, now=1000.0)
        self.assertTrue(fg.active)
        self.assertIsNone(fg.tick("code.exe", "main.py - VS Code", now=1010.0))
        # Первое попадание на YouTube фиксирует время, через >= 8 с выдаёт мягкое напоминание
        self.assertIsNone(fg.tick("chrome.exe", "Funny cats - YouTube", now=1020.0))
        ev = fg.tick("chrome.exe", "Funny cats - YouTube", now=1030.0)
        self.assertIsNotNone(ev)
        self.assertEqual(ev[0], "nudge")
        # Повторного спама раньше 60 с нет
        self.assertIsNone(fg.tick("chrome.exe", "Funny cats - YouTube", now=1050.0))
        # По окончании времени фокус завершается
        done = fg.tick("code.exe", "main.py", now=1605.0)
        self.assertEqual(done[0], "done")
        self.assertFalse(fg.active)


class DiskAndSystemTests(unittest.TestCase):
    def test_sorter_downloads_desktop_and_summary(self):
        self.assertEqual(sorter.command("разбери загрузки"), "sort")
        self.assertEqual(sorter.command("разбери рабочий стол"), "sort_desktop")
        self.assertEqual(sorter.command("отмени разборку"), "undo")
        self.assertEqual(sorter.command("верни файлы обратно"), "undo")
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("pic.png", "doc.pdf", "arch.zip"):
                with open(os.path.join(tmp, name), "wb") as f:
                    f.write(b"123")
            moves = sorter.plan(tmp)
            self.assertEqual(len(moves), 3)
            s = sorter.summary(moves)
            self.assertIn("Изображения: 1", s)
            self.assertIn("Документы: 1", s)
            done, skipped = sorter.apply(moves)
            self.assertEqual((len(done), skipped), (3, 0))
            self.assertEqual(sorter.undo(done), 3)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "pic.png")))

    def test_cleanup_largest_files_and_hogs_startup(self):
        self.assertEqual(cleanup.command("что занимает место на диске c?"), "size")
        self.assertEqual(cleanup.command("покажи самые тяжёлые файлы"), "size")
        with tempfile.TemporaryDirectory() as tmp:
            big = os.path.join(tmp, "huge.bin")
            small = os.path.join(tmp, "tiny.txt")
            with open(big, "wb") as f:
                f.write(b"x" * 2048)
            with open(small, "wb") as f:
                f.write(b"y" * 10)
            top = cleanup.largest_files([tmp], limit=3, min_bytes=512)
            self.assertEqual(len(top), 1)
            self.assertEqual(top[0][0], big)
            txt = cleanup.size_text({"Downloads": 2048}, big_files=top)
            self.assertIn("huge.bin", txt)

        self.assertTrue(hogs.is_startup_query("что в автозагрузке?"))
        self.assertTrue(hogs.is_startup_query("покажи автозагрузку"))
        self.assertIn("Telegram", hogs.format_startup([{"name": "Telegram", "cmd": "tg.exe", "scope": "Пользователь"}]))


class AudioMixerTests(unittest.TestCase):
    def test_parse_and_matching(self):
        self.assertEqual(audiomixer.parse_command("сделай Discord потише"), {"kind": "vol_delta", "app": "Discord", "delta": -0.20})
        self.assertEqual(audiomixer.parse_command("сделай Telegram громче"), {"kind": "vol_delta", "app": "Telegram", "delta": 0.20})
        self.assertEqual(audiomixer.parse_command("громкость Spotify на 30%"), {"kind": "vol_set", "app": "Spotify", "level": 0.30})
        self.assertEqual(audiomixer.parse_command("выключи звук в браузере"), {"kind": "mute", "app": "браузере", "mute": True})
        self.assertEqual(audiomixer.parse_command("включи звук в браузере"), {"kind": "mute", "app": "браузере", "mute": False})
        self.assertEqual(audiomixer.parse_command("переключи звук на наушники"), {"kind": "switch_device", "device": "наушники"})
        self.assertEqual(audiomixer.parse_command("какие устройства звука есть?"), {"kind": "devices"})
        # Общие команды громкости ПК не перехватываем
        self.assertIsNone(audiomixer.parse_command("сделай звук потише"))
        self.assertIsNone(audiomixer.parse_command("громкость 50"))
        self.assertTrue(audiomixer.match_session_name("браузере", "msedge.exe"))
        self.assertTrue(audiomixer.match_session_name("Discord", "Discord.exe"))
        self.assertTrue(audiomixer.match_device_name("наушники", "Headphones (AirPods Pro)"))
        self.assertTrue(audiomixer.match_device_name("колонки", "Speakers (Realtek Audio)"))


class SmartPowerTests(unittest.TestCase):
    def test_parse_and_manager_cancel(self):
        self.assertEqual(smartpower.parse_command("выключи ПК через 40 минут"),
                         {"kind": "timed", "action": "shutdown", "secs": 2400})
        self.assertEqual(smartpower.parse_command("усыпи через час"),
                         {"kind": "timed", "action": "sleep", "secs": 3600})
        self.assertEqual(smartpower.parse_command("усыпи компьютер, когда закончится загрузка"),
                         {"kind": "on_download_done", "action": "sleep"})
        self.assertEqual(smartpower.parse_command("отмени выключение"), {"kind": "cancel"})
        self.assertEqual(smartpower.parse_command("статус сна"), {"kind": "status"})

        mgr = smartpower.SmartPowerManager()
        self.assertFalse(mgr.active())
        msg = mgr.schedule_timed("sleep", 3600, lambda _t: None)
        self.assertIn("усыпить ПК", msg)
        self.assertTrue(mgr.active())
        self.assertIn("усыпить ПК", mgr.status_text())
        self.assertTrue(mgr.cancel())
        self.assertFalse(mgr.active())


class FileOpsTests(unittest.TestCase):
    def test_parse_commands(self):
        self.assertEqual(fileops.parse_command("переведи PNG в JPG")["kind"], "convert_images")
        self.assertEqual(fileops.parse_command("сожми все фото в загрузках")["kind"], "compress_images")
        self.assertEqual(fileops.parse_command("распакуй последний архив")["kind"], "unzip_latest")
        self.assertEqual(fileops.parse_command("объедини все PDF в документах")["kind"], "merge_pdfs")
        self.assertEqual(fileops.parse_command("переименуй фото по дате")["kind"], "rename_by_date")

    def test_real_images_zip_pdf_and_rename(self):
        from PIL import Image
        from pypdf import PdfWriter

        with tempfile.TemporaryDirectory() as tmp:
            # 1. PNG -> JPG + сжатие
            p1 = os.path.join(tmp, "shot.png")
            Image.new("RGBA", (800, 600), (255, 180, 120, 200)).save(p1, format="PNG")
            done, failed, out_dir = fileops.convert_images([p1], ".jpg", tmp)
            self.assertEqual((done, failed), (1, 0))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "shot.jpg")))

            c_done, _saved, c_dir = fileops.compress_images([p1], tmp, max_side=400, quality=75)
            self.assertEqual(c_done, 1)
            self.assertTrue(os.path.isfile(os.path.join(c_dir, "shot.jpg")))

            # 2. Безопасный ZIP + защита от Zip Slip
            good_zip = os.path.join(tmp, "bundle.zip")
            with zipfile.ZipFile(good_zip, "w") as zf:
                zf.writestr("hello.txt", "ok")
            self.assertEqual(fileops.find_latest_zip(tmp), good_zip)
            cnt, u_dir = fileops.safe_unzip(good_zip)
            self.assertEqual(cnt, 1)
            self.assertTrue(os.path.isfile(os.path.join(u_dir, "hello.txt")))

            evil_zip = os.path.join(tmp, "evil.zip")
            with zipfile.ZipFile(evil_zip, "w") as zf:
                zf.writestr("../escape.txt", "boom")
            with self.assertRaises(ValueError):
                fileops.safe_unzip(evil_zip)

            # 3. Объединение 2 PDF через pypdf
            pdf1, pdf2 = os.path.join(tmp, "a.pdf"), os.path.join(tmp, "b.pdf")
            for p in (pdf1, pdf2):
                w = PdfWriter()
                w.add_blank_page(width=200, height=200)
                with open(p, "wb") as f:
                    w.write(f)
            added, merged = fileops.merge_pdfs([pdf1, pdf2], tmp)
            self.assertEqual(added, 2)
            self.assertTrue(os.path.isfile(merged))

            # 4. Переименование фото по дате
            moves = fileops.plan_rename_by_date([p1])
            self.assertEqual(len(moves), 1)
            renamed = fileops.apply_renames(moves)
            self.assertEqual(len(renamed), 1)
            self.assertTrue(os.path.isfile(renamed[0][1]))


class PCEventsAndClipTests(unittest.TestCase):
    def test_pc_events_watcher(self):
        w = pcevents.PCEventWatcher()
        # Батарея <= 15% без зарядки → предупреждение один раз
        ev1 = w.check(battery=(14, False), disk_free_gb=50.0, now=100.0)
        self.assertEqual(len(ev1), 1)
        self.assertIn("14%", ev1[0][0])
        self.assertEqual(w.check(battery=(13, False), disk_free_gb=50.0, now=115.0), [])
        # Подключили зарядку → сброс флага
        self.assertEqual(w.check(battery=(16, True), disk_free_gb=50.0, now=130.0), [])
        # Мало места на диске C
        ev_disk = w.check(battery=(80, True), disk_free_gb=3.2, now=145.0)
        self.assertEqual(len(ev_disk), 1)
        self.assertIn("3.2", ev_disk[0][0])
        # Крупная загрузка завершилась (2 тика >= 2 МБ/с, затем 2 тика < 150 КБ/с)
        w.check(net_bytes_recv=0, now=200.0)
        w.check(net_bytes_recv=40 * 1024 * 1024, now=210.0)
        w.check(net_bytes_recv=80 * 1024 * 1024, now=220.0)
        w.check(net_bytes_recv=80 * 1024 * 1024 + 1000, now=230.0)
        ev_dl = w.check(net_bytes_recv=80 * 1024 * 1024 + 2000, now=240.0)
        self.assertTrue(any("загрузка завершилась" in t.lower() for t, _ in ev_dl))
        # Режим тишины подавляет системные оповещения
        w2 = pcevents.PCEventWatcher()
        self.assertEqual(w2.check(battery=(10, False), disk_free_gb=1.0, quiet=True, now=100.0), [])

    def test_clipbuf_extended_phrases(self):
        self.assertEqual(clipbuf.command("история буфера обмена"), ("search", ""))
        self.assertEqual(clipbuf.command("найди в буфере договор"), ("search", "договор"))
        self.assertEqual(clipbuf.command("верни ссылку, которую я копировал"), ("search", "http"))
        self.assertEqual(clipbuf.command("что я копировал полчаса назад"), ("search", ""))
        self.assertEqual(clipbuf.command("очисти историю копирования"), ("forget", None))
        # «очисти историю буфера обмена» зарезервировано под системную очистку буфера Windows
        self.assertIsNone(clipbuf.command("очисти историю буфера обмена"))


class RegressionsAndPerfTests(unittest.TestCase):
    def test_hogs_word_order_and_single_pass_cleanup(self):
        self.assertTrue(hogs.command("почему тормозит ПК?"))
        self.assertTrue(hogs.command("почему тормозит компьютер?"))
        self.assertTrue(hogs.command("почему компьютер тормозит?"))
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "a.bin"), "wb") as f:
                f.write(b"1" * 4096)
            folders, big = cleanup.scan_folders([("Тест", tmp)], limit=3, min_bytes=1024)
            self.assertEqual(folders["Тест"], 4096)
            self.assertEqual(len(big), 1)

    def test_audiomixer_extended_phrases_and_cycle(self):
        self.assertEqual(audiomixer.parse_command("без звука в браузере"), {"kind": "mute", "app": "браузере", "mute": True})
        self.assertEqual(audiomixer.parse_command("браузер потише"), {"kind": "vol_delta", "app": "браузер", "delta": -0.20})
        self.assertEqual(audiomixer.parse_command("переключи звук"), {"kind": "switch_device", "device": "__next__"})
        self.assertEqual(audiomixer.parse_command("переключи звук на 2"), {"kind": "switch_device", "device": "2"})
        self.assertTrue(audiomixer.match_device_name("наушники", "Динамики (7.1 Surround Sound)"))

    def test_typo_does_not_corrupt_pc_commands(self):
        from core import typo
        corr = typo.Corrector()
        for phrase in ("разбери загрузки", "разбери рабочий стол", "переведи PNG в JPG",
                       "найди в истории буфера договор", "фокус на 5 минут", "отмени выключение"):
            fixed, changes = corr.correct(phrase)
            self.assertEqual(fixed, phrase, f"typo corrupted {phrase!r} -> {fixed!r} ({changes})")

    def test_shared_llm_session_across_threads(self):
        import threading
        from llm import gigachat
        ids = []
        def worker():
            ids.append(id(gigachat._session()))
        t1, t2 = threading.Thread(target=worker), threading.Thread(target=worker)
        t1.start(); t2.start(); t1.join(); t2.join()
        self.assertEqual(len(ids), 2)
        self.assertEqual(ids[0], ids[1])

    def test_known_folder_and_set_dnd_exist(self):
        from win import system as W
        self.assertTrue(callable(W.known_folder))
        self.assertTrue(callable(W.set_dnd))
        self.assertTrue(bool(W.known_folder("Downloads")))


if __name__ == "__main__":
    unittest.main()
