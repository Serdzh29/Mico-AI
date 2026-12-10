"""Боковое меню настроек: разделы слева, содержимое справа. Заменяет полоску вкладок.
Интерфейс повторяет нужное от QTabWidget (addTab, count, widget, setTabEnabled…), поэтому поиск и страницы не меняются."""
import time
from PyQt6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QRect, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                             QScrollArea, QSizePolicy, QStackedWidget, QStyledItemDelegate, QVBoxLayout, QWidget)
from PyQt6.QtGui import QColor, QIcon, QPainter
from ui import icons as uiicons
from ui import winter
import i18n


class _Veil(QWidget):
    """Лёгкая завеса цвета фона: при смене раздела она тает за доли секунды, и новый раздел «проявляется».
    Раньше прошлый раздел целиком снимался в картинку и ещё двигался новый — на больших страницах это вешало интерфейс."""

    def __init__(self, color, parent):
        super().__init__(parent)
        self.color, self.k = color, 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        p = QPainter(self)
        c = QColor(self.color)
        c.setAlphaF(max(0.0, min(1.0, self.k)))
        p.fillRect(self.rect(), c)
        p.end()


class _Ghost(QWidget):
    """Снимок прошлого раздела поверх нового: плавно тает и уезжает влево. Рисуем картинку с прозрачностью —
    это дешевле эффекта прозрачности на большом окне, поэтому переход идёт ровно и в развёрнутом окне."""

    def __init__(self, pix, parent):
        super().__init__(parent)
        self.pix, self.k = pix, 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setOpacity(max(0.0, self.k))
        p.drawPixmap(round(-(1 - self.k) * 24), 0, self.pix)
        p.end()

SLIDE_MS = 240                       # сколько длится переезд полоски от пункта к пункту
PAGE_MS = 240                        # сколько длится переезд нового раздела
SLIDE_PX = 48                        # с какого расстояния справа въезжает раздел
ICON_MS = 1000                        # сколько длится анимация иконки раздела (мягко, без рывков)


class _NavDelegate(QStyledItemDelegate):
    """Пункт меню рисует стиль целиком: фон, текст и иконку. Полоску рисует SideTabs.
    Иконку не рисуем сами поверх пункта: иначе её место расходилось с остальными иконками.
    Анимация иконки — это смена обычной иконки на её кадры, так что все иконки стоят одинаково."""
    accent = "#4cc2c4"
    icon_color = "#9a9a9a"


class _HomeTile(QFrame):
    """Карточка раздела на главном экране настроек (в стиле Параметров Windows): иконка, название, список поднастроек.
    При наведении мыши иконка проигрывает плавную векторную анимацию, а карточка мягко подсвечивается."""
    clicked = pyqtSignal(int)
    FRAMES = 32

    def __init__(self, index, title, subtitle, icon_name, icon_color, accent, sub_count=0, parent=None):
        super().__init__(parent)
        self.index = index
        self.icon_name = icon_name
        self._icon_color = icon_color
        self._accent = accent
        self._frames = None
        self.setObjectName("homeTile")
        self.setProperty("hovered", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(108)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 15, 15, 15)
        lay.setSpacing(14)
        self._icon_lbl = QLabel()
        self._icon_lbl.setObjectName("homeTileIcon")
        self._icon_lbl.setFixedSize(48, 48)
        self._icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setContentsMargins(0, 1, 0, 0)
        col.setSpacing(5)
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)
        self._title_lbl = QLabel(title)
        self._title_lbl.setObjectName("homeTileTitle")
        self._title_lbl.setWordWrap(False)
        top_row.addWidget(self._title_lbl, 1)
        if sub_count:
            cnt = QLabel(str(sub_count))
            cnt.setObjectName("homeTileCount")
            top_row.addWidget(cnt, 0, Qt.AlignmentFlag.AlignVCenter)
        self._chev = QLabel("›")
        self._chev.setObjectName("homeTileChev")
        self._chev.setProperty("hovered", False)
        top_row.addWidget(self._chev, 0, Qt.AlignmentFlag.AlignVCenter)
        col.addLayout(top_row)
        short_sub = subtitle if len(subtitle) <= 68 else subtitle[:65].rstrip(" ,") + "…"
        self._sub_lbl = QLabel(short_sub)
        self._sub_lbl.setObjectName("homeTileSub")
        self._sub_lbl.setWordWrap(True)
        col.addWidget(self._sub_lbl)
        col.addStretch(1)
        lay.addLayout(col, 1)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(820)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._on_frame)
        self._anim.finished.connect(self._set_still)
        self._set_still()

    def set_subtitle(self, text):
        self._sub_lbl.setText(text)

    def set_colors(self, icon_color, accent):
        self._icon_color = icon_color
        self._accent = accent
        self._frames = None
        if self._anim.state() != QVariantAnimation.State.Running:
            self._set_still()

    def _set_still(self):
        if self.icon_name:
            self._icon_lbl.setPixmap(uiicons.icon(self.icon_name, self._icon_color, 24).pixmap(24, 24))

    def _ensure_frames(self):
        if self._frames is None and self.icon_name:
            uiicons.set_anim_accent(self._accent)
            try:
                self._frames = [
                    uiicons.icon_frame(self.icon_name, self._icon_color, i / (self.FRAMES - 1), 24).pixmap(24, 24)
                    for i in range(self.FRAMES)
                ]
            except Exception:
                still = uiicons.icon(self.icon_name, self._icon_color, 24).pixmap(24, 24)
                self._frames = [still] * self.FRAMES
        return self._frames

    def _on_frame(self, v):
        frames = self._ensure_frames()
        if frames:
            idx = max(0, min(len(frames) - 1, int(round(float(v) * (len(frames) - 1)))))
            self._icon_lbl.setPixmap(frames[idx])

    def _set_hovered(self, on):
        if self.property("hovered") != bool(on):
            self.setProperty("hovered", bool(on))
            self._chev.setProperty("hovered", bool(on))
            self.style().unpolish(self)
            self.style().polish(self)
            self._chev.style().unpolish(self._chev)
            self._chev.style().polish(self._chev)
            self.update()

    def enterEvent(self, e):
        self._set_hovered(True)
        if self.icon_name and self._anim.state() != QVariantAnimation.State.Running:
            self._ensure_frames()
            self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._set_hovered(False)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.index)
        super().mouseReleaseEvent(e)


class _SearchResultRow(QFrame):
    """Строка результата глобального поиска по всем настройкам и поднастройкам."""
    picked = pyqtSignal(int, object, object)

    def __init__(self, tab_i, panel, widget, title, desc, crumb, icon_name, icon_color, parent=None):
        super().__init__(parent)
        self._tab_i = tab_i
        self._panel = panel
        self._widget = widget
        self.setObjectName("searchResultRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)
        ic = QLabel()
        ic.setFixedSize(30, 30)
        ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if icon_name:
            ic.setPixmap(uiicons.icon(icon_name, icon_color, 18).pixmap(18, 18))
        lay.addWidget(ic, 0, Qt.AlignmentFlag.AlignVCenter)
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("cardTitle")
        t.setWordWrap(True)
        col.addWidget(t)
        if desc:
            d = QLabel(desc)
            d.setObjectName("hint")
            d.setWordWrap(True)
            col.addWidget(d)
        lay.addLayout(col, 1)
        badge = QLabel(crumb)
        badge.setObjectName("searchCrumb")
        lay.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.picked.emit(self._tab_i, self._panel, self._widget)
        super().mouseReleaseEvent(e)


class SideTabs(QWidget):
    home_opened = pyqtSignal()
    category_opened = pyqtSignal(int)
    search_result_picked = pyqtSignal(int, object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._names = []
        self._icons = []
        self._tiles = []
        self._icon_color = "#9a9a9a"             # нейтральный серый: подходит светлой и тёмной теме
        self._anim_item = None                   # пункт, чья иконка сейчас оживает
        self._winter = False                     # зимний вид: снежные значки и сугробы внизу меню
        self._frames = {}                        # готовые кадры анимаций иконок: рисуем один раз, потом только подставляем
        self._before_search = 0                  # режим до начала поиска (0 — Главная, 1 — Раздел)
        self._nav = QListWidget()
        self._nav.setObjectName("sideNav")
        self._nav.setFixedWidth(212)
        self._nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._delegate = _NavDelegate(self._nav)
        self._nav.setItemDelegate(self._delegate)
        self._nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._nav.setIconSize(QSize(18, 18))
        self._nav.hide()                         # скрыт в режиме плиток-главной (поднастройки — на правой панели внутри раздела)
        self._fx_timer = QTimer(self)            # ход анимации иконки: кадр каждые 16 мс, время считаем сами
        self._fx_timer.setInterval(16)
        self._fx_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._fx_timer.timeout.connect(self._tick_icon)
        self._fx_t0 = 0.0
        self._title = QLabel()
        self._title.setObjectName("crumbCat")
        self._stack = QStackedWidget()

        # --- Режим 0: Главный экран настроек (сетка блоков с иконками и анимацией при наведении) ---
        self._home_scroll = QScrollArea()
        self._home_scroll.setWidgetResizable(True)
        self._home_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._home_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        home_host = QWidget()
        home_host.setObjectName("cardHost")
        hv_outer = QHBoxLayout(home_host)
        hv_outer.setContentsMargins(8, 6, 8, 12)
        hv_outer.addStretch(1)
        home_center = QWidget()
        home_center.setObjectName("cardHost")
        home_center.setMaximumWidth(1080)
        home_center.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        hv = QVBoxLayout(home_center)
        hv.setContentsMargins(4, 6, 4, 8)
        hv.setSpacing(12)
        badge_row = QHBoxLayout()
        badge_row.addStretch(1)
        home_badge = QLabel(i18n.t("MICO AI · НАСТРОЙКИ"))
        home_badge.setObjectName("homeBadge")
        home_badge.setWordWrap(False)
        home_badge.setFixedHeight(22)
        home_badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        badge_row.addWidget(home_badge)
        badge_row.addStretch(1)
        hv.addLayout(badge_row)
        self._home_title = QLabel(i18n.t("Параметры Mico"))
        self._home_title.setObjectName("homeTitle")
        self._home_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hv.addWidget(self._home_title)
        self._home_sub = QLabel(i18n.t("Выбери раздел ниже или найди любой параметр через поиск сверху"))
        self._home_sub.setObjectName("homeSubtitle")
        self._home_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hv.addWidget(self._home_sub)
        self._home_grid = QGridLayout()
        self._home_grid.setContentsMargins(0, 12, 0, 0)
        self._home_grid.setHorizontalSpacing(16)
        self._home_grid.setVerticalSpacing(16)
        for c in range(3):
            self._home_grid.setColumnStretch(c, 1)
        hv.addLayout(self._home_grid)
        hv.addStretch(1)
        hv_outer.addWidget(home_center, 10)
        hv_outer.addStretch(1)
        self._home_scroll.setWidget(home_host)

        # --- Режим 1: Внутри раздела (сверху кнопка «Домой» + хлебная крошка, ниже страница с правой панелью поднастроек) ---
        self._detail_page = QWidget()
        dv = QVBoxLayout(self._detail_page)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(10)
        dhead = QHBoxLayout()
        dhead.setContentsMargins(2, 0, 2, 0)
        dhead.setSpacing(10)
        self._home_btn = QPushButton(i18n.t("Домой"))
        self._home_btn.setObjectName("homeBtn")
        self._home_btn.setIcon(uiicons.icon("home", self._icon_color, 16))
        self._home_btn.setIconSize(QSize(16, 16))
        self._home_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._home_btn.clicked.connect(self.show_home)
        dhead.addWidget(self._home_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        sep = QLabel("›")
        sep.setObjectName("crumbCat")
        dhead.addWidget(sep, 0, Qt.AlignmentFlag.AlignVCenter)
        dhead.addWidget(self._title, 0, Qt.AlignmentFlag.AlignVCenter)
        dhead.addStretch(1)
        dv.addLayout(dhead)
        dv.addWidget(self._stack, 1)

        # --- Режим 2: Глобальные результаты поиска по всем настройкам ---
        self._search_page = QWidget()
        sv = QVBoxLayout(self._search_page)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(10)
        shead = QHBoxLayout()
        shead.setContentsMargins(2, 0, 2, 0)
        shead.setSpacing(10)
        self._search_home_btn = QPushButton(i18n.t("Домой"))
        self._search_home_btn.setObjectName("homeBtn")
        self._search_home_btn.setIcon(uiicons.icon("home", self._icon_color, 16))
        self._search_home_btn.setIconSize(QSize(16, 16))
        self._search_home_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._search_home_btn.clicked.connect(self.show_home)
        shead.addWidget(self._search_home_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self._search_count = QLabel()
        self._search_count.setObjectName("crumbCat")
        shead.addWidget(self._search_count, 1, Qt.AlignmentFlag.AlignVCenter)
        sv.addLayout(shead)
        self._search_scroll = QScrollArea()
        self._search_scroll.setWidgetResizable(True)
        self._search_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._search_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._search_host = QWidget()
        self._search_host.setObjectName("cardHost")
        self._search_list = QVBoxLayout(self._search_host)
        self._search_list.setContentsMargins(2, 2, 8, 8)
        self._search_list.setSpacing(8)
        self._search_list.addStretch(1)
        self._search_scroll.setWidget(self._search_host)
        sv.addWidget(self._search_scroll, 1)

        self._modes = QStackedWidget()
        self._modes.addWidget(self._home_scroll)      # 0 — Главная
        self._modes.addWidget(self._detail_page)      # 1 — Раздел
        self._modes.addWidget(self._search_page)      # 2 — Поиск
        self._modes.setCurrentIndex(0)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._nav)
        lay.addWidget(self._modes, 1)
        self._nav.currentRowChanged.connect(self._show_row)
        # Полоска у выбранного пункта: один виджет, который плавно переезжает к нужному пункту (как в видео).
        self._bar = QFrame(self._nav.viewport())
        self._bar.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._bar.setObjectName("navBar")
        self._slide = QPropertyAnimation(self._bar, b"geometry", self)
        self._slide.setDuration(SLIDE_MS)
        self._slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._set_bar_color(self._delegate.accent)
        self._nav.verticalScrollBar().valueChanged.connect(lambda _v: self._move_bar(animate=False))
        self._page_anim = None                   # текущее проявление раздела (одно за раз)

    FRAMES = 64

    def _animate_icon(self, row):
        """Иконка выбранного раздела проигрывает свою анимацию при КАЖДОМ нажатии. Раньше её вели через QVariantAnimation, и
        повторный запуск мог не сработать; теперь ход времени считаем сами, и новая анимация всегда начинается с нуля."""
        item = self._nav.item(row) if row >= 0 else None
        if item is None or item.data(Qt.ItemDataRole.UserRole) not in uiicons.ANIMATED:
            return
        self._stop_icon_fx()                      # прошлая анимация гасится сразу, её значок встаёт на место
        self._anim_item = item
        self._fx_t0 = time.monotonic()
        self._fx_timer.start()
        self._tick_icon()

    def _stop_icon_fx(self):
        self._fx_timer.stop()
        item, self._anim_item = self._anim_item, None
        if item is not None:
            name = item.data(Qt.ItemDataRole.UserRole)
            item.setIcon(self._static_icon(name))                        # обычная иконка

    def _tick_icon(self):
        item = self._anim_item
        if item is None:
            self._fx_timer.stop()
            return
        u = (time.monotonic() - self._fx_t0) / (ICON_MS / 1000.0)
        if u >= 1.0:
            self._stop_icon_fx()
            return
        item.setIcon(self._frame_icon(item.data(Qt.ItemDataRole.UserRole), u))

    def _frame_icon(self, name, v):
        """Кадр анимации из кэша: рисуется один раз (в двойном размере, поэтому края гладкие), потом только подставляется."""
        key = (name, self._icon_color, uiicons.ANIM_ACCENT, self._winter)
        frames = self._frames.get(key)
        if frames is None:
            col = self._icon_color                      # зимой — тот же цвет, что у остальных значков (цвет Mico)
            frames = [uiicons.icon_frame(name, col, i / (self.FRAMES - 1), 36) for i in range(self.FRAMES)]
            self._frames[key] = frames
        return frames[max(0, min(self.FRAMES - 1, int(round(v * (self.FRAMES - 1)))))]

    def addTab(self, widget, title, icon=None, subtitle=None):
        idx = self._stack.count()
        self._stack.addWidget(widget)
        self._names.append(title)
        self._icons.append(icon)
        item = QListWidgetItem(title)
        if icon:
            item.setIcon(self._static_icon(icon))
            item.setData(Qt.ItemDataRole.UserRole, icon)      # по имени рисуем анимированную версию
            item.setSizeHint(QSize(0, 44))
        self._nav.addItem(item)
        if subtitle is None and hasattr(widget, "subtitles_text"):
            subtitle = widget.subtitles_text()
        sub_count = len(widget.section_titles()) if hasattr(widget, "section_titles") else 0
        tile = _HomeTile(idx, title, subtitle or "", icon, self._icon_color, self._delegate.accent, sub_count=sub_count)
        tile.clicked.connect(self.open_category)
        self._tiles.append(tile)
        self._home_grid.addWidget(tile, idx // 3, idx % 3)
        if self._nav.count() == 1:
            self._nav.setCurrentRow(0)
        return idx

    def show_home(self):
        """Возврат на главный экран настроек (сетка разделов)."""
        if self._modes.currentIndex() != 0:
            self._modes.setCurrentIndex(0)
            self._home_scroll.verticalScrollBar().setValue(0)
            self.home_opened.emit()

    def is_home(self):
        return self._modes.currentIndex() == 0

    def open_category(self, row, animate=True):
        """Открывает выбранный отдел настроек (внутри — правая панель поднастроек и кнопка «Домой»)."""
        if not (0 <= row < len(self._names)):
            return
        self._modes.setCurrentIndex(1)
        self._instant = not animate
        try:
            if self._nav.currentRow() == row:
                self._show_row(row)
            else:
                self._nav.setCurrentRow(row)
        finally:
            self._instant = False
        self.category_opened.emit(row)

    def show_search_results(self, results, query=""):
        """Показывает список совпадений глобального поиска по всем отделам и поднастройкам."""
        if results is None:
            if self._modes.currentIndex() == 2:
                self._modes.setCurrentIndex(self._before_search)
            return
        if self._modes.currentIndex() != 2:
            self._before_search = self._modes.currentIndex()
        while self._search_list.count() > 1:
            it = self._search_list.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        if results:
            self._search_count.setText(i18n.t("Найдено параметров: ") + str(len(results)))
            for r in results:
                row_w = _SearchResultRow(
                    r["tab"], r["panel"], r.get("widget"), r["title"], r.get("desc", ""),
                    r["crumb"], r.get("icon"), self._icon_color,
                )
                row_w.picked.connect(self.search_result_picked.emit)
                self._search_list.insertWidget(self._search_list.count() - 1, row_w)
        else:
            self._search_count.setText(i18n.t("Ничего не нашлось. Попробуй другое слово."))
            empty = QLabel(i18n.t("По запросу «") + str(query) + i18n.t("» ничего не найдено."))
            empty.setObjectName("hint")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setContentsMargins(0, 32, 0, 0)
            self._search_list.insertWidget(0, empty)
        self._modes.setCurrentIndex(2)
        self._search_scroll.verticalScrollBar().setValue(0)

    def tab_title(self, i):
        return self._names[i] if 0 <= i < len(self._names) else ""

    def tab_icon(self, i):
        return self._icons[i] if 0 <= i < len(self._icons) else None

    def _show_row(self, row):
        if 0 <= row < len(self._names):
            old = self._stack.currentWidget()
            animate = (self.isVisible() and old is not None and self._stack.indexOf(old) != row
                       and not getattr(self, "_instant", False))
            color = self._bg_color(old) if animate else None
            self._stack.setCurrentIndex(row)
            self._title.setText(self._names[row])          # заголовок без анимации отступа: она пересчитывала всю страницу каждый кадр
            self._move_bar(animate=self.isVisible())
            if animate:
                try:
                    self._veil_in(color)
                except RuntimeError:
                    self._veil = None                      # любой сбой завесы не должен лишать раздел анимации иконки
                self._animate_icon(row)                    # выбранный раздел — его иконка оживает

    def _bg_color(self, page):
        """Цвет фона страницы: берём один пиксель, а не снимаем всю страницу."""
        try:
            img = page.grab(QRect(2, 2, 2, 2)).toImage()
            c = img.pixelColor(0, 0)
            if c.alpha() > 0:
                return c
        except Exception:
            pass
        return self.window().palette().window().color()

    def _veil_in(self, color):
        """Новый раздел проявляется из-под завесы: дёшево и без подвисаний."""
        if getattr(self, "_veil_anim", None) is not None:
            self._veil_anim.stop()
        old_veil = getattr(self, "_veil", None)
        self._veil = None
        if old_veil is not None:
            try:
                old_veil.deleteLater()
            except RuntimeError:                  # прошлая завеса уже удалена после своей анимации: это нормально
                pass
        veil = _Veil(color, self._stack)
        veil.setGeometry(self._stack.rect())
        veil.show()
        veil.raise_()
        anim = QVariantAnimation(self)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setDuration(PAGE_MS)
        anim.setEasingCurve(QEasingCurve.Type.InOutSine)

        def step(v):
            veil.k = float(v)
            veil.update()
        anim.valueChanged.connect(step)

        def done():
            if self._veil is veil:
                self._veil = None                 # ссылку отпускаем сразу: на следующем переключении к удалённой завесе не обращаемся
            try:
                veil.deleteLater()
            except RuntimeError:
                pass
        anim.finished.connect(done)
        self._veil, self._veil_anim = veil, anim
        anim.start()

    def _prewarm(self, i=0):
        """Пока человек читает первую страницу, остальные тихо готовятся (стили, раскладка): первое открытие уже не тормозит."""
        if i >= self._stack.count() or not self.isVisible():
            return
        page = self._stack.widget(i)
        try:
            page.ensurePolished()
            for w in page.findChildren(QWidget):
                w.ensurePolished()
            if page.layout() is not None:
                page.layout().activate()
        except RuntimeError:
            return
        QTimer.singleShot(30, lambda: self._prewarm(i + 1))

    def _ghost_from(self, old):
        try:
            pix = old.grab()
        except Exception:
            return
        if getattr(self, "_ghost", None) is not None:
            self._ghost.deleteLater()
        g = _Ghost(pix, self._stack)
        g.setGeometry(0, 0, self._stack.width(), self._stack.height())
        g.show()
        g.raise_()
        self._ghost = g
        anim = QVariantAnimation(self)
        anim.setDuration(int(PAGE_MS * 0.8))
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.InOutSine)

        def step(v):
            g.k = float(v)
            g.update()

        def done():
            g.deleteLater()
            if getattr(self, "_ghost", None) is g:
                self._ghost = None
        anim.valueChanged.connect(step)
        anim.finished.connect(done)
        self._ghost_anim = anim
        anim.start()

    def _fade_in_page(self, page):
        """Раздел мягко въезжает справа. Без эффекта прозрачности: тот дорогой на большом окне (особенно развёрнутом)
        и из-за него переключение раздела дёргалось. Сдвиг position дешёвый и идёт ровно."""
        if self._page_anim is not None:
            self._page_anim.stop()
            self._page_anim = None
        if page is None:
            return
        from ui import motion
        motion.hold(PAGE_MS + 60)                             # снег стоит, пока раздел въезжает
        start = QPoint(SLIDE_PX, 0)
        page.move(start)
        anim = QPropertyAnimation(page, b"pos", self)
        anim.setDuration(PAGE_MS)
        anim.setStartValue(start)
        anim.setEndValue(QPoint(0, 0))
        anim.setEasingCurve(QEasingCurve.Type.InOutSine)      # ровный разгон и ровная остановка: без «торможения» в конце

        def done():
            if self._page_anim is anim:
                self._page_anim = None
                page.move(0, 0)
        anim.finished.connect(done)
        self._page_anim = anim
        anim.start()

    def _set_bar_color(self, color):
        self._bar.setStyleSheet(f"QFrame#navBar {{ background:{color}; border-radius:1px; }}")

    def _target_rect(self, row):
        """Куда встаёт полоска: узкая вертикальная черта у левого края выбранного пункта."""
        item = self._nav.item(row)
        if item is None:
            return None
        r = self._nav.visualItemRect(item)
        return QRect(r.left() + 1, r.top() + 9, 3, max(0, r.height() - 18))

    def _move_bar(self, animate=True):
        row = self._nav.currentRow()
        target = self._target_rect(row) if row >= 0 else None
        if target is None:
            self._bar.hide()
            return
        self._bar.show()
        self._bar.raise_()
        self._slide.stop()
        if animate and self._bar.geometry() != target and not self._bar.geometry().isNull():
            self._slide.setStartValue(self._bar.geometry())
            self._slide.setEndValue(target)
            self._slide.start()
        else:
            self._bar.setGeometry(target)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, lambda: self._move_bar(animate=False))   # после первой расстановки пунктов
        if not getattr(self, "_warmed", False):
            self._warmed = True
            QTimer.singleShot(400, self._prewarm)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._move_bar(animate=False)

    def set_accent(self, color):
        """Цвет полоски у выбранного раздела — тот же, что выбрал пользователь в Windows."""
        self._delegate.accent = color
        uiicons.set_anim_accent(color)                 # эффекты анимации иконок — цвета Mico
        self._set_bar_color(color)
        for tile in self._tiles:
            tile.set_colors(self._icon_color, color)
        for i in range(self._stack.count()):
            w = self._stack.widget(i)
            if hasattr(w, "set_accent"):
                w.set_accent(self._icon_color)

    def _static_icon(self, name):
        """Обычная иконка раздела. Цвет один для всех тем и для зимы: цвет Mico."""
        return uiicons.icon(name, self._icon_color, 18)

    def set_winter(self, on, scene=True):
        """Зимний вид меню: снежные значки. Сцена с ёлками, снеговиком и сугробом — только если scene=True (в настройках её нет)."""
        on = bool(on)
        want_scene = bool(scene) and on
        if on == self._winter and getattr(self, "_scene_on", None) == want_scene:
            return
        self._winter = on
        self._scene_on = want_scene
        self._stop_icon_fx()
        for i in range(self._nav.count()):
            item = self._nav.item(i)
            name = item.data(Qt.ItemDataRole.UserRole)
            if name:
                item.setIcon(self._static_icon(name))
        sc = getattr(self, "_scene", None)
        if not want_scene:
            if sc is not None:
                sc.hide()
            return
        if sc is None:
            self._wcfg = {"winter_ui": on}

            def bottom():
                n = self._nav.count()
                return self._nav.visualItemRect(self._nav.item(n - 1)).bottom() if n else 0
            self._scene = winter.WinterScene(self._nav.viewport(), self._wcfg, top_fn=bottom)
        self._wcfg["winter_ui"] = on
        self._scene.sync()

    def set_icon_color(self, color):
        self._icon_color = color
        self._delegate.icon_color = color
        self._home_btn.setIcon(uiicons.icon("home", color, 16))
        self._search_home_btn.setIcon(uiicons.icon("home", color, 16))
        for tile in self._tiles:
            tile.set_colors(color, self._delegate.accent)
        for i in range(self._stack.count()):
            w = self._stack.widget(i)
            if hasattr(w, "set_accent"):
                w.set_accent(color)
        if self._winter:
            return                                             # зимой значки ледяные, цвет темы им не нужен
        for i in range(self._nav.count()):                 # уже добавленные иконки берут новый цвет
            item = self._nav.item(i)
            name = item.data(Qt.ItemDataRole.UserRole)
            if name:
                item.setIcon(self._static_icon(name))

    def count(self):
        return self._stack.count()

    def widget(self, i):
        return self._stack.widget(i)

    def indexOf(self, w):
        return self._stack.indexOf(w)

    def currentIndex(self):
        return self._stack.currentIndex()

    def setCurrentIndex(self, i, animate=True):
        """animate=False — без завесы и значка (поиск по настройкам переключает вкладки на каждую букву)."""
        self.open_category(i, animate=animate)

    def setTabEnabled(self, i, on):
        item = self._nav.item(i)
        if item is None:
            return
        flags = item.flags()
        item.setFlags(flags | Qt.ItemFlag.ItemIsEnabled if on else flags & ~Qt.ItemFlag.ItemIsEnabled)
        item.setHidden(not on)                            # пункт без совпадений не висит серым в списке
