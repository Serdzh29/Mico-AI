"""Окна пользовательских инструментов: Skills Studio, PC Doctor и Knowledge Base."""
import os
import threading

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QListWidget,
                             QListWidgetItem, QLineEdit, QPlainTextEdit, QMessageBox,
                             QWidget, QFileDialog, QFrame, QProgressBar, QScrollArea, QSizePolicy, QGridLayout)


# Не даём QThread уничтожиться вместе с диалогом, если пользователь закрыл окно во время запроса.
_LIVE_WORKERS = set()

def _track_worker(worker):
    _LIVE_WORKERS.add(worker)
    worker.finished.connect(lambda w=worker: _LIVE_WORKERS.discard(w))
    return worker


def _style_dialog(dialog, cfg=None):
    """Единая Fluent-палитра Mico: нейтральные поверхности и выбранный пользователем акцент."""
    try:
        from ui import theme
        dark = theme.is_dark(cfg or {})
        accent = str((cfg or {}).get("color") or "#FFCFA3")
        pal = theme.fluent(dark)
        on = theme.on_accent(accent)
    except Exception:
        dark, accent, on = True, "#FFCFA3", "#242424"
        pal = {"bg": "#202020", "card": "#2d2d2d", "raised": "#333333", "field": "#202020",
               "stroke": "#3a3a3a", "text": "#ffffff", "muted": "#a6a6a6", "hover": "#333333"}
    bg, panel, ink, muted, edge = pal["bg"], pal["card"], pal["text"], pal["muted"], pal["stroke"]
    dialog.setStyleSheet(f"""
        QDialog {{ background:{bg}; color:{ink}; }}
        QLabel {{ color:{ink}; background:transparent; border:none; }}
        QLineEdit, QPlainTextEdit, QListWidget {{ background:{pal['field']}; color:{ink}; border:1px solid {edge};
            border-radius:10px; padding:8px; selection-background-color:{accent}; selection-color:{on}; }}
        QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus {{ border:1px solid {accent}; }}
        QPushButton {{ background:{panel}; color:{ink}; border:1px solid {edge}; border-radius:10px;
            padding:8px 14px; min-height:22px; }}
        QPushButton:hover {{ border-color:{accent}; background:{pal['hover']}; }}
        QPushButton:pressed {{ background:{accent}; color:{on}; }}
        QPushButton:disabled {{ color:{muted}; border-color:{edge}; }}
        QProgressBar {{ background:{edge}; border:0; border-radius:4px; min-height:8px; }}
        QProgressBar::chunk {{ background:{accent}; border-radius:4px; }}
        QScrollArea {{ background:transparent; border:none; }}
        QScrollBar:vertical {{ background:transparent; width:8px; margin:3px 0; }}
        QScrollBar::handle:vertical {{ background:{edge}; border-radius:4px; min-height:24px; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        QScrollBar:horizontal {{ background:transparent; height:7px; }}
        QScrollBar::handle:horizontal {{ background:{edge}; border-radius:3px; min-width:24px; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0; }}
    """)


class SkillsEditorPanel(QWidget):
    """Встраиваемый редактор сценариев (используется внутри «Действия на ПК» и в отдельном окне)."""
    run_requested = pyqtSignal(str)

    def __init__(self, cfg, save_callback=None, parent=None):
        super().__init__(parent)
        from core import skills_studio
        from ui import theme
        self.logic = skills_studio
        self.cfg = cfg
        self.save_callback = save_callback or (lambda: None)
        self._selected_id = None

        pal = theme.fluent(theme.is_dark(cfg or {}))
        accent = str((cfg or {}).get("color") or "#FFCFA3")
        on_acc = theme.on_accent(accent)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)

        # Библиотека сценариев
        library = QFrame()
        library.setObjectName("skillLibrary")
        library.setMinimumWidth(220)
        library.setMaximumWidth(280)
        library.setStyleSheet(
            f"QFrame#skillLibrary{{background:{pal['card']};border:1px solid {pal['stroke']};border-radius:14px;}}"
            f"QFrame#skillLibrary QLabel{{border:none;background:transparent;}}"
        )
        left = QVBoxLayout(library)
        left.setContentsMargins(12, 12, 12, 12)
        left.setSpacing(8)
        library_head = QHBoxLayout()
        library_title = QLabel("Сценарии")
        library_title.setStyleSheet("font-size:14px;font-weight:700;")
        self.count_label = QLabel("0")
        self.count_label.setStyleSheet(
            f"background:{pal['raised']};border:1px solid {pal['stroke']};border-radius:9px;"
            f"padding:2px 8px;color:{accent};font-size:11px;font-weight:700;"
        )
        library_head.addWidget(library_title)
        library_head.addWidget(self.count_label)
        library_head.addStretch(1)
        add = QPushButton("＋ Новый")
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        add.clicked.connect(self._new)
        add.setStyleSheet(
            f"QPushButton{{background:{accent};color:{on_acc};border:1px solid {accent};"
            f"border-radius:9px;padding:5px 11px;font-weight:700;font-size:12px;}}"
        )
        library_head.addWidget(add)
        left.addLayout(library_head)

        self.empty_label = QLabel("Пока нет сценариев.\nНажми «＋ Новый», чтобы собрать первый.")
        self.empty_label.setWordWrap(True)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet(f"color:{pal['muted']};font-size:12px;padding:18px 8px;")
        left.addWidget(self.empty_label)

        self.items = QListWidget()
        self.items.setSpacing(4)
        self.items.setMinimumWidth(0)
        self.items.currentRowChanged.connect(self._select)
        self.items.setStyleSheet(
            f"QListWidget{{border:0;background:transparent;padding:2px;}}"
            f"QListWidget::item{{padding:10px 9px;border-radius:9px;border:1px solid transparent;}}"
            f"QListWidget::item:selected{{background:{pal['raised']};border:1px solid {accent};color:{pal['text']};}}"
            f"QListWidget::item:hover{{background:{pal['hover']};}}"
        )
        left.addWidget(self.items, 1)

        left_hint = QLabel("Запуск в чате: «запусти навык …» или кнопкой «Запустить».")
        left_hint.setWordWrap(True)
        left_hint.setStyleSheet(f"color:{pal['muted']};font-size:11px;")
        left.addWidget(left_hint)
        body.addWidget(library)

        # Редактор сценария
        editor = QFrame()
        editor.setObjectName("skillEditor")
        editor.setStyleSheet(
            f"QFrame#skillEditor{{background:{pal['card']};border:1px solid {pal['stroke']};border-radius:14px;}}"
            f"QFrame#skillEditor QLabel{{border:none;background:transparent;}}"
        )
        right = QVBoxLayout(editor)
        right.setContentsMargins(16, 14, 16, 14)
        right.setSpacing(9)
        editor_head = QHBoxLayout()
        self.editor_title = QLabel("Новый сценарий")
        self.editor_title.setStyleSheet("font-size:16px;font-weight:700;")
        editor_head.addWidget(self.editor_title)
        editor_head.addStretch(1)
        self.step_count = QLabel("0 / 12 шагов")
        self.step_count.setStyleSheet(f"color:{pal['muted']};font-size:11px;")
        editor_head.addWidget(self.step_count)
        right.addLayout(editor_head)

        name_label = QLabel("Название")
        name_label.setStyleSheet("font-weight:650;font-size:12px;")
        self.name = QLineEdit()
        self.name.setPlaceholderText("Например: Начать работу")
        self.name.setMaxLength(self.logic.MAX_TITLE)
        right.addWidget(name_label)
        right.addWidget(self.name)

        desc_label = QLabel("Краткое описание (необязательно)")
        desc_label.setStyleSheet("font-weight:650;font-size:12px;")
        self.description = QLineEdit()
        self.description.setPlaceholderText("Что Mico сделает по этому сценарию?")
        self.description.setMaxLength(self.logic.MAX_DESCRIPTION)
        right.addWidget(desc_label)
        right.addWidget(self.description)

        steps_head = QHBoxLayout()
        steps_label = QLabel("Шаги выполнения")
        steps_label.setStyleSheet("font-weight:650;font-size:12px;")
        steps_head.addWidget(steps_label)
        steps_head.addStretch(1)
        steps_tip = QLabel("Каждый шаг с новой строки")
        steps_tip.setStyleSheet(f"color:{pal['muted']};font-size:11px;")
        steps_head.addWidget(steps_tip)
        right.addLayout(steps_head)

        self.steps = QPlainTextEdit()
        self.steps.setPlaceholderText("1. Открой папку проекта\n2. Открой редактор кода\n3. Включи режим «Не беспокоить»")
        self.steps.setMinimumHeight(140)
        self.steps.textChanged.connect(self._update_step_count)
        right.addWidget(self.steps, 1)

        help_box = QFrame()
        help_box.setObjectName("skillSafetyBox")
        help_box.setStyleSheet(
            f"QFrame#skillSafetyBox{{background:{pal['raised']};border:1px solid {pal['stroke']};border-radius:10px;}}"
            f"QFrame#skillSafetyBox QLabel{{border:none;background:transparent;}}"
        )
        help_lay = QHBoxLayout(help_box)
        help_lay.setContentsMargins(10, 8, 10, 8)
        icon = QLabel("ⓘ")
        icon.setStyleSheet(f"color:{accent};font-size:15px;font-weight:700;")
        help_lay.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        safety = QLabel("Безопасно: сохраняются обычные текстовые шаги, без кода. Опасные действия всегда требуют подтверждения.")
        safety.setWordWrap(True)
        safety.setStyleSheet(f"color:{pal['muted']};font-size:11px;")
        help_lay.addWidget(safety, 1)
        right.addWidget(help_box)

        actions = QHBoxLayout()
        self.delete_b = QPushButton("Удалить")
        self.delete_b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_b.clicked.connect(self._delete)
        actions.addWidget(self.delete_b)
        actions.addStretch(1)
        self.run_b = QPushButton("▶  Запустить в чате")
        self.run_b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_b.clicked.connect(self._run)
        self.save_b = QPushButton("Сохранить сценарий")
        self.save_b.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_b.clicked.connect(self._save)
        self.save_b.setStyleSheet(
            f"QPushButton{{background:{accent};color:{on_acc};border:1px solid {accent};font-weight:700;}}"
        )
        actions.addWidget(self.run_b)
        actions.addWidget(self.save_b)
        right.addLayout(actions)
        body.addWidget(editor, 1)

        self._refresh()
        self._new()

    def _update_step_count(self):
        count = len([line for line in self.steps.toPlainText().splitlines() if line.strip()])
        self.step_count.setText(f"{count} / {self.logic.MAX_STEPS} шагов")

    def _refresh(self, select_id=None):
        self.items.blockSignals(True)
        self.items.clear()
        skills = self.logic.all_skills(self.cfg)
        for skill in skills:
            n = len(skill.get("steps", []))
            item = QListWidgetItem(f"{skill['name']}  ·  {n} шаг." if n else skill["name"])
            item.setData(Qt.ItemDataRole.UserRole, skill["id"])
            self.items.addItem(item)
            if select_id and skill["id"] == select_id:
                self.items.setCurrentItem(item)
        self.items.blockSignals(False)
        self.count_label.setText(f"{len(skills)} / {self.logic.MAX_SKILLS}")
        self.empty_label.setVisible(not bool(skills))
        self.items.setVisible(bool(skills))
        self.delete_b.setEnabled(bool(self._selected_id))
        self.run_b.setEnabled(bool(self._selected_id))

    def _new(self):
        self._selected_id = None
        self.items.blockSignals(True)
        self.items.clearSelection()
        self.items.blockSignals(False)
        self.name.clear()
        self.description.clear()
        self.steps.clear()
        self.editor_title.setText("Новый сценарий")
        self.delete_b.setEnabled(False)
        self.run_b.setEnabled(False)
        self.save_b.setText("Создать сценарий")
        self._update_step_count()

    def _select(self, row):
        if row < 0:
            return
        item = self.items.item(row)
        skill = self.logic.get(self.cfg, item.data(Qt.ItemDataRole.UserRole))
        if not skill:
            return
        self._selected_id = skill["id"]
        self.name.setText(skill["name"])
        self.description.setText(skill.get("description", ""))
        self.steps.setPlainText("\n".join(skill.get("steps", [])))
        self.editor_title.setText("Редактирование сценария")
        self.delete_b.setEnabled(True)
        self.run_b.setEnabled(True)
        self.save_b.setText("Сохранить изменения")
        self._update_step_count()

    def _save(self):
        try:
            skill = self.logic.save(self.cfg, self.name.text(), self.description.text(),
                                    self.steps.toPlainText(), previous_id=self._selected_id)
            self._selected_id = skill["id"]
            self.save_callback()
            self._refresh(select_id=skill["id"])
            self._select(self.items.currentRow())
        except Exception as exc:
            QMessageBox.warning(self, "Сценарии Mico", str(exc))

    def _delete(self):
        if not self._selected_id:
            return
        answer = QMessageBox.question(self, "Удалить сценарий?", f"Удалить «{self.name.text()}»?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.logic.delete(self.cfg, self._selected_id)
        self._selected_id = None
        self.save_callback()
        self._refresh()
        self._new()

    def _run(self):
        if not self._selected_id:
            return
        skill = self.logic.get(self.cfg, self._selected_id)
        if skill:
            self.run_requested.emit(f"запусти навык «{skill['name']}»")


class SkillsStudioDialog(QDialog):
    """Отдельное окно сценариев (для совместимости при вызове из чата)."""
    run_requested = pyqtSignal(str)

    def __init__(self, cfg, save_callback=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Сценарии Mico")
        self.setMinimumSize(860, 600)
        self.resize(980, 680)
        _style_dialog(self, cfg)
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        self.panel = SkillsEditorPanel(cfg, save_callback, self)
        self.panel.run_requested.connect(self._on_run)
        root.addWidget(self.panel, 1)

    def _on_run(self, cmd):
        self.run_requested.emit(cmd)
        self.accept()


class _PCScanWorker(QThread):
    done = pyqtSignal(object, object)

    def run(self):
        try:
            from core import pcdoctor
            self.done.emit(pcdoctor.scan(), None)
        except Exception as exc:
            self.done.emit(None, str(exc))


class PCDoctorDialog(QDialog):
    def __init__(self, cfg=None, parent=None):
        super().__init__(parent)
        self.cfg = cfg or {}
        self.accent = str(self.cfg.get("color") or "#FFCFA3")
        self.setWindowTitle("Mico PC Doctor")
        self.setMinimumSize(680, 560)
        self.resize(820, 660)
        _style_dialog(self, self.cfg)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)
        title = QLabel("Проверка состояния компьютера")
        title.setStyleSheet("font-size:21px;font-weight:700;")
        root.addWidget(title)
        self.summary = QLabel("Проверь основные показатели Windows: процессор, память, диски, батарею и активные процессы.")
        self.summary.setWordWrap(True)
        self.summary.setMinimumWidth(0)
        root.addWidget(self.summary)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        root.addWidget(self.progress)

        self.results = QVBoxLayout()
        self.results.setContentsMargins(2, 2, 8, 2)
        self.results.setSpacing(9)
        self.host = QWidget()
        self.host.setMinimumWidth(0)
        self.host.setLayout(self.results)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.host)
        root.addWidget(self.scroll, 1)

        row = QHBoxLayout()
        self.scan_b = QPushButton("Проверить сейчас")
        self.scan_b.setObjectName("primary")
        self.scan_b.clicked.connect(self._scan)
        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        row.addWidget(self.scan_b)
        row.addStretch(1)
        row.addWidget(close)
        root.addLayout(row)
        self.worker = None

    def _scan(self):
        if self.worker and self.worker.isRunning():
            return
        self.scan_b.setEnabled(False)
        self.progress.show()
        self.summary.setText("Собираю показатели… Это может занять несколько секунд.")
        self.worker = _track_worker(_PCScanWorker())
        self.worker.done.connect(self._done)
        self.worker.start()

    def _done(self, report, error):
        self.scan_b.setEnabled(True)
        self.progress.hide()
        while self.results.count():
            item = self.results.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if error:
            self.summary.setText("Не удалось провести диагностику: " + str(error))
            return
        self.summary.setText(report.get("summary", "Готово"))
        for check in report.get("checks", []):
            card = QFrame()
            card.setObjectName("pcCheck")
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            card.setMinimumWidth(0)
            card.setStyleSheet("QFrame#pcCheck{background:rgba(128,128,128,.035);border:1px solid rgba(128,128,128,.22);border-radius:12px;}")
            v = QVBoxLayout(card)
            v.setContentsMargins(15, 12, 15, 12)
            v.setSpacing(6)
            head = QHBoxLayout()
            head.setSpacing(12)
            title = QLabel(check.get("title", "Показатель"))
            title.setStyleSheet("font-weight:650;")
            title.setWordWrap(True)
            title.setMinimumWidth(0)
            title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            value = QLabel(check.get("value", ""))
            value.setStyleSheet(f"font-weight:700;color:{self.accent};")
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value.setWordWrap(True)
            value.setMinimumWidth(0)
            value.setMaximumWidth(190)
            head.addWidget(title, 1)
            head.addWidget(value)
            v.addLayout(head)
            detail = QLabel(check.get("detail", ""))
            detail.setWordWrap(True)
            detail.setMinimumWidth(0)
            v.addWidget(detail)
            if check.get("recommendation"):
                rec = QLabel("Рекомендация: " + check["recommendation"])
                rec.setWordWrap(True)
                rec.setMinimumWidth(0)
                rec.setStyleSheet("color:palette(mid);font-size:11px;")
                v.addWidget(rec)
            self.results.addWidget(card)
        self.results.addStretch(1)


class _IndexWorker(QThread):
    done = pyqtSignal(object, object)

    def __init__(self, folders, store):
        super().__init__()
        self.folders, self.store = folders, store

    def run(self):
        try:
            from core import knowledge_base
            self.done.emit(knowledge_base.index_folders(self.folders, self.store), None)
        except Exception as exc:
            self.done.emit(None, str(exc))


class KnowledgeBaseDialog(QDialog):
    """Современное окно Базы знаний Mico: понятные карточки, быстрый индекс и поиск с открытием файлов."""
    def __init__(self, cfg, store, save_callback=None, parent=None):
        super().__init__(parent)
        from core import knowledge_base
        from ui import theme
        from assist.chat import LoadBar
        self.logic = knowledge_base
        self.cfg, self.store = cfg, store
        self.save_callback = save_callback or (lambda: None)
        self.setWindowTitle("База знаний Mico")
        self.setMinimumSize(820, 640)
        self.resize(960, 720)
        _style_dialog(self, cfg)

        dark = theme.is_dark(cfg or {})
        pal = theme.fluent(dark)
        accent = str((cfg or {}).get("color") or "#FFCFA3")
        on_acc = theme.on_accent(accent)
        self._pal, self._accent, self._on_acc = pal, accent, on_acc

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(14)

        # Шапка: заголовок + компактные метрики справа
        head_row = QHBoxLayout()
        head_row.setSpacing(16)
        head_col = QVBoxLayout()
        head_col.setSpacing(4)
        eyebrow = QLabel("БАЗА ЗНАНИЙ  ·  ЛОКАЛЬНЫЙ ИНДЕКС")
        eyebrow.setStyleSheet(f"color:{accent};font-size:10px;font-weight:750;letter-spacing:1.2px;")
        title = QLabel("Поиск по твоим документам")
        title.setStyleSheet("font-size:22px;font-weight:750;")
        intro = QLabel("Добавь нужные папки и нажми «Обновить индекс». Mico запомнит тексты локально и сможет быстро находить ответы с указанием файла.")
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color:{pal['muted']};font-size:12.5px;")
        head_col.addWidget(eyebrow)
        head_col.addWidget(title)
        head_col.addWidget(intro)
        head_row.addLayout(head_col, 1)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)
        self.folder_stat = self._stat_tile("Папок", "0", pal, accent)
        self.status_stat = self._stat_tile("В индексе", "Не создан", pal, accent)
        stats_row.addWidget(self.folder_stat[0])
        stats_row.addWidget(self.status_stat[0])
        head_row.addLayout(stats_row, 0)
        root.addLayout(head_row)

        # Шаг 1: Папки с документами + кнопка индексации
        folder_box = QFrame()
        folder_box.setObjectName("kbCard")
        folder_box.setStyleSheet(
            f"QFrame#kbCard{{background:{pal['card']};border:1px solid {pal['stroke']};border-radius:14px;}}"
            f"QFrame#kbCard QLabel{{border:none;background:transparent;}}"
        )
        folder_lay = QVBoxLayout(folder_box)
        folder_lay.setContentsMargins(16, 14, 16, 14)
        folder_lay.setSpacing(10)

        folder_head = QHBoxLayout()
        folder_head.setSpacing(8)
        folder_title = QLabel("1. Папки с документами")
        folder_title.setStyleSheet("font-weight:700;font-size:14px;")
        fmt_badge = QLabel("TXT · MD · PDF · DOCX · Код")
        fmt_badge.setStyleSheet(
            f"color:{pal['muted']};font-size:11px;background:{pal['raised']};"
            f"border:1px solid {pal['stroke']};border-radius:8px;padding:3px 9px;"
        )
        folder_head.addWidget(folder_title)
        folder_head.addWidget(fmt_badge)
        folder_head.addStretch(1)

        self.add_button = QPushButton("＋ Добавить папку")
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_button.clicked.connect(self._add)
        self.remove_button = QPushButton("Убрать")
        self.remove_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_button.setEnabled(False)
        self.remove_button.clicked.connect(self._remove)
        folder_head.addWidget(self.add_button)
        folder_head.addWidget(self.remove_button)
        folder_lay.addLayout(folder_head)

        self.folders = QListWidget()
        self.folders.setMaximumHeight(124)
        self.folders.setSpacing(4)
        self.folders.setStyleSheet(
            f"QListWidget{{background:{pal['field']};border:1px solid {pal['stroke']};border-radius:10px;padding:4px;}}"
            f"QListWidget::item{{padding:7px 10px;border-radius:8px;border:1px solid transparent;}}"
            f"QListWidget::item:selected{{background:{pal['raised']};border:1px solid {accent};color:{pal['text']};}}"
            f"QListWidget::item:hover{{background:{pal['hover']};}}"
        )
        self.folders.currentRowChanged.connect(lambda r: self.remove_button.setEnabled(r >= 0))
        folder_lay.addWidget(self.folders)

        # Строка статуса и кнопка обновления индекса
        index_row = QHBoxLayout()
        index_row.setSpacing(12)
        self.status = QLabel("Нажми «Обновить индекс», чтобы просканировать выбранные папки.")
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color:{pal['muted']};font-size:12px;")
        index_row.addWidget(self.status, 1)

        self._index_button = QPushButton("↻  Обновить индекс")
        self._index_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._index_button.setStyleSheet(
            f"QPushButton{{background:{accent};color:{on_acc};border:1px solid {accent};"
            f"border-radius:10px;padding:8px 18px;font-weight:700;}}"
            f"QPushButton:disabled{{opacity:0.6;}}"
        )
        self._index_button.clicked.connect(self._index)
        index_row.addWidget(self._index_button)
        folder_lay.addLayout(index_row)

        self.progress = LoadBar(self)
        self.progress.accent = accent
        self.progress.hide()
        folder_lay.addWidget(self.progress)
        root.addWidget(folder_box)

        # Шаг 2: Поиск по документам
        search_box = QFrame()
        search_box.setObjectName("kbSearchCard")
        search_box.setStyleSheet(
            f"QFrame#kbSearchCard{{background:{pal['card']};border:1px solid {pal['stroke']};border-radius:14px;}}"
            f"QFrame#kbSearchCard QLabel{{border:none;background:transparent;}}"
        )
        search_lay = QVBoxLayout(search_box)
        search_lay.setContentsMargins(16, 14, 16, 14)
        search_lay.setSpacing(10)

        search_head = QHBoxLayout()
        search_title = QLabel("2. Проверка поиска по документам")
        search_title.setStyleSheet("font-weight:700;font-size:14px;")
        search_tip = QLabel("В чате можно просто написать: «найди в моих документах …»")
        search_tip.setStyleSheet(f"color:{pal['muted']};font-size:11px;")
        search_head.addWidget(search_title)
        search_head.addStretch(1)
        search_head.addWidget(search_tip)
        search_lay.addLayout(search_head)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Введи слово, тему или фразу из документа и нажми Enter…")
        self.query.returnPressed.connect(self._search)
        search = QPushButton("Найти")
        search.setCursor(Qt.CursorShape.PointingHandCursor)
        search.setMinimumWidth(96)
        search.setStyleSheet(
            f"QPushButton{{background:{pal['raised']};color:{pal['text']};border:1px solid {pal['stroke']};"
            f"border-radius:10px;padding:8px 16px;font-weight:650;}}"
            f"QPushButton:hover{{border-color:{accent};}}"
        )
        search.clicked.connect(self._search)
        search_row.addWidget(self.query, 1)
        search_row.addWidget(search)
        search_lay.addLayout(search_row)

        self.results = QScrollArea()
        self.results.setWidgetResizable(True)
        self.results.setMinimumHeight(170)
        self.results.setFrameShape(QFrame.Shape.NoFrame)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results_host = QWidget()
        self.results_host.setStyleSheet("background:transparent;")
        self.results_layout = QVBoxLayout(self.results_host)
        self.results_layout.setContentsMargins(0, 2, 6, 2)
        self.results_layout.setSpacing(8)
        self.results_empty = QLabel("Здесь появятся найденные файлы и фрагменты текста. Нажми «Открыть» на любой карточке, чтобы сразу открыть документ.")
        self.results_empty.setWordWrap(True)
        self.results_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.results_empty.setStyleSheet(f"color:{pal['muted']};font-size:12px;padding:28px 18px;")
        self.results_layout.addWidget(self.results_empty)
        self.results_layout.addStretch(1)
        self.results.setWidget(self.results_host)
        search_lay.addWidget(self.results, 1)
        root.addWidget(search_box, 1)

        footer = QHBoxLayout()
        privacy = QLabel("🔒 Индекс хранится только на этом ПК в зашифрованном хранилище Mico. Секреты (.env, ключи) автоматически пропускаются.")
        privacy.setWordWrap(True)
        privacy.setStyleSheet(f"color:{pal['muted']};font-size:11px;")
        footer.addWidget(privacy, 1)
        close = QPushButton("Готово")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setMinimumWidth(104)
        close.clicked.connect(self.accept)
        footer.addWidget(close)
        root.addLayout(footer)

        self.worker = None
        default = cfg.get("knowledge_folders")
        if not default:
            home = os.path.expanduser("~")
            default = [os.path.join(home, n) for n in ("Documents", "Downloads", "Desktop")]
        for path in self.logic.normalize_folders(default):
            self.folders.addItem(QListWidgetItem("📁  " + path))
        self._update_stats()

    @staticmethod
    def _stat_tile(title, value, pal, accent):
        tile = QFrame()
        tile.setObjectName("kbStat")
        tile.setMinimumWidth(116)
        tile.setStyleSheet(
            f"QFrame#kbStat{{background:{pal['raised']};border:1px solid {pal['stroke']};border-radius:12px;}}"
            f"QFrame#kbStat QLabel{{border:none;background:transparent;}}"
        )
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(13, 8, 13, 8)
        layout.setSpacing(2)
        lab = QLabel(title)
        lab.setStyleSheet(f"color:{pal['muted']};font-size:10.5px;font-weight:650;")
        val = QLabel(value)
        val.setStyleSheet(f"font-size:16px;font-weight:750;color:{accent};")
        layout.addWidget(lab)
        layout.addWidget(val)
        return tile, val

    def _update_stats(self):
        self.folder_stat[1].setText(str(self.folders.count()))
        try:
            indexed = self.store.file_index_mtimes() if self.store is not None else {}
            files = len(indexed)
            self.status_stat[1].setText(f"{files} файл." if files else "Не создан")
            if files and "Нажми" in self.status.text():
                self.status.setText(f"Индекс готов ({files} файлов). Нажми «Обновить индекс», если добавил новые документы.")
        except Exception:
            self.status_stat[1].setText("Локальный")

    def _paths(self):
        out = []
        for i in range(self.folders.count()):
            it = self.folders.item(i)
            p = it.data(Qt.ItemDataRole.UserRole) or it.text().replace("📁  ", "", 1)
            out.append(str(p))
        return out

    def _add_folder_item(self, path):
        it = QListWidgetItem("📁  " + path)
        it.setData(Qt.ItemDataRole.UserRole, path)
        self.folders.addItem(it)

    def _add(self):
        path = QFileDialog.getExistingDirectory(self, "Выбери папку для базы знаний")
        if path and path not in self._paths():
            self._add_folder_item(path)
            self.cfg["knowledge_folders"] = self._paths()
            self.save_callback()
            self._update_stats()

    def _remove(self):
        row = self.folders.currentRow()
        if row < 0:
            return
        path = self._paths()[row]
        answer = QMessageBox.question(self, "Убрать папку из базы знаний?",
            f"Убрать «{path}» и удалить её индексированные фрагменты из локальной базы?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self.logic.remove_indexed_folder(path, self.store)
        self.folders.takeItem(row)
        self.cfg["knowledge_folders"] = self._paths()
        self.save_callback()
        self.status.setText(f"Папка убрана. Удалено индексированных файлов: {removed}.")
        self._update_stats()

    def _index(self):
        if self.worker and self.worker.isRunning():
            return
        folders = self._paths()
        if not folders:
            self.status.setText("Сначала добавь хотя бы одну папку.")
            return
        self.cfg["knowledge_folders"] = folders
        self.save_callback()
        self._index_button.setEnabled(False)
        self.add_button.setEnabled(False)
        self.remove_button.setEnabled(False)
        self.progress.set_value(None, reset=True)
        self.progress.show()
        self.status.setText("Сканирую документы и обновляю локальный индекс…")
        self.status_stat[1].setText("Сканирую…")
        self.worker = _track_worker(_IndexWorker(folders, self.store))
        self.worker.done.connect(self._index_done)
        self.worker.start()

    def _index_done(self, stats, error):
        self._index_button.setEnabled(True)
        self.add_button.setEnabled(True)
        self.remove_button.setEnabled(self.folders.currentRow() >= 0)
        self.progress.hide()
        if error:
            self.status.setText("Не удалось обновить индекс: " + str(error))
            self.status_stat[1].setText("Ошибка")
            return
        self.status.setText(f"Готово: просмотрено {stats['scanned']}, обновлено {stats['updated']}, "
                            f"пропущено {stats['skipped']}, удалено устаревших {stats.get('removed_stale', 0)}, "
                            f"ошибок {stats['errors']}.")
        self._update_stats()

    def _clear_results(self):
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.results_empty = None

    def _result_note(self, text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"color:{self._pal['muted']};font-size:12px;padding:24px 16px;")
        self.results_layout.addWidget(label)

    def _open_file(self, path):
        try:
            from win import osagent
            if not path or not os.path.exists(path):
                return
            if osagent.is_unc_path(path) or osagent.has_ads_stream(path):
                QMessageBox.warning(self, "Открытие файла", "Сетевые пути и скрытые потоки NTFS не открываются напрямую.")
                return
            if osagent.is_executable(path):
                # Скрипты и исполняемые файлы никогда не запускаем кликом — показываем в Проводнике!
                import subprocess
                subprocess.Popen(["explorer.exe", f"/select,{os.path.abspath(path)}"])
                return
            os.startfile(path)
        except Exception as exc:
            QMessageBox.warning(self, "Открытие файла", str(exc))

    def _search(self):
        query = self.query.text().strip()
        self._clear_results()
        if not query:
            self._result_note("Введи тему или фразу для поиска.")
            self.results_layout.addStretch(1)
            return
        try:
            hits = self.logic.search(query, self.store, limit=8)
            if not hits:
                self._result_note("Ничего не найдено. Проверь список папок и нажми «Обновить индекс».")
                self.results_layout.addStretch(1)
                return
            pal, accent = self._pal, self._accent
            for i, hit in enumerate(hits, 1):
                path = str(hit.get("path", ""))
                snippet = str(hit.get("snippet", ""))
                card = QFrame()
                card.setObjectName("kbHit")
                card.setStyleSheet(
                    f"QFrame#kbHit{{background:{pal['raised']};border:1px solid {pal['stroke']};border-radius:11px;}}"
                    f"QFrame#kbHit:hover{{border-color:{accent};}}"
                    f"QFrame#kbHit QLabel{{border:none;background:transparent;}}"
                )
                v = QVBoxLayout(card)
                v.setContentsMargins(13, 10, 13, 10)
                v.setSpacing(5)
                top = QHBoxLayout()
                top.setSpacing(8)
                name = QLabel(f"📄  {os.path.basename(path) or path}")
                name.setStyleSheet(f"font-size:13px;font-weight:700;color:{accent};")
                name.setWordWrap(True)
                top.addWidget(name, 1)
                if path and os.path.exists(path):
                    open_b = QPushButton("Открыть")
                    open_b.setCursor(Qt.CursorShape.PointingHandCursor)
                    open_b.setStyleSheet(
                        f"QPushButton{{background:{pal['card']};color:{pal['text']};border:1px solid {pal['stroke']};"
                        f"border-radius:8px;padding:3px 10px;font-size:11px;min-height:18px;}}"
                        f"QPushButton:hover{{border-color:{accent};}}"
                    )
                    open_b.clicked.connect(lambda _=False, p=path: self._open_file(p))
                    top.addWidget(open_b, 0)
                v.addLayout(top)
                source = QLabel(path)
                source.setStyleSheet(f"font-size:10.5px;color:{pal['muted']};")
                source.setWordWrap(True)
                quote = QLabel(snippet)
                quote.setStyleSheet("font-size:12px;")
                quote.setWordWrap(True)
                v.addWidget(source)
                v.addWidget(quote)
                self.results_layout.addWidget(card)
            self.results_layout.addStretch(1)
        except Exception as exc:
            self._result_note("Ошибка поиска: " + str(exc))
            self.results_layout.addStretch(1)

