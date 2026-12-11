"""Шифрованное локальное хранилище таймлайна (SQLite + Fernet, ключ под защитой DPAPI)."""
import json, os, sqlite3, threading, time
from cryptography.fernet import Fernet

APPDIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Mico")
os.makedirs(APPDIR, exist_ok=True)

try:
    import win32crypt
except ImportError:  # запуск не на Windows (только для разработки)
    win32crypt = None


def _load_key() -> bytes:
    path = os.path.join(APPDIR, "key.bin")
    if os.path.exists(path):
        with open(path, "rb") as f:
            raw = f.read()
        return win32crypt.CryptUnprotectData(raw, None, None, None, 0)[1] if win32crypt else raw
    key = Fernet.generate_key()
    blob = win32crypt.CryptProtectData(key, "Mico", None, None, None, 0) if win32crypt else key
    with open(path, "wb") as f:
        f.write(blob)
    return key


class Store:
    def __init__(self):
        self.f = Fernet(_load_key())
        self.lock = threading.Lock()
        self.db = sqlite3.connect(os.path.join(APPDIR, "timeline.db"), check_same_thread=False)
        try:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")
            self.db.execute("PRAGMA busy_timeout=5000")
        except sqlite3.OperationalError:
            pass
        self.db.execute("CREATE TABLE IF NOT EXISTS events(start INTEGER, end INTEGER, process BLOB, title BLOB)")
        self.db.execute("CREATE INDEX IF NOT EXISTS i_start ON events(start)")
        self.db.execute("CREATE TABLE IF NOT EXISTS actions(ts INTEGER, text BLOB)")   # что просил пользователь
        self.db.execute("CREATE TABLE IF NOT EXISTS fixes(k TEXT PRIMARY KEY, typo BLOB, fix BLOB)")  # опечатки
        self.db.execute("CREATE TABLE IF NOT EXISTS words(k TEXT PRIMARY KEY, w BLOB)")             # свой словарь
        self.db.execute("CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY, due INTEGER, text BLOB)")
        try:                                                    # миграция: правило повтора (старые базы)
            self.db.execute("ALTER TABLE reminders ADD COLUMN rule TEXT")
        except sqlite3.OperationalError:
            pass
        self.db.execute("DROP TABLE IF EXISTS feedback")                 # отзывы и идеи убраны: старую таблицу чистим
        self.db.execute("CREATE TABLE IF NOT EXISTS notes(ts INTEGER, text BLOB)")
        self.db.execute("CREATE TABLE IF NOT EXISTS clips(ts INTEGER, text BLOB)")      # история копирования (бета)
        self.db.execute("CREATE TABLE IF NOT EXISTS chat(ts INTEGER, role TEXT, text BLOB)")  # журнал разговора
        self.db.execute("CREATE INDEX IF NOT EXISTS i_chat ON chat(ts)")
        self.db.execute("CREATE TABLE IF NOT EXISTS day_summary(day TEXT PRIMARY KEY, text BLOB, ts INTEGER)")  # пересказ дня
        self.db.execute("CREATE TABLE IF NOT EXISTS convs(id INTEGER PRIMARY KEY AUTOINCREMENT, title BLOB, summary BLOB, updated INTEGER)")
        self.db.execute("CREATE TABLE IF NOT EXISTS conv_msgs(id INTEGER PRIMARY KEY AUTOINCREMENT, conv INTEGER, ts INTEGER, role TEXT, text BLOB)")
        self.db.execute("CREATE INDEX IF NOT EXISTS i_conv ON conv_msgs(conv, ts)")   # чаты: недавние разговоры с Mico AI
        self.db.execute("CREATE TABLE IF NOT EXISTS index_items(k TEXT PRIMARY KEY, kind TEXT, name BLOB, path BLOB, mtime INTEGER, size INTEGER)")
        self.db.execute("CREATE TABLE IF NOT EXISTS profile(k TEXT PRIMARY KEY, body BLOB)")          # портрет: факты о привычках
        self.db.execute("CREATE TABLE IF NOT EXISTS mico_actions(ts INTEGER, text BLOB)")              # что сделал сам Mico AI
        self.db.execute("CREATE TABLE IF NOT EXISTS calendar(id INTEGER PRIMARY KEY AUTOINCREMENT, due INTEGER, text BLOB, rid TEXT)")  # календарь
        self.db.execute("CREATE INDEX IF NOT EXISTS i_due ON calendar(due)")
        self.db.execute("CREATE TABLE IF NOT EXISTS screen(ts INTEGER, app BLOB, title BLOB, text BLOB)")  # память экрана
        self.db.execute("CREATE INDEX IF NOT EXISTS i_screen ON screen(ts)")
        self.db.execute("CREATE TABLE IF NOT EXISTS fchunks(fkey TEXT, mtime INTEGER, n INTEGER, path BLOB, text BLOB)")
        self.db.execute("CREATE INDEX IF NOT EXISTS i_fkey ON fchunks(fkey)")  # индекс своих файлов
        self.db.execute("CREATE TABLE IF NOT EXISTS workday_snapshots(ts INTEGER, payload BLOB)")
        self.db.execute("CREATE INDEX IF NOT EXISTS i_ws_ts ON workday_snapshots(ts)")  # Машина времени рабочего дня
        self.db.commit()

    def _enc(self, s: str) -> bytes:
        return self.f.encrypt(str(s if s is not None else "").encode())

    def _dec(self, blob, default=""):
        if blob is None:
            return default
        try:
            return self.f.decrypt(blob).decode()
        except Exception:
            return default

    def add(self, start, end, process, title):
        with self.lock:
            self.db.execute("INSERT INTO events VALUES(?,?,?,?)",
                            (int(start), int(end), self._enc(process), self._enc(title)))
            self.db.commit()

    def between(self, t0, t1):
        with self.lock:
            rows = self.db.execute(
                "SELECT start,end,process,title FROM events WHERE end>=? AND start<=? ORDER BY start",
                (int(t0), int(t1))).fetchall()
        return [(s, e, self.f.decrypt(p).decode(), self.f.decrypt(t).decode()) for s, e, p, t in rows]

    @staticmethod
    def _key(s):
        import hashlib
        return hashlib.sha256(s.encode()).hexdigest()

    def save_fix(self, typo, fix):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO fixes VALUES(?,?,?)",
                            (self._key(typo), self._enc(typo), self._enc(fix)))
            self.db.commit()

    def load_fixes(self):
        with self.lock:
            rows = self.db.execute("SELECT typo, fix FROM fixes").fetchall()
        return {self.f.decrypt(a).decode(): self.f.decrypt(b).decode() for a, b in rows}

    def save_word(self, w):
        with self.lock:
            self.db.execute("INSERT OR IGNORE INTO words VALUES(?,?)", (self._key(w), self._enc(w)))
            self.db.commit()

    def load_words(self):
        with self.lock:
            rows = self.db.execute("SELECT w FROM words").fetchall()
        return [self.f.decrypt(r[0]).decode() for r in rows]

    def add_note(self, ts, text):
        with self.lock:
            self.db.execute("INSERT INTO notes VALUES(?,?)", (int(ts), self._enc(text)))
            self.db.commit()

    def list_notes(self, limit=200):
        with self.lock:
            rows = self.db.execute("SELECT ts, text FROM notes ORDER BY ts DESC LIMIT ?", (int(limit),)).fetchall()
        return [{"ts": ts, "text": self.f.decrypt(t).decode()} for ts, t in reversed(rows)]

    def add_chat(self, ts, role, text):
        """Реплика разговора: role — 'user' (ты) или 'mico'. Текст шифруется, как и остальной журнал."""
        with self.lock:
            self.db.execute("INSERT INTO chat VALUES(?,?,?)", (int(ts), str(role), self._enc(text[:2000])))
            self.db.commit()

    # ---- чаты: отдельные разговоры (недавние чаты, поиск, сводка для памяти) ----
    def conv_new(self, title, ts):
        with self.lock:
            cur = self.db.execute("INSERT INTO convs(title, summary, updated) VALUES(?,?,?)",
                                  (self._enc(title[:60]), self._enc(""), int(ts)))
            self.db.commit()
            return cur.lastrowid

    def conv_add_msg(self, conv, ts, role, text):
        with self.lock:
            cur = self.db.execute("INSERT INTO conv_msgs(conv, ts, role, text) VALUES(?,?,?,?)",
                                  (int(conv), int(ts), str(role), self._enc(text[:4000])))
            self.db.execute("UPDATE convs SET updated=? WHERE id=?", (int(ts), int(conv)))
            self.db.commit()
            return cur.lastrowid

    def conv_messages(self, conv, limit=200):
        """Реплики чата, от старых к новым (последние limit)."""
        with self.lock:
            rows = self.db.execute("SELECT id, ts, role, text FROM conv_msgs WHERE conv=? ORDER BY id DESC LIMIT ?",
                                   (int(conv), int(limit))).fetchall()
        return [(rid, ts, role, self.f.decrypt(t).decode()) for rid, ts, role, t in reversed(rows)]

    def conv_list(self, limit=40):
        """Недавние чаты: (id, название, время последнего сообщения), новые сверху."""
        with self.lock:
            rows = self.db.execute("SELECT id, title, updated FROM convs ORDER BY updated DESC LIMIT ?",
                                   (int(limit),)).fetchall()
        return [(cid, self.f.decrypt(t).decode(), upd) for cid, t, upd in rows if t is not None]

    def conv_first_question(self, conv):
        """Первый вопрос пользователя в чате — из него делаем название (для старых чатов с мусорными названиями)."""
        with self.lock:
            row = self.db.execute("SELECT text FROM conv_msgs WHERE conv=? AND role='user' ORDER BY id ASC LIMIT 1",
                                  (int(conv),)).fetchone()
        return self.f.decrypt(row[0]).decode() if row and row[0] else ""

    def conv_set_title(self, conv, title):
        with self.lock:
            self.db.execute("UPDATE convs SET title=? WHERE id=?", (self._enc(title[:60]), int(conv)))
            self.db.commit()

    def conv_summary(self, conv):
        with self.lock:
            row = self.db.execute("SELECT summary FROM convs WHERE id=?", (int(conv),)).fetchone()
        return self.f.decrypt(row[0]).decode() if row and row[0] else ""

    def conv_set_summary(self, conv, text):
        with self.lock:
            self.db.execute("UPDATE convs SET summary=? WHERE id=?", (self._enc(text[:1200]), int(conv)))
            self.db.commit()

    def conv_search(self, q, limit=40):
        """Поиск по всем чатам: по названиям и по тексту сообщений. Возвращает (чат, реплика, время, роль, фрагмент)."""
        needle = " ".join(str(q).lower().replace("ё", "е").split())
        if not needle:
            return []
        out = []
        seen_convs = set()
        with self.lock:
            rows = self.db.execute("SELECT id, conv, ts, role, text FROM conv_msgs ORDER BY id DESC LIMIT 3000").fetchall()
            convs = self.db.execute("SELECT id, title, updated FROM convs ORDER BY updated DESC LIMIT 200").fetchall()
        for rid, conv, ts, role, t in rows:
            text = self._dec(t, "")
            if text and needle in text.lower().replace("ё", "е"):
                out.append((conv, rid, ts, role, text))
                seen_convs.add(conv)
                if len(out) >= limit:
                    return out
        # Также ищем совпадения по названиям чатов, если не совпал текст сообщений
        for cid, title_blob, upd in convs:
            if cid in seen_convs:
                continue
            title = self._dec(title_blob, "")
            if title and needle in title.lower().replace("ё", "е"):
                out.append((cid, 0, upd or 0, "title", title))
                if len(out) >= limit:
                    break
        return out

    def chats_between(self, t0, t1, limit=400):
        """Реплики за период, от старых к новым (не больше limit последних)."""
        with self.lock:
            rows = self.db.execute("SELECT ts, role, text FROM chat WHERE ts>=? AND ts<? "
                                   "ORDER BY ts DESC LIMIT ?", (int(t0), int(t1), int(limit))).fetchall()
        return [(ts, role, self.f.decrypt(t).decode()) for ts, role, t in reversed(rows)]

    def count_chat(self, t0, t1):
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM chat WHERE ts>=? AND ts<?",
                                   (int(t0), int(t1))).fetchone()[0]

    def add_day_summary(self, day, text, ts):
        """Пересказ дня: day — ключ «ГГГГ-ММ-ДД». Текст шифруется, как и журнал."""
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO day_summary VALUES(?,?,?)", (day, self._enc(text), int(ts)))
            self.db.commit()

    def has_day_summary(self, day):
        with self.lock:
            return self.db.execute("SELECT 1 FROM day_summary WHERE day=?", (day,)).fetchone() is not None

    def day_summaries(self, k0, k1):
        """Пересказы дней от k0 (включая) до k1 (не включая) → {ключ: текст}."""
        with self.lock:
            rows = self.db.execute("SELECT day, text FROM day_summary WHERE day>=? AND day<? ORDER BY day",
                                   (k0, k1)).fetchall()
        return {day: self.f.decrypt(t).decode() for day, t in rows}

    # ---- портрет пользователя (user_profile.py): факты хранятся зашифрованно, одной записью ----
    def load_profile(self):
        with self.lock:
            row = self.db.execute("SELECT body FROM profile WHERE k='facts'").fetchone()
        if not row:
            return {"facts": [], "forgotten": []}
        return json.loads(self.f.decrypt(row[0]).decode())

    def save_profile(self, profile):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO profile VALUES('facts', ?)",
                            (self._enc(json.dumps(profile, ensure_ascii=False)),))
            self.db.commit()

    # ---- журнал действий Mico AI: что он сделал на компьютере по просьбе пользователя ----
    def add_mico_action(self, ts, text):
        with self.lock:
            self.db.execute("INSERT INTO mico_actions VALUES(?,?)", (int(ts), self._enc(text[:300])))
            self.db.commit()

    def mico_actions_between(self, t0, t1, limit=50):
        with self.lock:
            rows = self.db.execute("SELECT ts, text FROM mico_actions WHERE ts>=? AND ts<? "
                                   "ORDER BY ts DESC LIMIT ?", (int(t0), int(t1), int(limit))).fetchall()
        return [(ts, self.f.decrypt(t).decode()) for ts, t in reversed(rows)]

    def add_reminder(self, rid, due, text, rule=None):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO reminders(id, due, text, rule) VALUES(?,?,?,?)",
                            (rid, int(due), self._enc(text), rule))
            self.db.commit()

    def list_reminders(self):
        with self.lock:
            rows = self.db.execute("SELECT id, due, text, rule FROM reminders ORDER BY due").fetchall()
        return [{"id": r[0], "due": r[1], "text": self.f.decrypt(r[2]).decode(), "rule": r[3]} for r in rows]

    def delete_reminder(self, rid):
        with self.lock:
            self.db.execute("DELETE FROM reminders WHERE id=?", (rid,))
            self.db.commit()

    # ---- календарь (calendar_book.py) ----
    def add_event(self, due, text, rid=None):
        with self.lock:
            cur = self.db.execute("INSERT INTO calendar(due, text, rid) VALUES(?,?,?)",
                                  (int(due), self._enc(text), rid))
            self.db.commit()
            return cur.lastrowid

    def events_between(self, t0, t1, limit=200):
        """[(id, due, text, rid)] между t0 и t1, по времени."""
        with self.lock:
            rows = self.db.execute("SELECT id, due, text, rid FROM calendar WHERE due>=? AND due<? "
                                   "ORDER BY due LIMIT ?", (int(t0), int(t1), limit)).fetchall()
        return [(r[0], r[1], self.f.decrypt(r[2]).decode(), r[3]) for r in rows]

    def get_event(self, eid):
        with self.lock:
            r = self.db.execute("SELECT id, due, text, rid FROM calendar WHERE id=?", (int(eid),)).fetchone()
        return (r[0], r[1], self.f.decrypt(r[2]).decode(), r[3]) if r else None

    def delete_event(self, eid):
        with self.lock:
            self.db.execute("DELETE FROM calendar WHERE id=?", (int(eid),))
            self.db.commit()

    def add_clip(self, ts, text):
        from data import clipbuf
        with self.lock:
            self.db.execute("INSERT INTO clips VALUES(?,?)", (int(ts), self._enc(text[:clipbuf.MAX_LEN])))
            self.db.execute("DELETE FROM clips WHERE rowid NOT IN "
                            "(SELECT rowid FROM clips ORDER BY ts DESC LIMIT ?)", (clipbuf.KEEP,))
            self.db.commit()

    def list_clips(self):
        """Последние копии, от новых к старым: [(ts, текст)]."""
        with self.lock:
            rows = self.db.execute("SELECT ts, text FROM clips ORDER BY ts DESC").fetchall()
        return [(ts, self.f.decrypt(t).decode()) for ts, t in rows]

    def forget_clips(self):
        with self.lock:
            self.db.execute("DELETE FROM clips")
            self.db.commit()

    def add_action(self, ts, text):
        with self.lock:
            self.db.execute("INSERT INTO actions VALUES(?,?)", (int(ts), self._enc(text[:300])))
            self.db.commit()

    def forget(self, seconds):
        with self.lock:
            cut = int(time.time() - seconds)
            self.db.execute("DELETE FROM events WHERE end>=?", (cut,))
            self.db.execute("DELETE FROM actions WHERE ts>=?", (cut,))
            self.db.execute("DELETE FROM mico_actions WHERE ts>=?", (cut,))
            self.db.execute("DELETE FROM chat WHERE ts>=?", (cut,))
            self.db.execute("DELETE FROM conv_msgs WHERE ts>=?", (cut,))
            self.db.execute("DELETE FROM convs WHERE id NOT IN (SELECT conv FROM conv_msgs)")
            self.db.execute("DELETE FROM screen WHERE ts>=?", (cut,))
            self.db.execute("DELETE FROM workday_snapshots WHERE ts>=?", (cut,))
            self.db.execute("DELETE FROM day_summary WHERE day>=?", (time.strftime("%Y-%m-%d", time.localtime(cut)),))
            self.db.commit()

    def purge(self, days):
        if days <= 0:                 # 0 — хранить историю всегда
            return
        with self.lock:
            cut = int(time.time() - days * 86400)
            self.db.execute("DELETE FROM events WHERE end<?", (cut,))
            self.db.execute("DELETE FROM actions WHERE ts<?", (cut,))
            self.db.execute("DELETE FROM mico_actions WHERE ts<?", (cut,))
            self.db.execute("DELETE FROM chat WHERE ts<?", (cut,))
            self.db.execute("DELETE FROM day_summary WHERE day<?", (time.strftime("%Y-%m-%d", time.localtime(cut)),))
            self.db.execute("DELETE FROM conv_msgs WHERE ts<?", (cut,))
            self.db.execute("DELETE FROM convs WHERE id NOT IN (SELECT conv FROM conv_msgs)")
            self.db.execute("DELETE FROM workday_snapshots WHERE ts<?", (cut,))
            self.db.commit()

    # ---- просмотр того, что Mico AI знает (раздел «Что Mico AI знает») ----
    VIEW_TABLES = ("events", "notes", "actions", "chat", "clips")

    def add_screen(self, rec):
        with self.lock:
            self.db.execute("INSERT INTO screen VALUES(?,?,?,?)",
                            (int(rec["ts"]), self._enc(rec["app"]), self._enc(rec["title"]), self._enc(rec["text"])))
            self.db.commit()

    def screen_between(self, t0, t1, limit=3000):
        with self.lock:
            rows = self.db.execute("SELECT ts, app, title, text FROM screen WHERE ts>=? AND ts<=? "
                                   "ORDER BY ts DESC LIMIT ?", (int(t0), int(t1), int(limit))).fetchall()
        return [{"ts": ts, "app": self.f.decrypt(a).decode(), "title": self.f.decrypt(t).decode(),
                 "text": self.f.decrypt(x).decode()} for ts, a, t, x in rows]

    def purge_screen(self, before):
        with self.lock:
            cur = self.db.execute("DELETE FROM screen WHERE ts<?", (int(before),))
            self.db.commit()
            return cur.rowcount

    # ---- Машина времени рабочего дня (локальные зашифрованные снимки открытых окон и папок) ----
    def add_workday_snapshot(self, ts, windows):
        payload = json.dumps(list(windows or []), ensure_ascii=False)
        with self.lock:
            self.db.execute("INSERT INTO workday_snapshots VALUES(?,?)", (int(ts), self._enc(payload)))
            self.db.commit()

    def workday_snapshots_between(self, t0, t1, limit=250):
        with self.lock:
            rows = self.db.execute(
                "SELECT ts, payload FROM workday_snapshots WHERE ts>=? AND ts<=? ORDER BY ts DESC LIMIT ?",
                (int(t0), int(t1), int(limit)),
            ).fetchall()
        out = []
        for ts, blob in reversed(rows):
            raw = self._dec(blob, "[]")
            try:
                wins = json.loads(raw)
                if isinstance(wins, list):
                    out.append({"ts": int(ts), "windows": wins})
            except Exception:
                continue
        return out

    def purge_workday_snapshots(self, before_ts):
        with self.lock:
            cur = self.db.execute("DELETE FROM workday_snapshots WHERE ts<?", (int(before_ts),))
            self.db.commit()
            return cur.rowcount

    def clear_workday_snapshots(self):
        with self.lock:
            self.db.execute("DELETE FROM workday_snapshots")
            self.db.commit()

    def replace_file_chunks(self, fkey, path, mtime, chunks):
        """Куски одного файла заменяются целиком. Пустой файл — одна запись без текста, чтобы не переиндексировать."""
        with self.lock:
            self.db.execute("DELETE FROM fchunks WHERE fkey=?", (fkey,))
            rows = [(fkey, int(mtime), n, self._enc(path), self._enc(c)) for n, c in enumerate(chunks)]
            if not rows:
                rows = [(fkey, int(mtime), -1, self._enc(path), self._enc(""))]
            self.db.executemany("INSERT INTO fchunks VALUES(?,?,?,?,?)", rows)
            self.db.commit()

    def remove_file_chunks(self, fkey):
        """Удаляет индексированные текстовые фрагменты одного файла."""
        with self.lock:
            cur = self.db.execute("DELETE FROM fchunks WHERE fkey=?", (str(fkey),))
            self.db.commit()
            return cur.rowcount

    def load_file_chunks(self):
        """[(путь, текст куска)] для всех проиндексированных файлов."""
        with self.lock:
            rows = self.db.execute("SELECT path, text FROM fchunks WHERE n>=0").fetchall()
        return [(self.f.decrypt(p).decode(), self.f.decrypt(t).decode()) for p, t in rows]

    def file_index_mtimes(self):
        with self.lock:
            rows = self.db.execute("SELECT fkey, MAX(mtime) FROM fchunks GROUP BY fkey").fetchall()
        return {k: m for k, m in rows}

    def list_rows(self, table, limit=300):
        """Записи для просмотра: [(rowid, время, текст)] от новых к старым. Таблица — только из белого списка."""
        if table not in self.VIEW_TABLES:
            raise ValueError(table)
        with self.lock:
            if table == "events":                       # окна: программа — заголовок окна, оба зашифрованы
                rows = self.db.execute("SELECT rowid, start, process, title FROM events "
                                       "ORDER BY start DESC LIMIT ?", (int(limit),)).fetchall()
                return [(rid, ts, f"{self.f.decrypt(p).decode()} — {self.f.decrypt(t).decode()}")
                        for rid, ts, p, t in rows]
            rows = self.db.execute(f"SELECT rowid, ts, text FROM {table} ORDER BY ts DESC LIMIT ?",
                                   (int(limit),)).fetchall()
        return [(rid, ts, self.f.decrypt(t).decode()) for rid, ts, t in rows]

    def delete_row(self, table, rowid):
        if table not in self.VIEW_TABLES:
            raise ValueError(table)
        with self.lock:
            self.db.execute(f"DELETE FROM {table} WHERE rowid=?", (int(rowid),))
            self.db.commit()

    def wipe_table(self, table):
        if table not in self.VIEW_TABLES:
            raise ValueError(table)
        with self.lock:
            self.db.execute(f"DELETE FROM {table}")
            self.db.commit()

    def wipe(self):
        with self.lock:
            self.db.execute("DELETE FROM events")
            self.db.execute("DELETE FROM actions")
            self.db.execute("DELETE FROM mico_actions")
            self.db.execute("DELETE FROM profile")
            self.db.execute("DELETE FROM fixes")
            self.db.execute("DELETE FROM words")
            self.db.execute("DELETE FROM reminders")
            self.db.execute("DELETE FROM calendar")
            self.db.execute("DELETE FROM index_items")
            self.db.execute("DELETE FROM notes")
            self.db.execute("DELETE FROM clips")
            self.db.execute("DELETE FROM chat")
            self.db.execute("DELETE FROM day_summary")
            self.db.execute("DELETE FROM conv_msgs")
            self.db.execute("DELETE FROM convs")
            self.db.execute("DELETE FROM screen")
            self.db.execute("DELETE FROM workday_snapshots")
            self.db.execute("DELETE FROM fchunks")
            self.db.commit()
