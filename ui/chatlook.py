"""Внешний вид текстового чата Mico AI: навигация, поиск, сообщения и композер.
Здесь только элементы интерфейса; историю и логику ответов ведут main.py и brain.py."""
import html
import re
import math
import time
import weakref

from PyQt6.QtCore import QEasingCurve, QEvent, QObject, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QRadialGradient, QTextDocument)
from PyQt6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import i18n
from ui.richtext import rich_html  # noqa: F401  оформление ответов Mico AI
from ui import settingslook as settings_look
from ui import theme
from ui import icons as uiicons
from ui.shapes import thinking_dot_lift

PALETTE = {
    True: {"head": "#18181B", "card": "#222226", "card2": "#25252B", "user": "#2B2B32", "mico": "#18181B",
           "text": "#F5F5F7", "muted": "#9E9EA8", "stroke": "#36363F", "hover": "#2E2E36", "side": "#18181B",
           "base": "#18181B", "glow": "#1D1D22"},
    False: {"head": "#F4F5F8", "card": "#FFFFFF", "card2": "#FFFFFF", "user": "#EAECEF", "mico": "#FFFFFF",
            "text": "#18181B", "muted": "#5C5C66", "stroke": "#E2E5EC", "hover": "#EEF0F4", "side": "#F4F5F8",
            "base": "#F4F5F8", "glow": "#F7F8FB"},
}


def _rgba(hex_color, alpha):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alpha})"


def icon_ink(dark):
    """Один цвет для всех значков чата: поиск, скрепка, плюс, крестик — чтобы не было разных."""
    return PALETTE[bool(dark)]["text"]


def _mix(a, b, k):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(ca, cb))


def chat_font_family():
    """Шрифт чата: Montserrat, если он есть в системе или в assets/fonts; иначе Segoe UI Variable (есть в Windows 11)."""
    return _pick_family(["Segoe UI Variable Text", "Segoe UI"], "Segoe UI")     # системный шрифт Windows 11


def display_font_family():
    """Заголовки и «Mico AI»: тяжёлый геометрический шрифт, как у логотипа Copilot."""
    return _pick_family(["Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI"], "Segoe UI")


def _pick_family(names, fallback):
    try:
        have = set(QFontDatabase.families())
    except Exception:
        return fallback
    for n in names:
        if n in have:
            return n
    return fallback


_QSS = """
QFrame#chatHeadBar { background: transparent; border: none; }
QLabel#msgText, QLabel#chatRowTitle, QLabel#chatRowTime, QLineEdit#chatInput, QLineEdit#chatSearch,
QListWidget#results, QLabel#chatMuted, QLabel#styleLabel { font-family: "@FAM@"; }
QLabel#chatHead { color: @TEXT@; font-family: "@DISP@"; font-size: 17px; font-weight: 600; background: transparent; }
QLabel#chatMuted { color: @MUTED@; font-size: 11px; background: transparent; }
QFrame#sidebar { background: @SIDE@; border: none; border-right: 1px solid @STROKE@;
    border-top-left-radius: 22px; border-bottom-left-radius: 22px; }
QFrame#card { background: qradialgradient(cx:0.5, cy:0, radius:1.1, fx:0.5, fy:0, stop:0 @GLOW@, stop:0.45 @HEAD@, stop:1 @BASE@);
    border: 1px solid @STROKE@; border-radius: 24px; }
QLabel#profileName { color: @TEXT@; font-size: 14px; font-weight: 700; background: transparent; }
QFrame#profileCard { background: transparent; border-radius: 14px; }
QFrame#profileCard:hover { background: @HOVER@; }
QLabel#planPill { background: @ACC_T@; color: @ACCENT@; border-radius: 8px; padding: 2px 8px; font-size: 10px; font-weight: 700; }
QListWidget#results { background: @CARD@; border: 1px solid @STROKE@; border-radius: 16px; padding: 6px; outline: 0; color: @TEXT@; }
QListWidget#results::item { padding: 9px 10px; margin: 2px 0; border-radius: 10px; }
QListWidget#results::item:hover { background: @HOVER@; }
QScrollArea#chatScroll, QScrollArea#msgScroll { background: transparent; border: none; }
QWidget#chatListBox, QWidget#msgHost { background: transparent; }
QLabel#chatRowTitle { color: @TEXT@; font-size: 13px; font-weight: 600; background: transparent; }
QLabel#chatRowTime { color: @MUTED@; font-size: 11px; background: transparent; }
QLineEdit#chatSearch { background: @HEAD@; border: 1px solid @STROKE@; border-radius: 16px; padding: 7px 12px;
    color: @TEXT@; selection-background-color: @ACCENT@; }
QLineEdit#chatSearch:focus { border: 1px solid @ACCENT@; }
QFrame#bubbleMico { background: transparent; border: none; }
QFrame#bubbleUser { background: @USER@; border: none; border-top-left-radius: 20px; border-top-right-radius: 20px;
    border-bottom-left-radius: 20px; border-bottom-right-radius: 6px; }
QLabel#msgText { color: @TEXT@; font-size: 13px; background: transparent; }
QFrame#inputBox { background: @CARD2@; border: 1px solid @STROKE@; border-bottom: 2px solid @ACCENT@; border-radius: 8px; padding: 0; }
QFrame#inputStrip { background: transparent; border: none; padding: 0; }
QFrame#inputBox:focus-within { border: 1px solid @ACCENT@; }
QLabel#wordCount { color: @MUTED@; font-size: 10px; background: transparent; padding: 0 2px 0 0; }
QLineEdit#chatInput { background: transparent; border: none; color: @TEXT@; padding: 6px 2px; font-size: 13px; }
QPushButton#send { background: @ACCENT@; border: none; border-radius: 14px; min-width: 28px; max-width: 28px;
    min-height: 28px; max-height: 28px; }
QPushButton#send:hover { background: @ACC_HOVER@; }
QPushButton#send:pressed { background: @ACC_PRESS@; }
QPushButton#gateBtn { background: @ACCENT@; color: @ON_ACC@; border: none; border-radius: 21px; min-height: 42px; max-height: 42px;
    padding: 0 26px; font-size: 14px; font-weight: 600; }
QPushButton#gateBtn:hover { background: @ACC_HOVER@; }
QPushButton#gateBtn:pressed { background: @ACC_PRESS@; }
QLabel#gateText { color: @MUTED@; font-size: 12px; background: transparent; }
QPushButton#send:disabled { background: @STROKE@; }
QPushButton#micBtn { background: transparent; border: 1px solid @STROKE@; border-radius: 14px; padding: 0; }
QPushButton#micBtn:hover { background: @HOVER@; border: 1px solid @ACCENT@; }
QPushButton#micBtn:pressed { background: @STROKE@; }
QPushButton#micBtn[active="true"] { background: @ACCENT@; border: 1px solid @ACCENT@; }
QPushButton#iconBtn { background: transparent; border: none; border-radius: 12px; padding: 6px; }
QPushButton#iconBtn:hover { background: @HOVER@; }
QPushButton#iconBtn:pressed { background: @STROKE@; }
QPushButton#navBtn { background: @CARD@; border: 1px solid @STROKE@; border-radius: 14px; padding: 9px 12px;
    color: @TEXT@; text-align: left; font-weight: 600; }
QPushButton#navBtn:hover { border: 1px solid @ACCENT@; background: @HOVER@; }
QPushButton#chip { background: @CARD@; border: 1px solid @STROKE@; border-radius: 16px; padding: 7px 14px;
    color: @TEXT@; font-size: 12px; }
QPushButton#chip:hover { border: 1px solid @ACCENT@; color: @ACCENT@; }
QPushButton#avatar { background: @ACCENT@; border: none; border-radius: 17px; color: @ON_ACC@; font-weight: 700; font-size: 13px; }
QPushButton#avatar:hover { background: @ACC_HOVER@; }
QLabel#greeting { color: @TEXT@; font-family: "@DISP@"; font-size: 22px; font-weight: 600; background: transparent; }
QLabel#heroTitle { color: @TEXT@; font-family: "@DISP@"; font-size: 24px; font-weight: 600; background: transparent; }
QLabel#heroSub { color: @MUTED@; font-size: 13px; background: transparent; }
QLabel#heroHint { color: @MUTED@; font-size: 13px; font-weight: 400; background: transparent; }
QLabel#heroFoot { color: @MUTED@; font-size: 11px; background: transparent; }
QLabel#heroSep { color: @MUTED@; font-size: 11px; background: transparent; }
QPushButton#heroLink { background: transparent; border: none; color: @ACC_INK@; font-size: 11px; font-weight: 400; padding: 2px 4px; }
QPushButton#heroLink:hover { color: @TEXT@; text-decoration: underline; }
QPushButton#welcomeCard, QFrame#welcomeCard { background: @CARD@; border: 1px solid @STROKE@; border-radius: 8px; }
QFrame#welcomeCard:hover { border: 1px solid @STROKE@; background: @HOVER@; }
QLabel#welcomeText { color: @TEXT@; font-size: 13px; font-weight: 500; background: transparent; }
QWidget#blobSlot { background: transparent; border: none; }
QPushButton#modelPill { background: transparent; border: 1px solid @STROKE@; border-radius: 16px; padding: 2px 14px 2px 10px;
    color: @MUTED@; font-size: 11px; min-height: 26px; max-height: 30px; max-width: 210px; text-align: left; }
QPushButton#modelPill:hover { color: @TEXT@; border: 1px solid @ACCENT@; background: @HOVER@; }
QPushButton#modelPill::menu-indicator { image: none; width: 0; }
QFrame#styleRow { background: transparent; border: none; }
QLabel#styleLabel { color: @TEXT@; font-size: 13px; font-weight: 600; background: transparent; }
QFrame#segBar { background: @SEG@; border: none; border-radius: 8px; }
QPushButton#styleSeg { background: transparent; border: none; border-radius: 6px; padding: 0px 2px;
    min-height: 48px; max-height: 48px; color: @SEG_TEXT@; font-size: 11px; font-weight: 400; }
QPushButton#styleSeg:hover { background: @HOVER@; }
QPushButton#styleSeg:checked { background: @ACCENT@; color: @ON_ACC@; font-weight: 600; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px 0; }
QScrollBar::handle:vertical { background: @STROKE@; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: @MUTED@; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
"""


_THEME = {"dark": True}      # текущая тема чата: значки приветствия берут чёрный или белый цвет


def qss(dark, accent):
    """Стиль чата. Добавляется после стиля окна, поэтому перекрывает общие кнопки."""
    _THEME["dark"] = bool(dark)
    p = dict(PALETTE[bool(dark)])
    tokens = {
        "@ACCENT@": accent,
        "@ACC_A@": _rgba(accent, 0.46),
        "@ACC_T@": _rgba(accent, 0.18),
        "@ACC_HOVER@": _mix(accent, "#ffffff", 0.18),
        "@ACC_PRESS@": _mix(accent, "#000000", 0.12),
        "@ACC2@": _mix(accent, "#FF8FA3", 0.5), "@CARD2@": p["card2"], "@GLOW@": p["glow"], "@BASE@": p["base"],
        "@HEAD@": p["head"], "@CARD@": p["card"], "@SIDE@": p["side"], "@MICO@": p["mico"], "@USER@": p["user"],
        "@TEXT@": p["text"], "@MUTED@": p["muted"], "@STROKE@": p["stroke"], "@HOVER@": p["hover"],
        "@FAM@": chat_font_family(), "@DISP@": display_font_family(),
        "@SEG@": "#2D2D2D" if dark else "#EBEBEB", "@SEG_TEXT@": "#D6D6D6" if dark else "#424242",
        "@ON_ACC@": theme.on_accent(accent), "@ACC_INK@": settings_look.ink(accent, dark),
    }
    out = _QSS
    for k, v in tokens.items():
        out = out.replace(k, v)
    return out


# ---------- значки, которые рисуем сами (ровные линии, без шрифтов) ----------

def _pixmap(draw, color, size):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color), max(1.6, size / 11))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    draw(p, size)
    p.end()
    return pm


def menu_icon(color, size=18):
    def draw(p, s):
        for y in (0.28, 0.5, 0.72):
            p.drawLine(QPointF(s * 0.2, s * y), QPointF(s * 0.8, s * y))
    return QIcon(_pixmap(draw, color, size))


def close_icon(color, size=18):
    def draw(p, s):
        p.drawLine(QPointF(s * 0.28, s * 0.28), QPointF(s * 0.72, s * 0.72))
        p.drawLine(QPointF(s * 0.72, s * 0.28), QPointF(s * 0.28, s * 0.72))
    return QIcon(_pixmap(draw, color, size))


def plus_icon(color, size=18):
    def draw(p, s):
        p.drawLine(QPointF(s * 0.5, s * 0.22), QPointF(s * 0.5, s * 0.78))
        p.drawLine(QPointF(s * 0.22, s * 0.5), QPointF(s * 0.78, s * 0.5))
    return QIcon(_pixmap(draw, color, size))


class ChatScroll(QScrollArea):
    """Лента сообщений. Если человек сам крутит колёсиком — Mico AI перестаёт тянуть ленту вниз."""
    user_scrolled = pyqtSignal()

    def wheelEvent(self, e):
        self.user_scrolled.emit()
        super().wheelEvent(e)


class Dots(QWidget):
    """Три точки «печатает»: волной поднимаются по очереди, активная — цвета Mico AI."""

    def __init__(self, accent, muted, parent=None):
        super().__init__(parent)
        self.accent, self.muted = QColor(90, 90, 90, 210), QColor(90, 90, 90, 210)
        self.setFixedSize(46, 16)
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._step)

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)

    def _step(self):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        now = time.time()
        for i in range(3):
            lift = thinking_dot_lift(now, i)
            x = 8 + i * 14
            y = 8 - 4.5 * lift
            p.setBrush(self.accent)
            p.drawEllipse(QRectF(x - 3.2, y - 3.2, 6.4, 6.4))
        p.end()


class ThinkingPulse(QWidget):
    """«Mico думает»: дышащий шарик цвета Mico, вокруг него летят три искры со шлейфом, рядом — фраза с волной света.
    Фразы меняются плавно каждые пару секунд. Вместо прежних трёх точек."""
    PHRASES = ("Думаю…", "Подбираю слова…", "Собираю ответ…", "Проверяю детали…")
    PHRASE_SECONDS = 2.4

    def __init__(self, accent, muted, parent=None):
        super().__init__(parent)
        self.accent = QColor(accent) if QColor(accent).isValid() else QColor("#FFCFA3")
        self.ink = QColor(90, 90, 90)
        self.setFixedSize(188, 28)
        self._t0 = time.time()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self.update)

    def start(self):
        self._t0 = time.time()
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = time.time() - self._t0
        cx, cy = 15.0, self.height() / 2.0
        glow = QColor(self.accent)
        # мягкое свечение: пульсирует вместе с «дыханием» шарика
        breath = 0.5 + 0.5 * math.sin(t * 3.0)
        halo = 11.0 + 2.5 * breath
        g = QRadialGradient(QPointF(cx, cy), halo)
        glow.setAlpha(int(120 + 70 * breath))
        g.setColorAt(0.0, glow)
        glow2 = QColor(self.accent)
        glow2.setAlpha(0)
        g.setColorAt(1.0, glow2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(cx, cy), halo, halo)
        # ядро
        core = 4.4 + 1.3 * breath
        cg = QRadialGradient(QPointF(cx - 1.2, cy - 1.4), core * 1.6)
        cg.setColorAt(0.0, QColor(255, 255, 255, 235))
        cg.setColorAt(0.45, self.accent)
        cg.setColorAt(1.0, self.accent.darker(135))
        p.setBrush(cg)
        p.drawEllipse(QPointF(cx, cy), core, core)
        # три искры по орбите, у каждой шлейф из четырёх затухающих точек
        for k in range(3):
            for j in range(5):
                ang = t * 3.6 + k * 2.0944 - j * 0.28
                r = 10.5 + 1.2 * math.sin(t * 2.0 + k)
                x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r * 0.62
                c = QColor(self.accent.darker(120))
                c.setAlpha(int(230 * (1 - j / 5.0)))
                size = (2.0 - j * 0.28) * (0.85 + 0.25 * math.sin(t * 6 + k))
                p.setBrush(c)
                p.drawEllipse(QPointF(x, y), max(0.4, size), max(0.4, size))
        # фраза: плавно появляется и гаснет, по буквам проходит полоса света
        n = len(self.PHRASES)
        idx = int(t / self.PHRASE_SECONDS) % n
        ph = (t % self.PHRASE_SECONDS) / self.PHRASE_SECONDS
        fade = min(1.0, ph / 0.15, (1.0 - ph) / 0.15)
        text = i18n.t(self.PHRASES[idx])
        font = p.font()
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Medium)
        p.setFont(font)
        rect = QRectF(34, 0, self.width() - 36, self.height())
        sweep = -0.45 + ((t * 0.55) % 1.0) * 1.9          # волна полностью уходит за текст, прежде чем начнётся заново
        base = QColor(self.ink)
        hi = QColor(self.accent.darker(170))
        lg = _wave_brush(rect.left(), 120, base, hi, sweep)
        p.setOpacity(max(0.0, fade))
        p.setPen(QPen(QBrush(lg), 1))
        p.drawText(rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
        p.end()


def _star4(path, x, y, r, waist=0.22):
    """Четырёхлучевая звёздочка-искра (как в смайлике ✨)."""
    w = r * waist
    path.moveTo(x, y - r)
    path.quadTo(x + w, y - w, x + r, y)
    path.quadTo(x + w, y + w, x, y + r)
    path.quadTo(x - w, y + w, x - r, y)
    path.quadTo(x - w, y - w, x, y - r)
    path.closeSubpath()


def _g_search(p, cx, cy, c, a):
    """🔍 Лупа с толстой рукояткой и бликом на линзе."""
    p.save()
    pen = QPen(c, 1.55, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(cx - 1.5, cy - 1.5), 4.3, 4.3)
    # Блик внутри линзы
    p.setPen(QPen(c, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawArc(QRectF(cx - 4.0, cy - 4.0, 5.0, 5.0), 115 * 16, 60 * 16)
    # Выразительная ручка
    p.setPen(QPen(c, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(cx + 1.9, cy + 1.9), QPointF(cx + 5.6, cy + 5.6))
    p.restore()


def _g_globe(p, cx, cy, c, a):
    """🌐 Глобус с меридианами и параллелями."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
    p.drawEllipse(QPointF(cx, cy), 2.8, 6.0)
    p.drawLine(QPointF(cx - 5.9, cy), QPointF(cx + 5.9, cy))
    p.drawArc(QRectF(cx - 5.4, cy - 5.2, 10.8, 4.2), 205 * 16, 130 * 16)
    p.drawArc(QRectF(cx - 5.4, cy + 1.0, 10.8, 4.2), 25 * 16, 130 * 16)
    p.restore()


def _g_bolt(p, cx, cy, c, a):
    """⚡ Молния (как в смайлике)."""
    path = QPainterPath()
    path.moveTo(cx + 1.6, cy - 6.8)
    path.lineTo(cx - 4.4, cy + 0.6)
    path.lineTo(cx - 0.5, cy + 0.6)
    path.lineTo(cx - 2.0, cy + 6.8)
    path.lineTo(cx + 4.4, cy - 0.8)
    path.lineTo(cx + 0.5, cy - 0.8)
    path.closeSubpath()
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawPath(path)
    p.restore()


def _g_pen(p, cx, cy, c, a):
    """✏️ Карандаш под углом 45° с ластиком, корпусом и заточенным кончиком."""
    p.save()
    p.translate(cx, cy)
    p.rotate(45)
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    # Корпус карандаша
    p.drawRoundedRect(QRectF(-2.2, -6.5, 4.4, 9.4), 1.3, 1.3)
    # Ободок ластика сверху
    p.drawLine(QPointF(-2.0, -3.7), QPointF(2.0, -3.7))
    # Заточенный кончик
    tip = QPainterPath()
    tip.moveTo(-2.1, 2.8)
    tip.lineTo(0.0, 6.7)
    tip.lineTo(2.1, 2.8)
    p.drawPath(tip)
    # Грифель
    lead = QPainterPath()
    lead.moveTo(-0.8, 5.1)
    lead.lineTo(0.0, 6.7)
    lead.lineTo(0.8, 5.1)
    lead.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawPath(lead)
    p.restore()


def _g_brain(p, cx, cy, c, a):
    """🧠 Выразительный силуэт мозга (две полусферы с волнистыми извилинами)."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for s in (-1.0, 1.0):
        lobe = QPainterPath()
        lobe.moveTo(cx, cy - 5.2)
        lobe.cubicTo(cx + s * 3.4, cy - 6.6, cx + s * 6.0, cy - 4.4, cx + s * 5.4, cy - 1.6)
        lobe.cubicTo(cx + s * 6.9, cy - 0.4, cx + s * 6.5, cy + 2.6, cx + s * 4.5, cy + 3.4)
        lobe.cubicTo(cx + s * 4.6, cy + 5.6, cx + s * 1.6, cy + 6.4, cx, cy + 4.8)
        p.drawPath(lobe)
        # Извилина внутри полушария
        fold = QPainterPath()
        fold.moveTo(cx + s * 1.4, cy - 2.6)
        fold.quadTo(cx + s * 3.6, cy - 2.2, cx + s * 2.8, cy - 0.1)
        fold.quadTo(cx + s * 4.0, cy + 1.6, cx + s * 1.6, cy + 2.4)
        p.drawPath(fold)
    p.drawLine(QPointF(cx, cy - 4.8), QPointF(cx, cy + 4.6))
    p.restore()


def _g_book(p, cx, cy, c, a):
    """📖 Раскрытая книга с мягкими страницами и строчками текста."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for s in (-1.0, 1.0):
        pg = QPainterPath()
        pg.moveTo(cx, cy - 4.0)
        pg.quadTo(cx + s * 3.2, cy - 5.8, cx + s * 6.4, cy - 4.6)
        pg.lineTo(cx + s * 6.4, cy + 4.4)
        pg.quadTo(cx + s * 3.2, cy + 3.2, cx, cy + 5.2)
        p.drawPath(pg)
    p.drawLine(QPointF(cx, cy - 4.0), QPointF(cx, cy + 5.2))
    # Маленькие строчки на страницах
    p.setPen(QPen(c, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for dy in (-1.6, 0.8):
        p.drawLine(QPointF(cx - 4.6, cy + dy), QPointF(cx - 1.8, cy + dy + 0.4))
        p.drawLine(QPointF(cx + 1.8, cy + dy + 0.4), QPointF(cx + 4.6, cy + dy))
    p.restore()


def _g_code(p, cx, cy, c, a):
    """💻 Ноутбук со значком кода <> на экране."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(cx - 5.6, cy - 5.4, 11.2, 8.2), 1.6, 1.6)
    p.drawLine(QPointF(cx - 7.0, cy + 4.8), QPointF(cx + 7.0, cy + 4.8))
    p.drawLine(QPointF(cx - 5.2, cy + 2.8), QPointF(cx - 6.8, cy + 4.8))
    p.drawLine(QPointF(cx + 5.2, cy + 2.8), QPointF(cx + 6.8, cy + 4.8))
    # Значки < > внутри экрана
    p.setPen(QPen(c, 1.25, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawLine(QPointF(cx - 1.3, cy - 2.8), QPointF(cx - 3.2, cy - 1.3))
    p.drawLine(QPointF(cx - 3.2, cy - 1.3), QPointF(cx - 1.3, cy + 0.2))
    p.drawLine(QPointF(cx + 1.3, cy - 2.8), QPointF(cx + 3.2, cy - 1.3))
    p.drawLine(QPointF(cx + 3.2, cy - 1.3), QPointF(cx + 1.3, cy + 0.2))
    p.restore()


def _g_calc(p, cx, cy, c, a):
    """🧮 Калькулятор с экраном и аккуратной сеткой кнопок."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(cx - 5.0, cy - 6.2, 10.0, 12.4), 2.2, 2.2)
    p.drawRoundedRect(QRectF(cx - 3.3, cy - 4.5, 6.6, 2.6), 0.8, 0.8)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    for dx in (-2.4, 0.0, 2.4):
        for dy in (0.6, 3.2):
            p.drawEllipse(QPointF(cx + dx, cy + dy), 0.9, 0.9)
    p.restore()


def _g_check(p, cx, cy, c, a):
    """✅ Скруглённый квадрат с чёткой галочкой (как в смайлике)."""
    p.save()
    p.setPen(QPen(c, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(cx - 5.8, cy - 5.8, 11.6, 11.6), 3.2, 3.2)
    path = QPainterPath()
    path.moveTo(cx - 3.0, cy + 0.2)
    path.lineTo(cx - 0.8, cy + 2.6)
    path.lineTo(cx + 3.4, cy - 2.4)
    p.setPen(QPen(c, 1.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)
    p.restore()


def _g_sparkle(p, cx, cy, c, a):
    """✨ Три красивые звёздочки-искры (крупная, средняя и маленькая — точь-в-точь как смайлик ✨)."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    path = QPainterPath()
    _star4(path, cx + 1.8, cy + 1.2, 5.4, 0.23)        # главная крупная звёздочка справа-снизу
    _star4(path, cx - 3.4, cy - 3.2, 3.2, 0.24)        # средняя звёздочка слева-сверху
    _star4(path, cx - 3.9, cy + 3.6, 2.0, 0.25)        # маленькая искорка слева-снизу
    p.drawPath(path)
    p.restore()


def _g_chat(p, cx, cy, c, a):
    """💬 Облачко диалога с тремя точками внутри (как в смайлике)."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    bub = QPainterPath()
    bub.moveTo(cx - 4.4, cy - 5.2)
    bub.lineTo(cx + 4.4, cy - 5.2)
    bub.quadTo(cx + 6.4, cy - 5.2, cx + 6.4, cy - 3.2)
    bub.lineTo(cx + 6.4, cy + 1.8)
    bub.quadTo(cx + 6.4, cy + 3.8, cx + 4.4, cy + 3.8)
    bub.lineTo(cx - 1.2, cy + 3.8)
    bub.lineTo(cx - 4.4, cy + 6.2)
    bub.lineTo(cx - 3.6, cy + 3.8)
    bub.lineTo(cx - 4.4, cy + 3.8)
    bub.quadTo(cx - 6.4, cy + 3.8, cx - 6.4, cy + 1.8)
    bub.lineTo(cx - 6.4, cy - 3.2)
    bub.quadTo(cx - 6.4, cy - 5.2, cx - 4.4, cy - 5.2)
    p.drawPath(bub)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    for dx in (-2.7, 0.0, 2.7):
        p.drawEllipse(QPointF(cx + dx, cy - 0.7), 0.9, 0.9)
    p.restore()


def _g_clock(p, cx, cy, c, a):
    """🕒 Часы с аккуратным циферблатом и стрелками."""
    p.save()
    p.setPen(QPen(c, 1.45, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(cx, cy), 6.0, 6.0)
    p.drawLine(QPointF(cx, cy), QPointF(cx, cy - 3.6))
    p.drawLine(QPointF(cx, cy), QPointF(cx + 3.0, cy + 0.4))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawEllipse(QPointF(cx, cy), 1.0, 1.0)
    p.restore()


def _g_folder(p, cx, cy, c, a):
    """📁 Папка с выступающим корешком."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath()
    path.moveTo(cx - 6.2, cy - 3.8)
    path.lineTo(cx - 6.2, cy - 4.8)
    path.quadTo(cx - 6.2, cy - 5.6, cx - 5.2, cy - 5.6)
    path.lineTo(cx - 1.6, cy - 5.6)
    path.lineTo(cx - 0.2, cy - 3.8)
    path.lineTo(cx + 5.2, cy - 3.8)
    path.quadTo(cx + 6.2, cy - 3.8, cx + 6.2, cy - 2.8)
    path.lineTo(cx + 6.2, cy + 4.4)
    path.quadTo(cx + 6.2, cy + 5.4, cx + 5.2, cy + 5.4)
    path.lineTo(cx - 5.2, cy + 5.4)
    path.quadTo(cx - 6.2, cy + 5.4, cx - 6.2, cy + 4.4)
    path.closeSubpath()
    p.drawPath(path)
    p.restore()


def _g_file(p, cx, cy, c, a):
    """📄 Лист документа с загнутым уголком и строками."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    pg = QPainterPath()
    pg.moveTo(cx - 4.6, cy - 6.0)
    pg.lineTo(cx + 1.4, cy - 6.0)
    pg.lineTo(cx + 4.8, cy - 2.6)
    pg.lineTo(cx + 4.8, cy + 6.0)
    pg.lineTo(cx - 4.6, cy + 6.0)
    pg.closeSubpath()
    p.drawPath(pg)
    p.drawLine(QPointF(cx + 1.4, cy - 6.0), QPointF(cx + 1.4, cy - 2.6))
    p.drawLine(QPointF(cx + 1.4, cy - 2.6), QPointF(cx + 4.8, cy - 2.6))
    p.setPen(QPen(c, 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(cx - 2.6, cy + 0.2), QPointF(cx + 2.6, cy + 0.2))
    p.drawLine(QPointF(cx - 2.6, cy + 2.8), QPointF(cx + 1.6, cy + 2.8))
    p.restore()


def _g_download(p, cx, cy, c, a):
    """⬇️ Стрелка загрузки в лоток."""
    p.save()
    p.setPen(QPen(c, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(cx, cy - 6.2), QPointF(cx, cy + 1.6))
    path = QPainterPath()
    path.moveTo(cx - 3.4, cy - 1.6)
    path.lineTo(cx, cy + 1.9)
    path.lineTo(cx + 3.4, cy - 1.6)
    p.drawPath(path)
    tray = QPainterPath()
    tray.moveTo(cx - 6.0, cy + 2.4)
    tray.lineTo(cx - 6.0, cy + 5.8)
    tray.lineTo(cx + 6.0, cy + 5.8)
    tray.lineTo(cx + 6.0, cy + 2.4)
    p.drawPath(tray)
    p.restore()


def _g_box(p, cx, cy, c, a):
    """📦 Посылка / коробка."""
    p.save()
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    top = QPainterPath()
    top.moveTo(cx, cy - 6.4)
    top.lineTo(cx + 5.8, cy - 3.4)
    top.lineTo(cx, cy - 0.4)
    top.lineTo(cx - 5.8, cy - 3.4)
    top.closeSubpath()
    p.drawPath(top)
    p.drawLine(QPointF(cx - 5.8, cy - 3.4), QPointF(cx - 5.8, cy + 3.2))
    p.drawLine(QPointF(cx + 5.8, cy - 3.4), QPointF(cx + 5.8, cy + 3.2))
    p.drawLine(QPointF(cx, cy - 0.4), QPointF(cx, cy + 6.4))
    p.drawLine(QPointF(cx - 5.8, cy + 3.2), QPointF(cx, cy + 6.4))
    p.drawLine(QPointF(cx + 5.8, cy + 3.2), QPointF(cx, cy + 6.4))
    p.drawLine(QPointF(cx - 2.9, cy - 4.9), QPointF(cx + 2.9, cy - 1.9))
    p.restore()


def _g_rocket(p, cx, cy, c, a):
    """🚀 Ракета под углом 45° с иллюминатором и пламенем (как в смайлике)."""
    p.save()
    p.translate(cx, cy)
    p.rotate(45)
    p.setPen(QPen(c, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    body = QPainterPath()
    body.moveTo(0.0, -6.6)
    body.quadTo(3.4, -2.8, 2.4, 2.4)
    body.lineTo(-2.4, 2.4)
    body.quadTo(-3.4, -2.8, 0.0, -6.6)
    body.closeSubpath()
    p.drawPath(body)
    p.drawEllipse(QPointF(0.0, -1.8), 1.15, 1.15)
    p.drawLine(QPointF(-2.4, 0.6), QPointF(-4.6, 3.4))
    p.drawLine(QPointF(2.4, 0.6), QPointF(4.6, 3.4))
    p.drawLine(QPointF(0.0, 3.6), QPointF(0.0, 6.2))
    p.restore()


def _g_tools(p, cx, cy, c, a):
    """🔧 Гаечный ключ с открытым зевом (как в смайлике)."""
    p.save()
    p.translate(cx, cy)
    p.rotate(-45)
    p.setPen(QPen(c, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(0.0, -0.4), QPointF(0.0, 6.4))
    p.drawArc(QRectF(-3.6, -7.2, 7.2, 6.8), 145 * 16, 250 * 16)
    p.drawLine(QPointF(-2.7, -5.8), QPointF(-1.1, -3.5))
    p.drawLine(QPointF(2.7, -5.8), QPointF(1.1, -3.5))
    p.drawLine(QPointF(-1.1, -3.5), QPointF(1.1, -3.5))
    p.restore()


def _g_alert(p, cx, cy, c, a):
    """⚠️ Треугольник предупреждения с восклицательным знаком (как в смайлике)."""
    p.save()
    p.setPen(QPen(c, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    tri = QPainterPath()
    tri.moveTo(cx, cy - 6.0)
    tri.lineTo(cx + 6.2, cy + 5.2)
    tri.lineTo(cx - 6.2, cy + 5.2)
    tri.closeSubpath()
    p.drawPath(tri)
    p.drawLine(QPointF(cx, cy - 2.0), QPointF(cx, cy + 1.4))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawEllipse(QPointF(cx, cy + 3.4), 0.9, 0.9)
    p.restore()


_GLYPHS = {"search": _g_search, "globe": _g_globe, "bolt": _g_bolt, "pen": _g_pen, "brain": _g_brain,
           "book": _g_book, "code": _g_code, "calc": _g_calc, "check": _g_check, "sparkle": _g_sparkle,
           "chat": _g_chat, "clock": _g_clock, "folder": _g_folder, "file": _g_file,
           "download": _g_download, "box": _g_box, "rocket": _g_rocket, "tools": _g_tools, "alert": _g_alert}


def draw_glyph(p, kind, cx, cy, color, accent=None):
    """Рисует значок шага (из _GLYPHS) текущим пером; нужен окну агента и другим спискам этапов."""
    (_GLYPHS.get(kind) or _g_brain)(p, cx, cy, color, accent or color)


def wave_stops(sweep, lobe=0.25, samples=11):
    """Точки волны света для градиента: (позиция 0..1, доля подсветки 0..1).

    Раньше границы градиента обрезали блик: он прижимался к краю и резко пропадал.
    Теперь каждая точка считается плавно; при sweep вне [-0.45, 1.45] волна целиком за текстом."""
    return [(i / (samples - 1), max(0.0, 1.0 - abs(i / (samples - 1) - sweep) / lobe)) for i in range(samples)]


def _wave_brush(x0, width, base, hi, sweep):
    """Кисть для текста: базовый цвет с плавно проходящей подсветкой."""
    lg = QLinearGradient(x0, 0, x0 + width, 0)
    for x, w in wave_stops(sweep):
        lg.setColorAt(x, QColor(round(base.red() + (hi.red() - base.red()) * w),
                                round(base.green() + (hi.green() - base.green()) * w),
                                round(base.blue() + (hi.blue() - base.blue()) * w)))
    return lg


class ThinkingSteps(QWidget):
    """«Mico думает» в виде живого списка шагов: шаги появляются один за другим (значок, текст, тонкая линия-соединитель),
    последний шаг мерцает волной света, пройденные тускнеют; внизу — переливающийся шар цвета Mico.
    Список шагов можно задать: set_steps([("search", "Читаю вопрос"), ...]); значки: search, globe, bolt, pen, brain."""
    DEFAULT = (("search", "Читаю вопрос"), ("brain", "Вспоминаю наш разговор"), ("bolt", "Подбираю лучший ответ"), ("pen", "Формулирую ответ"))
    ROW = 30
    STEP_SECONDS = 1.5

    def __init__(self, accent, muted, parent=None):
        super().__init__(parent)
        self.accent = QColor(accent) if QColor(accent).isValid() else QColor("#FFCFA3")
        self.muted = QColor(muted) if QColor(muted).isValid() else QColor(120, 120, 130)
        self.ink = self.muted.lighter(150) if self.muted.lightness() > 128 else self.muted.darker(160)
        self.steps = list(self.DEFAULT)
        self._t0 = time.time()
        self._rows = 0
        self.setFixedWidth(300)
        self.setFixedHeight(self.ROW * 2)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def set_steps(self, steps):
        self.steps = [(str(i), str(t)) for i, t in steps] or list(self.DEFAULT)
        self._t0 = time.time()
        self._rows = 0

    def start(self):
        self._t0 = time.time()
        self._rows = 0
        self._tick()
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)

    def _visible(self, t):
        return min(len(self.steps), 1 + int(max(0.0, t - 0.2) / self.STEP_SECONDS))

    def _tick(self):
        n = self._visible(time.time() - self._t0)
        if n != self._rows:
            self._rows = n
            self.setFixedHeight(self.ROW * (n + 1) + 6)       # место под шаги и шар внизу
        self.update()

    def _icon(self, p, kind, cx, cy, color):
        """Значок шага: мягкая плашка в цвет Mico и рисунок поверх (новые значки из _GLYPHS)."""
        tile = QColor(self.accent)
        tile.setAlpha(52)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(tile)
        p.drawRoundedRect(QRectF(cx - 10.5, cy - 10.5, 21, 21), 7, 7)
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        (_GLYPHS.get(kind) or _g_brain)(p, cx, cy, color, self.accent)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        t = time.time() - self._t0
        n = self._visible(t)
        font = p.font()
        font.setPixelSize(13)
        p.setFont(font)
        cx = 16.0
        for i in range(n):
            born = 0.2 + i * self.STEP_SECONDS if i else 0.0
            k = min(1.0, max(0.0, (t - born) / 0.45))
            ease = 1 - (1 - k) ** 3
            y = 4 + i * self.ROW + (1 - ease) * 8
            cy = y + self.ROW / 2.0 - 3
            active = i == n - 1
            col = QColor(self.ink if active else self.muted)
            p.setOpacity(ease if active else ease * 0.75)
            if i < n - 1:                                    # линия-соединитель тянется вниз к следующему шагу
                nk = min(1.0, max(0.0, (t - (0.2 + (i + 1) * self.STEP_SECONDS)) / 0.45))
                p.setPen(QPen(QColor(self.muted.red(), self.muted.green(), self.muted.blue(), 110), 1))
                p.drawLine(QPointF(cx, cy + 10), QPointF(cx, cy + 10 + (self.ROW - 20 + 6) * (1 - (1 - nk) ** 3)))
            self._icon(p, self.steps[i][0], cx, cy, col)
            text = i18n.t(self.steps[i][1])
            rect = QRectF(38, y, self.width() - 40, self.ROW - 6)
            if active:                                       # волна света по тексту активного шага
                sweep = -0.45 + ((t * 0.7) % 1.0) * 1.9
                lg = _wave_brush(rect.left(), 170, col, QColor(self.accent.darker(150)), sweep)
                p.setPen(QPen(QBrush(lg), 1))
            else:
                p.setPen(col)
            dots = "." * (int(t * 2.5) % 4) if active and i == len(self.steps) - 1 else ""
            p.drawText(rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text.rstrip("…") + dots if dots else text)
        # шар внизу: дышит и переливается цветом Mico
        p.setOpacity(1.0)
        oy = 4 + n * self.ROW + self.ROW / 2.0 - 3
        breath = 0.5 + 0.5 * math.sin(t * 3.0)
        r = 5.5 + 1.0 * breath
        halo = QRadialGradient(QPointF(cx, oy), r * 2.4)
        h0 = QColor(self.accent)
        h0.setAlpha(int(90 + 70 * breath))
        h1 = QColor(self.accent)
        h1.setAlpha(0)
        halo.setColorAt(0.0, h0)
        halo.setColorAt(1.0, h1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, oy), r * 2.4, r * 2.4)
        hx, hy = math.cos(t * 2.2) * 1.8, math.sin(t * 2.2) * 1.8     # блик ходит по шару
        orb = QRadialGradient(QPointF(cx - 1.5 + hx, oy - 1.8 + hy), r * 1.7)
        orb.setColorAt(0.0, QColor(255, 255, 255, 235))
        orb.setColorAt(0.5, self.accent)
        orb.setColorAt(1.0, self.accent.darker(170))
        p.setBrush(orb)
        p.drawEllipse(QPointF(cx, oy), r, r)
        p.end()


class MicoIcon(QWidget):
    """Компактный Mico для чата: один общий таймер (~30 FPS) на все значки и перерисовка только видимых в окне."""
    _INSTANCES = weakref.WeakSet()
    _SHARED_TIMER = None
    _SHARED_LAST = 0.0

    @classmethod
    def _ensure_timer(cls):
        if cls._SHARED_TIMER is None:
            t = QTimer()
            t.setInterval(33)
            t.setTimerType(Qt.TimerType.CoarseTimer)
            t.timeout.connect(cls._shared_tick)
            cls._SHARED_TIMER = t
        if not cls._SHARED_TIMER.isActive():
            cls._SHARED_LAST = time.monotonic()
            cls._SHARED_TIMER.start()

    @classmethod
    def _shared_tick(cls):
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - (cls._SHARED_LAST or now - 0.033)))
        cls._SHARED_LAST = now
        try:
            from ui import motion
            if motion.busy():
                return
        except Exception:
            pass
        alive_vis = 0
        for w in list(cls._INSTANCES):
            try:
                if not w.isVisible():
                    continue
                alive_vis += 1
                w._phase += dt * 4.5
                if not w.visibleRegion().isEmpty():
                    w.update()
            except RuntimeError:
                cls._INSTANCES.discard(w)
        if alive_vis == 0 and cls._SHARED_TIMER is not None:
            cls._SHARED_TIMER.stop()

    def __init__(self, size=22, accent=None, parent=None):
        super().__init__(parent)
        self._size, self._accent, self._phase = size, accent or "#FFCFA3", 0.0
        self._sad = False                      # грустный Mico: когда функция недоступна
        self.setFixedSize(size, size)

    def showEvent(self, e):
        MicoIcon._INSTANCES.add(self)
        MicoIcon._ensure_timer()
        super().showEvent(e)

    def hideEvent(self, e):
        MicoIcon._INSTANCES.discard(self)
        super().hideEvent(e)

    def set_accent(self, accent):
        self._accent = accent or self._accent
        self.update()

    def set_sad(self, on):
        """Грустный Mico: опущенные уголки рта и вялое покачивание (для недоступных функций)."""
        self._sad = bool(on)
        self.update()

    def set_size(self, size):
        """Другой размер портрета (например, под шапку боковой панели) без пересоздания виджета."""
        self._size = size
        self.setFixedSize(size, size)
        self.update()

    def paintEvent(self, _):
        """Компактная версия нижнего Mico: цветное тело, щёки и дружелюбное лицо вместо грустного значка."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        s = self._size
        bob = math.sin(self._phase) * max(0.55, s * 0.025)
        tilt = math.sin(self._phase * 0.52) * 2.0
        p.translate(self.width() / 2, self.height() / 2 + bob)
        p.rotate(tilt)
        p.translate(-self.width() / 2, -self.height() / 2)
        r = QRectF(1.5, 2, self.width() - 3, self.height() - 4)
        path = QPainterPath()
        path.moveTo(r.left() + r.width() * 0.50, r.top())
        path.cubicTo(r.left() + r.width() * 0.77, r.top() - s * 0.03, r.right() + s * 0.02, r.top() + r.height() * 0.22,
                     r.right() - s * 0.02, r.top() + r.height() * 0.52)
        path.cubicTo(r.right() - s * 0.01, r.bottom() - r.height() * 0.16, r.left() + r.width() * 0.75, r.bottom() + s * 0.02,
                     r.left() + r.width() * 0.49, r.bottom())
        path.cubicTo(r.left() + r.width() * 0.22, r.bottom() + s * 0.01, r.left() - s * 0.03, r.bottom() - r.height() * 0.19,
                     r.left(), r.top() + r.height() * 0.49)
        path.cubicTo(r.left() + s * 0.01, r.top() + r.height() * 0.20, r.left() + r.width() * 0.24, r.top() - s * 0.04,
                     r.left() + r.width() * 0.50, r.top())
        color = QColor(self._accent or "#79B5FF")
        gradient = QLinearGradient(r.topLeft(), r.bottomRight())
        gradient.setColorAt(0.0, color.lighter(125))
        gradient.setColorAt(0.53, color)
        gradient.setColorAt(1.0, color.darker(112))
        p.setPen(QPen(color.lighter(150), max(1.0, s * 0.045)))
        p.setBrush(gradient)
        p.drawPath(path)
        highlight = QColor("#FFFFFF")
        highlight.setAlpha(72)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(highlight)
        p.drawEllipse(QRectF(r.left() + s * 0.14, r.top() + s * 0.12, r.width() * 0.38, r.height() * 0.22))
        face = QColor("#22242B")
        eye = max(1.1, s * 0.06)
        cy = r.center().y() - s * 0.035
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(face)
        blink = 0.22 if math.sin(self._phase * 0.38) > 0.992 else 1.0
        for x in (r.center().x() - s * 0.18, r.center().x() + s * 0.18):
            p.drawEllipse(QRectF(x - eye, cy - eye * blink, eye * 2, eye * 2.35 * blink))
        blush = QColor("#FF9B8D")
        blush.setAlpha(105)
        p.setBrush(blush)
        p.drawEllipse(QRectF(r.center().x() - s * 0.31, cy + s * 0.16, s * 0.13, s * 0.07))
        p.drawEllipse(QRectF(r.center().x() + s * 0.18, cy + s * 0.16, s * 0.13, s * 0.07))
        p.setPen(QPen(face, max(1.0, s * 0.042), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        mouth_y = r.center().y() + s * 0.17
        if self._sad:                                      # грустный рот: дуга вверх, а не улыбка
            p.drawArc(QRectF(r.center().x() - s * 0.12, mouth_y + s * 0.02, s * 0.24, s * 0.14), 20 * 16, 140 * 16)
        else:
            p.drawArc(QRectF(r.center().x() - s * 0.12, mouth_y - s * 0.07, s * 0.24, s * 0.14), 200 * 16, 140 * 16)
        p.end()


_LIST_START = re.compile(r"^(\s*([-•*–]|\d+[.)]|#+)\s|[^\wА-Яа-яЁё\s\"«(])")


def reflow(text):
    """Переносы строк модели внутри абзаца склеиваем: текст переносится по ширине пузыря, а не по её строкам.
    Пустая строка — новый абзац; строка-пункт списка (- , 1., эмодзи, символ) остаётся с новой строки."""
    out = []
    for para in str(text or "").split("\n\n"):
        acc = ""
        for line in para.split("\n"):
            line = line.rstrip()
            if not line.strip():
                continue
            if acc and not _LIST_START.match(line):
                acc = acc.rstrip() + " " + line.lstrip()
            else:
                acc = (acc + "\n" + line) if acc else line
        if acc:
            out.append(acc)
    return "\n\n".join(out)


class MessageRow(QWidget):
    """Одна реплика: ответ Mico слева, вопрос пользователя справа."""
    link = pyqtSignal(object)

    def __init__(self, role, body_html="", parent=None, accent=None):
        super().__init__(parent)
        self.role = role
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.bubble = QFrame()
        self.bubble.setObjectName("bubbleMico" if role == "mico" else "bubbleUser")
        self.bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        bl = QVBoxLayout(self.bubble)
        bl.setContentsMargins(14, 10, 14, 11)
        self.label = QLabel()
        self.label.setObjectName("msgText")
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setWordWrap(True)
        self.label.setOpenExternalLinks(False)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.label.linkActivated.connect(lambda u: self.link.emit(QUrl(u)))
        self.label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self._w, self._image = 0, False
        self._refit_timer = QTimer(self)
        self._refit_timer.setSingleShot(True)
        self._refit_timer.setInterval(32)
        self._refit_timer.timeout.connect(self._refit)
        self.label.setText(body_html)
        _set = self.label.setText
        # Каждый новый текст (живой ответ, печать по буквам) — пересчитываем размер пузыря,
        # объединяя частые обновления в один пересчёт, чтобы потоковая печать не тормозила.
        def _set_and_fit(t):
            _set(t)
            if self._w and not self._refit_timer.isActive():
                self._refit()
                self._refit_timer.start()
            elif self._w:
                self._refit_timer.start()
        self.label.setText = _set_and_fit
        bl.addWidget(self.label)
        if role == "mico":
            row.addWidget(self.bubble, 0, Qt.AlignmentFlag.AlignLeft)
            row.addStretch(1)
        else:
            row.addStretch(1)
            row.addWidget(self.bubble, 0)

    def fit(self, width):
        """Пузырь не шире ~80% ленты: длинный текст переносится, а не растягивает окно."""
        if not width or width < 120:                     # окно ещё не разложено: ширина 0 давала пузырь нулевой высоты
            width = 360
        self._w = width
        bubble_width = max(160, int(width * 0.84))
        self.bubble.setMaximumWidth(bubble_width)
        self.label.setMaximumWidth(max(80, bubble_width - 28))
        self._refit()

    def _refit(self):
        """Ширина пузыря — по тексту (не шире 84% ленты), высота — точно под перенесённые строки."""
        if self._image or not self._w:
            return
        max_label = max(80, max(160, int(self._w * 0.84)) - 28)
        self.label.ensurePolished()
        doc = QTextDocument()
        doc.setDefaultFont(self.label.font())
        doc.setDocumentMargin(0)
        doc.setHtml(self.label.text() or " ")
        w = max(24, min(max_label, int(math.ceil(doc.idealWidth())) + 4))
        self.label.setFixedWidth(w)
        h = self.label.heightForWidth(w)
        if h <= 0:
            doc.setTextWidth(w)
            h = int(math.ceil(doc.size().height()))
        self.label.setFixedHeight(max(h, self.label.fontMetrics().height()))
        self.label.updateGeometry()
        self.bubble.updateGeometry()
        self.updateGeometry()

    def set_image(self, path):
        pm = QPixmap(path)
        if not pm.isNull():
            self._image = True
            self.label.setMinimumSize(0, 0)
            self.label.setMaximumSize(16777215, 16777215)
            self.label.setPixmap(pm.scaledToWidth(260, Qt.TransformationMode.SmoothTransformation))


class TypingRow(QWidget):
    """Mico AI думает: пузырь с живой анимацией (шарик, искры и меняющаяся фраза) до готового ответа."""

    def __init__(self, accent, muted, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.dots = ThinkingSteps(accent, muted)       # имя dots оставлено для старого кода: start()/stop() те же
        row.addWidget(self.dots, 0)                    # без пузыря: список шагов лежит прямо в ленте, как в примере
        row.addStretch(1)

    def set_steps(self, steps):
        """Шаги раздумья под этот запрос (assist/thinking.py). Задаются до show_typing(True)."""
        self.dots.set_steps(steps)

    def show_typing(self, on):
        self.setVisible(on)
        (self.dots.start if on else self.dots.stop)()


class ProfileCard(QFrame):
    """Профиль внизу бокового меню: аватар, имя и тариф. Нажимается целиком — и аватар, и имя."""
    clicked = pyqtSignal()

    def __init__(self, accent, parent=None):
        super().__init__(parent)
        self.setObjectName("profileCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Изменить профиль: имя и что Mico AI должен знать")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)
        self.avatar = AvatarButton()
        self.avatar.setFixedSize(40, 40)
        self.avatar.set_accent(accent)
        self.avatar.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)   # клик по аватару = клик по карточке
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        self.name = QLabel()
        self.name.setObjectName("profileName")
        self.plan = QLabel()
        self.plan.setObjectName("planPill")
        self.plan.setAlignment(Qt.AlignmentFlag.AlignCenter)
        plan_row = QHBoxLayout()
        plan_row.setContentsMargins(0, 0, 0, 0)
        plan_row.addWidget(self.plan, 0, Qt.AlignmentFlag.AlignLeft)
        plan_row.addStretch(1)
        col.addWidget(self.name)
        col.addLayout(plan_row)
        lay.addWidget(self.avatar, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(col, 1)

    def set_theme(self, accent, dark):
        """Обновляет цвет подсветки активного чата в боковой панели под выбранный цвет Mico и тему."""
        self._accent = accent
        self._dark = bool(dark)
        self._ink = icon_ink(dark)
        if getattr(self, "_new_btn", None) is not None:
            self._new_btn.setIcon(plus_icon(self._ink, 16))
        for row in self._rows:
            row.set_theme(accent, dark)

    def set_profile(self, name, plan="Pro"):
        shown = " ".join(str(name or "").split()) or "Пользователь"
        self.name.setText(shown)
        self.plan.setText(plan)
        self.avatar.set_name(name)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


def _lerp(a, b, k):
    """Цвет между a и b: k=0 — a, k=1 — b. Сплошной, без прозрачности."""
    k = max(0.0, min(1.0, float(k)))
    return QColor(round(a.red() + (b.red() - a.red()) * k),
                  round(a.green() + (b.green() - a.green()) * k),
                  round(a.blue() + (b.blue() - a.blue()) * k))


class ChatRow(QFrame):
    """Строка чата в боковом меню. У открытого чата подсветка плавно разгорается, а слева появляется полоска цвета Mico."""
    clicked = pyqtSignal(int)

    def __init__(self, cid, title, when, accent, dark, parent=None):
        super().__init__(parent)
        pal = PALETTE[bool(dark)]
        self.cid = int(cid)
        self._side = QColor(pal["side"])
        self._hover_c = QColor(pal["hover"])
        self._sel_c = _lerp(QColor(pal["side"]), QColor(accent), 0.22 if dark else 0.28)
        self._bar_c = QColor(accent)
        self._hl = 0.0                     # 0 — не открыт, 1 — открыт (анимируется)
        self._hov = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(56)                       # высота растёт, если название длинное: оно не обрезается
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 8, 10, 8)
        lay.setSpacing(2)
        self.title = QLabel(title)
        self.title.setObjectName("chatRowTitle")
        self.title.setWordWrap(True)                    # полное название: переносим на новую строку
        self.title.setToolTip(title)
        self.title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.when = QLabel(when)
        self.when.setObjectName("chatRowTime")
        self.when.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(self.title)
        lay.addWidget(self.when)
        self._anim = QPropertyAnimation(self, b"hl", self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def set_theme(self, accent, dark):
        """Обновляет цвета подсветки и акцентной полоски при смене цвета Mico или темы."""
        pal = PALETTE[bool(dark)]
        self._side = QColor(pal["side"])
        self._hover_c = QColor(pal["hover"])
        self._sel_c = _lerp(QColor(pal["side"]), QColor(accent), 0.22 if dark else 0.28)
        self._bar_c = QColor(accent)
        self.update()

    def get_hl(self):
        return self._hl

    def set_hl(self, v):
        self._hl = float(v)
        self.update()

    hl = pyqtProperty(float, fget=get_hl, fset=set_hl)

    def set_selected(self, on, animate=True):
        """Открыт этот чат или нет. animate — плавно (при клике), иначе сразу (при обновлении списка)."""
        target = 1.0 if on else 0.0
        self._anim.stop()
        if not animate:
            self.set_hl(target)
            return
        self._anim.setStartValue(self._hl)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, e):
        self._hov = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hov = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.cid)
        super().mousePressEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        r = QRectF(self.rect()).adjusted(4, 2, -4, -2)
        base = _lerp(self._side, self._hover_c, 0.6 if self._hov else 0.0)
        p.setBrush(_lerp(base, self._sel_c, self._hl))
        p.drawRoundedRect(r, 10, 10)
        if self._hl > 0.001:                                   # полоска слева: вырастает вместе с подсветкой
            h = (r.height() - 18) * self._hl
            cy = r.center().y()
            p.setBrush(self._bar_c)
            p.drawRoundedRect(QRectF(r.left() + 2, cy - h / 2, 3, h), 1.5, 1.5)
        p.end()


class Sidebar(QFrame):
    """Боковое меню: недавние чаты и создание нового чата без настроек профиля."""
    open_chat = pyqtSignal(int)
    new_chat = pyqtSignal()

    def __init__(self, accent, parent=None, dark=True):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self._accent = accent
        self._dark = dark
        self._ink = icon_ink(dark)
        self._rows = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 14, 12, 12)
        lay.setSpacing(10)
        title = QLabel(i18n.t("Недавние чаты"))
        title.setObjectName("chatMuted")
        lay.addWidget(title)
        new_b = QPushButton(i18n.t("Новый чат"))
        new_b.setObjectName("navBtn")
        new_b.setIcon(plus_icon(self._ink, 16))
        new_b.setIconSize(QSize(16, 16))
        new_b.setCursor(Qt.CursorShape.PointingHandCursor)
        new_b.clicked.connect(self.new_chat.emit)
        self._new_btn = new_b
        lay.addWidget(new_b)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("chatScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_box = QWidget()
        self.list_box.setObjectName("chatListBox")
        self.list_lay = QVBoxLayout(self.list_box)
        self.list_lay.setContentsMargins(0, 0, 0, 0)
        self.list_lay.setSpacing(2)
        self.list_lay.addStretch(1)
        self.scroll.setWidget(self.list_box)
        lay.addWidget(self.scroll, 1)
        self.empty = QLabel(i18n.t("Пока нет чатов. Напиши Mico AI первое сообщение."))
        self.empty.setObjectName("chatMuted")
        self.empty.setWordWrap(True)
        lay.addWidget(self.empty)
        self.empty.hide()
    def set_theme(self, accent, dark):
        """Обновляет цвет подсветки активного чата в боковой панели под выбранный цвет Mico и тему."""
        self._accent = accent
        self._dark = bool(dark)
        self._ink = icon_ink(dark)
        if getattr(self, "_new_btn", None) is not None:
            self._new_btn.setIcon(plus_icon(self._ink, 16))
        for row in self._rows:
            row.set_theme(accent, dark)

    def set_profile(self, name, plan="Pro"):
        """Оставлено для совместимости: профиль теперь на отдельной странице настроек."""
        return

    def set_chats(self, items, current_id):
        """items: [(id, название, время последнего сообщения)] — новые сверху. Открытый чат подсвечен."""
        import time as _t
        for row in self._rows:
            self.list_lay.removeWidget(row)
            row.deleteLater()
        self._rows = []
        for cid, title, upd in items:
            row = ChatRow(cid, title, _t.strftime("%d.%m %H:%M", _t.localtime(upd)), self._accent, self._dark)
            row.clicked.connect(self._pick)
            row.set_selected(int(cid) == current_id, animate=False)
            self.list_lay.insertWidget(self.list_lay.count() - 1, row)
            self._rows.append(row)
        self.empty.setVisible(not items)

    def _pick(self, cid):
        """Клик по чату: подсветка плавно переходит на него, чат открывается."""
        for row in self._rows:
            row.set_selected(row.cid == cid, animate=True)
        self.open_chat.emit(cid)


def snippet(text, needle, width=56):
    """Кусок текста вокруг найденного слова — чтобы в результатах было видно, где оно."""
    low = text.lower().replace("ё", "е")
    nlow = needle.lower().replace("ё", "е")
    i = low.find(nlow)
    if i < 0:
        return text[:width]
    a = max(0, i - width // 2)
    b = min(len(text), i + len(nlow) + width // 2)
    return ("…" if a > 0 else "") + text[a:b].replace("\n", " ") + ("…" if b < len(text) else "")


def result_item(title, text, needle, cid, rid):
    it = QListWidgetItem(f"{title}\n{snippet(text, needle)}")
    it.setData(Qt.ItemDataRole.UserRole, (int(cid), int(rid)))
    return it


def scroll_to_bottom(scroll, animate=True):
    """Плавно вниз. Пока ответ печатается, кусок за куском, лента не прыгает: если она уже едет вниз,
    новая цель просто переназначается от текущего места. Раньше без анимации позиция ставилась сразу."""
    sb = scroll.verticalScrollBar()
    running = getattr(scroll, "_bottom_anim", None)
    if running is not None and running.state() == QPropertyAnimation.State.Running:
        running.stop()
    a = QPropertyAnimation(sb, b"value", scroll)
    a.setDuration(260 if animate else 420)
    a.setStartValue(sb.value())
    a.setEndValue(sb.maximum())
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    scroll._bottom_anim = a
    a.start()
    return a


# ---------- профиль: аватар, приветствие, окно «о себе» ----------

def user_title(name):
    """У пустого чата нет текстового приветствия: Mico показывает это анимацией."""
    return ""


class AvatarButton(QPushButton):
    """Аватар пользователя: круг в цвете Mico AI с первой буквой имени. Нажмёшь — откроется окно «о себе»."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Мой профиль: имя и что Mico AI должен обо мне знать")
        self._accent = "#FFCFA3"
        self._letter = "П"

    def set_accent(self, color):
        self._accent = color or self._accent
        self.update()

    def set_name(self, name):
        name = " ".join(str(name or "").split())
        self._letter = name[0].upper() if name else "П"
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._accent))
        p.drawEllipse(QRectF(1, 1, self.width() - 2, self.height() - 2))
        if self._letter:
            p.setPen(QColor("#1a1a1a"))
            f = p.font()
            f.setBold(True)
            f.setPointSizeF(max(8.0, self.height() * 0.38))
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._letter)
        else:
            # Не тонируем и не уменьшаем логотип слишком сильно: должны оставаться видны глаза и улыбка Mico.
            size = max(34, int(self.height() * 0.86))
            pm = settings_look.logo_pixmap(size)
            p.drawPixmap(int((self.width() - pm.width()) / 2), int((self.height() - pm.height()) / 2), pm)
        p.end()


# какая карточка с каким значком: подбираем ближайший по смыслу, как у карточек Copilot
CARD_ICONS = {"screenshot": "screen", "recap": "history", "open": "app", "site": "globe",
              "settings": "general", "can": "chat", "timer": "timer", "remind": "bell", "alarm": "bell",
              "vol_up": "speaker", "vol_down": "speaker", "mute": "speaker", "bright_up": "sun",
              "bright_down": "sun", "next": "play", "prev": "play", "pause": "play", "lock": "lock",
              "sleep": "moon", "minimize": "resize", "desktop": "layers", "dark": "moon", "light": "sun",
              "battery": "battery", "cpu": "chip", "disk": "disk", "updates": "download", "dns": "globe",
              "tasks": "pulse"}


def action_icon(name, color, size=30):
    """Значок действия: минималистичный чёрно-белый линейный глиф, без цветной подложки."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    g = int(size * 0.62)                                   # лёгкий глиф с воздухом вокруг, тонкая линия
    glyph = uiicons.icon(name, color, g, width=1.35).pixmap(g, g)
    p.drawPixmap((size - g) // 2, (size - g) // 2, glyph)
    p.end()
    return QIcon(pm)


class WelcomeCard(QFrame):
    """Кнопка действия на пустом экране: одно нажатие — Mico сразу выполняет команду.
    Текст переносится по ширине — карточки одинаковые и в узкой панели."""

    clicked = pyqtSignal()

    def __init__(self, label, phrase, icon=None, parent=None):
        super().__init__(parent)
        self.phrase = phrase
        self.setObjectName("welcomeCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(phrase.strip())
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(10)
        if icon is not None:
            ic = QLabel()
            ic.setPixmap(icon.pixmap(30, 30))
            ic.setFixedSize(30, 30)
            ic.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            row.addWidget(ic, 0, Qt.AlignmentFlag.AlignVCenter)
        text = QLabel(label)
        text.setObjectName("welcomeText")
        text.setWordWrap(True)
        text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(text, 1)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


_STYLE_LISTENERS = []


def register_style_listener(fn):
    if fn not in _STYLE_LISTENERS:
        _STYLE_LISTENERS.append(fn)


def unregister_style_listener(fn):
    try:
        _STYLE_LISTENERS.remove(fn)
    except ValueError:
        pass


def refresh_all_styles():
    """Синхронизирует кнопки «Стиль общения» во всех открытых чатах и окне настроек."""
    alive = []
    for fn in list(_STYLE_LISTENERS):
        try:
            fn()
            alive.append(fn)
        except RuntimeError:
            pass
        except Exception:
            alive.append(fn)
    _STYLE_LISTENERS[:] = alive


class SegFit(QObject):
    """Все кнопки переключателя стиля одной ширины, как в Copilot: полоса делится поровну при каждом изменении размера.
    Размер подписи подбирается по реальной ширине текста (самая длинная строка, «сбалансированный», должна влезть целиком):
    раньше размер шрифта задавался через setFont, но стиль окна (font-size в QSS) его перебивал, и слово обрезалось."""

    MAX_PX, MIN_PX = 13, 8

    def __init__(self, bar, buttons):
        super().__init__(bar)
        self._bar, self._buttons = bar, buttons
        bar.installEventFilter(self)

    @staticmethod
    def fit_px(texts, avail, bold=True, family=None):
        """Наибольший размер шрифта (px), при котором самая длинная строка из texts занимает не больше avail."""
        from PyQt6.QtGui import QFont, QFontMetrics
        lines = [ln for t in texts for ln in str(t).split("\n")]
        for px in range(SegFit.MAX_PX, SegFit.MIN_PX - 1, -1):
            f = QFont(family) if family else QFont()
            f.setPixelSize(px)
            f.setBold(bold)
            fm = QFontMetrics(f)
            if max((fm.horizontalAdvance(ln) for ln in lines), default=0) <= avail:
                return px
        return SegFit.MIN_PX

    def refit(self):
        n = len(self._buttons)
        if not n:
            return
        inner = self._bar.width() - 8 - 2 * (n - 1)          # поля 4+4, промежутки 2
        w = max(40, inner // n)
        for b in self._buttons:
            px = self.fit_px([b.text()], w - 8, family=b.font().family())     # 8 — поля кнопки и запас на жирный шрифт
            b.setFixedWidth(w)
            b.setStyleSheet(f"QPushButton#styleSeg {{ font-size: {px}px; padding: 0px 1px; }}")
            b.setToolTip(b.text().replace("\n", " "))

    def eventFilter(self, obj, ev):
        if obj is self._bar and ev.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self.refit()
        return False


class Greeting(QWidget):
    """Пустой чат — как Windows Copilot: Mico сверху, название, стиль общения и кнопки действий на ПК.
    Кнопки видны, пока человек не начал писать запрос. Нажатие отправляет команду сразу."""

    action = pyqtSignal(str)            # карточка или ссылка: выполнить команду сразу
    settings_clicked = pyqtSignal()     # «Настройки» в подвале приветствия
    style_picked = pyqtSignal(str)      # сегментированный выбор стиля общения

    STYLE_CHOICES = (("creative", "Более\nтворческий"), ("balanced", "Более\nсбалансированный"),
                     ("precise", "Более\nточный"))     # две строки, как «More Creative» у Copilot

    def __init__(self, accent=None, parent=None):
        super().__init__(parent)
        self._accent = accent or "#FFCFA3"
        # ширина — ровно ширина ленты: длинные надписи переносятся, а не выталкивают чат вправо за край
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 12, 8, 8)
        lay.setSpacing(4)
        self.mico = MicoIcon(170, accent)                 # крупный Mico в пустом чате (было 132)
        lay.addWidget(self.mico, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = QLabel("")
        self.title.setObjectName("heroTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.title)
        self.sub = QLabel(i18n.t("Твой ежедневный ИИ-компаньон"))
        self.sub.setObjectName("heroSub")
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub.setWordWrap(True)
        lay.addWidget(self.sub)
        lay.addSpacing(14)
        style_label = QLabel(i18n.t("Выбери стиль общения"))
        self.style_label = style_label
        style_label.setObjectName("styleLabel")
        style_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(style_label)
        seg = QFrame()
        seg.setObjectName("segBar")
        sh = QHBoxLayout(seg)
        sh.setContentsMargins(4, 4, 4, 4)
        sh.setSpacing(2)
        self.style_btns = []
        for key, name in self.STYLE_CHOICES:
            b = QPushButton(i18n.t(name))
            b.setObjectName("styleSeg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            b.setMinimumWidth(0)
            b.clicked.connect(lambda _=False, k=key: self.style_picked.emit(k))
            sh.addWidget(b, 1)
            self.style_btns.append(b)
        lay.addWidget(seg)
        self.style_bar = seg
        self._seg_fit = SegFit(seg, self.style_btns)
        # подсказки: карточки действий и подвал — уходят, как только человек пишет запрос
        self.suggest = QWidget()
        sv = QVBoxLayout(self.suggest)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(4)
        sv.addSpacing(16)
        self.hint = QLabel(i18n.t("Вот что Mico может сделать для тебя"))
        self.hint.setObjectName("heroHint")
        self.hint.setWordWrap(True)
        sv.addWidget(self.hint)
        sv.addSpacing(2)
        self.cards_host = QWidget()
        self.grid = QGridLayout(self.cards_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(0)
        self.grid.setVerticalSpacing(8)
        sv.addWidget(self.cards_host)
        sv.addSpacing(12)
        foot = QLabel(i18n.t("Mico использует ИИ для ответов, поэтому возможны ошибки."))
        foot.setObjectName("heroFoot")
        foot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        foot.setWordWrap(True)
        sv.addWidget(foot)
        # «Подробнее | Условия использования | Конфиденциальность» — одна надпись со ссылками:
        # в узком чате она переносится на две строки (кнопки раньше растягивали чат и сдвигали всё вправо)
        self.links = QLabel()
        self.links.setObjectName("heroFoot")
        self.links.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.links.setWordWrap(True)
        self.links.setTextFormat(Qt.TextFormat.RichText)
        self.links.setOpenExternalLinks(False)
        self.links.linkActivated.connect(lambda kind: InfoDialog(kind, self.window()).exec())
        sv.addWidget(self.links)
        self._render_links()
        lay.addWidget(self.suggest)
        self.set_style("balanced")

    def set_accent(self, accent):
        self._accent = accent or self._accent
        self.mico.set_accent(accent)
        self._render_links()
        self.update()

    def _render_links(self):
        """Ссылки в подвале: цвет Mico (на светлой теме — темнее, чтобы читалось), без подчёркивания."""
        if not hasattr(self, "links"):
            return
        ink = settings_look.ink(self._accent, bool(_THEME["dark"]))
        muted = PALETTE[bool(_THEME["dark"])]["muted"]
        from PyQt6.QtGui import QColor as _QC, QPalette as _QP
        pal = self.links.palette()                                    # Qt красит ссылки цветом палитры, а не стилем тега — задаём оба
        for role in (_QP.ColorRole.Link, _QP.ColorRole.LinkVisited):
            pal.setColor(role, _QC(ink))
        self.links.setPalette(pal)
        parts = [f'<a href="{k}" style="color:{ink}; text-decoration:none"><span style="color:{ink}">{html.escape(i18n.t(t))}</span></a>'
                 for t, k in (("Подробнее", "about"), ("Условия использования", "terms"),
                                  ("Конфиденциальность", "privacy"))]
        self.links.setText(f' <span style="color:{muted}">|</span> '.join(parts))

    def set_name(self, name):
        pass

    def set_title(self, text):
        self.title.setText(text)

    def set_style(self, key):
        """Подсвечивает выбранный стиль общения — как переключатель у Copilot."""
        for b, (k, _name) in zip(self.style_btns, self.STYLE_CHOICES):
            b.setChecked(k == key)

    def fade_out(self):
        """Запрос отправлен: приветствие с кнопками плавно тает за 0,25 с, а не пропадает рывком."""
        if self.isHidden() or getattr(self, "_fading", False):
            return
        from PyQt6.QtWidgets import QGraphicsOpacityEffect
        self._fading = True
        eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", self)
        anim.setDuration(250)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def done():
            self.hide()
            self.setGraphicsEffect(None)
            self._fading = False
        anim.finished.connect(done)
        self._fade_anim = anim
        anim.start()

    def show_again(self):
        if getattr(self, "_fade_anim", None) is not None:
            self._fade_anim.stop()
        self._fading = False
        self.setGraphicsEffect(None)
        self.show()

    def set_portrait_visible(self, on):
        """Портрет Mico в приветствии. В боковой панели сверху и так живой Mico — второго не нужно."""
        self.mico.setVisible(False)          # портрет-«колобок» не показываем никогда: в чате живёт настоящий Mico

    def set_suggest_visible(self, on):
        """Кнопки действий и подвал. Уходят, как только человек начал писать запрос."""
        self.suggest.setVisible(bool(on) and not getattr(self, "_locked", False))

    def set_locked(self, on, title="", sub=""):
        """Нужно обновление: в приветствии остаются Mico и две строки — что случилось и что будет без обновления."""
        self._locked = bool(on)
        if on:
            self.style_label.setVisible(False)
            self.style_bar.setVisible(False)
            self.suggest.setVisible(False)
            self.title.setText(title)
            self.sub.setText(sub)
            self.title.setVisible(True)
            self.sub.setVisible(True)

    def set_actions(self, items):
        """items — команды Chip: карточки в один столбец; нажатие отправляет свою фразу сразу."""
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        ink = PALETTE[bool(_THEME["dark"])]["text"]          # чёрный на светлой, белый на тёмной
        self._render_links()                                  # тема могла смениться — ссылки в цвет темы
        personal = any(getattr(c, "personal", False) for c in items)
        self.hint.setText(i18n.t("Твои частые действия") if personal else i18n.t("Вот что Mico может сделать для тебя"))
        for i, c in enumerate(items):
            cid = str(getattr(c, "id", ""))
            icon = action_icon("app" if cid.startswith("app:") else CARD_ICONS.get(cid, "bolt"), ink)
            card = WelcomeCard(c.label, c.phrase, icon)
            card.clicked.connect(lambda _=False, p=c.phrase: self.action.emit(p))
            self.grid.addWidget(card, i, 0)
            if self.isVisible():
                from ui import motion
                motion.fade_slide_in(card, dy=10, ms=300, delay=40 * i)   # карточки появляются по очереди

    def paintEvent(self, event):
        """Фон приветствия — цвет самого чата (прозрачный поверх карточки), без своего свечения-прямоугольника."""
        super().paintEvent(event)



class InfoDialog(QDialog):
    """«Подробнее», «Условия использования» и «Конфиденциальность»: спокойное окно с текстом из ui/legal.py."""

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        from PyQt6.QtWidgets import QTextBrowser
        from ui import legal
        title, body = legal.page(kind)
        dark = bool(_THEME["dark"])
        p = PALETTE[dark]
        self.setWindowTitle(title)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.resize(560, 620)
        self.finished.connect(self._closed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 18)
        lay.setSpacing(12)
        head = QLabel(title)
        head.setObjectName("infoTitle")
        lay.addWidget(head)
        text = QTextBrowser()
        text.setObjectName("infoText")
        text.setOpenExternalLinks(True)
        text.setHtml(body)
        lay.addWidget(text, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        ok = QPushButton(i18n.t("Понятно"))
        ok.setObjectName("infoOk")
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.clicked.connect(self.accept)
        row.addWidget(ok)
        lay.addLayout(row)
        self.setStyleSheet(theme.FONT_QSS + f"""
            QDialog {{ background: {p['base']}; }}
            QLabel#infoTitle {{ color: {p['text']}; font-size: 20px; font-weight: 600; }}
            QTextBrowser#infoText {{ background: {p['card']}; color: {p['text']}; border: 1px solid {p['stroke']};
                border-radius: 8px; padding: 14px 16px; font-size: 13px; }}
            QPushButton#infoOk {{ background: {p['card']}; color: {p['text']}; border: 1px solid {p['stroke']};
                border-radius: 6px; padding: 6px 18px; min-height: 20px; }}
            QPushButton#infoOk:hover {{ background: {p['hover']}; }}
            QScrollBar:vertical {{ background: transparent; width: 6px; }}
            QScrollBar::handle:vertical {{ background: {p['stroke']}; border-radius: 3px; min-height: 30px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}""")

    def showEvent(self, e):
        super().showEvent(e)
        from ui import blob as blob_mod
        if not getattr(self, "_counted", False):
            self._counted = True
            blob_mod.MODAL[0] += 1                   # Mico не лезет поверх этого окна
        self.raise_()
        self.activateWindow()
        from ui import motion
        motion.window_fade_in(self, 200)                  # окно мягко проявляется

    def _closed(self, _r=0):
        from ui import blob as blob_mod
        if getattr(self, "_counted", False):
            self._counted = False
            blob_mod.MODAL[0] = max(0, blob_mod.MODAL[0] - 1)


class ModelPill(QPushButton):
    """Маленькая кнопка у поля ввода: какая модель GigaChat отвечает сейчас. Нажал — меню с Lite, Pro, Max и Ultra.
    Выбор сразу сохраняется в настройки (cloud_model) и применяется со следующего вопроса.
    Все такие кнопки (обычный чат и чат Mico AI) обновляются вместе."""
    _all = []

    def __init__(self, cfg, save=None, parent=None):
        super().__init__(parent)
        import weakref
        self.cfg, self.save = cfg, save
        self.setObjectName("modelPill")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(self._menu)
        ModelPill._all.append(weakref.ref(self))
        self._active_menu = None
        self._closed_on_self_at = 0.0
        self._stamp = -1.0
        self._shown_model = None
        self._poll = QTimer(self)
        self._poll.setInterval(4000)
        self._poll.timeout.connect(self._poll_quota)
        self.refresh()

    @classmethod
    def refresh_all(cls):
        """Синхронизирует все кнопки выбора модели (обычный чат и чат Mico AI) с текущим cfg['cloud_model']."""
        for ref in list(cls._all):
            w = ref()
            if w is None:
                try:
                    cls._all.remove(ref)
                except ValueError:
                    pass
                continue
            try:
                w.refresh()
            except RuntimeError:
                try:
                    cls._all.remove(ref)
                except ValueError:
                    pass

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()
        if not self._poll.isActive():
            self._poll.start()

    def hideEvent(self, e):
        self._poll.stop()
        super().hideEvent(e)

    def _poll_quota(self):
        try:
            from llm import cloud as cloud_api
            if cloud_api.QUOTA["stamp"] != self._stamp or self._current() != self._shown_model:
                self._stamp = cloud_api.QUOTA["stamp"]
                self.refresh()
        except RuntimeError:
            pass

    def _current(self):
        from llm import cloud as cloud_api
        return cloud_api.normalize_mode(self.cfg.get("cloud_model"))

    def refresh(self):
        from llm import cloud as cloud_api
        try:
            model = self._current()
        except Exception:
            model = cloud_api.DEFAULT_MODE if hasattr(cloud_api, "DEFAULT_MODE") else None
        self._shown_model = model
        ink = PALETTE[bool(_THEME["dark"])]["muted"]
        self.setIcon(uiicons.icon("s_ai", ink, 14, width=1.4))
        self.setIconSize(QSize(12, 12))
        self.setText(i18n.t(cloud_api.mode_label(model)))
        summary = cloud_api.quota_summary()
        self.setToolTip((summary + "\n" if summary else "") + i18n.t("Модель для ответов — нажми, чтобы сменить"))

    def _on_menu_closed(self):
        import time
        from PyQt6.QtGui import QCursor
        try:
            if self.isVisible() and self.rect().contains(self.mapFromGlobal(QCursor.pos())):
                self._closed_on_self_at = time.monotonic()
        except RuntimeError:
            pass
        self._active_menu = None

    def _menu(self):
        """Выбор модели: панель с заголовками поколений и моделями под ними. Повторный клик закрывает список."""
        import time
        from PyQt6.QtCore import QPoint
        from ui.modelpicker import ModelMenu, place_near
        from llm import cloud as cloud_api
        # Если список уже открыт — закрываем его.
        if self._active_menu is not None:
            try:
                if self._active_menu.isVisible():
                    self._active_menu.close()
                    self._active_menu = None
                    self._closed_on_self_at = 0.0
                    return
            except RuntimeError:
                self._active_menu = None
        # Если Qt только что закрыл popup из-за нажатия прямо по этой же кнопке — не открываем заново.
        if self._closed_on_self_at and (time.monotonic() - self._closed_on_self_at) < 0.35:
            self._closed_on_self_at = 0.0
            return
        self._closed_on_self_at = 0.0
        model = self._current()
        groups = [(title, [(mid, name, i18n.t(cloud_api.MODE_DESC[mid])) for mid, name in items])
                  for title, items in cloud_api.MODE_GROUPS]
        dark = bool(_THEME["dark"])
        accent = settings_look.ink((self.cfg or {}).get("color", "#FFCFA3"), dark)
        menu = ModelMenu(groups, model, lambda mid: self._pick(mid), accent=accent, dark=dark, parent=self)
        menu.closed.connect(self._on_menu_closed)
        self._active_menu = menu
        place_near(menu, self.mapToGlobal(QPoint(0, 0)))   # над полем ввода, но целиком в пределах экрана
        menu.show()
        from ui import motion
        motion.fade_slide_in(menu, dy=6, ms=180)

    def _pick(self, model):
        from llm import cloud as cloud_api
        self.cfg["llm_backend"] = "mico"
        self.cfg["cloud_model"] = cloud_api.normalize_mode(model)
        if self.save:
            try:
                self.save()
            except Exception:
                pass
        ModelPill.refresh_all()
        from ui import motion
        motion.fade_slide_in(self, dy=3, ms=220)
