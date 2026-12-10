"""Регрессионные проверки сборки и исправлений чата/настроек."""
import os
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

def source(path):
    return (ROOT / path).read_text(encoding="utf-8")

class Mico1131Tests(unittest.TestCase):
    def test_pc_doctor_routes_structured_reply(self):
        brain = source("core/brain.py")
        reply = source("win/actions.py")
        card = source("ui/chatcards.py")
        aichat = source("assist/chat.py")
        self.assertIn('card={"type": "pcdoctor", "report": report}', brain)
        self.assertIn("card: dict = None", reply)
        self.assertIn("class PCDoctorChatCard", card)
        self.assertIn("def add_chat_card(self, spec):", aichat)

    def test_pc_doctor_card_is_inserted_in_chat_queue(self):
        main = source("mico.py")
        self.assertIn('self.queue.append(("card", r.card))', main)
        self.assertIn('elif kind == "card":', main)
        self.assertIn('if spec.get("type") != "pcdoctor":', main)

    def test_release_metadata(self):
        version = source("setup/version.py")
        changelog = source("CHANGELOG.md")
        self.assertIn('USER_VERSION = "2512"', version)
        self.assertIn('APP_VERSION = "M26.12.10"', version)
        self.assertIn("Текущая версия: **2512**", changelog)

    def test_load_bar_uses_mico_accent_for_indeterminate(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QPixmap
        from assist.chat import LoadBar
        app = QApplication.instance() or QApplication([])
        bar = LoadBar()
        bar.resize(200, 6)
        bar.accent = "#34C759"
        bar.set_value(None, reset=True)
        bar.show()
        bar._t = 0.7
        app.processEvents()
        pix = QPixmap(bar.size())
        bar.render(pix)
        img = pix.toImage()
        greens = sum(1 for x in range(img.width()) if img.pixelColor(x, 3).green() > img.pixelColor(x, 3).red() + 40)
        self.assertGreater(greens, 20)
        bar.hide()

    def test_bare_cancel_respects_pending_confirmation(self):
        import time
        from win import commands
        called = []
        commands._ask("Точно удалить?", lambda: None, on_no=lambda: called.append("no"), ttl=30)
        self.assertIsNotNone(commands._PENDING["fn"])
        ql = "отмени"
        has_pending = bool(commands._PENDING.get("fn")) and time.time() < commands._PENDING.get("until", 0)
        self.assertTrue(has_pending and bool(commands.NO.fullmatch(ql)))
        r = commands.handle(ql, lambda _t: None, lambda: None)
        self.assertIsNotNone(r)
        self.assertEqual(called, ["no"])


if __name__ == "__main__":
    unittest.main()
