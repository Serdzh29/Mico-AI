"""Единый статический значок Mico AI: строго и всегда использует фирменные assets/mico.ico и assets/mico.png,
не перерисовывая живого Mico и не меняя иконку при смене цвета или настроения."""
import os
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap

COLOR = "#FFCFA3"                 # сохранён для совместимости вызовов (на значок не влияет)
_BASE_PIXMAP = None
_STATIC_ICON = None
_SCALED_CACHE = {}


def _asset_path(name):
    """Ищет файл в assets/ как в собранном Mico.exe (_MEIPASS), так и при запуске из исходников."""
    bases = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bases.append(meipass)
    # ui/appicon.py -> корень проекта на уровень выше
    bases.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bases.append(os.path.dirname(os.path.abspath(__file__)))
    for base in bases:
        p = os.path.join(base, "assets", name)
        if os.path.exists(p):
            return p
    return None


def ico_path():
    """Путь к официальному assets/mico.ico (или None, если файл отсутствует)."""
    return _asset_path("mico.ico")


def png_path():
    """Путь к официальному assets/mico.png (или None, если файл отсутствует)."""
    return _asset_path("mico.png")


def _load_base_pixmap():
    global _BASE_PIXMAP
    if _BASE_PIXMAP is not None and not _BASE_PIXMAP.isNull():
        return _BASE_PIXMAP
    for path in (png_path(), ico_path()):
        if path:
            pm = QPixmap(path)
            if not pm.isNull():
                _BASE_PIXMAP = pm
                return _BASE_PIXMAP
    return None


def blob_pixmap(size, color=None):
    """Статический фирменный значок Mico нужного размера (параметр color игнорируется)."""
    size = max(1, int(size))
    cached = _SCALED_CACHE.get(size)
    if cached is not None and not cached.isNull():
        return cached
    base = _load_base_pixmap()
    if base is None or base.isNull():
        return None
    pm = base.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                     Qt.TransformationMode.SmoothTransformation)
    _SCALED_CACHE[size] = pm
    return pm


def blob_icon(color=None, sizes=(16, 24, 32, 48, 64, 128)):
    """Статический фирменный QIcon строго из assets/mico.ico (параметр color игнорируется)."""
    global _STATIC_ICON
    if _STATIC_ICON is not None and not _STATIC_ICON.isNull():
        return _STATIC_ICON
    p = ico_path()
    if p:
        icon = QIcon(p)
        if not icon.isNull():
            _STATIC_ICON = icon
            return _STATIC_ICON
    icon = QIcon()
    for s in sizes:
        pm = blob_pixmap(s)
        if pm is not None:
            icon.addPixmap(pm)
    _STATIC_ICON = icon
    return icon


def set_color(color):
    """Оставлено для совместимости: цвет Mico не меняет фирменный значок приложения."""
    global COLOR
    COLOR = str(color or COLOR)
