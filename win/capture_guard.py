"""Снимок экрана без Mico: на время захвата окна Mico прячутся, потом возвращаются как были.

Окна Mico живут в главном потоке Qt, поэтому прятать их может только обработчик, который ставит mico.py.
Здесь чистая логика: порядок действий, пауза на перерисовку и возврат окон даже при ошибке захвата.
"""
import threading
import time

SETTLE_SEC = 0.25        # пауза, чтобы экран перерисовался без окна Mico

_hide = None             # callable() -> токен: что спрятали
_show = None             # callable(токен) -> None: вернуть
_lock = threading.Lock()


def set_handlers(hide, show):
    global _hide, _show
    _hide, _show = hide, show


def around(capture, settle=SETTLE_SEC, sleep=time.sleep):
    """Выполняет capture() с спрятанным Mico. Без обработчиков — просто capture()."""
    if _hide is None or _show is None:
        return capture()
    with _lock:
        token = _hide()
        try:
            sleep(settle)
            return capture()
        finally:
            _show(token)


def grab_all():
    """Снимок всех мониторов (mss). Только Windows."""
    import mss
    with mss.mss() as s:
        return s.grab(s.monitors[0])
