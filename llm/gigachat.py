"""GigaChat (Сбер): единственный источник ответов Mico.

Как это работает. Пользователь получает бесплатный ключ в кабинете GigaChat (раздел «Подключение GigaChat в свой проект»)
и вставляет его в настройки Mico. Ключ — это «Authorization key» (base64 от client_id:client_secret). По нему программа
получает временный access token (живёт 30 минут) и с ним отправляет запросы на https://api.giga.chat/v1/chat/completions.
Ключ хранится только в защищённом хранилище Windows (см. llm/cloud.py), в файлах программы его нет.

Модели Mico соответствуют моделям GigaChat. Флагман: Mico-3.5-Ultra → GigaChat-3-Ultra (в API Сбера под этим именем отвечает Ultra 3.5).
Третье поколение (по умолчанию):
  Mico-3-Pro → GigaChat-3-Pro, Mico-3-Lite → GigaChat-3-Lightning.
Второе поколение: Mico-2-Max → GigaChat-2-Max, Mico-2-Pro → GigaChat-2-Pro, Mico-2 → GigaChat-2.
Ultra в бесплатном режиме доступна только физическим лицам.

Сертификаты. Сервисы Сбера подписаны российскими корневыми сертификатами Минцифры. Если в папке assets/certs есть
файл russian_trusted_root_ca.pem, программа проверяет соединение по нему; иначе — по системному хранилищу Windows.
"""
import json
import os
import threading
import time
import uuid

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_BASE = "https://api.giga.chat"
SCOPE = "GIGACHAT_API_PERS"
TOKEN_SKEW = 60                                  # обновляем токен за минуту до истечения

# Модели Mico → модели GigaChat API. Порядок — порядок карточек в настройках.
MODELS = (
    ("ultra35", "GigaChat-3-Ultra"),
    ("pro3", "GigaChat-3-Pro"),
    ("lite3", "GigaChat-3-Lightning"),
    ("max2", "GigaChat-2-Max"),
    ("pro2", "GigaChat-2-Pro"),
    ("mico2", "GigaChat-2"),
)
# Старые id из прежних версий настроек (lite, pro, max, ultra) ведут в те же модели, что и раньше.
LEGACY_IDS = {"lite": "lite3", "pro": "pro3", "max": "max2", "ultra": "ultra35", "ultra3": "ultra35"}
MODEL_NAME = {**dict(MODELS), **{old: dict(MODELS)[new] for old, new in LEGACY_IDS.items()}}

CA_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "certs", "russian_trusted_root_ca.pem")

_TOKENS = {}                                     # ключ установки → (access token, время истечения в секундах)


class GigaChatError(RuntimeError):
    """Ошибка GigaChat, объяснённая безопасным для показа текстом (без ключа и токена)."""


CERTS_DIR = os.path.join(os.path.dirname(CA_FILE))
_BUNDLE = {"path": None}


def _assets_certs_dir():
    """Папка сертификатов: при сборке PyInstaller распаковывает assets рядом с программой."""
    base = getattr(__import__("sys"), "_MEIPASS", None)
    if base:
        return os.path.join(base, "assets", "certs")
    return CERTS_DIR


def _verify():
    """Набор доверенных корней: стандартный набор certifi плюс все .pem/.crt/.cer из assets/certs.
    Сбер подписан российским корнем Минцифры, поэтому без него соединение не пройдёт."""
    if _BUNDLE["path"] and os.path.isfile(_BUNDLE["path"]):
        return _BUNDLE["path"]
    try:
        import certifi
        parts = [open(certifi.where(), encoding="utf-8").read()]
    except Exception:
        parts = []
    folder = _assets_certs_dir()
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder)):
            if name.lower().endswith((".pem", ".crt", ".cer")):
                try:
                    parts.append(open(os.path.join(folder, name), encoding="utf-8", errors="ignore").read())
                except OSError:
                    pass
    if not parts:
        return True
    import atexit
    import tempfile
    fd, path = tempfile.mkstemp(prefix="mico_ca_", suffix=".pem")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    _BUNDLE["path"] = path

    def _cleanup_ca(p=path):
        try:
            if os.path.isfile(p):
                os.remove(p)
        except OSError:
            pass
    atexit.register(_cleanup_ca)
    return path


def _requests():
    import requests
    return requests


_SESSION_LOCK = threading.Lock()
_SHARED_SESSION = None


def _session():
    """Общая потокобезопасная HTTP-сессия с keep-alive и пулом соединений:
    каждый запрос чата идёт в новом потоке, поэтому общий пул экономит 300–800 мс TLS на каждом ответе."""
    global _SHARED_SESSION
    s = _SHARED_SESSION
    if s is None:
        with _SESSION_LOCK:
            s = _SHARED_SESSION
            if s is None:
                requests = _requests()
                s = requests.Session()
                try:
                    from requests.adapters import HTTPAdapter
                    adapter = HTTPAdapter(pool_connections=8, pool_maxsize=16)
                    s.mount("https://", adapter)
                    s.mount("http://", adapter)
                except Exception:
                    pass
                _SHARED_SESSION = s
    return s


def warm_up(auth_key=""):
    """Прогрев CA-связки и OAuth-токена в фоне, чтобы первый ответ в чате приходил без лишней паузы."""
    try:
        _verify()
    except Exception:
        pass
    key = str(auth_key or "").strip()
    if key:
        try:
            access_token(key, timeout=10)
        except Exception:
            pass


def _detail(response):
    try:
        data = response.json()
    except Exception:
        return ""
    if isinstance(data, dict):
        return " ".join(str(data.get("message") or data.get("error_description") or data.get("error") or "").split())[:300]
    return ""


def _raise_for(response, where):
    code = response.status_code
    detail = _detail(response)
    if code in (401, 403):
        raise GigaChatError("Облако не приняло ключ. Проверь ключ в настройках Mico.")
    if code == 402:
        raise GigaChatError("Бесплатный лимит этой модели закончился. Выбери другую модель.")
    if code == 429:
        raise GigaChatError("Облако просит подождать: слишком много запросов. Повтори через минуту.")
    if code in (500, 502, 503, 504):
        raise GigaChatError("Облако сейчас не отвечает. Повтори чуть позже.")
    if code == 400:
        raise GigaChatError(detail or "Облако не приняло запрос. Попробуй короче или выбери другую модель.")
    raise GigaChatError(detail or f"Облако вернуло ошибку {code} ({where}).")


def _post(url, **kw):
    requests = _requests()
    try:
        return _session().post(url, verify=_verify(), **kw)
    except requests.Timeout as e:
        raise GigaChatError("Облако не ответило вовремя. Проверь интернет и повтори.") from e
    except requests.exceptions.SSLError as e:
        raise GigaChatError("Не получилось проверить сертификат облака. Добавь корневой сертификат в папку assets/certs. "
                            "Файл .pem, .crt или .cer.") from e
    except requests.RequestException as e:
        raise GigaChatError("Не получилось подключиться к облаку Mico. Проверь интернет.") from e


def access_token(auth_key, timeout=15, force=False):
    """Access token по Authorization key. Кэшируется до истечения срока (30 минут)."""
    auth_key = str(auth_key or "").strip()
    if not auth_key:
        raise GigaChatError("Ключ облака не задан. Вставь ключ в настройках Mico.")
    cached = _TOKENS.get(auth_key)
    if cached and not force and cached[1] - TOKEN_SKEW > time.time():
        return cached[0]
    response = _post(OAUTH_URL, timeout=timeout,
                     headers={"Authorization": "Basic " + auth_key, "RqUID": str(uuid.uuid4()),
                              "Accept": "application/json"},
                     data={"scope": SCOPE})
    if response.status_code != 200:
        _raise_for(response, "получение токена")
    try:
        data = response.json()
        token = str(data["access_token"])
        expires = float(data.get("expires_at", 0)) / 1000.0 or time.time() + 1800
    except (ValueError, KeyError, TypeError) as e:
        raise GigaChatError("Облако вернуло непонятный ответ на получение доступа.") from e
    _TOKENS[auth_key] = (token, expires)
    return token


def _messages(messages):
    """Роли Mico → роли GigaChat: system, user, assistant."""
    roles = {"mico": "assistant", "model": "assistant"}
    out = []
    for m in messages:
        role = roles.get(m.get("role"), m.get("role"))
        if role in ("system", "user", "assistant"):
            out.append({"role": role, "content": str(m.get("content") or "")})
    return out


def _delta(data):
    try:
        return str(data["choices"][0]["delta"].get("content") or "")
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""


# Ответ не обрезаем: просим у облака большой запас токенов (длинный код целиком). Если облако не принимает такой запас,
# повторяем с меньшим, а в конце — без ограничения вовсе (тогда ограничение ставит сам GigaChat).
TOKEN_LADDER = (32000, 16000, 8000, None)


def chat(auth_key, messages, model="lite", temperature=0.7, max_tokens=TOKEN_LADDER[0], on_delta=None, timeout=45):
    """Ответ GigaChat. model — id Mico («ultra3», «pro3», «lite3», «max2», «pro2», «mico2»). on_delta получает текст по кусочкам.
    Возвращает (текст, название модели GigaChat). При 401 токен обновляется и запрос повторяется один раз."""
    name = MODEL_NAME.get(model)
    if not name:
        raise GigaChatError("Неизвестная модель Mico.")
    body = {"model": name, "messages": _messages(messages), "temperature": float(temperature),
            "stream": on_delta is not None}
    ladder = [max_tokens] + [t for t in TOKEN_LADDER if max_tokens is None or t is None or t < max_tokens]
    if max_tokens is None:
        ladder = [None]
    attempt, step = 1, 0
    while True:
        token = access_token(auth_key, force=attempt == 2)
        if ladder[step] is None:
            body.pop("max_tokens", None)
        else:
            body["max_tokens"] = int(ladder[step])
        response = _post(API_BASE + "/v1/chat/completions", timeout=timeout, stream=on_delta is not None,
                         headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
                         json=body)
        if response.status_code == 401 and attempt == 1:
            try:
                response.close()
            except Exception:
                pass
            attempt = 2
            continue
        if response.status_code == 400 and step + 1 < len(ladder):
            try:
                response.close()
            except Exception:
                pass
            step += 1                                   # облако не приняло такой запас токенов — пробуем меньше
            continue
        if response.status_code != 200:
            try:
                _raise_for(response, "ответ модели")
            finally:
                try:
                    response.close()
                except Exception:
                    pass
        break
    if on_delta is None:
        try:
            text = str(response.json()["choices"][0]["message"]["content"] or "").strip()
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise GigaChatError("Облако вернуло непонятный ответ.") from e
        finally:
            try:
                response.close()
            except Exception:
                pass
        if not text:
            raise GigaChatError("Облако ответило пусто. Повтори вопрос.")
        return text, name
    parts = []
    response.encoding = "utf-8"                  # без charset requests берёт ISO-8859-1 и ломает кириллицу в потоке
    try:
        try:
            _lines = response.iter_lines(chunk_size=32, decode_unicode=True)
        except TypeError:
            _lines = response.iter_lines(decode_unicode=True)
        for raw in _lines:
            if not raw or not raw.startswith("data:"):
                continue
            chunk = raw[5:].strip()
            if chunk == "[DONE]":
                break
            try:
                piece = _delta(json.loads(chunk))
            except ValueError:
                continue
            if piece:
                parts.append(piece)
                try:
                    on_delta(piece)
                except Exception:
                    pass                                # живой показ не должен ронять ответ
    except Exception as e:
        if not parts:
            raise GigaChatError("Связь с облаком оборвалась. Повтори вопрос.") from e
    finally:
        try:
            response.close()
        except Exception:
            pass
    text = "".join(parts).strip()
    if not text:
        raise GigaChatError("Облако ответило пусто. Повтори вопрос.")
    return text, name


def check_key(auth_key, model="lite", timeout=15):
    """Проверка ключа для настроек и установщика: получает токен и короткий ответ. Возвращает (True, «ок») или (False, причина)."""
    try:
        chat(auth_key, [{"role": "user", "content": "Ответь одним словом: привет"}], model=model, max_tokens=8, timeout=timeout)
        return True, "Ключ работает."
    except GigaChatError as e:
        return False, str(e)
