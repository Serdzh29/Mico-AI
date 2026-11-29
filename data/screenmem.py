"""Память экрана: текст с экрана (через OCR) сохраняется и ищется по словам и времени.

Выключена по умолчанию. Здесь правила приватности и поиск — без Windows и без Qt.
Снимок и OCR делает win/ocr.py и mico.py; сюда приходит уже текст."""
import re
import time
from datetime import datetime, timedelta

from core.fileindex import stem, tokens, snippet

DEFAULT_INTERVAL_SEC = 60
DEFAULT_RETENTION_DAYS = 14
MAX_TEXT = 3000
MIN_TEXT = 15

# Программы, в которых память не работает никогда: менеджеры паролей
EXCLUDED_APPS = {"keepass.exe", "keepassxc.exe", "1password.exe", "bitwarden.exe", "lastpass.exe", "keeper.exe"}
# Окна, в заголовке которых есть эти слова: приватные вкладки, банки, пароли
EXCLUDED_TITLE = re.compile(r"пароль|password|passw|инкогнито|incognito|inprivate|приватн|private|"
                            r"банк|bank|сбер|тинькофф|t-bank|втб|vtb|альфа|alfa|paypal", re.IGNORECASE)

# Служебные слова вопроса («что я видел», «где читал»): не участвуют в поиске по содержимому
_ASK_WORDS = re.compile(r"\b(видел\w*|читал\w*|смотрел\w*|открывал\w*|где|когда|что|какой|какие|какую|"
                        r"показа\w*|найди|покажи)\b", re.IGNORECASE)
_TIME_WORDS = re.compile(r"\b(сегодня|вчера|позавчера|неделю|недели|неделе|прошлой|прошлая|прошлую|назад|"
                         r"час|часа|часов|день|дня|дней|последн\w*)\b", re.IGNORECASE)


class Policy:
    def __init__(self, enabled=False, paused=False, retention_days=DEFAULT_RETENTION_DAYS,
                 extra_apps=(), extra_words=()):
        self.enabled = bool(enabled)
        self.paused = bool(paused)
        self.retention_days = int(retention_days)
        self.extra_apps = {str(a).lower() for a in extra_apps if a}
        self.extra_words = [str(w).lower() for w in extra_words if w]

    def allowed(self, app, title):
        """Можно ли сохранять кадр из этого окна."""
        if not self.enabled or self.paused:
            return False
        if str(app or "").lower() in EXCLUDED_APPS | self.extra_apps:
            return False
        t = str(title or "")
        if EXCLUDED_TITLE.search(t):
            return False
        return not any(w in t.lower() for w in self.extra_words)


def make_record(ts, app, title, text):
    """Запись для хранения или None, если текста почти нет (пустой экран, заставка)."""
    t = " ".join(str(text or "").split())[:MAX_TEXT]
    if len(t) < MIN_TEXT:
        return None
    return {"ts": int(ts), "app": str(app or "")[:80], "title": str(title or "")[:160], "text": t}


def parse_time(query, now=None):
    """(начало, конец) в секундах по времени из фразы или None: «вчера», «сегодня», «на прошлой неделе»…"""
    now = time.time() if now is None else now
    q = str(query or "").lower().replace("ё", "е")
    today = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
    if "позавчера" in q:
        d = today - timedelta(days=2)
        return d.timestamp(), (d + timedelta(days=1)).timestamp()
    if "вчера" in q:
        d = today - timedelta(days=1)
        return d.timestamp(), today.timestamp()
    if "сегодня" in q:
        return today.timestamp(), now
    if re.search(r"на прошлой неделе|прошлой неделе", q):
        return now - 14 * 86400, now - 7 * 86400
    if re.search(r"за (последн\w* )?недел|неделю назад", q):
        return now - 7 * 86400, now
    if re.search(r"за (последн\w* )?час|час назад", q):
        return now - 3600, now
    return None


def expired_before(now, days):
    """Граница хранения: всё старше неё удаляется."""
    return now - days * 86400


def search(records, query, limit=3):
    """[(запись, фрагмент)]: записи, где есть слова запроса (без слов о времени), новые и релевантные — первыми.
    Если в запросе только время («что я видел вчера») — самые свежие записи."""
    qs = list(dict.fromkeys(tokens(_ASK_WORDS.sub(" ", _TIME_WORDS.sub(" ", str(query or ""))))))
    if not qs:
        return [(r, snippet(r["text"], set())) for r in sorted(records, key=lambda r: -r["ts"])[:limit]]
    scored = []
    for r in records:
        hay = (r["title"] + " " + r["text"]).lower().replace("ё", "е")
        words = {stem(w) for w in re.findall(r"[a-zа-я0-9]+", hay)}
        hits = sum(1 for q in qs if q in words)
        if hits:
            scored.append((hits, r["ts"], r))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    return [(r, snippet(r["text"], set(qs))) for _, _, r in scored[:limit]]
