"""Mico-4 через cloud.ru Foundation Models (GigaChat 4 708B-A41B).

Адрес и формат берутся из окна «Использование модели» на cloud.ru: OpenAI-совместимый API
https://foundation-models.api.cloud.ru/v1 , модель «GigaChat/GigaChat-4-708B-A41», авторизация Bearer API-ключом.
Ключ cloud.ru — отдельный от ключа GigaChat Сбера: он хранится в том же защищённом хранилище Windows (llm/cloud.py,
запись «cloudru»), в файлах программы ключа нет.

Режимы GigaChat 4: быстрый (instant) и с рассуждением (reasoning) в одной модели, переключаются запросом
(chat_template_kwargs.reasoning). Рассуждение мы включаем только для сложных вопросов, чтобы простые отвечали сразу.
Ответ не обрезается: просим большой запас токенов, а если облако не принимает — пробуем меньше (как в gigachat.py).
"""
import json

from llm import gigachat

BASE_URL = "https://foundation-models.api.cloud.ru/v1"
MODEL = "GigaChat/GigaChat-4-708B-A41"
TOKEN_LADDER = (32000, 16000, 8000, None)


class CloudRuError(RuntimeError):
    """Ошибка cloud.ru, объяснённая безопасным для показа текстом (без ключа)."""


def _detail(response):
    try:
        data = response.json()
    except Exception:
        return ""
    if isinstance(data, dict):
        err = data.get("error")
        msg = err.get("message") if isinstance(err, dict) else (err or data.get("message") or data.get("detail"))
        return " ".join(str(msg or "").split())[:300]
    return ""


def _raise_for(response):
    code = response.status_code
    detail = _detail(response)
    if code in (401, 403):
        raise CloudRuError("cloud.ru не принял ключ. Проверь ключ cloud.ru в настройках Mico.")
    if code == 402:
        raise CloudRuError("На счёте cloud.ru не хватает средств. Пополни баланс или выбери другую модель.")
    if code == 404:
        raise CloudRuError("Модель Mico-4 не найдена в cloud.ru. Проверь, что она подключена в вашем аккаунте.")
    if code == 429:
        raise CloudRuError("cloud.ru просит подождать: слишком много запросов. Повтори через минуту.")
    if code in (500, 502, 503, 504):
        raise CloudRuError("cloud.ru сейчас не отвечает. Повтори чуть позже.")
    raise CloudRuError(detail or f"cloud.ru вернул ошибку {code}.")


def _post(url, **kw):
    requests = gigachat._requests()
    try:
        return gigachat._session().post(url, verify=gigachat._verify(), **kw)
    except requests.Timeout as e:
        raise CloudRuError("cloud.ru не ответил вовремя. Проверь интернет и повтори.") from e
    except requests.exceptions.SSLError as e:
        raise CloudRuError("Не получилось проверить сертификат cloud.ru.") from e
    except requests.RequestException as e:
        raise CloudRuError("Не получилось подключиться к cloud.ru. Проверь интернет.") from e


def warm_up():
    """Тихий фоновый прогрев DNS+TLS соединения с cloud.ru, чтобы первый ответ Mico-4 приходил сразу."""
    try:
        r = gigachat._session().head(BASE_URL, verify=gigachat._verify(), timeout=6)
        r.close()
    except Exception:
        pass


def _delta(data):
    try:
        return str(data["choices"][0]["delta"].get("content") or "")       # рассуждение (reasoning_content) не показываем
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""


def chat(api_key, messages, temperature=0.7, reasoning=False, on_delta=None, timeout=60, model=None, base_url=None):
    """Ответ Mico-4. Возвращает (текст, название модели). on_delta получает текст по кусочкам."""
    api_key = str(api_key or "").strip()
    if not api_key:
        raise CloudRuError("Ключ cloud.ru не задан. Вставь его в настройках Mico: он нужен для Mico-4.")
    url = (base_url or BASE_URL).rstrip("/") + "/chat/completions"
    body = {"model": model or MODEL, "messages": gigachat._messages(messages), "temperature": float(temperature),
            "stream": on_delta is not None, "chat_template_kwargs": {"reasoning": bool(reasoning)}}
    steps = [(t, True) for t in TOKEN_LADDER] + [(None, False)]            # последняя попытка — без chat_template_kwargs
    i = 0
    while True:
        tokens, with_kwargs = steps[i]
        if tokens is None:
            body.pop("max_tokens", None)
        else:
            body["max_tokens"] = tokens
        if not with_kwargs:
            body.pop("chat_template_kwargs", None)
        response = _post(url, timeout=timeout, stream=on_delta is not None,
                         headers={"Authorization": "Bearer " + api_key, "Accept": "application/json"}, json=body)
        if response.status_code == 400 and i + 1 < len(steps):
            try:
                response.close()
            except Exception:
                pass
            i += 1                                                         # не приняли параметры — пробуем мягче
            continue
        if response.status_code != 200:
            try:
                _raise_for(response)
            finally:
                try:
                    response.close()
                except Exception:
                    pass
        break
    if on_delta is None:
        try:
            msg = response.json()["choices"][0]["message"]
            text = str(msg.get("content") or "").strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
            raise CloudRuError("cloud.ru вернул непонятный ответ.") from e
        finally:
            try:
                response.close()
            except Exception:
                pass
        if not text:
            raise CloudRuError("cloud.ru ответил пусто. Повтори вопрос.")
        return text, body["model"]
    parts = []
    response.encoding = "utf-8"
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
                    pass
    except Exception as e:
        if not parts:
            raise CloudRuError("Связь с cloud.ru оборвалась. Повтори вопрос.") from e
    finally:
        try:
            response.close()
        except Exception:
            pass
    text = "".join(parts).strip()
    if not text:
        raise CloudRuError("cloud.ru ответил пусто. Повтори вопрос.")
    return text, body["model"]


def check_key(api_key, timeout=20):
    """Проверка ключа cloud.ru для настроек: короткий ответ в быстром режиме."""
    try:
        chat(api_key, [{"role": "user", "content": "Ответь одним словом: привет"}], reasoning=False, timeout=timeout)
        return True, "Ключ cloud.ru работает."
    except CloudRuError as e:
        return False, str(e)
