"""Первый этап: общий каталог действий, поле сообщения в мессенджере. Без Windows и сети."""
import os as _os, sys as _sys, types as _types
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_sys.path.insert(0, ROOT)
from win import agent
from win import messenger
from win import osagent


def test_message_field_by_name():
    assert messenger.find_message_field(["Поиск", "Введите сообщение"]) == "Введите сообщение"
    assert messenger.find_message_field(["Поиск", "Search messages"]) is None
    assert messenger.find_message_field([]) is None


class Driver:
    def __init__(self, buttons, fields):
        self.buttons, self.fields, self.calls = buttons, fields, []

    def snapshot(self):
        return {"title": "Telegram", "buttons": self.buttons, "fields": self.fields, "password": False}

    def do(self, name, args):
        self.calls.append((name, args))
        return True, ""


def test_send_uses_named_message_field():
    drv = Driver(["Алексей"], ["Поиск", "Введите сообщение"])
    text = agent.Runner("открой телеграм и напиши алексею привет", lambda p: "", drv,
                        lambda q: True, lambda t: None).run()
    assert text.startswith("Отправил")
    assert (agent.FILL, {"field": "Введите сообщение", "text": "привет"}) in drv.calls
    assert not any(c[0] == agent.TYPE and c[1].get("text") == "привет" for c in drv.calls)   # текст не в фокус


def test_send_falls_back_to_typing_without_field():
    drv = Driver(["Алексей"], ["Поиск"])
    agent.Runner("открой телеграм и напиши алексею привет", lambda p: "", drv,
                 lambda q: True, lambda t: None).run()
    assert (agent.TYPE, {"text": "привет"}) in drv.calls


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("test_stage1: все проверки прошли")
