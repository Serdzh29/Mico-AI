"""Регрессия: версия без M, кружки палитры, экономичный сон."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from setup import version   # noqa: E402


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
        src = read("assist/chat.py")
        self.assertNotIn("round_mask(b,", src, "assist/chat.py")
        self.assertIn("setFixedSize(", src, "assist/chat.py")


class SleepFpsTest(unittest.TestCase):
    def test_sleep_default_is_economical(self):
        main = read("mico.py")
        self.assertIn('"anim_sleep_fps": 20,', main)


if __name__ == "__main__":
    unittest.main()
