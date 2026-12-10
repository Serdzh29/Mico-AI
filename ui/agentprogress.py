"""Компактная карточка агентной задачи в чате Mico с живыми иконками шагов и таймером подтверждения."""
from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
                             QPushButton, QScrollArea, QWidget, QSizePolicy)


class _StepBadge(QWidget):
    """Векторный значок статуса шага: плавно вращающаяся дуга для running, галочка/крестик/часы для остальных."""

    def __init__(self, state, color, parent=None):
        super().__init__(parent)
        self._state = state
        self._color = QColor(color)
        self._angle = 0.0
        self.setFixedSize(16, 16)
        self._timer = None
        if state == "running":
            self._timer = QTimer(self)
            self._timer.setInterval(33)
            self._timer.timeout.connect(self._spin)
            self._timer.start()

    def _spin(self):
        self._angle = (self._angle + 18.0) % 360.0
        self.update()

    def hideEvent(self, e):
        if self._timer is not None:
            self._timer.stop()
        super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(self._color, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self._state == "running":
            r = QRectF(2.5, 2.5, 11.0, 11.0)
            p.drawArc(r, int(-self._angle * 16), 240 * 16)
        elif self._state == "done":
            p.drawLine(QPointF(3.2, 8.4), QPointF(6.6, 11.8))
            p.drawLine(QPointF(6.6, 11.8), QPointF(12.8, 4.6))
        elif self._state == "failed":
            p.drawLine(QPointF(4.2, 4.2), QPointF(11.8, 11.8))
            p.drawLine(QPointF(11.8, 4.2), QPointF(4.2, 11.8))
        elif self._state == "waiting":
            p.drawEllipse(QRectF(2.5, 2.5, 11.0, 11.0))
            p.drawLine(QPointF(8.0, 5.0), QPointF(8.0, 8.2))
            p.drawLine(QPointF(8.0, 8.2), QPointF(10.5, 9.5))
        else:
            p.drawLine(QPointF(4.0, 8.0), QPointF(12.0, 8.0))
        p.end()


class AgentProgressCard(QFrame):
    decision_requested = pyqtSignal(str)  # «да» / «нет» отправляется штатным маршрутом чата

    def __init__(self, accent="#FFCFA3", dark=True, parent=None):
        super().__init__(parent)
        self.setObjectName("agentProgressCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.setMinimumWidth(0)
        self.accent = str(accent or "#FFCFA3")
        self.dark = bool(dark)
        self._steps = []
        self._task_id = None
        self._full_title = "Mico Agent"
        self._ttl_left = 0
        self._ttl_timer = QTimer(self)
        self._ttl_timer.setInterval(1000)
        self._ttl_timer.timeout.connect(self._tick_ttl)
        self.setStyleSheet(self._qss())

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(10)
        self.title = QLabel(self._full_title)
        self.title.setObjectName("agentTitle")
        self.title.setMinimumWidth(0)
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.title.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status = QLabel("Подготовка")
        self.status.setObjectName("agentStatus")
        self.status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.status.setMaximumWidth(154)
        self.status.setMinimumWidth(0)
        self.status.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        header.addWidget(self.title, 1)
        header.addWidget(self.status, 0)
        root.addLayout(header)

        self.progress = QProgressBar()
        self.progress.setObjectName("agentProgress")
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        root.addWidget(self.progress)

        self.progress_caption = QLabel("0 шагов выполнено")
        self.progress_caption.setObjectName("agentStepMuted")
        self.progress_caption.setMinimumWidth(0)
        root.addWidget(self.progress_caption)

        self.message = QLabel("Агент принимает задачу…")
        self.message.setObjectName("agentMessage")
        self.message.setWordWrap(True)
        self.message.setMinimumWidth(0)
        self.message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        root.addWidget(self.message)

        # История шагов прокручивается внутри карточки: кнопки подтверждения остаются внизу и доступны.
        self.steps_scroll = QScrollArea()
        self.steps_scroll.setObjectName("agentStepsScroll")
        self.steps_scroll.setWidgetResizable(True)
        self.steps_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.steps_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.steps_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.steps_scroll.setMaximumHeight(176)
        self.steps_scroll.setMinimumHeight(0)
        self.steps_scroll.setMinimumWidth(0)
        self.steps_widget = QWidget()
        self.steps_widget.setObjectName("agentStepsWidget")
        self.steps_widget.setMinimumWidth(0)
        self.steps_host = QVBoxLayout(self.steps_widget)
        self.steps_host.setContentsMargins(2, 6, 4, 6)
        self.steps_host.setSpacing(8)
        self.steps_scroll.setWidget(self.steps_widget)
        root.addWidget(self.steps_scroll)

        self.footer = QLabel("Изменяющие действия требуют подтверждения.")
        self.footer.setObjectName("agentFooter")
        self.footer.setWordWrap(True)
        self.footer.setMinimumWidth(0)
        root.addWidget(self.footer)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        self.approve_button = QPushButton("Разрешить действие")
        self.approve_button.setObjectName("agentApprove")
        self.approve_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.approve_button.setVisible(False)
        self.approve_button.clicked.connect(self._approve_pending)
        self.decline_button = QPushButton("Отклонить")
        self.decline_button.setObjectName("agentDecline")
        self.decline_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.decline_button.setVisible(False)
        self.decline_button.clicked.connect(self._decline_pending)
        actions.addWidget(self.approve_button)
        actions.addWidget(self.decline_button)
        root.addLayout(actions)

    def _qss(self):
        bg = "#202020" if self.dark else "#ffffff"
        edge = "#3a3a3a" if self.dark else "#e5e5e5"
        ink = "#f2f2f2" if self.dark else "#1a1a1a"
        muted = "#a6a6a6" if self.dark else "#5d5d5d"
        from ui import theme
        on = theme.on_accent(self.accent)
        return f"""
            QFrame#agentProgressCard {{ background:{bg}; border:1px solid {edge}; border-radius:14px; }}
            QLabel {{ background:transparent; color:{ink}; }}
            QLabel#agentTitle {{ font-size:13px; font-weight:700; }}
            QLabel#agentStatus {{ color:{self.accent}; font-size:11px; font-weight:650; }}
            QLabel#agentMessage {{ font-size:12px; }}
            QLabel#agentFooter {{ color:{muted}; font-size:10px; }}
            QLabel#agentStep {{ font-size:11px; color:{ink}; }}
            QLabel#agentStepMuted {{ font-size:10px; color:{muted}; }}
            QScrollArea#agentStepsScroll {{ background:transparent; border:none; }}
            QScrollArea#agentStepsScroll QWidget#agentStepsWidget {{ background:transparent; }}
            QScrollBar:vertical {{ background:transparent; width:5px; margin:0; }}
            QScrollBar::handle:vertical {{ background:{edge}; border-radius:2px; min-height:20px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
            QProgressBar#agentProgress {{ background:{edge}; border:0; border-radius:3px; }}
            QProgressBar#agentProgress::chunk {{ background:{self.accent}; border-radius:3px; }}
            QPushButton#agentApprove {{ background:{self.accent}; color:{on}; border:1px solid {self.accent};
                border-radius:9px; padding:6px 12px; font-size:11px; font-weight:650; }}
            QPushButton#agentApprove:hover {{ border-color:{ink}; }}
            QPushButton#agentDecline {{ background:transparent; color:{ink}; border:1px solid {edge};
                border-radius:9px; padding:6px 12px; font-size:11px; }}
            QPushButton#agentDecline:hover {{ border-color:{self.accent}; }}
            QPushButton:disabled {{ color:{muted}; }}
        """

    def apply_event(self, event):
        event = dict(event or {})
        kind = event.get("type", "")
        if kind == "task_started":
            self._task_id = event.get("task_id")
            self._steps.clear()
            self._full_title = ("Задача: " + str(event.get("task_title") or "агента"))[:180]
            self._update_title()
            self.status.setText("Выполняется")
            self._show_decisions(False)
            self._render_steps()
        elif self._task_id and event.get("task_id") not in (None, self._task_id):
            return

        tool = str(event.get("tool") or "действие")
        message = str(event.get("message") or "")
        if message:
            self.message.setText(message[:360])

        if kind in ("step_started", "step_waiting"):
            self.status.setText("Ждёт подтверждения" if kind == "step_waiting" else "Выполняет шаг")
            self._set_step(tool, "waiting" if kind == "step_waiting" else "running", event.get("args"))
        elif kind == "step_completed":
            self._set_step(tool, "done", None, event.get("verification"), event.get("verification_detail"),
                           event.get("result"))
        elif kind == "step_failed":
            self._set_step(tool, "failed", None, "failed", message, event.get("result"))
        elif kind == "step_cancelled":
            self._set_step(tool, "cancelled", None, "reported", message)

        if kind == "task_waiting":
            self.status.setText("Ждёт подтверждения")
            self._ttl_left = 60 if str(tool).startswith(("win_", "web_")) else 30
            self.footer.setText(f"Проверь действие ({self._ttl_left} с). Его можно разрешить или отклонить прямо здесь.")
            self._show_decisions(True)
            self._ttl_timer.start()
        elif kind == "task_resumed":
            self._ttl_timer.stop()
            self.status.setText("Продолжается")
            self.footer.setText("Подтверждение получено. Агент продолжает выполнять оставшиеся шаги.")
            self._show_decisions(False)
        elif kind == "task_finished":
            self._ttl_timer.stop()
            state = event.get("status")
            self.status.setText({"finished": "Завершено", "partial": "Частично выполнено",
                                 "cancelled": "Отменено", "failed": "Ошибка"}.get(state, "Завершено"))
            self._show_decisions(False)
            self.footer.setText("«Проверено» означает независимую проверку состояния; «Ответ инструмента» означает, что подтверждён только ответ команды.")
        elif kind == "task_started":
            self._ttl_timer.stop()
            self.status.setText("Выполняется")
            self.footer.setText("Изменяющие действия выполняются только после подтверждения.")
        elif kind == "agent_thinking":
            if self.status.text() not in ("Ждёт подтверждения", "Отменено", "Завершено", "Ошибка"):
                self.status.setText("Планирует шаг")
        self._update_progress()

    def _tick_ttl(self):
        if self._ttl_left <= 1:
            self.expire_pending()
            return
        self._ttl_left -= 1
        self.footer.setText(f"Проверь действие (осталось {self._ttl_left} с). Его можно разрешить или отклонить прямо здесь.")

    def expire_pending(self):
        self._ttl_timer.stop()
        if self.approve_button.isVisible():
            self._show_decisions(False)
            self.status.setText("Истекло время")
            self.footer.setText("Время ожидания подтверждения истекло. Действие не выполнялось.")
            self._update_progress()

    def hideEvent(self, e):
        self._ttl_timer.stop()
        super().hideEvent(e)

    def _update_title(self):
        width = max(90, self.width() - 190)
        self.title.setText(QFontMetrics(self.title.font()).elidedText(
            self._full_title, Qt.TextElideMode.ElideRight, width))
        self.title.setToolTip(self._full_title)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_title()

    def _show_decisions(self, visible):
        self.approve_button.setVisible(bool(visible))
        self.decline_button.setVisible(bool(visible))
        self.approve_button.setEnabled(True)
        self.decline_button.setEnabled(True)

    def _send_decision(self, answer):
        if not (self.approve_button.isVisible() or self.decline_button.isVisible()):
            return
        self._ttl_timer.stop()
        self.approve_button.setEnabled(False)
        self.decline_button.setEnabled(False)
        self.status.setText("Отправляю решение…")
        self.footer.setText("Передаю ответ Mico. Карточка обновится, когда агент продолжит работу.")
        self.decision_requested.emit(answer)

    def _approve_pending(self):
        self._send_decision("да")

    def _decline_pending(self):
        self._send_decision("нет")

    def _set_step(self, tool, state, args=None, verification=None, detail=None, result=None):
        item = next((s for s in reversed(self._steps)
                     if s["tool"] == tool and s["state"] in ("running", "waiting")), None)
        if item is None:
            item = {"tool": tool, "state": state, "verification": verification,
                    "detail": detail, "result": result, "args": args}
            self._steps.append(item)
        else:
            item.update(state=state, verification=verification, detail=detail,
                        result=result, args=args or item.get("args"))
        self._render_steps()

    def _render_steps(self):
        while self.steps_host.count():
            item = self.steps_host.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for step in self._steps:
            color = {"done": "#35b779", "running": self.accent, "waiting": "#e0a13c",
                     "failed": "#e36b73", "cancelled": "#88838f"}.get(step["state"], self.accent)
            wrap = QWidget()
            wrap.setMinimumWidth(0)
            block = QVBoxLayout(wrap)
            block.setContentsMargins(0, 0, 0, 0)
            block.setSpacing(2)
            row_widget = QWidget()
            row_widget.setMinimumWidth(0)
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(7)
            badge = _StepBadge(step["state"], color)
            label = QLabel(self._pretty_tool(step["tool"]))
            label.setObjectName("agentStep")
            label.setWordWrap(True)
            label.setMinimumWidth(0)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(label, 1)
            block.addWidget(row_widget)
            verification = step.get("verification")
            if verification:
                status = {"verified": "Проверено", "reported": "Ответ инструмента",
                          "failed": "Не подтверждено"}.get(verification, "")
                if status:
                    verify = QLabel(status)
                    verify.setObjectName("agentStepMuted")
                    verify.setWordWrap(True)
                    verify.setMinimumWidth(0)
                    block.addWidget(verify)
            preview = step.get("result") or step.get("detail")
            if preview and step["state"] in ("done", "failed"):
                sub = QLabel(" ".join(str(preview).split())[:220])
                sub.setObjectName("agentStepMuted")
                sub.setWordWrap(True)
                sub.setMinimumWidth(0)
                block.addWidget(sub)
            self.steps_host.addWidget(wrap)
        self.steps_widget.adjustSize()
        want_h = min(176, max(0, self.steps_widget.sizeHint().height() + 8)) if self._steps else 0
        self.steps_scroll.setFixedHeight(want_h)

    @staticmethod
    def _pretty_tool(tool):
        known = {
            "open_app": "Открываю приложение", "open_file": "Открываю файл",
            "open_url": "Открываю сайт", "open_settings": "Открываю настройки",
            "set_volume": "Меняю громкость", "set_brightness": "Меняю яркость",
            "set_theme": "Меняю тему Windows", "focus_window": "Переключаю окно",
            "close_window": "Закрываю окно", "window_state": "Меняю состояние окна",
            "fullscreen": "Переключаю полный экран", "media": "Управляю воспроизведением",
            "player": "Управляю видеоплеером", "video_open": "Открываю видео",
            "video_vote": "Оцениваю видео", "video_subscribe": "Подписываюсь на канал",
            "video_close": "Закрываю видео", "search_files": "Ищу файлы",
            "run_powershell": "Выполняю команду PowerShell",
            # Windows-MCP
            "win_App": "Открываю приложение в Windows", "win_Click": "Нажимаю элемент Windows",
            "win_Type": "Ввожу текст в Windows", "win_Shortcut": "Нажимаю сочетание клавиш",
            "win_Scroll": "Прокручиваю окно", "win_Move": "Навожу курсор",
            "win_Snapshot": "Читаю дерево элементов окна", "win_Screenshot": "Делаю снимок окна",
            "win_PowerShell": "Выполняю команду PowerShell", "win_FileSystem": "Работаю с файлами",
            "win_Registry": "Работаю с реестром Windows", "win_Process": "Проверяю процессы",
            "win_Clipboard": "Работаю с буфером обмена", "win_Wait": "Жду",
            "win_WaitFor": "Жду элемент на экране", "win_Scrape": "Читаю веб-страницу",
            # Playwright MCP
            "web_browser_navigate": "Открываю страницу в Edge",
            "web_browser_navigate_back": "Возвращаюсь назад в браузере",
            "web_browser_snapshot": "Читаю структуру страницы",
            "web_browser_take_screenshot": "Делаю снимок страницы",
            "web_browser_click": "Нажимаю элемент на странице",
            "web_browser_type": "Ввожу текст в поле страницы",
            "web_browser_fill_form": "Заполняю форму на странице",
            "web_browser_select_option": "Выбираю вариант из списка",
            "web_browser_press_key": "Нажимаю клавишу в браузере",
            "web_browser_tabs": "Работаю с вкладками браузера",
            "web_browser_wait_for": "Жду загрузку элемента",
            "web_browser_find": "Ищу текст на странице",
            # Совместимость со старыми тестами
            "web_open": "Открываю страницу в браузере", "web_click": "Нажимаю элемент страницы",
            "web_type": "Ввожу текст в браузере", "web_search": "Ищу в интернете",
            "win_click": "Нажимаю элемент Windows", "win_type": "Ввожу текст в Windows",
            "win_hotkey": "Нажимаю сочетание клавиш", "win_read": "Читаю содержимое окна",
        }
        return known.get(str(tool), str(tool).replace("_", " ").capitalize())

    def _update_progress(self):
        """Показываем живой статус, не выдавая лимит шагов за размер плана."""
        done = sum(1 for step in self._steps if step["state"] == "done")
        active = sum(1 for step in self._steps if step["state"] in ("running", "waiting"))
        status = self.status.text()
        if status in ("Выполняется", "Планирует шаг", "Продолжается", "Выполняет шаг",
                      "Ждёт подтверждения", "Отправляю решение…"):
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(100 if status == "Завершено" else 0)
        if status == "Завершено":
            caption = f"Задача завершена · {done} шагов выполнено" if done else "Задача завершена без действий"
        elif status == "Частично выполнено":
            caption = f"Частично выполнено · {done} шагов завершено"
        elif status in ("Отменено", "Истекло время"):
            caption = f"{status} · {done} шагов выполнено до остановки"
        elif status == "Ошибка":
            caption = f"Ошибка · {done} шагов выполнено до сбоя"
        elif status == "Ждёт подтверждения":
            caption = f"{done} шагов выполнено · требуется подтверждение"
        else:
            suffix = f" · {active} выполняется" if active else ""
            caption = f"{done} шагов выполнено{suffix}"
        self.progress_caption.setText(caption)


class ConfirmBar(QFrame):
    """Закреплённая панель подтверждения прямо над полем ввода чата.
    Не уезжает вверх при появлении новых сообщений и работает для любых подтверждений (агент, мессенджеры, питание)."""
    decision_requested = pyqtSignal(str)  # «да» или «нет»

    def __init__(self, accent="#FFCFA3", dark=True, parent=None):
        super().__init__(parent)
        self.setObjectName("confirmBar")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self.setMinimumWidth(0)
        self.accent = str(accent or "#FFCFA3")
        self.dark = bool(dark)
        self._ttl_left = 0
        self._ttl_timer = QTimer(self)
        self._ttl_timer.setInterval(1000)
        self._ttl_timer.timeout.connect(self._tick)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 9, 12, 9)
        root.setSpacing(7)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.prompt_label = QLabel("Разрешить действие?")
        self.prompt_label.setObjectName("confirmPrompt")
        self.prompt_label.setWordWrap(True)
        self.prompt_label.setMinimumWidth(0)
        self.prompt_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.ttl_label = QLabel("")
        self.ttl_label.setObjectName("confirmTtl")
        self.ttl_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        top.addWidget(self.prompt_label, 1)
        top.addWidget(self.ttl_label, 0)
        root.addLayout(top)

        btns = QHBoxLayout()
        btns.setContentsMargins(0, 0, 0, 0)
        btns.setSpacing(8)
        self.approve_btn = QPushButton("✓ Разрешить")
        self.approve_btn.setObjectName("confirmApprove")
        self.approve_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.approve_btn.clicked.connect(lambda: self._decide("да"))
        self.decline_btn = QPushButton("✕ Отклонить")
        self.decline_btn.setObjectName("confirmDecline")
        self.decline_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.decline_btn.clicked.connect(lambda: self._decide("нет"))
        btns.addWidget(self.approve_btn, 1)
        btns.addWidget(self.decline_btn, 1)
        root.addLayout(btns)

        self.setStyleSheet(self._qss())
        self.setVisible(False)

    def _qss(self):
        bg = "rgba(42, 42, 46, 0.96)" if self.dark else "rgba(255, 255, 255, 0.98)"
        edge = "rgba(255, 255, 255, 0.14)" if self.dark else "rgba(0, 0, 0, 0.12)"
        ink = "#f5f5f5" if self.dark else "#1a1a1a"
        muted = "#a8a8b2" if self.dark else "#666670"
        from ui import theme
        on = theme.on_accent(self.accent)
        return f"""
            QFrame#confirmBar {{ background:{bg}; border:1px solid {self.accent}; border-radius:14px; }}
            QLabel#confirmPrompt {{ background:transparent; color:{ink}; font-size:12px; font-weight:600; }}
            QLabel#confirmTtl {{ background:transparent; color:{muted}; font-size:11px; font-weight:500; }}
            QPushButton#confirmApprove {{ background:{self.accent}; color:{on}; border:1px solid {self.accent};
                border-radius:10px; padding:7px 12px; font-size:12px; font-weight:700; }}
            QPushButton#confirmApprove:hover {{ border-color:{ink}; }}
            QPushButton#confirmDecline {{ background:transparent; color:{ink}; border:1px solid {edge};
                border-radius:10px; padding:7px 12px; font-size:12px; font-weight:600; }}
            QPushButton#confirmDecline:hover {{ border-color:{self.accent}; }}
            QPushButton:disabled {{ color:{muted}; }}
        """

    def set_theme(self, accent, dark):
        self.accent = str(accent or "#FFCFA3")
        self.dark = bool(dark)
        self.setStyleSheet(self._qss())

    @staticmethod
    def _clean_prompt(text):
        t = " ".join(str(text or "").split())
        if "Сделаю так:" in t:
            t = t.split("Сделаю так:", 1)[1].strip()
        for tail in ("Скажи «да» или «нет».", "Скажи «да» или «нет»"):
            if t.endswith(tail):
                t = t[:-len(tail)].strip()
        t = t.rstrip(".")
        if not t:
            return "Разрешить действие?"
        return (t[:1].upper() + t[1:])[:180]

    def show_prompt(self, text="", ttl=60):
        self.prompt_label.setText(self._clean_prompt(text))
        self._ttl_left = max(1, int(ttl or 60))
        self.ttl_label.setText(f"{self._ttl_left} с")
        self.approve_btn.setEnabled(True)
        self.decline_btn.setEnabled(True)
        self.setVisible(True)
        self._ttl_timer.start()

    def hide_prompt(self):
        self._ttl_timer.stop()
        self._ttl_left = 0
        self.setVisible(False)

    def sync_from_commands(self):
        """Синхронизирует панель с win.commands._PENDING (агент, прямые команды, мессенджеры, питание)."""
        try:
            from win import commands
            info = commands.pending_info()
        except Exception:
            info = None
        if info is None:
            if self.isVisible():
                self.hide_prompt()
            return
        text, left = info
        self.show_prompt(text, left)

    def _tick(self):
        if self._ttl_left <= 1:
            self.hide_prompt()
            return
        self._ttl_left -= 1
        self.ttl_label.setText(f"{self._ttl_left} с")

    def _decide(self, answer):
        if not self.isVisible():
            return
        self.approve_btn.setEnabled(False)
        self.decline_btn.setEnabled(False)
        self.hide_prompt()
        self.decision_requested.emit(answer)

    def hideEvent(self, e):
        self._ttl_timer.stop()
        super().hideEvent(e)
