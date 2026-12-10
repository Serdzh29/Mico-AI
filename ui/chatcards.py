"""Структурированные карточки отчётов в основном чате Mico."""
import re

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from ui import theme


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

        # Значимые числа показываем короткими плитками, чтобы отчёт читался с первого взгляда.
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
        # Если проверок мало, не прячем их во вложенную прокрутку.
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
