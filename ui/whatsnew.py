"""Окно «Что нового» после обновления: Mico появляется с прыжком и покачиванием,
а пункты изменений открываются по очереди — как в знакомстве при первом запуске.
Также здесь живёт значок Mico с покачиванием (его использует и окно «О программе»)."""
import math

from PyQt6.QtCore import Qt, QTimer, QElapsedTimer, QPropertyAnimation, QEasingCurve, QPointF
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
                             QGraphicsOpacityEffect)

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
    """Mico, который прыгает при появлении и мягко покачивается. Движение считается по реальному времени,
    а таймер точный и обновляет кадр около 100 раз в секунду, поэтому анимация плавная."""
    FRAME_MS = 10

    def __init__(self, accent, size=92, parent=None):
        super().__init__(parent)
        self._pix = appicon.blob_pixmap(size, accent)
        self._size = size
        self._t = 0.0
        self._clock = QElapsedTimer()
        self._clock.start()
        self.setFixedSize(size + 20, size + 30)
        self.setStyleSheet("background: transparent; border: none;")
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(self.FRAME_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self):
        self._t = self._clock.elapsedTime() / 1000.0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        k = min(1.0, self._t / 0.9)                              # первые 0.9 с Mico прыгает вниз на место
        drop = 22 * (1.0 - k) ** 2                               # плавное замедление у земли, без рывка
        calm = min(1.0, max(0.0, (self._t - 0.5) / 0.6))         # покачивание плавно начинается после приземления
        y = -drop + math.sin(self._t * 2.0) * 3.5 * calm
        x = (self.width() - self._size) / 2
        p.drawPixmap(QPointF(x, 10 + y), self._pix)
        p.end()


class WhatsNewDialog(QDialog):
    """Окно «Что нового»: Mico, заголовок и карточки изменений, которые появляются по очереди."""
    STEP_MS = 260

    def __init__(self, changes, accent="#FFCFA3", dark=True, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.t("Что нового в Mico AI"))
        self.setMinimumWidth(460)
        bg = "#202020" if dark else "#f3f3f3"
        card = "#2b2b2b" if dark else "#ffffff"
        edge = "#3a3a3a" if dark else "#e2e2e2"
        ink = "#f2f2f2" if dark else "#1b1b1b"
        muted = "#9d9d9d" if dark else "#6b6b6b"
        self.setStyleSheet(f"""
            QDialog {{ background: {bg}; }}
            QLabel {{ background: transparent; }}
            QLabel#wnTitle {{ color: {ink}; font-size: 22px; font-weight: 600; }}
            QLabel#wnSub {{ color: {muted}; font-size: 13px; }}
            QLabel#wnItem {{ color: {ink}; font-size: 13px; }}
            QLabel#wnDot {{ color: {accent}; font-size: 12px; }}
            QFrame#wnCard {{ background: {card}; border: 1px solid {edge}; border-radius: 14px; }}
            QPushButton#wnOk {{ background: {accent}; color: {theme.on_accent(accent)}; border: none;
                                border-radius: 17px; padding: 9px 26px; font-size: 13px; font-weight: 600; }}
        """)
        v = QVBoxLayout(self)
        v.setContentsMargins(30, 24, 30, 22)
        v.setSpacing(10)

        v.addWidget(Mascot(accent), 0, Qt.AlignmentFlag.AlignHCenter)
        title = QLabel(i18n.t("Mico AI обновился до") + " " + version.display_version())
        title.setObjectName("wnTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        sub = QLabel(i18n.t("Вот что изменилось") if changes else i18n.t("Исправления и мелкие улучшения."))
        sub.setObjectName("wnSub")
        sub.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        v.addWidget(title)
        v.addWidget(sub)

        self._rows = []
        for text in changes or []:
            box = QFrame()
            box.setObjectName("wnCard")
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
            row.addWidget(dot)
            row.addWidget(item, 1)
            eff = QGraphicsOpacityEffect(box)
            eff.setOpacity(0.0)
            box.setGraphicsEffect(eff)
            v.addWidget(box)
            self._rows.append(eff)

        foot = QHBoxLayout()
        foot.addStretch(1)
        ok = QPushButton(i18n.t("Понятно"))
        ok.setObjectName("wnOk")
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.clicked.connect(self.accept)
        foot.addWidget(ok)
        v.addLayout(foot)

        self._step = 0
        self._anims = []
        self._reveal_timer = QTimer(self)
        self._reveal_timer.setInterval(self.STEP_MS)
        self._reveal_timer.timeout.connect(self._reveal_next)
        QTimer.singleShot(450, self._reveal_timer.start)     # сначала Mico прыгает, потом пункты

    def _reveal_next(self):
        if self._step >= len(self._rows):
            self._reveal_timer.stop()
            return
        eff = self._rows[self._step]
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(420)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        self._anims.append(anim)
        self._step += 1


_OPEN = []   # удерживаем ссылки на открытые окна, чтобы их не собрал сборщик мусора


def show_after_update(prev, accent, dark):
    """Показывает «Что нового» после обновления (без модального ожидания — Mico продолжает работать)."""
    changes = changes_since(prev)
    dlg = WhatsNewDialog(changes, accent, dark)
    _OPEN.append(dlg)
    dlg.finished.connect(lambda _=0, d=dlg: _OPEN.remove(d) if d in _OPEN else None)
    dlg.show()
    return dlg
