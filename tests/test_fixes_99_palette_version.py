"""Регрессия: полоска загрузки доходит до конца вместе с проектором, версия без M, кружки палитры, паузы речи."""
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from setup import version   # noqa: E402
from voice import text as voice_text   # noqa: E402


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class VersionTest(unittest.TestCase):
    def test_version_is_shown_without_m(self):
        self.assertEqual(version.display_version("stable"), version.USER_VERSION)
        self.assertNotIn("M", version.display_version("stable"))
        self.assertTrue(version.APP_VERSION.startswith("M26."))   # внутри сравнение версий идёт по номеру с M


class PaletteTest(unittest.TestCase):
    def test_swatches_are_round_by_style_not_by_mask(self):
        for name in ("assist/chat.py", "voice/dock.py"):
            src = read(name)
            self.assertNotIn("round_mask(b,", src, name)
            self.assertIn("setFixedSize(", src, name)


class SpeechPauseTest(unittest.TestCase):
    def test_comma_gets_short_breath_pause(self):
        self.assertEqual(voice_text.pause_after("Да,"), 0.2)
        self.assertGreater(voice_text.pause_after("Да,"), voice_text.pause_after("Да"))
        self.assertLess(voice_text.pause_after("Да,"), voice_text.pause_after("Да."))


class SleepFpsTest(unittest.TestCase):
    def test_sleep_default_is_economical(self):
        main = read("mico.py")
        self.assertIn('"anim_sleep_fps": 20,', main)


if __name__ == "__main__":
    unittest.main()
