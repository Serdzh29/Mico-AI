"""Регрессионные проверки полировки интерфейса Mico AI 1130.

Проверяет источники UI без запуска Qt: контейнер не является Windows desktop-средой.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class UIPolish1130Tests(unittest.TestCase):
    def test_agent_card_keeps_decision_buttons_outside_scroll_area(self):
        src = read("ui/agentprogress.py")
        self.assertIn("decision_requested = pyqtSignal(str)", src)
        self.assertIn('bg = "#202020" if self.dark else "#ffffff"', src)
        self.assertNotIn("#49434e", src)
        self.assertIn('self.steps_scroll.setMaximumHeight(176)', src)
        self.assertIn("self.steps_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)", src)
        self.assertIn('QPushButton("Разрешить действие")', src)
        self.assertIn('QPushButton("Отклонить")', src)
        self.assertLess(src.index("root.addWidget(self.steps_scroll)"), src.index("root.addLayout(actions)"))

    def test_progress_decisions_use_normal_chat_pipeline(self):
        main = read("mico.py")
        intel = read("assist/chat.py")
        self.assertIn("card.decision_requested.connect(self.submit)", main)
        self.assertIn("card.decision_requested.connect(self.send.emit)", intel)

    def test_whats_new_is_scrollable_and_width_aware(self):
        src = read("ui/whatsnew.py")
        self.assertIn("QGuiApplication.primaryScreen()", src)
        self.assertIn("QScrollArea", src)
        self.assertIn("setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)", src)
        self.assertIn("item.setWordWrap(True)", src)
        self.assertIn("item.setMinimumWidth(0)", src)

    def test_update_notice_points_to_readable_dialog(self):
        src = read("mico.py")
        self.assertIn("Подробности и список изменений — в отдельном окне", src)
        self.assertNotIn("panel.say_when_allowed(text)", src)

    def test_tools_settings_icon_is_animated(self):
        src = read("ui/icons.py")
        self.assertIn('"s_tools": _s_tools', src)
        self.assertIn('"s_tools": (_t_wiggle,', src)
        self.assertIn("ANIMATED[_n] = _nav_anim(_n)", src)

    def test_feature_dialogs_use_mico_accent_not_fixed_purple(self):
        src = read("ui/feature_dialogs.py")
        self.assertIn("theme.fluent(dark)", src)
        self.assertIn('get("color")', src)
        self.assertIn("selection-background-color:{accent}", src)
        self.assertNotIn("#7C3AED", src.upper())
        self.assertNotIn("#8B5CF6", src.upper())

    def test_pc_doctor_disables_horizontal_scroll_and_wraps_content(self):
        src = read("ui/feature_dialogs.py")
        self.assertIn("self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)", src)
        self.assertIn("detail.setWordWrap(True)", src)
        self.assertIn("rec.setWordWrap(True)", src)
        self.assertIn("self.setMinimumSize(680, 560)", src)

    def test_tools_are_exposed_from_chat(self):
        main = read("mico.py")
        brain = read("core/brain.py")
        self.assertIn('chat.clicked.connect(lambda _=False, text=prompt: ask_in_chat(text))', main)
        self.assertIn("Вот что можно делать прямо в чате Mico", brain)
        self.assertIn("инструменты(?:\\s+mico)?", brain)

    def test_agent_center_and_pc_doctor_are_not_settings_cards(self):
        main = read("mico.py")
        self.assertNotIn('feature_button("Mico Agent Control Center"', main)
        self.assertNotIn('feature_button("PC Doctor"', main)
        self.assertIn('card={"type": "pcdoctor", "report": report}', read("core/brain.py"))
        self.assertIn("PCDoctorChatCard", main)

    def test_skills_studio_is_a_library_and_editor(self):
        src = read("ui/feature_dialogs.py")
        main = read("mico.py")
        self.assertNotIn('feature_button("Mico Skills Studio"', main)
        self.assertIn("SkillsEditorPanel", main)
        self.assertIn("Сценарии", src)
        self.assertIn("Шаги выполнения", src)
        self.assertIn("MAX_STEPS", src)
        self.assertIn("empty_label", src)

    def test_knowledge_base_uses_cards_and_index_status(self):
        src = read("ui/feature_dialogs.py")
        self.assertIn("Папки с документами", src)
        self.assertIn("Поиск по документам", src)
        self.assertIn("self.results_layout", src)
        self.assertIn("self.status_stat", src)

    def test_runtime_and_builder_require_python_311(self):
        launcher = read("Mico.bat")
        builder = read("build_exe.bat")
        readme = read("README.md")
        self.assertIn("sys.version_info >= (3,11)", launcher)
        self.assertIn("sys.version_info >= (3,11)", builder)
        self.assertIn("Python 3.11+", readme)

    def test_whats_new_dialog_opens_with_fade_and_slide(self):
        src = read("ui/whatsnew.py")
        self.assertIn("def animate_open(self)", src)
        self.assertIn('QPropertyAnimation(self, b"windowOpacity"', src)
        self.assertIn('QPropertyAnimation(self, b"geometry"', src)

    def test_release_version_and_changelog(self):
        version = read("setup/version.py")
        changelog = read("CHANGELOG.md")
        self.assertIn('USER_VERSION = "2512"', version)
        self.assertIn('APP_VERSION = "M26.12.10"', version)
        self.assertIn('UPDATE_BUILD = 2512', version)
        self.assertIn("Текущая версия: **2512**", changelog)
        self.assertIn("Mico Flow: карточка прогресса ограничивает высоту", changelog)


if __name__ == "__main__":
    unittest.main()
