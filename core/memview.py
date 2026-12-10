"""Что Mico AI знает о тебе: заметки, недавние команды, история разговора, программы и окна, буфер обмена.
Всё хранится в зашифрованной базе на этом компьютере. Современный просмотр с сегментированными вкладками,
быстрым фильтром, аккуратным пустым состоянием и безопасной очисткой."""
import time
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMessageBox, QPushButton, QStackedWidget,
                             QVBoxLayout, QWidget)
from ui import icons as uiicons

SECTIONS = [
    ("notes", "Заметки"),
    ("actions", "Команды"),
    ("chat", "История"),
    ("events", "Окна"),
    ("clips", "Буфер"),
]
SECTION_DESC = {
    "notes": "Здесь появятся факты и заметки, которые ты попросишь Mico запомнить.",
    "actions": "Журнал недавних действий, выполненных Mico по твоей просьбе.",
    "chat": "Сохранённые реплики переписки из зашифрованной истории чатов.",
    "events": "Активные программы и окна (для команды «что я делал час назад?»).",
    "clips": "Недавние текстовые фрагменты буфера обмена (пароли не сохраняются).",
}
LIMIT = 300
_store = None


def bind(store):
    """Подключает зашифрованное хранилище (вызывается при запуске, как reminders.bind)."""
    global _store
    _store = store


class MemoryView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._all_rows = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # Скрытый QComboBox сохраняет совместимость API; пользователь переключает разделы современными pill-кнопками
        self.pick = QComboBox()
        for key, title in SECTIONS:
            self.pick.addItem(title, key)
        self.pick.hide()
        self.pick.currentIndexChanged.connect(self._on_pick_changed)

        # Сегментированная панель разделов с живыми счётчиками
        seg_bar = QFrame()
        seg_bar.setObjectName("segBar")
        seg_lay = QHBoxLayout(seg_bar)
        seg_lay.setContentsMargins(4, 4, 4, 4)
        seg_lay.setSpacing(4)
        self._tab_btns = []
        for idx, (key, title) in enumerate(SECTIONS):
            btn = QPushButton(title)
            btn.setObjectName("segTab")
            btn.setProperty("active", idx == 0)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._select_tab(i))
            seg_lay.addWidget(btn, 1)
            self._tab_btns.append((key, title, btn))
        lay.addWidget(seg_bar)

        # Строка фильтра и счётчик записей
        tool_row = QHBoxLayout()
        tool_row.setSpacing(10)
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Фильтр по записям раздела…")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._apply_filter)
        tool_row.addWidget(self.filter_edit, 1)
        self.count = QLabel("Записей: 0")
        self.count.setObjectName("statusPill")
        tool_row.addWidget(self.count, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(tool_row)

        # Стек: список записей ИЛИ аккуратное пустое состояние
        self._view_stack = QStackedWidget()
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setMinimumHeight(210)
        self._view_stack.addWidget(self.list)

        empty = QFrame()
        empty.setObjectName("emptyState")
        empty.setMinimumHeight(210)
        ev = QVBoxLayout(empty)
        ev.setContentsMargins(24, 28, 24, 28)
        ev.setSpacing(8)
        ev.addStretch(1)
        ic = QLabel()
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        try:
            ic.setPixmap(uiicons.icon("s_data", "#9a9bb0", 28).pixmap(QSize(28, 28)))
        except Exception:
            pass
        ev.addWidget(ic)
        self._empty_title = QLabel("В этом разделе пока пусто")
        self._empty_title.setObjectName("cardTitle")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ev.addWidget(self._empty_title)
        self._empty_desc = QLabel(SECTION_DESC["notes"])
        self._empty_desc.setObjectName("hint")
        self._empty_desc.setWordWrap(True)
        self._empty_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ev.addWidget(self._empty_desc)
        ev.addStretch(1)
        self._view_stack.addWidget(empty)
        lay.addWidget(self._view_stack, 1)

        # Аккуратная нижняя панель действий
        row = QHBoxLayout()
        row.setSpacing(8)
        b_ref = QPushButton("Обновить")
        b_ref.setObjectName("flat")
        b_ref.clicked.connect(self.reload)
        b_del = QPushButton("Удалить выбранное")
        b_del.clicked.connect(self._delete_selected)
        b_all = QPushButton("Очистить раздел")
        b_all.setObjectName("dangerBtn")
        b_all.clicked.connect(self._wipe_section)
        for b in (b_ref, b_del, b_all):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
        row.addWidget(b_ref)
        row.addStretch(1)
        row.addWidget(b_del)
        row.addWidget(b_all)
        lay.addLayout(row)
        self.reload()

    def _select_tab(self, idx):
        self.pick.setCurrentIndex(idx)

    def _on_pick_changed(self, idx):
        for i, (_k, _t, btn) in enumerate(self._tab_btns):
            active = i == idx
            if btn.property("active") != active:
                btn.setProperty("active", active)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
        self.reload()

    def _table(self):
        return self.pick.currentData()

    def reload(self, *_):
        self.list.clear()
        self._all_rows = []
        table = self._table()
        if _store is None:
            self.count.setText("База не подключена")
            self._empty_title.setText("Хранилище ещё не подключено")
            self._empty_desc.setText("Запусти Mico AI в обычном режиме, чтобы просмотреть локальные записи.")
            self._view_stack.setCurrentIndex(1)
            return
        # Обновляем счётчики на всех вкладках
        for key, title, btn in self._tab_btns:
            try:
                cnt = len(_store.list_rows(key, LIMIT))
            except Exception:
                cnt = 0
            btn.setText(f"{title} · {cnt}" if cnt else title)
        rows = _store.list_rows(table, LIMIT)
        self._all_rows = list(rows)
        self._apply_filter()

    def _apply_filter(self, *_):
        self.list.clear()
        q = (self.filter_edit.text() or "").strip().lower().replace("ё", "е")
        shown = 0
        for rid, ts, text in self._all_rows:
            line = f"{time.strftime('%d.%m %H:%M', time.localtime(ts))}   {text}"
            if q and q not in line.lower().replace("ё", "е"):
                continue
            item = QListWidgetItem(line)
            item.setData(Qt.ItemDataRole.UserRole, rid)
            self.list.addItem(item)
            shown += 1
        note = " (показаны последние)" if len(self._all_rows) >= LIMIT else ""
        self.count.setText(f"Записей: {shown}{note}")
        if shown == 0:
            table = self._table()
            self._empty_title.setText("Ничего не найдено" if q else "В этом разделе пока пусто")
            self._empty_desc.setText("Попробуй изменить текст фильтра." if q else SECTION_DESC.get(table, ""))
            self._view_stack.setCurrentIndex(1)
        else:
            self._view_stack.setCurrentIndex(0)

    def _delete_selected(self):
        if _store is None:
            return
        items = self.list.selectedItems()
        if not items:
            self.count.setText("Сначала выбери записи в списке")
            return
        for it in items:
            _store.delete_row(self._table(), it.data(Qt.ItemDataRole.UserRole))
        self.reload()

    def _wipe_section(self):
        if _store is None:
            return
        name = self.pick.currentText()
        answer = QMessageBox.question(self, "Очистить раздел",
                                      f"Удалить всё в разделе «{name}»? Это нельзя отменить.")
        if answer != QMessageBox.StandardButton.Yes:
            return
        _store.wipe_table(self._table())
        self.reload()
