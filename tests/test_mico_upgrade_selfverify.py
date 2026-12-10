"""Самопроверка различает независимое подтверждение и простой ответ инструмента."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import selfverify as V


class System:
    def __init__(self, volume=42, brightness=60):
        self.volume, self.brightness = volume, brightness
    def get_volume(self): return self.volume
    def get_brightness(self): return self.brightness


def test_volume_readback():
    assert V.verify("set_volume", {"percent": 42}, "Громкость установлена", System())["status"] == "verified"
    assert V.verify("set_volume", {"percent": 20}, "Громкость установлена", System())["status"] == "failed"


def test_brightness_readback():
    assert V.verify("set_brightness", {"percent": 60}, "Яркость установлена", System())["status"] == "verified"


def test_tool_reply_is_not_mislabelled_as_verified():
    verdict = V.verify("web_click", {"selector": "button"}, "Клик выполнен", System())
    assert verdict["status"] == "reported"


def test_errors_are_failed():
    assert V.verify("open_app", {}, "Не удалось открыть приложение") ["status"] == "failed"
    assert V.verify("win_App", {"mode": "launch", "name": "Notepad"}, "Application not found")["status"] == "failed"
    assert V.verify("win_App", {"mode": "launch", "name": "Notepad"}, "Invalid mode: launch")["status"] == "failed"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok ", name)
    print("OK mico_upgrade_selfverify")
