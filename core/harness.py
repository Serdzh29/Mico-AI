"""Харнес Mico AI: оболочка вокруг нейросети, которая превращает собеседника в помощника, действующего сам.

Что входит (так устроены харнесы агентов: цикл «подумал → сделал → увидел результат», инструменты, память, управление
контекстом, сохранение состояния, защита от ошибок и зацикливания, ограничения безопасности):
  • цикл и инструменты уже есть: core/agentloop.py и каталог действий win/osagent.py;
  • ЭТОТ модуль даёт постоянное состояние (state) на диске, которое переживает перезапуск программы и общее для всех каналов
    (чат Mico, Telegram): факты о человеке, список задач, журнал сделанного и сжатая сводка старого;
  • контекст для модели собирается из состояния выборочно (только нужное, в пределах бюджета символов), а не целиком;
  • защита: лимит шагов, стоп при повторе одного и того же действия, «активная задача» с пометкой, чтобы после сбоя
    Mico сказал, что не закончил;
  • память управляется обычными фразами: «запомни, что …», «забудь …», «что ты помнишь», «добавь задачу …», «мои задачи»,
    «задача выполнена N».

Чистая логика: без Qt, без Windows и без сети. Файл состояния пишется атомарно (временный файл + замена).
Секретов (ключей, токенов) в состоянии нет и быть не должно: см. SECRET.
"""
import json
import os
import re
import tempfile
import threading
import time

APPDIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Mico")
STATE_PATH = os.path.join(APPDIR, "harness_state.json")

VERSION = 1
MAX_FACTS = 200                  # долгая память: постоянные факты и предпочтения
MAX_TASKS = 100
MAX_JOURNAL = 40                 # свежие эпизоды хранятся подробно, остальное сжимается в сводку
MAX_SUMMARY = 1500               # символов в сводке старого
CONTEXT_BUDGET = 900             # сколько символов состояния добавляем в запрос к модели
CONTEXT_BUDGET_LOCAL = 450       # короткая память для коротких подсказок (старый режим без облака)
FACT_LEN = 240
STEP_RESULT_LEN = 160
REPEAT_LIMIT = 2                 # одно и то же действие с теми же аргументами подряд — стоп

# Пароли, ключи, токены и номера карт в память не попадают.
SECRET = re.compile(r"(парол|passw|token|токен|ключ\s*(api|доступ)|secret|секрет|cvv|cvc|\b(?:\d[ -]?){13,19}\b|"
                    r"\b\d{9,10}:[A-Za-z0-9_-]{30,}\b)", re.I)

REMEMBER = re.compile(r"^\s*(?:пожалуйста,?\s*)?(?:запомни|запиши|сохрани в памяти|remember)(?:\s*[,:-]?\s*что)?\s*[,:-]?\s+(.+)$", re.I | re.S)
FORGET = re.compile(r"^\s*(?:забудь|удали из памяти|forget)\s*[,:-]?\s*(?:что\s+|про\s+|о\s+)?(.+)$", re.I | re.S)
SHOW_MEMORY = re.compile(r"^\s*(?:что\s+ты\s+(?:помнишь|знаешь\s+обо\s+мне)|покажи\s+(?:память|что\s+помнишь)|моя\s+память)\W*$", re.I)
ADD_TASK = re.compile(r"^\s*(?:добавь|создай|поставь|запиши)\s+задачу\s*[,:-]?\s+(.+)$", re.I | re.S)
SHOW_TASKS = re.compile(r"^\s*(?:мои\s+задачи|покажи\s+задачи|какие\s+(?:у\s+меня\s+)?задачи|список\s+задач)\W*$", re.I)
DONE_TASK = re.compile(r"^\s*(?:задача|готово|выполнена|закрой\s+задачу)\s*(?:выполнена|готова)?\s*№?\s*(\d{1,3})\W*$", re.I)
FORGET_ALL = re.compile(r"^\s*(?:забудь\s+всё|очисти\s+память)\W*$", re.I)


def _now():
    return time.time()


def _norm(text):
    return " ".join(str(text or "").lower().replace("ё", "е").split())


def _words(text):
    return {w for w in re.findall(r"[a-zа-я0-9]{4,}", _norm(text))}


def _stem(w):
    return w[:5]


def _overlap(a, b):
    sa, sb = {_stem(w) for w in _words(a)}, {_stem(w) for w in _words(b)}
    return len(sa & sb)


def empty():
    return {"version": VERSION, "facts": [], "tasks": [], "journal": [], "summary": "", "active": None, "next_task": 1,
            "stats": {"episodes": 0, "steps": 0, "since": _now()}}


class Harness:
    """Постоянное состояние агента. Потокобезопасно: чат и Telegram могут работать одновременно."""

    def __init__(self, path=STATE_PATH):
        self.path = path
        self._lock = threading.RLock()
        self.state = self._load()

    # ---------- хранение ----------
    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                base = empty()
                base.update({k: v for k, v in data.items() if k in base})
                return base
        except (OSError, ValueError):
            pass
        return empty()

    def save(self):
        with self._lock:
            folder = os.path.dirname(self.path) or "."
            os.makedirs(folder, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix="harness_", suffix=".tmp", dir=folder)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(self.state, f, ensure_ascii=False, indent=1)
                os.replace(tmp, self.path)
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass

    # ---------- долгая память: факты ----------
    def remember(self, text):
        """Сохраняет факт. Возвращает (ok, сообщение). Секреты не сохраняются."""
        fact = " ".join(str(text or "").split()).strip(" .")[:FACT_LEN]
        if len(fact) < 3:
            return False, "Не понял, что запомнить. Скажи, например: «запомни, что я работаю по вечерам»."
        if SECRET.search(fact):
            return False, "Пароли, ключи и номера карт я не запоминаю: так безопаснее."
        with self._lock:
            facts = self.state["facts"]
            for item in facts:
                if _norm(item["text"]) == _norm(fact):
                    item["ts"] = _now()
                    self.save()
                    return True, "Уже помню это 👌"
            facts.append({"text": fact, "ts": _now()})
            del facts[:-MAX_FACTS]
            self.save()
        return True, f"Запомнил: {fact}."

    def forget(self, text):
        """Забывает факты, похожие на фразу, или факт по номеру («забудь 2»)."""
        q = " ".join(str(text or "").split())
        with self._lock:
            facts = self.state["facts"]
            if q.isdigit() and 1 <= int(q) <= len(facts):
                gone = [facts.pop(int(q) - 1)]
            else:
                gone = [f for f in facts if _overlap(f["text"], q) >= 1 or _norm(q) in _norm(f["text"])]
                self.state["facts"] = [f for f in facts if f not in gone]
            if gone:
                self.save()
        if not gone:
            return "Не нашёл такого в памяти."
        return "Забыл: " + "; ".join(f["text"] for f in gone[:3]) + "."

    def forget_all(self):
        with self._lock:
            self.state = empty()
            self.save()
        return "Очистил всю память: факты, задачи и журнал."

    # ---------- задачи ----------
    def add_task(self, goal):
        goal = " ".join(str(goal or "").split())[:FACT_LEN]
        if len(goal) < 3:
            return "Не понял, какую задачу добавить."
        if SECRET.search(goal):
            return "В задачах пароли и ключи не храню."
        with self._lock:
            n = int(self.state.get("next_task") or 1)
            self.state["tasks"].append({"id": n, "goal": goal, "done": False, "created": _now(), "updated": _now()})
            self.state["next_task"] = n + 1
            del self.state["tasks"][:-MAX_TASKS]
            self.save()
        return f"Добавил задачу №{n}: {goal}."

    def done_task(self, task_id):
        with self._lock:
            for t in self.state["tasks"]:
                if t["id"] == int(task_id) and not t["done"]:
                    t["done"], t["updated"] = True, _now()
                    self.save()
                    return f"Отметил выполненной задачу №{t['id']}: {t['goal']}."
        return f"Открытой задачи №{task_id} нет."

    def open_tasks(self):
        return [t for t in self.state["tasks"] if not t["done"]]

    # ---------- журнал и сводка ----------
    def begin(self, request, channel="chat"):
        """Задача пошла в работу: если программа упадёт, при следующем запуске будет видно, что не закончили."""
        with self._lock:
            self.state["active"] = {"request": " ".join(str(request or "").split())[:200], "channel": channel, "ts": _now()}
            self.save()

    def unfinished(self):
        """Что осталось незаконченным после сбоя или закрытия (или None)."""
        a = self.state.get("active")
        return a if a and _now() - a.get("ts", 0) < 86400 else None

    def end(self):
        """Запрос закончился без записи в журнал (обычный разговор): снимаем пометку «в работе»."""
        with self._lock:
            if self.state.get("active"):
                self.state["active"] = None
                self.save()

    def record(self, request, answer, steps=(), channel="chat"):
        """Эпизод завершён: запоминаем, что просили, что сделано и чем кончилось."""
        done = []
        for st in list(steps or [])[:12]:
            try:
                name, args, result = st
            except (TypeError, ValueError):
                continue
            done.append({"name": str(name)[:40], "args": _short(args), "result": " ".join(str(result or "").split())[:STEP_RESULT_LEN]})
        with self._lock:
            self.state["journal"].append({"ts": _now(), "channel": channel,
                                          "request": " ".join(str(request or "").split())[:200],
                                          "answer": " ".join(str(answer or "").split())[:200], "steps": done})
            st = self.state["stats"]
            st["episodes"] = int(st.get("episodes", 0)) + 1
            st["steps"] = int(st.get("steps", 0)) + len(done)
            self.state["active"] = None
            self._compact()
            self.save()

    def _compact(self):
        """Старые эпизоды сжимаются в короткую сводку: контекст не растёт, но суть не теряется (компактизация)."""
        journal = self.state["journal"]
        if len(journal) <= MAX_JOURNAL:
            return
        old, self.state["journal"] = journal[:-MAX_JOURNAL // 2], journal[-MAX_JOURNAL // 2:]
        lines = []
        for e in old:
            acts = ", ".join(s["name"] for s in e.get("steps", [])[:4])
            lines.append(f"{time.strftime('%d.%m', time.localtime(e['ts']))}: {e['request'][:70]}" + (f" → {acts}" if acts else ""))
        merged = (self.state.get("summary", "") + "\n" + "\n".join(lines)).strip()
        self.state["summary"] = merged[-MAX_SUMMARY:]

    # ---------- контекст для модели ----------
    def context(self, question="", local=False):
        """Короткая выжимка состояния для системной подсказки: только то, что относится к вопросу, в пределах бюджета."""
        budget = CONTEXT_BUDGET_LOCAL if local else CONTEXT_BUDGET
        with self._lock:
            facts = sorted(self.state["facts"], key=lambda f: (_overlap(f["text"], question), f["ts"]), reverse=True)
            tasks = self.open_tasks()[-5:]
            recent = self.state["journal"][-3:]
            summary = self.state.get("summary", "")
        parts = []
        if facts:
            parts.append("Что ты помнишь о человеке: " + "; ".join(f["text"] for f in facts[:6]) + ".")
        if tasks:
            parts.append("Открытые задачи: " + "; ".join(f"№{t['id']} {t['goal']}" for t in tasks) + ".")
        if recent and not local:
            parts.append("Недавно сделано: " + "; ".join(
                f"{e['request'][:60]}" + (f" ({', '.join(s['name'] for s in e['steps'][:3])})" if e.get("steps") else "")
                for e in recent) + ".")
        if summary and not local and _overlap(summary, question) >= 1:
            parts.append("Из прошлых дней: " + summary[-300:].replace("\n", " | "))
        text = " ".join(parts)
        return ("Состояние (память Mico, используй только по делу, не пересказывай без нужды): " + text)[:budget] if text else ""

    # Фразы, которые принадлежат другим модулям (макросы, рабочее место, календарь, заметки, профиль) и не должны перехватываться харнесом
    _NOT_HARNESS_REMEMBER = re.compile(
        r"^\s*(?:запомни|запиши)\s+(?:цепочк|макрос|рабоч\w*\s+мест|в\s+календар|заметк|в\s+заметк)", re.I)
    _NOT_HARNESS_FORGET = re.compile(
        r"^\s*(?:забудь|удали)\s+(?:пароль|вкладк|файл|историю|факт\s+\d+|вс[её]\s+обо\s+мне)", re.I)

    # ---------- команды памяти обычными фразами ----------
    def command(self, text):
        """Если фраза — команда памяти или задач, выполняет её и возвращает ответ; иначе None (модель не нужна)."""
        s = str(text or "").strip()
        if not s or len(s) > 600:
            return None
        if FORGET_ALL.match(s):
            return "Это сотрёт всё, что я помню. Если уверен, напиши: «подтверждаю очистку памяти»."
        if _norm(s) in ("подтверждаю очистку памяти", "подтверждаю очистку памяти."):
            return self.forget_all()
        # Задачи проверяем ДО REMEMBER, чтобы «запиши задачу ...» не уходило в обычные факты!
        m = ADD_TASK.match(s)
        if m:
            return self.add_task(m.group(1))
        if SHOW_TASKS.match(s):
            return self.describe_tasks()
        m = DONE_TASK.match(s)
        if m:
            return self.done_task(m.group(1))
        m = REMEMBER.match(s)
        if m and not self._NOT_HARNESS_REMEMBER.match(s):
            return self.remember(m.group(1))[1]
        m = FORGET.match(s)
        if m and not self._NOT_HARNESS_FORGET.match(s):
            return self.forget(m.group(1))
        if SHOW_MEMORY.match(s):
            return self.describe()
        return None

    def describe(self):
        facts = self.state["facts"]
        if not facts:
            return "Пока ничего не помню. Скажи: «запомни, что …»."
        return "Я помню:\n" + "\n".join(f"{i}. {f['text']}" for i, f in enumerate(facts[-20:], 1)) + "\nЧтобы забыть, скажи «забудь 2»."

    def describe_tasks(self):
        tasks = self.open_tasks()
        if not tasks:
            return "Открытых задач нет."
        return "Открытые задачи:\n" + "\n".join(f"№{t['id']}. {t['goal']}" for t in tasks) + "\nОтметить: «задача выполнена 1»."


def _short(args):
    try:
        return json.dumps(args, ensure_ascii=False)[:120]
    except (TypeError, ValueError):
        return str(args)[:120]


_NAV_TOOLS = {"win_Scroll", "win_Wait", "win_WaitFor", "win_Move", "win_Key", "web_browser_wait_for"}
REPEAT_LIMIT_NAV = 6             # листать список контактов или страницу можно несколько раз подряд


def make_guard(max_steps):
    """Охранник цикла: лимит шагов, точные повторы и семантические повторы запуска одного приложения."""
    import ntpath
    seen, steps, app_targets = [], [0], set()

    def record(name, args):
        """Фиксирует шаг (в том числе подтверждённый пользователем), чтобы Snapshot между действиями не считался циклом."""
        seen.append((name, _short(args)))

    def check(name, args):
        steps[0] += 1
        key = (name, _short(args))
        seen.append(key)
        if steps[0] > max_steps:
            return "Достиг лимита шагов на одну задачу."
        # win_App launch/name=notepad и launch_executable/executable=notepad.exe — один и тот же запуск.
        if str(name).endswith("App") and isinstance(args, dict):
            mode = str(args.get("mode") or "").lower()
            target = args.get("name") if mode == "launch" else args.get("executable") if mode == "launch_executable" else None
            target = str(target or "").strip().strip('"')
            if target:
                target = ntpath.basename(target).lower()
                if target.endswith(".exe"):
                    target = target[:-4]
                if target in app_targets:
                    return f"Программу «{target}» уже пытались запустить в этой задаче. Не повторяй App с другим режимом."
                app_targets.add(target)
        limit = REPEAT_LIMIT_NAV if name in _NAV_TOOLS else REPEAT_LIMIT
        if len(seen) > limit and len(set(seen[-(limit + 1):])) == 1:
            return "Одно и то же действие повторяется, остановился, чтобы не зациклиться."
        return None
    check.record = record
    return check
