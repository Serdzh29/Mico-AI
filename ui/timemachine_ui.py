"""Окно «Машина времени рабочего дня»: локальная зашифрованная лента окон, папок и снимков дня."""
import os
import subprocess
import time
from datetime import datetime, timedelta

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                             QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import i18n
from data import timemachine as tm
from ui import appicon, theme
from ui.theme import FONT_FAMILY


class TimeMachineDialog(QDialog):
    """Интерактивный просмотр и восстановление моментов рабочего дня."""

    def __init__(self, store, cfg, recorder=None, parent=None):
        super().__init__(parent)
        self._store = store
        self._cfg = cfg
        self._recorder = recorder
        self._period = "today"   # today | yesterday | week

        self.setWindowTitle(i18n.t("Машина времени рабочего дня — Mico AI"))
        self.setWindowIcon(appicon.blob_icon())
        self.resize(780, 620)
        self.setMinimumSize(620, 480)

        self._build_ui()
        self._apply_style()
        self._refresh()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)

        # Заголовок + значок приватности
        top = QHBoxLayout()
        top.setSpacing(10)
        ic = QLabel()
        pm = appicon.blob_pixmap(28)
        if pm is not None:
            ic.setPixmap(pm)
        ic.setFixedSize(28, 28)
        top.addWidget(ic)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t = QLabel(i18n.t("Машина времени рабочего дня"))
        t.setObjectName("tmTitle")
        sub = QLabel(i18n.t("Локально и приватно · зашифровано на этом ПК · без записи видео"))
        sub.setObjectName("tmSub")
        title_col.addWidget(t)
        title_col.addWidget(sub)
        top.addLayout(title_col, 1)

        btn_snap = QPushButton(i18n.t("Сохранить снимок сейчас"))
        btn_snap.setObjectName("tmPrimary")
        btn_snap.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_snap.clicked.connect(self._snapshot_now)
        top.addWidget(btn_snap)
        lay.addLayout(top)

        # Панель фильтров: период + поиск
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self._period_btns = {}
        for key, lbl in (("today", "Сегодня"), ("yesterday", "Вчера"), ("week", "7 дней")):
            b = QPushButton(i18n.t(lbl))
            b.setObjectName("tmPill")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self._set_period(k))
            bar.addWidget(b)
            self._period_btns[key] = b

        self._search = QLineEdit()
        self._search.setObjectName("tmSearch")
        self._search.setPlaceholderText(i18n.t("Поиск по программам, вкладкам, документам и папкам…"))
        self._search.textChanged.connect(self._refresh)
        bar.addWidget(self._search, 1)
        lay.addLayout(bar)

        # Прокручиваемое содержимое
        self._scroll = QScrollArea()
        self._scroll.setObjectName("tmScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._body = QWidget()
        self._body.setObjectName("tmBody")
        self._body_lay = QVBoxLayout(self._body)
        self._body_lay.setContentsMargins(4, 4, 8, 8)
        self._body_lay.setSpacing(10)
        self._scroll.setWidget(self._body)
        lay.addWidget(self._scroll, 1)

        # Нижняя панель
        foot = QHBoxLayout()
        foot.setSpacing(10)
        self._status = QLabel("")
        self._status.setObjectName("tmSub")
        foot.addWidget(self._status, 1)

        btn_clear = QPushButton(i18n.t("Очистить снимки"))
        btn_clear.setObjectName("tmDanger")
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.clicked.connect(self._clear_snapshots)
        foot.addWidget(btn_clear)

        btn_close = QPushButton(i18n.t("Закрыть"))
        btn_close.setObjectName("tmBtn")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        foot.addWidget(btn_close)
        lay.addLayout(foot)

    def _apply_style(self):
        dark = theme.is_dark(self._cfg)
        p = theme.fluent(dark)
        accent = self._cfg.get("color", "#FFCFA3")
        ink = "#14161A" if QColor(accent).lightness() > 140 else "#FFFFFF"
        self.setStyleSheet(f"""
            QDialog, #tmBody {{
                background: {p['bg']};
                color: {p['text']};
                font-family: "{FONT_FAMILY}";
            }}
            #tmTitle {{ font-size: 18px; font-weight: 700; color: {p['text']}; }}
            #tmSub {{ font-size: 12px; color: {p['muted']}; }}
            #tmSec {{ font-size: 13px; font-weight: 700; color: {accent}; margin-top: 4px; }}
            #tmCard {{
                background: {p['card']};
                border: 1px solid {p['stroke']};
                border-radius: 14px;
            }}
            #tmCardTitle {{ font-size: 13.5px; font-weight: 700; color: {p['text']}; }}
            #tmCardDesc {{ font-size: 12px; color: {p['muted']}; }}
            #tmSearch {{
                background: {p['field']};
                color: {p['text']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 7px 12px;
                font-size: 13px;
            }}
            #tmSearch:focus {{ border: 1.5px solid {accent}; }}
            QPushButton#tmPill {{
                background: {p['card']};
                color: {p['muted']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 7px 14px;
                font-size: 12.5px;
                font-weight: 600;
            }}
            QPushButton#tmPill:checked {{
                background: {accent};
                color: {ink};
                border-color: {accent};
            }}
            QPushButton#tmPrimary {{
                background: {accent};
                color: {ink};
                border: none;
                border-radius: 10px;
                padding: 8px 14px;
                font-size: 12.5px;
                font-weight: 700;
            }}
            QPushButton#tmBtn, QPushButton#tmDanger {{
                background: {p['card']};
                color: {p['text']};
                border: 1px solid {p['stroke']};
                border-radius: 10px;
                padding: 7px 14px;
                font-size: 12.5px;
                font-weight: 600;
            }}
            QPushButton#tmBtn:hover {{ background: {p['hover']}; border-color: {accent}; }}
            QPushButton#tmDanger:hover {{ background: {p['hover']}; border-color: #FF7A8A; color: #FF7A8A; }}
            #tmScroll {{ background: transparent; }}
        """)

    def _set_period(self, key):
        self._period = key
        self._refresh()

    def _time_bounds(self):
        now = time.time()
        dt_now = datetime.fromtimestamp(now)
        today0 = dt_now.replace(hour=0, minute=0, second=0, microsecond=0)
        if self._period == "yesterday":
            d0 = today0 - timedelta(days=1)
            return d0.timestamp(), today0.timestamp()
        if self._period == "week":
            return now - 7 * 86400, now
        return today0.timestamp(), now

    def _clear_body(self):
        while self._body_lay.count():
            it = self._body_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.deleteLater()

    def _refresh(self):
        for k, b in self._period_btns.items():
            b.setChecked(k == self._period)
        self._clear_body()

        t0, t1 = self._time_bounds()
        q = self._search.text().strip()
        snaps = self._store.workday_snapshots_between(t0, t1)

        # 1. Снимки рабочего стола (моменты для восстановления)
        if not q:
            sec1 = QLabel(i18n.t("Снимки рабочего стола") + f" ({len(snaps)})")
            sec1.setObjectName("tmSec")
            self._body_lay.addWidget(sec1)
            if not snaps:
                empty = QLabel(i18n.t("За этот период снимков пока нет. Нажми «Сохранить снимок сейчас» или просто работай — Mico сохранит их автоматически."))
                empty.setObjectName("tmCardDesc")
                empty.setWordWrap(True)
                self._body_lay.addWidget(empty)
            else:
                for sn in reversed(snaps[-12:]):
                    self._body_lay.addWidget(self._make_snapshot_card(sn))

        # 2. Поиск или лента активности
        if q:
            hits = tm.search_timeline(self._store, q, t0=t0, t1=t1, limit=25)
            sec2 = QLabel(i18n.t("Найдено в истории") + f" ({len(hits)})")
            sec2.setObjectName("tmSec")
            self._body_lay.addWidget(sec2)
            if not hits:
                lbl = QLabel(i18n.t("Ничего не нашлось по этому запросу."))
                lbl.setObjectName("tmCardDesc")
                self._body_lay.addWidget(lbl)
            else:
                for h in hits:
                    self._body_lay.addWidget(self._make_entry_card(
                        tm._fmt_day_time(h["ts"]), h["app"], h["title"],
                        folder=h.get("folder", ""), exe=h.get("exe", ""),
                    ))
        else:
            events = self._store.between(t0, t1)
            sec2 = QLabel(i18n.t("Лента окон и документов"))
            sec2.setObjectName("tmSec")
            self._body_lay.addWidget(sec2)
            # Группируем подряд идущие одинаковые (app, title)
            grouped = []
            for s, e, proc, title in reversed(events):
                if not proc or title == "[скрыто]":
                    continue
                lbl = tm.app_label(proc)
                dur = max(0, e - s)
                if grouped and grouped[-1]["app"] == lbl and grouped[-1]["title"] == title:
                    grouped[-1]["dur"] += dur
                else:
                    grouped.append({"ts": e, "app": lbl, "title": title, "dur": dur})
                if len(grouped) >= 30:
                    break
            if not grouped:
                lbl = QLabel(i18n.t("Пока нет записей активности за выбранный период."))
                lbl.setObjectName("tmCardDesc")
                self._body_lay.addWidget(lbl)
            else:
                for g in grouped:
                    desc = f"{g['title']}  ·  {tm._fmt_mins(g['dur'])}" if g["dur"] >= 60 else g["title"]
                    self._body_lay.addWidget(self._make_entry_card(tm._fmt_day_time(g["ts"]), g["app"], desc))

        self._body_lay.addStretch(1)
        self._status.setText(i18n.t("Снимков за период: ") + str(len(snaps)))

    def _make_snapshot_card(self, snap):
        card = QFrame()
        card.setObjectName("tmCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 11, 14, 11)
        row.setSpacing(10)

        col = QVBoxLayout()
        col.setSpacing(3)
        head = QLabel(f"🕰 {tm._fmt_day_time(snap['ts'])}  ·  {len(snap['windows'])} окон")
        head.setObjectName("tmCardTitle")
        apps = []
        for w in snap["windows"]:
            a = w.get("app") or tm.app_label(w.get("proc"))
            if a not in apps:
                apps.append(a)
        desc = QLabel(" · ".join(apps[:7]) + (f" +{len(apps) - 7}" if len(apps) > 7 else ""))
        desc.setObjectName("tmCardDesc")
        desc.setWordWrap(True)
        col.addWidget(head)
        col.addWidget(desc)
        row.addLayout(col, 1)

        btn = QPushButton(i18n.t("Восстановить"))
        btn.setObjectName("tmBtn")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(lambda _=False, s=snap: self._restore(s))
        row.addWidget(btn)
        return card

    def _make_entry_card(self, time_txt, app_name, detail, folder="", exe=""):
        card = QFrame()
        card.setObjectName("tmCard")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 9, 14, 9)
        row.setSpacing(10)

        col = QVBoxLayout()
        col.setSpacing(2)
        head = QLabel(f"{time_txt}  ·  {app_name}")
        head.setObjectName("tmCardTitle")
        desc = QLabel((detail or "")[:160] + (f"\n📁 {folder}" if folder else ""))
        desc.setObjectName("tmCardDesc")
        desc.setWordWrap(True)
        col.addWidget(head)
        col.addWidget(desc)
        row.addLayout(col, 1)

        if folder and os.path.isdir(folder):
            btn = QPushButton(i18n.t("Открыть папку"))
            btn.setObjectName("tmBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, p=folder: self._open_target(folder=p))
            row.addWidget(btn)
        elif exe and tm.is_safe_to_launch(exe):
            btn = QPushButton(i18n.t("Открыть"))
            btn.setObjectName("tmBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, p=exe: self._open_target(exe=p))
            row.addWidget(btn)
        return card

    def _open_target(self, folder="", exe=""):
        try:
            if folder and os.path.isdir(folder):
                os.startfile(folder)
            elif exe and tm.is_safe_to_launch(exe):
                subprocess.Popen([exe], close_fds=True)
        except Exception:
            pass

    def _restore(self, snap):
        ok, msg = tm.restore_snapshot(snap)
        self._status.setText(msg)

    def _snapshot_now(self):
        if self._recorder is not None:
            snap = self._recorder.take_snapshot(force=True)
        else:
            wins = tm.capture_workspace(self._cfg)
            snap = {"ts": int(time.time()), "windows": wins} if wins else None
            if snap:
                self._store.add_workday_snapshot(snap["ts"], snap["windows"])
        if snap:
            self._status.setText(i18n.t("Снимок рабочего стола сохранён ✓"))
            self._refresh()
        else:
            self._status.setText(i18n.t("Сейчас нет открытых пользовательских окон для снимка."))

    def _clear_snapshots(self):
        ans = QMessageBox.question(
            self, i18n.t("Машина времени"),
            i18n.t("Удалить все сохранённые снимки рабочего дня?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._store.clear_workday_snapshots()
            self._refresh()
            self._status.setText(i18n.t("Снимки рабочего дня очищены."))
