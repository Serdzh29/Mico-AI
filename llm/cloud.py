"""Облачные ответы Mico: GigaChat (Сбер). Источник в настройках и в коде называется «облако Mico» (PROVIDER = "mico").

Шесть моделей Mico (флагман Mico-3.5-Ultra, Mico-3-Pro/Lite и Mico-2-Max/Pro/Mico-2) соответствуют моделям GigaChat — см. llm/gigachat.py.
Ключ: Authorization key из кабинета GigaChat. Его вводит сам пользователь в настройках; хранится зашифрованным
через Windows DPAPI в %APPDATA%\\Mico\\api_keys.bin. В программе ключа нет.
"""
import json
import os
import tempfile

from llm import gigachat
from llm import cloudru

APPDIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Mico")
KEYS_PATH = os.path.join(APPDIR, "api_keys.bin")
PROVIDER = "mico"                                     # внутренний код облачного источника (в настройках: «GigaChat»)
PROVIDERS = (PROVIDER,)
STORED = PROVIDERS + ("cloudru",)               # «cloudru» — ключ cloud.ru для Mico-4 (отдельный от ключа GigaChat)

# Модели Mico. Подписи — из описания продукта; id совпадают с gigachat.MODELS.
MODE_GROUPS = (
    ("Mico-4", (("mico4", "Mico-4"),)),
    ("Mico-3.5", (("ultra35", "Mico-3.5-Ultra"),)),
    ("Mico-3", (("pro3", "Mico-3-Pro"), ("lite3", "Mico-3-Lite"))),
    ("Mico-2", (("max2", "Mico-2-Max"), ("pro2", "Mico-2-Pro"), ("mico2", "Mico-2"))),
)
MODES = tuple(item for _title, items in MODE_GROUPS for item in items)
MODE_IDS = tuple(m for m, _ in MODES)
MODE_DESC = {
    "mico4": "Основная модель Mico 4 поколения: гибридный режим (быстрые ответы или рассуждение), контекст до 1 млн токенов, сильна в коде, агентных задачах и вызове инструментов.",
    "ultra35": "Флагман Mico 3.5 поколения: гибридное линейное внимание и MoE, код и математика, длинные документы, автономные агентные задачи.",
    "pro3": "Модель 3 поколения с поддержкой функций. Лучше следует сложным инструкциям: суммаризация, переписывание и редактирование текстов, ответы на разные вопросы, в том числе экономические и юридические.",
    "lite3": "Самая быстрая модель 3 поколения: подойдёт для простых задач, где важна скорость ответа.",
    "max2": "Модель 2 поколения: максимальная креативность и качество.",
    "pro2": "Модель 2 поколения с поддержкой функций: хорошо справляется с комплексными задачами и текстами.",
    "mico2": "Базовая модель 2 поколения для повседневных вопросов.",
}
DEFAULT_MODE = "mico4"                                  # по умолчанию отвечает Mico-4
# Прошлые режимы (Авто, Искра, Lite, Pro, Max, Ultra…) переводятся в новые модели: старые Lite/Pro/Ultra стали 3 поколением, Max остался 2.
LEGACY_MODES = {"auto": "lite3", "fast": "lite3", "basic": "lite3", "lite": "lite3", "plus": "pro3", "smart": "pro3",
                "text": "pro3", "code": "pro3", "pro": "pro3", "max": "max2", "ultra": "ultra35", "ultra3": "ultra35", "ultra4": "mico4"}

# Бесплатного остатка «нейронов» больше нет: учёт ведёт сам GigaChat. Поля оставлены, чтобы старый код не падал.
QUOTA = {"left": None, "install_left": None, "global_left": None, "install_limit": None, "stamp": 0.0}
TIER_COST = {}
DEFAULT_TIER_COST = {}
MODELS = []
GROQ_VISION_MODEL = None                              # снимки экрана в облако не отправляются
TIMEOUT = 45
STREAM_TIMEOUT = 45
LAST = {"mode": "", "model": "", "downgraded": False}  # какая модель ответила в последний раз
_MEMORY = {}


class APIError(RuntimeError):
    """Ошибка облака, объяснённая безопасным для показа текстом."""


def mode_label(mode):
    return dict(MODES).get(normalize_mode(mode), dict(MODES)[DEFAULT_MODE])


def normalize_mode(value):
    value = LEGACY_MODES.get(value, value)
    return value if value in MODE_IDS else DEFAULT_MODE


def requests_left(tier, left=None):
    return None


def quota_summary():
    return ""


def ensure_quota_async(max_age=45.0):
    return None


def fetch_quota(*_a, **_k):
    return False


def get_cloudru_key():
    """Ключ cloud.ru для Mico-4: свой из настроек, иначе встроенный в программу (llm/builtin_key.py) или пустая строка."""
    try:
        own = str(load_keys().get("cloudru") or "").strip()
    except Exception:
        own = ""
    return own or builtin_cloudru_key()


def builtin_cloudru_key():
    from llm import builtin_key as bk
    return str(getattr(bk, "BUILTIN_CLOUDRU_KEY", "") or "").strip()


def own_cloudru_key():
    try:
        return str(load_keys().get("cloudru") or "").strip()
    except Exception:
        return ""


def cloudru_status():
    if own_cloudru_key():
        return "Используется твой ключ cloud.ru."
    if builtin_cloudru_key():
        return "Используется ключ cloud.ru, встроенный в Mico."
    return "Ключ cloud.ru не задан: он нужен для Mico-4."


def key_status():
    """Строка для настроек: сохранён ли ключ GigaChat."""
    import i18n
    if load_own_key():
        return i18n.t("Используется твой ключ облака.")
    if builtin_key():
        return i18n.t("Используется ключ, встроенный в Mico.")
    return i18n.t("Ключ облака не задан. Без него Mico отвечает только командами для ПК.")


def load_own_key():
    try:
        return str(load_keys().get(PROVIDER) or "")
    except Exception:
        return ""


# ---------- защищённое хранилище ключа (Windows DPAPI) ----------
def _crypt(data, protect):
    if os.name != "nt":
        raise RuntimeError("Защищённое хранилище доступно только в Windows.")
    try:
        import win32crypt
        if protect:
            return win32crypt.CryptProtectData(data, "Mico cloud key", None, None, None, 0)
        return win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
    except Exception as e:
        raise RuntimeError("Windows не смогла защитить или прочитать ключ облака. Проверь учётную запись Windows.") from e


_KEYS_CACHE = {"sig": None, "data": None}


def load_keys():
    try:
        st = os.stat(KEYS_PATH)
    except FileNotFoundError:
        _KEYS_CACHE["sig"] = None
        _KEYS_CACHE["data"] = None
        return {}
    except OSError:
        return {}
    sig = (KEYS_PATH, st.st_mtime_ns, st.st_size)
    if _KEYS_CACHE["sig"] == sig and isinstance(_KEYS_CACHE["data"], dict):
        return dict(_KEYS_CACHE["data"])
    try:
        with open(KEYS_PATH, "rb") as f:
            raw = f.read()
        data = json.loads(_crypt(raw, False).decode("utf-8"))
        out = data if isinstance(data, dict) else {}
        _KEYS_CACHE["sig"] = sig
        _KEYS_CACHE["data"] = dict(out)
        return out
    except Exception as e:
        if isinstance(e, RuntimeError):
            raise
        raise RuntimeError("Не получилось прочитать сохранённый ключ облака. Введи его заново в настройках.") from e


def warm_up_async():
    """Тихий фоновый прогрев сертификатов, TLS-соединения cloud.ru (Mico-4) и токена GigaChat:
    ускоряет первый и последующие ответы сразу после запуска."""
    import threading
    def _work_giga():
        try:
            gigachat.warm_up(get_key(PROVIDER))
        except Exception:
            pass
    def _work_cloudru():
        try:
            gigachat._verify()
            if get_cloudru_key():
                cloudru.warm_up()
        except Exception:
            pass
    threading.Thread(target=_work_cloudru, daemon=True).start()
    threading.Thread(target=_work_giga, daemon=True).start()


def get_key(provider=PROVIDER):
    """Authorization key GigaChat или пустая строка."""
    if provider not in PROVIDERS:
        return ""
    try:
        own = str(load_keys().get(PROVIDER) or "")
    except Exception:
        own = ""
    return own or builtin_key()


def builtin_key():
    """Встроенный ключ программы (llm/builtin_key.py)."""
    from llm import builtin_key as bk
    return str(bk.BUILTIN_KEY or "").strip()


def set_key(provider, key):
    if provider not in STORED:
        raise ValueError("Неизвестный облачный источник.")
    try:
        data = load_keys()
    except RuntimeError:
        data = {}
    data.pop("gemini", None)
    data.pop("groq", None)
    if key:
        data[provider] = str(key).strip()
        gigachat._TOKENS.pop(str(key).strip(), None)
    else:
        data.pop(provider, None)
    os.makedirs(APPDIR, exist_ok=True)
    if not data:
        try:
            os.remove(KEYS_PATH)
        except FileNotFoundError:
            pass
        _KEYS_CACHE["sig"] = None
        _KEYS_CACHE["data"] = None
        return
    encrypted = _crypt(json.dumps(data, ensure_ascii=False).encode("utf-8"), True)
    fd, tmp = tempfile.mkstemp(prefix="api_keys_", dir=APPDIR)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(encrypted)
        os.replace(tmp, KEYS_PATH)
        _KEYS_CACHE["sig"] = None
        _KEYS_CACHE["data"] = None
    finally:
        try:
            os.remove(tmp)
        except FileNotFoundError:
            pass


def check_cloudru_key(key):
    return cloudru.check_key(key)


def check_key(key, model="lite"):
    """Для кнопки «Проверить» в настройках и установщике: (True, текст) или (False, причина)."""
    return gigachat.check_key(key, model=model)


# ---------- ответы ----------
def _messages(messages):
    return [m for m in messages if m.get("role") in ("system", "user", "assistant", "mico", "model")]


def generate(provider, key, messages, timeout=TIMEOUT, model=None, base=None, temperature=None, on_delta=None, reasoning=False):
    """Ответ GigaChat. key — Authorization key (если пусто, берётся сохранённый). model — id модели Mico («mico4», «ultra35», «pro3», «lite3», «max2», «pro2», «mico2»)."""
    if provider not in PROVIDERS:
        raise APIError("Выбран неизвестный облачный источник.")
    mode = normalize_mode(model)
    down = None                                            # причина, если вместо Mico-4 ответила запасная модель
    key = str(key or "").strip() or get_key(PROVIDER)
    candidates = [mode]
    if mode == "mico4":                                    # Mico-4 идёт через cloud.ru: свой ключ и свой адрес
        ck = get_cloudru_key()
        if ck:
            try:
                text, name = cloudru.chat(ck, _messages(messages), temperature=0.7 if temperature is None else float(temperature),
                                          reasoning=bool(reasoning), on_delta=on_delta, timeout=STREAM_TIMEOUT if on_delta else timeout)
                LAST.update(mode=mode, model=name, downgraded=False, reason="")
                return text
            except cloudru.CloudRuError as e:
                down = str(e)
        else:
            down = "Для Mico-4 нужен ключ cloud.ru. Вставь его в настройках Mico (вкладка «Источник ответов»)."
        if not key:                                        # запасных моделей нет: объясняем причину
            raise APIError(down)
        candidates = ["ultra35", "pro3", "lite3"]          # цепочка запасных: от самой сильной к той, что точно доступна
    elif not key:
        raise APIError("Ключ облака не задан. Вставь ключ в настройках Mico.")
    last = None
    for cand in candidates:
        try:
            text, name = gigachat.chat(key, _messages(messages), model=cand,
                                       temperature=0.7 if temperature is None else float(temperature),
                                       on_delta=on_delta, timeout=STREAM_TIMEOUT if on_delta else timeout)
        except gigachat.GigaChatError as e:
            last = e
            continue
        LAST.update(mode=cand, model=name, downgraded=bool(down), reason=down or "")
        return text
    raise APIError((down + " Запасная модель тоже не ответила: " if down else "") + str(last)) from last


def generate_vision(provider, key, text, image_url, model=None, base=None, timeout=TIMEOUT):
    """Снимок экрана в облако не уходит: рассматривать экран через чужие серверы я не буду."""
    raise APIError("Экран я пока не рассматриваю: снимки не отправляются в облако. Опиши словами, что на экране.")


def list_models(key=None, base=None, timeout=TIMEOUT):
    return list(MODE_IDS)
