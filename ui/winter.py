"""Зимнее оформление Mico AI: плавный снег, сугробы, ёлки и снеговик в настройках и чате, снежные значки разделов.
Всё рисуется кодом, без картинок. Включается в «Настройки → Зима» (winter_ui); зимний колпак Mico (winter_mico) рисует blob.py.
Все слои прозрачны для мыши: нажатия проходят к кнопкам под ними."""
import math
import random
import time
import weakref

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QWidget

from ui import motion

_LAYERS = []                                           # живые слои: weakref, чтобы переключатель обновлял всех сразу


def enabled(cfg):
    return bool(cfg.get("winter_ui")) if cfg is not None else False


def snow_enabled(cfg):
    """Медленный снежок и иней на поле ввода в чате: включены по умолчанию (chat_snow) или вместе с winter_ui."""
    if cfg is None:
        return False
    return bool(cfg.get("winter_ui") or cfg.get("chat_snow", True))


def refresh_all():
    """Показывает или прячет все слои по текущим настройкам (вызывается переключателем)."""
    for ref in list(_LAYERS):
        w = ref()
        if w is None:
            _LAYERS.remove(ref)
            continue
        try:
            w.sync()
        except RuntimeError:
            _LAYERS.remove(ref)


def _static_pixmap(widget, draw):
    """Неподвижную часть оформления рисуем один раз в картинку нужного размера и потом только показываем её."""
    dpr = max(1.0, float(widget.devicePixelRatioF()))
    w, h = max(1, widget.width()), max(1, widget.height())
    pm = QPixmap(int(w * dpr), int(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw(p, w, h)
    p.end()
    return pm


class _Layer(QWidget):
    """Общая основа: прозрачный слой на всю площадь родителя, сам следит за его размером и показом."""

    def __init__(self, parent, cfg, radius=0, enable_fn=None):
        super().__init__(parent)
        self.cfg, self.radius = cfg, radius
        self._enable_fn = enable_fn or enabled
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        parent.installEventFilter(self)
        _LAYERS.append(weakref.ref(self))
        self.setGeometry(parent.rect())
        self.hide()
        QTimer.singleShot(0, self.sync)

    def eventFilter(self, obj, ev):
        if obj is self.parent():
            kind = ev.type().name if hasattr(ev.type(), "name") else str(ev.type())
            if kind in ("Resize", "Show"):                  # перекомпоновка (LayoutRequest) слой не трогает: лишние raise_ и перерисовки
                self.setGeometry(self.parent().rect())
                if self.isVisible():
                    self.raise_()
                if kind == "Show":
                    QTimer.singleShot(0, self.sync)
            elif kind == "Hide":
                self._stop()
        return False

    def sync(self):
        on = self._enable_fn(self.cfg) and self.parent() is not None and self.parent().isVisible()
        if on:
            self.setGeometry(self.parent().rect())
            self.show()
            self.raise_()
            self._start()
        else:
            self.hide()
            self._stop()

    def _start(self):
        pass

    def _stop(self):
        pass

    def _clip(self, p):
        if self.radius:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), self.radius, self.radius)
            p.setClipPath(path)


class SnowOverlay(_Layer):
    """Плавно падающий снег. Хлопья разного размера, качаются из стороны в сторону, крупные падают быстрее и ярче.
    Снежинки рисуются из готовых картинок, а перерисовываются только области вокруг них, не всё окно.
    Пока идёт анимация карточки или смена раздела, снег стоит на месте."""

    def __init__(self, parent, cfg, radius=0, scene=False, light=False, enable_fn=None):
        super().__init__(parent, cfg, radius, enable_fn=enable_fn)
        self.scene = scene                              # рисовать ли ещё сугробы по нижнему краю
        self.light = light                              # легкий снег: меньше хлопьев (для настроек)
        self.flakes = []
        self._sprites = {}
        self._static = None                             # сугробы, нарисованные заранее
        self._static_key = None
        self._last = time.monotonic()
        self._t0 = self._last
        self._timer = QTimer(self)
        self._timer.setInterval(24)                     # плавный снег (~42 кадра/с, один общий dirty-QRegion)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._step)

    def _start(self):
        if not self._timer.isActive():
            self._last = time.monotonic()
            self._timer.start()

    def _stop(self):
        self._timer.stop()

    def _fill(self):
        w, h = max(1, self.width()), max(1, self.height())
        n = int(max(22, min(48, w * h / 9000)))         # меньше хлопьев: окно настроек перерисовывается быстрее
        if self.light:
            n = min(n, 14)                              # легкий снежок: редкие хлопья
        rnd = random.Random()
        while len(self.flakes) < n:
            self.flakes.append(self._new(w, h, rnd, True))
        del self.flakes[n:]

    @staticmethod
    def _new(w, h, rnd, anywhere):
        depth = rnd.random()                            # 0: далёкая мелкая, 1: близкая крупная
        return {"x": rnd.uniform(0, w), "y": rnd.uniform(-h * 0.1, h) if anywhere else rnd.uniform(-30, -4),
                "r": round((0.9 + 1.5 * depth) * 2) / 2, "v": 6.5 + 14.5 * depth, "ph": rnd.uniform(0, 6.28),
                "sw": 3.0 + 7.5 * rnd.random(), "a": 100 + int(135 * depth) // 16 * 16}   # спокойный медленный снег, размер и яркость по ступеням

    def _sprite(self, r, a):
        """Чёткий HiDPI-спрайт снежинки: мелкие — мягкие ледяные жемчужинки, крупные — тонкие 6-лучевые кристаллы."""
        key = (r, a)
        pm = self._sprites.get(key)
        if pm is None:
            dpr = max(1.0, float(self.devicePixelRatioF()))
            side = int(r * 2.2 * 2) + 5
            pm = QPixmap(int(side * dpr), int(side * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            c = QPointF(side / 2.0, side / 2.0)
            # Мягкое морозное свечение вокруг снежинки
            rg = QRadialGradient(c, r * 2.15)
            rg.setColorAt(0.0, QColor(246, 252, 255, a))
            rg.setColorAt(0.45, QColor(224, 240, 255, int(a * 0.42)))
            rg.setColorAt(1.0, QColor(210, 232, 255, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(rg))
            p.drawEllipse(c, r * 2.15, r * 2.15)
            if r >= 1.7:
                # Изящная 6-лучевая снежинка для крупных хлопьев переднего плана
                pen = QPen(QColor(255, 255, 255, min(255, int(a * 1.15))), max(0.75, r * 0.34),
                           Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                arm = r * 1.45
                for k in range(3):
                    ang = k * math.pi / 3.0
                    dx, dy = math.cos(ang) * arm, math.sin(ang) * arm
                    p.drawLine(QPointF(c.x() - dx, c.y() - dy), QPointF(c.x() + dx, c.y() + dy))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, min(255, int(a * 1.2))))
                p.drawEllipse(c, r * 0.48, r * 0.48)
            else:
                p.setBrush(QColor(255, 255, 255, min(255, int(a * 1.05))))
                p.drawEllipse(c, r * 0.92, r * 0.92)
            p.end()
            self._sprites[key] = pm
        return pm

    @staticmethod
    def _rect(f):
        half = int(f["r"] * 2.2) + 3
        return QRect(int(f["x"]) - half, int(f["y"]) - half, half * 2 + 2, half * 2 + 2)

    def _step(self):
        now = time.monotonic()
        dt = min(0.08, now - self._last)
        self._last = now
        if not self.isVisible() or motion.busy():       # карточка или раздел двигаются: снег ждёт, чтобы не мешать
            return
        self._fill()
        w, h = self.width(), self.height()
        rnd = random
        t = now - self._t0
        from PyQt6.QtGui import QRegion
        dirty = QRegion()
        for f in self.flakes:
            dirty += self._rect(f)
            f["y"] += f["v"] * dt
            f["x"] += math.sin(t * 0.45 + f["ph"]) * f["sw"] * dt
            if f["y"] > h + 6:
                f.update(self._new(w, h, rnd, False))
            elif f["x"] < -8:
                f["x"] = w + 6
            elif f["x"] > w + 8:
                f["x"] = -6
            dirty += self._rect(f)
        if not dirty.isEmpty():
            self.update(dirty)                          # один перерисовочный регион за кадр вместо десятков update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self._clip(p)
        dirty = ev.rect()
        if self.scene and enabled(self.cfg):
            key = (self.width(), self.height(), self.devicePixelRatioF())
            if self._static is None or self._static_key != key:
                self._static = _static_pixmap(self, lambda q, w, h: paint_drifts(q, QRectF(0, 0, w, h), 0.0, height=26))
                self._static_key = key
            p.drawPixmap(0, 0, self._static)
        for f in self.flakes:
            if not self._rect(f).intersects(dirty):
                continue
            pm = self._sprite(f["r"], f["a"])
            half = pm.width() / pm.devicePixelRatio() / 2.0
            p.drawPixmap(QPointF(f["x"] - half, f["y"] - half), pm)
        p.end()


class WinterScene(_Layer):
    """Открытка внизу бокового меню настроек: ночное небо со звёздами, сугроб, две ёлки, снеговик и подарки.
    Фон-открытку рисуем один раз; на каждом кадре перерисовываются только ёлки, снеговик и снег над ними.
    Если в меню мало места, остаются только ёлка и снеговик."""

    def __init__(self, parent, cfg, top_fn=None):
        super().__init__(parent, cfg)
        self.top_fn = top_fn                            # где кончаются пункты меню: ниже можно рисовать сцену
        self._t0 = time.monotonic()
        self._static = None
        self._static_key = None
        self._timer = QTimer(self)
        self._timer.setInterval(66)                     # гирлянды и снеговик: 15 кадров в секунду достаточно
        self._timer.timeout.connect(self._tick)

    def _start(self):
        if not self._timer.isActive():
            self._timer.start()

    def _stop(self):
        self._timer.stop()

    def _top(self):
        try:
            return int(self.top_fn()) if self.top_fn else 0
        except Exception:
            return 0

    def _tick(self):
        if motion.busy():
            return
        w, h = self.width(), self.height()
        free = h - self._top()
        if free < 60:
            return                                      # деревьев нет: перерисовывать нечего
        zone = min(free, 200) + 12
        self.update(QRect(0, max(0, h - zone), w, zone))

    @staticmethod
    def _draw_static(p, w, h):
        """Ночная открытка: скруглённый фон, звёзды, сугроб внизу. Рисуется один раз на размер (только свою полосу)."""
        card = QRectF(6, 6, max(1, w - 12), max(1, h - 12))
        path = QPainterPath()
        path.addRoundedRect(card, 16, 16)
        g = QLinearGradient(0, card.top(), 0, card.bottom())
        g.setColorAt(0, QColor(26, 38, 88, 240))
        g.setColorAt(1, QColor(58, 76, 136, 240))
        p.fillPath(path, QBrush(g))
        p.save()
        p.setClipPath(path)
        rnd = random.Random(21)
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(26):                             # звёзды открытки: верхняя половина карточки
            sx, sy = rnd.uniform(10, w - 10), rnd.uniform(10, h * 0.5)
            r_ = rnd.uniform(0.6, 1.5)
            p.setBrush(QColor(255, 255, 255, rnd.randint(90, 220)))
            p.drawEllipse(QPointF(sx, sy), r_, r_)
        paint_drifts(p, QRectF(0, h - 50, w, 50), 0.0, height=30)
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 50), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def _make_static(self, w, h):
        """Открытка в картинку нужного размера (размер — только полоса под пунктами меню)."""
        dpr = max(1.0, float(self.devicePixelRatioF()))
        pm = QPixmap(int(w * dpr), int(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_static(q, w, h)
        q.end()
        return pm

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        top = max(0, min(self.height(), self._top()))  # где кончаются пункты меню
        h = self.height() - top                          # открытка — только ниже них; выше ничего не красим
        if h < 60:
            p.end()
            return
        p.translate(0, top)
        key = (w, h, self.devicePixelRatioF())
        if self._static is None or self._static_key != key:
            self._static = self._make_static(w, h)
            self._static_key = key
        p.drawPixmap(0, 0, self._static)
        t = time.monotonic() - self._t0
        free = h
        if free >= 120:
            base = h - 30                              # над сугробом, внутри открытки
            size = min(1.0, free / 190.0)
            draw_tree(p, w * 0.22, base, 96 * size, t, 1)
            draw_tree(p, w * 0.50, base + 4, 66 * size, t, 2)
            draw_snowman(p, w * 0.80, base, 26 * size, t)
            if size > .7:
                draw_gifts(p, w * 0.08, base + 2, t)      # подарки у ёлки: больше зимнего вайба
            # падающий снег внизу меню: хлопья разной величины, каждый в своём ритме
            for i in range(14):
                u = ((t * (0.12 + (i % 5) * .03)) + i * .137) % 1.0
                x = (i * 0.0713 * w + math.sin(t * .7 + i) * 6) % w
                r = 1.0 + (i % 3) * .6
                p.setBrush(QColor(255, 255, 255, int(200 * (1 - u))))
                p.drawEllipse(QPointF(x, h - 10 - u * (min(free, 180) - 20)), r, r)
        elif free >= 60:
            draw_tree(p, w * 0.30, h - 20, 54, t, 1)
            draw_snowman(p, w * 0.72, h - 20, 15, t)
        p.end()


class FestiveLayer(_Layer):
    """Праздничные украшения окна: мигающая гирлянда по верхнему краю, сосульки и (по желанию) подарки с конфетной тростью внизу.
    Провод гирлянды, сосульки и подарки нарисованы заранее; на каждом кадре перерисовывается только полоска с лампочками."""

    STRIP = 46                                           # высота полоски гирлянды

    def __init__(self, parent, cfg, radius=0, gifts_x=None, icicles=True):
        super().__init__(parent, cfg, radius)
        self.gifts_x = gifts_x                           # слева направо: где ставить подарки; None: без подарков
        self.icicles = icicles                           # сосульки сверху: в настройках выключены
        self._t0 = time.monotonic()
        self._static = None
        self._static_key = None
        self._timer = QTimer(self)
        self._timer.setInterval(66)
        self._timer.timeout.connect(self._tick)

    def _start(self):
        if not self._timer.isActive():
            self._timer.start()

    def _stop(self):
        self._timer.stop()

    def _tick(self):
        if not motion.busy():
            self.update(QRect(0, 0, self.width(), self.STRIP))

    def _draw_static(self, p, w, h):
        if self.icicles:
            draw_icicles(p, w)
        draw_garland(p, w, 0.0, part="wire")
        if self.gifts_x is not None and h > 260:
            draw_gifts(p, self.gifts_x, h - 12, 0.0)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._clip(p)
        w, h = self.width(), self.height()
        key = (w, h, self.gifts_x, self.devicePixelRatioF())
        if self._static is None or self._static_key != key:
            self._static = _static_pixmap(self, self._draw_static)
            self._static_key = key
        p.drawPixmap(0, 0, self._static)
        draw_garland(p, w, time.monotonic() - self._t0, part="bulbs")
        p.end()


class InputFrostOverlay(QWidget):
    """Объёмные бугры снега сверху поля ввода чата и деликатный морозный иней в углах.
    Пока пользователь печатает, бугры снега максимально плавно и по чуть-чуть проседают (подтаивают),
    а когда пользователь не печатает — так же медленно и незаметно восстанавливаются обратно."""

    CAP_H = 13

    def __init__(self, target, cfg, radius=18):
        parent = target.parentWidget()
        super().__init__(parent)
        self._target = target
        self.cfg = cfg
        self.radius = radius
        self._frost_cache = None
        self._frost_key = None
        self._cap_scale = 1.0          # 1.0 = полные бугры снега, 0.14 = тонкая кромка при долгом наборе
        self._cap_target = 1.0
        self._last_count = 0
        self._last_type_t = 0.0
        self._last_frame_t = time.monotonic()
        self._idle_delay = 2.0         # пауза (с) без набора перед плавным восстановлением снега
        self._anim_timer = QTimer(self)
        self._anim_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._tick_snow)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        target.installEventFilter(self)
        if parent is not None:
            parent.installEventFilter(self)
        _LAYERS.append(weakref.ref(self))
        self.hide()
        QTimer.singleShot(0, self.sync)

    def _ensure_anim(self):
        if not self._anim_timer.isActive() and self.isVisible():
            self._last_frame_t = time.monotonic()
            self._anim_timer.start()

    def set_text_length(self, count, animate=True):
        """По чуть-чуть уменьшает бугры снега при вводе текста; без ввода снег максимально плавно восстанавливается."""
        n = max(0, int(count or 0))
        if not animate or not self.isVisible():
            self._last_count = n
            target = 1.0 if n == 0 else max(0.14, 1.0 - min(n, 55) / 55.0 * 0.86)
            self._cap_target = target
            self._cap_scale = target
            if target >= 0.999:
                self._anim_timer.stop()
            self.update()
            return
        now = time.monotonic()
        diff = abs(n - self._last_count)
        self._last_count = n
        if n > 0 and diff > 0:
            self._last_type_t = now
            # Каждый символ мягко сдвигает цель на ~1.6% (при вставке ограничиваем шаг, чтобы не было резкого скачка)
            step = min(0.075, 0.016 * min(diff, 5))
            self._cap_target = max(0.14, self._cap_target - step)
            self._ensure_anim()
        elif n == 0:
            # Поле очищено (сообщение отправлено): не прыгаем, а через короткую паузу плавно наращиваем снег обратно
            if self._cap_scale < 0.999 or self._cap_target < 0.999:
                self._last_type_t = min(self._last_type_t, now - 1.2)
                self._ensure_anim()

    def _tick_snow(self):
        now = time.monotonic()
        dt = min(0.05, max(0.001, now - self._last_frame_t))
        self._last_frame_t = now
        idle = now - self._last_type_t
        if idle >= self._idle_delay:
            # Пользователь не печатает: бугры снега медленно, бархатно восстанавливаются
            recover_rate = 0.095 if self._last_count == 0 else 0.048
            self._cap_target = min(1.0, self._cap_target + recover_rate * dt)
        # Экспоненциальное сглаживание (tau 0.95с на таяние, 1.5с на восстановление — максимально плавно)
        tau = 0.95 if self._cap_target < self._cap_scale else 1.50
        alpha = 1.0 - math.exp(-dt / tau)
        self._cap_scale += (self._cap_target - self._cap_scale) * alpha
        if self._cap_target >= 0.999 and abs(1.0 - self._cap_scale) < 0.0015 and idle >= self._idle_delay:
            self._cap_scale = 1.0
            self._cap_target = 1.0
            self._anim_timer.stop()
        self.update()

    def hideEvent(self, e):
        self._anim_timer.stop()
        super().hideEvent(e)

    def _fit(self):
        t = self._target
        if t is None:
            return
        g = t.geometry()
        if g.width() <= 0 or g.height() <= 0:
            return
        self.setGeometry(g.left(), max(0, g.top() - self.CAP_H), g.width(), g.height() + self.CAP_H)

    def eventFilter(self, obj, ev):
        kind = ev.type().name if hasattr(ev.type(), "name") else str(ev.type())
        if kind in ("Resize", "Move", "Show"):
            self._fit()
            if self.isVisible():
                self.raise_()
            if kind == "Show":
                QTimer.singleShot(0, self.sync)
        elif obj is self._target and kind == "Hide":
            self.hide()
        return False

    def sync(self):
        t = self._target
        on = snow_enabled(self.cfg) and t is not None and t.isVisible()
        if on:
            self._fit()
            self.show()
            self.raise_()
            if self._cap_scale < 0.999 or self._cap_target < 0.999:
                self._ensure_anim()
            self.update()
        else:
            self._anim_timer.stop()
            self.hide()

    def _render_frost_cache(self, w, h, dark):
        """Статичный кэш морозного инея в углах поля ввода — перерисовывается только при смене размера/темы."""
        dpr = max(1.0, float(self.devicePixelRatioF()))
        pm = QPixmap(int(max(1, w) * dpr), int(max(1, h) * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cap = self.CAP_H
        r = float(self.radius)
        box = QRectF(0.5, cap + 0.5, max(1.0, w - 1.0), max(1.0, h - cap - 1.0))

        # Мягкий иней и тонкие морозные кристаллы внутри левого и правого углов поля ввода
        clip = QPainterPath()
        clip.addRoundedRect(box, r, r)
        p.save()
        p.setClipPath(clip)
        frost_alpha = 56 if dark else 66
        for cx, cy, rad, a_mul in (
            (box.right() - 6, box.top() + box.height() * 0.44, min(box.width() * 0.25, 124), 1.0),
            (box.left() + 6, box.bottom() - 6, min(box.width() * 0.16, 80), 0.78),
        ):
            rg = QRadialGradient(cx, cy, rad)
            rg.setColorAt(0.0, QColor(225, 240, 255, int(frost_alpha * a_mul)))
            rg.setColorAt(0.45, QColor(210, 232, 255, int(frost_alpha * 0.42 * a_mul)))
            rg.setColorAt(1.0, QColor(210, 232, 255, 0))
            p.fillRect(box, rg)

        rnd = random.Random(4207)
        for corner in ("right", "left"):
            count = 18 if corner == "right" else 10
            for _ in range(count):
                if corner == "right":
                    x0 = box.right() - rnd.uniform(1, min(72, box.width() * 0.17))
                    y0 = box.top() + rnd.uniform(2, box.height() - 2)
                else:
                    x0 = box.left() + rnd.uniform(1, min(46, box.width() * 0.11))
                    y0 = box.bottom() - rnd.uniform(2, box.height() * 0.74)
                ang = rnd.uniform(0, math.tau)
                ln = rnd.uniform(5, 17)
                al = rnd.randint(24, 68) if dark else rnd.randint(28, 74)
                p.setPen(QPen(QColor(232, 244, 255, al), 0.75))
                p.drawLine(QPointF(x0, y0), QPointF(x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln))
            dots = 52 if corner == "right" else 26
            p.setPen(Qt.PenStyle.NoPen)
            for _ in range(dots):
                if corner == "right":
                    dx = box.right() - (rnd.random() ** 1.6) * min(86, box.width() * 0.21)
                    dy = box.top() + rnd.uniform(2, box.height() - 2)
                else:
                    dx = box.left() + (rnd.random() ** 1.6) * min(50, box.width() * 0.13)
                    dy = box.bottom() - (rnd.random() ** 1.3) * box.height() * 0.86
                sr = rnd.uniform(0.5, 1.35)
                p.setBrush(QColor(240, 248, 255, rnd.randint(38, 138)))
                p.drawEllipse(QPointF(dx, dy), sr, sr)
        p.restore()
        p.end()
        return pm

    @staticmethod
    def _mound_profile(u, scale):
        """Натуральный рельеф снежных бугров вдоль верхней кромки поля ввода (u в [0..1])."""
        # Плавные округлые плечи сугроба у левого и правого скругления рамки
        shoulder = 0.085
        if u < shoulder:
            t = u / shoulder
            env = math.sin(t * math.pi * 0.5) ** 0.72
        elif u > 1.0 - shoulder:
            t = (1.0 - u) / shoulder
            env = math.sin(t * math.pi * 0.5) ** 0.72
        else:
            env = 1.0
        # Многоуровневые природные бугры и мягкие ложбинки сугроба (как настоящая шапка снега на кромке)
        hills = (0.64
                 + 0.14 * math.sin(u * 13.4 + 0.45)
                 + 0.11 * math.sin(u * 29.0 + 1.85)
                 + 0.075 * math.sin(u * 53.5 + 0.90)
                 + 0.045 * math.cos(u * 87.0 + 2.40))
        # Мелкие органичные выемки между буграми (сглаживаются при таянии)
        dip_w = 0.25 + 0.75 * scale
        dip = 0.065 * dip_w * max(0.0, math.sin(u * 37.0 + 1.1) ** 6)
        return max(0.0, env * max(0.28, hills - dip))

    def _draw_snowcap(self, p, w, h):
        """Рельефные бугры снега сверху поля ввода: мягко оседают при вводе и плавно отрастают в покое."""
        scale = max(0.0, min(1.0, float(self._cap_scale)))
        if scale <= 0.02:
            return
        cap = self.CAP_H
        r = float(self.radius)
        box_left = 0.5
        box_right = max(1.5, w - 0.5)
        box_top = cap + 0.5
        inset = max(7.0, r * 0.44)
        if w <= inset * 2 + 16:
            return
        # При таянии бугры плавно оседают и едва заметно подтягиваются к центру
        melt_shrink = (1.0 - scale) * min(16.0, w * 0.035)
        left_x = box_left + inset + melt_shrink
        right_x = box_right - inset - melt_shrink
        span = right_x - left_x
        if span < 28.0:
            return
        max_h = max(1.1, (cap - 1.5) * (scale ** 0.92))
        y_bot = box_top + 1.15

        steps = max(28, min(72, int(span / 6.0)))
        pts = []
        for i in range(steps + 1):
            u = i / steps
            x = left_x + span * u
            mound = self._mound_profile(u, scale)
            y = y_bot - max_h * mound
            pts.append((x, y))

        # Гладкий контур бугров по квадратичным средним точкам (ни одной угловатой грани)
        crest = QPainterPath()
        crest.moveTo(pts[0][0], y_bot)
        crest.lineTo(pts[0][0], pts[0][1])
        for i in range(1, len(pts) - 1):
            mx = (pts[i][0] + pts[i + 1][0]) * 0.5
            my = (pts[i][1] + pts[i + 1][1]) * 0.5
            crest.quadTo(pts[i][0], pts[i][1], mx, my)
        crest.lineTo(pts[-1][0], pts[-1][1])

        snow = QPainterPath(crest)
        snow.lineTo(pts[-1][0], y_bot)
        snow.closeSubpath()

        alpha_k = 0.52 + 0.48 * scale
        y_min = min(pt[1] for pt in pts)
        g = QLinearGradient(0, y_min - 0.5, 0, y_bot + 0.5)
        g.setColorAt(0.0, QColor(255, 255, 255, int(252 * alpha_k)))
        g.setColorAt(0.52, QColor(234, 244, 255, int(242 * alpha_k)))
        g.setColorAt(1.0, QColor(194, 218, 245, int(222 * alpha_k)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawPath(snow)

        # Мягкий белый блик точно по рельефу верхних бугров и деликатная тень в месте касания рамки
        rim = QPen(QColor(255, 255, 255, int(235 * alpha_k)), 1.0)
        rim.setCapStyle(Qt.PenCapStyle.RoundCap)
        rim.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(rim)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(crest)

        p.setPen(QPen(QColor(152, 190, 230, int(125 * alpha_k)), 0.85))
        p.drawLine(QPointF(left_x + 3.0, y_bot - 0.25), QPointF(right_x - 3.0, y_bot - 0.25))

    def paintEvent(self, _):
        from ui import theme
        dark = theme.is_dark(self.cfg) if self.cfg is not None else True
        key = (self.width(), self.height(), self.devicePixelRatioF(), dark)
        if self._frost_cache is None or self._frost_key != key:
            self._frost_cache = self._render_frost_cache(self.width(), self.height(), dark)
            self._frost_key = key
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.save()
        p.setOpacity(0.42 + 0.58 * max(0.0, min(1.0, self._cap_scale)))
        p.drawPixmap(0, 0, self._frost_cache)
        p.restore()
        self._draw_snowcap(p, self.width(), self.height())
        p.end()


def install_input_frost(target, cfg, radius=18):
    """Вешает на поле ввода чата снежную шапку сверху и морозный иней в углах."""
    return InputFrostOverlay(target, cfg, radius=radius)


def install(widget, cfg, radius=0, scene=False, festive=False, gifts_x=None, icicles=True, light=False, chat_mode=False):
    """Вешает на окно зимние слои: украшения (по желанию) и поверх них снег. Возвращает слой снега (все слои держатся за родителем)."""
    if festive:
        FestiveLayer(widget, cfg, radius=radius, gifts_x=gifts_x, icicles=icicles)
    layer = SnowOverlay(widget, cfg, radius=radius, scene=scene, light=light,
                        enable_fn=snow_enabled if chat_mode else None)
    return layer


# ---------- рисование ----------
def paint_drifts(p, rect, t, height=30):
    """Два плавных слоя сугробов на кубических сплайнах с чётким морозным бликом по гребню."""
    p.save()
    for layer, (col, amp, lift) in enumerate(((QColor(198, 220, 245, 220), 0.52, 0.0), (QColor(255, 255, 255, 248), 0.38, -8.5))):
        x0, x1, base = rect.left(), rect.right(), rect.bottom()
        n = 12
        pts = [QPointF(x0 + (x1 - x0) * i / n,
                       base - height * (0.62 + amp * 0.28 * math.sin(i * 1.05 + layer * 1.7 + t * 0.15)) + lift)
               for i in range(n + 1)]
        crest = QPainterPath()
        crest.moveTo(pts[0])
        for i in range(1, len(pts)):
            p0, p1 = pts[i - 1], pts[i]
            mx = (p0.x() + p1.x()) * 0.5
            crest.cubicTo(QPointF(mx, p0.y()), QPointF(mx, p1.y()), p1)
        path = QPainterPath(crest)
        path.lineTo(x1, base)
        path.lineTo(x0, base)
        path.closeSubpath()
        g = QLinearGradient(0, base - height, 0, base)
        g.setColorAt(0.0, col)
        g.setColorAt(0.65, QColor(max(0, col.red() - 10), max(0, col.green() - 7), min(255, col.blue()), col.alpha()))
        g.setColorAt(1.0, QColor(max(0, col.red() - 26), max(0, col.green() - 18), min(255, col.blue()), col.alpha()))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawPath(path)
        # Чёткий светящийся край снега по верхнему гребню сугроба
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 195 if layer == 1 else 115), 1.35 if layer == 1 else 1.0))
        p.drawPath(crest)
    p.restore()


def draw_tree(p, x, base, h, t, seed=1):
    """Чёткая пушистая ёлка: ствол, три яруса с тенями и объёмным снегом, сияющие огоньки и золотая звезда."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    w = h * 0.64
    # Мягкая тень на снегу под ёлкой
    p.setBrush(QColor(135, 168, 210, 85))
    p.drawEllipse(QPointF(x, base + 1), w * 0.42, max(2.2, h * 0.045))
    # Ствол с объёмом
    tg = QLinearGradient(x - w * 0.07, 0, x + w * 0.07, 0)
    tg.setColorAt(0.0, QColor(92, 58, 36))
    tg.setColorAt(0.5, QColor(132, 86, 54))
    tg.setColorAt(1.0, QColor(78, 48, 30))
    p.setBrush(QBrush(tg))
    p.drawRoundedRect(QRectF(x - w * 0.07, base - h * 0.12, w * 0.14, h * 0.13), 2, 2)

    tiers = ((0.10, 0.94, 0.50), (0.34, 0.72, 0.40), (0.56, 0.50, 0.32))
    lights = []
    for i, (y0, wf, hf) in enumerate(tiers):
        top = base - h * (y0 + hf) - h * 0.04
        bot = base - h * y0
        half = w * wf / 2
        g = QLinearGradient(x - half, top, x + half, bot)
        g.setColorAt(0.0, QColor(62, 162, 108))
        g.setColorAt(0.55, QColor(34, 122, 80))
        g.setColorAt(1.0, QColor(20, 82, 56))
        p.setBrush(QBrush(g))
        path = QPainterPath()
        path.moveTo(x, top)
        path.cubicTo(x + half * 0.42, top + (bot - top) * 0.48, x + half * 0.78, bot - (bot - top) * 0.14, x + half, bot)
        path.quadTo(x + half * 0.48, bot + h * 0.045, x, bot + h * 0.025)
        path.quadTo(x - half * 0.48, bot + h * 0.045, x - half, bot)
        path.cubicTo(x - half * 0.78, bot - (bot - top) * 0.14, x - half * 0.42, top + (bot - top) * 0.48, x, top)
        path.closeSubpath()
        p.drawPath(path)

        # Пушистая снежная шапка на ветках яруса
        cap = QPainterPath()
        cap.moveTo(x, top)
        cap.lineTo(x + half * 0.56, top + (bot - top) * 0.50)
        for k in range(4):
            xx = x + half * (0.56 - 0.28 * (k + 1))
            cap.quadTo(xx + half * 0.14, top + (bot - top) * (0.64 if k % 2 == 0 else 0.48), xx, top + (bot - top) * 0.50)
        cap.lineTo(x - half * 0.56, top + (bot - top) * 0.50)
        cap.closeSubpath()
        cg = QLinearGradient(0, top, 0, top + (bot - top) * 0.62)
        cg.setColorAt(0.0, QColor(255, 255, 255, 250))
        cg.setColorAt(1.0, QColor(214, 232, 252, 235))
        p.setBrush(QBrush(cg))
        p.drawPath(cap)

        for k in range(3):
            lights.append((x + (k - 1) * half * 0.46, bot - (bot - top) * 0.20 - ((k + i) % 2) * 3))

    # Сияющие ёлочные огоньки с мягким ореолом и бликом
    cols = ((255, 96, 96), (255, 218, 96), (104, 198, 255), (255, 146, 224))
    for j, (lx, ly) in enumerate(lights):
        a = 0.5 + 0.5 * math.sin(t * 2.4 + j * 1.3 + seed)
        c = cols[(j + seed) % len(cols)]
        gl = QRadialGradient(QPointF(lx, ly), 6.5)
        gl.setColorAt(0.0, QColor(c[0], c[1], c[2], int(40 + 115 * a)))
        gl.setColorAt(1.0, QColor(c[0], c[1], c[2], 0))
        p.setBrush(QBrush(gl))
        p.drawEllipse(QPointF(lx, ly), 6.5, 6.5)
        p.setBrush(QColor(c[0], c[1], c[2], int(140 + 115 * a)))
        p.drawEllipse(QPointF(lx, ly), 2.5, 2.5)
        p.setBrush(QColor(255, 255, 255, int(110 + 120 * a)))
        p.drawEllipse(QPointF(lx - 0.7, ly - 0.7), 0.9, 0.9)

    # Золотая звезда с мягким сиянием на макушке
    cx, cy, r = x, base - h * 0.97 - 3, h * 0.08
    sg = QRadialGradient(QPointF(cx, cy), r * 2.2)
    sg.setColorAt(0.0, QColor(255, 224, 120, 140))
    sg.setColorAt(1.0, QColor(255, 224, 120, 0))
    p.setBrush(QBrush(sg))
    p.drawEllipse(QPointF(cx, cy), r * 2.2, r * 2.2)
    star = QPainterPath()
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr_ = r if i % 2 == 0 else r * 0.44
        pt = QPointF(cx + math.cos(ang) * rr_, cy + math.sin(ang) * rr_)
        star.moveTo(pt) if i == 0 else star.lineTo(pt)
    star.closeSubpath()
    p.setBrush(QColor(255, 222, 102, 248))
    p.drawPath(star)
    p.restore()


def draw_snowman(p, x, base, r, t):
    """Чёткий объёмный снеговик: 3D-снежные комья, румянец, улыбка, полосатый шарф, шапка с лентой и ветвистые руки."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)

    def ball(cx, cy, rad):
        g = QRadialGradient(QPointF(cx - rad * 0.32, cy - rad * 0.36), rad * 1.35)
        g.setColorAt(0.0, QColor(255, 255, 255))
        g.setColorAt(0.65, QColor(234, 244, 254))
        g.setColorAt(1.0, QColor(184, 208, 238))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), rad, rad)
        p.setPen(QPen(QColor(172, 198, 230, 110), 0.7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), rad, rad)
        p.setPen(Qt.PenStyle.NoPen)

    sway = math.sin(t * 1.3) * r * 0.06
    r1, r2, r3 = r, r * 0.74, r * 0.54
    c1 = base - r1
    c2 = base - r1 * 2 + r2 * 0.28
    c3 = c2 - r2 - r3 * 0.62

    # Тень на снегу под снеговиком
    p.setBrush(QColor(135, 168, 210, 90))
    p.drawEllipse(QPointF(x, base + 1), r1 * 0.95, max(2.2, r1 * 0.22))

    # Разветвлённые руки-веточки
    p.setPen(QPen(QColor(112, 74, 48), max(1.6, r * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for s in (-1, 1):
        ax0, ay0 = x + s * r2 * 0.82, c2 - r2 * 0.08
        ax1, ay1 = x + s * r2 * 1.72, c2 - r2 * 0.74 + math.sin(t * 1.6 + s) * 2
        p.drawLine(QPointF(ax0, ay0), QPointF(ax1, ay1))
        # Веточки-пальчики
        p.setPen(QPen(QColor(112, 74, 48), max(1.1, r * 0.055), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(ax0 + (ax1 - ax0) * 0.68, ay0 + (ay1 - ay0) * 0.68),
                   QPointF(ax1 + s * r * 0.14, ay1 - r * 0.24))
        p.drawLine(QPointF(ax0 + (ax1 - ax0) * 0.78, ay0 + (ay1 - ay0) * 0.78),
                   QPointF(ax1 + s * r * 0.20, ay1 + r * 0.06))
        p.setPen(QPen(QColor(112, 74, 48), max(1.6, r * 0.09), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setPen(Qt.PenStyle.NoPen)

    ball(x, c1, r1)
    p.setBrush(QColor(162, 190, 225, 90))                # контактная тень между нижним и средним комом
    p.drawEllipse(QPointF(x, c2 + r2 * 0.85), r2 * 0.68, r2 * 0.18)
    ball(x, c2, r2)
    ball(x + sway, c3, r3)

    hx = x + sway
    # Румянец
    p.setBrush(QColor(255, 146, 156, 105))
    for s in (-1, 1):
        p.drawEllipse(QPointF(hx + s * r3 * 0.44, c3 + r3 * 0.12), r3 * 0.18, r3 * 0.11)
    # Глаза с бликами и угольные пуговицы
    p.setBrush(QColor(36, 38, 50))
    for s in (-1, 1):
        ex, ey = hx + s * r3 * 0.30, c3 - r3 * 0.16
        p.drawEllipse(QPointF(ex, ey), r * 0.068, r * 0.068)
        p.setBrush(QColor(255, 255, 255, 230))
        p.drawEllipse(QPointF(ex - r * 0.018, ey - r * 0.02), r * 0.022, r * 0.022)
        p.setBrush(QColor(36, 38, 50))
    for k in range(3):
        p.drawEllipse(QPointF(x, c2 - r2 * 0.12 + r2 * 0.34 * k), r * 0.062, r * 0.062)
    # Улыбка из угольков
    for k in (-2, -1, 0, 1, 2):
        p.drawEllipse(QPointF(hx + k * r3 * 0.13, c3 + r3 * 0.32 - abs(k) * r3 * 0.03), r * 0.034, r * 0.034)
    # Объёмная морковка
    nose = QPainterPath()
    nose.moveTo(hx - r3 * 0.05, c3 - r3 * 0.02)
    nose.lineTo(hx + r3 * 0.96, c3 + r3 * 0.12)
    nose.lineTo(hx - r3 * 0.05, c3 + r3 * 0.24)
    nose.closeSubpath()
    ng = QLinearGradient(hx, c3 - r3 * 0.02, hx, c3 + r3 * 0.24)
    ng.setColorAt(0.0, QColor(255, 166, 66))
    ng.setColorAt(1.0, QColor(224, 98, 28))
    p.setBrush(QBrush(ng))
    p.drawPath(nose)
    # Вязаный полосатый шарф
    p.setBrush(QColor(224, 54, 66))
    p.drawRoundedRect(QRectF(hx - r3 * 0.88, c3 + r3 * 0.60, r3 * 1.76, r3 * 0.38), r3 * 0.19, r3 * 0.19)
    p.drawRoundedRect(QRectF(hx + r3 * 0.26, c3 + r3 * 0.72, r3 * 0.36, r3 * 0.94), r3 * 0.12, r3 * 0.12)
    p.setBrush(QColor(255, 224, 130, 220))
    p.drawRect(QRectF(hx + r3 * 0.26, c3 + r3 * 1.18, r3 * 0.36, r3 * 0.13))
    p.drawRect(QRectF(hx + r3 * 0.26, c3 + r3 * 1.42, r3 * 0.36, r3 * 0.11))
    # Цилиндр с красной лентой и полоской снега на полях
    hat_g = QLinearGradient(hx - r3 * 0.64, c3 - r3 * 1.25, hx + r3 * 0.64, c3 - r3 * 0.45)
    hat_g.setColorAt(0.0, QColor(78, 84, 108))
    hat_g.setColorAt(1.0, QColor(42, 46, 62))
    p.setBrush(QBrush(hat_g))
    p.drawRoundedRect(QRectF(hx - r3 * 0.64, c3 - r3 * 1.26, r3 * 1.28, r3 * 0.82), r3 * 0.12, r3 * 0.12)
    p.setBrush(QColor(224, 54, 66))
    p.drawRect(QRectF(hx - r3 * 0.64, c3 - r3 * 0.66, r3 * 1.28, r3 * 0.18))
    p.setBrush(QColor(52, 56, 74))
    p.drawRoundedRect(QRectF(hx - r3 * 0.90, c3 - r3 * 0.52, r3 * 1.80, r3 * 0.18), r3 * 0.09, r3 * 0.09)
    p.setBrush(QColor(246, 252, 255, 235))
    p.drawRoundedRect(QRectF(hx - r3 * 0.56, c3 - r3 * 1.30, r3 * 0.90, r3 * 0.14), r3 * 0.07, r3 * 0.07)
    p.restore()


BULBS = ((255, 82, 82), (255, 206, 84), (96, 214, 130), (96, 170, 255), (255, 140, 220))


def draw_garland(p, w, t, part=None):
    """Гирлянда: провисающий провод, цветные лампочки по очереди мигают и светятся.
    part: \"wire\" — только провод (его рисуют заранее), \"bulbs\" — только лампочки, None — всё."""
    p.save()
    step = 120.0
    n = max(2, int(w / step) + 1)
    sw = w / n
    wire = QPen(QColor(20, 70, 52, 230), 1.6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(n):
        x0, x1 = i * sw, (i + 1) * sw
        if part != "bulbs":
            path = QPainterPath()
            path.moveTo(x0, 1)
            path.quadTo((x0 + x1) / 2, 30, x1, 1)
            p.setPen(wire)
            p.drawPath(path)
        if part == "wire":
            continue
        for k in range(1, 5):                             # лампочки вдоль провисания
            u = k / 5.0
            x = x0 + (x1 - x0) * u
            y = 1 + 2 * 14.5 * u * (1 - u) * 1.0 * 2 - 0.0
            col = BULBS[(i * 4 + k) % len(BULBS)]
            tw = 0.5 + 0.5 * math.sin(t * 2.6 + i * 1.7 + k * 0.9)
            glow = QRadialGradient(QPointF(x, y + 6), 13)
            glow.setColorAt(0, QColor(col[0], col[1], col[2], int(50 + 110 * tw)))
            glow.setColorAt(1, QColor(col[0], col[1], col[2], 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(glow))
            p.drawEllipse(QPointF(x, y + 6), 13, 13)
            p.setBrush(QColor(40, 60, 52, 240))             # цоколь
            p.drawRoundedRect(QRectF(x - 2, y - 1, 4, 4), 1, 1)
            p.setBrush(QColor(col[0], col[1], col[2], int(150 + 105 * tw)))
            p.drawEllipse(QPointF(x, y + 5.5), 3.2, 4.4)
            p.setBrush(QColor(255, 255, 255, int(120 * tw)))
            p.drawEllipse(QPointF(x - 1, y + 4), 1.0, 1.4)
    p.restore()


def draw_icicles(p, w):
    """Чёткие хрустальные сосульки по верхней кромке с ледяным бликом по грани."""
    rnd = random.Random(11)
    p.save()
    x = 4.0
    while x < w - 4:
        wd = rnd.uniform(5.5, 9.5)
        ln = rnd.uniform(7, 21)
        g = QLinearGradient(0, 0, 0, ln)
        g.setColorAt(0.0, QColor(242, 250, 255, 220))
        g.setColorAt(0.6, QColor(196, 228, 252, 165))
        g.setColorAt(1.0, QColor(168, 214, 252, 80))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        tri = QPainterPath()
        tri.moveTo(x, 0)
        tri.lineTo(x + wd, 0)
        tri.quadTo(x + wd * 0.58, ln * 0.55, x + wd * 0.5, ln)
        tri.quadTo(x + wd * 0.42, ln * 0.55, x, 0)
        p.drawPath(tri)
        # Острый хрустальный блик по левой грани сосульки
        p.setPen(QPen(QColor(255, 255, 255, 190), 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x + wd * 0.28, 1.0), QPointF(x + wd * 0.48, ln * 0.78))
        x += wd + rnd.uniform(6, 20)
    p.restore()


def draw_gifts(p, x, base, t):
    """Стопка подарков с бантами, рядом конфетная трость и маленькая ёлочная игрушка."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)

    def box(bx, by, bw, bh, col, rib):
        g = QLinearGradient(bx, by, bx + bw, by + bh)
        g.setColorAt(0, QColor(*col))
        g.setColorAt(1, QColor(max(0, col[0] - 40), max(0, col[1] - 40), max(0, col[2] - 40)))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 4, 4)
        p.setBrush(QColor(*rib))
        p.drawRect(QRectF(bx + bw / 2 - 2.5, by, 5, bh))
        p.drawRect(QRectF(bx, by + bh * 0.38, bw, 5))
        p.drawEllipse(QPointF(bx + bw / 2 - 5, by - 2), 5, 3.5)           # бант
        p.drawEllipse(QPointF(bx + bw / 2 + 5, by - 2), 5, 3.5)
        p.setBrush(QColor(rib[0] - 25, rib[1] - 25, rib[2] - 25))
        p.drawEllipse(QPointF(bx + bw / 2, by - 1), 2.4, 2.4)
    box(x, base - 30, 36, 30, (220, 60, 66), (255, 214, 120))
    box(x + 40, base - 22, 28, 22, (70, 150, 220), (255, 255, 255))
    box(x + 12, base - 54, 24, 24, (60, 160, 100), (255, 120, 140))
    # конфетная трость
    cx, cy = x + 82, base
    cane = QPainterPath()
    cane.moveTo(cx, cy)
    cane.lineTo(cx, cy - 40)
    cane.arcTo(QRectF(cx - 8, cy - 56, 16, 16), 0, 180)
    pen = QPen(QColor(255, 255, 255), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)
    p.drawPath(cane)
    pen2 = QPen(QColor(226, 50, 60), 5.0, Qt.PenStyle.DashLine, Qt.PenCapStyle.FlatCap)
    pen2.setDashPattern([0.9, 1.9])
    p.setPen(pen2)
    p.drawPath(cane)
    p.restore()


# ---------- значки зимой: только цвет, без снега ----------
def snowy_icon(icon, size=18):
    """Значок раздела с снежной шапкой сверху: белая «шапка» поверх рисунка."""
    pm = icon.pixmap(size, size)
    if pm.isNull():
        return icon
    out = QPixmap(pm)
    q = QPainter(out)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setPen(Qt.PenStyle.NoPen)
    w = out.width()
    q.setBrush(QColor(255, 255, 255, 240))
    cap = QPainterPath()
    cap.addEllipse(QRectF(w * 0.18, -w * 0.02, w * 0.64, w * 0.2))
    cap.addEllipse(QRectF(w * 0.12, w * 0.02, w * 0.3, w * 0.16))
    cap.addEllipse(QRectF(w * 0.5, w * 0.03, w * 0.36, w * 0.15))
    q.drawPath(cap)
    q.end()
    return QIcon(out)


ICE = "#8DC4F2"                                        # льдисто-голубой цвет значков зимой


class PreviewCard(QWidget):
    """Живая открытка справа в разделе «Зима»: ночное небо, падающий снег, ёлки и снеговик."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(230, 300)
        self._t0 = time.monotonic()
        rnd = random.Random(7)
        self._flakes = [(rnd.random(), rnd.random(), 1 + 2.2 * rnd.random(), 0.05 + 0.1 * rnd.random(), rnd.random() * 6.28) for _ in range(70)]
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

    def _tick(self):
        if self.isVisible() and not motion.busy():
            self.update()

    def showEvent(self, e):
        self._timer.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._timer.stop()
        super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        t = time.monotonic() - self._t0
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 18, 18)
        p.setClipPath(path)
        # небо: от тёмной синевы у зенита к мягкому сиреневому у горизонта, как зимним вечером
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor(14, 26, 70))
        g.setColorAt(0.5, QColor(48, 84, 150))
        g.setColorAt(0.85, QColor(168, 196, 236))
        g.setColorAt(1, QColor(214, 228, 248))
        p.fillRect(QRectF(0, 0, w, h), QBrush(g))
        p.setPen(Qt.PenStyle.NoPen)
        # звёзды разного размера, каждая мерцает в своём ритме
        for i in range(26):
            sx, sy = (i * 0.173 + 0.07) % 1.0, (i * 0.291 + 0.05) % 0.5
            tw = 0.5 + 0.5 * math.sin(t * (1.2 + (i % 4) * .4) + i)
            p.setBrush(QColor(255, 255, 255, int(60 + 170 * tw)))
            r = 0.9 + (i % 3) * .5
            p.drawEllipse(QPointF(sx * w, sy * h), r, r)
            if i % 7 == 0 and tw > .85:                              # редкая звёздочка-искорка
                p.setBrush(QColor(255, 255, 255, 150))
                p.drawEllipse(QPointF(sx * w, sy * h), r * 2.4, r * .5)
        # луна с ореолом (истинный вырез серпа без видимого «тёмного круга» на небе)
        mx, my = w * 0.8, h * 0.16
        halo = QRadialGradient(QPointF(mx, my), 42)
        halo.setColorAt(0, QColor(255, 240, 200, 125))
        halo.setColorAt(1, QColor(255, 240, 200, 0))
        p.setBrush(QBrush(halo))
        p.drawEllipse(QPointF(mx, my), 42, 42)
        moon = QPainterPath()
        moon.addEllipse(QPointF(mx, my), 15, 15)
        moon_cut = QPainterPath()
        moon_cut.addEllipse(QPointF(mx + 6.5, my - 3.2), 12.8, 12.8)
        p.setBrush(QColor(255, 246, 218, 246))
        p.drawPath(moon.subtracted(moon_cut))
        # дальние холмы и ближние сугробы: три слоя глубины
        paint_drifts(p, QRectF(0, h * .62, w, h * .38), t * .3, height=40)
        paint_drifts(p, QRectF(0, h - 110, w, 110), t, height=46)
        # домик с тёплым окном и дымом из трубы
        hx, hy = w * 0.08, h - 62
        p.setBrush(QColor(92, 52, 46))
        p.drawRect(QRectF(hx, hy - 30, 46, 34))
        roof = QPainterPath()
        roof.moveTo(hx - 6, hy - 28)
        roof.lineTo(hx + 23, hy - 52)
        roof.lineTo(hx + 52, hy - 28)
        roof.closeSubpath()
        p.setBrush(QColor(236, 242, 252))
        p.drawPath(roof)
        p.setBrush(QColor(92, 52, 46))
        p.drawRect(QRectF(hx + 32, hy - 50, 7, 14))
        for k in range(4):                                           # дым поднимается и тает
            u = ((t * .35) + k * .25) % 1.0
            p.setBrush(QColor(255, 255, 255, int(120 * (1 - u))))
            p.drawEllipse(QPointF(hx + 35 + math.sin(u * 6 + k) * 4, hy - 52 - u * 30), 2 + u * 4, 2 + u * 4)
        win = QRadialGradient(QPointF(hx + 23, hy - 12), 22)
        win.setColorAt(0, QColor(255, 214, 120, 200))
        win.setColorAt(1, QColor(255, 214, 120, 0))
        p.setBrush(QBrush(win))
        p.drawEllipse(QPointF(hx + 23, hy - 12), 22, 22)
        p.setBrush(QColor(255, 206, 110))
        p.drawRect(QRectF(hx + 16, hy - 20, 14, 14))
        base = h - 34
        draw_tree(p, w * 0.36, base, 118, t, 1)
        draw_tree(p, w * 0.58, base + 6, 80, t, 2)
        draw_snowman(p, w * 0.84, base + 4, 26, t)
        draw_gifts(p, w * 0.14, base + 8, t)
        draw_garland(p, w, t)
        for fx, fy, r, v, ph in self._flakes:                       # снег: крупные хлопья ближе, мелкие дальше
            y = ((fy + t * v) % 1.0) * h
            x = (fx * w + math.sin(t * 0.8 + ph) * 10) % w
            p.setBrush(QColor(255, 255, 255, 60))
            p.drawEllipse(QPointF(x, y), r * 1.9, r * 1.9)
            p.setBrush(QColor(255, 255, 255, 220))
            p.drawEllipse(QPointF(x, y), r, r)
        p.end()


# ---------- Дед Мороз на санях с оленями и зимняя ночь (сцена знакомства) ----------
def _grad(y0, y1, c0, c1, x0=0.0, x1=0.0):
    g = QLinearGradient(x0, y0, x1, y1)
    g.setColorAt(0, QColor(*c0))
    g.setColorAt(1, QColor(*c1))
    return QBrush(g)


_HAT = {}


def _draw_hat_shape(p):
    """Детальный бархатный колпак Деда Мороза для сцены знакомства: плавные складки, пушистая опушка и помпон."""
    p.setPen(Qt.PenStyle.NoPen)
    body = QPainterPath()
    body.moveTo(-28, 5)
    body.cubicTo(QPointF(-30, -24), QPointF(-8, -46), QPointF(16, -40))
    body.cubicTo(QPointF(32, -36), QPointF(42, -23), QPointF(46, -5))
    body.cubicTo(QPointF(33, -21), QPointF(23, -10), QPointF(28, 5))
    body.closeSubpath()
    g = QLinearGradient(-28, -42, 34, 8)
    g.setColorAt(0.0, QColor(255, 108, 104))
    g.setColorAt(0.4, QColor(232, 48, 60))
    g.setColorAt(1.0, QColor(148, 16, 36))
    p.setBrush(QBrush(g))
    p.drawPath(body)
    p.save()
    p.setClipPath(body)
    p.setBrush(QColor(102, 8, 28, 95))
    p.drawEllipse(QPointF(20, -10), 12, 18)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 224, 218, 105), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    hl = QPainterPath()
    hl.moveTo(-18, -4)
    hl.cubicTo(QPointF(-16, -24), QPointF(-2, -36), QPointF(18, -32))
    p.drawPath(hl)
    p.restore()
    p.setPen(Qt.PenStyle.NoPen)
    fur = _grad(-8, 16, (255, 255, 255), (206, 222, 244))
    p.setBrush(fur)
    p.drawRoundedRect(QRectF(-35, -6, 70, 17), 8.5, 8.5)
    for i in range(8):
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QPointF(-30 + i * 8.6, -5 + (i % 2) * 1.2), 5.6, 5.2)
        p.setBrush(QColor(220, 232, 248))
        p.drawEllipse(QPointF(-26 + i * 8.6, 11 - (i % 2) * 1.2), 5.4, 4.8)
    pg = QRadialGradient(QPointF(42, -11), 12)
    pg.setColorAt(0.0, QColor(255, 255, 255))
    pg.setColorAt(0.65, QColor(242, 248, 255))
    pg.setColorAt(1.0, QColor(198, 216, 242))
    p.setBrush(QBrush(pg))
    for k in range(10):
        a = k * 2 * math.pi / 10
        p.drawEllipse(QPointF(45 + math.cos(a) * 6.5, -7 + math.sin(a) * 6.5), 4.8 + (k % 2) * 0.6, 4.8 + (k % 2) * 0.6)
    p.drawEllipse(QPointF(45, -7), 8.5, 8.5)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawEllipse(QPointF(42, -10), 3.4, 2.6)


def _hat_pixmap():
    """Колпак, нарисованный один раз в двойном размере (чтобы края были гладкими)."""
    pm = _HAT.get("pm")
    if pm is None:
        S = 220
        pm = QPixmap(S, S)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.translate(S / 2, S / 2)
        q.scale(2, 2)
        _draw_hat_shape(q)
        q.end()
        _HAT["pm"] = pm
    return pm


def draw_hat_icon(p, x, y, s, rot=0.0):
    """Красный колпак с меховой опушкой и помпоном: летит от Деда Мороза к Mico. Берётся готовая картинка, без пересчёта градиентов."""
    pm = _hat_pixmap()
    p.save()
    p.translate(x, y)
    p.rotate(rot)
    p.scale(s / 2.0, s / 2.0)
    p.drawPixmap(QPointF(-pm.width() / 2, -pm.height() / 2), pm)
    p.restore()


def _leg(p, hx, hy, ph, front, col_up, col_lo):
    """Нога оленя из двух звеньев: бедро, колено, голень и копыто. ph — фаза галопа."""
    a1 = 0.62 * math.sin(ph)                                           # бедро
    a2 = (0.55 if front else -0.5) + 0.75 * math.sin(ph - 1.3) * (1 if front else -1)   # голень сгибается в колене
    ln1, ln2 = 17.0, 19.0
    kx, ky = hx + math.sin(a1) * ln1, hy + math.cos(a1) * ln1
    ex, ey = kx + math.sin(a1 + a2) * ln2, ky + math.cos(a1 + a2) * ln2
    ey = min(ey, 3.0)
    p.setPen(QPen(col_up, 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(hx, hy), QPointF(kx, ky))
    p.setPen(QPen(col_lo, 4.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(kx, ky), QPointF(ex, ey))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(38, 28, 24))
    p.drawEllipse(QPointF(ex + 1.5, ey + 0.5), 3.6, 2.6)               # копыто


def _deer(p, x, t, i, lead):
    """Олень в галопе (смотрит вправо): шерсть с объёмом, белая грудка, ветвистые рога, ошейник с бубенцом, дыхание на морозе.
    У передового светится красный нос."""
    ph = t * 9 + i * 0.9
    bob = math.sin(ph * 2) * 2.4
    p.save()
    p.translate(x, bob)
    fur_a, fur_b = QColor(176, 122, 80), QColor(116, 74, 44)
    far_up, far_lo = QColor(92, 58, 36), QColor(106, 68, 42)
    near_up, near_lo = QColor(132, 86, 54), QColor(150, 102, 66)
    for hx, front, k in ((20, True, 0.0), (-22, False, 2.1)):          # дальние ноги: темнее, рисуем под телом
        _leg(p, hx - 4, -40, ph + k + 1.6, front, far_up, far_lo)
    p.setPen(Qt.PenStyle.NoPen)
    # туловище: тёмная спина, светлое брюхо, белая грудка
    p.setBrush(_grad(-66, -30, (186, 132, 88), (118, 76, 46)))
    p.drawEllipse(QPointF(0, -50), 36, 18)
    p.setBrush(QColor(236, 214, 184, 190))
    p.drawEllipse(QPointF(2, -40), 28, 8)
    p.setBrush(QColor(255, 255, 255))
    p.drawEllipse(QPointF(30, -50), 9, 11)
    for hx, front, k in ((26, True, 0.0), (-16, False, 2.1)):          # ближние ноги
        _leg(p, hx, -38, ph + k, front, near_up, near_lo)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(246, 238, 226))
    p.drawEllipse(QPointF(-38, -56 + math.sin(ph * 2) * 1.5), 7, 5.5)    # хвостик
    # шея и голова
    neck = QPainterPath()
    neck.moveTo(22, -60)
    neck.cubicTo(QPointF(32, -72), QPointF(38, -84), QPointF(46, -92))
    neck.lineTo(58, -82)
    neck.cubicTo(QPointF(50, -70), QPointF(44, -56), QPointF(36, -40))
    neck.closeSubpath()
    p.setBrush(_grad(-92, -40, (178, 124, 82), (136, 90, 56)))
    p.drawPath(neck)
    p.setBrush(QColor(255, 255, 255, 200))
    ruff = QPainterPath()
    ruff.moveTo(34, -52)
    ruff.cubicTo(QPointF(44, -62), QPointF(48, -74), QPointF(52, -86))
    ruff.lineTo(58, -82)
    ruff.cubicTo(QPointF(50, -66), QPointF(46, -54), QPointF(40, -42))
    ruff.closeSubpath()
    p.drawPath(ruff)
    p.save()
    p.translate(54, -92)
    p.rotate(-12 + math.sin(ph * 2 - 0.6) * 5)
    p.setBrush(_grad(-10, 10, (190, 136, 92), (140, 94, 58)))
    p.drawEllipse(QPointF(0, 0), 15, 10.5)                              # голова
    p.setBrush(QColor(224, 190, 152))
    p.drawEllipse(QPointF(12, 3), 8.5, 6.4)                             # морда
    p.setBrush(QColor(176, 118, 124))
    p.save()
    p.translate(-8, -9)
    p.rotate(-30)
    p.setBrush(QColor(150, 100, 62))
    p.drawEllipse(QPointF(0, -4), 4.2, 9)                               # ухо
    p.setBrush(QColor(226, 160, 160, 200))
    p.drawEllipse(QPointF(0, -3), 2.3, 6)
    p.restore()
    p.setBrush(QColor(255, 255, 255))
    p.drawEllipse(QPointF(4, -2.5), 3.4, 3.0)                           # глаз
    p.setBrush(QColor(24, 18, 18))
    p.drawEllipse(QPointF(4.8, -2.4), 1.9, 2.0)
    p.setBrush(QColor(255, 255, 255, 230))
    p.drawEllipse(QPointF(5.4, -3.2), 0.7, 0.7)
    if lead:                                                            # светящийся красный нос
        glow = QRadialGradient(QPointF(19, 3.4), 20)
        glow.setColorAt(0, QColor(255, 90, 90, 210))
        glow.setColorAt(1, QColor(255, 90, 90, 0))
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(19, 3.4), 20, 20)
        p.setBrush(QColor(255, 70, 70))
    else:
        p.setBrush(QColor(54, 36, 32))
    p.drawEllipse(QPointF(19.5, 3.4), 3.7, 3.3)
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawEllipse(QPointF(18.6, 2.4), 1.1, 0.9)
    p.setPen(QPen(QColor(110, 70, 46, 150), 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(10, 4, 8, 5), 200 * 16, 130 * 16)                 # рот
    # рога: два, дальний темнее; у каждого ствол и три отростка
    for far, dx, col in ((True, 7.0, QColor(96, 64, 44)), (False, 0.0, QColor(132, 92, 62))):
        pen = QPen(col, 3.4 if not far else 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        beam = QPainterPath()
        beam.moveTo(-2 + dx, -9)
        beam.cubicTo(QPointF(-12 + dx, -22), QPointF(-10 + dx, -36), QPointF(2 + dx, -46))
        p.drawPath(beam)
        for (bx, by, tx, ty) in ((-9, -20, -20, -26), (-8, -29, -17, -40), (-3, -38, -8, -50)):
            p.drawLine(QPointF(bx + dx, by), QPointF(tx + dx, ty))
        p.drawLine(QPointF(0 + dx, -44), QPointF(10 + dx, -50))
    p.restore()
    # ошейник с бубенцом
    p.setPen(QPen(QColor(210, 46, 56), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(34, -70), QPointF(50, -80))
    p.setPen(Qt.PenStyle.NoPen)
    sw = math.sin(ph * 2 + 1) * 2
    p.setBrush(_grad(-6, 6, (255, 226, 120), (214, 150, 40)))
    p.drawEllipse(QPointF(41 + sw * .4, -62 + abs(sw) * .5), 4.8, 4.8)
    p.setBrush(QColor(120, 70, 10, 180))
    p.drawLine(QPointF(0, 0), QPointF(0, 0))
    p.drawEllipse(QPointF(41 + sw * .4, -59.5 + abs(sw) * .5), 1.0, 1.0)
    # упряжь вдоль тела
    p.setPen(QPen(QColor(200, 46, 56, 230), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(30, -64), QPointF(-30, -58))
    # облачко дыхания на морозе
    p.setPen(Qt.PenStyle.NoPen)
    for k in range(3):
        a = ((t * 1.1 + k / 3.0 + i * .21) % 1.0)
        p.setBrush(QColor(255, 255, 255, int(120 * (1 - a))))
        p.drawEllipse(QPointF(76 + a * 26, -88 - a * 14), 2.5 + a * 6, 2.5 + a * 6)
    p.restore()


def draw_sleigh(p, x, y, s, t):
    """Сани Деда Мороза с тремя оленями. (x, y): точка на полозьях; s: масштаб; t: время (галоп, взмах руки, колокольчики).
    Всё едет вправо: олени впереди, сани сзади. Рисуем по слоям: упряжь, олени, сани, мешок с подарками, Дед Мороз."""
    p.save()
    p.translate(x, y)
    p.scale(s, s)
    # снежная пыль из-под полозьев
    p.setPen(Qt.PenStyle.NoPen)
    for k in range(16):
        a = (t * 1.6 + k * 0.137) % 1.0
        p.setBrush(QColor(255, 255, 255, int(150 * (1 - a))))
        p.drawEllipse(QPointF(-70 - a * 70 + math.sin(k) * 6, -2 - a * 16 + math.cos(k * 2) * 3), 3 + a * 6, 3 + a * 5)
    # поводья и постромки к трём оленям
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i in range(3):
        ex = 138 + i * 94
        p.setPen(QPen(QColor(120, 70, 40), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        rope = QPainterPath()
        rope.moveTo(84, -38)
        rope.quadTo((84 + ex) / 2, -30 + math.sin(t * 5 + i) * 3, ex - 26, -56)
        p.drawPath(rope)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_grad(-4, 4, (255, 226, 120), (214, 150, 40)))
        p.drawEllipse(QPointF((84 + ex) / 2, -34 + math.sin(t * 5 + i) * 1.5), 3.6, 3.6)             # бубенчик на постромке
        p.setBrush(Qt.BrushStyle.NoBrush)
    for i in (2, 1, 0):
        _deer(p, 138 + i * 94, t, i, lead=(i == 2))
    # полозья
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(150, 110, 40), 5.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    far = QPainterPath()
    far.moveTo(-70, -6)
    far.lineTo(66, -6)
    p.drawPath(far)
    run = QPainterPath()
    run.moveTo(-84, 2)
    run.lineTo(64, 2)
    run.cubicTo(QPointF(92, 2), QPointF(100, -16), QPointF(92, -34))
    run.cubicTo(QPointF(88, -42), QPointF(80, -40), QPointF(82, -34))                                    # завиток на носу
    p.setPen(QPen(QColor(244, 200, 90), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawPath(run)
    p.setPen(QPen(QColor(255, 244, 190, 160), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-80, 0.2), QPointF(60, 0.2))
    p.setPen(QPen(QColor(236, 188, 80), 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for px in (-52, -2, 46):                                                                              # стойки между полозом и кузовом
        post = QPainterPath()
        post.moveTo(px, 0)
        post.cubicTo(QPointF(px - 6, -6), QPointF(px + 6, -10), QPointF(px, -16))
        p.drawPath(post)
    p.setPen(Qt.PenStyle.NoPen)
    # кузов
    body = QPainterPath()
    body.moveTo(-74, -14)
    body.cubicTo(QPointF(-90, -30), QPointF(-90, -58), QPointF(-72, -68))
    body.cubicTo(QPointF(-42, -58), QPointF(8, -54), QPointF(52, -62))
    body.cubicTo(QPointF(72, -66), QPointF(86, -54), QPointF(80, -38))
    body.cubicTo(QPointF(76, -22), QPointF(52, -12), QPointF(8, -12))
    body.cubicTo(QPointF(-22, -12), QPointF(-52, -12), QPointF(-74, -14))
    p.setBrush(_grad(-70, -10, (238, 66, 76), (156, 20, 40)))
    p.drawPath(body)
    p.setBrush(QColor(255, 255, 255, 38))
    p.drawEllipse(QPointF(-10, -52), 40, 5)                                                              # блик лака
    p.setBrush(QColor(110, 8, 28, 70))
    p.drawEllipse(QPointF(10, -17), 56, 4)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(250, 214, 110), 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))          # золотая отделка по борту
    trim = QPainterPath()
    trim.moveTo(-72, -66)
    trim.cubicTo(QPointF(-42, -56), QPointF(8, -52), QPointF(52, -60))
    trim.cubicTo(QPointF(70, -64), QPointF(84, -52), QPointF(79, -38))
    p.drawPath(trim)
    p.setPen(QPen(QColor(250, 214, 110, 200), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    wave = QPainterPath()
    wave.moveTo(-70, -22)
    wave.cubicTo(QPointF(-40, -30), QPointF(-10, -16), QPointF(20, -24))
    wave.cubicTo(QPointF(40, -28), QPointF(56, -22), QPointF(66, -26))
    p.drawPath(wave)
    p.setPen(QPen(QColor(255, 255, 255, 235), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))    # снежинка на борту
    for k in range(6):
        a = k * math.pi / 3
        p.drawLine(QPointF(34 + math.cos(a) * 2, -36 + math.sin(a) * 2), QPointF(34 + math.cos(a) * 8, -36 + math.sin(a) * 8))
    p.setPen(Qt.PenStyle.NoPen)
    # мешок с подарками позади
    sack = QPainterPath()
    sack.moveTo(-62, -12)
    sack.cubicTo(QPointF(-100, -30), QPointF(-98, -76), QPointF(-72, -92))
    sack.cubicTo(QPointF(-64, -96), QPointF(-54, -90), QPointF(-50, -80))
    sack.cubicTo(QPointF(-40, -56), QPointF(-42, -30), QPointF(-44, -12))
    sack.closeSubpath()
    p.setBrush(_grad(-96, -10, (176, 126, 82), (122, 82, 48)))
    p.drawPath(sack)
    p.setPen(QPen(QColor(100, 64, 38, 160), 1.4))
    for k in range(4):
        p.drawLine(QPointF(-84 + k * 10, -60 + k * 3), QPointF(-80 + k * 9, -26))
    p.setPen(Qt.PenStyle.NoPen)
    for (gx, gy, gw, col, rib, rot) in ((-90, -86, 20, (70, 160, 110), (255, 220, 120), -18), (-68, -102, 18, (96, 150, 230), (255, 255, 255), 12),
                                      (-52, -92, 15, (240, 180, 70), (220, 50, 66), 24)):
        p.save()
        p.translate(gx + gw / 2, gy + gw / 2)
        p.rotate(rot)
        p.setBrush(_grad(-gw / 2, gw / 2, col, (max(0, col[0] - 40), max(0, col[1] - 40), max(0, col[2] - 40))))
        p.drawRoundedRect(QRectF(-gw / 2, -gw / 2, gw, gw), 3, 3)
        p.setBrush(QColor(*rib))
        p.drawRect(QRectF(-1.8, -gw / 2, 3.6, gw))
        p.drawRect(QRectF(-gw / 2, -1.8, gw, 3.6))
        p.drawEllipse(QPointF(-4, -gw / 2 - 1.5), 4, 2.8)
        p.drawEllipse(QPointF(4, -gw / 2 - 1.5), 4, 2.8)
        p.restore()
    p.setBrush(QColor(210, 60, 66))                                                                      # верёвка на горловине мешка
    p.drawEllipse(QPointF(-62, -82), 6, 3.2)
    # Дед Мороз, сидит боком, едет вправо
    sway = math.sin(t * 5) * 1.2
    p.save()
    p.translate(0, sway)
    # сапоги
    p.setBrush(QColor(34, 26, 28))
    p.drawRoundedRect(QRectF(-4, -34, 34, 12), 5, 5)
    p.setBrush(QColor(255, 255, 255))
    p.drawRoundedRect(QRectF(-8, -41, 14, 9), 4, 4)
    # шуба: тело с животом, мех по подолу, пояс с золотой пряжкой
    coat = QPainterPath()
    coat.moveTo(-56, -50)
    coat.cubicTo(QPointF(-60, -92), QPointF(-34, -118), QPointF(-12, -112))
    coat.cubicTo(QPointF(10, -108), QPointF(22, -84), QPointF(16, -62))
    coat.cubicTo(QPointF(12, -50), QPointF(-4, -44), QPointF(-26, -44))
    coat.closeSubpath()
    p.setBrush(_grad(-116, -44, (240, 66, 72), (160, 24, 42)))
    p.drawPath(coat)
    p.setBrush(QColor(255, 255, 255))
    p.drawRoundedRect(QRectF(-54, -52, 74, 10), 5, 5)
    p.setBrush(QColor(28, 24, 28))
    belt = QPainterPath()
    belt.moveTo(-52, -80)
    belt.lineTo(16, -76)
    belt.lineTo(15, -69)
    belt.lineTo(-52, -73)
    belt.closeSubpath()
    p.drawPath(belt)
    p.setBrush(_grad(-82, -68, (255, 232, 130), (214, 150, 40)))
    p.drawRoundedRect(QRectF(-24, -82, 14, 14), 3, 3)
    p.setBrush(QColor(28, 24, 28))
    p.drawRoundedRect(QRectF(-20.5, -78.5, 7, 7), 1.5, 1.5)
    # левая рука с поводьями, правая машет
    wv = math.sin(t * 6)
    p.setPen(QPen(QColor(226, 54, 62), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-36, -98), QPointF(-4, -78))
    p.drawLine(QPointF(-4, -78), QPointF(30, -80))
    p.setPen(QPen(QColor(120, 70, 40), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(30, -80), QPointF(84, -40))
    p.setPen(QPen(QColor(226, 54, 62), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    sh = QPointF(-14, -106)
    el = QPointF(14, -118 + wv * 4)
    hd = QPointF(34 + wv * 6, -142 + wv * 3)
    p.drawLine(sh, el)
    p.drawLine(el, hd)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255))
    p.drawEllipse(hd, 7.4, 7.4)                                                                          # меховая варежка
    p.drawEllipse(QPointF(30, -80), 6.6, 6.6)
    p.setBrush(QColor(240, 240, 250))
    p.drawEllipse(QPointF(hd.x() + 4, hd.y() - 6), 3, 3.6)                                              # большой палец
    # голова: лицо с румянцем и носом, брови, усы и большая борода
    hx, hy = -34, -130
    p.setBrush(_grad(hy - 16, hy + 16, (255, 224, 196), (240, 184, 152)))
    p.drawEllipse(QPointF(hx, hy), 17, 17)
    p.setBrush(QColor(255, 120, 130, 120))
    p.drawEllipse(QPointF(hx + 8, hy + 5), 5.4, 3.8)
    p.drawEllipse(QPointF(hx - 9, hy + 5), 5.0, 3.6)
    p.setBrush(QColor(236, 120, 120))
    p.drawEllipse(QPointF(hx + 3, hy + 3), 4.2, 3.8)                                                    # нос
    p.setBrush(QColor(255, 255, 255, 190))
    p.drawEllipse(QPointF(hx + 2, hy + 2), 1.2, 1.0)
    p.setBrush(QColor(255, 255, 255))
    beard = QPainterPath()
    beard.moveTo(hx - 17, hy - 2)
    beard.cubicTo(QPointF(hx - 24, hy + 22), QPointF(hx - 16, hy + 46), QPointF(hx + 2, hy + 50))
    beard.cubicTo(QPointF(hx + 20, hy + 46), QPointF(hx + 26, hy + 22), QPointF(hx + 17, hy - 2))
    beard.cubicTo(QPointF(hx + 10, hy + 6), QPointF(hx - 10, hy + 6), QPointF(hx - 17, hy - 2))
    p.setBrush(_grad(hy, hy + 50, (255, 255, 255), (214, 224, 240)))
    p.drawPath(beard)
    p.setBrush(QColor(255, 255, 255))
    for (cx_, cy_, r_) in ((-12, 22, 8), (0, 30, 9), (12, 22, 8), (-6, 12, 7), (8, 13, 7)):            # завитки бороды
        p.drawEllipse(QPointF(hx + cx_, hy + cy_), r_, r_)
    p.setBrush(QColor(255, 255, 255))
    mus = QPainterPath()
    mus.moveTo(hx + 3, hy + 6)
    mus.cubicTo(QPointF(hx + 14, hy + 1), QPointF(hx + 22, hy + 6), QPointF(hx + 18, hy + 11))
    mus.cubicTo(QPointF(hx + 12, hy + 9), QPointF(hx + 8, hy + 10), QPointF(hx + 3, hy + 8))
    mus.closeSubpath()
    p.drawPath(mus)
    mus2 = QPainterPath()
    mus2.moveTo(hx + 1, hy + 6)
    mus2.cubicTo(QPointF(hx - 10, hy + 1), QPointF(hx - 18, hy + 6), QPointF(hx - 14, hy + 11))
    mus2.cubicTo(QPointF(hx - 8, hy + 9), QPointF(hx - 4, hy + 10), QPointF(hx + 1, hy + 8))
    mus2.closeSubpath()
    p.drawPath(mus2)
    p.setBrush(QColor(176, 80, 90))
    p.drawEllipse(QPointF(hx + 1, hy + 13), 3.2, 1.8)                                                   # улыбка
    p.setBrush(QColor(255, 255, 255))                                                                   # брови
    p.drawEllipse(QPointF(hx + 9, hy - 8), 5.2, 2.4)
    p.drawEllipse(QPointF(hx - 8, hy - 8), 5.2, 2.4)
    p.setBrush(QColor(36, 28, 30))
    p.drawEllipse(QPointF(hx + 9, hy - 3.5), 2.0, 2.4)
    p.drawEllipse(QPointF(hx - 7, hy - 3.5), 2.0, 2.4)
    p.setBrush(QColor(255, 255, 255, 220))
    p.drawEllipse(QPointF(hx + 9.6, hy - 4.4), 0.7, 0.7)
    p.drawEllipse(QPointF(hx - 6.4, hy - 4.4), 0.7, 0.7)
    # колпак: наклонён назад по ходу движения, помпон болтается
    swing = math.sin(t * 8) * 4
    hat = QPainterPath()
    hat.moveTo(hx - 19, hy - 10)
    hat.cubicTo(QPointF(hx - 22, hy - 32), QPointF(hx - 4, hy - 46), QPointF(hx + 14, hy - 36))
    hat.cubicTo(QPointF(hx + 20, hy - 31), QPointF(hx + 20, hy - 18), QPointF(hx + 18, hy - 10))
    hat.closeSubpath()
    p.setBrush(_grad(hy - 44, hy - 8, (250, 90, 86), (176, 26, 44)))
    p.drawPath(hat)
    tail = QPainterPath()
    tail.moveTo(hx - 12, hy - 34)
    tail.cubicTo(QPointF(hx - 28, hy - 42), QPointF(hx - 42, hy - 36 + swing), QPointF(hx - 50, hy - 24 + swing))
    tail.lineTo(hx - 40, hy - 18 + swing)
    tail.cubicTo(QPointF(hx - 34, hy - 28), QPointF(hx - 24, hy - 30), QPointF(hx - 6, hy - 24))
    tail.closeSubpath()
    p.setBrush(QColor(214, 40, 54))
    p.drawPath(tail)
    p.setBrush(QColor(255, 255, 255))
    p.drawRoundedRect(QRectF(hx - 21, hy - 14, 43, 9), 4.5, 4.5)
    for k in range(6):
        p.drawEllipse(QPointF(hx - 17 + k * 7.6, hy - 13.5), 4.4, 4.4)
        p.drawEllipse(QPointF(hx - 13 + k * 7.6, hy - 4.5), 4.4, 4.4)
    pg = QRadialGradient(QPointF(hx - 52, hy - 24 + swing), 8)
    pg.setColorAt(0, QColor(255, 255, 255))
    pg.setColorAt(1, QColor(212, 226, 246))
    p.setBrush(QBrush(pg))
    p.drawEllipse(QPointF(hx - 52, hy - 22 + swing), 7, 7)
    p.restore()
    p.restore()


_NIGHT = {}
TWINKLE_STARS = 24                                       # сколько звёзд мерцают в кадре; остальные неподвижны


def _hill_fn(W, H, base, amp, seed):
    """Линия холма: та же функция, что и раньше (тот же seed, те же фазы)."""
    r = random.Random(seed)
    ph = [r.random() * 6.28 for _ in range(3)]

    def f(x):
        return (base + math.sin(x * 0.0042 + ph[0]) * amp + math.sin(x * 0.011 + ph[1]) * amp * 0.4
                + math.sin(x * 0.0021 + ph[2]) * amp * 0.6)
    return f


def _hill_paint(p, W, H, base, amp, c0, c1, seed):
    f = _hill_fn(W, H, base, amp, seed)
    path = QPainterPath()
    path.moveTo(0, H)
    for x in range(0, int(W) + 40, 40):
        path.lineTo(x, f(x))
    path.lineTo(W, H)
    path.closeSubpath()
    p.setBrush(_grad(base - amp, H, c0, c1))
    p.drawPath(path)
    return f


def _star_field(W, H):
    """Звёзды: одни и те же при каждом кадре (сид фиксирован). Возвращает (x, y, размер, номер)."""
    rnd = random.Random(3)
    stars = []
    for i in range(110):
        sx, sy = rnd.random() * W, rnd.random() * H * 0.55
        stars.append((sx, sy, rnd.random(), i))
    return stars


def _sky_pixmap(W, H):
    """Небо, звёзды и луна с ореолом. Всё неподвижное — рисуется один раз и дальше только показывается."""
    pm = QPixmap(W, H)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    sky = QLinearGradient(0, 0, 0, H)
    sky.setColorAt(0.0, QColor(8, 12, 40))
    sky.setColorAt(0.45, QColor(26, 40, 96))
    sky.setColorAt(0.78, QColor(88, 76, 140))
    sky.setColorAt(1.0, QColor(214, 150, 170))
    q.fillRect(QRectF(0, 0, W, H), QBrush(sky))
    q.setPen(Qt.PenStyle.NoPen)
    for sx, sy, rr_, i in _star_field(W, H):
        if i < TWINKLE_STARS:                                   # мерцающие рисуются в кадре, здесь только их след
            continue
        q.setBrush(QColor(255, 255, 255, 150))
        r_ = 0.7 + 1.5 * rr_ * 0.8
        q.drawEllipse(QPointF(sx, sy), r_, r_)
    # луна с ореолом и кратерами
    mx, my, mr = W * 0.84, H * 0.16, min(W, H) * 0.055
    halo = QRadialGradient(QPointF(mx, my), mr * 4.2)
    halo.setColorAt(0, QColor(255, 244, 210, 120))
    halo.setColorAt(1, QColor(255, 244, 210, 0))
    q.setBrush(QBrush(halo))
    q.drawEllipse(QPointF(mx, my), mr * 4.2, mr * 4.2)
    q.setBrush(_grad(my - mr, my + mr, (255, 248, 226), (236, 222, 184)))
    q.drawEllipse(QPointF(mx, my), mr, mr)
    q.setBrush(QColor(214, 200, 164, 120))
    for (dx, dy, rr) in ((-0.3, -0.2, 0.2), (0.25, 0.1, 0.14), (-0.05, 0.35, 0.12)):
        q.drawEllipse(QPointF(mx + dx * mr, my + dy * mr), rr * mr, rr * mr)
    q.end()
    return pm


def _silhouette_pixmap(W, H):
    """Всё, что не меняется со временем: холмы, ёлки, домики без огней, сугробы. Рисуется один раз."""
    pm = QPixmap(W, H)
    pm.fill(Qt.GlobalColor.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing)
    q.setPen(Qt.PenStyle.NoPen)
    far = _hill_paint(q, W, H, H * 0.58, H * 0.05, (44, 56, 112), (28, 36, 84), 1)
    r = random.Random(9)                                              # ёлки на дальнем холме
    for i in range(26):
        x = r.random() * W
        h_ = H * (0.045 + 0.04 * r.random())
        y = far(x) + 4
        q.setBrush(QColor(22, 38, 70))
        for lv in range(3):
            w_ = h_ * (0.5 - lv * 0.1)
            yy = y - lv * h_ * 0.32
            tri = QPainterPath()
            tri.moveTo(x, yy - h_ * 0.5)
            tri.lineTo(x + w_, yy)
            tri.lineTo(x - w_, yy)
            tri.closeSubpath()
            q.drawPath(tri)
    mid = _hill_paint(q, W, H, H * 0.66, H * 0.04, (60, 74, 130), (38, 50, 100), 2)
    for hx_ in (0.12, 0.31, 0.68, 0.9):                               # домики: тела, крыши, снег (огни — отдельно, в кадре)
        x = W * hx_
        y = mid(x) + 6
        bw, bh = H * 0.07, H * 0.045
        q.setBrush(QColor(36, 28, 52))
        q.drawRect(QRectF(x - bw / 2, y - bh, bw, bh))
        roof = QPainterPath()
        roof.moveTo(x - bw * 0.62, y - bh)
        roof.lineTo(x, y - bh - bh * 0.7)
        roof.lineTo(x + bw * 0.62, y - bh)
        roof.closeSubpath()
        q.setBrush(QColor(72, 52, 74))
        q.drawPath(roof)
        q.setBrush(QColor(238, 244, 255))
        snow = QPainterPath()
        snow.moveTo(x - bw * 0.62, y - bh)
        snow.lineTo(x, y - bh - bh * 0.7)
        snow.lineTo(x + bw * 0.62, y - bh)
        snow.quadTo(x + bw * 0.3, y - bh - bh * 0.18, x, y - bh - bh * 0.12)
        snow.quadTo(x - bw * 0.3, y - bh - bh * 0.18, x - bw * 0.62, y - bh)
        q.drawPath(snow)
        q.setBrush(QColor(60, 44, 62))
        q.drawRect(QRectF(x + bw * 0.28, y - bh - bh * 0.55, bw * 0.12, bh * 0.4))
    _hill_paint(q, W, H, H * 0.80, H * 0.018, (232, 240, 255), (190, 206, 236), 3)   # передний снег
    gl = QLinearGradient(0, H * 0.78, 0, H * 0.84)
    gl.setColorAt(0, QColor(255, 255, 255, 80))
    gl.setColorAt(1, QColor(255, 255, 255, 0))
    q.fillRect(QRectF(0, H * 0.78, W, H * 0.06), QBrush(gl))
    q.end()
    return pm


def draw_winter_night(p, W, H, t, a=1.0):
    """Зимняя ночь на весь экран: небо с северным сиянием, звёзды, луна, холмы с ёлками, домики с тёплыми окнами и дымом, сугробы.
    Неизменные слои берутся из кэша (раньше перерисовывались каждый кадр — из-за этого лагало)."""
    W, H = int(W), int(H)
    if _NIGHT.get("key") != (W, H):
        _NIGHT.clear()
        _NIGHT["key"] = (W, H)
        _NIGHT["sky"] = _sky_pixmap(W, H)
        _NIGHT["sil"] = _silhouette_pixmap(W, H)
        _NIGHT["twinkle"] = [s for s in _star_field(W, H) if s[3] < TWINKLE_STARS]
    p.save()
    p.setOpacity(max(0.0, min(1.0, a)))
    p.drawPixmap(0, 0, _NIGHT["sky"])
    p.setPen(Qt.PenStyle.NoPen)
    # северное сияние: три мягкие ленты
    for k, col in enumerate(((80, 255, 190), (110, 190, 255), (190, 130, 255))):
        path = QPainterPath()
        base = H * (0.20 + 0.07 * k)
        path.moveTo(0, base)
        n = 28
        for i in range(n + 1):
            x = W * i / n
            y = base + math.sin(i * 0.5 + t * 0.4 + k * 1.7) * H * 0.045 + math.sin(i * 0.23 + t * 0.25) * H * 0.03
            path.lineTo(x, y)
        for i in range(n, -1, -1):
            x = W * i / n
            y = base + H * 0.17 + math.sin(i * 0.45 - t * 0.35 + k) * H * 0.04
            path.lineTo(x, y)
        path.closeSubpath()
        g = QLinearGradient(0, base - H * 0.05, 0, base + H * 0.2)
        g.setColorAt(0, QColor(col[0], col[1], col[2], 0))
        g.setColorAt(0.35, QColor(col[0], col[1], col[2], 58))
        g.setColorAt(1, QColor(col[0], col[1], col[2], 0))
        p.setBrush(QBrush(g))
        p.drawPath(path)
    # мерцающие звёзды: немногие, остальные уже в картинке неба (так кадр дешевле)
    for sx, sy, rr_, i in _NIGHT["twinkle"]:
        tw = 0.5 + 0.5 * math.sin(t * 1.8 + i * 1.3)
        p.setBrush(QColor(255, 255, 255, int(70 + 160 * tw)))
        r_ = 0.7 + 1.5 * rr_ * (0.6 + 0.4 * tw)
        p.drawEllipse(QPointF(sx, sy), r_, r_)
    # холмы, ёлки, домики, сугробы — из кэша
    p.drawPixmap(0, 0, _NIGHT["sil"])
    # живое: окна домиков, их свет и дым из труб
    mid = _hill_fn(W, H, H * 0.66, H * 0.04, 2)
    for hx_ in (0.12, 0.31, 0.68, 0.9):
        x = W * hx_
        y = mid(x) + 6
        bw, bh = H * 0.07, H * 0.045
        lit = 0.85 + 0.15 * math.sin(t * 2 + hx_ * 20)
        glow = QRadialGradient(QPointF(x, y - bh * 0.5), bw * 0.9)
        glow.setColorAt(0, QColor(255, 206, 110, int(110 * lit)))
        glow.setColorAt(1, QColor(255, 206, 110, 0))
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(x, y - bh * 0.5), bw * 0.9, bw * 0.9)
        p.setBrush(QColor(255, 214, 120, int(240 * lit)))
        p.drawRect(QRectF(x - bw * 0.3, y - bh * 0.78, bw * 0.24, bh * 0.4))
        p.drawRect(QRectF(x + bw * 0.06, y - bh * 0.78, bw * 0.24, bh * 0.4))
        for k in range(4):                                                                  # дым из трубы
            a2 = ((t * 0.35 + k / 4.0 + hx_) % 1.0)
            p.setBrush(QColor(220, 228, 245, int(90 * (1 - a2))))
            p.drawEllipse(QPointF(x + bw * 0.34 + a2 * 18 + math.sin(a2 * 6) * 3, y - bh - bh * 0.6 - a2 * bh * 1.6), 3 + a2 * 7, 3 + a2 * 7)
    p.restore()
