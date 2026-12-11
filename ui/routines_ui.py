"""Современный визуальный редактор Mico Routines для раздела Настройки → Действия на ПК.
Понятный интерфейс без кода: готовые шаблоны, переключатели вкл/выкл, конструктор шагов в 2 клика и запуск сразу в чат."""
import uuid

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
    QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

import i18n
from core import routines as R
from ui import theme
from ui.controls import Switch
from ui.theme import FONT_FAMILY


def _ru_steps(n):
    n = int(n)
    if 11 <= (n % 100) <= 14:
        return f"{n} шагов"
    d = n % 10
    if d == 1:
        return f"{n} шаг"
    if d in (2, 3, 4):
        return f"{n} шага"
    return f"{n} шагов"


class RoutinesSettingsPane(QWidget):
    """Поднастройка «Mico Routines» внутри раздела настроек «Действия на ПК»."""

    def __init__(self, cfg, on_run_in_chat=None, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._on_run = on_run_in_chat
        self._items = [dict(r, steps=list(r["steps"])) for r in R.load_list(cfg)]
        self._selected = 0 if self._items else -1
        self._draft_steps = []
        self._del_armed = False

        self._build_ui()
        self._apply_style()
        self._rebuild_list()
        self._load_selected()

    def routines_data(self):
        """Актуальный список рутин для сохранения в SettingsDialog._apply()."""
        self._commit_current(silent=True)
        out = []
        for it in self._items:
            c = R.sanitize_routine(it)
            if c:
                out.append(c)
        return out

    def refresh_style(self):
        self._apply_style()
        self._rebuild_list()
        self._rebuild_steps()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(12)

        # Верхняя панель: понятное описание + кнопки «Новая рутина» и «Из шаблона»
        top = QHBoxLayout()
        top.setSpacing(8)
        intro = QLabel(i18n.t("Одно слово в чате (например «вечер» или «кино») запускает сразу цепочку действий на ПК."))
        intro.setObjectName("rtMuted")
        intro.setWordWrap(True)
        top.addWidget(intro, 1)

        self._btn_tpl = QPushButton(i18n.t("Шаблоны"))
        self._btn_tpl.setObjectName("rtGhost")
        self._btn_tpl.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_tpl.clicked.connect(self._open_template_menu)
        top.addWidget(self._btn_tpl)

        self._btn_new = QPushButton("+ " + i18n.t("Новая рутина"))
        self._btn_new.setObjectName("rtPrimary")
        self._btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_new.clicked.connect(self._create_new)
        top.addWidget(self._btn_new)
        root.addLayout(top)

        # Двухколоночный Master-Detail
        body = QHBoxLayout()
        body.setSpacing(12)

        # --- Левая колонка: список рутин ---
        left_wrap = QFrame()
        left_wrap.setObjectName("rtPanel")
        left_wrap.setMinimumWidth(220)
        left_wrap.setMaximumWidth(275)
        lw_lay = QVBoxLayout(left_wrap)
        lw_lay.setContentsMargins(10, 10, 10, 10)
        lw_lay.setSpacing(8)

        lh = QLabel(i18n.t("МОИ РУТИНЫ"))
        lh.setObjectName("rtSec")
        lw_lay.addWidget(lh)

        self._list_scroll = QScrollArea()
        self._list_scroll.setWidgetResizable(True)
        self._list_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._list_scroll.setMinimumHeight(340)
        self._list_host = QWidget()
        self._list_host.setStyleSheet("background:transparent;")
        self._list_lay = QVBoxLayout(self._list_host)
        self._list_lay.setContentsMargins(0, 0, 4, 0)
        self._list_lay.setSpacing(6)
        self._list_scroll.setWidget(self._list_host)
        lw_lay.addWidget(self._list_scroll, 1)
        body.addWidget(left_wrap)

        # --- Правая колонка: визуальный конструктор ---
        right_wrap = QFrame()
        right_wrap.setObjectName("rtPanel")
        rw = QVBoxLayout(right_wrap)
        rw.setContentsMargins(14, 12, 14, 12)
        rw.setSpacing(10)

        eh = QHBoxLayout()
        elbl = QLabel(i18n.t("КОНСТРУКТОР РУТИНЫ"))
        elbl.setObjectName("rtSec")
        eh.addWidget(elbl)
        eh.addStretch(1)
        self._trigger_hint = QLabel("")
        self._trigger_hint.setObjectName("rtPill")
        eh.addWidget(self._trigger_hint)
        rw.addLayout(eh)

        # Название и слово-триггер в одну аккуратную строку
        fields = QHBoxLayout()
        fields.setSpacing(10)

        ncol = QVBoxLayout()
        ncol.setSpacing(4)
        nl = QLabel(i18n.t("Название"))
        nl.setObjectName("rtFieldLabel")
        self._ed_name = QLineEdit()
        self._ed_name.setObjectName("rtInput")
        self._ed_name.setPlaceholderText(i18n.t("Например: Вечерний режим"))
        self._ed_name.textEdited.connect(self._on_field_edited)
        ncol.addWidget(nl)
        ncol.addWidget(self._ed_name)
        fields.addLayout(ncol, 1)

        tcol = QVBoxLayout()
        tcol.setSpacing(4)
        tl = QLabel(i18n.t("Слово-триггер в чате"))
        tl.setObjectName("rtFieldLabel")
        self._ed_trig = QLineEdit()
        self._ed_trig.setObjectName("rtInput")
        self._ed_trig.setPlaceholderText(i18n.t("Например: вечер"))
        self._ed_trig.textEdited.connect(self._on_field_edited)
        tcol.addWidget(tl)
        tcol.addWidget(self._ed_trig)
        fields.addLayout(tcol, 1)
        rw.addLayout(fields)

        # Шаги рутины
        sh = QLabel(i18n.t("ШАГИ ПО ПОРЯДКУ"))
        sh.setObjectName("rtSec")
        rw.addWidget(sh)

        self._steps_scroll = QScrollArea()
        self._steps_scroll.setWidgetResizable(True)
        self._steps_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._steps_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._steps_scroll.setMinimumHeight(145)
        self._steps_scroll.setMaximumHeight(230)
        self._steps_host = QWidget()
        self._steps_host.setStyleSheet("background:transparent;")
        self._steps_lay = QVBoxLayout(self._steps_host)
        self._steps_lay.setContentsMargins(0, 0, 4, 0)
        self._steps_lay.setSpacing(6)
        self._steps_scroll.setWidget(self._steps_host)
        rw.addWidget(self._steps_scroll)

        # Блок «Добавить шаг без кода»
        add_box = QFrame()
        add_box.setObjectName("rtAddBox")
        al = QVBoxLayout(add_box)
        al.setContentsMargins(10, 9, 10, 9)
        al.setSpacing(7)

        add_title = QLabel(i18n.t("Добавить шаг"))
        add_title.setObjectName("rtFieldLabel")
        al.addWidget(add_title)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(6)
        self._cat_box = QComboBox()
        self._cat_box.setObjectName("rtCombo")
        for cat_name, _acts in R.ACTION_CATALOG:
            self._cat_box.addItem(i18n.t(cat_name))
        self._cat_box.currentIndexChanged.connect(self._fill_actions)
        pick_row.addWidget(self._cat_box, 1)

        self._act_box = QComboBox()
        self._act_box.setObjectName("rtCombo")
        pick_row.addWidget(self._act_box, 2)

        btn_add_preset = QPushButton("+ " + i18n.t("Добавить"))
        btn_add_preset.setObjectName("rtSoftAcc")
        btn_add_preset.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_preset.clicked.connect(self._add_preset_step)
        pick_row.addWidget(btn_add_preset)
        al.addLayout(pick_row)

        custom_row = QHBoxLayout()
        custom_row.setSpacing(6)
        self._custom_step = QLineEdit()
        self._custom_step.setObjectName("rtInput")
        self._custom_step.setPlaceholderText(i18n.t("Или своя команда Mico, например: открой spotify"))
        self._custom_step.returnPressed.connect(self._add_custom_step)
        custom_row.addWidget(self._custom_step, 1)

        btn_add_custom = QPushButton("+")
        btn_add_custom.setObjectName("rtGhost")
        btn_add_custom.setFixedWidth(34)
        btn_add_custom.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_custom.clicked.connect(self._add_custom_step)
        custom_row.addWidget(btn_add_custom)
        al.addLayout(custom_row)
        rw.addWidget(add_box)

        # Нижняя панель редактора: Запустить / Сохранить / Удалить + статус
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self._btn_run = QPushButton(i18n.t("Запустить сейчас"))
        self._btn_run.setObjectName("rtPrimary")
        self._btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_run.clicked.connect(self._run_selected)
        foot.addWidget(self._btn_run)

        self._btn_save = QPushButton(i18n.t("Сохранить"))
        self._btn_save.setObjectName("rtSoftAcc")
        self._btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_save.clicked.connect(self._save_clicked)
        foot.addWidget(self._btn_save)

        foot.addStretch(1)
        self._status = QLabel("")
        self._status.setObjectName("rtMuted")
        foot.addWidget(self._status)

        self._btn_del = QPushButton(i18n.t("Удалить"))
        self._btn_del.setObjectName("rtDanger")
        self._btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_del.clicked.connect(self._delete_selected)
        foot.addWidget(self._btn_del)
        rw.addLayout(foot)

        body.addWidget(right_wrap, 1)
        root.addLayout(body, 1)

        self._fill_actions(0)

    def _apply_style(self):
        dark = theme.is_dark(self._cfg)
        pal = theme.fluent(dark)
        accent = str(self._cfg.get("color") or "#FFCFA3")
        ink = theme.on_accent(accent)
        c = QColor(accent)
        soft_acc = f"rgba({c.red()},{c.green()},{c.blue()},0.15)"
        soft_bd = f"rgba({c.red()},{c.green()},{c.blue()},0.45)"
        self.setStyleSheet(f"""
            QFrame#rtPanel {{
                background:{pal['card']};
                border:1px solid {pal['stroke']};
                border-radius:15px;
            }}
            QFrame#rtAddBox {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:12px;
            }}
            QFrame#rtItem {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:12px;
            }}
            QFrame#rtItem[active="true"] {{
                background:{soft_acc};
                border:1.5px solid {accent};
            }}
            QFrame#rtStepRow {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:10px;
            }}
            QLabel {{ background:transparent; color:{pal['text']}; font-family:"{FONT_FAMILY}"; }}
            QLabel#rtMuted {{ color:{pal['muted']}; font-size:11.5px; }}
            QLabel#rtSec {{ color:{pal['muted']}; font-size:10.5px; font-weight:700; letter-spacing:0.8px; }}
            QLabel#rtFieldLabel {{ color:{pal['muted']}; font-size:11.5px; font-weight:600; }}
            QLabel#rtPill {{
                color:{accent};
                background:{soft_acc};
                border:1px solid {soft_bd};
                border-radius:9px;
                padding:3px 9px;
                font-size:11px;
                font-weight:700;
            }}
            QLabel#rtNum {{
                color:{ink};
                background:{accent};
                border-radius:9px;
                font-size:10.5px;
                font-weight:700;
            }}
            QLineEdit#rtInput, QComboBox#rtCombo {{
                background:{pal['field']};
                color:{pal['text']};
                border:1px solid {pal['stroke']};
                border-radius:10px;
                padding:6px 10px;
                font-family:"{FONT_FAMILY}";
                font-size:12.5px;
            }}
            QLineEdit#rtInput:focus, QComboBox#rtCombo:focus {{
                border:1.5px solid {accent};
            }}
            QPushButton#rtPrimary {{
                background-color:{accent};
                color:{ink};
                border:none;
                border-radius:10px;
                padding:7px 14px;
                font-family:"{FONT_FAMILY}";
                font-size:12px;
                font-weight:700;
            }}
            QPushButton#rtPrimary:hover {{
                background-color:{accent};
                color:{ink};
            }}
            QPushButton#rtSoftAcc {{
                background-color:{soft_acc};
                color:{accent};
                border:1px solid {soft_bd};
                border-radius:10px;
                padding:6px 12px;
                font-family:"{FONT_FAMILY}";
                font-size:12px;
                font-weight:700;
            }}
            QPushButton#rtSoftAcc:hover {{
                background-color:{accent};
                color:{ink};
                border-color:{accent};
            }}
            QPushButton#rtGhost {{
                background-color:{pal['raised']};
                color:{pal['text']};
                border:1px solid {pal['stroke']};
                border-radius:10px;
                padding:6px 11px;
                font-family:"{FONT_FAMILY}";
                font-size:12px;
                font-weight:600;
            }}
            QPushButton#rtGhost:hover {{
                background-color:{pal['hover']};
                color:{pal['text']};
                border-color:{accent};
            }}
            QPushButton#rtMini {{
                background:transparent;
                color:{pal['muted']};
                border:none;
                border-radius:7px;
                font-size:12px;
                font-weight:700;
            }}
            QPushButton#rtMini:hover {{ background:{pal['hover']}; color:{pal['text']}; }}
            QPushButton#rtDanger {{
                background:{pal['raised']};
                color:{pal['muted']};
                border:1px solid {pal['stroke']};
                border-radius:10px;
                padding:6px 11px;
                font-family:"{FONT_FAMILY}";
                font-size:12px;
                font-weight:600;
            }}
            QPushButton#rtDanger:hover {{ border-color:#E56B7A; color:#E56B7A; }}
            QScrollArea {{ background:transparent; border:none; }}
            QScrollBar:vertical {{ background:transparent; width:6px; margin:2px 0; }}
            QScrollBar::handle:vertical {{ background:{pal['stroke']}; border-radius:3px; min-height:20px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        """)

    def _fill_actions(self, idx):
        self._act_box.clear()
        if 0 <= idx < len(R.ACTION_CATALOG):
            for label, cmd in R.ACTION_CATALOG[idx][1]:
                self._act_box.addItem(i18n.t(label), cmd)

    def _clear_layout(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

    def _rebuild_list(self):
        self._clear_layout(self._list_lay)
        if not self._items:
            empty = QLabel(i18n.t("Пока нет рутин. Нажми «+ Новая рутина» или выбери шаблон."))
            empty.setObjectName("rtMuted")
            empty.setWordWrap(True)
            self._list_lay.addWidget(empty)
            self._list_lay.addStretch(1)
            return

        for idx, item in enumerate(self._items):
            card = QFrame()
            card.setObjectName("rtItem")
            card.setProperty("active", idx == self._selected)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            row = QHBoxLayout(card)
            row.setContentsMargins(10, 8, 10, 8)
            row.setSpacing(8)

            col = QVBoxLayout()
            col.setSpacing(2)
            nm = QLabel(item.get("name") or i18n.t("Без названия"))
            nm.setStyleSheet("font-size:12.5px;font-weight:700;")
            nm.setWordWrap(True)
            sub = QLabel(f"«{item.get('trigger', '')}» · {_ru_steps(len(item.get('steps') or []))}")
            sub.setObjectName("rtMuted")
            col.addWidget(nm)
            col.addWidget(sub)
            row.addLayout(col, 1)

            sw = Switch()
            sw.setChecked(bool(item.get("enabled", True)))
            if hasattr(sw, "_pos"):
                sw._pos = 1.0 if item.get("enabled", True) else 0.0
            sw.toggled.connect(lambda on, i=idx: self._toggle_enabled(i, on))
            row.addWidget(sw, 0, Qt.AlignmentFlag.AlignVCenter)

            card.mousePressEvent = lambda e, i=idx: self._select_item(i)
            self._list_lay.addWidget(card)

        self._list_lay.addStretch(1)

    def _select_item(self, idx):
        if idx == self._selected or not (0 <= idx < len(self._items)):
            return
        self._commit_current(silent=True)
        self._selected = idx
        self._del_armed = False
        self._btn_del.setText(i18n.t("Удалить"))
        self._rebuild_list()
        self._load_selected()

    def _toggle_enabled(self, idx, on):
        if 0 <= idx < len(self._items):
            self._items[idx]["enabled"] = bool(on)

    def _load_selected(self):
        has = 0 <= self._selected < len(self._items)
        for w in (self._ed_name, self._ed_trig, self._cat_box, self._act_box,
                  self._custom_step, self._btn_run, self._btn_save, self._btn_del):
            w.setEnabled(has)
        if not has:
            self._ed_name.clear()
            self._ed_trig.clear()
            self._draft_steps = []
            self._trigger_hint.setText("")
            self._rebuild_steps()
            return
        it = self._items[self._selected]
        self._ed_name.setText(it.get("name", ""))
        self._ed_trig.setText(it.get("trigger", ""))
        self._draft_steps = list(it.get("steps") or [])
        self._update_trigger_hint()
        self._rebuild_steps()

    def _update_trigger_hint(self):
        tr = self._ed_trig.text().strip()
        self._trigger_hint.setText(f"В чате: «{tr}»" if tr else i18n.t("Задай триггер"))

    def _on_field_edited(self, *_):
        self._update_trigger_hint()
        if 0 <= self._selected < len(self._items):
            self._items[self._selected]["name"] = self._ed_name.text().strip() or self._items[self._selected]["name"]
            self._items[self._selected]["trigger"] = self._ed_trig.text().strip()

    def _rebuild_steps(self):
        self._clear_layout(self._steps_lay)
        if not self._draft_steps:
            empty = QLabel(i18n.t("Добавь хотя бы 1 шаг ниже — например «Включить тёмную тему» или «Громкость 30%»."))
            empty.setObjectName("rtMuted")
            empty.setWordWrap(True)
            self._steps_lay.addWidget(empty)
            self._steps_lay.addStretch(1)
            return

        accent = str(self._cfg.get("color") or "#FFCFA3")
        ink = theme.on_accent(accent)
        for i, step_txt in enumerate(self._draft_steps):
            row_w = QFrame()
            row_w.setObjectName("rtStepRow")
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(9, 6, 8, 6)
            rl.setSpacing(8)

            num = QLabel(str(i + 1))
            num.setFixedSize(22, 22)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setStyleSheet(f"background:{accent};color:{ink};border-radius:11px;font-size:11px;font-weight:700;")
            rl.addWidget(num)

            lbl = QLabel(step_txt)
            lbl.setWordWrap(True)
            lbl.setStyleSheet("font-size:12.5px;")
            rl.addWidget(lbl, 1)

            b_up = QPushButton("↑")
            b_up.setObjectName("rtMini")
            b_up.setFixedSize(24, 24)
            b_up.setEnabled(i > 0)
            b_up.clicked.connect(lambda _=False, idx=i: self._move_step(idx, -1))
            rl.addWidget(b_up)

            b_dn = QPushButton("↓")
            b_dn.setObjectName("rtMini")
            b_dn.setFixedSize(24, 24)
            b_dn.setEnabled(i < len(self._draft_steps) - 1)
            b_dn.clicked.connect(lambda _=False, idx=i: self._move_step(idx, 1))
            rl.addWidget(b_dn)

            b_rm = QPushButton("×")
            b_rm.setObjectName("rtMini")
            b_rm.setFixedSize(24, 24)
            b_rm.clicked.connect(lambda _=False, idx=i: self._remove_step(idx))
            rl.addWidget(b_rm)

            self._steps_lay.addWidget(row_w)

        self._steps_lay.addStretch(1)

    def _add_step(self, cmd):
        cmd = str(cmd or "").strip()
        if not cmd:
            return
        if not R.is_safe_step(cmd):
            self._flash_status(i18n.t("Этот шаг заблокирован защитой безопасности."))
            return
        if len(self._draft_steps) >= R.MAX_STEPS:
            self._flash_status(f"Максимум {R.MAX_STEPS} шагов в одной рутине.")
            return
        self._draft_steps.append(cmd)
        self._commit_current(silent=True)
        self._rebuild_steps()
        self._rebuild_list()

    def _add_preset_step(self):
        cmd = self._act_box.currentData()
        if cmd:
            self._add_step(cmd)

    def _add_custom_step(self):
        txt = self._custom_step.text().strip()
        if txt:
            self._custom_step.clear()
            self._add_step(txt)

    def _move_step(self, idx, delta):
        nxt = idx + delta
        if 0 <= idx < len(self._draft_steps) and 0 <= nxt < len(self._draft_steps):
            self._draft_steps[idx], self._draft_steps[nxt] = self._draft_steps[nxt], self._draft_steps[idx]
            self._commit_current(silent=True)
            self._rebuild_steps()

    def _remove_step(self, idx):
        if 0 <= idx < len(self._draft_steps):
            self._draft_steps.pop(idx)
            self._commit_current(silent=True)
            self._rebuild_steps()
            self._rebuild_list()

    def _commit_current(self, silent=False):
        if not (0 <= self._selected < len(self._items)):
            return False
        name = self._ed_name.text().strip()[:R.MAX_NAME]
        trig = self._ed_trig.text().strip()[:R.MAX_TRIGGER]
        if not name and trig:
            name = trig.capitalize()
        if not trig and name:
            trig = name.lower()
        self._items[self._selected]["name"] = name or "Новая рутина"
        self._items[self._selected]["trigger"] = trig or "рутина"
        self._items[self._selected]["steps"] = list(self._draft_steps)
        if not silent:
            self._rebuild_list()
            self._flash_status(i18n.t("Рутина сохранена ✓"))
        return True

    def _save_clicked(self):
        if not self._draft_steps:
            self._flash_status(i18n.t("Добавь хотя бы 1 шаг перед сохранением."))
            return
        self._commit_current(silent=False)

    def _create_new(self):
        if len(self._items) >= R.MAX_ROUTINES:
            self._flash_status(f"Максимум {R.MAX_ROUTINES} рутин.")
            return
        self._commit_current(silent=True)
        new_item = {
            "id": "r_" + uuid.uuid4().hex[:8],
            "name": i18n.t("Новая рутина"),
            "trigger": "",
            "enabled": True,
            "steps": [],
        }
        self._items.append(new_item)
        self._selected = len(self._items) - 1
        self._rebuild_list()
        self._load_selected()
        self._ed_name.selectAll()
        self._ed_name.setFocus()

    def _open_template_menu(self):
        menu = QMenu(self)
        for tpl in R.TEMPLATES:
            act = menu.addAction(f"{tpl['name']}  («{tpl['trigger']}»)")
            act.triggered.connect(lambda _=False, t=tpl: self._add_from_template(t))
        menu.exec(self._btn_tpl.mapToGlobal(self._btn_tpl.rect().bottomLeft()))

    def _add_from_template(self, tpl):
        if len(self._items) >= R.MAX_ROUTINES:
            self._flash_status(f"Максимум {R.MAX_ROUTINES} рутин.")
            return
        self._commit_current(silent=True)
        item = {
            "id": "r_" + uuid.uuid4().hex[:8],
            "name": tpl["name"],
            "trigger": tpl["trigger"],
            "enabled": True,
            "steps": list(tpl["steps"]),
        }
        self._items.append(item)
        self._selected = len(self._items) - 1
        self._rebuild_list()
        self._load_selected()
        self._flash_status(i18n.t("Шаблон добавлен ✓"))

    def _delete_selected(self):
        if not (0 <= self._selected < len(self._items)):
            return
        if not self._del_armed:
            self._del_armed = True
            self._btn_del.setText(i18n.t("Точно удалить?"))
            QTimer.singleShot(3500, self._reset_del_btn)
            return
        self._del_armed = False
        self._btn_del.setText(i18n.t("Удалить"))
        self._items.pop(self._selected)
        self._selected = min(self._selected, len(self._items) - 1)
        self._rebuild_list()
        self._load_selected()
        self._flash_status(i18n.t("Рутина удалена."))

    def _reset_del_btn(self):
        if self._del_armed:
            self._del_armed = False
            try:
                self._btn_del.setText(i18n.t("Удалить"))
            except RuntimeError:
                pass

    def _run_selected(self):
        if not (0 <= self._selected < len(self._items)):
            return
        if not self._draft_steps:
            self._flash_status(i18n.t("Добавь хотя бы 1 шаг."))
            return
        self._commit_current(silent=True)
        # Синхронизируем с cfg до запуска в чате
        self._cfg["routines"] = self.routines_data()
        item = self._items[self._selected]
        if callable(self._on_run):
            self._on_run(item)

    def _flash_status(self, msg):
        self._status.setText(msg)
        QTimer.singleShot(3200, lambda: self._status.text() == msg and self._status.setText(""))
