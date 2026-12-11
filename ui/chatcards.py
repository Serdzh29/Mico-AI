"""Структурированные интерактивные карточки прямо в ленте чата Mico:
- PCDoctorChatCard — диагностика состояния ПК;
- MicoLensChatCard — Mico Lens прямо в чате (превью области, режимы Объяснить / Перевести / Текст / Решить, стриминг, свой вопрос);
- TimeMachineChatCard — Машина времени рабочего дня прямо в чате (KPI-плитки, периоды, поиск, снимки и восстановление в 1 клик)."""
import io
import os
import re
import subprocess
import threading
import time
from datetime import datetime, timedelta

from PyQt6.QtCore import Qt, QObject, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

import i18n
from ui import theme
from ui.richtext import rich_html
from ui.theme import FONT_FAMILY


_STATUS = {
    "ok": ("В норме", "#37A66B"),
    "warning": ("Внимание", "#D89A45"),
    "unknown": ("Нет данных", "#8B929B"),
    "info": ("Информация", "#6E9FD2"),
}


def _metric_percent(check):
    """Возвращает процент только для показателей, где он является измеряемой величиной."""
    value = str(check.get("value") or "")
    match = re.search(r"(?<!\d)(\d{1,3})(?:[,.]\d+)?%", value)
    if not match:
        return None
    try:
        return max(0, min(100, int(float(match.group(0).replace(",", ".").replace("%", "")))))
    except (TypeError, ValueError):
        return None


def _ru_windows(n):
    n = int(n)
    if 11 <= (n % 100) <= 14:
        return f"{n} окон"
    d = n % 10
    if d == 1:
        return f"{n} окно"
    if d in (2, 3, 4):
        return f"{n} окна"
    return f"{n} окон"


def _pil_to_qpixmap(pil_img):
    if pil_img is None:
        return QPixmap()
    buf = io.BytesIO()
    pil_img.convert("RGBA").save(buf, format="PNG")
    pm = QPixmap()
    pm.loadFromData(buf.getvalue(), "PNG")
    return pm


def _pil_to_png_bytes(pil_img):
    if pil_img is None:
        return b""
    buf = io.BytesIO()
    pil_img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


class PCDoctorChatCard(QFrame):
    """Компактный адаптивный отчёт PC Doctor с общей темой и акцентом Mico."""

    def __init__(self, report, accent="#FFCFA3", dark=True, parent=None):
        super().__init__(parent)
        self.report = dict(report or {})
        pal = theme.fluent(bool(dark))
        ink = theme.on_accent(accent)
        self.setObjectName("pcDoctorChatCard")
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setStyleSheet(f"""
            QFrame#pcDoctorChatCard {{ background:{pal['card']}; border:1px solid {pal['stroke']};
                border-radius:17px; }}
            QFrame#pcDoctorCheck {{ background:{pal['raised']}; border:1px solid {pal['stroke']};
                border-radius:12px; }}
            QLabel {{ background:transparent; color:{pal['text']}; }}
            QLabel#pcEyebrow {{ color:{pal['muted']}; font-size:10px; font-weight:700; letter-spacing:1px; }}
            QLabel#pcTitle {{ font-size:17px; font-weight:700; }}
            QLabel#pcSummary {{ color:{pal['muted']}; font-size:12px; }}
            QLabel#pcMetricTitle {{ color:{pal['muted']}; font-size:11px; }}
            QLabel#pcMetricValue {{ font-size:15px; font-weight:700; }}
            QLabel#pcDetail {{ font-size:12px; }}
            QLabel#pcRecommendation {{ color:{pal['muted']}; font-size:11px; }}
            QLabel#pcStatus {{ color:{ink}; background:{accent}; border-radius:9px;
                padding:4px 9px; font-size:10px; font-weight:700; }}
            QProgressBar {{ background:{pal['stroke']}; border:0; border-radius:3px; min-height:5px; max-height:5px; }}
            QProgressBar::chunk {{ background:{accent}; border-radius:3px; }}
            QScrollArea {{ background:transparent; border:none; }}
            QScrollBar:vertical {{ background:transparent; width:6px; margin:2px 0; }}
            QScrollBar::handle:vertical {{ background:{pal['stroke']}; border-radius:3px; min-height:22px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(15, 14, 15, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        head_col = QVBoxLayout()
        head_col.setSpacing(3)
        eyebrow = QLabel("MICO  /  PC DOCTOR")
        eyebrow.setObjectName("pcEyebrow")
        title = QLabel("Состояние компьютера")
        title.setObjectName("pcTitle")
        head_col.addWidget(eyebrow)
        head_col.addWidget(title)
        header.addLayout(head_col, 1)
        overall = str(self.report.get("overall") or "unknown")
        status_text, status_color = _STATUS.get(overall, _STATUS["unknown"])
        status = QLabel(status_text)
        status.setObjectName("pcStatus")
        status_ink = theme.on_accent(status_color)
        status.setStyleSheet(f"color:{status_ink};background:{status_color};border-radius:9px;padding:4px 9px;font-size:10px;font-weight:700;")
        header.addWidget(status, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        checks = list(self.report.get("checks") or [])
        warnings = sum(str(c.get("status")) == "warning" for c in checks)
        summary = QLabel(self.report.get("summary") or f"Проверено показателей: {len(checks)}. Предупреждений: {warnings}.")
        summary.setObjectName("pcSummary")
        summary.setWordWrap(True)
        root.addWidget(summary)

        highlight_ids = {"cpu", "ram", "swap"}
        highlights = [c for c in checks if c.get("id") in highlight_ids][:3]
        if highlights:
            metrics = QGridLayout()
            metrics.setContentsMargins(0, 0, 0, 0)
            metrics.setHorizontalSpacing(8)
            metrics.setVerticalSpacing(8)
            for i, check in enumerate(highlights):
                tile = QFrame()
                tile.setObjectName("pcDoctorCheck")
                v = QVBoxLayout(tile)
                v.setContentsMargins(10, 8, 10, 8)
                v.setSpacing(3)
                name = QLabel(str(check.get("title") or "Показатель"))
                name.setObjectName("pcMetricTitle")
                value = QLabel(str(check.get("value") or "—"))
                value.setObjectName("pcMetricValue")
                metric_status_color = _STATUS.get(str(check.get("status") or "unknown"), _STATUS["unknown"])[1]
                value.setStyleSheet(f"font-size:15px;font-weight:700;color:{metric_status_color if check.get('status') == 'warning' else accent};")
                name.setWordWrap(True)
                value.setWordWrap(True)
                v.addWidget(name)
                v.addWidget(value)
                metrics.addWidget(tile, 0, i)
            for i in range(len(highlights)):
                metrics.setColumnStretch(i, 1)
            root.addLayout(metrics)

        details_host = QWidget()
        grid = QGridLayout(details_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        detail_checks = [c for c in checks if c not in highlights]
        if not detail_checks:
            detail_checks = [c for c in checks if c.get("id") not in highlight_ids]
        for i, check in enumerate(detail_checks):
            card = self._check_card(check, pal, accent, dark)
            grid.addWidget(card, i // 2, i % 2)
        for col in range(2):
            grid.setColumnStretch(col, 1)
        if detail_checks:
            if len(detail_checks) <= 6:
                root.addWidget(details_host)
            else:
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setFrameShape(QFrame.Shape.NoFrame)
                scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                scroll.setWidget(details_host)
                scroll.setMaximumHeight(320)
                root.addWidget(scroll)

        note = QLabel("Mico только читает показатели: не закрывает приложения и не меняет настройки Windows.")
        note.setObjectName("pcSummary")
        note.setWordWrap(True)
        root.addWidget(note)

    @staticmethod
    def _check_card(check, pal, accent, dark):
        card = QFrame()
        card.setObjectName("pcDoctorCheck")
        card.setMinimumWidth(0)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(5)

        head = QHBoxLayout()
        head.setSpacing(7)
        title = QLabel(str(check.get("title") or "Показатель"))
        title.setWordWrap(True)
        title.setMinimumWidth(0)
        title.setStyleSheet("font-weight:650;font-size:12px;")
        status_key = str(check.get("status") or "unknown")
        status_text, status_color = _STATUS.get(status_key, _STATUS["unknown"])
        dot = QLabel("●")
        dot.setStyleSheet(f"color:{status_color};font-size:10px;")
        head.addWidget(dot)
        head.addWidget(title, 1)
        layout.addLayout(head)

        value = QLabel(str(check.get("value") or "—"))
        value.setWordWrap(True)
        value.setStyleSheet(f"font-size:13px;font-weight:700;color:{accent if status_key != 'warning' else status_color};")
        layout.addWidget(value)

        pct = _metric_percent(check)
        if pct is not None:
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(pct)
            bar.setTextVisible(False)
            bar.setFixedHeight(5)
            bar.setStyleSheet(f"QProgressBar{{background:{pal['stroke']};border:0;border-radius:3px;}}"
                              f"QProgressBar::chunk{{background:{status_color if status_key == 'warning' else accent};border-radius:3px;}}")
            layout.addWidget(bar)

        detail = QLabel(str(check.get("detail") or ""))
        detail.setObjectName("pcDetail")
        detail.setWordWrap(True)
        layout.addWidget(detail)
        if check.get("recommendation"):
            recommendation = QLabel("Совет: " + str(check["recommendation"]))
            recommendation.setObjectName("pcRecommendation")
            recommendation.setWordWrap(True)
            layout.addWidget(recommendation)
        return card


# ==============================================================================
#  MICO LENS — встроенная интерактивная карточка прямо в чате Mico
# ==============================================================================

class _LensSignals(QObject):
    ocr_done = pyqtSignal(int, str)
    delta = pyqtSignal(int, str)
    finished = pyqtSignal(int, str)
    failed = pyqtSignal(int, str)


class MicoLensChatCard(QFrame):
    """Современная интерактивная карточка Mico Lens прямо в ленте чата (как PC Doctor)."""

    def __init__(self, spec, accent="#FFCFA3", dark=True, parent=None,
                 ask_fn=None, on_reselect=None):
        super().__init__(parent)
        from core import lens as lens_logic
        self._lens = lens_logic
        self._pil = spec.get("pil_crop")
        self._png = _pil_to_png_bytes(self._pil)
        self._meta = lens_logic.describe_image_meta(self._pil)
        self._app_name, self._win_title = spec.get("window_info") or ("", "")
        self._mode = spec.get("mode") if spec.get("mode") in lens_logic.MODE_IDS else "explain"
        self._ask_fn = ask_fn or spec.get("ask_fn")
        self._on_reselect = on_reselect or spec.get("on_reselect")
        self._accent = accent or "#FFCFA3"
        self._dark = bool(dark)
        self._ocr_text = None
        self._cache = {}
        self._req_id = 0
        self._current_text = ""
        self._alive = True

        self._sig = _LensSignals(self)
        self._sig.ocr_done.connect(self._on_ocr_done)
        self._sig.delta.connect(self._on_delta)
        self._sig.finished.connect(self._on_finished)
        self._sig.failed.connect(self._on_failed)
        self.destroyed.connect(self._mark_dead)

        pal = theme.fluent(self._dark)
        ink = theme.on_accent(self._accent)
        acc_c = QColor(self._accent)
        soft_acc = f"rgba({acc_c.red()},{acc_c.green()},{acc_c.blue()},0.16)"
        soft_bd = f"rgba({acc_c.red()},{acc_c.green()},{acc_c.blue()},0.45)"

        self.setObjectName("micoLensChatCard")
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setStyleSheet(f"""
            QFrame#micoLensChatCard {{
                background:{pal['card']};
                border:1px solid {soft_bd};
                border-radius:17px;
            }}
            QFrame#lensSubCard {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:13px;
            }}
            QFrame#lensSegBar {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:12px;
            }}
            QLabel {{ background:transparent; color:{pal['text']}; font-family:"{FONT_FAMILY}"; }}
            QLabel#lensEyebrow {{ color:{self._accent}; font-size:10px; font-weight:700; letter-spacing:1.1px; }}
            QLabel#lensTitle {{ font-size:16px; font-weight:700; }}
            QLabel#lensMeta {{ color:{pal['muted']}; font-size:11px; }}
            QLabel#lensPill {{
                color:{self._accent};
                background:{soft_acc};
                border:1px solid {soft_bd};
                border-radius:9px;
                padding:3px 9px;
                font-size:10.5px;
                font-weight:700;
            }}
            QLabel#lensAns {{
                background:transparent;
                color:{pal['text']};
                font-size:13px;
                line-height:1.45;
            }}
            QFrame#micoLensChatCard QPushButton#lensMode {{
                background-color:transparent;
                color:{pal['muted']};
                border:none;
                border-radius:9px;
                padding:5px 4px;
                font-family:"{FONT_FAMILY}";
                font-size:11px;
                font-weight:650;
            }}
            QFrame#micoLensChatCard QPushButton#lensMode:hover {{
                background-color:{pal['hover']};
                color:{pal['text']};
            }}
            QFrame#micoLensChatCard QPushButton#lensMode:checked,
            QFrame#micoLensChatCard QPushButton#lensMode:checked:hover {{
                background-color:{self._accent};
                color:{ink};
            }}
            QLineEdit#lensAsk {{
                background:{pal['field']};
                color:{pal['text']};
                border:1px solid {pal['stroke']};
                border-radius:11px;
                padding:6px 10px;
                font-family:"{FONT_FAMILY}";
                font-size:12px;
            }}
            QLineEdit#lensAsk:focus {{
                border:1.5px solid {self._accent};
            }}
            QFrame#micoLensChatCard QPushButton#lensSend {{
                background-color:{self._accent};
                color:{ink};
                border:none;
                border-radius:11px;
                font-size:14px;
                font-weight:700;
            }}
            QFrame#micoLensChatCard QPushButton#lensSend:hover {{
                background-color:{self._accent};
                color:{ink};
            }}
            QFrame#micoLensChatCard QPushButton#lensGhost {{
                background-color:{pal['raised']};
                color:{pal['text']};
                border:1px solid {pal['stroke']};
                border-radius:10px;
                padding:5px 8px;
                font-family:"{FONT_FAMILY}";
                font-size:11px;
                font-weight:600;
            }}
            QFrame#micoLensChatCard QPushButton#lensGhost:hover {{
                background-color:{pal['hover']};
                color:{pal['text']};
                border-color:{self._accent};
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(15, 14, 15, 14)
        root.setSpacing(10)

        # 1. Заголовок в стиле PC Doctor
        header = QHBoxLayout()
        header.setSpacing(8)
        hcol = QVBoxLayout()
        hcol.setSpacing(2)
        eyebrow = QLabel("MICO  /  MICO LENS")
        eyebrow.setObjectName("lensEyebrow")
        title = QLabel("Mico Lens")
        title.setObjectName("lensTitle")
        hcol.addWidget(eyebrow)
        hcol.addWidget(title)
        header.addLayout(hcol, 1)

        self._badge = QLabel(i18n.t("Локальный OCR…"))
        self._badge.setObjectName("lensPill")
        header.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        # 2. Превью выделенной области экрана + метаданные
        prev_card = QFrame()
        prev_card.setObjectName("lensSubCard")
        pl = QHBoxLayout(prev_card)
        pl.setContentsMargins(10, 9, 10, 9)
        pl.setSpacing(10)
        thumb = QLabel()
        pm = _pil_to_qpixmap(self._pil)
        if not pm.isNull():
            tpm = pm.scaled(124, 68, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            thumb.setPixmap(tpm)
            thumb.setFixedSize(max(56, tpm.width() + 4), max(40, tpm.height() + 4))
        else:
            thumb.setText("🔍")
            thumb.setFixedSize(48, 48)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setStyleSheet(f"background:{pal['bg']};border:1px solid {pal['stroke']};border-radius:8px;")
        pl.addWidget(thumb)

        mcol = QVBoxLayout()
        mcol.setSpacing(3)
        src_title = self._win_title[:55] if self._win_title else (self._app_name or i18n.t("Выделенная область"))
        m_main = QLabel(src_title)
        m_main.setWordWrap(True)
        m_main.setStyleSheet("font-size:12px;font-weight:650;")
        m_sub = QLabel(f"{self._meta['width']}×{self._meta['height']} px"
                       + (f" · {self._app_name}" if self._app_name else "")
                       + " · " + i18n.t("без отправки фото"))
        m_sub.setObjectName("lensMeta")
        m_sub.setWordWrap(True)
        mcol.addWidget(m_main)
        mcol.addWidget(m_sub)
        mcol.addStretch(1)
        pl.addLayout(mcol, 1)
        root.addWidget(prev_card)

        # 3. Сегментированный переключатель режимов
        seg = QFrame()
        seg.setObjectName("lensSegBar")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(4, 4, 4, 4)
        sl.setSpacing(4)
        self._mode_btns = {}
        for mid, label in lens_logic.MODES:
            b = QPushButton(i18n.t(label))
            b.setObjectName("lensMode")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=mid: self._select_mode(m))
            sl.addWidget(b, 1)
            self._mode_btns[mid] = b
        root.addWidget(seg)

        # 4. Карточка с живым ответом
        ans_card = QFrame()
        ans_card.setObjectName("lensSubCard")
        al = QVBoxLayout(ans_card)
        al.setContentsMargins(12, 11, 12, 11)
        self._ans = QLabel(i18n.t("Читаю выделенную область…"))
        self._ans.setObjectName("lensAns")
        self._ans.setWordWrap(True)
        self._ans.setMinimumWidth(0)
        self._ans.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        al.addWidget(self._ans)
        root.addWidget(ans_card)

        # 5. Быстрый уточняющий вопрос по области прямо внутри карточки
        ask_row = QHBoxLayout()
        ask_row.setSpacing(6)
        self._inp = QLineEdit()
        self._inp.setObjectName("lensAsk")
        self._inp.setPlaceholderText(i18n.t("Спроси про эту область…"))
        self._inp.returnPressed.connect(self._ask_custom)
        ask_row.addWidget(self._inp, 1)
        btn_go = QPushButton("→")
        btn_go.setObjectName("lensSend")
        btn_go.setFixedSize(32, 32)
        btn_go.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_go.clicked.connect(self._ask_custom)
        ask_row.addWidget(btn_go)
        root.addLayout(ask_row)

        # 6. Нижняя строка действий
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self._btn_copy = QPushButton(i18n.t("Копировать"))
        self._btn_copy.setObjectName("lensGhost")
        self._btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_copy.clicked.connect(self._copy_answer)
        foot.addWidget(self._btn_copy)

        self._btn_ocr = QPushButton(i18n.t("Текст с экрана"))
        self._btn_ocr.setObjectName("lensGhost")
        self._btn_ocr.setToolTip(i18n.t("Скопировать исходный распознанный текст"))
        self._btn_ocr.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_ocr.clicked.connect(self._copy_ocr)
        self._btn_ocr.setVisible(False)
        foot.addWidget(self._btn_ocr)

        foot.addStretch(1)
        if callable(self._on_reselect):
            btn_again = QPushButton(i18n.t("Обвести ещё"))
            btn_again.setObjectName("lensGhost")
            btn_again.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_again.clicked.connect(lambda: self._on_reselect(self._mode))
            foot.addWidget(btn_again)
        root.addLayout(foot)

        self._sync_mode_buttons()
        self._start_ocr()

    def _mark_dead(self, *_):
        self._alive = False

    def _sync_mode_buttons(self):
        for mid, btn in self._mode_btns.items():
            btn.setChecked(mid == self._mode)

    def _start_ocr(self):
        self._req_id += 1
        rid = self._req_id

        def work():
            from win import ocr as winocr
            txt = winocr.ocr_png(self._png) if self._png else ""
            if self._alive:
                self._sig.ocr_done.emit(rid, txt or "")

        threading.Thread(target=work, daemon=True).start()

    def _on_ocr_done(self, rid, text):
        if not self._alive or rid != self._req_id:
            return
        self._ocr_text = text.strip()
        if self._ocr_text:
            self._badge.setText(f"OCR · {len(self._ocr_text)}")
            self._btn_ocr.setVisible(True)
        else:
            self._badge.setText(i18n.t("Без текста"))
        self._run_mode(self._mode)

    def _select_mode(self, mode):
        self._mode = mode
        self._sync_mode_buttons()
        if self._ocr_text is None:
            return
        self._run_mode(mode)

    def _ask_custom(self):
        q = self._inp.text().strip()
        if not q or self._ocr_text is None:
            return
        self._inp.clear()
        self._run_mode(self._mode, custom_question=q)

    def _run_mode(self, mode, custom_question=""):
        cache_key = (mode, custom_question)
        if not custom_question and cache_key in self._cache:
            self._set_answer(self._cache[cache_key], plain=(mode == "ocr"))
            return
        if mode == "ocr" and not custom_question:
            ans = self._ocr_text if self._ocr_text else self._lens.no_text_notice("ocr")
            self._cache[cache_key] = ans
            self._set_answer(ans, plain=True)
            return
        if not self._ocr_text and not custom_question:
            ans = self._lens.no_text_notice(mode)
            self._cache[cache_key] = ans
            self._set_answer(ans)
            return
        if not callable(self._ask_fn):
            self._set_answer(self._ocr_text or self._lens.no_text_notice(mode), plain=True)
            return

        self._req_id += 1
        rid = self._req_id
        self._current_text = ""
        self._ans.setTextFormat(Qt.TextFormat.PlainText)
        self._ans.setText(i18n.t("Mico думает…"))
        prompt = self._lens.build_prompt(
            mode, self._ocr_text or "", question=custom_question,
            window_title=self._win_title, app_name=self._app_name, meta=self._meta,
        )

        def work():
            try:
                buf = []

                def on_delta(chunk):
                    if not self._alive or rid != self._req_id:
                        return
                    buf.append(chunk)
                    self._sig.delta.emit(rid, "".join(buf))

                res = self._ask_fn(prompt, on_delta)
                final = (res or "".join(buf)).strip()
                if self._alive and rid == self._req_id:
                    self._sig.finished.emit(rid, final)
            except Exception as e:
                if self._alive and rid == self._req_id:
                    self._sig.failed.emit(rid, str(e))

        threading.Thread(target=work, daemon=True).start()

    def _set_answer(self, text, plain=False):
        self._current_text = text or ""
        if plain:
            self._ans.setTextFormat(Qt.TextFormat.PlainText)
            self._ans.setText(self._current_text)
        else:
            self._ans.setTextFormat(Qt.TextFormat.RichText)
            self._ans.setText(rich_html(self._current_text, dark=self._dark))

    def _on_delta(self, rid, text):
        if self._alive and rid == self._req_id:
            self._set_answer(text)

    def _on_finished(self, rid, text):
        if self._alive and rid == self._req_id and text:
            self._cache[(self._mode, "")] = text
            self._set_answer(text)

    def _on_failed(self, rid, err):
        if not self._alive or rid != self._req_id:
            return
        fallback = f"Не получилось обратиться к облаку: {err}"
        if self._ocr_text:
            fallback += f"\n\nРаспознанный локально текст:\n{self._ocr_text}"
        self._set_answer(fallback, plain=True)

    def _copy_answer(self):
        txt = self._current_text or self._ocr_text or ""
        if txt:
            QGuiApplication.clipboard().setText(txt)
            self._btn_copy.setText(i18n.t("Скопировано ✓"))
            QTimer.singleShot(1400, lambda: self._alive and self._btn_copy.setText(i18n.t("Копировать")))

    def _copy_ocr(self):
        if self._ocr_text:
            QGuiApplication.clipboard().setText(self._ocr_text)
            self._btn_ocr.setText(i18n.t("Текст ✓"))
            QTimer.singleShot(1400, lambda: self._alive and self._btn_ocr.setText(i18n.t("Текст с экрана")))


# ==============================================================================
#  МАШИНА ВРЕМЕНИ РАБОЧЕГО ДНЯ — встроенная интерактивная карточка прямо в чате
# ==============================================================================

class TimeMachineChatCard(QFrame):
    """Современная интерактивная карточка Машины времени прямо в ленте чата Mico (как PC Doctor)."""

    def __init__(self, spec, accent="#FFCFA3", dark=True, parent=None,
                 store=None, cfg=None, recorder=None):
        super().__init__(parent)
        from data import timemachine as tm
        self._tm = tm
        self._store = store or spec.get("store")
        self._cfg = cfg or spec.get("cfg") or {}
        self._recorder = recorder or spec.get("recorder")
        self._accent = accent or "#FFCFA3"
        self._dark = bool(dark)
        self._period = spec.get("period_key") if spec.get("period_key") in ("today", "yesterday", "week") else "today"
        self._initial_query = str(spec.get("query") or "").strip()
        self._clear_armed = False

        pal = theme.fluent(self._dark)
        ink = theme.on_accent(self._accent)
        acc_c = QColor(self._accent)
        soft_acc = f"rgba({acc_c.red()},{acc_c.green()},{acc_c.blue()},0.15)"
        soft_bd = f"rgba({acc_c.red()},{acc_c.green()},{acc_c.blue()},0.42)"

        self.setObjectName("tmChatCard")
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setStyleSheet(f"""
            QFrame#tmChatCard {{
                background:{pal['card']};
                border:1px solid {pal['stroke']};
                border-radius:17px;
            }}
            QFrame#tmTile, QFrame#tmRow {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:12px;
            }}
            QFrame#tmSegBar {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:11px;
            }}
            QLabel {{ background:transparent; color:{pal['text']}; font-family:"{FONT_FAMILY}"; }}
            QLabel#tmEyebrow {{ color:{self._accent}; font-size:10px; font-weight:700; letter-spacing:1.1px; }}
            QLabel#tmTitle {{ font-size:16px; font-weight:700; }}
            QLabel#tmMuted {{ color:{pal['muted']}; font-size:11px; }}
            QLabel#tmSec {{ color:{pal['muted']}; font-size:10.5px; font-weight:700; letter-spacing:0.6px; }}
            QLabel#tmMetricVal {{ color:{self._accent}; font-size:15px; font-weight:700; }}
            QLabel#tmPrivacy {{
                color:#37A66B;
                background:rgba(55,166,107,0.14);
                border:1px solid rgba(55,166,107,0.35);
                border-radius:9px;
                padding:3px 9px;
                font-size:10px;
                font-weight:700;
            }}
            QFrame#tmChatCard QPushButton#tmPeriod {{
                background-color:transparent;
                color:{pal['muted']};
                border:none;
                border-radius:8px;
                padding:5px 6px;
                font-family:"{FONT_FAMILY}";
                font-size:11px;
                font-weight:650;
            }}
            QFrame#tmChatCard QPushButton#tmPeriod:hover {{ background-color:{pal['hover']}; color:{pal['text']}; }}
            QFrame#tmChatCard QPushButton#tmPeriod:checked,
            QFrame#tmChatCard QPushButton#tmPeriod:checked:hover {{ background-color:{self._accent}; color:{ink}; }}
            QLineEdit#tmSearch {{
                background:{pal['field']};
                color:{pal['text']};
                border:1px solid {pal['stroke']};
                border-radius:10px;
                padding:6px 9px;
                font-family:"{FONT_FAMILY}";
                font-size:11.5px;
            }}
            QLineEdit#tmSearch:focus {{ border:1.5px solid {self._accent}; }}
            QFrame#tmChatCard QPushButton#tmAccBtn {{
                background-color:{soft_acc};
                color:{self._accent};
                border:1px solid {soft_bd};
                border-radius:9px;
                padding:4px 9px;
                font-family:"{FONT_FAMILY}";
                font-size:11px;
                font-weight:700;
            }}
            QFrame#tmChatCard QPushButton#tmAccBtn:hover {{
                background-color:{self._accent};
                color:{ink};
                border-color:{self._accent};
            }}
            QFrame#tmChatCard QPushButton#tmGhost {{
                background-color:{pal['raised']};
                color:{pal['text']};
                border:1px solid {pal['stroke']};
                border-radius:9px;
                padding:4px 9px;
                font-family:"{FONT_FAMILY}";
                font-size:11px;
                font-weight:600;
            }}
            QFrame#tmChatCard QPushButton#tmGhost:hover {{
                background-color:{pal['hover']};
                color:{pal['text']};
                border-color:{self._accent};
            }}
            QProgressBar {{ background:{pal['stroke']}; border:0; border-radius:3px; min-height:4px; max-height:4px; }}
            QProgressBar::chunk {{ background:{self._accent}; border-radius:3px; }}
            QScrollArea {{ background:transparent; border:none; }}
            QScrollBar:vertical {{ background:transparent; width:6px; margin:2px 0; }}
            QScrollBar::handle:vertical {{ background:{pal['stroke']}; border-radius:3px; min-height:20px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(9)

        # 1. Заголовок + бейдж приватности
        header = QHBoxLayout()
        header.setSpacing(6)
        hcol = QVBoxLayout()
        hcol.setSpacing(2)
        eyebrow = QLabel("MICO  /  TIME MACHINE")
        eyebrow.setObjectName("tmEyebrow")
        title = QLabel(i18n.t("Машина времени"))
        title.setObjectName("tmTitle")
        title.setWordWrap(True)
        title.setMinimumWidth(0)
        hcol.addWidget(eyebrow)
        hcol.addWidget(title)
        header.addLayout(hcol, 1)

        priv = QLabel("● " + i18n.t("Локально"))
        priv.setObjectName("tmPrivacy")
        header.addWidget(priv, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        # 2. Три KPI-плитки (компактные — влезают даже в узкий чат 280px)
        kpi_grid = QGridLayout()
        kpi_grid.setContentsMargins(0, 0, 0, 0)
        kpi_grid.setHorizontalSpacing(6)
        self._kpi_vals = {}
        for idx, (k, lbl) in enumerate((("snaps", "Снимков"), ("apps", "Программ"), ("active", "Активность"))):
            tile = QFrame()
            tile.setObjectName("tmTile")
            tile.setMinimumWidth(0)
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(8, 7, 8, 7)
            tl.setSpacing(2)
            t_lbl = QLabel(i18n.t(lbl))
            t_lbl.setObjectName("tmMuted")
            t_lbl.setMinimumWidth(0)
            v_lbl = QLabel("—")
            v_lbl.setObjectName("tmMetricVal")
            v_lbl.setMinimumWidth(0)
            tl.addWidget(t_lbl)
            tl.addWidget(v_lbl)
            kpi_grid.addWidget(tile, 0, idx)
            kpi_grid.setColumnStretch(idx, 1)
            self._kpi_vals[k] = v_lbl
        root.addLayout(kpi_grid)

        # 3. Переключатель периодов на всю ширину + строка поиска с кнопкой «+ Снимок»
        seg = QFrame()
        seg.setObjectName("tmSegBar")
        seg.setMinimumWidth(0)
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(3)
        self._period_btns = {}
        for key, lbl in (("today", "Сегодня"), ("yesterday", "Вчера"), ("week", "7 дней")):
            b = QPushButton(i18n.t(lbl))
            b.setObjectName("tmPeriod")
            b.setCheckable(True)
            b.setMinimumWidth(0)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_period(k))
            sl.addWidget(b, 1)
            self._period_btns[key] = b
        root.addWidget(seg)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self._search = QLineEdit()
        self._search.setObjectName("tmSearch")
        self._search.setMinimumWidth(0)
        self._search.setPlaceholderText(i18n.t("Поиск по окнам и папкам…"))
        if self._initial_query:
            self._search.setText(self._initial_query)
        self._search.textChanged.connect(self._refresh)
        search_row.addWidget(self._search, 1)

        btn_snap = QPushButton("+ " + i18n.t("Снимок"))
        btn_snap.setObjectName("tmAccBtn")
        btn_snap.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        btn_snap.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_snap.clicked.connect(self._snapshot_now)
        search_row.addWidget(btn_snap)
        root.addLayout(search_row)

        # 4. Прокручиваемое тело карточки (снимки + топ программ + лента / поиск)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setMinimumWidth(0)
        self._scroll.setMaximumHeight(340)
        self._body = QWidget()
        self._body.setMinimumWidth(0)
        self._body.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self._body.setStyleSheet("background:transparent;")
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(0, 0, 4, 0)
        self._body_lay.setSpacing(7)
        self._scroll.setWidget(self._body)
        root.addWidget(self._scroll)

        # 5. Подвал со статусом и безопасной очисткой в 2 клика
        foot = QHBoxLayout()
        foot.setSpacing(6)
        self._status = QLabel(i18n.t("Зашифровано · без видео"))
        self._status.setObjectName("tmMuted")
        self._status.setMinimumWidth(0)
        self._status.setWordWrap(True)
        foot.addWidget(self._status, 1)

        self._btn_clear = QPushButton(i18n.t("Очистить"))
        self._btn_clear.setObjectName("tmGhost")
        self._btn_clear.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_clear.clicked.connect(self._clear_click)
        foot.addWidget(self._btn_clear)
        root.addLayout(foot)

        self._refresh()

    def _set_period(self, key):
        self._period = key
        self._refresh()

    def _bounds(self):
        now = time.time()
        dt_now = datetime.fromtimestamp(now)
        today0 = dt_now.replace(hour=0, minute=0, second=0, microsecond=0)
        if self._period == "yesterday":
            d0 = today0 - timedelta(days=1)
            return d0.timestamp(), today0.timestamp()
        if self._period == "week":
            return now - 7 * 86400, now
        return today0.timestamp(), now

    def _clear_body(self):
        while self._body_lay.count():
            it = self._body_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

    def _refresh(self):
        for k, b in self._period_btns.items():
            b.setChecked(k == self._period)
        self._clear_body()
        if self._store is None:
            return

        t0, t1 = self._bounds()
        q = self._search.text().strip()
        snaps = self._store.workday_snapshots_between(t0, t1)
        events = self._store.between(t0, t1)

        # Подсчёт KPI и топа программ
        by_app = {}
        total_sec = 0
        for s, e, proc, title in events:
            if not proc or title == "[скрыто]":
                continue
            dur = max(0, min(e, t1) - max(s, t0))
            lbl = self._tm.app_label(proc)
            by_app[lbl] = by_app.get(lbl, 0) + dur
            total_sec += dur
        for sn in snaps:
            for w in sn["windows"]:
                lbl = w.get("app") or self._tm.app_label(w.get("proc"))
                by_app.setdefault(lbl, 0)

        self._kpi_vals["snaps"].setText(str(len(snaps)))
        self._kpi_vals["apps"].setText(str(len(by_app)))
        self._kpi_vals["active"].setText(self._tm._fmt_mins(total_sec) if total_sec else "—")

        if q:
            hits = self._tm.search_timeline(self._store, q, t0=t0, t1=t1, limit=18)
            sec = QLabel(f"{i18n.t('НАЙДЕНО')} ({len(hits)})")
            sec.setObjectName("tmSec")
            self._body_lay.addWidget(sec)
            if not hits:
                empty = QLabel(i18n.t("Ничего не нашлось — попробуй другое слово или переключи на «7 дней»."))
                empty.setObjectName("tmMuted")
                empty.setWordWrap(True)
                self._body_lay.addWidget(empty)
            else:
                for h in hits:
                    self._body_lay.addWidget(self._make_item_row(
                        self._tm._fmt_day_time(h["ts"]), h["app"], h["title"],
                        folder=h.get("folder", ""), exe=h.get("exe", ""),
                    ))
            self._body_lay.addStretch(1)
            return

        # 1. Снимки рабочего стола (восстановление в 1 клик)
        sec1 = QLabel(f"{i18n.t('СНИМКИ РАБОЧЕГО СТОЛА')} ({len(snaps)})")
        sec1.setObjectName("tmSec")
        self._body_lay.addWidget(sec1)
        if not snaps:
            empty = QLabel(i18n.t("Снимков за этот период пока нет. Нажми «+ Снимок» — или просто работай, Mico сохранит их сам."))
            empty.setObjectName("tmMuted")
            empty.setWordWrap(True)
            self._body_lay.addWidget(empty)
        else:
            for sn in reversed(snaps[-6:]):
                self._body_lay.addWidget(self._make_snapshot_row(sn))

        # 2. Топ программ с полосками активности
        top_apps = [(a, sc) for a, sc in sorted(by_app.items(), key=lambda kv: -kv[1]) if sc > 0][:4]
        if top_apps:
            sec2 = QLabel(i18n.t("ГЛАВНЫЕ ПРОГРАММЫ"))
            sec2.setObjectName("tmSec")
            self._body_lay.addWidget(sec2)
            max_s = max(1, top_apps[0][1])
            for app_name, sec_v in top_apps:
                self._body_lay.addWidget(self._make_app_bar(app_name, sec_v, max_s))

        # 3. Недавние окна и документы
        grouped = []
        for s, e, proc, title in reversed(events):
            if not proc or title == "[скрыто]" or not (title or "").strip():
                continue
            lbl = self._tm.app_label(proc)
            if grouped and grouped[-1]["app"] == lbl and grouped[-1]["title"] == title:
                grouped[-1]["dur"] += max(0, e - s)
            else:
                grouped.append({"ts": e, "app": lbl, "title": title, "dur": max(0, e - s)})
            if len(grouped) >= 8:
                break
        if grouped:
            sec3 = QLabel(i18n.t("НЕДАВНИЕ ОКНА И ДОКУМЕНТЫ"))
            sec3.setObjectName("tmSec")
            self._body_lay.addWidget(sec3)
            for g in grouped:
                extra = f" · {self._tm._fmt_mins(g['dur'])}" if g["dur"] >= 60 else ""
                self._body_lay.addWidget(self._make_item_row(
                    self._tm._fmt_day_time(g["ts"]), g["app"], f"{g['title']}{extra}",
                ))

        self._body_lay.addStretch(1)

    def _make_snapshot_row(self, snap):
        row = QFrame()
        row.setObjectName("tmRow")
        row.setMinimumWidth(0)
        lay = QVBoxLayout(row)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(6)
        h = QLabel(f"{self._tm._fmt_day_time(snap['ts'])} · {_ru_windows(len(snap['windows']))}")
        h.setStyleSheet("font-size:12px;font-weight:700;")
        h.setMinimumWidth(0)
        top.addWidget(h, 1)

        btn = QPushButton(i18n.t("Восстановить"))
        btn.setObjectName("tmAccBtn")
        btn.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _=False, s=snap: self._restore(s))
        top.addWidget(btn)
        lay.addLayout(top)

        apps = []
        for w in snap["windows"]:
            a = w.get("app") or self._tm.app_label(w.get("proc"))
            if a not in apps:
                apps.append(a)
        d = QLabel(" · ".join(apps[:5]) + (f" +{len(apps) - 5}" if len(apps) > 5 else ""))
        d.setObjectName("tmMuted")
        d.setMinimumWidth(0)
        d.setWordWrap(True)
        lay.addWidget(d)
        return row

    def _make_app_bar(self, app_name, sec_v, max_s):
        row = QFrame()
        row.setObjectName("tmRow")
        lay = QVBoxLayout(row)
        lay.setContentsMargins(11, 7, 11, 8)
        lay.setSpacing(4)
        top = QHBoxLayout()
        n = QLabel(app_name)
        n.setStyleSheet("font-size:12px;font-weight:650;")
        v = QLabel(self._tm._fmt_mins(sec_v))
        v.setObjectName("tmMuted")
        top.addWidget(n, 1)
        top.addWidget(v)
        lay.addLayout(top)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(max(5, int(round(100.0 * sec_v / max_s))))
        bar.setTextVisible(False)
        lay.addWidget(bar)
        return row

    def _make_item_row(self, time_txt, app_name, detail, folder="", exe=""):
        row = QFrame()
        row.setObjectName("tmRow")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(11, 7, 11, 7)
        lay.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(2)
        h = QLabel(f"{time_txt} · {app_name}")
        h.setStyleSheet("font-size:11.5px;font-weight:650;")
        d = QLabel((detail or "")[:130] + (f"\n📁 {folder}" if folder else ""))
        d.setObjectName("tmMuted")
        d.setWordWrap(True)
        col.addWidget(h)
        col.addWidget(d)
        lay.addLayout(col, 1)

        if folder and os.path.isdir(folder):
            b = QPushButton(i18n.t("Открыть"))
            b.setObjectName("tmGhost")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=folder: self._open_target(folder=p))
            lay.addWidget(b)
        elif exe and self._tm.is_safe_to_launch(exe):
            b = QPushButton(i18n.t("Открыть"))
            b.setObjectName("tmGhost")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=exe: self._open_target(exe=p))
            lay.addWidget(b)
        return row

    def _open_target(self, folder="", exe=""):
        try:
            if folder and os.path.isdir(folder):
                os.startfile(folder)
            elif exe and self._tm.is_safe_to_launch(exe):
                subprocess.Popen([exe], close_fds=True)
        except Exception:
            pass

    def _restore(self, snap):
        _ok, msg = self._tm.restore_snapshot(snap)
        self._status.setText(msg)

    def _snapshot_now(self):
        snap = None
        if self._recorder is not None:
            snap = self._recorder.take_snapshot(force=True)
        elif self._store is not None:
            wins = self._tm.capture_workspace(self._cfg)
            if wins:
                ts = int(time.time())
                self._store.add_workday_snapshot(ts, wins)
                snap = {"ts": ts, "windows": wins}
        if snap:
            self._status.setText(i18n.t("Снимок рабочего стола сохранён ✓"))
            self._refresh()
        else:
            self._status.setText(i18n.t("Сейчас нет открытых пользовательских окон для снимка."))

    def _clear_click(self):
        if not self._clear_armed:
            self._clear_armed = True
            self._btn_clear.setText(i18n.t("Точно очистить?"))
            QTimer.singleShot(4000, self._reset_clear_btn)
            return
        self._clear_armed = False
        self._btn_clear.setText(i18n.t("Очистить"))
        if self._store is not None:
            self._store.clear_workday_snapshots()
        self._status.setText(i18n.t("Снимки рабочего дня очищены."))
        self._refresh()

    def _reset_clear_btn(self):
        if self._clear_armed:
            self._clear_armed = False
            try:
                self._btn_clear.setText(i18n.t("Очистить"))
            except RuntimeError:
                pass


# ==============================================================================
#  MICO ROUTINES — встроенная карточка суперкоманд прямо в чате Mico
# ==============================================================================

class MicoRoutineChatCard(QFrame):
    """Интерактивная карточка Mico Routines прямо в ленте чата:
    - режим 'report': итог выполнения рутины по шагам с галочками и кнопкой «Повторить»;
    - режим 'list': список всех рутин с триггерами и запуском в один клик."""

    def __init__(self, spec, accent="#FFCFA3", dark=True, parent=None):
        super().__init__(parent)
        self._spec = dict(spec or {})
        self._accent = accent or "#FFCFA3"
        self._dark = bool(dark)
        self._on_trigger = self._spec.get("on_trigger")

        pal = theme.fluent(self._dark)
        ink = theme.on_accent(self._accent)
        c = QColor(self._accent)
        soft_acc = f"rgba({c.red()},{c.green()},{c.blue()},0.15)"
        soft_bd = f"rgba({c.red()},{c.green()},{c.blue()},0.45)"

        self.setObjectName("rtChatCard")
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        self.setStyleSheet(f"""
            QFrame#rtChatCard {{
                background:{pal['card']};
                border:1px solid {pal['stroke']};
                border-radius:17px;
            }}
            QFrame#rtChatRow {{
                background:{pal['raised']};
                border:1px solid {pal['stroke']};
                border-radius:12px;
            }}
            QLabel {{ background:transparent; color:{pal['text']}; font-family:"{FONT_FAMILY}"; }}
            QLabel#rtEyebrow {{ color:{self._accent}; font-size:10px; font-weight:700; letter-spacing:1.1px; }}
            QLabel#rtTitle {{ font-size:16px; font-weight:700; }}
            QLabel#rtMuted {{ color:{pal['muted']}; font-size:11.5px; }}
            QLabel#rtBadgeOk {{
                color:#37A66B;
                background:rgba(55,166,107,0.15);
                border:1px solid rgba(55,166,107,0.38);
                border-radius:9px;
                padding:3px 9px;
                font-size:10.5px;
                font-weight:700;
            }}
            QLabel#rtBadgeWarn {{
                color:#D89A45;
                background:rgba(216,154,69,0.15);
                border:1px solid rgba(216,154,69,0.38);
                border-radius:9px;
                padding:3px 9px;
                font-size:10.5px;
                font-weight:700;
            }}
            QFrame#rtChatCard QPushButton#rtRunBtn {{
                background-color:{soft_acc};
                color:{self._accent};
                border:1px solid {soft_bd};
                border-radius:9px;
                padding:4px 10px;
                font-family:"{FONT_FAMILY}";
                font-size:11px;
                font-weight:700;
            }}
            QFrame#rtChatCard QPushButton#rtRunBtn:hover {{
                background-color:{self._accent};
                color:{ink};
                border-color:{self._accent};
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(15, 14, 15, 14)
        root.setSpacing(9)

        mode = self._spec.get("mode", "report")
        if mode == "list":
            self._build_list(root)
        else:
            self._build_report(root)

    def _build_list(self, root):
        routines = list(self._spec.get("routines") or [])
        head = QHBoxLayout()
        hcol = QVBoxLayout()
        hcol.setSpacing(2)
        eb = QLabel("MICO  /  MICO ROUTINES")
        eb.setObjectName("rtEyebrow")
        ttl = QLabel("Mico Routines")
        ttl.setObjectName("rtTitle")
        hcol.addWidget(eb)
        hcol.addWidget(ttl)
        head.addLayout(hcol, 1)
        badge = QLabel(f"{len(routines)}")
        badge.setObjectName("rtBadgeOk")
        head.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(head)

        if not routines:
            empty = QLabel(i18n.t("Пока нет включённых рутин. Настрой их в «Настройки → Действия на ПК → Mico Routines»."))
            empty.setObjectName("rtMuted")
            empty.setWordWrap(True)
            root.addWidget(empty)
            return

        for r in routines[:8]:
            row = QFrame()
            row.setObjectName("rtChatRow")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(11, 8, 11, 8)
            rl.setSpacing(8)
            col = QVBoxLayout()
            col.setSpacing(2)
            nm = QLabel(f"{r.get('name', 'Рутина')}  ·  «{r.get('trigger', '')}»")
            nm.setStyleSheet("font-size:12.5px;font-weight:700;")
            nm.setWordWrap(True)
            steps_preview = " → ".join(list(r.get("steps") or [])[:4])
            sub = QLabel(steps_preview)
            sub.setObjectName("rtMuted")
            sub.setWordWrap(True)
            col.addWidget(nm)
            col.addWidget(sub)
            rl.addLayout(col, 1)

            if callable(self._on_trigger):
                btn = QPushButton(i18n.t("Запустить"))
                btn.setObjectName("rtRunBtn")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                trig = str(r.get("trigger") or r.get("name") or "")
                btn.clicked.connect(lambda _=False, t=trig: self._on_trigger(f"рутина {t}"))
                rl.addWidget(btn)
            root.addWidget(row)

        note = QLabel(i18n.t("Напиши слово-триггер в чат или настрой свои рутины в Настройки → Действия на ПК → Mico Routines."))
        note.setObjectName("rtMuted")
        note.setWordWrap(True)
        root.addWidget(note)

    def _build_report(self, root):
        rep = dict(self._spec.get("report") or {})
        done = int(rep.get("done", 0))
        total = int(rep.get("total", 0))

        head = QHBoxLayout()
        hcol = QVBoxLayout()
        hcol.setSpacing(2)
        eb = QLabel("MICO  /  MICO ROUTINES")
        eb.setObjectName("rtEyebrow")
        ttl = QLabel(str(rep.get("name") or "Mico Routine"))
        ttl.setObjectName("rtTitle")
        hcol.addWidget(eb)
        hcol.addWidget(ttl)
        head.addLayout(hcol, 1)

        badge = QLabel(f"{done}/{total} " + (i18n.t("готово") if done == total else i18n.t("выполнено")))
        badge.setObjectName("rtBadgeOk" if done == total and total > 0 else "rtBadgeWarn")
        head.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(head)

        for item in list(rep.get("results") or []):
            row = QFrame()
            row.setObjectName("rtChatRow")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(11, 7, 11, 7)
            rl.setSpacing(9)
            ok = bool(item.get("ok"))
            dot = QLabel("OK" if ok else "!")
            dot.setFixedSize(24, 20)
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col_c = "#37A66B" if ok else "#D89A45"
            dot.setStyleSheet(f"color:#FFFFFF;background:{col_c};border-radius:10px;font-size:9.5px;font-weight:700;")
            rl.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)

            col = QVBoxLayout()
            col.setSpacing(1)
            st = QLabel(str(item.get("step") or ""))
            st.setStyleSheet("font-size:12.5px;font-weight:650;")
            st.setWordWrap(True)
            dt = QLabel(str(item.get("detail") or ""))
            dt.setObjectName("rtMuted")
            dt.setWordWrap(True)
            col.addWidget(st)
            if dt.text():
                col.addWidget(dt)
            rl.addLayout(col, 1)
            root.addWidget(row)

        if callable(self._on_trigger) and rep.get("trigger"):
            foot = QHBoxLayout()
            tr_lbl = QLabel(f"Триггер: «{rep['trigger']}»")
            tr_lbl.setObjectName("rtMuted")
            foot.addWidget(tr_lbl, 1)
            btn = QPushButton(i18n.t("Повторить"))
            btn.setObjectName("rtRunBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            trig = str(rep["trigger"])
            btn.clicked.connect(lambda _=False, t=trig: self._on_trigger(f"рутина {t}"))
            foot.addWidget(btn)
            root.addLayout(foot)
