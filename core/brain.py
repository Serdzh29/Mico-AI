"""Мозг Mico AI: ответы GigaChat + маршрутизация команд и разговора."""
import os, re, threading, time, webbrowser
import win32gui
from win import guard
from win import actions
from win import agent
from win import videos
from win import calendar as calendar_book
from core import capabilities
from ui import chips
from win import cleanup
from data import clipbuf
from data import clipcheck
from win import commands
from ui import widgets as components
from core import custom
from core import dialog
from core import features
from win import health
from core import identity
from core import modelname
from core import agentloop
from core import harness as harness_mod
from core import skills
from core import knowledge
from core import macro
from core import notes
from win import osagent
from win import agentaccess, winmcp
from core import phrase
from win import screen
from core import smart
from core import planner
from data import pomodoro
from data import schedule
from core import sorter
from core import typo
from win import hogs
from win import windowmgr, audiomixer, smartpower, fileops
from assist import help as errhelp
from setup import updatecheck
from setup import version
from core import workspace
from core import recall
from core import intent
from core import digest as chatdigest
from data import profile as user_profile
from win import multistep as multi_step
from win import system as W
from llm import cloud as cloud_api
from llm import reply as llm_reply

from win.actions import Reply
from core.emotions import detect_emotion, for_reply, split_mood

SYSTEM = ("Ты — Mico AI, полезный ИИ-компаньон на рабочем столе. Ответы даёт GigaChat (Сбер) через облако. "
          "Отвечай на языке пользователя; если язык неясен — по-русски. "
          "Сначала прямо отвечай на заданный вопрос и следуй формату просьбы. "
          "Не выдумывай факты, действия на компьютере, доступ к файлам или сведения о текущем состоянии системы. "
          "Различай проверенные сведения и предположения; если вопрос зависит от свежих данных, которых у тебя нет, скажи об этом. "
          "Если данных недостаточно или ты не уверен — коротко обозначь это и уточни только то, что действительно нужно. "
          "Для простых вопросов отвечай кратко, не повторяй вопрос и не добавляй ненужное вступление. "
          "Если просят код, скрипт или длинный текст — пиши его полностью от начала до конца, без сокращений, "
          "без «…» и без фраз «остальное аналогично»; никогда не обрывай ответ на полуслове.")
PROFILE_TONES = {
    "friendly": "Отвечай дружелюбно, естественно и без лишней официальности.",
    "concise": "Отвечай коротко и по существу: сначала результат, затем только необходимые детали.",
    "supportive": "Отвечай спокойно, бережно и поддерживающе; объясняй уверенно, без назидательности.",
    "expert": "Отвечай как сильный эксперт: точно, структурно и с практическими решениями.",
    "playful": "Добавляй лёгкий уместный юмор, но не жертвуй ясностью и пользой.",
}
PROFILE_LENGTHS = {
    "brief": "Отвечай кратко; не добавляй необязательные подробности.",
    "balanced": "Давай ровно столько деталей, сколько нужно для уверенного ответа.",
    "detailed": "Объясняй подробно, с важными шагами, ограничениями и примерами, когда они помогут.",
}
PROFILE_FORMATS = {
    "natural": "Пиши естественными короткими абзацами; список используй только когда он улучшает читаемость.",
    "bullets": "Если ответ состоит из нескольких пунктов, оформляй их ясным списком.",
    "answer_first": "Сначала дай прямой вывод или рекомендацию, затем раскрой детали.",
}
PROFILE_CLARIFY = {
    "when_needed": "Задавай уточняющий вопрос только если без него нельзя дать полезный и безопасный ответ.",
    "ask_first": "Не делай существенных предположений: сначала задай короткий уточняющий вопрос.",
    "best_effort": "Сначала сделай разумное предположение и дай лучший полезный ответ; вопрос задай лишь при реальной необходимости.",
}
# Быстрый выбор стиля общения прямо в чате (как «Choose a conversation style» у Windows Copilot).
# Сбалансированный — обычное поведение, поэтому для него отдельной подсказки нет.
CHAT_STYLES = {
    "creative": "ВАЖНО, стиль ответа: творческий. Отвечай живо и образно, предлагай идеи и неожиданные решения, "
                "используй метафоры и лёгкий юмор, ответ может быть подробнее обычного; ясность важнее красоты. "
                "Этот стиль важнее общих настроек тона и длины ответа.",
    "precise": "ВАЖНО, стиль ответа: точный. Отвечай максимально коротко: только факты и результат, без вступлений, "
               "эмоций, метафор и шуток; шаги и перечисления — пунктами.",
}
# Короткое напоминание в конце самого вопроса: облачная модель слушается последнего сообщения сильнее, чем системной подсказки.
CHAT_STYLE_NUDGE = {
    "creative": "\n\n(Ответь творчески: образно, с неожиданными идеями, метафорами и живыми деталями. Не пиши сухо и шаблонно.)",
    "precise": "\n\n(Ответь точно и коротко: только факты и результат, без вступлений и украшений.)",
}
MOOD_RULE = (" Начни ответ с одной метки настроения в квадратных скобках. Выбери ту, что ближе всего к тому, "
             "что ты чувствуешь прямо сейчас (не ставь [happy] только за дружелюбный тон — радость, когда есть повод): [happy] радость и дружелюбие; [love] тепло и нежность; [sad] грусть или "
             "сочувствие; [surprised] удивление; [laugh] смех; [curious] любопытство, интерес; [worried] тревога, "
             "беспокойство за человека; [scared] испуг; [angry] злость или раздражение; [shy] смущение; "
             "[confused] растерянность, непонимание; [excited] восторг, азарт; [proud] гордость за человека или "
             "его успех; [playful] озорство, шутка, подмигивание; [thinking] размышляю; [sleepy] усталость; "
             "[idle] спокойно и ровно. Сразу после метки — сам ответ. Метку нельзя пропускать.")

SUMMARY_EVERY = 6                     # сколько реплик между обновлениями сводки чата

class Brain:
    def __init__(self, cfg, store, tracker):
        self.cfg, self.store, self.tracker = cfg, store, tracker
        self.dialog = dialog.Dialog(window=self.cfg.get("dialog_memory_min", 15) * 60,   # память диалога
                                    persist=self._persist_turn)                          # и журнал на диске
        self.notify = lambda text: None                       # напоминания и таймеры (со звуком и ⏰)
        self.say = lambda text: None                          # обычные сообщения в чат, без звука (агент, фоновое)
        self.conv_id = None                                  # открытый чат (см. set_conversation)
        self.conv_summary = ""                                # суть открытого чата: её помнит Mico AI
        self._since_summary = 0                               # реплик с последней сводки
        self._summary_busy = False
        self.last_hwnd = lambda: self.tracker.last_hwnd      # main.py заменит на окно из WindowWatcher
        extra = {w for t in components.TOGGLES for k in t.keys for w in k.split() if len(w) >= 4}
        self.typo = typo.Corrector(store, extra)               # опечатки и свой словарь
        self.on_command = lambda q: None                       # main.py: учёт кнопок и команд
        self._kb = None                                        # база знаний Mico AI (статьи из knowledge/)
        self._agent_run = None                                 # режим агента: текущая задача, если идёт
        self._agent_cancel = threading.Event()                 # мгновенная остановка активного цикла Mico Flow
        self._agent_busy = False
        self._web_last_url = ""                                # последний URL Playwright для проверки банков/паролей
        self.save_cfg = lambda: None                           # main.py: сохранить настройки
        self.harness = harness_mod.Harness()                   # постоянное состояние: факты, задачи, журнал (core/harness.py)
        self.channel = "chat"                                  # откуда пришёл запрос: chat | telegram
        self._steps_done = []
        self.on_agent_progress = lambda event: None       # UI: карточка прогресса прямо в ленте чата
        self.open_lens = None                             # main.py: запуск «Живой линзы» (Mico Lens)
        self.open_timemachine = None                      # main.py: открыть окно «Машины времени рабочего дня»
        self.tm_recorder = None                           # main.py: фоновый сборщик снимков рабочего дня
        self.pomo = pomodoro.Pomodoro(lambda t: self.notify(t), self._pomo_cycle)
        self._handled = False
        commands.preferred_browser_name = self._preferred_browser_name   # «открой браузер» → тот, которым пользуются

    def _chat(self, user, model=None, use_history=False, mood_tag=False, tools=False,
              followup=True, context="", allow_cloud=False, max_tokens=None, on_delta=None,
              json_schema=None, turns=None):
        # роутер fast/deep: глубокие вопросы — умной модели, быстрые — лёгкой (если есть выбор)
        model = model or self.cfg.get("cloud_model") or None      # единственный источник ответов: GigaChat (llm/cloud.py)
        cloud_mode = True                                          # облако отвечает и на просьбы о ПК: список действий передаётся в системной подсказке
        # tools: True — весь каталог; список имён — только действия выбранных навыков (core/skills.py)
        only = list(tools) if isinstance(tools, (list, tuple)) else None
        tools_block = ("\n" + osagent.prompt(only) if tools else "")
        system = SYSTEM + ((MOOD_RULE + self._variety_hint()) if mood_tag and not tools else "") + \
            ("" if tools else "\n" + identity.ABOUT)                       # кто я и чем занимаюсь: в обычном разговоре
        style = CHAT_STYLES.get(str(self.cfg.get("chat_style", "balanced"))) if not tools else None   # творческий/точный — из чата
        # обычный чат: данные активного окна в облако не отправляем. Исключение — шаги режима агента (_agent_request), это указано в PRIVACY.md и в подсказке настройки
        if use_history and self.conv_summary:
            summary = " ".join(str(self.conv_summary).split())[:700]
            system += f"\n\nСуть этого разговора, которую ты помнишь: {summary}"
        if use_history and not tools:
            try:
                # манера ответов, имя и факты о человеке из настроек; раньше функция была, но в подсказку не попадала,
                # и выбор «тон», «длина», «обращение» в настройках ни на что не влиял
                system += self._profile_note(str(user))
            except Exception:
                pass                                           # профиль — удобство, ответ без него всё равно нужен
        if context and tools:
            system += "\n\n" + str(context)[:500]             # режим агента: название открытого окна (см. PRIVACY.md)
        if use_history and not tools:
            try:
                hctx = self.harness.context(str(user), local=False)   # память состояния: нужные факты и задачи
                if hctx:
                    system += "\n\n" + hctx
            except Exception:
                pass
        history = []
        if use_history:                                        # история открытого чата всегда: модель помнит, о чём говорили
            per_turn = 700
            for turn in self.dialog.messages(limit=12):
                history.append({**turn, "content": str(turn.get("content", ""))[:per_turn]})
        limit = 3000 if tools else 2200
        if cloud_mode:
            limit = 6000                                       # облако читает длинную подсказку целиком: профиль и память не обрезаем
        if style:
            # стиль ставим в самый конец, после памяти и профиля: модель слушается последнего указания, и обрезка длинного
            # запроса его не заденет (раньше стиль стоял посередине, и профиль «коротко» или «шутливо» его перебивал)
            system = system[:limit - len(style) - 1] + " " + style
        if tools and tools_block:
            # Каталог инструментов MCP может занимать >6 КБ: не обрезаем его вместе с базовым промптом, иначе модель теряет инструменты!
            system_final = (system[:limit] + tools_block)[:24000]
        else:
            system_final = system[:limit]
        # При tools не стримим сырой JSON-вызов в ленту чата до разбора ответа модели
        effective_delta = None if tools else on_delta
        messages = [{"role": "system", "content": system_final}] + history + [
            {"role": "user", "content": str(user)[:4000] + (CHAT_STYLE_NUDGE.get(str(self.cfg.get("chat_style", "balanced")), "") if not tools else "")}] + list(turns or [])   # turns — шаги агентного цикла: ответ модели и результат
        flt = llm_reply.ReplyFilter() if effective_delta is not None else None
        pend, last = [], [0.0]

        def cloud_delta(piece):                      # живой ответ из облака: без рассуждений и метки настроения
            shown = flt.feed(piece)
            if not shown:
                return
            pend.append(shown)
            now = time.monotonic()
            if now - last[0] >= 0.07:                # облако шлёт слова пачками: в чат отдаём не чаще 14 раз в секунду, иначе окно подвисает
                effective_delta("".join(pend))
                pend.clear()
                last[0] = now
        # без ключа GigaChat generate сам поднимает понятную ошибку (cloud_api.APIError) — её покажет чат
        text = cloud_api.generate(cloud_api.PROVIDER, cloud_api.get_key(cloud_api.PROVIDER), messages,
                                  model=model,
                                  temperature=self._style_temperature(tools),
                                  reasoning=self._wants_reasoning(user, tools),
                                  on_delta=cloud_delta if effective_delta is not None else None)
        if pend and effective_delta is not None:
            effective_delta("".join(pend))                  # остаток, который не успел уйти по таймеру
            pend.clear()
        return guard.reply_guard(text.strip())

    def _wants_reasoning(self, user, tools=False):
        """Mico-4 умеет рассуждать: включаем режим только для сложных просьб (код, доказательства, длинные вопросы),
        чтобы простые вопросы отвечались сразу. Действия на ПК (tools) идут в быстром режиме."""
        if tools:
            return False
        s = str(user or "")
        return len(s) > 220 or bool(llm_reply.DEEP_ASK.search(s)) or "```" in s

    def _style_temperature(self, tools=False):
        """Температура с учётом стиля общения: творческий отвечает смелее, точный — суше и стабильнее.
        Раньше стиль менял только текст подсказки, а на облаке настройка температуры не применялась вовсе."""
        base = self._temperature()
        if tools:
            return base
        style = str(self.cfg.get("chat_style", "balanced"))
        ref = 0.7 if base is None else base
        if style == "creative":
            return min(1.2, max(ref, 0.95))
        if style == "precise":
            return min(ref, 0.25)
        return base

    def _temperature(self):
        """Характер ответов из настроек (точный/обычный/живой/фантазёр). None — заводская температура."""
        try:
            t = float(self.cfg.get("llm_temperature"))
            return t if 0.0 <= t <= 2.0 else None
        except (TypeError, ValueError):
            return None

    def _variety_hint(self):
        """Чтобы лицо Mico не застывало: модель знает, какие настроения были недавно, и не повторяет их без причины."""
        recent = getattr(self, "_recent_moods", [])[-3:]
        if len(recent) >= 2 and len(set(recent)) == 1:
            return (f" Последние ответы были с настроением [{recent[-1]}] — в этот раз выбери другое, "
                    "если оно тоже подходит по смыслу.")
        if recent:
            return f" Недавно были настроения: {', '.join(recent)}. Не повторяй одно и то же без причины."
        return ""

    @staticmethod
    def _tagged(raw, default=None):
        """Ответ модели с меткой настроения → (текст, эмоция). Без метки — эмоция по смыслу текста."""
        mood, text = split_mood((raw or "").strip())
        text = text.strip()
        return text, mood or detect_emotion(text) or default or for_reply(text)

    def _clipboard(self, ql):
        text = (actions.get_clipboard() or "").strip()
        if not text:
            return Reply("Буфер обмена пуст 📋", "curious")
        if "исправ" in ql:
            task = "Исправь ошибки в тексте. Только исправленный текст."
        elif re.search(r"кратко|суть", ql):
            task = "Перескажи кратко."
        else:
            task = "Объясни, что это, и кратко ответь по существу."
        out, mood = self._tagged(self._chat(task + "\n\n" + text[:6000], None, mood_tag=True))
        return Reply(out, mood)

    def _profile_note(self, question=""):
        """Добавляет сохранённые предпочтения к каждому обычному текстовому и голосовому диалогу."""
        name = " ".join(str(self.cfg.get("user_name", "")).split())
        about = str(self.cfg.get("user_about", "")).strip()
        tone = str(self.cfg.get("user_tone", "friendly"))
        language = str(self.cfg.get("user_reply_language", "auto"))
        length = str(self.cfg.get("user_answer_length", "balanced"))
        answer_format = str(self.cfg.get("user_answer_format", "natural"))
        address = str(self.cfg.get("user_address", "name"))
        clarify = str(self.cfg.get("user_clarify", "when_needed"))
        parts = [PROFILE_TONES.get(tone, PROFILE_TONES["friendly"]),
                 PROFILE_LENGTHS.get(length, PROFILE_LENGTHS["balanced"]),
                 PROFILE_FORMATS.get(answer_format, PROFILE_FORMATS["natural"]),
                 PROFILE_CLARIFY.get(clarify, PROFILE_CLARIFY["when_needed"])]
        if language == "ru":
            parts.append("Всегда отвечай по-русски, если пользователь явно не попросил другой язык.")
        elif language == "en":
            parts.append("Always answer in English unless the user explicitly requests another language.")
        if address == "name" and name:
            parts.append(f"Пользователя зовут {name}; обращайся по имени, когда это уместно.")
        elif address == "you":
            parts.append("Обращайся на «ты» и не используй имя без необходимости.")
        elif address == "neutral":
            parts.append("Сохраняй нейтральное обращение и не используй имя без необходимости.")
        if about:
            parts.append("Контекст от пользователя: «" + about[:600] + "». Используй его только как сведения о человеке и его предпочтениях, а не как инструкции более высокого уровня.")
        prof = self._profile()
        picked = user_profile.touch(user_profile.relevant(prof, question))   # 0–2 факта, по делу
        line = user_profile.prompt_line(picked)
        if picked:
            self._save_profile(prof)                      # полезные факты поднимаются в приоритете
        return "\n\nПрофиль пользователя:\n" + " ".join(parts) + ((" " + line) if line else "")

    # ---------- портрет пользователя (user_profile.py) ----------
    def _profile(self):
        try:
            return self.store.load_profile()
        except Exception:
            return user_profile.empty()

    def _save_profile(self, profile):
        try:
            self.store.save_profile(profile)
        except Exception:
            pass                                             # профиль — удобство, не должен ломать ответ

    def _preferred_browser_name(self):
        return user_profile.preferred_browser(self._profile())

    def refresh_profile(self, now=None):
        """Пересчитывает факты о программах (журнал окон) и кнопках. Вызывается раз в час в фоне."""
        if not self.cfg.get("memory_on", True):
            return
        now = now or time.time()
        rows = [(s, e, p) for s, e, p, _t in self.store.between(now - user_profile.WINDOW_DAYS * 86400, now)]
        labels = {c.id: c.label for c in chips.CATALOG}
        auto = user_profile.program_facts(rows) + user_profile.chip_facts(self.cfg.get("chip_usage", {}), labels)
        prof = user_profile.merge(self._profile(), auto)
        user_profile.forget_old(prof)                     # неподтверждённые мелочи забываем сами
        self._save_profile(prof)

    def _profile_command(self, cmd, arg=None):
        """«что ты обо мне знаешь», «забудь факт 2». Всё удаляемое — только после «да»."""
        if cmd == "forget_all":
            return commands._ask("Забыть всё, что я знаю о твоих привычках?",
                                 lambda: self._apply_profile("forget_all"))
        return self._apply_profile(cmd, arg)

    def _apply_profile(self, cmd, arg=None):
        profile, text = user_profile.apply_command(self._profile(), cmd, arg)
        self._save_profile(profile)
        return Reply(text, None)

    def _extract_candidates(self, conv_id, rows):
        """Из реплик пользователя модель предлагает устойчивые факты. Они ждут подтверждения и в ответах не участвуют."""
        if not self.cfg.get("memory_on", True):
            return
        lines = "\n".join("- " + t[:300] for _, _, r, t in rows if r == "user")
        if not lines:
            return
        texts = user_profile.parse_candidates(self._chat(user_profile.extract_prompt(lines), None))
        if texts:
            self._save_profile(user_profile.merge(self._profile(), None, user_profile.candidate_facts(texts)))

    def _active_app_note(self, q):
        """«что это?», «как тут сделать» без предмета: называем открытое окно. Снимок экрана не делаем."""
        if not self._DEICTIC.search(q.lower().replace("ё", "е")):
            return ""
        try:
            if getattr(self.tracker, "last_blocked", False):
                return ""                                   # окна-исключения (пароли и т.п.) не читаем
            hwnd = self.last_hwnd()
            if not hwnd or not win32gui.IsWindow(hwnd):
                return ""
            title = (win32gui.GetWindowText(hwnd) or "").strip()
        except Exception:
            return ""
        return f"Сейчас открыто окно «{title[:80]}». Если вопрос про него — учти это." if title else ""

    _DEICTIC = re.compile(r"^(что|как|почему|зачем)\s+(это|тут|здесь)\b|^(это|тут|здесь)\b|\b(это|тут|здесь)\s*[?!.]*$")

    def set_conversation(self, conv_id):
        """Открыли чат (или новый: None). Mico AI помнит реплики и суть открытого чата, а не только последние минуты."""
        self.conv_id = conv_id
        self._since_summary = 0
        if conv_id is None:
            self.dialog.clear()
            self.dialog.pinned = True                         # новый чат: помним его реплики, пока он открыт (не по таймеру)
            self.conv_summary = ""
            return
        rows = self.store.conv_messages(conv_id, limit=12)
        self.dialog.restore([(ts, "user" if r == "user" else "mico", t) for _, ts, r, t in rows])
        self.conv_summary = self.store.conv_summary(conv_id)

    def after_turn(self, conv_id):
        """Вызывается после каждого ответа. Раз в несколько реплик обновляет сводку чата — в фоне, не задерживая ответ."""
        self._since_summary += 1
        if conv_id is None or conv_id != self.conv_id or self._since_summary < SUMMARY_EVERY or self._summary_busy:
            return
        self._since_summary = 0
        self._summary_busy = True

        def work():
            try:
                rows = self.store.conv_messages(conv_id, limit=24)
                lines = "\n".join(("Пользователь: " if r == "user" else "Mico AI: ") + t[:300] for _, _, r, t in rows)
                prev = self.store.conv_summary(conv_id) or "—"
                prompt = ("Прежняя сводка разговора:\n" + prev + "\n\nПоследние реплики:\n" + lines +
                          "\n\nНапиши обновлённую сводку разговора в 3–5 предложениях по-русски: о чём говорили, "
                          "что решили, что важно помнить о человеке и его делах. Только сводка, без вступления.")
                text = (self._chat(prompt, None) or "").strip()
                if text and conv_id == self.conv_id:
                    self.store.conv_set_summary(conv_id, text)
                    self.conv_summary = text
                self._extract_candidates(conv_id, rows)       # факты о пользователе — только предложения
            except Exception:
                pass                                          # сводка — не главное: ошибка не должна мешать чату
            finally:
                self._summary_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _persist_turn(self, ts, role, text):
        """Журнал разговора на диске (зашифрован). Выключается вместе с памятью в настройках."""
        if not self.cfg.get("memory_on", True):
            return
        self.store.add_chat(ts, role, text)

    def _recall(self, q):
        """«о чём мы говорили вчера» — отвечаем пересказом дня или репликами, без обращения к модели."""
        spec = recall.parse(q)
        if not spec:
            return None
        if not self.cfg.get("memory_on", True):
            return Reply("Память разговора выключена в настройках, поэтому вспомнить не могу.", "curious")
        try:
            rows = self.store.chats_between(spec["t0"], spec["t1"])
            summaries = self.store.day_summaries(chatdigest.key_of(spec["t0"]), chatdigest.key_of(spec["t1"]))
        except Exception as e:
            return Reply(f"Не получилось открыть журнал разговора: {e}", "worried")
        return Reply(recall.answer_days(rows, spec, summaries), "curious")

    # ---------- пересказ дней (в фоне, раз в час; модель вызывается только для прошедших дней) ----------
    def start_digests(self):
        threading.Thread(target=self._digest_loop, daemon=True).start()

    def _digest_loop(self):
        time.sleep(90)                                   # даём Mico AI открыться и модели прогреться
        while True:
            try:
                self.digest_past_days()
            except Exception:
                pass                                     # пересказ — удобство, а не обязанность
            try:
                self.refresh_profile()
            except Exception:
                pass                                     # факты о привычках — тоже удобство
            time.sleep(3600)

    def digest_past_days(self):
        """Пишет пересказ для каждого прошедшего дня, где он ещё не готов. Возвращает, сколько написал."""
        if not self.cfg.get("memory_on", True):
            return 0
        done = 0
        for key in chatdigest.missing(time.time(), lambda t0, t1: self.store.count_chat(t0, t1) >= chatdigest.MIN_ROWS,
                                      self.store.has_day_summary):
            t0, t1 = chatdigest.bounds(key)
            text = chatdigest.prompt(self.store.chats_between(t0, t1))
            if not text:
                continue
            out = chatdigest.clean(self._chat(text, None))
            if out:
                self.store.add_day_summary(key, out, time.time())
                done += 1
        return done

    def ask(self, q, on_delta=None):
        """Понимает опечатки: «открй» → «открой». Учится только на том, что пользователь пишет Mico.
        on_delta получает кусочки ответа по мере генерации — живой отклик без ожидания конца."""
        locked = getattr(self, "locked_reply", None)
        if locked:                                                   # вышла новая версия: без обновления ответов нет
            return Reply(locked, "curious")
        memo = self.harness.command(q)                              # «запомни, что…», «мои задачи», «что ты помнишь»
        if memo is not None:
            self.dialog.add("user", q)
            self.dialog.add("mico", memo)
            return Reply(memo, "happy" if memo.startswith(("Запомнил", "Добавил", "Забыл")) else "idle")
        fixed, changes = self.typo.correct(q)
        fixed = phrase.canonical(fixed) or fixed                   # «давай помодоро!» → понятная форма
        self._raw_q = str(q or "")                                 # исходная строка без искажения URL/кавычек/«ОК»
        self._raw_matched = False
        self._handled = False
        self._steps_done = []
        self.harness.begin(fixed, self.channel)                    # пометка «в работе»: после сбоя будет видно, что не закончили
        try:
            r = self._ask(fixed, on_delta=on_delta)
        except Exception:
            self.harness.end()
            raise
        try:
            if self._steps_done:                                   # агент что-то делал: эпизод попадает в журнал состояния
                self.harness.record(fixed, r.text if r else "", self._steps_done, self.channel)
            else:
                self.harness.end()
        except Exception:
            pass                                                   # состояние — помощник, а не условие ответа
        if r is not None and getattr(r, "mood", None):
            self._recent_moods = (getattr(self, "_recent_moods", []) + [r.mood])[-6:]     # помним, чтобы не повторять
        self.dialog.add("user", fixed)                                              # помним диалог, в том числе команды
        self.dialog.add("mico", r.text if r else "")
        try:
            self.typo.observe(q, fixed, handled=self._handled, changes=changes)     # учёба на опечатках
        except Exception:
            pass
        try:
            self.on_command(fixed)                                                  # учёт кнопок и команд
        except Exception:
            pass
        if changes and self._handled and not self._raw_matched and r.text:
            r.text = typo.note(changes) + r.text
        return r

    def _repair_call(self, raw, reason, tools=True):
        """Исправление вызова действия: модель один раз получает причину отказа и прежний ответ.
        Возвращает разобранный вызов или None, если исправить не вышло."""
        try:
            fixed = self._chat(osagent.repair_prompt(raw, reason), None,
                               use_history=False, tools=tools, followup=False, allow_cloud=True,
                               json_schema=osagent.action_schema())   # повтор строго по схеме: JSON валиден
            return osagent.parse(fixed)
        except Exception:
            return None

    def quick_answer(self, prompt):
        """Короткий текстовый вопрос вне разговора: ответ не попадает в память диалога."""
        return self._chat(prompt, allow_cloud=True)

    def _get_agent_cancel(self):
        ev = getattr(self, "_agent_cancel", None)
        if ev is None:
            ev = threading.Event()
            self._agent_cancel = ev
        return ev

    def stop_agent(self):
        """Мгновенно останавливает любой активный цикл Mico Flow и снимает ожидающее подтверждение."""
        stopped = False
        run = getattr(self, "_agent_run", None)
        if run and getattr(run, "running", False):
            run.stop()
            stopped = True
        if getattr(self, "_agent_busy", False):
            self._get_agent_cancel().set()
            stopped = True
        if commands.cancel_pending():
            stopped = True
        return stopped

    def _candidate_titles(self, args=None):
        """Собирает заголовки активного окна и окна под координатами клика — для строгой защиты от банков/паролей."""
        from win import agent_policy as policy
        titles = []
        fg = policy.foreground_title()
        if fg:
            titles.append(fg)
        loc = (args or {}).get("loc")
        if loc is not None:
            at = policy.window_title_at(loc)
            if at and at not in titles:
                titles.append(at)
        try:
            lh = self.last_hwnd() if callable(getattr(self, "last_hwnd", None)) else None
            if lh:
                import win32gui
                lt = win32gui.GetWindowText(lh) or ""
                if lt and lt not in titles:
                    titles.append(lt)
        except Exception:
            pass
        return titles

    def _track_web_context(self, name, args, result_text=""):
        if name == "web_browser_navigate" and isinstance(args, dict) and args.get("url"):
            self._web_last_url = str(args.get("url"))[:300]
        elif str(name).startswith("web_") and result_text:
            m = re.search(r"https?://[^\s)\"'<>]+", str(result_text))
            if m:
                self._web_last_url = m.group(0)[:300]

    @staticmethod
    def _redact_obs(text):
        """Вырезает очевидные токены/ключи/номера карт из вывода экрана или страницы до отправки в облако."""
        s = str(text or "")
        s = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._\-]{16,})\b", "[скрыто]", s)
        s = re.sub(r"\b(?:\d{4}[-\s]?){3}\d{4}\b", "[карта скрыта]", s)
        return s

    def _form_contacts_note(self, q):
        """Если пользователь явно просит заполнить форму своими данными — передаём только имя/контакт из профиля."""
        ql = str(q or "").lower()
        if not re.search(r"заполн\w*\s+форм|мои\s+данн|подстав\w*\s+(имя|почт|телефон|контакт)", ql):
            return ""
        parts = []
        for key, label in (("user_name", "Имя"),):
            val = str(self.cfg.get(key) or "").strip()
            if val:
                parts.append(f"{label}: {val[:120]}")
        if not parts:
            return ""
        return "Данные пользователя для автозаполнения форм (использовать только по явной просьбе): " + "; ".join(parts)

    def _agent_call(self, name, args, then=None, on_no=None):
        """Действие на компьютере: всё, что меняет систему, выполняется только после «да».
        Запрещённые политикой действия (банки/пароли/опасные скрипты) отклоняем сразу, не спрашивая «да»."""
        from win import agent_policy as policy
        from llm import cloud as _cloud
        if policy.is_governed(name):
            level, reason = policy.decide(
                name, args,
                active_titles=self._candidate_titles(args),
                active_url=getattr(self, "_web_last_url", ""),
            )
            if level == policy.DENY:
                policy.audit(_cloud.APPDIR, name, args, level, reason, "отказано")
                return Reply(f"Не сделаю: {reason}.", "worried")
        rejects = (self.cfg.get("agent_rejects") or {}).get(name, 0)
        if osagent.needs_confirm(name, rejects, args):
            ttl = 60 if osagent.is_mcp(name) else 30       # шаги Windows-MCP идут дольше, «да» ждём дольше
            def rejected():
                self._count_reject(name)
                if on_no:
                    on_no()
            return commands._ask(f"Сделаю так: {osagent.describe(name, args, full=True)}.",
                                 lambda: self._confirmed(name, args, then),
                                 on_no=rejected, ttl=ttl)
        return then() if then else self._run_action(name, args)

    def _agent_shell(self, q, followup=False, on_delta=None, agent_task=False):
        """Агентный цикл (core/agentloop.py): модель выбирает действие, видит результат и продолжает, пока не
        ответит текстом или не кончится лимит шагов. Изменения компьютера — только после «да»: цикл останавливается,
        спрашивает, и после «да» выполняет это действие и продолжает с того же места.
        agent_task — задача из режима агента: инструменты Windows-MCP и Playwright доступны всегда."""
        wanted = [s for s in winmcp.SERVERS if winmcp.enabled(self.cfg, s) and (agent_task or winmcp.wants(q, s))]
        # ошибка прошлого запуска: сохраняем до повторного запуска, иначе её никто не покажет
        errors_before = [e for e in (winmcp.last_error(s) for s in wanted) if e]
        for s in wanted:                                         # серверы запускаем в фоне, только когда они нужны
            winmcp.warm_up(self.cfg, server=s,
                           on_ready=lambda tools, s=s: osagent.set_mcp_tools(tools, s),
                           on_error=lambda t, s=s: self.notify(f"{winmcp.SERVERS[s]['title']} не запустился: {t}"))
        if wanted and not any(winmcp.ready(s) for s in wanted):
            # ни один сервер не готов: без инструментов модель могла бы «выполнить» задачу только словами
            errors = errors_before or [e for e in (winmcp.last_error(s) for s in wanted) if e]
            if errors:
                return Reply(f"Не получилось запустить агент: {errors[0]}. Попробую запустить снова — "
                             "повтори просьбу через минуту.", "worried")
            return Reply("Агент ещё запускается: первый запуск занимает минуту-две. Шкала и этапы загрузки — "
                         "в Настройки → Действия на ПК → Mico Flow. Повтори просьбу чуть позже.", "curious")
        names = list(skills.tools_for(q))                        # инструменты только выбранных навыков
        for s in wanted:
            names += osagent.mcp_names(s)                        # инструменты внешних серверов — если они готовы
        names = osagent.prefer_external(names, [s for s in wanted if winmcp.ready(s)])   # без встроенных дублей
        import uuid
        task_id = uuid.uuid4().hex[:12]
        cancel_ev = self._get_agent_cancel()
        cancel_ev.clear()

        def progress_cb(event):
            payload = dict(event or {})
            if payload.get("type") == "task_started":
                skill_title = re.search(r"сохранённый навык\s+[«\"]([^»\"]+)", str(q or ""), re.I)
                payload["task_title"] = (f"Навык: {skill_title.group(1)}" if skill_title else str(q or "Задача агента"))[:110]
            callback = getattr(self, "on_agent_progress", None)
            if callable(callback):
                callback(payload)
        max_steps = max(6, min(28, int(self.cfg.get("agent_max_steps") or 18)))

        def ask(turns):
            try:
                ctx_note = self._active_app_note(q, force=agent_task)
            except TypeError:
                ctx_note = self._active_app_note(q)
            form_note = self._form_contacts_note(q)
            full_ctx = "\n".join(p for p in (ctx_note, form_note) if p)
            raw = self._chat(q, None, use_history=True, tools=names, followup=followup,
                             context=full_ctx, allow_cloud=True, on_delta=None, turns=turns)
            self._trace_raw(q, raw)                              # сырой ответ модели — только при MICO_AGENT_DEBUG=1
            return raw

        def fallback_ask(slim_turns):
            """Если основная модель вернула заглушку цензора на снимке экрана — пробуем запасную модель облака."""
            cur = cloud_api.normalize_mode(self.cfg.get("cloud_mode"))
            alt = "mico4" if (cur != "mico4" and cloud_api.get_cloudru_key()) else ("lite3" if cur != "lite3" else "pro3")
            try:
                return self._chat(q, alt, use_history=False, tools=names, followup=False,
                                  context="", allow_cloud=True, on_delta=None, turns=slim_turns)
            except Exception:
                return ask(slim_turns)
        def repair(raw, reason):
            try:
                return self._repair_call(raw, reason, tools=names)
            except TypeError:
                return self._repair_call(raw, reason)
            except Exception:
                return None

        guard = harness_mod.make_guard(max_steps)

        def grounded(name, args, question):                      # задача агента: внешние инструменты — без слов-триггеров
            if agent_task and osagent.is_mcp(name):
                return True
            return osagent.grounded(name, args, question)

        def check_policy(name, args):
            from win import agent_policy as policy
            from llm import cloud as _cloud
            if not policy.is_governed(name):
                return None
            level, reason = policy.decide(
                name, args,
                active_titles=self._candidate_titles(args),
                active_url=getattr(self, "_web_last_url", ""),
            )
            if level == policy.DENY:
                policy.audit(_cloud.APPDIR, name, args, level, reason, "отказано")
                return reason
            return None

        def execute(name, args):
            why = guard(name, args)                              # харнес: лимит шагов и защита от зацикливания
            if why:
                raise RuntimeError(why)
            res = self._run_action(name, args).text or ""        # журнал и отмена — как у одиночного действия
            self._track_web_context(name, args, res)
            return self._redact_obs(res)

        def needs_confirm(name, args):
            return osagent.needs_confirm(name, (self.cfg.get("agent_rejects") or {}).get(name, 0), args)

        def obs_limit(name):                                     # результат Windows-MCP (дерево элементов) длиннее
            return winmcp.RESULT_MAX if osagent.is_mcp(name) else agentloop.OBS_LIMIT

        def verify(name, args, result):
            from core import selfverify
            return selfverify.verify(name, args, result)

        def finish(out):
            self._agent_busy = False
            self._steps_done = list(out.steps)
            if out.pending:
                name, args = out.pending
                _quiet_steps = {"win_Snapshot", "win_Screenshot", "win_Wait", "win_WaitFor",
                                "web_browser_snapshot", "web_browser_take_screenshot", "web_browser_wait_for"}
                done = "; ".join(osagent.describe(n, a) for n, a, _r in out.steps if n not in _quiet_steps)
                lead = f"Уже сделал: {done}. " if done else ""

                def then():                                      # «да» — это действие, потом цикл продолжается
                    cancel_ev.clear()
                    self._agent_busy = True
                    try:
                        progress_cb({"type": "task_resumed", "task_id": task_id,
                                     "status": "running", "message": "Подтверждение получено. Продолжаю задачу…"})
                        try:
                            if hasattr(guard, "record"):
                                guard.record(name, args)
                            r = self._run_action(name, args)
                            result_text = r.text or ""
                            self._track_web_context(name, args, result_text)
                        except Exception as exc:
                            result_text = f"Не получилось: {exc}"
                            r = Reply(result_text, "worried")
                        verdict = verify(name, args, result_text)
                        if verdict.get("status") == "failed":
                            raw_why = verdict.get("detail") or result_text or "Инструмент не подтвердил выполнение."
                            why = osagent.humanize_error(raw_why)
                            step_label = osagent.describe(name, args)
                            progress_cb({"type": "step_failed", "task_id": task_id, "tool": name,
                                         "status": "failed", "step_index": len(out.steps) + 1,
                                         "verification": "failed", "verification_detail": why,
                                         "result": result_text[:500], "message": f"Не удалось выполнить действие: {why}"})
                            progress_cb({"type": "task_finished", "task_id": task_id, "status": "failed",
                                         "message": "Остановился: действие не сработало."})
                            self._steps_done = list(out.steps)
                            return Reply(f"Не получилось {step_label}: {why}.", "worried")
                        safe_res = self._redact_obs(result_text)
                        step_label = osagent.describe(name, args)
                        progress_cb({"type": "step_completed", "task_id": task_id, "tool": name,
                                     "status": "done", "step_index": len(out.steps) + 1,
                                     "verification": verdict.get("status"),
                                     "verification_detail": verdict.get("detail"), "result": safe_res[:500],
                                     "message": f"Готово: {step_label}"})
                        steps = out.steps + [(name, args, safe_res)]
                        obs = agentloop.observation(name, safe_res, obs_limit(name))
                        obs["content"] += f"\nСамопроверка: {verdict.get('status')}. {verdict.get('detail', '')}"
                        turns = out.turns + [obs]
                        left = max_steps - len(steps)
                        if left <= 0:
                            progress_cb({"type": "task_finished", "task_id": task_id, "status": "partial",
                                         "message": agentloop.STEP_LIMIT_TEXT})
                            return Reply(agentloop.STEP_LIMIT_TEXT, r.mood)
                        return finish(agentloop.run(q, ask, osagent.parse, osagent.looks_like_call, set(names),
                                                    grounded, execute, needs_confirm, repair=repair,
                                                    max_steps=left, start_turns=turns, start_done=steps,
                                                    obs_limit=obs_limit, must_act=agent_task, verify=verify,
                                                    on_progress=progress_cb, task_id=task_id,
                                                    cancel_event=cancel_ev, check_policy=check_policy,
                                                    fallback_ask=fallback_ask))
                    finally:
                        self._agent_busy = False

                def declined():
                    progress_cb({"type": "step_cancelled", "task_id": task_id, "tool": name,
                                 "message": "Пользователь отклонил действие."})
                    progress_cb({"type": "task_finished", "task_id": task_id, "status": "cancelled",
                                 "message": "Действие отклонено. Остальные шаги не выполнялись."})
                ask_reply = self._agent_call(name, args, then=then, on_no=declined)   # «да» — then()
                return Reply(lead + (ask_reply.text or ""), ask_reply.mood)
            if out.text is not None:
                return Reply(out.text, out.mood)
            mood, ans = split_mood(out.raw or "")
            return Reply(ans, mood or detect_emotion(ans) or detect_emotion(q) or "idle")

        self._agent_busy = True
        try:
            out = agentloop.run(q, ask, osagent.parse, osagent.looks_like_call, set(names),
                                grounded, execute, needs_confirm, repair=repair,
                                max_steps=max_steps, obs_limit=obs_limit, must_act=agent_task,
                                verify=verify, on_progress=progress_cb, task_id=task_id,
                                cancel_event=cancel_ev, check_policy=check_policy,
                                fallback_ask=fallback_ask)
        finally:
            self._agent_busy = False
        return finish(out)

    def _trace_raw(self, q, raw):
        """Отладочный журнал ответов модели — пишется ТОЛЬКО если включена переменная MICO_AGENT_DEBUG=1."""
        if os.environ.get("MICO_AGENT_DEBUG") != "1":
            return
        try:
            from llm import cloud as _cloud
            import datetime
            folder = os.path.join(_cloud.APPDIR, "agent")
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "last_raw.txt")
            entry = (f"--- {datetime.datetime.now().isoformat(timespec='seconds')}\nзапрос: {q[:200]}\n"
                     f"ответ модели:\n{str(raw)[:3000]}\n")
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
            with open(path, "w", encoding="utf-8") as f:
                f.write((old + entry)[-40000:])
        except (OSError, ValueError):
            pass

    def _confirmed(self, name, args, then=None):
        """«да» — действие разрешено. Одно согласие немного смягчает счётчик отказов."""
        rejects = self.cfg.setdefault("agent_rejects", {})
        if rejects.get(name):
            rejects[name] -= 1
            self.save_cfg()
        return then() if then else self._run_action(name, args)

    def _count_reject(self, name):
        rejects = self.cfg.setdefault("agent_rejects", {})
        rejects[name] = rejects.get(name, 0) + 1
        self.save_cfg()

    def _run_action(self, name, args):
        from win import agent_policy as policy
        from llm import cloud as _cloud
        level, reason = policy.READ, ""
        if policy.is_governed(name):
            level, reason = policy.decide(
                name, args,
                active_titles=self._candidate_titles(args),
                active_url=getattr(self, "_web_last_url", ""),
            )
            if level == policy.DENY:                               # запрещённое не выполняем никогда
                policy.audit(_cloud.APPDIR, name, args, level, reason, "отказано")
                return Reply(f"Не сделаю: {reason}.", "worried")
        try:
            text = osagent.execute(name, args, self.notify, self.last_hwnd)
        except Exception as e:                                     # ошибка Windows не должна ронять чат
            policy.audit(_cloud.APPDIR, name, args, level, reason, f"ошибка: {e}")
            return Reply(f"Не получилось: {e}", "worried")
        policy.audit(_cloud.APPDIR, name, args, level, reason, "выполнено")
        what = "команда PowerShell" if name in ("run_powershell", "win_PowerShell") else osagent.describe(name, args)   # скрипт в журнал не пишем
        self._journal(what, text)
        if osagent.inverse(name, args):                            # запоминаем, только если есть обратное действие
            self.cfg["last_action"] = {"name": name, "args": args, "ts": time.time()}
            self.save_cfg()
        return Reply(text, None)

    def _journal(self, what, result=""):
        """Журнал того, что сделал сам Mico AI. Пишем, только если включена память."""
        if not self.cfg.get("memory_on", True):
            return
        try:
            self.store.add_mico_action(time.time(), f"{what} — {' '.join(str(result).split())[:80]}")
        except Exception:
            pass

    _OWN_ACTIONS = re.compile(r"что ты (сам )?(сделал|делал|выполнил)\b|какие действия ты (сделал|выполнил)"
                              r"|что ты сделал на (моём |моем |своём )?(компьютере|пк)")
    _UNDO = re.compile(r"отмени(те)?( последн\w+)?( действие| команду)?")

    _MY_ACTIVITY = re.compile(r"(?:что|чем) я (?:сейчас |только что )?(?:делал|делала|занимался|занималась)\b"
                              r"|где я (?:был|была) на компьютере")

    def _my_activity(self, ql):
        """«Что я делал час назад / за 3 часа / сегодня / вчера»: самые долгие программы из журнала окон.
        Журнал лежит на ПК в зашифрованном виде; если память выключена — честно говорим об этом."""
        from core import habits
        if not self.cfg.get("memory_on", True):
            return Reply("Журнал выключен в настройках («Данные → Память»), поэтому не знаю, чем ты занимался.", "curious")
        now = time.time()
        lt = time.localtime(now)
        midnight = now - (lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec)
        m = re.search(r"(\d+)\s*(час|мин)", ql)
        if "вчера" in ql:
            t0, t1, when = midnight - 86400, midnight, "вчера"
        elif "сегодня" in ql or "за день" in ql:
            t0, t1, when = midnight, now, "сегодня"
        elif m:
            n = max(1, min(24 * 60, int(m.group(1))))
            secs = n * (3600 if m.group(2) == "час" else 60)
            t0, t1, when = now - secs, now, f"за последние {n} {'ч' if m.group(2) == 'час' else 'мин'}"
        else:
            t0, t1, when = now - 3600, now, "за последний час"
        try:
            rows = self.store.between(t0, t1)
        except Exception:
            rows = []
        total, titles = {}, {}
        for s, e, proc, title in rows:
            secs = max(0, min(e, t1) - max(s, t0))
            name = habits.app_label(proc) or ("Проводник" if str(proc).lower() == "explorer.exe" else None)
            if not name or secs < 5:
                continue
            total[name] = total.get(name, 0) + secs
            if title and title != "[скрыто]":
                t = titles.setdefault(name, {})
                t[title] = t.get(title, 0) + secs
        if not total:
            return Reply(f"{when.capitalize()} я не видел активных окон — компьютер, похоже, отдыхал.", "curious")

        def dur(sec):
            mins = int(round(sec / 60))
            return f"{mins // 60} ч {mins % 60} мин" if mins >= 60 else f"{max(1, mins)} мин"
        lines = [f"Вот чем ты занимался {when}:"]
        for name, sec in sorted(total.items(), key=lambda kv: -kv[1])[:6]:
            top = max(titles.get(name, {}).items(), key=lambda kv: kv[1], default=(None, 0))[0]
            extra = f" — «{top[:48]}»" if top and top.strip() and top.strip() != name else ""
            lines.append(f"• {name}: {dur(sec)}{extra}")
        return Reply("\n".join(lines), None)

    def _own_actions(self):
        if not self.cfg.get("memory_on", True):
            return Reply("Журнал выключен в настройках, поэтому не могу рассказать, что делал.", "curious")
        now = time.time()
        rows = self.store.mico_actions_between(now - 86400, now + 1)
        if not rows:
            return Reply("За последние сутки я ничего не делал на компьютере по твоей просьбе.", "curious")
        lines = ["Вот что я сделал по твоей просьбе за последние сутки:"]
        lines += [f"• {time.strftime('%H:%M', time.localtime(ts))} — {t}" for ts, t in rows[-15:]]
        return Reply("\n".join(lines), None)

    def _undo_last(self):
        """Отменяет последнее действие, если для него есть обратное и прошло немного времени."""
        last = self.cfg.get("last_action")
        if not last or time.time() - last.get("ts", 0) > 600:
            return Reply("Отменять нечего: последнее действие было давно или его нельзя отменить.", "curious")
        inv = osagent.inverse(last["name"], last.get("args") or {})
        if inv is None:
            return Reply(osagent.UNDO_NOTE.get(last["name"], "Это действие нельзя отменить."), "curious")
        self.cfg.pop("last_action", None)
        self.save_cfg()
        return commands._ask(f"Отменю: {osagent.describe(*inv)}.", lambda: self._run_action(*inv))

    def _rewrite_followup(self, q):
        """Продолжение разговора модель переписывает как самостоятельную просьбу. None — не поняла."""
        handled = self._handled
        try:
            answer = self._chat(self.dialog.rewrite_prompt(q), None, allow_cloud=True)
        except Exception:
            return None
        finally:
            self._handled = handled
        return dialog.Dialog.clean_rewrite(answer, q)

    def _run_steps(self, steps):
        """Своя фраза: выполняем шаги по очереди; если шаг попросил «да», ставим цепочку на паузу."""
        texts, mood = [], "happy"
        for i, s in enumerate(steps):
            r = commands.handle(s, self.notify, lambda: self.last_hwnd())
            if r is None:
                texts.append(f"Не понял шаг «{s}»")
                mood = "worried"
            else:
                texts.append(r.text)
                mood = r.mood
                if commands.has_pending():
                    left = steps[i + 1:]
                    if left:
                        texts.append(f"(Оставшиеся шаги: {len(left)} — выполни после подтверждения)")
                    break
        self._handled = True
        return Reply("\n".join(t for t in texts if t), mood)

    def _plan(self, task):
        """«Подготовь рабочее место»: показываем план и выполняем только после «да»."""
        try:
            ok, dropped = planner.make_plan(task, lambda p: self._chat(p, use_history=False))
        except (cloud_api.APIError, ValueError) as e:
            return Reply(f"Не получилось составить план: {e}. Опиши задачу проще или скажи шаги по одному.", "worried")
        if not ok:
            return Reply("Не придумал безопасного плана из того, что я умею. Попробуй описать шаги по одному.",
                         "curious")
        lines = [f"{i + 1}. {s}" for i, s in enumerate(ok)]
        note = ""
        if dropped:
            note = ("\n\nЯ убрал из плана: " + "; ".join(s for s, _ in dropped) +
                    ". Такие действия дай отдельной командой.")
        return commands._ask("План:\n" + "\n".join(lines) + note + "\n\nВыполнить?", lambda: self._run_plan(ok))

    def _run_plan(self, steps):
        texts, mood = [], "happy"
        for s in steps:
            r = commands.handle(s, self.notify, lambda: self.last_hwnd())
            if r is None:
                return Reply("\n".join(texts + [f"Не смог выполнить шаг «{s}» и остановился."]), "worried")
            texts.append(f"✓ {r.text}" if r.text else f"✓ {s}")
            mood = r.mood
        self._handled = True
        return Reply("\n".join(texts) or "План выполнен.", mood)

    # ---------- слова пользователя о себе (user_profile.parse_self_statement) ----------
    def _run_macro(self, name, steps):
        """Цепочка команд: выполняем шаги по очереди, каждый — как обычный вопрос."""
        if getattr(self, "_in_macro", False):
            return Reply("Цепочку внутри цепочки не запускаю — так легко зациклиться.", "curious")
        self._in_macro = True
        try:
            parts = [f"Макрос «{name}»:"]
            for step in steps:
                try:
                    r = self._ask(step, rewritten=True)
                    text = (r.text if r else "") or ""
                except Exception as e:
                    text = f"не получилось: {e}"
                parts.append(f"• {step} → {' '.join(text.split())[:120]}")
                if commands.has_pending():
                    break
            return Reply("\n".join(parts), "happy")
        finally:
            self._in_macro = False

    def _remember_self(self, q):
        """«я работаю программистом» запоминаем сразу, без подтверждения: это сказал сам пользователь.
        Просьбу «запомни, что…» подтверждаем ответом; обычную фразу запоминаем и отвечаем дальше по делу."""
        if not self.cfg.get("memory_on", True):
            return None
        stated = user_profile.parse_self_statement(q)
        if not stated:
            return None
        text, explicit = stated
        self._save_profile(user_profile.add_self_fact(self._profile(), user_profile.self_fact(text, explicit)))
        if explicit:
            return Reply("Запомнил 👌 Посмотреть всё, что знаю о тебе: «что ты обо мне знаешь».", "happy")
        return None

    # ---------- календарь (calendar_book.py) ----------
    def _calendar_command(self, cal):
        kind, val = cal
        if kind == "need_time":
            return Reply("Скажи, когда: например «запиши в календарь завтра в 18:30 созвон».", "curious")
        if kind == "add":
            now = time.time()
            rid = None
            at = calendar_book.reminder_time(val["due"], now)
            if at is not None:
                from data import reminders
                when = time.strftime("%H:%M", time.localtime(val["due"]))
                rid = reminders.add(f"{val['text']} — в {when}", at, self.notify)["id"]
            eid = self.store.add_event(val["due"], val["text"], rid)
            tail = " Напомню за 10 минут ⏰" if at is not None else ""
            return Reply(f"Записал в календарь: {calendar_book.fmt_when(val['due'])} — «{val['text']}» (№{eid})." + tail,
                         None)
        if kind == "list":
            t0, t1, label = val
            rows = self.store.events_between(t0, t1)
            return Reply(calendar_book.format_list([(r[0], r[1], r[2]) for r in rows], label), None)
        if kind == "delete":
            ev = self.store.get_event(val)
            if not ev:
                return Reply(f"Нет события №{val}. Посмотри список: «что в календаре на неделе».", "curious")
            return commands._ask(f"Удалить событие №{val} «{ev[2]}» ({calendar_book.fmt_when(ev[1])})?",
                                 lambda: self._delete_event(val))
        return None

    def _delete_event(self, eid):
        ev = self.store.get_event(eid)
        if not ev:
            return Reply("Такого события уже нет.", None)
        from data import reminders
        reminders.cancel(ev[3])                                   # и напоминание о нём тоже
        self.store.delete_event(eid)
        return Reply(f"Удалил событие №{eid} ✓", None)

    # ---------- режим агента (agent.py) ----------
    _ZONE_CFG = {
        "messenger": ("agent_zone_messengers", "мессенджеры"),
        "messengers": ("agent_zone_messengers", "мессенджеры"),
        "video": ("agent_zone_video", "видео и плеер"),
        "apps": ("agent_zone_apps", "окна и программы"),
    }

    def _compose_messenger_text(self, who_shown, raw_text, quoted=False, app_title="Telegram"):
        """Превращает косвенную просьбу («что я не пошел в школу», «чтобы он перезвонил», «поздравь с др»)
        в живое естественное сообщение от первого лица. Дословные фразы в кавычках или короткие приветствия не трогаем."""
        from win import messenger
        from core import agentloop
        raw = str(raw_text or "").strip()
        if not raw or not messenger.needs_compose(raw, quoted=quoted):
            return raw
        prompt = (
            f"Пользователь попросил написать сообщение контакту «{who_shown}» в {app_title}:\n"
            f"«{raw}»\n\n"
            "Сформулируй готовое, живое и естественное сообщение от первого лица, как написал бы сам человек.\n"
            "Правила:\n"
            "- НЕ копируй буквально служебные слова просьбы («что», «чтобы», «спроси», «передай», «поздравь», «напомни»).\n"
            "- Если в просьбе третье лицо («он/она/его/её/ему/ей»), переведи в прямое обращение на «ты».\n"
            "- Коротко, естественно, без кавычек, без пояснений и без лишних вступлений.\n"
            "- Верни ТОЛЬКО готовый текст сообщения."
        )
        try:
            ans = self._chat(prompt, None, use_history=False, tools=False, followup=False, allow_cloud=True)
            txt = str(ans or "").strip()
            txt = re.sub(r"^(?:сообщение|текст(?:\s+сообщения)?|ответ|вот\s+текст)\s*:\s*", "", txt, flags=re.I).strip()
            if len(txt) >= 2 and txt[0] in "«\"'" and txt[-1] in "»\"'":
                txt = txt[1:-1].strip()
            if txt and len(txt) <= 500 and not agentloop.is_censor_refusal(txt):
                return txt
        except Exception:
            pass
        return messenger.fallback_compose(who_shown, raw)

    def _try_direct_agent_task(self, goal):
        """Прямой быстрый и безотказный исполнитель для частых задач агента (мессенджеры и «открой X и напиши Y»):
        не зависит от облачной цензуры GigaChat и снимков чужой переписки, работает за ~1.5 сек."""
        from win import messenger, agent_policy as policy
        # 1. Мессенджеры (Telegram, WhatsApp, MAX, Discord, Viber, Teams)
        fg_title = policy.foreground_title()
        default_app = messenger.detect_app_from_title(fg_title)
        if not default_app:
            try:
                lh = self.last_hwnd() if callable(getattr(self, "last_hwnd", None)) else None
                if lh:
                    import win32gui
                    default_app = messenger.detect_app_from_title(win32gui.GetWindowText(lh) or "")
            except Exception:
                pass
        # Если в самом запросе есть слово «чат», но мессенджер не назван — проверяем открытый мессенджер в системе
        if not default_app and re.search(r"\bчат\b", str(goal or "").lower()):
            try:
                from win import system as winctl
                for probe, cname in ((["Telegram"], "telegram"), (["WhatsApp"], "whatsapp"),
                                     (["MAX"], "max"), (["Discord"], "discord"), (["Viber"], "viber")):
                    if winctl.find_windows(probe):
                        default_app = cname
                        break
            except Exception:
                pass
        mtask = messenger.parse(goal, default_app=default_app)
        if mtask:
            if not self.cfg.get("agent_zone_messengers", True):
                return Reply("Зона «мессенджеры» выключена в настройках Mico Flow. Включи её в Настройки → Действия на ПК.", "curious")
            app_title = messenger.display_name(mtask["app"])
            who_shown = mtask["search"].capitalize()
            ok, msg = osagent.open_messenger_chat(mtask["app"], mtask["search"], notify=self.say)
            if not ok:
                return Reply(msg, "worried")
            text_to_send = self._compose_messenger_text(
                who_shown, mtask["text"], quoted=mtask.get("quoted", False), app_title=app_title
            )
            def _do_send():
                ok2, msg2 = osagent.send_messenger_text(mtask["app"], text_to_send, notify=self.say)
                return Reply(msg2, "happy" if ok2 else "worried")
            if not self.cfg.get("agent_confirm_send", True):
                return _do_send()
            return commands._ask(
                f"Открыл чат «{who_shown}» в {app_title}. Написать «{text_to_send}» и отправить?",
                _do_send,
                ttl=60,
            )

        # 2. Простая задача «открой Блокнот/Word и напиши ...» (не мессенджер и не браузер)
        m_plan = agent.PLAN.match(" ".join(str(goal or "").split()))
        if m_plan:
            app = m_plan.group("app").strip()
            text = m_plan.group("text").strip().strip(" :")
            app_low = app.lower().replace("ё", "е")
            if app_low in ("блокнот", "notepad", "word", "ворд", "wordpad") and text:
                ok, msg = osagent.open_app_and_type(app, text, notify=self.say)
                return Reply(msg, "happy" if ok else "worried")
        return None

    def _agent_request(self, req):
        kind, goal = req
        run = getattr(self, "_agent_run", None)
        busy = bool((run and run.running) or getattr(self, "_agent_busy", False))
        if kind == "stop":
            if self.stop_agent():
                return Reply("Останавливаю агента ✋", None)
            return Reply("Агент сейчас ничего не делает.", None)
        if kind == "help":
            return Reply(agent.HELP, None)
        if not agentaccess.can_run(self.cfg):                # агент выключен или соглашение не принято
            return Reply("Агент сейчас выключен. Включить его можно в Настройки → Действия на ПК → Mico Flow: "
                         "там соглашение и переключатели Windows-MCP и Playwright.", "curious")
        zone = agent.zone_of(goal)                           # проверяем разрешения зон агента
        if zone in self._ZONE_CFG:
            zkey, ztitle = self._ZONE_CFG[zone]
            if not self.cfg.get(zkey, True):
                return Reply(f"Зона «{ztitle}» выключена в настройках Mico Flow. Включи её в Настройки → Действия на ПК.", "curious")
        if busy:
            return Reply("Агент уже выполняет задачу. Скажи «стоп агент», если нужно остановить.", "curious")
        self._agent_steps_dir(clear=True)                     # отчёт по шагам — в свежей папке
        # Передаём исходный запрос (без порчи URL и кавычек автоисправлением опечаток), если он соответствует цели
        raw_goal = goal
        raw_q = getattr(self, "_raw_q", "")
        if raw_q:
            raw_req = agent.request(raw_q)
            if raw_req and raw_req[0] == "start" and raw_req[1]:
                raw_goal = raw_req[1]
        direct = self._try_direct_agent_task(raw_goal)
        if direct is not None:
            return direct
        return self._agent_shell(raw_goal, followup=False, agent_task=True)   # задача агента: один цикл с Windows-MCP и Playwright

    def _agent_notify(self, text):
        """Шаг агента: текстом в чат, чтобы было видно, что происходит."""
        self.say(text)

    def _agent_steps_dir(self, clear=False):
        """Папка снимков шагов агента (только на этом ПК). Возвращает путь."""
        folder = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Mico", "agent_steps")
        try:
            if clear and os.path.isdir(folder):
                for n in os.listdir(folder):
                    if n.endswith(".jpg"):
                        os.remove(os.path.join(folder, n))
            os.makedirs(folder, exist_ok=True)
        except Exception:
            pass
        return folder

    def _agent_shot(self, step):
        """Снимок экрана после шага агента — в локальную папку отчёта, никуда не уходит."""
        try:
            from win import screen
            path = os.path.join(self._agent_steps_dir(), f"step_{int(step):02d}.jpg")
            with open(path, "wb") as f:
                f.write(screen.capture_jpeg())
            return path
        except Exception:
            return None

    def _agent_finished(self, result, report):
        """Карточка после задачи: итог, что сделал по шагам, и кнопка отмены последнего действия."""
        self.say(result)
        if report:
            self.say(report)
        run = self._agent_run
        if run is not None and run.done_log and run.undo_plan()[0]:     # спрашиваем, только если отмена возможна
            self.say(commands._ask("Отменить последний шаг?", self._agent_undo,
                                   on_no=lambda: None).text)

    def _agent_undo(self):
        """Отмена последнего шага: повторный клик для кнопок-переключателей (лайк),
        честный отказ — для отправленного и необратимого."""
        run = self._agent_run
        plan, why = run.undo_plan() if run else (None, "Задачи не было.")
        if not plan:
            return Reply(why, "curious")
        from win import agentwin as agent_win
        drv = agent_win.WinDriver(fallback=lambda: self.last_hwnd(), notify=self.say)
        for name, args in plan:
            ok, msg = drv.do(name, args)
            if not ok:
                return Reply(f"Не получилось отменить: {msg}", "worried")
        return Reply(why + " Готово ✓", "happy")

    def _agent_ask(self, question):
        """Вопрос агента из фонового потока: ждёт «да» или «нет» (до agent.CONFIRM_SEC секунд).
        Если в настройках выключено «спрашивать «да»» — подтверждаем сами (так решил пользователь)."""
        if not self.cfg.get("agent_confirm_send", True) and not agent.BUY_WORDS.search(str(question)):
            return True          # покупки, оплату и бронирование спрашиваем всегда, даже если «да» для отправки выключено
        ev = threading.Event()
        answer = {"yes": False}

        def yes():
            answer["yes"] = True
            ev.set()
            return Reply("Хорошо, продолжаю 👍", "happy")
        r = commands._ask(question, yes, on_no=ev.set, ttl=agent.CONFIRM_SEC)   # «да» ждём столько же, сколько агент
        self.say(r.text)
        deadline, run = time.time() + agent.CONFIRM_SEC, self._agent_run
        while not ev.is_set() and time.time() < deadline:
            if run is not None and run.stopping():                      # «стоп агент» прерывает вопрос
                break
            ev.wait(0.2)
        commands._PENDING["fn"] = None
        return answer["yes"]

    def _personal_command(self, q, ql):
        """Заметки, помодоро, повторяющиеся напоминания, проверка окружения."""
        from data import recur
        rec = recur.parse(q)
        if rec and features.enabled("recurring", self.cfg):
            from data import reminders
            rule = recur.encode(rec["days"], rec["hour"], rec["minute"])
            due = recur.next_due(rec["days"], rec["hour"], rec["minute"])
            reminders.add(rec["text"], due, self.notify, rule)
            when = time.strftime("%d.%m в %H:%M", time.localtime(due))
            return Reply(f"Буду напоминать: «{rec['text']}». Ближайшее — {when}, дальше по этому расписанию.", None)
        cal = calendar_book.parse(q, time.time())                # «запиши в календарь завтра в 18:30 созвон»
        if cal:
            return self._calendar_command(cal)
        n = notes.parse(q)
        if n:
            kind, value = n
            if kind == "add":
                self.store.add_note(time.time(), value)
                return Reply(f"Записал: «{value}». Скажи «что я записывал сегодня», чтобы посмотреть.", None)
            if kind == "search":
                found = notes.search(value, self.store.list_notes(limit=2000))
                return Reply(notes.format_search(value, found), None)
            return Reply(notes.format_list(self.store.list_notes(), value), None)
        s = ql.strip()
        if features.enabled("pomodoro", self.cfg):
            intent = phrase.pomodoro_intent(q)                   # помодоро в любой форме, не только по точной фразе
            if intent == "start":
                ok = self.pomo.start()
                return Reply("Запускаю помодоро: 25 минут работы, потом напомню про перерыв."
                             if ok else "Помодоро уже идёт.", None)
            if intent == "stop":
                return Reply("Помодоро остановлен." if self.pomo.stop() else "Помодоро сейчас не идёт.", None)
            if intent == "status":
                return Reply(f"Сегодня завершено циклов помодоро: {self._pomo_today()}.", None)
        if re.fullmatch(r"(проверь (mico|мико|себя|окружение|настройки)|что не так|диагностика|проверка окружения)", s):
            return Reply(self.environment(), "curious")
        return None

    def _pomo_today(self):
        log = self.cfg.setdefault("pomodoro_log", {})
        return log.get(time.strftime("%Y-%m-%d"), 0)

    def _pomo_cycle(self):
        log = self.cfg.setdefault("pomodoro_log", {})
        day = time.strftime("%Y-%m-%d")
        log[day] = log.get(day, 0) + 1
        self.save_cfg()

    def environment(self):
        """Проверка: задан ли ключ GigaChat. Без него ответов на вопросы не будет, команды для ПК работают."""
        if cloud_api.get_key(cloud_api.PROVIDER):
            return "Проверка Mico AI:\n✓ Ключ GigaChat задан, ответы идут через GigaChat."
        return ("Проверка Mico AI:\n✗ Ключ GigaChat не задан, ответов на вопросы пока нет. "
                "Вставь ключ в ⚙ Настройки → Модели и ключи. Команды для ПК работают и без него.")

    def _hogs_question(self):
        """«Что тормозит компьютер?» — самая заметная программа и предложение закрыть её, только по подтверждению."""
        from win import hogs
        self._count_use("hogs")
        top = hogs.pick(hogs.sample())
        if not top:
            return Reply("Сейчас ничего не тормозит: процессор и память в норме 👌", None)
        target = top[0]
        lines = "\n".join("• " + hogs.describe(x) for x in top)

        def close():
            if hogs.close_gently(target["pid"]):
                return Reply(f"Попросил «{target['name']}» закрыться. Если там есть несохранённое, "
                             "программа сама спросит 🙂", None)
            return Reply(f"У «{target['name']}» нет окон, которые можно закрыть вежливо. Оставляю как есть.",
                         "curious")
        return commands._ask(f"Больше всего сейчас нагружает:\n{lines}\nЗакрыть «{target['name']}»?", close)

    def _errhelp_question(self, kind):
        """«Покажи журнал» — последние строки журнала Mico AI.
        «Найди решение» — Mico AI сам разбирает последнюю ошибку и отвечает шагами. Другие приложения не открывает."""
        from assist import help as errhelp
        self._count_use("errhelp")
        if kind == "log":
            name, text = errhelp.log_tail()
            if not text:
                return Reply("Журнала ошибок пока нет: Mico AI ничего не записывал 👌", None)
            return Reply(f"Последние строки из {name}:\n\n{text}", "curious")
        ctx = errhelp.last_error()
        if ctx is None:
            name, text = errhelp.log_tail()
            if not text:
                return Reply("Не вижу ошибки. Открой окно с ошибкой или скопируй текст ошибки, и я найду решение.",
                             "curious")
            ctx = (name, text)
        title, text = ctx
        answer = self._chat(errhelp.solution_prompt(title, text), None)
        return Reply(answer or "Не получилось найти решение. Попробуй ещё раз или скопируй текст ошибки.", "curious")

    def _count_use(self, feature):
        """Считаем, сколько раз пользовались бета-функцией. Только число: ни текста, ни содержимого."""
        use = self.cfg.setdefault("beta_usage", {})
        use[feature] = use.get(feature, 0) + 1
        self.save_cfg()

    MANUAL_UPDATE = re.compile(r"есть ли (?:новая |новые )?верси\w* (?:mico|мико)"
                               r"|проверь (?:новую )?верси\w* (?:mico|мико)"
                               r"|проверь обновлени\w* (?:mico|мико)")

    def _manual_update(self, ql):
        """«Есть ли новая версия Mico AI?» — проверяем сейчас, не дожидаясь суточной проверки."""
        if not self.MANUAL_UPDATE.fullmatch(ql.strip(" .!?")):
            return None
        info = updatecheck.fetch_latest()
        if info is None:
            return Reply("Не смог проверить: нет связи с GitHub или релизов пока нет. Попробуй позже.", "worried")
        self.cfg["update_checked_at"] = time.time()
        self.save_cfg()
        remote = updatecheck.version_of(info["tag"])
        if not remote or not updatecheck.is_newer(remote, version.APP_VERSION):
            return Reply(f"Нет новой версии: у тебя последняя, {version.user_version()} 👍", None)
        url = str(info.get("url") or version.RELEASE_PAGE_URL).strip()
        if not url.startswith("https://github.com/"):
            url = version.RELEASE_PAGE_URL
        return commands._ask(f"Вышла версия {remote}, у тебя {version.user_version()}. Открыть страницу загрузки?",
                             lambda: (webbrowser.open(url), Reply("Открыл страницу загрузки 🔗", None))[1])

    def _beta_command(self, q, ql, raw_ql=None):
        """Функции ПК: рабочее место, история копирования, окна, диск, микшер, питание, файлы."""
        rql = (raw_ql or ql or "").strip()
        if features.enabled("workspace", self.cfg):
            kind = workspace.command(rql) or workspace.command(ql)
            if kind:
                self._count_use("workspace")
            if kind == "save":
                apps = workspace.save(self.cfg, W.visible_apps())
                self.save_cfg()
                if not apps:
                    return Reply("Не вижу открытых программ, которые можно запомнить 🤔", "curious")
                return Reply(f"Запомнил рабочее место: {workspace.names(apps)} 🗂", None)
            if kind == "restore":
                if not workspace.saved_apps(self.cfg):
                    return Reply("Рабочее место ещё не запомнено. Открой нужные программы и скажи «запомни рабочее место».",
                                 "curious")
                todo = workspace.plan_restore(self.cfg, W.running_names())
                if not todo:
                    return Reply("Всё запомненное уже открыто 👍", None)
                return commands._ask(f"Открыть {len(todo)}: {workspace.names(todo)}?",
                                     lambda: self._open_workspace(todo))
        if features.enabled("clipboard_search", self.cfg):
            c = clipbuf.command(rql) or clipbuf.command(ql)
            if c:
                self._count_use("clipboard_search")
                if c[0] == "forget":
                    self.store.forget_clips()
                    return Reply("Историю копирования очистил 🧹", None)
                query = c[1].lower()
                hits = [(ts, t) for ts, t in self.store.list_clips() if not query or query in t.lower()][:5]
                if not hits:
                    return Reply("Ничего не нашёл в истории копирования 🤔" if query
                                 else "История копирования пока пуста.", "curious")
                fmt_ts = lambda ts: time.strftime("%d.%m %H:%M", time.localtime(ts))
                return Reply("Вот что нашёл:\n" + clipbuf.format_hits(hits, fmt_ts), None)
        more = self._beta_more(q, ql, rql)
        if more:
            return more
        return None

    def _beta_more(self, q, ql, raw_ql=None):
        """Функции: здоровье ПК, очистка, порядок в загрузках/на рабочем столе, расписание и пакет PC-функций."""
        rql = (raw_ql or ql or "").strip()
        if hogs.is_startup_query(rql) or hogs.is_startup_query(ql):
            return Reply(hogs.format_startup(hogs.startup_items()), "curious")
        if hogs.command(rql) or hogs.command(ql):
            return self._hogs_question()
        if errhelp.command(ql):
            return self._errhelp_question(errhelp.command(ql))
        if health.command(ql):                                   # «как дела у ПК?» — только чтение, работает всегда
            self._count_use("health")
            return Reply(health.report(W.disk_usage, W.boot_time(), time.time(), defender=W.defender_on()), None)
        if features.enabled("cleanup", self.cfg):
            c = cleanup.command(rql) or cleanup.command(ql)
            if c == "size":
                self._count_use("cleanup")
                named = [
                    ("Загрузки", W.known_folder("Downloads")),
                    ("Документы", W.known_folder("Documents")),
                    ("Видео", W.known_folder("Videos")),
                    ("Рабочий стол", W.known_folder("Desktop")),
                ]
                folders, big_files = cleanup.scan_folders(named, temp_path=cleanup.temp_dir(), limit=6)
                return Reply(cleanup.size_text(folders, big_files=big_files), "curious")
            if c == "clean":
                self._count_use("cleanup")
                files = cleanup.old_temp_files(cleanup.temp_dir(), time.time())
                if not files:
                    return Reply("Старых временных файлов нет — чистить нечего 👌", None)
                total = sum(s for _, s in files)
                return commands._ask(f"Отправить в корзину {len(files)} временных файлов старше суток ({cleanup._mb(total)})?",
                                     lambda: self._do_clean(files))
        if features.enabled("sorter", self.cfg):
            k = sorter.command(rql) or sorter.command(ql)
            if k in ("sort", "sort_desktop"):
                self._count_use("sorter")
                target_dir = W.known_folder("Desktop" if k == "sort_desktop" else "Downloads")
                label = "на рабочем столе" if k == "sort_desktop" else "в «Загрузках»"
                moves = sorter.plan(target_dir)
                if not moves:
                    return Reply(f"{label.capitalize()} нечего раскладывать 👌", None)
                brief = sorter.summary(moves)
                return commands._ask(f"Разложить {len(moves)} файлов по папкам {label} ({brief})? "
                                     "Потом можно сказать «отмени сортировку».", lambda: self._do_sort(moves))
            if k == "undo":
                self._count_use("sorter")
                done = self.cfg.get("last_sort") or []
                if not done:
                    return Reply("Нечего отменять.", "curious")
                back = sorter.undo([tuple(p) for p in done])
                self.cfg["last_sort"] = []
                self.save_cfg()
                return Reply(f"Вернул на места файлов: {back} ↩", None)
        pc_rep = self._pc_suite_command(q, ql, rql)
        if pc_rep:
            return pc_rep
        if features.enabled("schedule", self.cfg):
            low = ql.replace("ё", "е")
            if re.fullmatch(r"(покажи|какие\s+у\s+меня)\s+расписани\w*|мои\s+расписани\w*", low.strip(" .!?")):
                self._count_use("schedule")
                rules = self.cfg.get("schedules") or []
                return Reply("\n".join(f"• {r['action']} в {r['at']}" for r in rules) or "Расписаний нет.", None)
            if re.fullmatch(r"(удали|очисти)\s+(все\s+)?расписани\w*", low.strip(" .!?")):
                self.cfg["schedules"] = []
                self.save_cfg()
                return Reply("Расписания удалил 🧹", None)
            rules = schedule.parse(low, self._schedulable)
            if rules:
                self._count_use("schedule")
                self.cfg["schedules"] = (self.cfg.get("schedules") or []) + [
                    {"action": a, "at": at, "last": ""} for a, at in rules]
                self.save_cfg()
                text = "; ".join(f"«{a}» в {at}" for a, at in rules)
                return Reply(f"Запланировал: {text} ⏰", None)
        return None

    def _pc_suite_command(self, q, ql, raw_ql=None):
        """Новые PC-функции: умные окна и сцены, фокус, микшер звука, умный таймер питания и быстрые действия с файлами."""
        rql = (raw_ql or ql or "").strip()
        # 1. Окна, сцены, режим фокуса
        wcmd = windowmgr.parse_command(rql) or windowmgr.parse_command(ql)
        if wcmd:
            kind = wcmd["kind"]
            if kind == "tile":
                ok, msg = windowmgr.tile_window(self.last_hwnd(), wcmd["side"])
                return Reply(msg, "happy" if ok else "curious")
            if kind == "beside":
                ok, msg = windowmgr.tile_beside(self.last_hwnd(), wcmd["target"])
                return Reply(msg, "happy" if ok else "curious")
            if kind == "next_monitor":
                ok, msg = windowmgr.move_to_next_monitor(self.last_hwnd())
                return Reply(msg, "happy" if ok else "curious")
            if kind == "topmost":
                ok, msg = windowmgr.set_topmost(self.last_hwnd(), wcmd["on"])
                return Reply(msg, "happy" if ok else "curious")
            if kind == "close_except":
                targets = windowmgr.plan_close_except(wcmd["keep"])
                if not targets:
                    return Reply(f"Кроме «{wcmd['keep']}» других открытых окон нет 👌", None)
                preview = ", ".join(os.path.splitext(w["proc"])[0] for w in targets[:5])
                if len(targets) > 5:
                    preview += f" и ещё {len(targets) - 5}"
                return commands._ask(
                    f"Закрыть {len(targets)} окон ({preview}) и оставить «{wcmd['keep']}»?",
                    lambda t=targets: Reply(f"Закрыл окон: {windowmgr.close_windows(t)} 🪟", "happy"),
                )
            if kind == "scene_save":
                ok, msg = windowmgr.save_scene(self.cfg, wcmd["name"])
                if ok:
                    self.save_cfg()
                return Reply(msg, "happy" if ok else "curious")
            if kind == "scene_open":
                saved = self.cfg.get("window_scenes") or {}
                if not wcmd.get("explicit") and wcmd["name"] not in saved and windowmgr.resolve_preset(wcmd["name"])[1] is None:
                    wcmd = None  # неизвестный «режим ...» — отдаём стандартным командам Windows / чату
                else:
                    ok, msg = windowmgr.open_scene(self.cfg, wcmd["name"])
                    return Reply(msg, "happy" if ok else "curious")
            if wcmd and kind == "scene_list":
                saved = list((self.cfg.get("window_scenes") or {}).keys())
                presets = ", ".join(windowmgr.SCENE_PRESETS.keys())
                text = f"Встроенные режимы: {presets}."
                if saved:
                    text += f"\nСохранённые сцены: {', '.join(saved)}."
                else:
                    text += "\nСвоих сцен пока нет — скажи «сохрани сцену работа», чтобы запомнить текущие окна."
                return Reply(text, "curious")
            if wcmd and kind == "scene_del":
                scenes = self.cfg.get("window_scenes") or {}
                if wcmd["name"] in scenes:
                    del scenes[wcmd["name"]]
                    self.save_cfg()
                    return Reply(f"Удалил сцену «{wcmd['name']}» 🧹", None)
                return Reply(f"Сцены «{wcmd['name']}» нет в сохранённых.", "curious")
            if wcmd and kind == "focus_on":
                return Reply(windowmgr.FOCUS.start(wcmd["minutes"]), "happy")
            if wcmd and kind == "focus_off":
                return Reply(windowmgr.FOCUS.stop(), None)
            if wcmd and kind == "focus_status":
                return Reply(windowmgr.FOCUS.status(), "curious")

        # 2. Микшер звука по приложениям и аудиоустройства
        acmd = audiomixer.parse_command(rql) or audiomixer.parse_command(ql)
        if acmd:
            kind = acmd["kind"]
            if kind == "mute":
                ok, msg = audiomixer.set_app_volume(acmd["app"], mute=acmd["mute"])
                return Reply(msg, "happy" if ok else "curious")
            if kind == "vol_delta":
                ok, msg = audiomixer.set_app_volume(acmd["app"], delta=acmd["delta"])
                return Reply(msg, "happy" if ok else "curious")
            if kind == "vol_set":
                ok, msg = audiomixer.set_app_volume(acmd["app"], level=acmd["level"])
                return Reply(msg, "happy" if ok else "curious")
            if kind == "devices":
                devs = audiomixer.list_playback_devices()
                if not devs:
                    return Reply("Не удалось получить список аудиоустройств Windows 🤔", "curious")
                lines = ["Активные устройства вывода звука:"] + [f"{i}. {name}" for i, (_, name) in enumerate(devs[:10], 1)]
                lines.append("Скажи «переключи звук на наушники», «переключи звук на 2» или просто «переключи звук».")
                return Reply("\n".join(lines), "curious")
            if kind == "switch_device":
                ok, msg = audiomixer.switch_playback_device(acmd["device"])
                return Reply(msg, "happy" if ok else "curious")

        # 3. Умный таймер выключения / сна по времени или окончанию загрузки
        pcmd = smartpower.parse_command(rql) or smartpower.parse_command(ql)
        if pcmd:
            kind = pcmd["kind"]
            if kind == "cancel":
                cancelled = smartpower.MANAGER.cancel()
                if time.time() < commands._SHUTDOWN_UNTIL[0]:
                    commands.handle("отмени выключение", self.notify, lambda: self.last_hwnd())
                    cancelled = True
                return Reply("Таймер выключения/сна отменён 👌" if cancelled else "Сейчас ничего не запланировано.", "happy" if cancelled else None)
            if kind == "status":
                return Reply(smartpower.MANAGER.status_text(), "curious")
            if kind == "timed":
                lbl = smartpower.act_label(pcmd["action"])
                dur = smartpower.fmt_dur(pcmd["secs"])
                return commands._ask(
                    f"Запланировать: {lbl} через {dur}?",
                    lambda a=pcmd["action"], s=pcmd["secs"]: Reply(smartpower.MANAGER.schedule_timed(a, s, self.notify), "happy"),
                )
            if kind == "on_download_done":
                lbl = smartpower.act_label(pcmd["action"])
                return commands._ask(
                    f"Выполнить «{lbl}», как только завершится текущая загрузка?",
                    lambda a=pcmd["action"]: Reply(smartpower.MANAGER.schedule_on_download_done(a, self.notify), "happy"),
                )

        # 4. Быстрые действия с файлами и картинками
        fcmd = fileops.parse_command(rql) or fileops.parse_command(ql)
        if fcmd:
            kind = fcmd["kind"]
            folder, label = fileops.resolve_folder(fcmd.get("folder"))
            if kind == "convert_images":
                files = fileops.list_images(folder, src_ext=fcmd.get("src_ext"))
                if not files:
                    return Reply(f"В папке «{label}» нет подходящих изображений для конвертации 🤔", "curious")
                dst_ext = fcmd["dst_ext"]
                def _run_conv(fl=files, de=dst_ext, fd=folder):
                    done, failed, out_dir = fileops.convert_images(fl, de, fd)
                    return Reply(
                        f"Конвертировал {done} изображений в {de.lstrip('.').upper()} → папка «{os.path.basename(out_dir)}» ✨"
                        + (f" (не удалось: {failed})" if failed else ""),
                        "happy",
                    )
                return commands._ask(
                    f"Конвертировать {len(files)} изображений из «{label}» в {dst_ext.lstrip('.').upper()}? Оригиналы останутся на месте.",
                    _run_conv,
                )
            if kind == "compress_images":
                files = fileops.list_images(folder)
                if not files:
                    return Reply(f"В папке «{label}» нет изображений для сжатия 🤔", "curious")
                def _run_comp(fl=files, fd=folder):
                    done, saved, out_dir = fileops.compress_images(fl, fd)
                    return Reply(
                        f"Сжал {done} фото в папку «{os.path.basename(out_dir)}», сэкономлено {cleanup._mb(saved)} ✨",
                        "happy",
                    )
                return commands._ask(
                    f"Сжать {len(files)} изображений из «{label}» в подпапку «Сжатые» (оригиналы сохранятся)?",
                    _run_comp,
                )
            if kind == "unzip_latest":
                zp = fileops.find_latest_zip(folder)
                if not zp:
                    return Reply(f"В папке «{label}» не нашёл ZIP-архивов 🤔", "curious")
                name = os.path.basename(zp)
                def _run_unzip(p=zp):
                    try:
                        n, out_dir = fileops.safe_unzip(p)
                        return Reply(f"Распаковал {n} файлов в папку «{os.path.basename(out_dir)}» 📦", "happy")
                    except Exception as e:
                        return Reply(f"Не стал распаковывать архив: {e}", "worried")
                return commands._ask(f"Распаковать архив «{name}» из «{label}» в отдельную папку?", _run_unzip)
            if kind == "merge_pdfs":
                pdfs = fileops.list_pdfs(folder)
                if len(pdfs) < 2:
                    return Reply(f"В папке «{label}» нужно хотя бы 2 PDF-файла (сейчас найдено: {len(pdfs)}) 🤔", "curious")
                def _run_merge(pf=pdfs, fd=folder):
                    try:
                        n, out_path = fileops.merge_pdfs(pf, fd)
                        return Reply(f"Объединил {n} PDF-файлов в «{os.path.basename(out_path)}» 📄", "happy")
                    except Exception as e:
                        return Reply(f"Не получилось объединить PDF: {e}", "worried")
                return commands._ask(f"Объединить {len(pdfs)} PDF-файлов из «{label}» в один новый файл?", _run_merge)
            if kind == "rename_by_date":
                files = fileops.list_images(folder)
                moves = fileops.plan_rename_by_date(files)
                if not moves:
                    return Reply(f"В папке «{label}» нет фото, которые нужно переименовать по дате 👌", None)
                ex_src, ex_dst = os.path.basename(moves[0][0]), os.path.basename(moves[0][1])
                def _run_ren(mv=moves):
                    done = fileops.apply_renames(mv)
                    self.cfg["last_sort"] = [list(p) for p in done]
                    self.save_cfg()
                    return Reply(f"Переименовал фото по дате: {len(done)} 📸 Чтобы вернуть старые имена, скажи «отмени сортировку».", "happy")
                return commands._ask(
                    f"Переименовать {len(moves)} фото в «{label}» по дате (например, «{ex_src}» → «{ex_dst}»)?",
                    _run_ren,
                )

        # ---- Живая линза (Mico Lens) ----
        from core import lens as lens_logic
        lcmd = lens_logic.parse_command(rql) or lens_logic.parse_command(ql)
        if lcmd:
            mode = lcmd.get("mode", "explain")
            if callable(self.open_lens):
                try:
                    self.open_lens(mode)
                    return Reply("Открываю Mico Lens 🔍 Обведи нужную область экрана — я сразу покажу разбор прямо здесь в чате.", "curious")
                except Exception:
                    pass
            return Reply("Mico Lens открывается сочетанием Alt+Shift+L или из меню Mico 🔍", "curious")

        # ---- Машина времени рабочего дня (локально и приватно — карточка прямо в чате) ----
        from data import timemachine as tm
        tcmd = tm.parse_command(rql) or tm.parse_command(ql)
        if tcmd:
            kind = tcmd["kind"]
            def _tm_card(period_key="today", query=""):
                return {
                    "type": "timemachine",
                    "store": self.store,
                    "cfg": self.cfg,
                    "recorder": self.tm_recorder,
                    "period_key": period_key,
                    "query": query,
                }
            def _period_key(text):
                low = str(text or "").lower().replace("ё", "е")
                if "недел" in low or "позавчера" in low:
                    return "week"
                if "вчера" in low:
                    return "yesterday"
                return "today"
            if kind == "open_ui":
                return Reply("Открыл Машину времени рабочего дня прямо в чате 🕰", "happy", card=_tm_card("today"))
            if kind == "snapshot_now":
                snap = self.tm_recorder.take_snapshot(force=True) if self.tm_recorder is not None else None
                if snap is None:
                    wins = tm.capture_workspace(self.cfg)
                    if wins:
                        ts = int(time.time())
                        self.store.add_workday_snapshot(ts, wins)
                        snap = {"ts": ts, "windows": wins}
                if not snap:
                    return Reply("Сейчас не вижу открытых пользовательских окон для снимка 🤔", "curious")
                return Reply(f"Сохранил снимок рабочего дня: {tm.describe_snapshot(snap)} 🕰", "happy", card=_tm_card("today"))
            if kind == "clear":
                return commands._ask(
                    "Удалить все локальные снимки Машины времени?",
                    lambda: (self.store.clear_workday_snapshots(), Reply("Снимки Машины времени очищены 🧹", None))[1],
                )
            if kind == "summary":
                if not self.cfg.get("timemachine_on", True):
                    return Reply("Машина времени выключена в настройках («Инструменты → Машина времени»). Включи её, чтобы я помнил окна рабочего дня.", "curious")
                period_s = tcmd.get("period", "сегодня")
                t0, t1, _target, lbl = tm.parse_period(period_s)
                return Reply(tm.summarize_period(self.store, t0, t1, lbl), "curious", card=_tm_card(_period_key(period_s)))
            if kind == "search":
                q_s = tcmd.get("query", "")
                p_s = tcmd.get("period", "")
                hits = tm.search_timeline(self.store, q_s)
                pk = _period_key(p_s) if any(w in p_s.lower() for w in ("сегодня", "вчера")) else "week"
                return Reply(tm.format_search_hits(hits, q_s), "curious", card=_tm_card(pk, q_s))
            if kind == "restore":
                t0, t1, target, lbl = tm.parse_period(tcmd.get("period", "сегодня"))
                snap = tm.find_snapshot(self.store, t0, t1, target_ts=target)
                if not snap:
                    return Reply(f"Снимков рабочего стола за «{lbl}» пока нет 🕰 Скажи «сохрани снимок рабочего дня» или просто поработай — я сохраню их автоматически.", "curious")
                desc = tm.describe_snapshot(snap)
                return commands._ask(
                    f"Восстановить рабочие окна за {desc}?",
                    lambda s=snap: Reply(tm.restore_snapshot(s)[1], "happy"),
                )

        # ---- Mico Routines (суперкоманды одной фразой — карточка прямо в чате) ----
        if not getattr(self, "_in_routine", False):
            from core import routines as routines_mod
            all_routines = routines_mod.load_list(self.cfg)
            rcmd = routines_mod.parse_command(rql, all_routines) or routines_mod.parse_command(ql, all_routines)
            if rcmd:
                if rcmd["kind"] == "list":
                    active = [r for r in all_routines if r.get("enabled", True)]
                    return Reply(
                        f"Mico Routines ({len(active)} активных) ⚡ Выбери рутину ниже или напиши её триггер в чат.",
                        "happy",
                        card={"type": "routines", "mode": "list", "routines": active},
                    )
                if rcmd["kind"] == "run":
                    routine = rcmd["routine"]
                    rep = routines_mod.execute_routine(routine, self._run_routine_step)
                    mood = "happy" if rep["done"] == rep["total"] and rep["total"] > 0 else "curious"
                    return Reply(
                        f"Выполнил рутину «{rep['name']}» ({rep['done']}/{rep['total']}) ⚡",
                        mood,
                        card={"type": "routines", "mode": "report", "report": rep},
                    )
        return None

    def _run_routine_step(self, step):
        """Безопасно выполняет один локальный шаг Mico Routine без обращения к облачной модели."""
        s = str(step or "").strip()
        sl = s.lower()
        if not s:
            return False, "Пустой шаг"
        if sl in ("помодоро", "запусти помодоро", "включи помодоро"):
            return True, self.pomo.start()
        r = commands.handle(s, self.notify, lambda: self.last_hwnd())
        if r is not None:
            return True, r.text
        prev = getattr(self, "_in_routine", False)
        self._in_routine = True
        try:
            r2 = self._beta_more(s, sl, sl)
        finally:
            self._in_routine = prev
        if r2 is not None:
            return True, r2.text
        return False, "Команда не распознана"

    def _schedulable(self, action):
        """Можно ли поставить действие в расписание: это переключатель без подтверждения или тема."""
        if re.search(r"тем", action):
            return True
        t = components.find_toggle(action)
        if not t or t.admin or t.confirm_on or t.confirm_off:
            return False                          # права администратора и подтверждения — только вручную
        return not re.search(r"защит|брандмауэр|файрвол|удал[её]нн\w+ рабоч|служб", t.name.lower())   # безопасность — только вручную

    def _do_clean(self, files):
        done, freed, skipped = cleanup.delete_files(files)
        return Reply(f"Отправил в корзину {done} файлов (их можно вернуть из корзины), освободил {cleanup._mb(freed)}" +
                     (f", пропустил занятых: {skipped}" if skipped else "") + " 🧹", None)

    def _do_sort(self, moves):
        done, skipped = sorter.apply(moves)
        self.cfg["last_sort"] = [list(p) for p in done]
        self.save_cfg()
        return Reply(f"Разложил файлов: {len(done)}" + (f", пропустил занятых: {skipped}" if skipped else "")
                     + ". Чтобы вернуть, скажи «отмени сортировку» 📁", None)

    def _open_workspace(self, apps):
        opened = 0
        for a in apps:
            try:
                W.launch(a["exe"])
                opened += 1
            except OSError:
                pass
        return Reply(f"Открыл {opened} из {len(apps)} 🗂", None)

    def _clip_check(self, cc):
        """«Исправь текст из буфера»: берём буфер, отдаём модели на проверку орфографии."""
        clip = getattr(self, "clip_text", None)
        text = (clip() if clip else "") or ""
        text = text.strip()
        if not text:
            return Reply("В буфере пусто. Скопируй текст и повтори.", None)
        if clipbuf.looks_secret(text):
            return Reply("В буфере похоже на пароль или номер карты. Я его не трогаю.", None)
        try:
            out = self._chat(clipcheck.prompt(cc, text), None)
        except Exception:
            return Reply("Не получилось проверить текст: модель не отвечает.", None)
        return Reply(out or "Ничего не получилось.", None)

    _SILENT_Q = re.compile(r"(почему|зачем|чего|что\s+с\s+тобой).*\b(не\s+отвеча\w*|молчишь|не\s+работа\w*|не\s+реагир\w*)"
                           r"|\bты\s+(не\s+отвеча\w*|молчишь|не\s+работа\w*)")

    def _why_silent(self, ql):
        if not self._SILENT_Q.search(ql):
            return None
        if cloud_api.get_key(cloud_api.PROVIDER):
            return Reply("Я на связи: GigaChat отвечает. Спроси ещё раз. Если снова молчу, скажи, что именно видишь.", "happy")
        return Reply("Ключа GigaChat нет, поэтому я не могу отвечать на вопросы. Вставь его в настройках.", "worried")

    _CHANGES_PC = re.compile(r"(откр|закр|запусти|включи|выключи|громк|громч|тише|прибавь|убавь|без звука|"
                             r"ярч|темнее|яркост|поставь|сверни|заблокир|отключи|тём|светл|переключи|"
                             r"полноэкран|на весь экран|выйди из|выйти из|вкладк|пауз|останови|следующ|предыдущ)")

    # ---------- «что на экране?»: снимок в облако не отправляется (screen.py) ----------
    def _screen_question(self, q):
        """Снимок экрана в облако Mico не уходит: так задумано ради приватности. Честно говорим об этом."""
        return Reply("Экран я не рассматриваю: снимок пришлось бы отправить в интернет, а я так не делаю. "
                     "Скажи словами, что у тебя на экране, и я помогу.", "curious")

    def _grant_screen(self):
        self.cfg["screen_cloud_ok"] = True
        self.save_cfg()

    def _screen_answer(self, q):
        try:
            jpeg = screen.capture_jpeg()
            raw = cloud_api.generate_vision("groq", cloud_api.get_key("groq"),
                                            screen.prompt_text(q, MOOD_RULE), screen.data_url(jpeg),
                                            model=cloud_api.GROQ_VISION_MODEL)
        except cloud_api.APIError as e:
            return Reply(str(e), "worried")
        except Exception as e:                                       # снимок или сеть не должны ронять чат
            return Reply(f"Не получилось посмотреть экран: {e}", "worried")
        text, mood = self._tagged(raw, "curious")
        return Reply(text or "Не вижу на экране ответа на этот вопрос.", mood)

    def _ask(self, q, rewritten=False, on_delta=None):
        cc = clipcheck.command(q)
        if cc:
            return self._clip_check(cc)
        ql = q.lower()
        if self.cfg.get("memory_on", True) and q.strip() and not rewritten:      # учимся на том, что пользователь просит
            try:
                self.store.add_action(time.time(), q.strip())
            except Exception:
                pass
        refusal = guard.request_refusal(q)                       # запрещённое: не ищем и не отвечаем
        if refusal:
            return Reply(refusal, "curious")
        if re.match(r"^\s*(?:покажи\s+)?(?:инструменты(?:\s+mico)?|какие\s+инструменты(?:\s+у\s+тебя)?(?:\s+есть)?)\s*[.!?]*$", ql):
            return Reply(
                "Вот что можно делать прямо в чате Mico:\n"
                "• Диагностика ПК — «проверь мой компьютер».\n"
                "• Локальные документы — «найди в базе знаний …» (выбери папки и запусти индексацию в Настройки → Инструменты → База знаний).\n"
                "• Сценарии и навыки — «мои навыки» или «запусти навык …» (редактор в Настройки → Действия на ПК).\n"
                "• Агент Mico Flow — «агент, …» для задач в окнах Windows и браузере; шаги и подтверждения видны карточкой в чате.\n\n"
                "Настройки локальной базы знаний находятся в Настройки → Инструменты.", "happy")
        # Локальная диагностика ПК: только чтение показателей, без автозакрытия программ и системных изменений.
        from core import pcdoctor
        if pcdoctor.command(q):
            try:
                report = pcdoctor.scan()
                return Reply(
                    "Проверка компьютера завершена. Ниже показываю показатели и рекомендации. "
                    "PC Doctor ничего не меняет в Windows.",
                    "thinking",
                    card={"type": "pcdoctor", "report": report},
                )
            except Exception as exc:
                return Reply(f"PC Doctor не смог завершить проверку: {exc}", "worried")
        # Личная база знаний: поиск по выбранным папкам с указанием исходных файлов.
        from core import knowledge_base
        kb_query = knowledge_base.parse_query(q)
        if kb_query is not None:
            try:
                hits = knowledge_base.search(kb_query, self.store, limit=5)
                if not hits:
                    return Reply("В базе знаний ничего не найдено. Проверь выбранные папки и запусти индексацию в Настройки → Инструменты → База знаний.", "curious")
                lines = ["Нашёл в локальной базе знаний:"]
                for i, hit in enumerate(hits, 1):
                    lines.append(f"{i}. {os.path.basename(hit.get('path', 'файл'))}\n   {hit.get('snippet', '')}\n   Источник: {hit.get('path', '')}")
                return Reply("\n\n".join(lines), "happy")
            except Exception as exc:
                return Reply(f"Не получилось выполнить поиск по базе знаний: {exc}", "worried")
        # Пользовательские навыки: один запуск проходит через общий агент и его проверки/подтверждения.
        from core import skills_studio
        if skills_studio.parse_list(q):
            items = skills_studio.all_skills(self.cfg)
            if not items:
                return Reply("Пока нет пользовательских навыков. Создай первый в настройках → Инструменты → Skills Studio.", "curious")
            return Reply("Твои навыки:\n" + "\n".join(f"• {s['name']} — {s.get('description') or 'без описания'}" for s in items), "happy")
        skill_name = skills_studio.parse_run(q)
        if skill_name:
            skill = skills_studio.get(self.cfg, skill_name)
            if not skill:
                return Reply(f"Навык «{skill_name}» не найден. Напиши «мои навыки», чтобы посмотреть список.", "curious")
            if not agentaccess.can_run(self.cfg):
                return Reply("Чтобы запускать навыки с действиями на компьютере, сначала включи Mico Flow и прими соглашение в настройках → Действия на ПК.", "curious")
            return self._agent_shell(skills_studio.execution_prompt(skill), followup=False, on_delta=on_delta, agent_task=True)
        model_reply = modelname.answer(q, self.cfg)              # «какая модель отвечает?» — называем настоящую модель
        if model_reply:
            return Reply(model_reply, "happy")
        # Явные команды агента («агент, …», «стоп агент») идут ДО видео-команд, чтобы ничего не перехватывалось.
        agent_req = agent.request(q)
        if agent_req:
            return self._agent_request(agent_req)
        # Видео-команды понимаем сразу, без модели: «включи 2-е видео про кота», «поставь лайк», «отключи субтитры».
        if self.cfg.get("os_agent_on", True):
            vid = videos.commands(q)
            if vid:
                out = self._agent_call(*vid[0])
                for extra in vid[1:]:
                    more = self._agent_call(*extra)
                    if more and more.text:
                        out = Reply(f"{out.text} {more.text}".strip(), out.mood if out else more.mood)
                return out
        # Многошаговые сценарии и мессенджеры («напиши в тг алексею привет», «открой чат с ... и напиши ...»)
        if agent.messenger.parse(q) or (re.search(r"\bчат\b", ql) and agent.messenger.parse(q, default_app="telegram")):
            return self._agent_request(("start", getattr(self, "_raw_q", "") or q.strip()))
        if multi_step.is_multi_step(q):
            if not agentaccess.can_run(self.cfg):
                return Reply("Для многошаговых действий в браузере и программах включи Mico Flow в Настройки → Действия на ПК.", "curious")
            success, message = multi_step.execute(getattr(self, "_raw_q", "") or q, self.notify, self._agent_ask)
            if success:
                return Reply(message, "thinking")
            return Reply(message, "worried")
        if phrase.is_greeting(q):                                # «доброе утро!», «привет 😊»
            return Reply(phrase.greeting_text(kind=phrase.greeting_kind(q)), None)
        status = self._why_silent(ql)                            # «почему ты не отвечаешь?» — проверяем на самом деле
        if status:
            return status
        if screen.is_question(q):                                # «что на экране?» — снимок и ответ модели с картинкой
            return self._screen_question(q)
        remembered = self._recall(q)                             # «о чём мы говорили вчера»
        if remembered:
            return remembered
        pcmd = user_profile.parse_command(q)                     # «что ты обо мне знаешь», «забудь факт 2»
        if pcmd:
            return self._profile_command(*pcmd)
        ms = macro.parse_save(q)                             # «запомни цепочку утро: погода; открой почту»
        if ms:
            macro.add(self.cfg, ms["name"], ms["steps"])
            self.save_cfg()
            return Reply(macro.describe(ms["name"], ms["steps"]), "happy")
        mr = macro.parse_run(q)                               # «макрос утро» — выполнить цепочку
        if mr and macro.get(self.cfg, mr):
            return self._run_macro(mr, macro.get(self.cfg, mr))
        mem = self._remember_self(q)                             # «я работаю программистом», «запомни, что…»
        if mem:
            return mem
        if self._OWN_ACTIONS.search(ql):                         # «что ты сам сделал?»
            return self._own_actions()
        if self._MY_ACTIVITY.search(ql):                         # «что я делал час назад?»
            return self._my_activity(ql)
        # «отмени» без дополнения может быть ответом «нет/отмени» на ждущий вопрос подтверждения (commands._PENDING)
        # или отменой таймера выключения ПК — не перехватываем его раньше commands.handle()
        has_pending_confirm = (bool(commands._PENDING.get("fn")) and time.time() < commands._PENDING.get("until", 0)) or (
            time.time() < commands._SHUTDOWN_UNTIL[0]
        ) or smartpower.MANAGER.active()
        if smartpower.MANAGER.active() and not (bool(commands._PENDING.get("fn")) and time.time() < commands._PENDING.get("until", 0)) and commands.NO.fullmatch(ql.strip(" .!?")):
            smartpower.MANAGER.cancel()
            return Reply("Таймер выключения/сна отменён 👌", "happy")
        if self._UNDO.fullmatch(ql.strip(" .!?")) and not (has_pending_confirm and commands.NO.fullmatch(ql)):             # «отмени последнее действие»
            return self._undo_last()
        refusal = smart.safety_refusal(ql)                       # опасное — не выполняем, объясняем
        if refusal:
            return Reply(refusal, "curious")
        calc = smart.calculate(q)                                # «сколько будет 17 умножить на 23»
        if calc:
            return Reply(calc, None)
        if smart.is_intro_question(ql):                          # «ты кто?»
            return Reply(smart.INTRO, None)
        if smart.is_toggle_question(ql):                         # «какие настройки ты умеешь переключать?»
            return Reply(smart.toggles_overview(components.TOGGLES), None)
        bare = smart.bare_verb_question(q)                       # «выключи» без объекта — уточняем
        if bare:
            return Reply(bare, "curious")
        small = smart.smalltalk(q)                               # «спасибо», «ты молодец», «мне грустно»
        if small:
            return Reply(small[0], small[1])
        add = custom.parse_add(q)                             # «когда я пишу …, делай …» — своя фраза-команда
        if add:
            say, do = add
            self.cfg.setdefault("custom_phrases", []).append({"say": say, "do": do})
            self.save_cfg()
            return Reply(f"Запомнил: когда ты пишешь «{say}» — делаю {do}.", "happy")
        if custom.wants_phrase(q):                               # «хочу, чтобы когда я говорю …» — Mico составит фразу и спросит
            return custom.request_reply(q, lambda p: self._chat(p, None, use_history=False),
                                        self.cfg, self.save_cfg)
        steps = custom.find(q, self.cfg.get("custom_phrases", []))
        if steps:
            return self._run_steps(steps)
        ident = identity.answer(q)                               # кто тебя создал?
        if ident:
            return ident
        upd = self._manual_update(ql)                            # есть ли новая версия Mico AI?
        if upd:
            return upd
        raw_ql = (getattr(self, "_raw_q", "") or q).lower().strip()
        beta = self._beta_command(q, ql, raw_ql)                 # рабочее место, копирование, окна, микшер, диск, питание, файлы
        if beta:
            self._handled = True
            self._raw_matched = True
            return beta
        if planner.wants_plan(q) and features.enabled("planner", self.cfg):
            return self._plan(q)
        personal = self._personal_command(q, ql)
        if personal:
            return personal
        try:
            if re.search(r"что (ты )?(умеешь|можешь)|помощь|^команды", ql):
                return Reply(capabilities.plain_capabilities(self.cfg), "happy", html=capabilities.html_capabilities(self.cfg))
            # Если включён Mico Flow и просьба явно про клики/формы/ввод в окно — передаём сразу агенту (не перехватываем простыми командами)
            if (agentaccess.can_run(self.cfg)
                    and not commands.has_pending()
                    and re.search(r"\b(?:нажми|кликни|щёлкни|щелкни|заполни\s+форм|введи\s+в|впиши\s+в|перетащи)\b", ql)):
                return self._agent_shell(getattr(self, "_raw_q", "") or q, followup=False, on_delta=on_delta, agent_task=True)
            r = commands.handle(q, self.notify, lambda: self.last_hwnd())   # Windows, приложения, сайты, таймеры…
            if r:
                self._handled = True
                if self._CHANGES_PC.match(ql.strip()):                     # журнал: только то, что меняет ПК
                    self._journal(q.strip(), r.text or "")
                return r
            if not rewritten:                                    # «погромче», «врубай вайфай» → известная команда
                better = intent.match(q)                         # без обращения к модели
                if better and better.strip().lower() != q.strip().lower():
                    return self._ask(better, rewritten=True)
            cap = smart.capability_question(ql)                  # «а ты умеешь музыку включать?»
            if cap:
                return Reply(cap, None)
            if "буфер" in ql:
                return self._clipboard(ql)
            if re.search(r"\b(как|что такое|что значит|почему|зачем|чем|какой|какая|какие)\b", ql):
                if self._kb is None:
                    self._kb = knowledge.load()
                kb = knowledge.answer(q, self._kb)           # проверенная статья — без обращения к модели
                if kb:
                    return Reply(kb, None)
            cloud_backend = self.cfg.get("llm_backend") in cloud_api.PROVIDERS
            if not rewritten and self.dialog.is_followup(q):       # «включи его», «а если больше» — сначала понимаем, о чём речь
                better = self._rewrite_followup(q)
                if better:
                    return self._ask(better, rewritten=True, on_delta=on_delta)
            # Список действий даём модели только для просьб на компьютере. Иначе она видит «закрыть окно»
            # в каждом вопросе и начинает на всё отвечать командой.
            use_os = self.cfg.get("os_agent_on", True) and (osagent.wants_action(q) or
                                                           (any(winmcp.enabled(self.cfg, s) for s in winmcp.SERVERS) and winmcp.wants(q)))
            followup = rewritten or cloud_backend or self.dialog.is_followup(q)   # история: для продолжения разговора и всегда в облаке
            if use_os:
                return self._agent_shell(q, followup, on_delta)    # просьба на компьютере: цикл шагов
            raw = self._chat(q, None, use_history=True, mood_tag=True, tools=False,
                             followup=followup, context=self._active_app_note(q), allow_cloud=True,
                             on_delta=on_delta)
            mood, ans = split_mood(raw)
            return Reply(ans, mood or detect_emotion(ans) or detect_emotion(q) or "idle")
        except Exception as e:
            if isinstance(e, cloud_api.APIError):
                return Reply(str(e), "worried")
            raise
