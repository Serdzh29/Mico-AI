"""Оформление окна настроек Mico AI в стиле макета: тёмная панель, карточки с иконками,
персиковый акцент (это цвет Mico AI), переключатели-пилюли, рамка с мягким свечением.
Здесь только внешний вид. Что сохраняется и как работает — в main.py (SettingsDialog).

Модуль не зависит от других модулей Mico, кроме theme, uiicons и i18n."""
import hashlib
import os
import string
import sys
import tempfile

from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (QAbstractItemView, QGridLayout, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QListWidget,
                             QListWidgetItem, QPushButton, QScrollArea, QSizePolicy, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget)

from ui import blob
import i18n
from ui import theme
from ui import icons as uiicons

# Палитра: тёплый нейтральный графит (тёмная, без синего оттенка) и чистый фарфор (светлая) + акцент Mico AI.
PALETTE = {
    True: {
        "bg": "#151413", "bg2": "#100F0E",
        "card": "#21201E", "card2": "#1B1A18",
        "row_bg": "#272523", "row_hover": "#302D2A",
        "side_top": "#1D1C1A", "side_bot": "#161514",
        "field": "#161514", "stroke": "#312F2C", "stroke_hi": "#413E3A",
        "text": "#F5F4F2", "muted": "#A29E98", "hover": "#2D2B28", "track": "#3E3B38",
    },
    False: {
        "bg": "#f5f4f2", "bg2": "#eceae6",
        "card": "#ffffff", "card2": "#faf9f7",
        "row_bg": "#faf9f7", "row_hover": "#f1efeb",
        "side_top": "#faf9f7", "side_bot": "#f0eee9",
        "field": "#ffffff", "stroke": "#e3e0da", "stroke_hi": "#d0ccc4",
        "text": "#191816", "muted": "#66625c", "hover": "#eeece7", "track": "#d8d4cc",
    },
}

QSS = string.Template("""
QDialog#settingsWin { background: transparent; }
QFrame#frame {
    background: qlineargradient(x1:0, y1:0, x2:0.75, y2:1, stop:0 $wash, stop:0.42 $bg, stop:1 $bg2);
    border: 1px solid $stroke_hi; border-radius: 16px; }
QLabel#winTitle { color: $text; font-size: 15px; font-weight: 700; letter-spacing: -0.2px; background: transparent; }
QLabel#pageTitle { color: $text; font-size: 22px; font-weight: 700; letter-spacing: -0.3px; background: transparent; padding: 0 0 2px 0; }
QLabel#cardTitle { color: $text; font-size: 14px; font-weight: 650; background: transparent; }
QLabel#previewName { color: $text; font-size: 15px; font-weight: 650; background: transparent; }
QLabel#hint, QLabel#settingDesc { color: $muted; font-family: "$family"; font-size: 12px; font-style: normal;
    font-weight: 400; border: none; padding: 0px; background: transparent; }
QLabel { color: $text; background: transparent; }
QWidget#cardHost, QWidget#cardHost > QWidget { background: transparent; }
QScrollArea { background: transparent; border: none; }
QGroupBox#card, QFrame#card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $card, stop:1 $card2);
    border: 1px solid $stroke; border-radius: 14px; margin: 0px; padding: 0px; }
QGroupBox#card:hover { border: 1px solid $edge; }
QLabel#cardBadge {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $tint_hi, stop:1 $tint);
    border: 1px solid $edge_soft; border-radius: 12px; }
QFrame#cardLine { background: $stroke; border: none; min-height: 1px; max-height: 1px; }
QLineEdit#search {
    background: $field; border: 1px solid $stroke_hi; border-radius: 11px;
    padding: 7px 12px; color: $text; font-size: 13px; }
QLineEdit#search:hover { background: $hover; border-color: $edge_soft; }
QLineEdit#search:focus { background: $field; border: 1.5px solid $accent; }
QPushButton#winBtn { background: transparent; border: none; color: $muted; font-size: 13px;
    padding: 5px 10px; border-radius: 8px; min-width: 24px; }
QPushButton#winBtn:hover { background: $hover; color: $text; }
QPushButton#winClose { background: transparent; border: none; color: $muted; font-size: 13px;
    padding: 5px 10px; border-radius: 8px; min-width: 24px; }
QPushButton#winClose:hover { background: #d13438; color: #ffffff; }
QListWidget#sideNav { background: transparent; border: none; outline: 0; padding: 6px 0; }
QListWidget#sideNav::item { color: $muted; padding: 10px 14px 10px 16px; margin: 2px 8px; border-radius: 10px; font-size: 13px; }
QListWidget#sideNav::item:hover:!selected { background: $hover; color: $text; }
QListWidget#sideNav::item:selected:hover { background: $tint_hi; color: $text; }
QListWidget#sideNav::item:selected { background: $tint; color: $text; font-weight: 650; }
QLabel#homeBadge {
    color: $ink; background: $tint; border: 1px solid $edge_soft; border-radius: 11px;
    padding: 3px 13px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.7px; }
QLabel#homeTitle { color: $text; font-size: 27px; font-weight: 750; letter-spacing: -0.4px; background: transparent; padding: 2px 0 0 0; }
QLabel#homeSubtitle { color: $muted; font-size: 13.5px; background: transparent; }
QPushButton#homeBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $card, stop:1 $card2);
    border: 1px solid $stroke_hi; border-radius: 10px;
    padding: 6px 14px; color: $text; font-weight: 650; font-size: 13px; }
QPushButton#homeBtn:hover { background: $hover; border-color: $edge; color: $text; }
QPushButton#homeBtn:pressed { background: $tint; }
QLabel#crumbCat { color: $muted; font-size: 13px; font-weight: 600; background: transparent; }
QFrame#homeTile {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $card, stop:1 $card2);
    border: 1px solid $stroke; border-radius: 15px; }
QFrame#homeTile[hovered="true"] {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $tile_hi, stop:1 $card);
    border: 1.5px solid $edge; }
QLabel#homeTileTitle { color: $text; font-size: 14.5px; font-weight: 700; background: transparent; }
QLabel#homeTileSub { color: $muted; font-size: 12px; background: transparent; }
QLabel#homeTileIcon {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 $tint_hi, stop:1 $tint);
    border: 1px solid $edge_soft; border-radius: 13px; }
QLabel#homeTileCount {
    color: $muted; background: $field; border: 1px solid $stroke; border-radius: 9px;
    padding: 1px 7px; font-size: 11px; font-weight: 600; }
QLabel#homeTileChev { color: $muted; font-size: 16px; font-weight: 700; background: transparent; }
QLabel#homeTileChev[hovered="true"] { color: $ink; }
QFrame#subPanel {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $side_top, stop:1 $side_bot);
    border: 1px solid $stroke; border-radius: 15px; }
QLabel#subHeader {
    color: $text; font-size: 14px; font-weight: 700; background: transparent; padding: 14px 16px 2px 16px; }
QLabel#subCaption {
    color: $muted; font-size: 11px; font-weight: 500; background: transparent; padding: 0 16px 8px 16px; }
QFrame#searchResultRow {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $card, stop:1 $card2);
    border: 1px solid $stroke; border-radius: 12px; }
QFrame#searchResultRow:hover {
    background: $hover; border: 1px solid $edge; }
QLabel#searchCrumb {
    color: $ink; background: $tint; border: 1px solid $edge_soft; border-radius: 8px;
    padding: 3px 10px; font-size: 11px; font-weight: 650; }
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $card, stop:1 $field);
    border: 1px solid $stroke_hi; border-radius: 9px; padding: 7px 15px; color: $text; font-weight: 550; }
QPushButton:hover { background: $hover; border-color: $edge_soft; }
QPushButton:pressed { background: $field; color: $muted; }
QPushButton:disabled { color: $muted; }
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $accent_hi, stop:1 $accent);
    border: 1px solid $accent; border-radius: 10px; color: $on_accent; font-weight: 700; padding: 7px 20px; }
QPushButton#primary:hover { background: $accent_hi; border: 1px solid $accent_hi; }
QPushButton#flat { background: transparent; border: none; border-radius: 9px; color: $muted; padding: 7px 12px; font-weight: 550; }
QPushButton#flat:hover { color: $text; background: $hover; }
QPushButton#askMico {
    background: $field; border: 1px solid $stroke; border-radius: 13px;
    padding: 4px 12px; color: $muted; font-size: 11.5px; font-weight: 600; }
QPushButton#askMico:hover { background: $tint; color: $text; border-color: $edge; }
QPushButton#rowChev {
    background: transparent; border: 1px solid transparent; border-radius: 8px; padding: 0; }
QPushButton#rowChev:hover { background: $hover; border-color: $stroke; }
QWidget#settingRow {
    background: $row_bg; border: 1px solid $stroke; border-radius: 11px; }
QWidget#settingRow:hover {
    background: $row_hover; border: 1px solid $edge_soft; }
QFrame#micoSays {
    background: $field; border: 1px solid $stroke; border-radius: 12px; }
QLabel#sliderPill, QLabel#readout {
    color: $ink; background: $tint; border: 1px solid $edge_soft; border-radius: 8px;
    padding: 3px 9px; font-size: 12px; font-weight: 700; }
QFrame#segBar {
    background: $field; border: 1px solid $stroke; border-radius: 11px; padding: 3px; }
QPushButton#segTab {
    background: transparent; border: 1px solid transparent; border-radius: 8px;
    padding: 6px 12px; color: $muted; font-size: 12.5px; font-weight: 600; }
QPushButton#segTab:hover { color: $text; background: $hover; }
QPushButton#segTab[active="true"] {
    background: $tint_hi; border: 1px solid $edge_soft; color: $text; font-weight: 700; }
QPushButton#dangerBtn {
    background: rgba(229,115,124,0.12); border: 1px solid rgba(229,115,124,0.34);
    border-radius: 9px; padding: 7px 14px; color: #f08a92; font-weight: 600; }
QPushButton#dangerBtn:hover {
    background: rgba(229,115,124,0.22); border-color: rgba(229,115,124,0.65); color: #ffffff; }
QFrame#emptyState {
    background: $field; border: 1px dashed $stroke_hi; border-radius: 14px; }
QLabel#statusPill {
    color: $muted; background: $field; border: 1px solid $stroke; border-radius: 8px;
    padding: 4px 10px; font-size: 12px; font-weight: 600; }
QComboBox, QLineEdit, QPlainTextEdit, QSpinBox, QAbstractSpinBox {
    background: $field; border: 1px solid $stroke_hi; border-radius: 9px; padding: 6px 11px; color: $text;
    selection-background-color: $accent; selection-color: $on_accent; }
QSpinBox, QAbstractSpinBox { padding-right: 28px; }
QComboBox:hover, QLineEdit:hover, QSpinBox:hover { background: $hover; border-color: $edge_soft; }
QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus { border: 1.5px solid $accent; }
QComboBox::drop-down { border: none; width: 28px; subcontrol-origin: padding; subcontrol-position: center right; }
QComboBox::down-arrow { image: url($arr_down); width: 11px; height: 11px; }
QSpinBox::up-button, QAbstractSpinBox::up-button {
    subcontrol-origin: border; subcontrol-position: top right; width: 24px;
    border-left: 1px solid $stroke; border-bottom: 1px solid $stroke; border-top-right-radius: 8px;
    background: $row_bg; }
QSpinBox::down-button, QAbstractSpinBox::down-button {
    subcontrol-origin: border; subcontrol-position: bottom right; width: 24px;
    border-left: 1px solid $stroke; border-bottom-right-radius: 8px;
    background: $row_bg; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover { background: $tint_hi; }
QSpinBox::up-button:pressed, QSpinBox::down-button:pressed,
QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed { background: $tint; }
QSpinBox::up-arrow, QAbstractSpinBox::up-arrow { image: url($arr_up); width: 10px; height: 10px; }
QSpinBox::down-arrow, QAbstractSpinBox::down-arrow { image: url($arr_down); width: 10px; height: 10px; }
QComboBox QAbstractItemView { background: $card; color: $text; border: 1px solid $stroke_hi; border-radius: 10px;
    selection-background-color: $tint; selection-color: $text; outline: 0; padding: 5px; }
QListWidget { background: $field; border: 1px solid $stroke; border-radius: 12px; color: $text; outline: 0; padding: 4px; }
QListWidget::item { padding: 8px 10px; border-radius: 8px; }
QListWidget::item:hover { background: $hover; }
QListWidget::indicator { width: 38px; height: 22px; border: none; background: transparent; image: url($ind_off); }
QListWidget::indicator:checked { image: url($ind_on); }
QListWidget#toggleList { background: $field; border: 1px solid $stroke; border-radius: 14px; color: $text; outline: 0; padding: 6px; }
QListWidget#toggleList::item { border: none; background: transparent; padding: 0; }
QListWidget#toggleList::item:hover, QListWidget#toggleList::item:selected { background: transparent; }
QCheckBox { color: $text; spacing: 8px; background: transparent; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px; border: 1px solid $muted; background: transparent; }
QCheckBox::indicator:checked { background: $accent; border: 1px solid $accent; }
QCheckBox::indicator:hover { border: 1px solid $accent; }
QProgressBar { background: $track; border: none; border-radius: 3px; max-height: 5px; }
QProgressBar::chunk { background: $accent; border-radius: 3px; }
QToolTip { background: $card; color: $text; border: 1px solid $stroke_hi; border-radius: 8px; padding: 5px 10px; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 2px; }
QScrollBar::handle:vertical { background: $track; border-radius: 3px; min-height: 36px; }
QScrollBar::handle:vertical:hover { background: $muted; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
""")



def _mix(hex_color, other, k):
    """Смешивает два цвета: k=0 — hex_color, k=1 — other."""
    a = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def indicator_pictures(accent, dark):
    """Пилюли-переключатели для списков с галочками (QListWidget): картинки делаем сами, по цвету Mico AI.
    Возвращает пути к файлам (для url() в стиле). Файлы одинаковые для одинаковых цветов — пишутся один раз."""
    track_off = "#4a4a4a" if dark else "#d1d1d6"
    key = hashlib.md5(f"{accent}|{track_off}".encode()).hexdigest()[:10]
    folder = os.path.join(tempfile.gettempdir(), "mico_settings_ui")
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name, on in (("on", True), ("off", False)):
        path = os.path.join(folder, f"switch2x_{key}_{name}.png")
        if not os.path.exists(path):
            img = QImage(76, 44, QImage.Format.Format_ARGB32)
            img.fill(Qt.GlobalColor.transparent)
            pa = QPainter(img)
            pa.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            pa.setPen(Qt.PenStyle.NoPen)
            pa.setBrush(QColor(accent if on else track_off))
            pa.drawRoundedRect(QRectF(0, 0, 76, 44), 22, 22)
            pa.setBrush(QColor("#181715" if (on and dark) else "#ffffff"))
            x = 76 - 6 - 32 if on else 6
            pa.drawEllipse(QRectF(x, 6, 32, 32))
            pa.end()
            img.save(path, "PNG")
        paths.append(path.replace("\\", "/"))
    return paths[0], paths[1]


class ToggleCardDelegate(QStyledItemDelegate):
    """Современные мини-карточки для прокручиваемых списков с переключателями в настройках:
    скруглённая карточка, мягкая подсветка при включении, чёткий векторный Switch справа, клик по всей строке."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg

    def sizeHint(self, option, index):
        return QSize(max(220, option.rect.width()), 48)

    def paint(self, painter, option, index):
        from ui.controls import Switch
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        dark = theme.is_dark(self.cfg)
        pal = theme.fluent(dark)
        accent = QColor(str(self.cfg.get("color") or "#FFCFA3"))
        checked = index.data(Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        card = QRectF(option.rect).adjusted(2.0, 3.0, -2.0, -3.0)
        stroke_hi = pal.get("stroke_hi") or ("#4d4a46" if dark else "#c6c0b8")
        if checked:
            fill = QColor(pal["raised"])
            tint = QColor(accent)
            tint.setAlpha(38 if hovered else (26 if dark else 32))
            border = QColor(accent)
            border.setAlpha(135 if hovered else 86)
        else:
            fill = QColor(pal["hover"] if hovered else pal["card"])
            tint = None
            border = QColor(stroke_hi if hovered else pal["stroke"])

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(fill)
        painter.drawRoundedRect(card, 10.0, 10.0)
        if tint is not None:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(tint)
            painter.drawRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), 9.5, 9.5)

        # Текст слева
        sw_w, sw_h = 40.0, 22.0
        sw_rect = QRectF(card.right() - sw_w - 12.0, card.center().y() - sw_h / 2.0, sw_w, sw_h)
        text_rect = QRectF(card.left() + 14.0, card.top(), max(20.0, sw_rect.left() - card.left() - 24.0), card.height())
        txt_col = QColor(pal["text"] if (checked or hovered) else pal["muted"])
        if not checked and not hovered:
            # Делаем выключенный текст спокойным, но хорошо читаемым
            t_main = QColor(pal["text"])
            t_main.setAlpha(205 if dark else 195)
            txt_col = t_main
        painter.setPen(txt_col)
        font = option.font
        font.setWeight(QFont.Weight.DemiBold if checked else QFont.Weight.Normal)
        painter.setFont(font)
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        elided = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(text_rect.width()))
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

        # Векторный переключатель Windows 11 справа (в тон остальным Switch в настройках)
        on_col = QColor(Switch.ON or accent.name())
        if hovered:
            on_col = on_col.lighter(108)
        if checked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(on_col)
            painter.drawRoundedRect(sw_rect, sw_h / 2.0, sw_h / 2.0)
            knob_col = QColor(Switch.KNOB_ON or theme.on_accent(on_col.name()))
            d = sw_h - 8.0 + (1.0 if hovered else 0.0)
            kx = sw_rect.right() - d - (sw_h - d) / 2.0
        else:
            edge = QColor(Switch.OFF_EDGE) if Switch.OFF_EDGE else QColor("#8e8c88" if dark else "#8c8a85")
            painter.setPen(QPen(edge, 1.35 if hovered else 1.2))
            painter.setBrush(QColor(255, 255, 255, 16) if (hovered and dark) else Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(sw_rect.adjusted(0.6, 0.6, -0.6, -0.6), sw_h / 2.0 - 0.6, sw_h / 2.0 - 0.6)
            knob_col = edge
            d = sw_h - 10.0 + (1.0 if hovered else 0.0)
            kx = sw_rect.left() + (sw_h - d) / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(knob_col)
        painter.drawEllipse(QRectF(kx, sw_rect.center().y() - d / 2.0, d, d))
        painter.restore()

    def editorEvent(self, event, model, option, index):
        from PyQt6.QtCore import QEvent
        if event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            if index.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                cur = index.data(Qt.ItemDataRole.CheckStateRole)
                nxt = Qt.CheckState.Unchecked if cur == Qt.CheckState.Checked else Qt.CheckState.Checked
                model.setData(index, nxt, Qt.ItemDataRole.CheckStateRole)
                return True
        if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            return True  # не даём Qt дёргать встроенный чекбокс дважды
        return super().editorEvent(event, model, option, index)


def style_toggle_list(lw, cfg, min_h=170, max_h=240):
    """Превращает QListWidget с галочками в аккуратный прокручиваемый список современных мини-карточек."""
    lw.setObjectName("toggleList")
    lw.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    lw.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    lw.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    lw.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    lw.setMouseTracking(True)
    lw.setSpacing(2)
    lw.setMinimumHeight(min_h)
    lw.setMaximumHeight(max_h)
    lw.setCursor(Qt.CursorShape.PointingHandCursor)
    lw.setItemDelegate(ToggleCardDelegate(cfg, lw))
    return lw


def arrow_pictures(color_hex):
    """Чёткие векторные стрелки вверх/вниз для QSpinBox и QComboBox (HiDPI PNG в temp, пишутся один раз)."""
    key = hashlib.md5(str(color_hex).encode()).hexdigest()[:10]
    folder = os.path.join(tempfile.gettempdir(), "mico_settings_ui")
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name, up in (("up", True), ("down", False)):
        path = os.path.join(folder, f"arrow_{key}_{name}.png")
        if not os.path.exists(path):
            img = QImage(24, 24, QImage.Format.Format_ARGB32)
            img.fill(Qt.GlobalColor.transparent)
            pa = QPainter(img)
            pa.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            pen = QPen(QColor(color_hex), 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            pa.setPen(pen)
            if up:
                pa.drawPolyline(QPolygonF([QPointF(5.5, 15.5), QPointF(12.0, 8.5), QPointF(18.5, 15.5)]))
            else:
                pa.drawPolyline(QPolygonF([QPointF(5.5, 8.5), QPointF(12.0, 15.5), QPointF(18.5, 8.5)]))
            pa.end()
            img.save(path, "PNG")
        paths.append(path.replace("\\", "/"))
    return paths[0], paths[1]


def ink(accent, dark):
    """Цвет текста и иконок с акцентом: сам акцент на тёмном фоне, потемнее — на светлом (иначе не видно)."""
    return accent if dark else _mix(accent, "#000000", 0.42)


def _rgba(hex_color, alpha):
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{alpha})"


def qss(dark, accent):
    """Стиль окна настроек. accent — цвет Mico AI (cfg['color'])."""
    p = dict(PALETTE[bool(dark)])
    p["accent"] = accent
    p["ink"] = ink(accent, dark)
    p["accent_hi"] = _mix(accent, "#ffffff", 0.22)
    p["on_accent"] = theme.on_accent(accent)
    p["tint"] = _rgba(accent, 0.16 if dark else 0.18)
    p["tint_hi"] = _rgba(accent, 0.26 if dark else 0.28)
    p["tile_hi"] = _mix(p["card"], accent, 0.11 if dark else 0.08)
    p["wash"] = _mix(p["bg"], accent, 0.12 if dark else 0.14)   # тёплое атмосферное свечение в верхнем углу
    p["edge"] = _rgba(accent, 0.62 if dark else 0.55)
    p["edge_soft"] = _rgba(accent, 0.28 if dark else 0.30)
    p["family"] = theme.FONT_FAMILY
    p["ind_on"], p["ind_off"] = indicator_pictures(accent, dark)
    p["arr_up"], p["arr_down"] = arrow_pictures(p["text"])
    # общий стиль приложения идёт раньше, наши правила — последними, чтобы перекрыть его подсказки
    return theme.FONT_QSS + theme.RESET_QSS + QSS.substitute(p)


def _asset(name):
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", name)


def logo_pixmap(size, color=None):
    """Фирменный статический значок Mico (assets/mico.png / assets/mico.ico)."""
    try:
        from ui import appicon
        pm = appicon.blob_pixmap(size)
        if pm is not None:
            return pm
    except Exception:
        pass
    pm = QPixmap(_asset("mico.png")).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
    return pm


_BADGE_FRAMES = {}                                   # готовые кадры анимаций значков карточек: рисуем один раз


class AnimBadge(QLabel):
    """Значок карточки настроек в плашке цвета Mico. Играет свою анимацию того же набора, что и пункты бокового меню
    (у каждого значка она своя): при открытии карточки и когда на неё наводят мышь."""
    FRAMES = 30

    def __init__(self, name, ink, accent):
        super().__init__()
        self.name, self.ink, self.accent = name, ink, accent
        self.setObjectName("cardBadge")
        self.setFixedSize(44, 44)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._frames = self._build()
        self.setPixmap(self._frames[0])
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(900)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._on_frame)
        self._anim.finished.connect(lambda: self.setPixmap(self._frames[0]))

    def _build(self):
        key = (self.name, self.ink, self.accent)
        frames = _BADGE_FRAMES.get(key)
        if frames is None:
            uiicons.set_anim_accent(self.accent)
            try:
                frames = [uiicons.icon_frame(self.name, self.ink, i / (self.FRAMES - 1), 20).pixmap(20, 20) for i in range(self.FRAMES)]
            except Exception:                            # значка нет в наборе анимаций: остаётся обычный, без движения
                still = uiicons.icon(self.name, self.ink, 20, width=1.5).pixmap(20, 20)
                frames = [still] * self.FRAMES
            _BADGE_FRAMES[key] = frames
        return frames

    def _on_frame(self, v):
        self.setPixmap(self._frames[max(0, min(self.FRAMES - 1, int(round(float(v) * (self.FRAMES - 1)))))])

    def play(self):
        if self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()


class SectionPanel(QWidget):
    """Один раздел настроек: выразительный заголовок со значком и описанием, под ним современная карточка параметров.
    На широких экранах ограничивает ширину контента для аккуратной типографики и читаемости."""

    def __init__(self, title, desc, icon, body, accent, parent=None):
        super().__init__(parent)
        self.setObjectName("sectionPanel")
        self.setMaximumWidth(1040)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 10)
        lay.setSpacing(16)
        head = QHBoxLayout()
        head.setSpacing(14)
        self._badge = None
        if icon:
            self._badge = AnimBadge(icon, accent, accent)
            head.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignVCenter)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(3)
        t = QLabel(title)
        t.setObjectName("pageTitle")
        t.setWordWrap(True)
        text.addWidget(t)
        if desc:
            d = QLabel(desc)
            d.setObjectName("hint")
            d.setWordWrap(True)
            text.addWidget(d)
        head.addLayout(text, 1)
        lay.addLayout(head)
        panel = QFrame()
        panel.setObjectName("card")
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(22, 18, 22, 18)
        pl.setSpacing(10)
        pl.addWidget(body)
        lay.addWidget(panel)
        lay.addStretch(1)

    def play(self):
        if self._badge is not None:
            self._badge.play()


def _nav_frames(name, ink, accent):
    """Кадры анимации значка пункта бокового меню: те же, что у значка карточки (общий кэш)."""
    key = (name, ink, accent)
    frames = _BADGE_FRAMES.get(key)
    if frames is None:
        uiicons.set_anim_accent(accent)
        try:
            frames = [uiicons.icon_frame(name, ink, i / (AnimBadge.FRAMES - 1), 18).pixmap(18, 18)
                      for i in range(AnimBadge.FRAMES)]
        except Exception:                                # значка нет в наборе анимаций: остаётся обычный
            still = uiicons.icon(name, ink, 18, width=1.5).pixmap(18, 18)
            frames = [still] * AnimBadge.FRAMES
        _BADGE_FRAMES[key] = frames
    return frames


class CardPage(QWidget):
    """Страница раздела настроек: слева — боковая панель поднастроек с иконками и анимациями, справа — содержимое.
    Поиск (show_all) показывает все разделы одной лентой и прокручивает к нужному.
    sections: [(виджет настроек, название, описание[, имя иконки])]. side: необязательная карточка предпросмотра."""

    NAV_WIDTH = 242

    def __init__(self, sections, accent, side=None, parent=None, title=None):
        super().__init__(parent)
        self._accent = accent
        self._title = title or ""
        self._panels = []
        self._meta = []                                    # [(title, desc, icon)]
        self._current = 0
        self._all = False
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)

        self._nav = QListWidget()
        self._nav.setObjectName("sideNav")
        self._nav.setIconSize(QSize(18, 18))
        self._nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._nav.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self._nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._nav.setMouseTracking(True)                   # наведение нужно, чтобы значок ожил
        self._nav.setCursor(Qt.CursorShape.PointingHandCursor)
        self._nav.entered.connect(self._hover_nav)
        self._nav_names = []                               # имя значка каждого пункта (для анимации)
        self._nav_anims = {}                               # пункт -> анимация значка (одна на пункт)
        self._bar = QFrame(self._nav.viewport())
        self._bar.setObjectName("navBar")
        self._bar.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._bar.setStyleSheet(f"QFrame#navBar {{ background:{accent}; border-radius:2px; }}")
        self._bar_slide = QVariantAnimation(self)
        self._bar_slide.setDuration(220)
        self._bar_slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._bar_slide.valueChanged.connect(lambda r: self._bar.setGeometry(r))
        self._nav.verticalScrollBar().valueChanged.connect(lambda _v: self._move_sub_bar(animate=False))

        # Боковая панель поднастроек СЛЕВА (с заголовком отдела, разделителем, иконками и анимациями)
        self._sub_panel = QFrame()
        self._sub_panel.setObjectName("subPanel")
        self._sub_panel.setFixedWidth(self.NAV_WIDTH)
        sp = QVBoxLayout(self._sub_panel)
        sp.setContentsMargins(0, 4, 0, 10)
        sp.setSpacing(2)
        self._sub_head = QLabel(self._title or i18n.t("Поднастройки"))
        self._sub_head.setObjectName("subHeader")
        self._sub_head.setWordWrap(True)
        sp.addWidget(self._sub_head)
        sub_cap = QLabel(i18n.t("Поднастройки раздела"))
        sub_cap.setObjectName("subCaption")
        sp.addWidget(sub_cap)
        sep_wrap = QHBoxLayout()
        sep_wrap.setContentsMargins(14, 2, 14, 4)
        line = QFrame()
        line.setObjectName("cardLine")
        sep_wrap.addWidget(line)
        sp.addLayout(sep_wrap)
        sp.addWidget(self._nav, 1)
        root.addWidget(self._sub_panel)

        host = QWidget()
        host.setObjectName("cardHost")
        host_outer = QHBoxLayout(host)
        host_outer.setContentsMargins(8, 0, 12, 0)
        host_outer.setSpacing(0)
        col_wrap = QWidget()
        col_wrap.setObjectName("cardHost")
        col_wrap.setMaximumWidth(1060)
        col = QVBoxLayout(col_wrap)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        for widget, card_title, desc, *rest in sections:
            icon = rest[0] if rest else None
            panel = SectionPanel(card_title, desc, icon, widget, accent)
            self._panels.append(panel)
            self._meta.append((card_title, desc, icon))
            col.addWidget(panel)
            item = QListWidgetItem(uiicons.icon(icon, accent, 18), card_title) if icon else QListWidgetItem(card_title)
            item.setSizeHint(QSize(0, 42))
            self._nav.addItem(item)
            self._nav_names.append(icon)
        col.addStretch(1)
        if side is not None:
            side_wrap = QHBoxLayout()
            side_wrap.setContentsMargins(6, 12, 6, 8)
            side_wrap.addWidget(side, 0, Qt.AlignmentFlag.AlignLeft)
            side_wrap.addStretch(1)
            col.insertLayout(col.count() - 1, side_wrap)
        host_outer.addStretch(1)
        host_outer.addWidget(col_wrap, 20)
        host_outer.addStretch(1)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setWidget(host)
        root.addWidget(self._scroll, 1)

        self._nav.currentRowChanged.connect(self._select)
        self._nav.setCurrentRow(0)
        self._show_only(0)

    def _move_sub_bar(self, animate=True):
        row = self._nav.currentRow()
        item = self._nav.item(row) if row >= 0 else None
        if item is None or item.isHidden():
            self._bar.hide()
            return
        r = self._nav.visualItemRect(item)
        if r.height() <= 0:
            return
        target = QRect(r.left() + 10, r.top() + 10, 3, max(4, r.height() - 20))
        self._bar.show()
        self._bar.raise_()
        self._bar_slide.stop()
        if animate and not self._bar.geometry().isNull() and self._bar.geometry() != target:
            self._bar_slide.setStartValue(self._bar.geometry())
            self._bar_slide.setEndValue(target)
            self._bar_slide.start()
        else:
            self._bar.setGeometry(target)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, lambda: self._move_sub_bar(animate=False))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._move_sub_bar(animate=False)

    def set_accent(self, accent):
        self._accent = accent
        self._bar.setStyleSheet(f"QFrame#navBar {{ background:{accent}; border-radius:2px; }}")
        for i, name in enumerate(self._nav_names):
            item = self._nav.item(i)
            if item is not None and name:
                item.setIcon(uiicons.icon(name, accent, 18))

    def section_titles(self):
        return [m[0] for m in self._meta]

    def section_meta(self):
        return list(self._meta)

    def subtitles_text(self):
        return ", ".join(self.section_titles())

    def select_panel(self, panel, focus_widget=None):
        """Открывает конкретную поднастройку и при необходимости прокручивает к нужному параметру."""
        if panel in self._panels:
            idx = self._panels.index(panel)
            self._nav.setCurrentRow(idx)
            self._show_only(idx)
        if focus_widget is not None:
            QTimer.singleShot(40, lambda w=focus_widget: self._scroll.ensureWidgetVisible(w, 24, 48))

    def _play_nav_icon(self, i):
        """Значок пункта оживает так же, как значок карточки: кадр за кадром, потом возвращается в покой."""
        if not (0 <= i < self._nav.count()) or not self._nav_names[i]:
            return
        anim = self._nav_anims.get(i)
        if anim is not None and anim.state() == QVariantAnimation.State.Running:
            return
        item = self._nav.item(i)
        name = self._nav_names[i]
        frames = _nav_frames(name, self._accent, self._accent)
        still = uiicons.icon(name, self._accent, 18)
        anim = QVariantAnimation(self)
        anim.setDuration(900)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.valueChanged.connect(lambda v, it=item, fr=frames: it.setIcon(
            QIcon(fr[max(0, min(len(fr) - 1, int(round(float(v) * (len(fr) - 1)))))])))
        anim.finished.connect(lambda it=item, st=still: it.setIcon(st))
        self._nav_anims[i] = anim
        anim.start()

    def _hover_nav(self, index):
        if index.isValid():
            self._play_nav_icon(index.row())

    def _select(self, i):
        self._play_nav_icon(i)
        self._move_sub_bar(animate=self.isVisible())
        if i < 0 or i >= len(self._panels):
            return
        if self._all:
            self._scroll.ensureWidgetVisible(self._panels[i])     # во время поиска: все разделы видны, прокручиваем к нужному
            return
        self._show_only(i)

    def _show_only(self, i):
        self._current = i
        for j, panel in enumerate(self._panels):
            panel.setVisible(j == i)
        self._scroll.verticalScrollBar().setValue(0)
        if 0 <= i < len(self._panels):
            self._panels[i].play()
        QTimer.singleShot(0, lambda: self._move_sub_bar(animate=self.isVisible()))

    def show_all(self, on):
        """Поиск: все разделы одной лентой, чтобы совпадения были видны; после поиска — как было."""
        self._all = bool(on)
        if on:
            for panel in self._panels:
                panel.setVisible(True)
        else:
            self._show_only(self._current)

    def filter_panels(self, hits):
        """Поиск: оставляем только разделы с совпадениями (и в списке слева, и в ленте). None — показать всё как было."""
        for i, panel in enumerate(self._panels):
            keep = hits is None or panel in hits
            item = self._nav.item(i)
            if item is not None:
                item.setHidden(not keep)
            if hits is not None:
                panel.setVisible(keep)
        if hits is None:
            self._show_only(self._current)

    def show_hub(self):
        pass

    def open(self, i):
        if 0 <= i < self._nav.count():
            self._nav.setCurrentRow(i)


class HoverRow(QWidget):
    """Строка настройки: кнопка «Сброс» появляется только при наведении — страница спокойнее."""
    hover_btn = None

    def enterEvent(self, e):
        if self.hover_btn is not None:
            self.hover_btn.setVisible(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self.hover_btn is not None:
            self.hover_btn.setVisible(False)
        super().leaveEvent(e)


class SettingRow(HoverRow):
    """Строка настройки со стрелкой и кнопкой «Спросить Mico». Стрелка (или щелчок по свободному месту строки)
    плавно раскрывает пояснение; «Спросить Mico» — Mico сам объясняет в облачке, что это за настройка,
    когда она пригодится и кому лучше оставить её выключенной. Текст печатается, как живой ответ."""
    asked = pyqtSignal()
    TYPE_MS = 20

    def __init__(self, accent="#FFCFA3", parent=None):
        super().__init__(parent)
        self._accent = accent
        self._open = False
        self._explain = None
        self._answer = None
        self.inline_answer = True                         # True — ответ печатается прямо под строкой
        self._anim = None
        self.details = QFrame()
        self.details.setObjectName("rowDetails")
        self._dl = QVBoxLayout(self.details)
        self._dl.setContentsMargins(2, 6, 2, 8)
        self._dl.setSpacing(8)
        self.details.setVisible(False)
        self.chev = QPushButton()
        self.chev.setObjectName("rowChev")
        self.chev.setFixedSize(26, 26)
        self.chev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chev.setToolTip(i18n.t("Подробнее"))
        self.chev.clicked.connect(lambda: self.toggle())
        self.ask = QPushButton(i18n.t("Спросить Mico"))
        self.ask.setObjectName("askMico")
        self.ask.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ask.setToolTip(i18n.t("Mico объяснит, что это за настройка и кому она пригодится"))
        self.ask.clicked.connect(self.ask_mico)
        self.ask.setStyleSheet(f"QPushButton#askMico:hover {{ border: 1px solid {accent}; color: {accent}; }}")
        try:
            self.ask.setIcon(uiicons.icon("s_ai", accent, 14))
            self.ask.setIconSize(QSize(14, 14))
        except Exception:
            pass
        self._paint_chev()

    def add_detail(self, widget):
        self._dl.addWidget(widget)

    def set_explain(self, fn):
        """fn() -> [(заголовок, текст)] — что Mico скажет по кнопке «Спросить Mico»."""
        self._explain = fn

    def _paint_chev(self):
        self.chev.setIcon(uiicons.icon("chev_up" if self._open else "chev_down", self._accent, 14))
        self.chev.setIconSize(QSize(14, 14))

    def toggle(self, on=None, animate=True):
        """Раскрыть или свернуть пояснение: плавное OutCubic-раскрытие без тяжёлых эффектов и лагов."""
        from PyQt6.QtCore import QEasingCurve, QPropertyAnimation
        want = (not self._open) if on is None else bool(on)
        if want == self._open and on is not None:
            return
        self._open = want
        self._paint_chev()
        if self._anim is not None:
            self._anim.stop()
        if not animate or not self.isVisible():
            self.details.setMaximumHeight(16777215)
            self.details.setVisible(self._open)
            return
        try:
            from ui import motion
            motion.hold(260 if self._open else 200)          # снег и живой Mico не мешают плавному раскрытию
        except Exception:
            pass
        self.details.setVisible(True)
        self.details.setMaximumHeight(16777215)
        if self.details.layout() is not None:
            self.details.layout().activate()
        full = max(1, self.details.sizeHint().height())
        start = self.details.height() if (not self._open and self.details.height() > 0) else (0 if self._open else full)
        self.details.setMaximumHeight(start)
        anim = QPropertyAnimation(self.details, b"maximumHeight", self)
        anim.setDuration(220 if self._open else 170)
        anim.setStartValue(start)
        anim.setEndValue(full if self._open else 0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        def done():
            if not self._open:
                self.details.setVisible(False)
            self.details.setMaximumHeight(16777215)
        anim.finished.connect(done)
        self._anim = anim
        anim.start()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.childAt(e.position().toPoint()) is None:
            self.toggle()
            e.accept()
            return
        super().mousePressEvent(e)

    def _mark_pixmap(self, kind, size=24):
        """Значок слева от пункта в ответе Mico: вопросик («Что это»), галочка («Когда пригодится») или крестик."""
        scale = 2
        pm = QPixmap(size * scale, size * scale)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(scale, scale)
        if kind == "question":
            col = QColor(self._accent)
        elif kind == "check":
            col = QColor(self._accent)
        else:
            col = QColor("#e5737c")
        bg = QColor(col)
        bg.setAlpha(46)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawEllipse(QRectF(1, 1, size - 2, size - 2))
        pen = QPen(col, 1.9)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        c = size / 2
        if kind == "question":
            # Чёткий векторный знак вопроса: дуга сверху, хвостик к центру и точка внизу
            p.drawArc(QRectF(c - 3.3, c - 5.2, 6.6, 5.8), 160 * 16, -245 * 16)
            p.drawLine(QPointF(c, c + 0.4), QPointF(c, c + 2.3))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(c, c + 5.1), 1.15, 1.15)
        elif kind == "check":
            p.drawPolyline(QPolygonF([QPointF(c - 4.6, c + 0.2), QPointF(c - 1.4, c + 3.4), QPointF(c + 4.8, c - 3.4)]))
        else:
            p.drawLine(QPointF(c - 3.6, c - 3.6), QPointF(c + 3.6, c + 3.6))
            p.drawLine(QPointF(c + 3.6, c - 3.6), QPointF(c - 3.6, c + 3.6))
        p.end()
        pm.setDevicePixelRatio(scale)
        return pm

    def ask_mico(self):
        """Mico объясняет настройку: пояснение раскрывается, слева Mico, галочка («когда пригодится») и крестик
        («кому лучше не включать»), справа печатается ответ."""
        if self._explain is None:
            return
        if not self.inline_answer:                        # ответ уходит в чат настроек: здесь только сигнал
            self.asked.emit()
            return
        raw = [(h, t) for h, t in self._explain() if t]
        parts = [(i18n.t(h), i18n.t(t)) for h, t in raw]
        if self._answer is None:
            box = QFrame()
            box.setObjectName("micoSays")
            box.setStyleSheet(f"QFrame#micoSays {{ border-left: 3px solid {self._accent}; }}")
            g = QGridLayout(box)
            g.setContentsMargins(10, 9, 12, 10)
            g.setHorizontalSpacing(10)
            g.setVerticalSpacing(8)
            g.setColumnStretch(1, 1)
            self._ask_grid = g
            self._ask_widgets = []
            wrap = QWidget()                              # слева живой Mico, справа его рассказ
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(0, 0, 0, 0)
            wl.setSpacing(10)
            try:
                from ui.mascot import LiveMico
                self._mico = LiveMico(size=64, color=self._accent, mood="happy", alive=True)
                wl.addWidget(self._mico, 0, Qt.AlignmentFlag.AlignTop)
            except Exception:                             # без живого Mico рассказ всё равно показывается
                self._mico = None
            wl.addWidget(box, 1)
            self._dl.addWidget(wrap)
            self._wrap = wrap
            self._answer = box
            self._type_timer = QTimer(self)
            self._type_timer.setInterval(self.TYPE_MS)
            self._type_timer.timeout.connect(self._type_step)
        if getattr(self, "_mico", None) is not None:      # Mico «говорит», пока печатается рассказ
            try:
                self._mico._blob.set_mood("curious", 3)
            except Exception:
                pass
        for w in self._ask_widgets:                       # прошлый ответ убираем и собираем новый
            self._ask_grid.removeWidget(w)
            w.deleteLater()
        self._ask_widgets = []
        self._ask_rows = []
        for i, (h, _t) in enumerate(raw):
            mark = QLabel()
            mark.setFixedSize(30, 26)
            mark.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            if h == "Что это":
                mark.setPixmap(self._mark_pixmap("question"))
            else:
                mark.setPixmap(self._mark_pixmap("check" if h == "Когда пригодится" else "cross"))
            text = QLabel()
            text.setObjectName("micoSaysText")
            text.setWordWrap(True)
            text.setTextFormat(Qt.TextFormat.RichText)
            text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
            text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
            self._ask_grid.addWidget(mark, i, 0, Qt.AlignmentFlag.AlignTop)
            self._ask_grid.addWidget(text, i, 1)
            self._ask_widgets += [mark, text]
            self._ask_rows.append(text)
        import html as _html
        self._parts = [(_html.escape(h), _html.escape(t)) for h, t in parts]
        self._plain_len = sum(len(h) + len(t) + 2 for h, t in parts)
        self._typed = 0
        # Заранее измеряем итоговую высоту каждой строки: во время печати layout не дёргается и ничего не лагает
        avail_w = max(220, self.width() - 140)
        for r, (hh, tt) in zip(self._ask_rows, self._parts):
            r.setText(f"<b style='color:{self._accent}'>{hh}</b>" + ("<br>" + tt if tt else ""))
            h_hint = r.heightForWidth(avail_w)
            if h_hint > 0:
                r.setMinimumHeight(h_hint)
        if self._ask_grid is not None:
            self._ask_grid.activate()
        for r in self._ask_rows:
            r.setText("")
        was_open = self._open
        if not was_open:
            self.toggle(True)
        else:
            self.details.setMaximumHeight(16777215)
        # Печать текста начинается плавно, сразу после старта/основной фазы раскрытия (без конфликта анимаций)
        self._type_timer.stop()
        if not was_open and self.isVisible():
            QTimer.singleShot(140, self._start_typing)
        else:
            self._start_typing()
        self.asked.emit()

    def _start_typing(self):
        if self._open and getattr(self, "_type_timer", None) is not None:
            self._type_timer.start()

    def _render_rows(self, n):
        """Первые n символов ответа по строкам: без лишнего updateGeometry, так как высота уже зафиксирована."""
        for row, (h, t) in zip(self._ask_rows, self._parts):
            if n <= 0:
                if row.text():
                    row.setText("")
                continue
            hh = h[:n]
            n -= len(h) + 2
            tt = t[:max(0, n)]
            n -= len(t)
            row.setText(f"<b style='color:{self._accent}'>{hh}</b>" + ("<br>" + tt if tt else ""))

    def _type_step(self):
        self._typed = min(self._plain_len, self._typed + 5)
        self._render_rows(self._typed)
        if self._typed >= self._plain_len:
            self._type_timer.stop()
            for r in getattr(self, "_ask_rows", ()):
                r.setMinimumHeight(0)
            if self._open and (self._anim is None or self._anim.state() != self._anim.State.Running):
                self.details.setMaximumHeight(16777215)


PREVIEW_BASE = 150                        # размер Mico AI в предпросмотре при масштабе 100%


class PreviewBlob(blob.Blob):
    """Живой Mico AI для предпросмотра: тот же Mico, что в чате (моргает, смотрит на курсор, меняет настроение,
    дышит), но стоит на месте: не ходит по экрану, не засыпает и не реагирует на мышь."""

    def __init__(self, cfg):
        super().__init__(cfg)
        self.locked = True                 # движением ведает Intel, а здесь движения нет
        self.keep_awake = True             # не засыпает
        self.can_sleep = lambda: False

    def _size_px(self):
        return max(1, int(PREVIEW_BASE * self.cfg["scale"] * self.size_k))

    def move(self, *args):                 # в предпросмотре окно не переезжает
        pass

    def mousePressEvent(self, e):
        e.ignore()

    def mouseMoveEvent(self, e):
        e.ignore()

    def mouseReleaseEvent(self, e):
        e.ignore()

    def mouseDoubleClickEvent(self, e):
        e.ignore()


class _PreviewStage(QWidget):
    """Место, где стоит Mico AI: держит его по центру при любом размере."""

    def __init__(self, mico, parent=None):
        super().__init__(parent)
        self.mico = mico
        self.setFixedHeight(190)

    def center_mico(self):
        """Mico по центру. Тело Mico рисуется чуть ниже середины квадрата — поднимаем его, чтобы сидел ровно."""
        s = self.mico.width()
        x = (self.width() - s) // 2
        y = (self.height() - s) // 2 - int(s * 0.04)
        QWidget.move(self.mico, QPoint(x, y))              # явно: PreviewBlob.move не двигает окно

    def resizeEvent(self, e):
        self.center_mico()
        super().resizeEvent(e)


class PreviewCard(QFrame):
    """Предпросмотр: живой Mico AI. Цвет, размер, прозрачность и тема применяются сразу,
    без «Сохранить»: карточка следит за cfg и перерисовывает Mico при любом изменении."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFixedWidth(230)
        self.cfg = cfg
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 18)
        lay.setSpacing(8)
        title = QLabel(i18n.t("Предпросмотр"))
        title.setObjectName("cardTitle")
        lay.addWidget(title)
        self.mico = PreviewBlob(cfg)
        self.stage = _PreviewStage(self.mico)
        self.mico.setParent(self.stage, Qt.WindowType.Widget)   # внутрь карточки, а не отдельным окном
        self._fx = None                    # эффект прозрачности вешаем только при opacity < 1, чтобы не тормозить рендер
        self.mico.timer.stop()             # таймер идёт, только пока карточка видна (см. showEvent)
        lay.addWidget(self.stage)
        name = QLabel("Mico AI")
        name.setObjectName("previewName")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(name)
        hint = QLabel(i18n.t("Цвет и размер меняются сразу"))
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self._seen = None
        self._watch = QTimer(self)         # проверяем настройки часто: изменение видно почти сразу
        self._watch.setInterval(120)
        self._watch.timeout.connect(self._sync)
        self._sync(force=True)

    def _sync(self, force=False):
        key = (self.cfg.get("color"), self.cfg.get("scale"), self.cfg.get("opacity"), theme.is_dark(self.cfg))
        if key == self._seen and not force:
            return
        self._seen = key
        self.mico.apply_config()
        op = max(0.3, float(self.cfg.get("opacity", 1.0)))
        if op < 0.99:
            if self._fx is None:
                self._fx = QGraphicsOpacityEffect(self.mico)
                self.mico.setGraphicsEffect(self._fx)
            self._fx.setOpacity(op)
        elif self._fx is not None:
            self.mico.setGraphicsEffect(None)
            self._fx = None
        self.stage.center_mico()
        self.mico.update()

    def showEvent(self, e):
        super().showEvent(e)
        self.mico.timer.start()
        self._watch.start()

    def hideEvent(self, e):
        self.mico.timer.stop()
        self._watch.stop()
        super().hideEvent(e)


def paint_glow(p, rect, color, radius=22, steps=12):
    """Свечение вокруг рамки окна: несколько контуров, каждый бледнее предыдущего.
    Рисуем сами, без эффектов Qt: эффект тени на большом окне тормозит анимации и переходы."""
    base = QColor(color)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(steps):
        c = QColor(base)
        c.setAlpha(int(90 * (1 - i / steps) ** 2))
        p.setPen(QPen(c, 1.5))
        k = i + 1
        p.drawRoundedRect(rect.adjusted(-k, -k, k, k), radius + k, radius + k)
