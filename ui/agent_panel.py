"""Вкладка «Агент» в настройках: включение агента (после соглашения), Windows-MCP и Playwright, статус.

Логика (соглашение, признак включения, серверы) — в win/agentaccess.py и win/winmcp.py. Здесь только Qt.
Запуск серверов идёт в фоне: результат приходит сигналом, потому что Qt не любит правок из потоков.
Задачи агенту не даются здесь: их пишут обычным сообщением в чате Mico.
"""
from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

import math
import os
import threading
import time

import i18n
from ui import theme
from ui.controls import NoWheelSpinBox, WrapCheck
from win import agentaccess, agentsetup, winmcp, wupdate

DEFAULT_ACCENT = "#FFCFA3"          # тот же цвет Mico, что и во всём приложении по умолчанию

BG = "#1B1A18"
CARD = "#242220"
TEXT = "#F5F4F2"
MUTED = "#A29E98"
SOFT = "#D6D2CB"
DANGER = "#e0736b"
WARN = "#e8b55a"
OK = "#5ccf8a"
OFF = "#6E6A64"

WIN_HINT = ("Управление окнами Windows: кнопки, текст, экран, файлы и программы. "
            "Нажатия, ввод и изменения — только после вашего «да».")
WEB_HINT = ("Браузер Edge: открыть сайт, заполнить форму, переключить вкладки. "
            "Нажатия и ввод — только после вашего «да».")
HOW_TO = ("Задачи даются обычным сообщением в чате Mico, например: «открой сайт погоды» или «нажми ОК в окне». "
          "Первый запуск каждого сервера занимает минуту-две: его скачивает uvx или npx.")


def qss(accent, dark=True):
    """Стили окна агента (поддерживают светлую и тёмную тему). Кнопки — в цвете Mico пользователя."""
    pal = theme.fluent(dark)
    bg = "#151413" if dark else "#f5f4f2"
    card = ("qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #252321,stop:1 #1E1D1B)"
            if dark else "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #faf9f7)")
    field = "#161514" if dark else "#f5f4f2"
    text = "#F5F4F2" if dark else "#191816"
    muted = "#A29E98" if dark else "#66625c"
    soft = "#D6D2CB" if dark else "#484540"
    stroke = "#353330" if dark else "rgba(25,24,22,0.11)"
    stroke_hi = "#45423E" if dark else "rgba(25,24,22,0.18)"
    on = theme.on_accent(accent)
    hover = QColor(accent).lighter(112).name()
    muted_btn = QColor(accent).darker(140).name()
    return f"""
QDialog, QWidget#agentroot {{ background: transparent; }}
QDialog {{ background: {bg}; }}
QLabel {{ color: {text}; font-size: 13px; background: transparent; }}
QLabel#title {{ font-size: 22px; font-weight: 700; letter-spacing: -0.3px; }}
QLabel#sub {{ color: {muted}; font-size: 12px; }}
QLabel#body {{ color: {soft}; font-size: 12.5px; }}
QLabel#head {{ font-size: 13.5px; font-weight: 600; }}
QLabel#num {{ background: {accent}; color: {on}; border-radius: 13px; font-weight: 700; }}
QFrame#card {{ background: {card}; border: 1px solid {stroke}; border-radius: 14px; }}
QScrollArea {{ background: transparent; border: none; }}
QWidget#scrollinner {{ background: transparent; }}
QPushButton {{ border-radius: 10px; padding: 8px 18px; font-size: 13px; }}
QPushButton#primary {{ background: {accent}; color: {on}; font-weight: 600; border: none; }}
QPushButton#primary:hover {{ background: {hover}; }}
QPushButton#primary:disabled {{ background: {muted_btn}; color: {soft}; }}
QPushButton#ghost {{ background: {field}; color: {soft}; border: 1px solid {stroke_hi}; }}
QPushButton#ghost:hover {{ border-color: {accent}; color: {text}; }}
QProgressBar {{ background: {stroke}; border: none; border-radius: 6px; height: 14px; color: {text}; font-size: 12px; text-align: center; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 6px; }}
QPlainTextEdit {{ background: {field}; color: {soft}; border: 1px solid {stroke_hi}; border-radius: 11px;
                 padding: 9px 11px; font-family: Consolas, monospace; font-size: 12px; }}
"""


def _accent(cfg):
    c = (cfg or {}).get("color") or DEFAULT_ACCENT
    return c if QColor(c).isValid() else DEFAULT_ACCENT


def _card():
    c = QFrame()
    c.setObjectName("card")
    return c


def _button(text, kind):
    b = QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


class ConsentDialog(QDialog):
    """Соглашение карточками: каждый пункт отдельно, внизу два выбора. Без «Принимаю» агент не включится."""

    def __init__(self, parent=None, accent=DEFAULT_ACCENT, dark=True):
        super().__init__(parent)
        self.setWindowTitle(f"{agentaccess.NAME}: соглашение")
        self.setStyleSheet(qss(accent, dark))
        self.resize(640, 660)
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 24, 26, 22)
        root.setSpacing(12)

        title = QLabel(agentaccess.NAME)
        title.setObjectName("title")
        sub = QLabel("Соглашение перед включением агента")
        sub.setObjectName("sub")
        intro = QLabel(agentaccess.CONSENT_INTRO)
        intro.setObjectName("body")
        intro.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)
        root.addWidget(intro)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        inner.setObjectName("scrollinner")
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 4, 8, 4)
        col.setSpacing(10)
        for i, (head, body) in enumerate(agentaccess.consent_items(), 1):
            card = _card()
            row = QHBoxLayout(card)
            row.setContentsMargins(16, 14, 16, 14)
            row.setSpacing(14)
            num = QLabel(str(i))
            num.setObjectName("num")
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setFixedSize(26, 26)
            text = QVBoxLayout()
            text.setSpacing(4)
            h = QLabel(head)
            h.setObjectName("head")
            b = QLabel(body)
            b.setObjectName("body")
            b.setWordWrap(True)
            text.addWidget(h)
            text.addWidget(b)
            row.addWidget(num, 0, Qt.AlignmentFlag.AlignTop)
            row.addLayout(text, 1)
            col.addWidget(card)
        col.addStretch(1)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)

        final = QLabel("Если вы не принимаете условия, агент не включится.")
        final.setObjectName("sub")
        root.addWidget(final)

        row = QHBoxLayout()
        row.addStretch(1)
        decline = _button("Не принимаю", "ghost")
        accept = _button("Принимаю", "primary")
        accept.setDefault(True)
        decline.clicked.connect(self.reject)
        accept.clicked.connect(self.accept)
        row.addWidget(decline)
        row.addWidget(accept)
        root.addLayout(row)


def ask_consent(parent=None, accent=DEFAULT_ACCENT, dark=True):
    """Окно соглашения. True — пользователь принял."""
    return ConsentDialog(parent, accent, dark=dark).exec() == QDialog.DialogCode.Accepted


def _launcher(cfg, server):
    """Чем запускается сервер: «uvx» или «npx» (для подписи первого этапа)."""
    try:
        argv = winmcp.command(cfg, server)
    except Exception:
        return ""
    if not argv:
        return ""
    name = os.path.basename(argv[0].strip('"\''))
    return name[:-4] if name.lower().endswith((".exe", ".cmd")) else name


class SetupSteps(QWidget):
    """Первая загрузка агента: для каждого сервера — шкала с процентом и шесть этапов со значками.

    Выглядит как «Mico думает» в чате (ui/chatlook.ThinkingSteps): значок на мягкой плашке цвета Mico,
    тонкая линия-соединитель тянется к следующему этапу, по тексту активного этапа бежит волна света,
    пройденные этапы получают закрашенную плашку. Что именно происходит — считает win/agentsetup.py."""
    ROW = 27
    HEAD = 64                      # название + процент, шкала и строка подробностей
    SHOW_DONE_SEC = 3.5            # после «Готово» блок ещё немного виден, потом исчезает
    COL_MIN = 250                  # ширина колонки: если места хватает, два сервера стоят рядом

    def __init__(self, cfg, accent, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.accent = QColor(accent) if QColor(accent).isValid() else QColor(DEFAULT_ACCENT)
        self.trackers = {s: agentsetup.Tracker(_launcher(cfg, s)) for s in winmcp.SERVERS}
        self.watching = {s: False for s in winmcp.SERVERS}     # этот запуск видели своими глазами
        self.changed_at = {s: (0, 0.0) for s in winmcp.SERVERS}  # (этап, когда сменился) — для анимации линии
        self._blocks = []
        self._t0 = time.time()
        self._ticks = 0
        self.setMinimumHeight(0)
        self._timer = QTimer(self)
        self._timer.setInterval(33)                            # ~30 кадров в секунду, только пока видно
        self._timer.timeout.connect(self._tick)
        self.hide()

    # ---- данные ----
    def sync(self):
        """Опрос серверов. Показывает блок, пока сервер грузится, при ошибке и ещё пару секунд после «Готово»."""
        now = time.time()
        blocks = []
        for s in winmcp.SERVERS:
            if not winmcp.enabled(self.cfg, s):
                self.watching[s] = False
                continue
            prog = winmcp.progress(s)
            tr = self.trackers[s]
            if prog.get("starting"):
                self.watching[s] = True
            if not self.watching[s] and not prog.get("error"):
                continue                                       # уже был готов до открытия окна — шкала не нужна
            before = tr.step
            tr.update(prog, now)
            if tr.step != before or self.changed_at[s][0] != tr.step:
                self.changed_at[s] = (tr.step, now)
            if prog.get("ready") and tr.finished_at and now - tr.finished_at > self.SHOW_DONE_SEC:
                self.watching[s] = False
                continue
            if not prog.get("starting") and not prog.get("ready") and not prog.get("error"):
                self.watching[s] = False                       # остановили: блок убираем
                continue
            blocks.append(s)
        if blocks != self._blocks:
            self._blocks = blocks
            self._relayout()
        if blocks and not self._timer.isActive():
            self._timer.start()
        elif not blocks and self._timer.isActive():
            self._timer.stop()
        self.setVisible(bool(blocks))
        return bool(blocks)

    def _columns(self):
        return 2 if len(self._blocks) > 1 and self.width() >= 2 * self.COL_MIN else 1

    def _relayout(self):
        n = len(self._blocks)
        if not n:
            self.setFixedHeight(0)
            return
        rows = math.ceil(n / self._columns())
        one = self.HEAD + self.ROW * len(agentsetup.STEPS) + 8
        self.setFixedHeight(rows * one + (rows - 1) * 12)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._relayout()

    def _tick(self):
        self._ticks += 1
        if self._ticks % 5 == 0:                               # данные — 6 раз в секунду, кадры — 30
            self.sync()
        self.update()

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if self._blocks:
            self._timer.start()

    # ---- рисование ----
    def paintEvent(self, _):
        if not self._blocks:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cols = self._columns()
        gap = 14
        w = (self.width() - gap * (cols - 1)) / cols
        one = self.HEAD + self.ROW * len(agentsetup.STEPS) + 8
        for k, s in enumerate(self._blocks):
            x = (k % cols) * (w + gap)
            y = (k // cols) * (one + 12)
            self._paint_block(p, s, QRectF(x, y, w, one))
        p.end()

    def _font(self, p, px, weight=QFont.Weight.Normal):
        f = QFont(p.font())
        f.setPixelSize(px)
        f.setWeight(weight)
        p.setFont(f)
        return f

    def _paint_block(self, p, server, r):
        tr = self.trackers[server]
        t = time.time() - self._t0
        ink, muted = QColor(TEXT), QColor(MUTED)
        err = QColor(DANGER)
        # фон-карточка
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(r, 12, 12)
        x0, y0, w = r.left() + 14, r.top() + 10, r.width() - 28
        # название и процент
        self._font(p, 13, QFont.Weight.DemiBold)
        p.setPen(ink)
        title = winmcp.SERVERS[server]["title"]
        p.drawText(QRectF(x0, y0, w - 60, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), title)
        pct = int(round(tr.percent))
        p.setPen(err if tr.failed else self.accent)
        p.drawText(QRectF(x0 + w - 60, y0, 60, 18), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                   "!" if tr.failed else f"{pct}%")
        # шкала
        self._paint_bar(p, QRectF(x0, y0 + 24, w, 8), tr, t)
        # строка подробностей
        self._font(p, 11)
        p.setPen(err if tr.failed else muted)
        detail = i18n.t(tr.detail(winmcp.tool_count(server)))
        detail = QFontMetrics(p.font()).elidedText(detail, Qt.TextElideMode.ElideRight, int(w))
        p.drawText(QRectF(x0, y0 + 36, w, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), detail)
        # этапы
        top = r.top() + self.HEAD
        step_no, since = self.changed_at[server]
        grow = min(1.0, max(0.0, (time.time() - since) / 0.45))
        grow = 1 - (1 - grow) ** 3
        cx = x0 + 11
        for i, (_key, label, icon, _lo, _hi) in enumerate(agentsetup.STEPS):
            cy = top + i * self.ROW + self.ROW / 2.0
            state = tr.state(i)
            if i < len(agentsetup.STEPS) - 1:              # соединитель к следующему этапу
                y1, y2 = cy + 11, cy + self.ROW - 11
                p.setPen(QPen(QColor(MUTED).darker(160), 1.2))
                p.drawLine(QPointF(cx, y1), QPointF(cx, y2))
                if i < tr.step:
                    k = grow if i == tr.step - 1 else 1.0  # линия к только что начатому этапу дотягивается плавно
                    p.setPen(QPen(self.accent, 1.6))
                    p.drawLine(QPointF(cx, y1), QPointF(cx, y1 + (y2 - y1) * k))
            self._paint_icon(p, icon, cx, cy, state, t)
            self._paint_label(p, i18n.t(label), QRectF(x0 + 30, cy - 10, w - 30, 20), state, t)

    def _paint_bar(self, p, r, tr, t):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#3E3B38"))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        frac = max(0.0, min(1.0, tr.percent / 100.0))
        if frac > 0:
            fill = QRectF(r.left(), r.top(), max(r.height(), r.width() * frac), r.height())
            base = QColor(DANGER) if tr.failed else self.accent
            g = QLinearGradient(fill.left(), 0, fill.right(), 0)
            g.setColorAt(0.0, base.darker(118))
            g.setColorAt(1.0, base.lighter(108))
            p.setBrush(QBrush(g))
            p.drawRoundedRect(fill, r.height() / 2, r.height() / 2)
            if not tr.failed and tr.percent < 100:     # блик бежит по заполненной части: видно, что работа идёт
                band = 46.0
                pos = fill.left() - band + ((t * 0.8) % 1.0) * (fill.width() + 2 * band)
                sh = QLinearGradient(pos - band / 2, 0, pos + band / 2, 0)
                sh.setColorAt(0.0, QColor(255, 255, 255, 0))
                sh.setColorAt(0.5, QColor(255, 255, 255, 110))
                sh.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.save()
                p.setClipRect(fill)
                p.setBrush(QBrush(sh))
                p.drawRoundedRect(fill, r.height() / 2, r.height() / 2)
                p.restore()
        if tr.indeterminate and not tr.failed:          # точный процент неизвестен: бегущая «змейка» по всей шкале
            seg = r.width() * 0.22
            pos = r.left() - seg + ((t * 0.55) % 1.0) * (r.width() + seg)
            p.save()
            p.setClipRect(r)
            c = QColor(self.accent)
            c.setAlpha(90)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(pos, r.top(), seg, r.height()), r.height() / 2, r.height() / 2)
            p.restore()

    def _paint_icon(self, p, kind, cx, cy, state, t):
        from ui import chatlook
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        if state == "active":                           # ореол дышит, как шар «Mico думает»
            breath = 0.5 + 0.5 * math.sin(t * 3.2)
            halo = QRadialGradient(QPointF(cx, cy), 17)
            h0 = QColor(self.accent)
            h0.setAlpha(int(60 + 60 * breath))
            h1 = QColor(self.accent)
            h1.setAlpha(0)
            halo.setColorAt(0.0, h0)
            halo.setColorAt(1.0, h1)
            p.setBrush(halo)
            p.drawEllipse(QPointF(cx, cy), 17, 17)
        tile = QColor(self.accent)
        glyph = QColor(TEXT)
        if state == "done":
            glyph = QColor(theme.on_accent(self.accent.name()))
        elif state == "active":
            tile.setAlpha(70)
        elif state == "error":
            tile = QColor(DANGER)
            tile.setAlpha(80)
            glyph = QColor(DANGER).lighter(130)
            kind = "alert"
        else:
            tile = QColor(255, 255, 255, 14)
            glyph = QColor(MUTED)
            glyph.setAlpha(120)
        p.setBrush(tile)
        p.drawRoundedRect(QRectF(cx - 11, cy - 11, 22, 22), 7, 7)
        dy = 0.0
        if state == "active" and kind == "download":
            dy = 1.4 * math.sin(t * 5.0)                 # стрелка скачивания покачивается
        elif state == "active" and kind == "rocket":
            dy = -1.0 * abs(math.sin(t * 4.0))           # ракета подпрыгивает
        pen = QPen(glyph, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if state == "active" and kind == "tools":        # ключ покачивается, будто закручивает
            p.translate(cx, cy)
            p.rotate(12 * math.sin(t * 4.0))
            p.translate(-cx, -cy)
        if state == "active" and kind == "box":
            s = 1.0 + 0.06 * math.sin(t * 4.0)
            p.translate(cx, cy)
            p.scale(s, s)
            p.translate(-cx, -cy)
        chatlook.draw_glyph(p, kind, cx, cy + dy, glyph, self.accent)
        p.restore()
        if state == "active":                           # искра бежит по кругу вокруг значка
            p.save()
            p.setPen(Qt.PenStyle.NoPen)
            for j in range(4):
                ang = t * 3.4 - j * 0.32
                c = QColor(self.accent)
                c.setAlpha(int(220 * (1 - j / 4.0)))
                p.setBrush(c)
                p.drawEllipse(QPointF(cx + math.cos(ang) * 14.5, cy + math.sin(ang) * 14.5), 1.7 - j * 0.3, 1.7 - j * 0.3)
            p.restore()

    def _paint_label(self, p, text, rect, state, t):
        if state == "active":
            self._font(p, 13, QFont.Weight.Medium)
            sweep = -0.45 + ((t * 0.7) % 1.0) * 1.9          # волна света по тексту, как в «Mico думает»
            base, hi = QColor(TEXT), QColor(self.accent)
            lg = QLinearGradient(rect.left(), 0, rect.left() + 170, 0)
            for i in range(11):
                x = i / 10.0
                k = max(0.0, 1.0 - abs(x - sweep) / 0.25)
                lg.setColorAt(x, QColor(round(base.red() + (hi.red() - base.red()) * k),
                                        round(base.green() + (hi.green() - base.green()) * k),
                                        round(base.blue() + (hi.blue() - base.blue()) * k)))
            p.setPen(QPen(QBrush(lg), 1))
            text = text + "." * (int(t * 2.5) % 4)
        elif state == "error":
            self._font(p, 13, QFont.Weight.Medium)
            p.setPen(QColor(DANGER))
        elif state == "done":
            self._font(p, 13)
            p.setPen(QColor(SOFT))
        else:
            self._font(p, 13)
            c = QColor(MUTED)
            c.setAlpha(150)
            p.setPen(c)
        p.drawText(rect, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), text)


class _Bus(QObject):
    changed = pyqtSignal()          # серверы запустились или упали: обновить статус из потока Qt


class AgentBox(QWidget):
    """Вкладка «Агент»: включение, два переключателя серверов и статус. Меняет тот же словарь cfg, что и настройки."""

    COLORS = {"off": OFF, "starting": WARN, "on": OK, "error": DANGER}

    def __init__(self, cfg, appdir, save_cfg, parent=None):
        super().__init__(parent)
        self.setObjectName("agentroot")
        self.appdir = appdir
        self._dark = theme.is_dark(cfg or {})
        self.accent = _accent(cfg)
        self.setStyleSheet(qss(self.accent, self._dark))
        self.cfg, self.save_cfg = cfg, save_cfg
        self.bus = _Bus()
        self.bus.changed.connect(self._refresh)

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)

        # статус: что включено и что реально работает
        st = _card()
        sv = QVBoxLayout(st)
        sv.setContentsMargins(16, 14, 16, 14)
        sv.setSpacing(8)
        srow = QHBoxLayout()
        srow.setSpacing(12)
        self.dot = QLabel("●")
        self.dot.setFixedWidth(18)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        srow.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignTop)
        srow.addWidget(self.status, 1)
        sv.addLayout(srow)
        self.detail = QLabel("")
        self.detail.setObjectName("sub")
        self.detail.setWordWrap(True)
        sv.addWidget(self.detail)
        # первая загрузка: шкала, проценты и этапы со значками (как «Mico думает» в чате)
        self.steps = SetupSteps(cfg, self.accent)
        sv.addWidget(self.steps)
        # строки вывода uvx/npx — по кнопке «Журнал запуска», чтобы не пугать сырым текстом
        self.log_btn = _button(i18n.t("Журнал запуска"), "ghost")
        self.log_btn.setCheckable(True)
        self.log_btn.setStyleSheet("padding: 4px 12px; font-size: 12px;")
        self.log_btn.toggled.connect(lambda _on: self._show_progress())
        self.log_btn.hide()
        lrow = QHBoxLayout()
        lrow.addWidget(self.log_btn)
        lrow.addStretch(1)
        sv.addLayout(lrow)
        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(130)
        self.log_box.hide()
        sv.addWidget(self.log_box)
        # полоска скачивания обновлений Windows: процент плавно доезжает до нового значения
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(True)
        self.bar.hide()
        sv.addWidget(self.bar)
        self._bar_anim = None
        v.addWidget(st)

        # главный переключатель: включает агента (после соглашения)
        self.enable = WrapCheck("Включить агента")
        self.enable.setChecked(agentaccess.can_run(cfg))
        self.enable.toggled.connect(self._agent_toggled)
        v.addWidget(self.enable)

        # серверы: каждый включается отдельно
        self.win_on = WrapCheck("Управление окнами Windows (Windows-MCP)")
        self.win_on.setChecked(bool(cfg.get(winmcp.GATE["win"], False)))
        self.win_on.toggled.connect(lambda on: self._server_toggled("win", on))
        v.addWidget(self.win_on)
        v.addWidget(self._hint(WIN_HINT))

        self.web_on = WrapCheck("Браузер Edge (Playwright, изолированный профиль)")
        self.web_on.setChecked(bool(cfg.get(winmcp.GATE["web"], False)))
        self.web_on.toggled.connect(lambda on: self._server_toggled("web", on))
        v.addWidget(self.web_on)
        v.addWidget(self._hint(WEB_HINT))

        # Зоны доступа и лимит шагов агента
        zones_card = _card()
        zv = QVBoxLayout(zones_card)
        zv.setContentsMargins(14, 12, 14, 12)
        zv.setSpacing(6)
        ztitle = QLabel("Зоны доступа и лимит шагов")
        ztitle.setObjectName("head")
        zv.addWidget(ztitle)
        self.zone_messengers = WrapCheck("Мессенджеры (Telegram, WhatsApp, Discord — отправка только после «да»)")
        self.zone_messengers.setChecked(bool(cfg.get("agent_zone_messengers", True)))
        self.zone_messengers.toggled.connect(lambda on: self._zone_toggled("agent_zone_messengers", on))
        self.zone_video = WrapCheck("Видео и плеер (YouTube, Rutube, VK Видео)")
        self.zone_video.setChecked(bool(cfg.get("agent_zone_video", True)))
        self.zone_video.toggled.connect(lambda on: self._zone_toggled("agent_zone_video", on))
        self.zone_apps = WrapCheck("Окна и программы (Блокнот, Word, Excel, Проводник)")
        self.zone_apps.setChecked(bool(cfg.get("agent_zone_apps", True)))
        self.zone_apps.toggled.connect(lambda on: self._zone_toggled("agent_zone_apps", on))
        zv.addWidget(self.zone_messengers)
        zv.addWidget(self.zone_video)
        zv.addWidget(self.zone_apps)
        lim_row = QHBoxLayout()
        lim_lbl = QLabel("Максимум шагов за одну задачу")
        lim_lbl.setObjectName("sub")
        self.max_steps_spin = NoWheelSpinBox()
        self.max_steps_spin.setRange(4, 24)
        self.max_steps_spin.setValue(max(4, min(24, int(cfg.get("agent_max_steps") or 12))))
        self.max_steps_spin.valueChanged.connect(self._steps_changed)
        lim_row.addWidget(lim_lbl, 1)
        lim_row.addWidget(self.max_steps_spin)
        zv.addLayout(lim_row)
        v.addWidget(zones_card)

        v.addWidget(self._hint(HOW_TO))
        self.log_hint = self._hint("")
        v.addWidget(self.log_hint)

        # статус обновляется сам: только пока виджет виден (не крутит таймер в фоне!)
        self._poll = QTimer(self)
        self._poll.setInterval(700)                 # строки скачивания идут быстро: обновляем часто
        self._poll.timeout.connect(self._refresh)
        self._refresh()

    def apply_theme(self, dark, accent):
        self._dark = bool(dark)
        self.accent = str(accent or DEFAULT_ACCENT)
        self.setStyleSheet(qss(self.accent, self._dark))
        self.steps.accent = QColor(self.accent) if QColor(self.accent).isValid() else QColor(DEFAULT_ACCENT)
        self.steps.update()

    def showEvent(self, e):
        super().showEvent(e)
        self._refresh()
        if not self._poll.isActive():
            self._poll.start()

    def hideEvent(self, e):
        self._poll.stop()
        super().hideEvent(e)

    def _zone_toggled(self, key, on):
        self.cfg[key] = bool(on)
        self.save_cfg()

    def _steps_changed(self, value):
        self.cfg["agent_max_steps"] = int(value)
        self.save_cfg()

    # ---- вид ----
    def _hint(self, text):
        lab = QLabel(text)
        lab.setObjectName("sub")
        lab.setWordWrap(True)
        return lab

    def _render(self, kind, text):
        self.dot.setStyleSheet(f"color: {self.COLORS[kind]}; font-size: 16px; background: transparent;")
        self.status.setText(text)

    def _server_line(self, server):
        title = winmcp.SERVERS[server]["title"]
        if not self.cfg.get(winmcp.GATE[server], False):
            return f"{title}: выключен", "off"
        if winmcp.ready(server):
            return f"{title}: работает, инструментов: {winmcp.tool_count(server)}", "on"
        if winmcp.starting(server):
            tr = self.steps.trackers.get(server)
            if tr is not None and tr.t0:
                return f"{title}: {i18n.t(tr.label()).lower()} — {int(round(tr.percent))}%", "starting"
            stage = winmcp.progress(server)["stage"] or "запускается"
            return f"{title}: {stage}…", "starting"
        err = winmcp.last_error(server)
        if err:
            return err if err.startswith("«") else f"{title}: не запустился — {err}", "error"
        return f"{title}: запустится при первой просьбе", "off"

    def _refresh(self):
        """Статус по факту: включён ли агент, что запущено и что сломалось."""
        on = agentaccess.can_run(self.cfg)
        self.win_on.setEnabled(on)
        self.web_on.setEnabled(on)
        self.zone_messengers.setEnabled(on)
        self.zone_video.setEnabled(on)
        self.zone_apps.setEnabled(on)
        self.max_steps_spin.setEnabled(on)
        if not on:
            self._render("off", "Агент выключен.")
            self.detail.setText("Включите агента, чтобы Mico мог управлять окнами и браузером по вашей просьбе.")
            self.steps.sync()                         # агент выключили — шкала и журнал прошлого запуска не висят
            self.log_btn.hide()
            self.log_box.hide()
            self._show_update_bar()
            return
        lines = []
        kinds = []
        for s in winmcp.SERVERS:
            text, kind = self._server_line(s)
            lines.append(text)
            kinds.append(kind)
        if "error" in kinds and "on" not in kinds:
            kind = "error"
        elif "starting" in kinds:
            kind = "starting"
        elif "on" in kinds:
            kind = "on"
        else:
            kind = "off"
        self.steps.sync()                             # сначала этапы: строка статуса берёт из них процент
        lines = [self._server_line(s)[0] for s in winmcp.SERVERS]
        self._render(kind, "Агент включён.")
        self.detail.setText("\n".join(lines))
        self._show_progress()
        self._show_update_bar()
        self.log_hint.setText("Журнал действий: " + os.path.join(self.appdir, "agent", "audit.jsonl"))

    def _show_update_bar(self):
        p = wupdate.PROGRESS
        if not (p.get("active") or p.get("message") == "готово"):
            self.bar.hide()
            return
        self.bar.show()
        self.bar.setFormat(f"Скачиваю: {p.get('title', '')[:60]} — %p%")
        self._animate_bar(int(p.get("percent") or 0))

    def _animate_bar(self, target):
        """Плавно: полоска не прыгает, а едет к новому проценту."""
        if self._bar_anim is not None:
            self._bar_anim.stop()
        anim = QVariantAnimation(self)
        anim.setDuration(400)
        anim.setStartValue(self.bar.value())
        anim.setEndValue(target)
        anim.valueChanged.connect(lambda v: self.bar.setValue(int(v)))
        anim.start()
        self._bar_anim = anim

    def _show_progress(self):
        """Строки вывода серверов, которые ещё запускаются или не запустились: что скачивается и где ошибка."""
        out = []
        for s in winmcp.SERVERS:
            if winmcp.enabled(self.cfg, s) and (winmcp.starting(s) or winmcp.last_error(s)):
                out += [f"[{winmcp.SERVERS[s]['title']}] {line}" for line in winmcp.progress(s)["log"]]
        self.log_btn.setVisible(bool(out))
        if out and self.log_btn.isChecked():
            text = "\n".join(out)
            if self.log_box.toPlainText() != text:     # без лишней перерисовки: иначе прокрутка прыгает
                self.log_box.setPlainText(text)
                self.log_box.verticalScrollBar().setValue(self.log_box.verticalScrollBar().maximum())
            self.log_box.show()
        else:
            self.log_box.hide()

    # ---- действия ----
    def _start_enabled(self):
        """Запускаем включённые серверы в фоне; когда готовы — обновляем статус."""
        from win import osagent                       # инструменты готового сервера сразу видны модели

        for s in winmcp.SERVERS:
            if not winmcp.enabled(self.cfg, s):
                continue
            winmcp.warm_up(self.cfg, server=s,
                           on_ready=lambda tools, s=s: (osagent.set_mcp_tools(tools, s), self.bus.changed.emit()),
                           on_error=lambda _t: self.bus.changed.emit())
        self.bus.changed.emit()

    def _stop_async(self, server=None):
        """Останавливаем дочерний MCP-сервер в фоне, чтобы окно настроек не подвисало."""
        def _work():
            try:
                winmcp.stop(server)
            finally:
                self.bus.changed.emit()
        threading.Thread(target=_work, daemon=True).start()

    def _agent_toggled(self, on):
        if not on:
            self.cfg["agent_on"] = False
            self.save_cfg()
            self._stop_async()                        # агент выключили — серверы останавливаем без фриза UI
            self._refresh()
            return
        if not agentaccess.accepted(self.cfg):
            if not ask_consent(self, self.accent, dark=self._dark):
                self.enable.blockSignals(True)
                self.enable.setChecked(False)
                self.enable.blockSignals(False)
                return
            agentaccess.accept(self.cfg)
        self.cfg["agent_on"] = True
        self.save_cfg()
        self._start_enabled()
        self._refresh()

    def _server_toggled(self, server, on):
        self.cfg[winmcp.GATE[server]] = bool(on)
        self.save_cfg()
        if not on:
            self._stop_async(server)                  # выключили — этот сервер останавливаем в фоне
        elif agentaccess.can_run(self.cfg):
            self._start_enabled()
        self._refresh()
