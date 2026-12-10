"""Живой Mico внутри окна (приветствие и другие диалоги): тот же блоб, что на рабочем столе —
дышит, моргает, меняет настроение. Кадры настоящего Blob рисуются в картинку, отдельного окна нет."""
import random
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QLabel


class LiveMico(QLabel):
    FRAME_MS = 33
    NUDGE_MOODS = ("happy", "curious", "love", "shy")       # только спокойные настроения: без резких скачков
    clicked = pyqtSignal()                              # нажали на Mico

    def __init__(self, size=150, color="#FFCFA3", mood="happy", parent=None, alive=False):
        super().__init__(parent)
        self._alive = alive                             # alive: сам время от времени оживает (моргает, подпрыгивает, меняет настроение)
        self._nudger = QTimer(self)
        self._nudger.timeout.connect(self._nudge)
        from ui.blob import Blob, BASE_PX
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._blob = Blob({"color": color, "scale": size / BASE_PX, "opacity": 1.0, "sleep_after_min": 0,
                           "assist_style": "classic", "placement": "manual", "sleep_corner": "br",
                           "anim_sleep_fps": 20})
        self._blob._offscreen = True                         # рендерится в QPixmap без отдельного окна
        self._blob.can_sleep = lambda: False                 # в окне Mico не засыпает
        self._blob.timer.stop()                              # кадры двигаем сами
        self._blob.set_mood(mood, 999)
        self._buf = None                                     # кэшированный HiDPI-буфер: без лишних аллокаций на каждый кадр
        self._buf_key = None
        self._timer = QTimer(self)
        self._timer.setInterval(self.FRAME_MS)
        self._timer.timeout.connect(self._frame)
        self._frame(force=True)

    def _nudge(self):
        """Случайная живая реакция: настроение и прыжок. Во время «думаю» не трогаем."""
        if self._blob.mood == "thinking":
            return
        self._blob.set_mood(random.choice(self.NUDGE_MOODS), 4)
        if random.random() < 0.35:                       # подпрыгивает редко и мягко
            self._blob.jump(random.randint(50, 90))
        self._nudger.setInterval(random.randint(4500, 8000))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)

    def set_color(self, hex_color):
        self._blob.cfg["color"] = hex_color
        try:
            self._blob.pick_color(hex_color)                 # та же смена цвета с поворотом, что на рабочем столе
        except Exception:
            pass
        self._blob.set_mood("happy", 3)
        self._blob.jump(200)

    def set_mood(self, mood, secs=4):
        self._blob.set_mood(mood, secs)

    def _frame(self, force=False):
        if not force:
            if not self.isVisible():
                self._timer.stop()
                return
            try:
                from ui import motion
                if motion.busy():
                    return
            except Exception:
                pass
        self._blob.tick()
        dpr = max(1.0, float(self.devicePixelRatioF()))
        bw, bh = max(1, self._blob.width()), max(1, self._blob.height())
        key = (bw, bh, dpr)
        if self._buf is None or self._buf_key != key:
            self._buf = QPixmap(int(bw * dpr), int(bh * dpr))
            self._buf.setDevicePixelRatio(dpr)
            self._buf_key = key
        self._buf.fill(Qt.GlobalColor.transparent)
        self._blob.render(self._buf)
        self.setPixmap(self._buf)

    def hideEvent(self, e):
        self._timer.stop()
        self._nudger.stop()
        super().hideEvent(e)

    def showEvent(self, e):
        self._timer.start()
        if self._alive:
            self._nudger.start(random.randint(2500, 4500))
        super().showEvent(e)
