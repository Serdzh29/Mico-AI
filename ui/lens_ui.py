"""«Живая линза» (Mico Lens): выделение области экрана и компактная плавающая карточка с ответом рядом.

Работает локально и приватно:
- снимок области живёт только в памяти (на диск не пишется и в облако не отправляется);
- текст мгновенно извлекается встроенным Windows OCR (ru + en-US);
- режимы: Объяснить / Перевести / Текст (офлайн OCR) / Решить + быстрый свой вопрос."""
import io
import threading

from PyQt6.QtCore import Qt, QPoint, QRect, QRectF, QSize, QTimer, QObject, pyqtSignal
from PyQt6.QtGui import (QColor, QCursor, QFont, QGuiApplication, QImage, QPainter,
                         QPainterPath, QPen, QPixmap)
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import i18n
from core import lens as lens_logic
from ui import appicon, theme
from ui.richtext import rich_html
from ui.theme import FONT_FAMILY


def _pil_to_qpixmap(pil_img):
    buf = io.BytesIO()
    pil_img.convert("RGBA").save(buf, format="PNG")
    pm = QPixmap()
    pm.loadFromData(buf.getvalue(), "PNG")
    return pm


def _pil_to_png_bytes(pil_img):
    buf = io.BytesIO()
    pil_img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def _grab_virtual_screen():
    """Делает снимок всего виртуального рабочего стола (все мониторы) → (PIL.Image, QRect virtual_geom)."""
    from PIL import Image
    from win import capture_guard
    shot = capture_guard.around(capture_guard.grab_all)
    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    vrect = QRect(int(shot.left), int(shot.top), int(shot.width), int(shot.height))
    return img, vrect


class LensOverlay(QWidget):
    """Полноэкранный полупрозрачный слой для обводки области экрана."""
    selected = pyqtSignal(object, QRect)   # (PIL.Image crop, QRect screen_rect)
    cancelled = pyqtSignal()

    def __init__(self, pil_screen, vrect, accent="#FFCFA3", parent=None):
        super().__init__(parent)
        self._pil = pil_screen
        self._vrect = vrect
        self._accent = QColor(accent or "#FFCFA3")
        self._bg_pix = _pil_to_qpixmap(pil_screen)
        self._origin = None
        self._current = None
        self._dragging = False
        self._emitted = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setGeometry(vrect)

    def _sel_rect(self):
        if self._origin is None or self._current is None:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._cancel()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self._cancel()
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self._origin = e.position().toPoint()
            self._current = self._origin
            self._dragging = True
            self.update()

    def mouseMoveEvent(self, e):
        if self._dragging:
            self._current = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or not self._dragging:
            return
        self._dragging = False
        self._current = e.position().toPoint()
        r = self._sel_rect()
        if r.width() < 16 or r.height() < 16:
            self._cancel()
            return
        # Точные координаты в пикселях снимка (учитывает HiDPI-масштабирование)
        sx = self._pil.width / max(1, self.width())
        sy = self._pil.height / max(1, self.height())
        x0 = max(0, min(self._pil.width - 1, int(round(r.left() * sx))))
        y0 = max(0, min(self._pil.height - 1, int(round(r.top() * sy))))
        x1 = max(x0 + 1, min(self._pil.width, int(round(r.right() * sx))))
        y1 = max(y0 + 1, min(self._pil.height, int(round(r.bottom() * sy))))
        crop = self._pil.crop((x0, y0, x1, y1))
        global_rect = QRect(self.mapToGlobal(r.topLeft()), r.size())
        self._emitted = True
        self.hide()
        self.selected.emit(crop, global_rect)
        self.close()

    def _cancel(self):
        if not self._emitted:
            self._emitted = True
            self.cancelled.emit()
        self.close()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 1. Замороженный снимок экрана + мягкое затемнение
        p.drawPixmap(self.rect(), self._bg_pix)
        p.fillRect(self.rect(), QColor(10, 12, 17, 138))

        r = self._sel_rect()
        if r.width() > 4 and r.height() > 4:
            # 2. Чистый, незатемнённый участок внутри выделения
            src_sx = self._bg_pix.width() / max(1, self.width())
            src_sy = self._bg_pix.height() / max(1, self.height())
            src_r = QRectF(r.left() * src_sx, r.top() * src_sy, r.width() * src_sx, r.height() * src_sy)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(r), 8, 8)
            p.save()
            p.setClipPath(clip)
            p.drawPixmap(QRectF(r), self._bg_pix, src_r)
            p.restore()

            # 3. Мягкое свечение + акцентная рамка + уголки
            halo = QColor(self._accent)
            halo.setAlpha(75)
            p.setPen(QPen(halo, 6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(r), 8, 8)

            p.setPen(QPen(self._accent, 2))
            p.drawRoundedRect(QRectF(r), 8, 8)

            # Уголки-скобки
            L = min(18, r.width() // 3, r.height() // 3)
            p.setPen(QPen(QColor("#FFFFFF"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
            for (ax, ay, bx, by, cx, cy) in (
                (x0, y0 + L, x0, y0, x0 + L, y0),
                (x1 - L, y0, x1, y0, x1, y0 + L),
                (x0, y1 - L, x0, y1, x0 + L, y1),
                (x1 - L, y1, x1, y1, x1, y1 - L),
            ):
                p.drawLine(ax, ay, bx, by)
                p.drawLine(bx, by, cx, cy)

            # Плашка с размерами области
            dim_txt = f"{r.width()} × {r.height()}"
            f = QFont(FONT_FAMILY, 9, QFont.Weight.DemiBold)
            p.setFont(f)
            fm = p.fontMetrics()
            bw = fm.horizontalAdvance(dim_txt) + 20
            bh = 26
            bx = max(12, min(self.width() - bw - 12, r.left()))
            by = r.top() - bh - 8 if r.top() > bh + 58 else min(self.height() - bh - 12, r.bottom() + 8)
            badge = QRectF(bx, by, bw, bh)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(18, 20, 26, 220))
            p.drawRoundedRect(badge, 8, 8)
            p.setPen(QColor("#F2F4F8"))
            p.drawText(badge, Qt.AlignmentFlag.AlignCenter, dim_txt)

        # 4. Верхняя плашка-подсказка на основном мониторе
        pri = QGuiApplication.primaryScreen()
        pg = pri.geometry() if pri else self._vrect
        local_cx = pg.center().x() - self._vrect.left()
        local_top = pg.top() - self._vrect.top() + 26
        hint = i18n.t("Mico Lens · Обведи любую область экрана · Esc — отмена")
        hf = QFont(FONT_FAMILY, 10, QFont.Weight.DemiBold)
        p.setFont(hf)
        hw = p.fontMetrics().horizontalAdvance(hint) + 42
        hh = 38
        hr = QRectF(local_cx - hw / 2, local_top, hw, hh)
        p.setPen(QPen(QColor(self._accent.red(), self._accent.green(), self._accent.blue(), 140), 1.5))
        p.setBrush(QColor(20, 22, 28, 232))
        p.drawRoundedRect(hr, 19, 19)
        p.setPen(QColor("#F5F7FA"))
        p.drawText(hr, Qt.AlignmentFlag.AlignCenter, hint)
        p.end()


class _CardSignals(QObject):
    ocr_done = pyqtSignal(int, str)
    delta = pyqtSignal(int, str)
    finished = pyqtSignal(int, str)
    failed = pyqtSignal(int, str)


class LensResultCard(QWidget):
    """Компактная плавающая карточка Живой линзы рядом с выделенной областью экрана."""
    reselect_requested = pyqtSignal()
    send_to_chat_requested = pyqtSignal(str, str)   # (title_prompt, answer_text)

    def __init__(self, pil_crop, screen_rect, cfg, ask_fn, window_info=("", ""), initial_mode="explain", parent=None):
        super().__init__(parent)
        self._pil = pil_crop
        self._png = _pil_to_png_bytes(pil_crop)
        self._meta = lens_logic.describe_image_meta(pil_crop)
        self._cfg = cfg
        self._ask_fn = ask_fn
        self._app_name, self._win_title = window_info
        self._mode = initial_mode if initial_mode in lens_logic.MODE_IDS else "explain"
        self._ocr_text = None
        self._cache = {}
        self._req_id = 0
        self._current_text = ""
        self._drag_pos = None
        self._closed = False

        self._sig = _CardSignals(self)
        self._sig.ocr_done.connect(self._on_ocr_done)
        self._sig.delta.connect(self._on_delta)
        self._sig.finished.connect(self._on_finished)
        self._sig.failed.connect(self._on_failed)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowIcon(appicon.blob_icon())
        self.setFixedWidth(440)

        self._build_ui()
        self._apply_style()
        self._position_near(screen_rect)
        self._start_ocr()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        self._card = QFrame(self)
        self._card.setObjectName("lensCard")
        lay = QVBoxLayout(self._card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        # Заголовок (за него можно перетаскивать карточку)
        head = QHBoxLayout()
        head.setSpacing(8)
        ic = QLabel()
        pm = appicon.blob_pixmap(22)
        if pm is not None:
            ic.setPixmap(pm)
        ic.setFixedSize(22, 22)
        head.addWidget(ic)
        title = QLabel("Mico Lens")
        title.setObjectName("lensTitle")
        head.addWidget(title)
        head.addStretch()

        self._btn_again = QPushButton(i18n.t("Ещё раз"))
        self._btn_again.setObjectName("lensMini")
        self._btn_again.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_again.clicked.connect(self._reselect)
        head.addWidget(self._btn_again)

        btn_x = QPushButton("✕")
        btn_x.setObjectName("lensClose")
        btn_x.setFixedSize(28, 28)
        btn_x.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_x.clicked.connect(self.close)
        head.addWidget(btn_x)
        lay.addLayout(head)

        # Превью выделенного фрагмента
        prev_row = QHBoxLayout()
        prev_row.setSpacing(10)
        thumb = QLabel()
        thumb.setObjectName("lensThumb")
        tpm = _pil_to_qpixmap(self._pil).scaled(
            136, 72, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        thumb.setPixmap(tpm)
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        thumb.setFixedSize(max(64, tpm.width() + 8), max(46, tpm.height() + 8))
        prev_row.addWidget(thumb)

        info_col = QVBoxLayout()
        info_col.setSpacing(3)
        self._status = QLabel(i18n.t("Распознаю текст локально…"))
        self._status.setObjectName("lensStatus")
        self._status.setWordWrap(True)
        info_col.addWidget(self._status)
        meta_txt = f"{self._meta['width']}×{self._meta['height']} px"
        if self._app_name:
            meta_txt += f" · {self._app_name}"
        meta_lbl = QLabel(meta_txt)
        meta_lbl.setObjectName("lensMeta")
        info_col.addWidget(meta_lbl)
        info_col.addStretch()
        prev_row.addLayout(info_col, 1)
        lay.addLayout(prev_row)

        # Кнопки режимов
        modes_row = QHBoxLayout()
        modes_row.setSpacing(6)
        self._mode_btns = {}
        for mid, label in lens_logic.MODES:
            b = QPushButton(i18n.t(label))
            b.setObjectName("lensMode")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=mid: self._select_mode(m))
            modes_row.addWidget(b, 1)
            self._mode_btns[mid] = b
        lay.addLayout(modes_row)

        # Прокручиваемый ответ
        scroll = QScrollArea()
        scroll.setObjectName("lensScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMinimumHeight(140)
        scroll.setMaximumHeight(290)
        self._ans = QLabel()
        self._ans.setObjectName("lensAns")
        self._ans.setWordWrap(True)
        self._ans.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._ans.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._ans.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        scroll.setWidget(self._ans)
        lay.addWidget(scroll)

        # Быстрый свой вопрос про область
        ask_row = QHBoxLayout()
        ask_row.setSpacing(6)
        self._inp = QLineEdit()
        self._inp.setObjectName("lensInput")
        self._inp.setPlaceholderText(i18n.t("Спроси про эту область…"))
        self._inp.returnPressed.connect(self._ask_custom)
        ask_row.addWidget(self._inp, 1)
        btn_go = QPushButton("→")
        btn_go.setObjectName("lensSend")
        btn_go.setFixedSize(34, 34)
        btn_go.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_go.clicked.connect(self._ask_custom)
        ask_row.addWidget(btn_go)
        lay.addLayout(ask_row)

        # Нижняя панель действий
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self._btn_copy = QPushButton(i18n.t("Копировать"))
        self._btn_copy.setObjectName("lensAction")
        self._btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_copy.clicked.connect(self._copy_answer)
        foot.addWidget(self._btn_copy)

        self._btn_chat = QPushButton(i18n.t("В чат"))
        self._btn_chat.setObjectName("lensAction")
        self._btn_chat.setCursor(Qt.CursorShape.PointingHandCursor)
        self._btn_chat.clicked.connect(self._to_chat)
        foot.addWidget(self._btn_chat)
        foot.addStretch()
        lay.addLayout(foot)

        root.addWidget(self._card)
        self._sync_mode_buttons()

    def _apply_style(self):
        dark = theme.is_dark(self._cfg)
        p = theme.fluent(dark)
        accent = self._cfg.get("color", "#FFCFA3")
        ink = "#14161A" if QColor(accent).lightness() > 140 else "#FFFFFF"
        self.setStyleSheet(f"""
            #lensCard {{
                background: {p['bg']};
                border: 1.5px solid {accent};
                border-radius: 18px;
            }}
            #lensTitle {{
                color: {p['text']};
                font-family: "{FONT_FAMILY}";
                font-size: 14px;
                font-weight: 700;
            }}
            #lensStatus {{
                color: {p['text']};
                font-family: "{FONT_FAMILY}";
                font-size: 12px;
                font-weight: 600;
            }}
            #lensMeta {{
                color: {p['muted']};
                font-family: "{FONT_FAMILY}";
                font-size: 11px;
            }}
            #lensThumb {{
                background: {p['card']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 3px;
            }}
            QPushButton#lensMode {{
                background: {p['card']};
                color: {p['muted']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 6px 8px;
                font-family: "{FONT_FAMILY}";
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#lensMode:hover {{
                background: {p['hover']};
                color: {p['text']};
            }}
            QPushButton#lensMode:checked {{
                background: {accent};
                color: {ink};
                border: 1px solid {accent};
            }}
            #lensScroll {{
                background: {p['card']};
                border: 1px solid {p['stroke']};
                border-radius: 12px;
            }}
            #lensAns {{
                background: transparent;
                color: {p['text']};
                font-family: "{FONT_FAMILY}";
                font-size: 13px;
                padding: 10px 12px;
            }}
            #lensInput {{
                background: {p['field']};
                color: {p['text']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 7px 10px;
                font-family: "{FONT_FAMILY}";
                font-size: 12.5px;
            }}
            #lensInput:focus {{
                border: 1.5px solid {accent};
            }}
            QPushButton#lensSend {{
                background: {accent};
                color: {ink};
                border: none;
                border-radius: 10px;
                font-size: 15px;
                font-weight: 700;
            }}
            QPushButton#lensAction, QPushButton#lensMini {{
                background: {p['card']};
                color: {p['text']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 6px 12px;
                font-family: "{FONT_FAMILY}";
                font-size: 12px;
                font-weight: 600;
            }}
            QPushButton#lensAction:hover, QPushButton#lensMini:hover {{
                background: {p['hover']};
                border-color: {accent};
            }}
            QPushButton#lensClose {{
                background: transparent;
                color: {p['muted']};
                border: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 700;
            }}
            QPushButton#lensClose:hover {{
                background: {p['hover']};
                color: {p['text']};
            }}
        """)

    def _position_near(self, r):
        self.adjustSize()
        w, h = self.width(), max(460, self.sizeHint().height())
        scr = QGuiApplication.screenAt(r.center()) or QGuiApplication.primaryScreen()
        avail = scr.availableGeometry() if scr else QRect(0, 0, 1920, 1080)
        # Пробуем справа от выделения, иначе слева, иначе снизу/сверху, строго в пределах монитора
        if r.right() + 14 + w <= avail.right():
            x = r.right() + 14
            y = max(avail.top() + 8, min(avail.bottom() - h - 8, r.top()))
        elif r.left() - 14 - w >= avail.left():
            x = r.left() - 14 - w
            y = max(avail.top() + 8, min(avail.bottom() - h - 8, r.top()))
        else:
            x = max(avail.left() + 8, min(avail.right() - w - 8, r.center().x() - w // 2))
            if r.bottom() + 14 + h <= avail.bottom():
                y = r.bottom() + 14
            else:
                y = max(avail.top() + 8, avail.bottom() - h - 12)
        self.move(int(x), int(y))

    def _sync_mode_buttons(self):
        for mid, btn in self._mode_btns.items():
            btn.setChecked(mid == self._mode)

    def _start_ocr(self):
        self._req_id += 1
        rid = self._req_id
        self._ans.setText(i18n.t("Читаю выделенную область…"))

        def work():
            from win import ocr as winocr
            txt = winocr.ocr_png(self._png)
            if not self._closed:
                self._sig.ocr_done.emit(rid, txt or "")

        threading.Thread(target=work, daemon=True).start()

    def _on_ocr_done(self, rid, text):
        if self._closed or rid != self._req_id:
            return
        self._ocr_text = text.strip()
        n = len(self._ocr_text)
        if n:
            self._status.setText(i18n.t("Текст распознан локально") + f" ({n})")
        else:
            self._status.setText(i18n.t("Текст не найден в области"))
        self._run_mode(self._mode)

    def _select_mode(self, mode):
        self._mode = mode
        self._sync_mode_buttons()
        if self._ocr_text is None:
            return
        self._run_mode(mode)

    def _ask_custom(self):
        q = self._inp.text().strip()
        if not q or self._ocr_text is None:
            return
        self._inp.clear()
        self._run_mode(self._mode, custom_question=q)

    def _run_mode(self, mode, custom_question=""):
        cache_key = (mode, custom_question)
        if not custom_question and cache_key in self._cache:
            self._set_answer(self._cache[cache_key])
            return

        if mode == "ocr" and not custom_question:
            ans = self._ocr_text if self._ocr_text else lens_logic.no_text_notice("ocr")
            self._cache[cache_key] = ans
            self._set_answer(ans, plain=True)
            return

        if not self._ocr_text and not custom_question:
            ans = lens_logic.no_text_notice(mode)
            self._cache[cache_key] = ans
            self._set_answer(ans)
            return

        self._req_id += 1
        rid = self._req_id
        self._current_text = ""
        self._ans.setText(i18n.t("Mico думает…"))
        prompt = lens_logic.build_prompt(
            mode, self._ocr_text or "", question=custom_question,
            window_title=self._win_title, app_name=self._app_name, meta=self._meta,
        )

        def work():
            try:
                buf = []

                def on_delta(chunk):
                    if self._closed or rid != self._req_id:
                        return
                    buf.append(chunk)
                    self._sig.delta.emit(rid, "".join(buf))

                res = self._ask_fn(prompt, on_delta)
                final = (res or "".join(buf)).strip()
                if not self._closed and rid == self._req_id:
                    self._sig.finished.emit(rid, final)
            except Exception as e:
                if not self._closed and rid == self._req_id:
                    self._sig.failed.emit(rid, str(e))

        threading.Thread(target=work, daemon=True).start()

    def _set_answer(self, text, plain=False):
        self._current_text = text or ""
        if plain:
            self._ans.setTextFormat(Qt.TextFormat.PlainText)
            self._ans.setText(self._current_text)
        else:
            self._ans.setTextFormat(Qt.TextFormat.RichText)
            self._ans.setText(rich_html(self._current_text, dark=theme.is_dark(self._cfg)))

    def _on_delta(self, rid, text):
        if self._closed or rid != self._req_id:
            return
        self._set_answer(text)

    def _on_finished(self, rid, text):
        if self._closed or rid != self._req_id:
            return
        if text:
            self._cache[(self._mode, "")] = text
            self._set_answer(text)

    def _on_failed(self, rid, err):
        if self._closed or rid != self._req_id:
            return
        fallback = f"Не получилось обратиться к облаку: {err}"
        if self._ocr_text:
            fallback += f"\n\nРаспознанный локально текст:\n{self._ocr_text}"
        self._set_answer(fallback, plain=True)

    def _copy_answer(self):
        txt = self._current_text or self._ocr_text or ""
        if txt:
            QGuiApplication.clipboard().setText(txt)
            self._btn_copy.setText(i18n.t("Скопировано ✓"))
            QTimer.singleShot(1400, lambda: (not self._closed) and self._btn_copy.setText(i18n.t("Копировать")))

    def _to_chat(self):
        txt = self._current_text or self._ocr_text or ""
        if txt:
            lbl = lens_logic.MODE_LABELS.get(self._mode, "Mico Lens")
            self.send_to_chat_requested.emit(f"Mico Lens ({lbl})", txt)
        self.close()

    def _reselect(self):
        self.close()
        self.reselect_requested.emit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() <= 48:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and (e.buttons() & Qt.MouseButton.LeftButton):
            self.move(e.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None
        super().mouseReleaseEvent(e)

    def closeEvent(self, e):
        self._closed = True
        super().closeEvent(e)


class LensController(QObject):
    """Управляет запуском Mico Lens из горячей клавиши, меню или чата."""
    def __init__(self, cfg, ask_fn, active_app_fn, on_send_to_chat=None, on_captured=None, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._ask_fn = ask_fn
        self._active_app_fn = active_app_fn
        self._on_send_to_chat = on_send_to_chat
        self._on_captured = on_captured
        self._overlay = None
        self._card = None
        self._mode = "explain"

    def start(self, mode="explain"):
        self._mode = mode if mode in lens_logic.MODE_IDS else "explain"
        for w in (self._overlay, self._card):
            try:
                if w is not None:
                    w.close()
            except RuntimeError:
                pass
        self._overlay = None
        self._card = None

        win_info = ("", "")
        try:
            win_info = self._active_app_fn() or ("", "")
        except Exception:
            pass
        self._last_win_info = win_info

        try:
            pil_screen, vrect = _grab_virtual_screen()
        except Exception:
            return False

        ov = LensOverlay(pil_screen, vrect, accent=self._cfg.get("color", "#FFCFA3"))
        ov.selected.connect(self._on_selected)
        ov.cancelled.connect(self._on_cancelled)
        self._overlay = ov
        ov.show()
        ov.raise_()
        ov.activateWindow()
        return True

    def _on_cancelled(self):
        self._overlay = None

    def _on_selected(self, pil_crop, screen_rect):
        self._overlay = None
        win_info = getattr(self, "_last_win_info", ("", ""))
        if callable(self._on_captured):
            self._on_captured(pil_crop, self._mode, win_info)
            return
        card = LensResultCard(
            pil_crop, screen_rect, self._cfg, self._ask_fn,
            window_info=win_info,
            initial_mode=self._mode,
        )
        card.reselect_requested.connect(lambda: QTimer.singleShot(80, lambda: self.start(self._mode)))
        if self._on_send_to_chat is not None:
            card.send_to_chat_requested.connect(self._on_send_to_chat)
        self._card = card
        card.show()
        card.raise_()
        card.activateWindow()
