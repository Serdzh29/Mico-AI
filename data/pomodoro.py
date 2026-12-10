"""Помодоро: 25 минут работы, 5 минут перерыва. Считает завершённые циклы за день. Потокобезопасен."""
import threading, time

WORK, REST = 25 * 60, 5 * 60


class Pomodoro:
    def __init__(self, notify, on_cycle_done, work=WORK, rest=REST):
        self.notify, self.on_cycle_done = notify, on_cycle_done
        self.work, self.rest = work, rest
        self._lock = threading.Lock()
        self.phase, self.timer, self.started = None, None, 0.0
        self._gen = 0

    def running(self):
        with self._lock:
            return self.phase is not None

    def remaining_sec(self):
        with self._lock:
            if not self.phase:
                return 0
            length = self.work if self.phase == "work" else self.rest
            return max(0, int(round(length - (time.time() - self.started))))

    def start(self):
        with self._lock:
            if self.phase is not None:
                return False
            self._phase_locked("work")
        self.notify("🍅 Помодоро: 25 минут работы. Я напомню про перерыв.")
        return True

    def stop(self):
        with self._lock:
            was = self.phase is not None
            self._gen += 1
            t = self.timer
            self.phase, self.timer = None, None
        if t is not None:
            t.cancel()
        return was

    def _phase_locked(self, name):
        self._gen += 1
        gen = self._gen
        self.phase = name
        self.started = time.time()
        length = self.work if name == "work" else self.rest
        t = threading.Timer(length, self._finish, args=(name, gen))
        t.daemon = True
        self.timer = t
        t.start()

    def _finish(self, name, gen):
        with self._lock:
            if gen != self._gen:
                return
            if name == "work":
                self._phase_locked("rest")
                next_action = "rest"
            else:
                self._gen += 1
                self.phase, self.timer = None, None
                next_action = "done"
        if next_action == "rest":
            try:
                self.on_cycle_done()
            except Exception:
                pass
            self.notify("☕ Перерыв 5 минут. Встань, разомнись.")
        else:
            self.notify("Перерыв закончился. Готов к следующему циклу? Скажи «помодоро».")
