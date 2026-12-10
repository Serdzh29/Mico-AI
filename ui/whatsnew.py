"""Окно «Что нового»: широкие читаемые карточки, прокрутка и плавное появление."""
import math

from PyQt6.QtCore import Qt, QTimer, QElapsedTimer, QPropertyAnimation, QEasingCurve, QPointF
from PyQt6.QtGui import QPainter, QGuiApplication
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
                             QGraphicsOpacityEffect, QScrollArea, QWidget, QSizePolicy)

import i18n
from ui import appicon, theme
from setup import version


def changes_since(prev):
    """Пункты изменений между prev и текущей версией (если prev неизвестна — только текущая)."""
    if not prev:
        return list(version.CHANGELOG.get(version.APP_VERSION, {}).get("changes") or [])
    out = []
    for v, entry in version.CHANGELOG.items():
        if version._vt(prev) < version._vt(v) <= version._vt(version.APP_VERSION):
            out.extend(entry.get("changes") or [])
    return out


class Mascot(QFrame):
    """Mico мягко приземляется и затем покачивается."""
    FRAME_MS = 16

    def __init__(self, accent, size=76, parent=None):
        super().__init__(parent)
        self._pix = appicon.blob_pixmap(size, accent)
        self._size = size
        self._t = 0.0
        self._clock = QElapsedTimer()
        self._clock.start()
        self.setFixedSize(size + 16, size + 22)
        self.setStyleSheet("background: transparent; border: none;")
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(self.FRAME_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self):
        self._t = self._clock.elapsed() / 1000.0
        self.update()

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if not self._timer.isActive():
            self._timer.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        k = min(1.0, self._t / 0.9)
        drop = 18 * (1.0 - k) ** 2
        calm = min(1.0, max(0.0, (self._t - 0.5) / 0.6))
        y = -drop + math.sin(self._t * 2.0) * 2.8 * calm
        x = (self.width() - self._size) / 2
        p.drawPixmap(QPointF(x, 8 + y), self._pix)
        p.end()


class WhatsNewDialog(QDialog):
    """Широкое окно: длинные заметки читаются в карточках и не сжимают окно по ширине."""
    STEP_MS = 95

    def __init__(self, changes, accent="#FFCFA3", dark=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t("Что нового в Mico AI"))
        bg = "#202020" if dark else "#f3f3f3"
        card = "#2d2d2d" if dark else "#ffffff"
        edge = "#3a3a3a" if dark else "#e2e2e2"
        ink = "#f2f2f2" if dark else "#1b1b1b"
        muted = "#a6a6a6" if dark else "#6b6b6b"
        on = theme.on_accent(accent)
        self.setStyleSheet(f"""
            QDialog {{ background:{bg}; }}
            QLabel {{ background:transparent; color:{ink}; }}
            QLabel#wnTitle {{ font-size:22px; font-weight:700; }}
            QLabel#wnSub {{ color:{muted}; font-size:13px; }}
            QLabel#wnItem {{ color:{ink}; font-size:13px; }}
            QLabel#wnDot {{ color:{accent}; font-size:12px; }}
            QFrame#wnCard {{ background:{card}; border:1px solid {edge}; border-radius:13px; }}
            QPushButton#wnOk {{ background:{accent}; color:{on}; border:1px solid {accent};
                border-radius:10px; padding:9px 24px; font-size:13px; font-weight:650; }}
            QPushButton#wnOk:hover {{ border-color:{ink}; }}
            QScrollArea#wnScroll {{ background:transparent; border:none; }}
            QScrollArea#wnScroll QWidget#wnRows {{ background:transparent; }}
        """)

        screen = QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else None
        width = min(820, available.width() - 64) if available else 760
        height = min(760, available.height() - 72) if available else 660
        width = max(540, width)
        height = max(420, height)
        self.setMinimumSize(min(560, width), min(420, height))
        self.resize(width, height)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(16)
        head.addWidget(Mascot(accent), 0, Qt.AlignmentFlag.AlignVCenter)
        titles = QVBoxLayout()
        titles.setSpacing(5)
        title = QLabel(i18n.t("Mico AI обновился до") + " " + version.display_version())
        title.setObjectName("wnTitle")
        title.setWordWrap(True)
        sub = QLabel(i18n.t("Вот что изменилось") if changes else i18n.t("Исправления и мелкие улучшения."))
        sub.setObjectName("wnSub")
        sub.setWordWrap(True)
        titles.addWidget(title)
        titles.addWidget(sub)
        head.addLayout(titles, 1)
        root.addLayout(head)

        self._rows = []
        self._scroll = QScrollArea()
        self._scroll.setObjectName("wnScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rows_widget = QWidget()
        rows_widget.setObjectName("wnRows")
        rows_layout = QVBoxLayout(rows_widget)
        rows_layout.setContentsMargins(2, 2, 8, 2)
        rows_layout.setSpacing(8)
        for text in changes or []:
            box = QFrame()
            box.setObjectName("wnCard")
            box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            row = QHBoxLayout(box)
            row.setContentsMargins(14, 11, 16, 11)
            row.setSpacing(10)
            dot = QLabel("●")
            dot.setObjectName("wnDot")
            dot.setAlignment(Qt.AlignmentFlag.AlignTop)
            item = QLabel(i18n.t(text))
            item.setObjectName("wnItem")
            item.setWordWrap(True)
            item.setTextFormat(Qt.TextFormat.PlainText)
            item.setMinimumWidth(0)
            item.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            row.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(item, 1)
            eff = QGraphicsOpacityEffect(box)
            eff.setOpacity(0.0)
            box.setGraphicsEffect(eff)
            rows_layout.addWidget(box)
            self._rows.append((box, eff))
        rows_layout.addStretch(1)
        self._scroll.setWidget(rows_widget)
        root.addWidget(self._scroll, 1)

        foot = QHBoxLayout()
        foot.addStretch(1)
        ok = QPushButton(i18n.t("Понятно"))
        ok.setObjectName("wnOk")
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.clicked.connect(self.accept)
        foot.addWidget(ok)
        root.addLayout(foot)

        self._step = 0
        self._anims = []
        self._open_anims = []
        self._reveal_timer = QTimer(self)
        self._reveal_timer.setInterval(self.STEP_MS)
        self._reveal_timer.timeout.connect(self._reveal_next)
        QTimer.singleShot(170, self._reveal_timer.start)

    def animate_open(self):
        """Мягкое появление окна: короткий fade + небольшой подъём без резкого скачка."""
        try:
            from PyQt6.QtCore import QRect
            end = self.geometry()
            start = QRect(end.x(), end.y() + 12, end.width(), end.height())
            self.setWindowOpacity(0.0)
            self.setGeometry(start)
            fade = QPropertyAnimation(self, b"windowOpacity", self)
            fade.setDuration(420)
            fade.setStartValue(0.0)
            fade.setEndValue(1.0)
            fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            slide = QPropertyAnimation(self, b"geometry", self)
            slide.setDuration(460)
            slide.setStartValue(start)
            slide.setEndValue(end)
            slide.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._open_anims = [fade, slide]
            for animation in self._open_anims:
                animation.start()
        except Exception:
            self.setWindowOpacity(1.0)

    def _reveal_next(self):
        if self._step >= len(self._rows):
            self._reveal_timer.stop()
            return
        box, effect = self._rows[self._step]
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(260)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        # Снимаем QGraphicsOpacityEffect после завершения, чтобы прокрутка и рендеринг шрифтов были идеально чёткими
        anim.finished.connect(lambda b=box: b.setGraphicsEffect(None) if b is not None else None)
        anim.start()
        self._anims.append(anim)
        self._step += 1


_OPEN = []


def show_after_update(prev, accent, dark):
    """Показывает отдельное читаемое окно «Что нового» без модального ожидания."""
    changes = changes_since(prev)
    dialog = WhatsNewDialog(changes, accent, dark)
    _OPEN.append(dialog)
    dialog.finished.connect(lambda _=0, d=dialog: _OPEN.remove(d) if d in _OPEN else None)
    dialog.setWindowOpacity(0.0)
    dialog.show()
    QTimer.singleShot(0, dialog.animate_open)
    return dialog
