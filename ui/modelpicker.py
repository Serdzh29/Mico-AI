"""Выбор модели Mico карточками: название, описание и отметка у выбранной.

Виджет повторяет нужные методы QComboBox (addItem, currentData, findData, setCurrentIndex, itemData, setItemText),
поэтому старый код окна настроек работает без переделки. Описание передаётся третьим аргументом addItem.
"""
from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget


class ModelCard(QFrame):
    """Одна карточка модели с современным градиентом, мягкой подсветкой при наведении и меткой выбранной."""

    def __init__(self, title, desc, on_pick, accent, dark=True):
        super().__init__()
        self._on_pick = on_pick
        self._accent = accent
        self._dark = dark
        self._selected = False
        self._hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("modelCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.title = QLabel(title)
        self.title.setObjectName("modelCardTitle")
        top.addWidget(self.title, 1)
        self._badge = QLabel("• Активна")
        self._badge.setObjectName("modelCardBadge")
        self._badge.setVisible(False)
        top.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(top)
        self.desc = QLabel(desc)
        self.desc.setWordWrap(True)
        self.desc.setObjectName("modelCardDesc")
        lay.addWidget(self.desc)
        lay.addStretch(1)
        self.setMinimumHeight(112)
        self.set_selected(False)

    def apply_theme(self, dark, accent):
        self._dark = bool(dark)
        self._accent = str(accent or "#FFCFA3")
        self.set_selected(self._selected)

    def enterEvent(self, e):
        self._hovered = True
        self.set_selected(self._selected)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.set_selected(self._selected)
        super().leaveEvent(e)

    def set_selected(self, on):
        self._selected = bool(on)
        self._badge.setVisible(self._selected)
        c = QColor(self._accent)
        r, g, b = c.red(), c.green(), c.blue()
        if self._selected:
            bg = (f"qlineargradient(x1:0,y1:0,x2:1,y2:1,"
                  f"stop:0 rgba({r},{g},{b},{0.22 if self._dark else 0.16}),"
                  f"stop:1 rgba({r},{g},{b},{0.07 if self._dark else 0.05}))")
            border = f"1.5px solid {self._accent}"
        elif self._hovered:
            bg = ("qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #2E2C29,stop:1 #242320)"
                  if self._dark else
                  "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #f4f2ee)")
            border = f"1.5px solid rgba({r},{g},{b},0.55)"
        else:
            bg = ("qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #252422,stop:1 #1D1C1A)"
                  if self._dark else
                  "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #faf9f7)")
            border = f"1px solid {'#353330' if self._dark else '#e3e0da'}"
        ink = "#F5F4F2" if self._dark else "#191816"
        sub = "#A29E98" if self._dark else "#66625c"
        title_c = self._accent if (self._selected and self._dark) else ink
        on_acc = "#181412" if (0.299 * r + 0.587 * g + 0.114 * b) > 155 else "#ffffff"
        self.setStyleSheet(
            f"QFrame#modelCard {{ background: {bg}; border: {border}; border-radius: 14px; }}"
            f"QLabel#modelCardTitle {{ font-weight: 700; font-size: 14.5px; color: {title_c}; background: transparent; border: none; }}"
            f"QLabel#modelCardDesc {{ font-size: 12px; color: {sub}; background: transparent; border: none; }}"
            f"QLabel#modelCardBadge {{ font-size: 11px; font-weight: 700; color: {on_acc}; background: {self._accent}; "
            f"border-radius: 8px; padding: 2px 8px; border: none; }}")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_pick()
        super().mousePressEvent(event)


class ModelCards(QWidget):
    """Карточки моделей по поколениям: над каждой группой заголовок («Mico-3», «Mico-2»), карточки — по три в ряд.
    Сигнал currentIndexChanged(int) — как у QComboBox. addItem(text, data, desc, group=None): без group заголовка нет."""

    currentIndexChanged = pyqtSignal(int)
    COLUMNS = 3

    def __init__(self, accent="#5b8cff", dark=True, parent=None):
        super().__init__(parent)
        self._accent = accent
        self._dark = dark
        self._items = []                             # [текст, данные, описание, карточка]
        self._groups = {}                            # заголовок группы -> (сетка, сколько карточек уже лежит)
        self._group_heads = []
        self._index = -1
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(6)

    _GROUP_TAGS = {
        "Mico-4": "4-е поколение · Флагман",
        "Mico-3.5": "Поколение 3.5 · Баланс и мощь",
        "Mico-3": "Поколение 3 · Точность и скорость",
        "Mico-2": "Поколение 2 · Креатив и на каждый день",
    }

    def _style_group_head(self, dot, head, tag):
        ink = "#f6f6fa" if self._dark else "#17181f"
        muted = "#9c9cae" if self._dark else "#62667a"
        dot.setStyleSheet(f"background: {self._accent}; border-radius: 4px;")
        head.setStyleSheet(f"QLabel#modelGroupTitle {{ font-weight: 700; font-size: 14.5px; color: {ink}; background: transparent; border: none; }}")
        tag.setStyleSheet(f"QLabel#modelGroupTag {{ font-size: 11.5px; color: {muted}; background: transparent; border: none; }}")

    def _group(self, title):
        if title not in self._groups:
            if title:
                row_w = QWidget()
                rh = QHBoxLayout(row_w)
                rh.setContentsMargins(2, 10, 2, 2)
                rh.setSpacing(8)
                dot = QLabel()
                dot.setFixedSize(8, 8)
                head = QLabel(title)
                head.setObjectName("modelGroupTitle")
                head.setWordWrap(False)
                tag = QLabel(self._GROUP_TAGS.get(title, ""))
                tag.setObjectName("modelGroupTag")
                tag.setWordWrap(False)
                tag.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
                self._style_group_head(dot, head, tag)
                rh.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
                rh.addWidget(head, 0, Qt.AlignmentFlag.AlignVCenter)
                rh.addWidget(tag, 0, Qt.AlignmentFlag.AlignVCenter)
                rh.addStretch(1)
                self._root.addWidget(row_w)
                self._group_heads.append((dot, head, tag))
            host = QWidget()
            grid = QGridLayout(host)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(12)
            for c in range(self.COLUMNS):
                grid.setColumnStretch(c, 1)
            self._root.addWidget(host)
            self._groups[title] = [grid, 0, []]
        return self._groups[title]

    def addItem(self, text, data=None, desc="", group=None):
        i = len(self._items)
        card = ModelCard(text, desc or "", lambda i=i: self.setCurrentIndex(i), self._accent, self._dark)
        self._items.append([text, data, desc or "", card])
        entry = self._group(group)
        grid, n, cards = entry
        cards.append(card)
        entry[1] = n + 1
        # Перераскладываем группу красиво: 1 карточка занимает 2/3 ширины (уверенно и ровно), 2+ — по колонкам
        while grid.count():
            grid.takeAt(0)
        if len(cards) == 1:
            grid.addWidget(cards[0], 0, 0, 1, 2)
        else:
            for k, c_w in enumerate(cards):
                grid.addWidget(c_w, k // self.COLUMNS, k % self.COLUMNS)
        if self._index < 0:
            self.setCurrentIndex(0, emit=False)
        return i

    def count(self):
        return len(self._items)

    def itemData(self, i):
        return self._items[i][1] if 0 <= i < len(self._items) else None

    def setItemText(self, i, text):
        if 0 <= i < len(self._items):
            self._items[i][0] = text
            self._items[i][3].title.setText(text)

    def findData(self, data):
        for i, item in enumerate(self._items):
            if item[1] == data:
                return i
        return -1

    def currentIndex(self):
        return self._index

    def currentData(self):
        return self.itemData(self._index)

    def apply_theme(self, dark, accent):
        self._dark = bool(dark)
        self._accent = str(accent or "#FFCFA3")
        for dot, head, tag in self._group_heads:
            self._style_group_head(dot, head, tag)
        for item in self._items:
            item[3].apply_theme(self._dark, self._accent)

    def setCurrentIndex(self, i, emit=True):
        if not (0 <= i < len(self._items)):
            return
        changed = i != self._index
        self._index = i
        for j, item in enumerate(self._items):
            item[3].set_selected(j == i)
        if changed and emit:
            self.currentIndexChanged.emit(i)

class ModelMenu(QFrame):
    """Выпадающий выбор модели у поля ввода: аккуратная панель с заголовками поколений «Mico-3» и «Mico-2»,
    под каждым — модели, у выбранной галочка и цвет Mico. Закрывается щелчком мимо, повторным нажатием на кнопку или Esc.
    groups: [(заголовок, [(id, название, описание)])]; выбор — через on_pick(id)."""

    closed = pyqtSignal()

    def __init__(self, groups, current, on_pick, accent="#5b8cff", dark=True, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        bg = "#21201E" if dark else "#FFFFFF"
        stroke = "#363430" if dark else "#E3E0DA"
        ink = "#F5F4F2" if dark else "#191816"
        muted = "#A29E98" if dark else "#66625C"
        hover = "#2E2C29" if dark else "#F2F0EC"
        self._bg_col = QColor(bg)
        self._edge_col = QColor(stroke)
        self.setObjectName("modelMenu")
        self.setStyleSheet(
            f"QFrame#modelMenu {{ background: transparent; border: none; }}"
            f"QLabel {{ background: transparent; border: none; color: {ink}; }}"
            f"QLabel#mmHead {{ font-size: 15px; font-weight: 700; padding: 8px 12px 2px 12px; }}"
            f"QLabel#mmName {{ font-size: 13px; font-weight: 600; }}"
            f"QLabel#mmDesc {{ font-size: 11px; color: {muted}; }}"
            f"QFrame#mmRow {{ background: transparent; border-radius: 10px; }}"
            f"QFrame#mmRow:hover {{ background: {hover}; }}"
            f"QFrame#mmLine {{ background: {stroke}; border: none; max-height: 1px; min-height: 1px; }}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._scroll = QScrollArea()                 # длинный список прокручивается: панель не заезжает на Mico сверху
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }"
                                   "QScrollBar:vertical { width: 8px; background: transparent; }"
                                   f"QScrollBar::handle:vertical {{ background: {stroke}; border-radius: 4px; min-height: 24px; }}"
                                   "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }")
        self._inner = QWidget()
        self._inner.setObjectName("mmInner")
        self._inner.setStyleSheet("QWidget#mmInner { background: transparent; }")
        self._scroll.setWidget(self._inner)
        outer.addWidget(self._scroll)
        lay = QVBoxLayout(self._inner)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(2)
        self._on_pick = on_pick
        for title, items in groups:
            head = QLabel(title)
            head.setObjectName("mmHead")
            lay.addWidget(head)
            for mid, name, desc in items:
                lay.addWidget(self._row(mid, name, desc, mid == current, accent, on_pick))
        self.setFixedWidth(340)                      # одна ширина для всех строк: подписи не обрезаются и не уезжают за край

    def fit(self, max_height):
        """Высота панели: по содержимому, но не больше max_height (дальше — прокрутка)."""
        want = self._inner.sizeHint().height() + 2
        self._scroll.setFixedHeight(max(120, min(want, int(max_height))))
        self.adjustSize()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, 14.0, 14.0)
        p.fillPath(path, self._bg_col)
        p.setPen(QPen(self._edge_col, 1.0))
        p.drawPath(path)
        p.end()

    def hideEvent(self, e):
        self.closed.emit()
        super().hideEvent(e)

    def _row(self, mid, name, desc, selected, accent, handler):
        row = _MenuRow(mid, handler, self)
        h = QHBoxLayout(row)
        h.setContentsMargins(12, 6, 12, 6)
        h.setSpacing(8)
        mark = QLabel("✓" if selected else "")
        mark.setFixedWidth(16)
        mark.setStyleSheet(f"color: {accent}; font-weight: 700; background: transparent; border: none;")
        col = QVBoxLayout()
        col.setSpacing(0)
        n = QLabel(name)
        n.setObjectName("mmName")
        n.setWordWrap(True)                          # длинная подпись переносится, а не обрезается
        if selected:
            n.setStyleSheet(f"color: {accent}; font-weight: 700; background: transparent; border: none;")
        col.addWidget(n)
        if desc:
            d = QLabel(desc.split(". ")[0].rstrip(".") + ".")
            d.setObjectName("mmDesc")
            d.setWordWrap(True)
            col.addWidget(d)
        h.addWidget(mark)
        h.addLayout(col, 1)
        return row


MASCOT_ZONE = 200                 # сверху у окна чата живёт Mico: панель выбора модели под него не заезжает


def place_near(menu, anchor_global, gap=6):
    """Ставит панель над полем ввода и не даёт ей выйти за экран: справа, слева и сверху остаётся отступ.
    Раньше панель открывалась от левого края кнопки и у правого края экрана (чат-панель сбоку) обрезалась."""
    from PyQt6.QtCore import QPoint
    from PyQt6.QtGui import QGuiApplication
    screen = QGuiApplication.screenAt(anchor_global) or QGuiApplication.primaryScreen()
    area = screen.availableGeometry() if screen else None
    if hasattr(menu, "fit"):
        room = (anchor_global.y() - gap - (area.top() + MASCOT_ZONE)) if area is not None else 420
        menu.fit(min(room, 520))
    menu.adjustSize()
    w, h = menu.width(), menu.height()
    x, y = anchor_global.x(), anchor_global.y() - h - gap
    if area is not None:
        x = max(area.left() + 8, min(x, area.right() - w - 8))
        if y < area.top() + 8:                       # сверху нет места — открываем под полем
            y = min(anchor_global.y() + gap + 30, area.bottom() - h - 8)
        y = max(area.top() + 8, y)
    menu.move(QPoint(int(x), int(y)))


class _MenuRow(QFrame):
    def __init__(self, mid, handler, menu):
        super().__init__()
        self.setObjectName("mmRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._mid, self._handler, self._menu = mid, handler, menu

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            menu, mid, handler = self._menu, self._mid, self._handler
            menu.close()
            handler(mid)
        super().mouseReleaseEvent(e)
