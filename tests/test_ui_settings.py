"""Окно настроек и ряд кнопок: проверки без Qt (Qt на машине сборки может не быть).
Что нельзя проверить здесь — внешний вид; для него нужен запуск на Windows (см. BETA_CHECKLIST)."""
import os as _os, re, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ui import chips
from ui import info as SI
from ui import theme

MAIN = open(_os.path.join(ROOT, "mico.py"), encoding="utf-8").read()

def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)

def test_zero_chips_hides_everything_in_both_modes():
    check(chips.pick({"chips_count": 0}) == [], "0 кнопок — ничего не показываем")
    check(chips.pick({"chips_count": 0, "chips_mode": "manual", "chips_pinned": [chips.CATALOG[0].id]}) == [],
          "в ручном режиме 0 тоже убирает ряд")
    check(len(chips.pick({"chips_count": 1})) == 1, "1 кнопка — как раньше")

def test_every_setting_row_has_a_hint():
    keys = set(re.findall(r'self\._row\(f, [^,]+, [^,]+, "(\w+)"\)', MAIN))
    keys |= set(re.findall(r'self\._block\(self\.\w+, "(\w+)"\)', MAIN))
    block = MAIN[MAIN.index("NAME2KEY = {"):MAIN.index("def _block")]
    keys |= set(re.findall(r':\s*"(\w+)"', block))          # значения: ключи настроек, а не названия
    keys |= {"color", "scale", "chat_scale", "theme",
             "retention_days", "sleep_after_min", "update_check", "menu_max",
             "city", "proactive_break_min", "chips_mode", "chips_count",
             "chips_hide_on_send"}
    missing = sorted(k for k in keys if k not in SI.CFG_HINTS)
    check(not missing, f"нет подсказки для: {missing}")

def test_reset_button_is_quiet_text_button_in_windows11_style():
    check("resetRow" in theme.RESET_QSS and "#f3c9c4" not in theme.RESET_QSS, "сброс — тихая кнопка, без розового фона")
    check("background:transparent" in theme.RESET_QSS and "border-radius:4px" in theme.RESET_QSS, "скругление 4 px, как в Windows 11")

def test_one_font_family_for_the_whole_app():
    check(theme.FONT_FAMILY == "Segoe UI Variable Text" and theme.FONT_FALLBACK == "Segoe UI" and theme.FONT_DISPLAY == "Segoe UI Variable Display",
          "основной шрифт SF Pro Text (запасной — Segoe UI Variable), заголовки Nunito")
    check("theme.load_fonts()" in MAIN and "app.setFont(theme.app_font())" in MAIN, "шрифт грузится и задаётся приложению")
    check("app.setStyleSheet(theme.FONT_QSS)" in MAIN, "шрифт задан и в стилях")

def test_wheel_does_not_change_sliders_or_spinboxes():
    for cls in ("NoWheelSlider", "NoWheelSpinBox", "NoWheelComboBox"):
        check(f"class {cls}(" in MAIN, cls)
    check(MAIN.count("        e.ignore()") >= 3, "колесо передаётся окну, а не меняет значение")

def test_tabs_renamed_and_commands_first():
    for name in ("Мой профиль", "Цвет и тема", "Положение и сон", "Команды и сценарии", "Зимнее настроение", "Источник ответов",
                 "Память и перерывы"):
        check(f'i18n.t("{name}")' in MAIN, f"раздел «{name}»")     # разделы боковой панели настроек
    check(MAIN.count("tabs.addTab(") == 8, "восемь разделов: профиль, цвет, положение, команды и агент, инструменты, зима, источник, память")
    check('i18n.t("Голос")' not in MAIN, "вкладка «Голос» полностью удалена")
    check('"Возможности")' not in MAIN and 'i18n.t("Основные")' not in MAIN, "старые названия убраны")
    i = MAIN.index('(ph, i18n.t("Команды и сценарии")')
    check(i > 0, "команды и сценарии идут первыми")

def test_version_and_about_are_on_their_own_row_above_buttons():
    check('"О программе"' in MAIN and "class AboutDialog" in MAIN, "кнопка «О программе» и окно")
    check("foot.addWidget(ver" in MAIN and "foot.addWidget(bb)" in MAIN, "версия и «О программе» — в левом нижнем углу, в одной строке с кнопками")
    check("bottom.addWidget" not in MAIN, "кнопки не делят строку с версией (иначе обрезаются)")

def test_chat_chips_row_can_hide_after_send():
    check("chips_hide_on_send" in MAIN and "self.chips_box.setVisible" in MAIN, "ряд можно скрыть")
    check("def _on_input_focus" in MAIN, "вернуть ряд, когда нажмут в поле ввода")

if __name__ == "__main__":
    for n in [x for x in dict(globals()) if x.startswith("test_")]:
        globals()[n]()
        print("OK", n)
