"""Дымовой тест Qt: запускает Mico, чат (со снежной шапкой и стримингом) и настройки без экрана (offscreen).
Запуск: python tests/smoke_qt.py  (нужен PyQt6).
Проверяет, что все основные окна создаются, переходы не падают, и сохраняет скриншоты в smoke_out/."""
import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "smoke_out")
os.makedirs(OUT, exist_ok=True)

from PyQt6.QtWidgets import QApplication  # noqa: E402

failures = []


def step(name, fn):
    try:
        fn()
        print(f"OK   {name}")
    except Exception:
        failures.append(name)
        print(f"FAIL {name}")
        traceback.print_exc()


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    import mico
    from assist import chat as aichat_mod
    from ui import blob as blob_mod

    cfg = dict(mico.DEFAULTS)
    cfg["theme"] = "dark"
    cfg["chat_snow"] = True

    b = blob_mod.Blob(cfg)
    step("создать окно Mico (Blob)", lambda: (b.show(), app.processEvents(), b.grab().save(os.path.join(OUT, "blob.png"))))
    step("смена настроения и цвета Mico", lambda: (b.set_mood("happy", 2.0), b.pick_color("#8AB4F8"), b.tick(), app.processEvents()))

    chat = aichat_mod.AIChat(cfg)

    def open_chat():
        chat.resize(420, 620)
        chat.show()
        chat.add_user("Привет, Mico!")
        chat.stream_delta("Привет! ")
        chat.stream_delta("Я работаю быстро и без голоса.")
        chat._flush_live()
        chat.add_mico("Привет! Я работаю быстро и без голоса.")
        chat.inp.setText("Проверяю таяние снежной шапки")
        app.processEvents()
        chat.grab().save(os.path.join(OUT, "chat.png"))

    step("чат, стриминг и тающая снежная шапка", open_chat)

    def open_settings():
        dlg = mico.SettingsDialog(cfg, b, None, {})
        assert dlg._tabs.count() == 8, f"expected 8 tabs, got {dlg._tabs.count()}"
        dlg.resize(860, 620)
        dlg.show()
        app.processEvents()
        dlg.grab().save(os.path.join(OUT, "settings_home.png"))
        dlg._tabs.setCurrentIndex(0)
        app.processEvents()
        dlg.grab().save(os.path.join(OUT, "settings_tab0.png"))
        dlg.close()

    step("окно настроек (8 разделов без «Голос»)", open_settings)
    step("закрыть окна", lambda: (chat.close(), b.close(), app.processEvents()))

    if failures:
        print(f"\nупали шаги: {', '.join(failures)}")
        return 1
    print("\nвсе шаги прошли; скриншоты в smoke_out/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
