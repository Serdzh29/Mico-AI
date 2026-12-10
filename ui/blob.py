"""Mico AI: мягкий blob с эмоциями, анимациями ожидания (моргает, крутится, становится сердечком),
анимацией «думает» и взглядом вниз, пока пользователь печатает."""
from ui.energy import FRAME_MS
import math, random, time
from assist import intel
from win import power as sleepmode
from ui import theme   # шрифты Mico AI: Segoe UI Variable и Nunito Bold для значков
from PyQt6.QtCore import Qt, QTimer, QPointF, QPoint, QRectF, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QRadialGradient, QLinearGradient, QPainterPath, QPen, QCursor, QGuiApplication, QFont
from PyQt6.QtWidgets import QWidget


from core.emotions import VALID as MOODS                # одна правда: все эмоции, которые можно выбрать
from ui.shapes import HEART as HEART_PTS, thinking_dot_lift  # общая анимация ожидания
HEAD_TILT_MAX = 7.0                    # больше этого угла голова не наклоняется (градусы): иначе выглядит неестественно
TILT = {"curious": 7, "sad": -4, "worried": -3, "thinking": 4, "proud": -6, "playful": 5, "confused": 6}
N = 96
_UNIT = tuple(
    (a, math.cos(a), math.sin(a),
     math.sin(2 * a), math.cos(2 * a),
     math.sin(3 * a), math.cos(3 * a),
     math.sin(4 * a), math.cos(4 * a),
     math.sin(5 * a), math.cos(5 * a))
    for i in range(N) for a in (2 * math.pi * i / N,)
)


def pebble(a, wob, t, morph=1.0):
    """Асимметричная форма-«камушек» как на референсе. Гармоники медленно «плывут» (morph),
    поэтому силуэт всё время перетекает: то яйцо, то округлый треугольник — как в видео."""
    k = morph
    r = (1.0 + (0.085 + 0.025 * k * math.sin(t * 0.35)) * math.sin(2 * a + 0.9 + 0.55 * k * math.sin(t * 0.23))
         + (0.055 + 0.02 * k * math.sin(t * 0.41 + 1.0)) * math.sin(3 * a + 2.1 + 0.6 * k * math.sin(t * 0.31 + 2.0))
         + 0.025 * math.sin(5 * a + 0.3 * k * math.sin(t * 0.5)))
    return r + wob * (0.012 * math.sin(3 * a + t * 2) + 0.01 * math.sin(4 * a - t * 1.6))


# положения рта при речи: (полуширина, высота) в долях R. Закрытых больше: между слогами рот смыкается
VISEMES = [(0.12, 0.0), (0.12, 0.0), (0.08, 0.075), (0.12, 0.115), (0.17, 0.07), (0.07, 0.045),
           (0.15, 0.135), (0.11, 0.03), (0.19, 0.10), (0.09, 0.09)]


def ease_out_back(x):
    """Плавный «выскок» с лёгким перелётом — так Mico появляется."""
    x = max(0.0, min(1.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def smooth(x):
    """Плавный переход 0→1 без рывков на краях (для переливания цвета)."""
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(c1, c2, k):
    return QColor(int(c1.red() * (1 - k) + c2.red() * k), int(c1.green() * (1 - k) + c2.green() * k),
                  int(c1.blue() * (1 - k) + c2.blue() * k))


EAT_PIECES = [(math.radians(a), st) for a, st in ((-150, 0.12), (-30, 0.22), (-100, 0.32),
                                                 (-60, 0.42), (200, 0.52), (-120, 0.62))]   # кусочки: угол и время вылета


def eat_open(u):
    """Рот при поедании, 0..1: открывается в начале, жуёт четыре раза и закрывается в конце."""
    ramp_in = min(1.0, u / 0.15)
    ramp_out = min(1.0, max(0.0, (1.0 - u) / 0.12))
    chew = 0.5 + 0.5 * math.sin(2 * math.pi * 4.0 * u - math.pi / 2)
    return ramp_in * ramp_out * (0.35 + 0.65 * chew)


MODAL = [0]                          # сколько окон Mico (приветствие, условия, настройки) сейчас открыто
BASE_PX = 300                        # базовый размер Mico AI в пикселях при масштабе 100%; чат — 360×430


class Blob(QWidget):
    clicked = pyqtSignal()
    settings_requested = pyqtSignal()        # двойной щелчок левой кнопкой — настройки
    menu_requested = pyqtSignal(QPoint)
    moved = pyqtSignal()
    slept = pyqtSignal()                  # Mico AI заснул: чат нужно спрятать
    woke = pyqtSignal()                   # Mico AI проснулся от клика: чат нужно вернуть
    awake = pyqtSignal()                  # Mico AI проснулся по любой причине (клик, чат, Mico AI): островок сна убирается
    tapped = pyqtSignal()                 # каждое нажатие левой кнопкой (в т.ч. быстрые)
    color_set = pyqtSignal(str)           # цвет из палитры уже применён (посреди поворота): main сохраняет и перекрашивает чат
    # состояние «живой» анимации: значения по умолчанию, чтобы всё работало и без полной инициализации
    mw, mh, mtilt = 0.10, 0.0, 0.0                    # рот: полуширина, высота, наклон
    viseme, viseme_until, next_talk_anim = (0.10, 0.0), 0.0, 0.0
    brow_l = brow_r = brow_tl = brow_tr = 0.0         # брови: подъём и наклон (в долях R)
    brow_gl = brow_gr = brow_gtl = brow_gtr = 0.0
    brow_until = 0.0
    face_dx = face_dy = face_gx = face_gy = 0.0       # лицо «ездит» по телу
    face_until = 0.0
    emph = emph_goal = emph_until = 0.0               # акценты речи: брови вверх, глаза крупнее
    next_emph = 0.0
    talk_amt = 0.0                                    # 0..1: насколько Mico сейчас разговорчив
    eye_k = 1.0
    _tilt_dir = 1
    _hat_k = 0.0                          # 0..1: плавное появление зимнего колпака (считается в tick)
    _pending_color = None                 # цвет из палитры, который Mico примерит на середине поворота
    _col_from = None                      # цвет, с которого плавно переливаемся во второй половине поворота
    WAKE_SETTLE_MS = 650                  # после пробуждения прыжок длится около полсекунды: чат открываем после него
    dancing = False                       # слышит музыку (soundwatch): Mico танцует
    dance_k = 0.0                         # 0..1: насколько танец уже включился (плавно, без рывков)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.t0 = time.time()
        self._fonts = {}                                   # шрифты кешируем, а не создаём каждый кадр
        self.mood, self.mood_until = "idle", 0
        self.anim = None                      # (имя, старт, длительность)
        self.next_idle = time.time() + 6
        self.typing_until, self.talking = 0, False
        self.vx = self.vy = self.dvx = self.dvy = 0.0
        self.drag, self.moved_px, self.last_move = None, 0, (None, 0)
        self.squash = self.squash_v = 0.0
        self.jh = self.jv = 0.0               # прыжок
        self.heart = self.tilt = 0.0
        self.lean = 0.0                       # наклон при движении к углу
        self.look_at = None                   # глобальная точка, на которую смотрит Mico AI (строка ввода)
        self._fx, self._fy, self._last_glide = 0.0, 0.0, time.time()   # плавные (дробные) координаты
        self.blink_at, self.blink_until, self.blink_start = time.time() + 3, 0, 0
        self.lid = 1.0                        # открытость глаз: 1 — открыты, меньше — прикрыты (плавно, без рывков)
        self.locked = False                   # на время перехода Mico AI движением управляет Intel, а не _glide
        self.pinned = False                   # живой Mico AI пришвартован в шапке чата: _glide его не тянет в угол
        self.last_cursor, self.last_input = QCursor.pos(), time.time()
        self.asleep = False                   # спит ли Mico AI
        self.size_k = 1.0                     # доля размера: 1 — обычный, sleepmode.SLEEP_SCALE — во сне
        self.morphing = False                 # плавный переезд: размер меняется вокруг центра
        self.dock_k = None                    # пришвартованный режим: доля размера (None — обычный)
        self.rest_pos = None                  # где Mico AI стоял до сна — туда вернётся
        self.last_attention = time.time()     # когда к нему обращались в последний раз
        self.can_sleep = lambda: True         # main подставит: нет ли открытого разговора
        self.keep_awake = False               # Mico не засыпает и не выглядит сонным
        self._fade = None                     # текущее проявление/растворение
        self.apply_config()
        self.start_anim("appear")             # при запуске Mico «выскакивает» из ничего
        self.timer = QTimer(self)
        # точный таймер: на Windows обычный даёт кадры неровно (рывки), точный — ровный ритм анимации
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.setInterval(FRAME_MS)      # ~120 кадров в секунду: как и раньше, плавно
        self.timer.start()
        self._click_timer = QTimer(self)      # одинарный щелчок ждёт паузы: вдруг это двойной
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self.clicked.emit)

    # ---------- API ----------
    def apply_config(self):
        s = self._size_px()
        self.setFixedSize(s, s)
        self._apply_opacity()
        self.update()

    def _apply_opacity(self):
        self.setWindowOpacity(1.0)                # прозрачности нет

    def _size_px(self):
        return max(1, int(BASE_PX * self.cfg["scale"] * self.size_k))

    def covered(self):
        """Открыто окно Mico — не поднимаемся над ним."""
        return bool(getattr(self, "settings_open", False) or MODAL[0] > 0)

    def touch(self):
        """К Mico AI обратились: отсчёт до сна начинается заново."""
        self.last_attention = time.time()

    def _sleep_limit(self):
        return sleepmode.limit_seconds(self.cfg.get("sleep_after_min", sleepmode.DEFAULT_MINUTES))

    def sleep_now(self):
        """Засыпает: запоминает место, мрачнеет лицом, сообщает чату, что пора спрятаться."""
        if self.asleep or self.keep_awake or self.pinned:   # в шапке открытого чата Mico не засыпает и не уезжает
            return
        self.rest_pos = QPoint(self.pos())
        self.asleep = True
        self.timer.setInterval(self._sleep_interval())   # во сне — частота из настроек
        self.mood, self.mood_until = "sleepy", 0
        self.slept.emit()

    def placement(self):
        """Где Mico AI стоит по настройкам: в режиме Windows Intelligence — внизу по центру."""
        return intel.placement_for(self.cfg.get("assist_style"), self.cfg.get("placement"))

    def _sleep_interval(self):
        """Миллисекунды между кадрами во сне: из настройки «Частота анимации во сне»."""
        fps = max(1, int(self.cfg.get("anim_sleep_fps", 20)))
        return max(8, round(1000 / fps))

    def wake(self, silent=False, moved=False):
        """Просыпается: возвращается на прежнее место (если его не перетащили), радуется и открывает чат."""
        if not self.asleep:
            return
        self.asleep = False
        self.locked = False
        self.timer.setInterval(FRAME_MS)
        self.touch()
        if (not moved and not self.pinned and self.rest_pos is not None
                and sleepmode.home_corner(False, self.placement(), None) is None):   # в шапке чата не уезжаем
            self.move(self.rest_pos)            # на прежнее место; если выбран угол — плавно доведёт до него _glide
        self.rest_pos = None
        self.set_mood("happy", 5)
        self.jump(260)
        self.squash_v += 0.8
        self.awake.emit()
        if not silent:
            self.woke.emit()

    def set_mood(self, mood, secs=None):
        self.mood = mood if mood in MOODS else "idle"
        if self.mood == "proud":                           # гордится: чуть выпрямляется и подпрыгивает
            self.jump(140)
        self.mood_until = time.time() + secs if secs else 0
        self.last_input = time.time()

    def jump(self, power=280):
        self.jv = power

    def set_dancing(self, on):
        """Музыка играет (или перестала): Mico танцует, плавно включаясь и выключаясь."""
        self.dancing = bool(on)

    def eat_files(self):
        """Корзину очистили: Mico «съедает» файлы — открывает рот и проглатывает кусочки."""
        if self.asleep:
            self.wake(silent=True)
        self.start_anim("eat")
        self.set_mood("happy", 2.5)

    def pick_color(self, hex_color):
        """Цвет из палитры в чате: Mico крутится, на середине поворота меняет цвет,
        а вторая половина поворота плавно переливает его, как в видео. Тот же цвет — ничего не делает."""
        if not hex_color or hex_color.upper() == str(self.cfg.get("color", "")).upper():
            return
        if self.asleep:
            self.wake(silent=True)
        self._pending_color = hex_color.upper()
        self.start_anim("spin")

    def _commit_color(self):
        """Применяет цвет из палитры: запоминает старый для переливания и сообщает main, что цвет сменился."""
        self._col_from = QColor(self.cfg.get("color") or "#FFCFA3")
        self.cfg["color"] = self._pending_color
        self._pending_color = None
        self.color_set.emit(self.cfg["color"])

    def set_look(self, global_point):
        """Куда смотреть (глобальные координаты), например на строку ввода."""
        self.look_at = global_point

    def _glide(self, now):
        """Плавно едет в свой угол (во сне — угол для сна, иначе — выбранное положение). Возвращает наклон (lean)."""
        dt = min(0.05, max(0.001, now - self._last_glide))
        self._last_glide = now
        if self.drag is not None or self.locked or self.pinned or abs(self.x() - self._fx) > 3 or abs(self.y() - self._fy) > 3:
            self._fx, self._fy = float(self.x()), float(self.y())      # перетащили или сдвинули сами
        if self.locked or self.pinned:       # переход Mico AI ведёт Intel или он в шапке чата: здесь не двигаем
            return 0.0
        corner = sleepmode.home_corner(self.asleep, self.placement(), self.cfg.get("sleep_corner"))
        if corner is None or self.drag is not None:      # стоит, где поставил, или его сейчас тащат
            return 0.0
        target = QPoint(*sleepmode.corner_spot(self._screen_avail(), self.width(), corner))
        dx, dy = target.x() - self._fx, target.y() - self._fy
        if abs(dx) < 0.5 and abs(dy) < 0.5:
            return 0.0
        k = 1 - math.exp(-dt * 6.0)                 # одинаково плавно на любом FPS
        self._fx += dx * k
        self._fy += dy * k
        nx, ny = round(self._fx), round(self._fy)
        lean = max(-6.0, min(6.0, dx * k * 0.6))
        if (nx, ny) != (self.x(), self.y()):
            self.move(nx, ny)
            self.last_input = now
        return lean

    def notify_typing(self):
        self.typing_until = time.time() + 1.5
        self.last_input = time.time()
        self.touch()

    def start_anim(self, name):
        dur = {"lookaround": 2.6, "blink2": 0.6, "wink": 0.9, "spin": 1.2,
               "appear": 0.9, "cheer": 0.9, "headtilt": 1.8, "eat": 2.8}[name]   # все имена — из этой таблицы
        if name == "headtilt":
            self._tilt_dir = random.choice((-1, 1))          # в какую сторону склонить голову
        self.anim = (name, time.time(), dur)

    def anim_u(self):
        if not self.anim:
            return None
        return min(1.0, (time.time() - self.anim[1]) / self.anim[2])

    def _screen_avail(self):
        scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        g = scr.availableGeometry()
        return (g.left(), g.top(), g.right() + 1, g.bottom() + 1)

    def effective_mood(self):
        if self.mood == "idle" and not self.keep_awake and time.time() - self.last_input > 120:
            return "sleepy"
        return self.mood

    # ---------- физика и таймеры ----------
    def tick(self):
        now = time.time()
        if not self.isVisible() and not getattr(self, "_offscreen", False):
            self._last_tick = now
            return
        dt = min(0.05, max(0.001, now - getattr(self, "_last_tick", now - 0.016)))   # реальное время кадра
        self._last_tick = now
        if self.mood_until and now > self.mood_until:
            self.mood, self.mood_until = "idle", 0
        if not self.morphing:                                  # во время плавного переезда размер ведёт анимация
            target_k = self.dock_k if self.dock_k is not None else (sleepmode.SLEEP_SCALE if self.asleep else 1.0)
            self.size_k = sleepmode.ease(self.size_k, target_k, dt)     # два таймера писали размер и место → дёрганье
            if self._size_px() != self.width():
                px = self._size_px()
                self.setFixedSize(px, px)
        if (not self.asleep and self.drag is None and self._sleep_limit()
                and sleepmode.should_sleep(now, self.last_attention, self._sleep_limit(), not self.can_sleep())):
            self.sleep_now()
        cur = QCursor.pos()
        if cur != self.last_cursor:
            self.last_cursor = cur
            if not self.asleep:                             # спящего движение мыши не трогает: будит только нажатие
                self.last_input = now
        if now > self.blink_at:
            self.blink_start, self.blink_until = now, now + intel.BLINK_SEC
            self.blink_at = now + random.uniform(3, 6)
        close = intel.blink_close((now - self.blink_start) / intel.BLINK_SEC) if now < self.blink_until else 0.0
        if self.anim and self.anim[0] == "blink2":            # двойное моргание — тоже плавно
            close = max(close, intel.double_blink_close(min(1.0, (now - self.anim[1]) / self.anim[2])))
        self.lid = 1.0 - 0.92 * close                          # 0.08 — почти закрыт, не полностью
        if self.anim and now > self.anim[1] + self.anim[2]:
            self.anim = None
        if (not self.anim and self.effective_mood() == "idle" and now > self.next_idle and not self.talking
                and self.drag is None and now > self.typing_until):
            self.start_anim(random.choice(["lookaround", "blink2", "wink", "headtilt"]))   # простой: без прыжков и без сердечка — они только в ответ на события
            self.next_idle = now + random.uniform(8, 16)
        if self.jh > 0 or self.jv != 0:
            self.jv -= 900 * dt
            self.jh += self.jv * dt
            if self.jh <= 0 and self.jv < 0:
                if self.jv < -120:
                    self.squash_v += 0.6
                self.jh = self.jv = 0.0
        want_heart = self.mood == "love"          # сердечко — только при настроении «love»
        self.heart += ((1.0 if want_heart else 0.0) - self.heart) * (1 - math.exp(-dt * 9))
        lean_goal = self._glide(now)
        self.lean += (lean_goal - self.lean) * (1 - math.exp(-dt * 9))
        tilt_goal = TILT.get(self.effective_mood(), 0) + self.lean
        self.tilt += (max(-HEAD_TILT_MAX, min(HEAD_TILT_MAX, tilt_goal)) - self.tilt) * (1 - math.exp(-dt * 7))
        if self.drag is None and (abs(self.vx) > 0.3 or abs(self.vy) > 0.3):
            scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
            g, m = scr.availableGeometry(), int(self.width() * 0.15)
            nx, ny = self.x() + self.vx, self.y() + self.vy
            if nx < g.left() - m or nx > g.right() - self.width() + m:
                self.vx, self.squash_v = -self.vx * 0.6, self.squash_v + 0.6
                nx = max(g.left() - m, min(nx, g.right() - self.width() + m))
            if ny < g.top() - m or ny > g.bottom() - self.height() + m:
                self.vy, self.squash_v = -self.vy * 0.6, self.squash_v + 0.6
                ny = max(g.top() - m, min(ny, g.bottom() - self.height() + m))
            self.move(int(nx), int(ny))
            self.vx *= 0.9 ** (dt / 0.033)
            self.vy *= 0.9 ** (dt / 0.033)
        self._life(now, dt)
        self.squash_v += (-60 * self.squash - 8 * self.squash_v) * dt
        self.squash += self.squash_v * dt
        self.update()

    def _life(self, now, dt):
        """Мелкая «жизнь» лица: рот попадает в слоги, брови ходят по отдельности, лицо дрейфует по телу,
        на акцентах речи глаза крупнее, а брови взлетают. Всё сглаживается и не зависит от FPS."""
        talking = bool(self.talking) and not self.asleep
        listening = now < self.typing_until
        ex = lambda rate: 1 - math.exp(-dt * rate)
        self.dance_k += ((1.0 if (self.dancing and not self.asleep and not talking) else 0.0) - self.dance_k) * ex(3)
        self.talk_amt += ((1.0 if talking else 0.0) - self.talk_amt) * ex(6)
        want_hat = 1.0 if self.cfg.get("winter_mico") else 0.0
        self._hat_k += (want_hat - self._hat_k) * ex(7.5)
        if abs(want_hat - self._hat_k) < 0.004:
            self._hat_k = want_hat
        # --- палитра: на середине поворота применяем выбранный цвет
        if self._pending_color and self.anim and self.anim[0] == "spin" and now - self.anim[1] >= self.anim[2] * 0.5:
            self._commit_color()
        if self._col_from is not None and not (self.anim and self.anim[0] == "spin"):
            self._col_from = None
        # --- рот: каждые 90–200 мс новая форма, плавно перетекает в неё
        if talking:
            if now >= self.viseme_until:
                self.viseme = random.choice(VISEMES)
                self.viseme_until = now + random.uniform(0.09, 0.2)
                self.mtilt_goal = random.uniform(-6, 6)
        else:
            self.viseme = (0.12, 0.0)
            self.mtilt_goal = 0.0
        k = ex(24 if talking else 10)
        self.mw += (self.viseme[0] - self.mw) * k
        self.mh += (self.viseme[1] - self.mh) * k
        self.mtilt += (getattr(self, "mtilt_goal", 0.0) - self.mtilt) * ex(14)
        # --- акценты речи
        if talking and now >= self.next_emph:
            self.emph_goal, self.emph_until = 1.0, now + random.uniform(0.35, 0.8)
            self.next_emph = now + random.uniform(0.9, 2.2)
            self.squash_v += 0.12
        if self.emph_goal and now >= self.emph_until:
            self.emph_goal = 0.0
        if not talking:
            self.emph_goal = 0.0
            self.next_emph = max(self.next_emph, now + 0.5)
        self.emph += (self.emph_goal - self.emph) * ex(10)
        self.eye_k = 1.0 + 0.14 * self.emph
        # --- брови: левая и правая живут независимо
        if now >= self.brow_until:
            amp = 1.0 if (talking or listening) else 0.35
            self.brow_gl = random.uniform(-0.03, 0.055) * amp
            self.brow_gr = random.uniform(-0.03, 0.055) * amp
            self.brow_gtl = random.uniform(-0.03, 0.03) * amp
            self.brow_gtr = random.uniform(-0.03, 0.03) * amp
            self.brow_until = now + (random.uniform(0.5, 1.5) if talking else random.uniform(2.0, 5.0))
        kb = ex(9)
        up = 0.045 * self.emph + (0.02 if listening else 0.0)
        self.brow_l += (self.brow_gl + up - self.brow_l) * kb
        self.brow_r += (self.brow_gr + up - self.brow_r) * kb
        self.brow_tl += (self.brow_gtl - self.brow_tl) * kb
        self.brow_tr += (self.brow_gtr - self.brow_tr) * kb
        # --- лицо дрейфует по телу (в видео оно уезжает то вверх, то в сторону)
        if now >= self.face_until:
            rng = 0.09 if (talking or listening) else 0.05
            self.face_gx = random.uniform(-rng, rng)
            self.face_gy = random.uniform(-rng * 0.8, rng * 0.6)
            self.face_until = now + random.uniform(1.2, 3.0)
        kf = ex(2.2)
        self.face_dx += (self.face_gx - self.face_dx) * kf
        self.face_dy += (self.face_gy - self.face_dy) * kf
        # --- во время разговора иногда радуется, склоняет голову или моргает дважды
        if not talking:
            self.next_talk_anim = max(self.next_talk_anim, now + 1.2)
        elif not self.anim and now >= self.next_talk_anim:
            if random.random() < 0.7:
                self.start_anim(random.choice(["headtilt", "blink2"]))
            self.next_talk_anim = now + random.uniform(2.5, 5.0)

    def moveEvent(self, e):
        self.moved.emit()
        super().moveEvent(e)

    # ---------- мышь ----------
    def mousePressEvent(self, e):
        self.touch()
        if e.button() == Qt.MouseButton.LeftButton:
            self.drag, self.moved_px, self.vx, self.vy = True, 0, 0, 0
            self.last_move, self.dvx, self.dvy = (e.globalPosition(), time.time()), 0, 0
        elif e.button() == Qt.MouseButton.RightButton:
            self.menu_requested.emit(e.globalPosition().toPoint())

    def mouseDoubleClickEvent(self, e):
        """Двойной щелчок левой кнопкой — открывает настройки."""
        if e.button() == Qt.MouseButton.LeftButton:
            self._click_timer.stop()
            self.drag = None
            self.tapped.emit()
            self.settings_requested.emit()

    def mouseMoveEvent(self, e):
        if self.drag is None:
            return
        g, now = e.globalPosition(), time.time()
        d, dt = g - self.last_move[0], max(now - self.last_move[1], 1e-3)
        self.move(self.pos() + QPoint(int(d.x()), int(d.y())))
        self.moved_px += abs(d.x()) + abs(d.y())
        self.dvx, self.dvy = d.x() / dt / 30, d.y() / dt / 30
        self.last_move = (g, now)
        self.last_input = now

    def mouseReleaseEvent(self, e):
        if self.drag is None:
            return
        self.drag = None
        if self.asleep:                           # спящего тронули: просыпается, без лишнего клика
            self.wake(moved=self.moved_px >= 5)
            return
        if self.moved_px < 5:
            self.tapped.emit()
            self.set_mood("happy", 1.5)
            self.squash_v += 1.0
            self._click_timer.start(min(240, QGuiApplication.styleHints().mouseDoubleClickInterval()))
        if self.moved_px >= 5 and time.time() - self.last_move[1] < 0.1:
            self.vx, self.vy = max(-40, min(40, self.dvx)), max(-40, min(40, self.dvy))

    # ---------- рисование ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        t = time.time() - self.t0
        cx, R = w / 2, w * 0.28
        hk = getattr(self, "_hat_k", 0.0)
        cy0 = h * (0.54 + 0.035 * min(1.0, hk))                              # с колпаком Mico стоит чуть ниже: вершине нужно место в окне
        cy = cy0 - self.jh
        mood, u = self.effective_mood(), self.anim_u()
        anim = self.anim[0] if self.anim else None
        if anim == "wink":
            mood = "curious"
        if anim == "eat" and u is not None:
            mood = "happy"                                  # ест — довольна
        speed = 0.6 if mood == "sleepy" else 1.0
        breath = 1 + 0.03 * math.sin(t * 1.6 * speed)
        sx, sy = breath * (1 + self.squash), breath * (1 - self.squash)
        ta = self.talk_amt
        sy *= 1 + 0.25 * self.mh * ta                       # на открытом слоге тело чуть вытягивается
        cy -= R * 0.025 * math.sin(t * 1.9) * (1 + ta)      # лёгкое покачивание вверх-вниз
        dk = self.dance_k
        dance_sway = 0.0
        if dk > 0.001:                                      # танец: подпрыгивает в такт и качает головой
            beat = t * 2 * math.pi * 2.0                    # примерно 120 ударов в минуту
            cy -= R * 0.1 * abs(math.sin(beat)) * dk
            sx *= 1 + 0.04 * math.cos(beat) * dk
            sy *= 1 - 0.03 * math.cos(beat) * dk
            dance_sway = 6 * math.sin(beat / 2) * dk
            if dk > 0.5 and mood == "idle":
                mood = "happy"
        if self.asleep:                                     # во сне дыхание медленное и глубокое
            cy += R * 0.05 * math.sin(t * 0.8)
        base_op = 1.0
        if anim == "appear" and u is not None:              # появление: выскакивает с перелётом и проявляется
            pop = max(0.05, ease_out_back(min(1.0, u / 0.8)))
            sx, sy = sx * pop, sy * pop
            base_op = min(1.0, u * 2.4)
            p.setOpacity(base_op)
        if mood == "proud":                                # грудь колесом: чуть выше и уже
            sx, sy = sx * 0.97, sy * 1.05
        wob = 2.5 if mood == "thinking" else 1.0 + 1.2 * ta
        spin_c, spin_s, spin_turn, side = 1.0, 0.0, 0.0, 0.0     # без вращения, кроме анимации «spin»
        if anim == "spin" and u is not None:
            yaw = 2 * math.pi * (u * u * (3 - 2 * u))           # настоящий оборот вокруг вертикальной оси: медленно-быстро-медленно
            spin_c, spin_s = math.cos(yaw), math.sin(yaw)       # лицо уезжает вбок, сужается и прячется за спину
            side = abs(spin_s)
            sx *= 1 - 0.10 * side                               # корпус при повороте уже
            spin_turn = 7 * spin_s                              # и чуть качается
        shake = math.sin(t * 28) * 3 if mood == "laugh" else math.sin(t * 40) * 1.2 if mood == "scared" else 0
        sway = math.sin(t * 0.7) * 1.8 + ta * (math.sin(t * 2.3) * 3.0 + math.sin(t * 3.7 + 1.0) * 1.5) + dance_sway   # голова покачивается, при речи сильнее; в танце — в такт
        if anim == "headtilt" and u is not None:
            sway += self._tilt_dir * 6 * math.sin(math.pi * u)  # склоняет голову набок и возвращает (мягко, в пределах лимита)
            mood = "curious"                                    # один глаз прищурен, бровь вверх
        elif anim == "cheer" and u is not None:
            sy *= 1 + 0.04 * math.sin(math.pi * u)
            mood = "laugh"                                      # только если анимацию запустили явно (не случайно)
        col = QColor(self.cfg.get("color") or "#FFCFA3")      # без цвета в настройках — цвет Mico по умолчанию
        if self._col_from is not None and anim == "spin" and u is not None and u >= 0.5:
            col = mix(self._col_from, col, smooth((u - 0.5) * 2))     # вторая половина поворота: цвет переливается
        body_col = mix(col, QColor(255, 170, 195), 0.45 * side) if side > 0.001 else col   # при повороте тело розовеет

        p.setPen(Qt.PenStyle.NoPen)                              # мягкая тень
        p.setBrush(QColor(120, 70, 40, max(8, int(34 - self.jh * 0.4))))
        p.drawEllipse(QPointF(cx, cy0 + R * 1.18), R * 0.85 * sx * (1 - self.jh / 300), R * 0.13)

        p.save()
        p.translate(cx, cy)
        head = max(-HEAD_TILT_MAX, min(HEAD_TILT_MAX, self.tilt + sway))   # голова не наклоняется дальше лимита
        p.rotate(head + shake + spin_turn)
        p.translate(-cx, -cy)
        path = QPainterPath()
        mk = 0.5 + 0.5 * ta
        a2_amp = 0.085 + 0.025 * mk * math.sin(t * 0.35)
        a2_ph = 0.9 + 0.55 * mk * math.sin(t * 0.23)
        a3_amp = 0.055 + 0.02 * mk * math.sin(t * 0.41 + 1.0)
        a3_ph = 2.1 + 0.6 * mk * math.sin(t * 0.31 + 2.0)
        a5_ph = 0.3 * mk * math.sin(t * 0.5)
        w3_ph, w4_ph = t * 2.0, -t * 1.6
        ca2, sa2 = math.cos(a2_ph), math.sin(a2_ph)
        ca3, sa3 = math.cos(a3_ph), math.sin(a3_ph)
        ca5, sa5 = math.cos(a5_ph), math.sin(a5_ph)
        cw3, sw3 = math.cos(w3_ph), math.sin(w3_ph)
        cw4, sw4 = math.cos(w4_ph), math.sin(w4_ph)
        wob3, wob4 = wob * 0.012, wob * 0.01
        rsx, rsy = R * sx, R * sy
        hk = self.heart
        for i, (_a, ca, sa, s2, c2, s3, c3, s4, c4, s5, c5) in enumerate(_UNIT):
            r = (1.0
                 + a2_amp * (s2 * ca2 + c2 * sa2)
                 + a3_amp * (s3 * ca3 + c3 * sa3)
                 + 0.025 * (s5 * ca5 + c5 * sa5)
                 + wob3 * (s3 * cw3 + c3 * sw3)
                 + wob4 * (s4 * cw4 + c4 * sw4))
            bx, by = ca * r * 1.05, sa * r * 0.98
            if hk > 0.001:
                hx, hy = HEART_PTS[i]
                bx += (hx * 1.42 - bx) * hk
                by += (hy * 1.30 - by) * hk
            x, y = cx + bx * rsx, cy + by * rsy
            path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
        path.closeSubpath()
        # мягкое внешнее свечение (как ореол вокруг Mico в видео)
        glow = mix(body_col, QColor(255, 255, 255), 0.55)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for gw, ga in ((0.34, 12), (0.20, 20), (0.10, 28)):
            gc = QColor(glow)
            gc.setAlpha(ga)
            p.setPen(QPen(gc, R * gw))
            p.drawPath(path)
        # тело: кремово-персиковый градиент с розовым свечением по краю
        pink = QColor(255, 160, 150)
        g = QRadialGradient(QPointF(cx - R * 0.15, cy - R * 0.2), R * 1.3)
        g.setColorAt(0, mix(body_col, QColor(255, 250, 240), 0.35))
        g.setColorAt(0.55, body_col)
        g.setColorAt(0.85, mix(body_col, pink, 0.35))
        g.setColorAt(1, mix(body_col, pink, 0.6))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawPath(path)
        p.save()
        p.setClipPath(path)
        sheen = QRadialGradient(QPointF(cx - R * 0.45, cy - R * 0.6), R * 0.6)   # блик
        sheen.setColorAt(0, QColor(255, 255, 255, 130))
        sheen.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(sheen)
        p.drawRect(self.rect())
        irid = QRadialGradient(QPointF(cx + R * 0.85, cy + R * 0.6), R * 0.65)    # перламутр
        irid.setColorAt(0, QColor(170, 240, 220, 80))
        irid.setColorAt(1, QColor(170, 240, 220, 0))
        p.setBrush(irid)
        p.drawRect(self.rect())
        if side > 0.02:                                                            # поворот: перламутровая «спинка»
            pa = min(1.0, side * 1.3)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 248, 250, int(120 * pa)))
            p.drawRect(self.rect())
            shift = spin_c * R * 0.45                                              # цветные полосы едут вместе с вращением
            for (dx, dy, rad, c) in ((-0.5, -0.1, 1.05, (255, 165, 200)), (0.6, 0.15, 0.95, (150, 200, 255)),
                                     (0.0, 0.55, 0.8, (255, 215, 170))):
                gr = QRadialGradient(QPointF(cx + dx * R + shift, cy + dy * R), R * rad)
                gr.setColorAt(0, QColor(c[0], c[1], c[2], int(170 * pa)))
                gr.setColorAt(1, QColor(c[0], c[1], c[2], 0))
                p.setBrush(gr)
                p.drawRect(self.rect())
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 95), R * 0.08))                       # светящийся край
        p.drawPath(path)
        p.restore()
        # лицо: маленькое, смещено вверх-влево (при вращении — «боком»)
        fx = cx - R * 0.12 * (1 - self.heart) + R * self.face_dx * (1 - self.heart)
        fy = cy - R * 0.16 * (1 - self.heart) - R * 0.04 * self.heart + R * self.face_dy * (1 - self.heart)
        if spin_c > 0.04:                                    # за спиной лица нет
            p.save()
            p.setOpacity(base_op * min(1.0, (spin_c - 0.04) / 0.45))
            p.translate(fx + spin_s * R * 0.75, fy)
            p.scale(spin_c, 1)
            p.translate(-fx, -fy)
            self._face(p, fx, fy, R, col, mood, t, u, anim)
            p.restore()
        if self._hat_k > 0.01 and spin_c > 0.05:             # зимний вид: красный колпак с белым помпоном на голове
            p.save()
            p.setOpacity(base_op * min(1.0, (spin_c - 0.05) / 0.4) * min(1.0, self._hat_k * 3))
            self._draw_hat(p, cx, cy, R, sy, mood, t)
            p.restore()
        p.restore()
        self._overlays(p, cx, cy, R, mood, t)
        if anim == "eat" and u is not None:
            self._draw_eat(p, cx, cy, R, u)
        if base_op < 1.0:
            p.setOpacity(1.0)

    # Колпак: поза зависит от настроения. (наклон°, подъём в R, провисание хвоста 0..1, подпрыгивание, ветер, высота колпака)
    HAT_MOODS = {
        "idle": (8, 0.0, 0.0, 0.0, 0.15, 1.0), "happy": (10, 0.03, 0.0, 0.8, 0.6, 1.0), "laugh": (14, 0.05, 0.0, 1.5, 1.2, 1.0),
        "excited": (6, 0.07, 0.0, 1.3, 1.0, 1.06), "playful": (15, 0.03, 0.0, 0.9, 0.8, 1.0), "love": (6, 0.02, 0.0, 0.4, 0.3, 1.0),
        "proud": (2, 0.05, 0.0, 0.0, 0.2, 1.14), "curious": (17, 0.02, 0.0, 0.0, 0.2, 1.0), "thinking": (4, 0.03, 0.0, 0.0, 0.4, 1.0),
        "shy": (19, -0.04, 0.3, 0.0, 0.1, 0.95), "sad": (23, -0.05, 0.9, 0.0, 0.0, 0.9), "sleepy": (27, -0.06, 1.0, 0.0, 0.0, 0.9),
        "tired": (27, -0.06, 1.0, 0.0, 0.0, 0.9), "worried": (16, -0.02, 0.5, 0.0, 0.1, 0.95), "confused": (12, 0.02, 0.0, 0.0, 0.3, 1.0),
        "scared": (4, 0.13, 0.0, 2.0, 1.6, 1.06), "surprised": (0, 0.14, 0.0, 0.6, 0.6, 1.1), "angry": (-10, -0.05, 0.0, 0.0, 0.0, 0.95),
    }

    def _draw_hat(self, p, cx, cy, R, sy, mood, t):
        """Колпак Деда Мороза: цельный сужающийся конус на белой опушке. Он целиком мягкий: четыре звена конуса тянутся к своей позе
        (тянется вверх, к вершине заваливается набок и вниз) на пружинках, поэтому при движении Mico хвост с помпоном чуть запаздывает и
        покачивается, но всегда остаётся частью колпака. Поза зависит от настроения: радость подбрасывает колпак, сон и грусть роняют
        вершину, испуг подкидывает, гордость вытягивает."""
        now = time.time()
        dt = min(0.05, max(0.001, now - getattr(self, "_hat_t", now - 0.016)))
        self._hat_t = now
        target = self.HAT_MOODS.get(mood, self.HAT_MOODS["idle"])
        cur = getattr(self, "_hat_p", None)
        if cur is None:
            cur = list(target)
        k = min(1.0, dt * 6)
        cur = [c + (g - c) * k for c, g in zip(cur, target)]
        self._hat_p = cur
        tilt, lift, sag, bounce, wind, tall = cur
        pop = getattr(self, "_hat_k", 1.0)
        pop_s = 1.0 + (1.70158 + 1) * (pop - 1) ** 3 + 1.70158 * (pop - 1) ** 2 if pop < 1.0 else 1.0      # «выскакивает» с перелётом
        hop = -R * 0.045 * bounce * abs(math.sin(t * 9.0))
        p.translate(cx - R * 0.02, cy - R * 0.80 * sy - R * lift * 0.8 + hop - R * 0.30 * (1 - min(1.0, pop)))
        p.rotate(tilt * 0.8 + 1.2 * bounce * math.sin(t * 9.0 + 0.7))
        sc = R * 0.80 * max(0.05, pop_s)
        p.scale(sc, sc)
        tr = p.transform()
        inv, _ok = tr.inverted()
        ox, oy = self.x(), self.y()                                           # окно Mico тоже может ехать: считаем в координатах экрана
        scale_px = max(1.0, math.hypot(tr.m11(), tr.m12()))
        # поза покоя: углы звеньев от вертикали вправо (°): стоит прямо у основания, вершина заваливается
        base_a, droop_a = (6.0, 24.0, 58.0, 98.0), (10.0, 38.0, 84.0, 128.0)
        seg = 0.30 * tall
        rest = [QPointF(0.0, 0.0)]
        for ba, da in zip(base_a, droop_a):
            a = math.radians(ba + (da - ba) * sag)
            prv = rest[-1]
            rest.append(QPointF(prv.x() + seg * math.sin(a), prv.y() - seg * math.cos(a)))
        st = getattr(self, "_hat_st", None)
        if st is None or len(st) != 4:
            st = []
            for i in range(1, 5):
                tp = tr.map(rest[i])
                st.append([tp.x() + ox, tp.y() + oy, 0.0, 0.0])
        ks = (2600.0, 1900.0, 1400.0, 1000.0)                                  # жёстче: колпак не отстаёт от головы; у вершины чуть мягче
        lims = (0.012, 0.03, 0.05, 0.07)                                      # предел отклонения (в долях масштаба): покачивание остаётся лёгким
        steps = max(1, int(dt / 0.006 + 0.999))
        h = dt / steps
        for _ in range(steps):
            for i, q in enumerate(st):
                tp = tr.map(rest[i + 1])
                tx_, ty_ = tp.x() + ox, tp.y() + oy
                kk = ks[i]
                cc = 2.0 * 0.55 * math.sqrt(kk)
                wx = wind * 18.0 * scale_px * math.sin(t * 3.0 + i * 1.1) * 0.02
                ax = kk * (tx_ - q[0]) - cc * q[2] + wx * kk * 0.02
                ay = kk * (ty_ - q[1]) - cc * q[3]
                q[2] += ax * h
                q[3] += ay * h
                q[0] += q[2] * h
                q[1] += q[3] * h
                dx, dy = q[0] - tx_, q[1] - ty_
                lim = lims[i] * scale_px
                d = math.hypot(dx, dy)
                if d > lim:
                    q[0], q[1] = tx_ + dx * lim / d, ty_ + dy * lim / d
                    q[2] *= 0.6
                    q[3] *= 0.6
        self._hat_st = st
        nodes = [QPointF(0.0, 0.0)] + [inv.map(QPointF(q[0] - ox, q[1] - oy)) for q in st]
        widths = (1.16, 0.86, 0.54, 0.28, 0.05)
        p.setPen(Qt.PenStyle.NoPen)
        # 1. Мягкая контактная тень от колпака на голове Mico
        head_sh = QRadialGradient(QPointF(0.02, 0.14), 0.72)
        head_sh.setColorAt(0.0, QColor(52, 16, 28, 72))
        head_sh.setColorAt(0.65, QColor(52, 16, 28, 36))
        head_sh.setColorAt(1.0, QColor(52, 16, 28, 0))
        p.setBrush(head_sh)
        p.drawEllipse(QPointF(0.02, 0.16), 0.74, 0.16)

        # 2. Плавный бархатный силуэт конуса по физическим узлам
        left, right = [], []
        for i, n in enumerate(nodes):
            nxt = nodes[min(i + 1, len(nodes) - 1)]
            prv = nodes[max(i - 1, 0)]
            dx, dy = nxt.x() - prv.x(), nxt.y() - prv.y()
            dl = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / dl, dx / dl
            w2 = widths[i] / 2
            left.append(QPointF(n.x() + nx * w2, n.y() + ny * w2))
            right.append(QPointF(n.x() - nx * w2, n.y() - ny * w2))
        cone = QPainterPath()
        cone.moveTo(left[0])
        for i in range(1, len(left)):
            mid = QPointF((left[i - 1].x() + left[i].x()) * 0.5, (left[i - 1].y() + left[i].y()) * 0.5)
            cone.quadTo(left[i - 1], mid)
        cone.lineTo(left[-1])
        cone.quadTo(nodes[-1], right[-1])
        for i in range(len(right) - 1, 0, -1):
            mid = QPointF((right[i].x() + right[i - 1].x()) * 0.5, (right[i].y() + right[i - 1].y()) * 0.5)
            cone.quadTo(right[i], mid)
        cone.lineTo(right[0])
        cone.closeSubpath()

        # Глубокий бархатный красный градиент (свет слева-сверху, глубокая тень справа-снизу)
        g = QLinearGradient(QPointF(-0.58, -0.52), QPointF(0.68, 0.14))
        g.setColorAt(0.0, QColor(255, 108, 104))
        g.setColorAt(0.32, QColor(235, 52, 62))
        g.setColorAt(0.72, QColor(186, 22, 42))
        g.setColorAt(1.0, QColor(136, 12, 32))
        p.setBrush(g)
        p.drawPath(cone)

        # Объём внутри конуса (обрезка по силуэту): складка на изгибе, глубокая тень снизу и мягкий блик бархата
        p.save()
        p.setClipPath(cone)
        # Мягкая складка ткани на сгибе хвоста
        crease = QPainterPath()
        crease.moveTo(right[1].x() - 0.04, right[1].y() + 0.03)
        crease.quadTo((nodes[1].x() + nodes[2].x()) * 0.5 + 0.06, (nodes[1].y() + nodes[2].y()) * 0.5 + 0.05,
                      right[2].x() + 0.05, right[2].y() + 0.02)
        crease.lineTo(right[3])
        crease.lineTo(right[0])
        crease.closeSubpath()
        sh_g = QLinearGradient(nodes[1], right[1])
        sh_g.setColorAt(0.0, QColor(98, 8, 28, 0))
        sh_g.setColorAt(1.0, QColor(88, 6, 24, 62))
        p.setBrush(sh_g)
        p.drawPath(crease)

        # Вторая мягкая диагональная складка у сгиба
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(115, 10, 30, 48), 0.042, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        fold = QPainterPath()
        fold.moveTo(nodes[1].x() - 0.08, nodes[1].y() + 0.04)
        fold.quadTo(nodes[2].x() - 0.02, nodes[2].y() + 0.08, right[2].x() - 0.02, right[2].y() + 0.02)
        p.drawPath(fold)

        # Мягкий бархатный блик вдоль освещённого левого края
        p.setPen(QPen(QColor(255, 220, 215, 95), 0.065, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        hl = QPainterPath()
        hpts = [QPointF(left[i].x() * 0.68 + nodes[i].x() * 0.32, left[i].y() * 0.68 + nodes[i].y() * 0.32) for i in range(4)]
        hl.moveTo(hpts[0])
        hl.cubicTo(hpts[1], hpts[2], hpts[3])
        p.drawPath(hl)
        # Более яркий тонкий блик-нить по гребню света
        p.setPen(QPen(QColor(255, 244, 242, 115), 0.024, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(hl)

        # Лёгкая декоративная прострочка над мехом
        p.setPen(QPen(QColor(120, 12, 30, 95), 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        seam = QPainterPath()
        seam.moveTo(-0.66, -0.05)
        seam.quadTo(0.0, -0.14, 0.66, -0.05)
        p.drawPath(seam)
        p.restore()

        # Аккуратный тонкий контур самого конуса для чёткости на любом фоне
        p.setPen(QPen(QColor(118, 12, 30, 110), 0.022))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(cone)
        p.setPen(Qt.PenStyle.NoPen)

        if mood == "love":
            p.setBrush(QColor(255, 206, 222, 240))
            hx, hy = nodes[1].x() - 0.04, nodes[1].y() - 0.02
            p.drawEllipse(QPointF(hx - 0.045, hy - 0.02), 0.05, 0.05)
            p.drawEllipse(QPointF(hx + 0.045, hy - 0.02), 0.05, 0.05)
            tri = QPainterPath()
            tri.moveTo(hx - 0.092, hy)
            tri.lineTo(hx, hy + 0.1)
            tri.lineTo(hx + 0.092, hy)
            tri.closeSubpath()
            p.drawPath(tri)

        # 3. Пушистая изогнутая меховая опушка (повторяет изгиб головы, с разноразмерными прядями меха)
        cuff = QPainterPath()
        cuff.moveTo(-0.70, 0.05)
        cuff.cubicTo(-0.72, -0.14, -0.32, -0.20, 0.0, -0.18)
        cuff.cubicTo(0.32, -0.20, 0.72, -0.14, 0.70, 0.05)
        cuff.cubicTo(0.68, 0.17, 0.32, 0.14, 0.0, 0.13)
        cuff.cubicTo(-0.32, 0.14, -0.68, 0.17, -0.70, 0.05)
        cuff.closeSubpath()
        fur = QLinearGradient(QPointF(0.0, -0.20), QPointF(0.0, 0.18))
        fur.setColorAt(0.0, QColor(255, 255, 255))
        fur.setColorAt(0.55, QColor(244, 248, 255))
        fur.setColorAt(1.0, QColor(202, 218, 240))
        p.setBrush(fur)
        p.drawPath(cuff)

        # Органичные пушистые завитки меха сверху, снизу и по краям
        tufts_top = ((-0.62, -0.05, 0.092), (-0.47, -0.12, 0.098), (-0.30, -0.15, 0.088), (-0.12, -0.16, 0.096),
                     (0.06, -0.16, 0.092), (0.24, -0.15, 0.098), (0.43, -0.12, 0.090), (0.60, -0.05, 0.094))
        tufts_bot = ((-0.58, 0.10, 0.086), (-0.40, 0.11, 0.092), (-0.21, 0.10, 0.084), (-0.02, 0.10, 0.092),
                     (0.18, 0.10, 0.088), (0.38, 0.11, 0.094), (0.57, 0.10, 0.086))
        p.setBrush(QColor(255, 255, 255))
        for tx_, ty_, tr_ in tufts_top:
            p.drawEllipse(QPointF(tx_, ty_), tr_, tr_ * 0.88)
        p.setBrush(QColor(218, 230, 247))
        for tx_, ty_, tr_ in tufts_bot:
            p.drawEllipse(QPointF(tx_, ty_), tr_, tr_ * 0.82)
        # Верхний светлый слой поверх стыка
        p.setBrush(QColor(252, 254, 255, 235))
        for tx_, ty_, tr_ in tufts_bot:
            p.drawEllipse(QPointF(tx_ - 0.01, ty_ - 0.03), tr_ * 0.82, tr_ * 0.68)
        # Деликатные тени-складки и штрихи ворса в мехе
        p.setPen(QPen(QColor(172, 194, 224, 95), 0.024, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for fx_ in (-0.48, -0.24, 0.0, 0.24, 0.48):
            p.drawArc(QRectF(fx_ - 0.08, -0.04, 0.16, 0.10), 205 * 16, 130 * 16)
        p.setPen(QPen(QColor(176, 198, 228, 90), 0.02))
        p.drawPath(cuff)
        p.setPen(Qt.PenStyle.NoPen)

        # 4. Детальный пушистый помпон на кончике с контактной тенью
        pom = nodes[-1]
        p.setBrush(QColor(95, 14, 30, 62))
        p.drawEllipse(QPointF(pom.x() - 0.02, pom.y() + 0.05), 0.19, 0.15)
        pg = QRadialGradient(QPointF(pom.x() - 0.06, pom.y() - 0.07), 0.27)
        pg.setColorAt(0.0, QColor(255, 255, 255))
        pg.setColorAt(0.62, QColor(244, 248, 255))
        pg.setColorAt(1.0, QColor(198, 216, 242))
        p.setBrush(pg)
        pom_tufts = ((0.0, 0.125, 0.082), (0.62, 0.118, 0.074), (1.28, 0.130, 0.084), (1.92, 0.115, 0.076),
                     (2.55, 0.128, 0.082), (3.18, 0.118, 0.078), (3.85, 0.130, 0.084), (4.50, 0.116, 0.074),
                     (5.12, 0.126, 0.082), (5.72, 0.118, 0.076))
        for ang, dist, rad in pom_tufts:
            p.drawEllipse(QPointF(pom.x() + math.cos(ang) * dist, pom.y() + math.sin(ang) * dist), rad, rad)
        p.drawEllipse(pom, 0.155, 0.155)
        # Объёмный блик и лёгкая тень снизу помпона
        p.setBrush(QColor(180, 204, 236, 75))
        p.drawEllipse(QPointF(pom.x() + 0.04, pom.y() + 0.06), 0.10, 0.065)
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawEllipse(QPointF(pom.x() - 0.055, pom.y() - 0.065), 0.068, 0.052)

    def _look(self, fx, fy, R, mood, u, anim):
        """Взгляд + едва заметные быстрые подёргивания зрачков (микросаккады), чтобы глаза были живыми."""
        v = self._look0(fx, fy, R, mood, u, anim)
        t = time.time()
        jx = (math.sin(t * 1.3) + 0.5 * math.sin(t * 3.1 + 1.0)) * R * 0.006
        jy = (math.cos(t * 1.7) + 0.5 * math.sin(t * 2.7)) * R * 0.005
        return QPointF(v.x() + jx, v.y() + jy)

    def _look0(self, fx, fy, R, mood, u, anim):
        if time.time() < self.typing_until:
            if self.look_at is not None:                      # смотрит на строку ввода, что там пишут
                v = QPointF(self.mapFromGlobal(self.look_at)) - QPointF(fx, fy)
                d = math.hypot(v.x(), v.y()) or 1
                k = min(d / 200, 1) * R * 0.06 / d
                return QPointF(v.x() * k, v.y() * k)
            return QPointF(0, R * 0.07)
        if anim == "headtilt" and u is not None:                # смотрит в ту сторону, куда склонил голову
            return QPointF(-self._tilt_dir * R * 0.05 * math.sin(math.pi * u), -R * 0.01)
        if mood == "thinking":
            return QPointF(R * 0.04 * math.sin(time.time() * 2), -R * 0.05)
        if anim == "lookaround":
            return QPointF(math.sin(u * 2 * math.pi * 1.5) * R * 0.05, 0)
        if mood == "curious":
            return QPointF(R * 0.03, -R * 0.01)
        v = QPointF(self.mapFromGlobal(QCursor.pos())) - QPointF(fx, fy)
        d = math.hypot(v.x(), v.y()) or 1
        k = min(d / 200, 1) * R * 0.045 / d
        return QPointF(v.x() * k, v.y() * k)

    def _face(self, p, fx, fy, R, col, mood, t, u, anim):
        dark = col.lightness() > 110
        ink = QColor("#2a1d1d") if dark else QColor("#ffffff")
        pupil = ink
        shine = QColor(255, 255, 255) if dark else QColor(40, 30, 20)
        nopen = Qt.PenStyle.NoPen
        pen = QPen(ink, max(1.6, R * 0.03))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        typing = time.time() < self.typing_until
        look = self._look(fx, fy, R, mood, u, anim)

        p.setPen(nopen)                                       # румянец
        p.setBrush(QColor(255, 120, 120, 160 if mood in ("shy", "proud") else 105 if mood in ("happy", "love", "laugh", "excited") else 55))
        for s in (-1, 1):
            p.drawEllipse(QPointF(fx + s * R * 0.52, fy + R * 0.22), R * 0.12, R * 0.075)

        for s in (-1, 1):
            ex, ey = fx + s * R * 0.38 + look.x(), fy + look.y() + (R * 0.05 if mood == "shy" else 0) \
                - (R * 0.02 if mood == "confused" and s == 1 else 0)
            ew, eh = R * 0.075, R * 0.105
            squint = mood == "curious" and s == -1
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(pen)
            if mood == "sleepy" or (mood == "playful" and s == 1):      # подмигивание — правый глаз
                p.drawLine(QPointF(ex - ew, ey), QPointF(ex + ew, ey))
            elif mood in ("happy", "laugh", "love", "proud", "playful"):
                p.drawArc(QRectF(ex - ew * 1.15, ey - eh * 0.5, ew * 2.3, eh * 1.5), 0, 180 * 16)
            elif squint:                                      # прищуренный глаз
                p.setBrush(pupil)
                p.setPen(nopen)
                p.drawEllipse(QPointF(ex, ey + eh * 0.2), ew * 1.05, eh * 0.4)
            else:
                big = (1.35 if mood == "surprised" else 1.3 if mood == "scared" else 1.15 if mood == "excited" else 1.0) * self.eye_k
                sq = 0.75 if (typing or mood == "angry") else 1.0
                p.setBrush(pupil)
                p.setPen(nopen)
                p.drawEllipse(QPointF(ex, ey), ew * big, eh * big * sq * self.lid)
                p.setBrush(shine)
                p.drawEllipse(QPointF(ex + ew * 0.3, ey - eh * 0.3 * sq * self.lid), ew * 0.32 * big, ew * 0.32 * big * self.lid)
                if mood == "sad" and s == 1:                  # слезинка
                    f = (t * 0.8) % 1
                    p.setBrush(QColor(120, 180, 255, int(170 * (1 - f) + 60)))     # слезинка видна почти всё время
                    p.drawEllipse(QPointF(ex + ew * 0.4, ey + eh * 1.3 + f * R * 0.3), ew * 0.4, ew * 0.55)
            # бровки — маленькие дужки
            by = ey - R * 0.2 - look.y() * 0.5
            so, si, curve = R * 0.01, -R * 0.005, R * 0.045
            if mood == "sad":
                so, si, curve = R * 0.03, -R * 0.05, R * 0.012
            elif mood == "worried":
                so, si, curve = R * 0.04, -R * 0.07, R * 0.01
            elif mood == "surprised":
                by -= R * 0.05
                curve = R * 0.06
            elif mood == "scared":
                by -= R * 0.07
                curve = R * 0.06
            elif mood == "excited":
                by -= R * 0.05
                curve = R * 0.06
            elif mood == "angry":
                so, si, curve = -R * 0.02, R * 0.05, R * 0.01
            elif mood == "shy":
                by += R * 0.02
                curve = R * 0.02
            elif mood == "confused" and s == 1:
                by -= R * 0.07
            elif mood in ("thinking", "curious"):
                if s == 1:
                    by -= R * 0.06
                elif squint:
                    by += R * 0.03
                    curve = R * 0.01
            by -= R * (self.brow_l if s == -1 else self.brow_r)                   # живые брови: каждая сама по себе
            bt = self.brow_tl if s == -1 else self.brow_tr
            so, si = so + R * bt, si - R * bt
            bl = R * 0.09
            br = QPainterPath()
            br.moveTo(ex + s * bl, by + so)
            br.quadTo(ex, by - curve, ex - s * bl, by + si)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ink, max(1.4, R * 0.024), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(br)

        # крошечный рот
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        my = fy + R * 0.22
        if anim == "eat" and u is not None:                  # поедание: рот открывается и жуёт
            ko = eat_open(u)
            p.setPen(nopen)
            p.setBrush(ink)
            p.drawPath(self._ellipse_path(fx, my + R * 0.05, R * (0.07 + 0.11 * ko), R * (0.015 + 0.15 * ko)))
        elif self.heart < 0.5 and mood not in ("laugh", "scared", "sleepy") and self.mh > 0.012:   # речь: рот попадает в слоги (у сердца всегда улыбка)
            hw, hh = R * self.mw, R * self.mh
            if mood in ("happy", "love", "proud", "playful", "excited"):
                hw *= 1.12                                       # когда рад — рот шире
            p.save()
            p.translate(fx, my + R * 0.05)
            p.rotate(self.mtilt * self.talk_amt)
            mp = QPainterPath()                                  # плоский верх и круглое дно, как в видео
            mp.moveTo(-hw, -hh * 0.12)
            mp.quadTo(0, -hh * 0.38, hw, -hh * 0.12)
            mp.cubicTo(hw * 0.95, hh * 1.0, -hw * 0.95, hh * 1.0, -hw, -hh * 0.12)
            p.setBrush(ink)
            p.setPen(nopen)
            p.drawPath(mp)
            p.restore()
        elif mood in ("happy", "love", "proud", "playful"):
            p.drawArc(QRectF(fx - R * 0.17, my - R * 0.07, R * 0.34, R * 0.20), 200 * 16, 140 * 16)
        elif mood == "laugh":
            big = 1.0 + 0.2 * math.sin(t * 18)
            p.setPen(nopen)
            p.setBrush(ink)
            p.drawChord(QRectF(fx - R * 0.13 * big, my - R * 0.03, R * 0.26 * big, R * 0.2 * big), 180 * 16, 180 * 16)
        elif mood == "sad":                                     # грусть: рот домиком, уголки вниз
            frown = QPainterPath()
            frown.moveTo(fx - R * 0.14, my + R * 0.1)
            frown.quadTo(fx, my - R * 0.06, fx + R * 0.14, my + R * 0.1)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(ink, max(1.2, R * 0.03), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(frown)
            p.setPen(nopen)
        elif mood == "worried":
            p.setBrush(ink)
            p.setPen(nopen)
            p.drawEllipse(QPointF(fx, my + R * 0.05), R * 0.03, R * 0.04)
        elif mood == "scared":                                  # испуг: дрожащая линия
            zz = QPainterPath()
            for i in range(6):
                zx = fx - R * 0.1 + i * R * 0.04
                zy = my + R * 0.05 + (R * 0.018 if i % 2 else -R * 0.018)
                zz.moveTo(zx, zy) if i == 0 else zz.lineTo(zx, zy)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(pen)
            p.drawPath(zz)
        elif mood == "angry":                                   # злость: сжатый рот, уголки вниз
            fr = QPainterPath()
            fr.moveTo(fx - R * 0.1, my + R * 0.02)
            fr.quadTo(fx, my + R * 0.1, fx + R * 0.1, my + R * 0.02)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(pen)
            p.drawPath(fr)
        elif mood == "shy":                                     # смущение: маленькая улыбка
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(fx - R * 0.06, my - R * 0.02, R * 0.12, R * 0.08), 200 * 16, 140 * 16)
        elif mood == "confused":                                # растерянность: волнистая линия
            cf = QPainterPath()
            for i in range(9):
                cx2 = fx - R * 0.1 + i * R * 0.025
                cy2 = my + R * 0.04 + math.sin(i * 1.4) * R * 0.012
                cf.moveTo(cx2, cy2) if i == 0 else cf.lineTo(cx2, cy2)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(pen)
            p.drawPath(cf)
        elif mood == "excited":                                 # восторг: широкая улыбка
            p.setPen(nopen)
            p.setBrush(ink)
            p.drawChord(QRectF(fx - R * 0.14, my - R * 0.03, R * 0.28, R * 0.2), 180 * 16, 180 * 16)
        elif mood == "surprised":
            p.setBrush(ink)
            p.setPen(nopen)
            p.drawEllipse(QPointF(fx, my + R * 0.05), R * 0.04, R * 0.058)
        elif mood in ("curious", "thinking"):
            p.drawLine(QPointF(fx - R * 0.05, my + R * 0.05), QPointF(fx + R * 0.09, my + R * 0.03))
        elif mood == "sleepy":
            r = R * (0.03 + 0.012 * math.sin(t * 1.2))
            p.drawEllipse(QPointF(fx, my + R * 0.05), r, r * 1.2)
        else:
            p.drawArc(QRectF(fx - R * 0.1, my - R * 0.04, R * 0.2, R * 0.12), 210 * 16, 120 * 16)

    @staticmethod
    def _ellipse_path(x, y, rx, ry):
        path = QPainterPath()
        path.addEllipse(QPointF(x, y), rx, ry)
        return path

    def _draw_eat(self, p, cx, cy, R, u):
        """Кусочки бумаги летят из-за головы ко рту и тают, как будто их проглатывают."""
        mx, my = cx - R * 0.12, cy + R * 0.11
        p.setBrush(QColor(255, 255, 255, 240))
        for ang, start in EAT_PIECES:
            k = (u - start) / 0.3
            if k <= 0 or k >= 1:
                continue
            x0, y0 = cx + math.cos(ang) * R * 1.9, cy + math.sin(ang) * R * 1.3 - R * 0.5
            x = x0 + (mx - x0) * k * k
            y = y0 + (my - y0) * k * k - R * 0.45 * math.sin(math.pi * k)     # дуга, как у броска
            size = R * 0.2 * (1 - 0.7 * k)
            p.save()
            p.translate(x, y)
            p.rotate(math.degrees(ang) + 320 * k)
            p.setPen(QPen(QColor(90, 90, 110, 200), max(1.0, R * 0.02)))
            p.drawRect(QRectF(-size * 0.4, -size * 0.5, size * 0.8, size))
            p.drawLine(QPointF(-size * 0.25, -size * 0.2), QPointF(size * 0.25, -size * 0.2))
            p.restore()

    def _font(self, family, size, bold=False):
        key = (family, size, bold)
        font = self._fonts.get(key)
        if font is None:
            font = QFont(family, size, QFont.Weight.Bold if family == theme.FONT_DISPLAY else QFont.Weight.Normal)
            self._fonts[key] = font
        return font

    def _overlays(self, p, cx, cy, R, mood, t):
        p.setPen(Qt.PenStyle.NoPen)
        if self.dance_k > 0.5:                              # танец: векторные ноты плывут вверх и гаснут
            for k in range(2):
                ph = (t * 0.5 + k * 0.5) % 1
                alpha = int(230 * math.sin(math.pi * ph))
                if alpha <= 6:
                    continue
                nx = cx + R * (0.95 + 0.3 * k)
                ny = cy - R * (0.35 + 1.05 * ph)
                ns = max(5.0, R * 0.11)
                c = QColor(150, 110, 220, alpha)
                p.setPen(QPen(c, max(1.3, ns * 0.18), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(c)
                p.drawEllipse(QPointF(nx, ny), ns * 0.36, ns * 0.26)
                p.drawLine(QPointF(nx + ns * 0.32, ny), QPointF(nx + ns * 0.32, ny - ns * 1.15))
                if k == 0:
                    p.drawEllipse(QPointF(nx + ns * 0.78, ny - ns * 0.14), ns * 0.36, ns * 0.26)
                    p.drawLine(QPointF(nx + ns * 1.10, ny - ns * 0.14), QPointF(nx + ns * 1.10, ny - ns * 1.28))
                    p.drawLine(QPointF(nx + ns * 0.32, ny - ns * 1.15), QPointF(nx + ns * 1.10, ny - ns * 1.28))
                else:
                    flag = QPainterPath()
                    flag.moveTo(nx + ns * 0.32, ny - ns * 1.15)
                    flag.quadTo(nx + ns * 0.85, ny - ns * 0.95, nx + ns * 0.72, ny - ns * 0.55)
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawPath(flag)
            p.setPen(Qt.PenStyle.NoPen)
        if mood == "thinking":                                 # три точки: по очереди поднимаются вверх и опускаются
            has_hat = getattr(self, "_hat_k", 0.0) > 0.05 or bool(self.cfg.get("winter_mico"))
            if has_hat:
                # С зимним колпаком сдвигаем точки правее помпона и чуть компактнее — справа, не залезают на шапку
                ox, oy = cx + R * 1.34, cy - R * 1.18
                gap = R * 0.19
                dot_r = max(2.0, R * 0.07)
            else:
                ox, oy = cx + R * 0.95, cy - R * 1.32           # точки над правым плечом (обычное положение)
                gap = R * 0.26
                dot_r = max(2.2, R * 0.08)
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(3):
                s = max(0.0, math.sin(t * 3.4 - k * 0.7))       # фаза сдвинута: точки «волной» слева направо
                lift = s * R * 0.17
                p.setBrush(QColor(170, 170, 180, int(165 + 90 * s)))     # нейтральный серый: без оранжевого
                p.drawEllipse(QPointF(ox + (k - 1) * gap, oy - lift), dot_r, dot_r)
        elif mood == "sleepy":                              # сон: буквы z над головой плывут вверх и гаснут
            for k in range(3):
                ph = ((t * 0.3) + k / 3) % 1
                alpha = int(235 * math.sin(math.pi * ph) ** 1.4)
                if alpha <= 6:
                    continue
                p.setPen(QColor(130, 130, 175, alpha))
                p.setFont(self._font(theme.FONT_DISPLAY, max(8, int(R * (0.2 + 0.12 * k))), True))
                p.drawText(QPointF(cx + R * (0.3 + 0.35 * ph), cy - R * (1.0 + 0.9 * ph) - k * R * 0.05), "z")
        elif mood == "surprised":
            p.save()
            p.setPen(QColor(230, 90, 60))
            p.setFont(self._font(theme.FONT_DISPLAY, max(8, int(R * 0.45)), True))
            if getattr(self, "_hat_k", 0.0) > 0.05 or self.cfg.get("winter_mico"):
                # С зимним колпаком сдвигаем «!» влево от колпака и слегка наклоняем, чтобы не залезал на шапку
                p.translate(cx - R * 0.92, cy - R * 0.62)
                p.rotate(-16)
                p.drawText(QPointF(0, 0), "!")
            else:
                p.drawText(QPointF(cx - R * 0.12, cy - R * 1.02), "!")
            p.restore()
        if mood == "proud":                                 # гордость: векторные 4-лучевые искорки вокруг головы
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(3):
                ph = (t * 0.7 + k / 3) % 1
                alpha = int(255 * math.sin(ph * math.pi))
                if alpha <= 6:
                    continue
                ang = -math.pi * 0.15 - k * 0.55
                rad = R * (1.05 + 0.15 * ph)
                sx_ = cx + math.cos(ang) * rad
                sy_ = cy - R * 0.2 + math.sin(ang) * rad
                sr = max(4.0, R * 0.10) * (0.75 + 0.35 * math.sin(ph * math.pi))
                star = QPainterPath()
                star.moveTo(sx_, sy_ - sr)
                star.quadTo(sx_, sy_, sx_ + sr, sy_)
                star.quadTo(sx_, sy_, sx_, sy_ + sr)
                star.quadTo(sx_, sy_, sx_ - sr, sy_)
                star.quadTo(sx_, sy_, sx_, sy_ - sr)
                star.closeSubpath()
                p.setBrush(QColor(255, 205, 90, alpha))
                p.drawPath(star)
