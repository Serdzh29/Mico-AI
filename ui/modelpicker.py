"""Выбор модели Mico карточками: название, описание и отметка у выбранной.

Виджет повторяет нужные методы QComboBox (addItem, currentData, findData, setCurrentIndex, itemData, setItemText),
поэтому старый код окна настроек работает без переделки. Описание передаётся третьим аргументом addItem.
"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget


class ModelCard(QFrame):
    """Одна карточка. Нажатие на любое место выбирает модель."""

    def __init__(self, title, desc, on_pick, accent, dark=True):
        super().__init__()
        self._on_pick = on_pick
        self._accent = accent
        self._dark = dark
        self._selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("modelCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)
        self.title = QLabel(title)
        self.title.setObjectName("modelCardTitle")
        self.desc = QLabel(desc)
        self.desc.setWordWrap(True)
        self.desc.setObjectName("modelCardDesc")
        lay.addWidget(self.title)
        lay.addWidget(self.desc)
        self.setMinimumHeight(118)
        self.set_selected(False)

    def set_selected(self, on):
        self._selected = bool(on)
        border = self._accent if self._selected else ("rgba(255,255,255,0.14)" if self._dark else "rgba(0,0,0,0.14)")
        ink = "#f4f4f4" if self._dark else "#1a1a1a"
        sub = "#c4c4c4" if self._dark else "#4a4a4a"
        title_c = self._accent if self._selected else ink
        self.setStyleSheet(
            f"QFrame#modelCard {{ background: transparent; border: 2px solid {border}; border-radius: 14px; }}"
            f"QLabel#modelCardTitle {{ font-weight: 600; font-size: 14px; color: {title_c}; background: transparent; border: none; }}"
            f"QLabel#modelCardDesc {{ font-size: 12px; color: {sub}; background: transparent; border: none; }}")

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
        self._index = -1
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(6)

    def _group(self, title):
        if title not in self._groups:
            if title:
                head = QLabel(title)
                head.setObjectName("modelGroupTitle")
                ink = "#f4f4f4" if self._dark else "#1a1a1a"
                head.setStyleSheet(f"QLabel#modelGroupTitle {{ font-weight: 700; font-size: 15px; color: {ink}; "
                                   "background: transparent; border: none; padding: 6px 2px 0 2px; }")
                self._root.addWidget(head)
            host = QWidget()
            grid = QGridLayout(host)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(10)
            for c in range(self.COLUMNS):
                grid.setColumnStretch(c, 1)
            self._root.addWidget(host)
            self._groups[title] = [grid, 0]
        return self._groups[title]

    def addItem(self, text, data=None, desc="", group=None):
        i = len(self._items)
        card = ModelCard(text, desc or "", lambda i=i: self.setCurrentIndex(i), self._accent, self._dark)
        self._items.append([text, data, desc or "", card])
        entry = self._group(group)
        grid, n = entry
        grid.addWidget(card, n // self.COLUMNS, n % self.COLUMNS)
        entry[1] = n + 1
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
    под каждым — модели, у выбранной галочка и цвет Mico. Закрывается щелчком мимо или клавишей Esc.
    groups: [(заголовок, [(id, название, описание)])]; выбор — через on_pick(id)."""

    def __init__(self, groups, current, on_pick, accent="#5b8cff", dark=True, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        bg = "#2B2B2B" if dark else "#FFFFFF"
        stroke = "#3A3A3A" if dark else "#E0E0E0"
        ink = "#FFFFFF" if dark else "#1A1A1A"
        muted = "#A6A6A6" if dark else "#5D5D5D"
        hover = "#363636" if dark else "#F0F0F0"
        self.setObjectName("modelMenu")
        self.setStyleSheet(
            f"QFrame#modelMenu {{ background: {bg}; border: 1px solid {stroke}; border-radius: 14px; }}"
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
