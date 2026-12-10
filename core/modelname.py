"""Ответ на вопрос «какая модель отвечает в этом чате»: называем настоящую модель из настроек, а не придумываем."""
import re

from llm import cloud as cloud_api

# вопрос о модели: есть слово «модель/нейросеть/версия» и речь о тебе или о текущем чате
_CORE = re.compile(r"(какая|какой|какую|какие|что\s+за)\s+(модел\w*|нейросет\w*|верси\w*)|"
                   r"на\s+(какой|чём|чем)\s+(модел\w*)|на\s+чем\s+(ты\s+)?работаешь", re.I)
_CONTEXT = re.compile(r"\b(ты|тебя|тебе|тобой|у\s+тебя|сейчас|в\s+этом\s+чате|в\s+чате|используется|используешь|"
                      r"отвечает|отвечаешь)\b", re.I)


def is_question(q):
    text = " ".join(str(q or "").lower().split())
    return bool(_CORE.search(text) and _CONTEXT.search(text))


def answer(q, cfg):
    """Текст ответа или None, если вопрос не о модели. Имя берём из настроек."""
    if not is_question(q):
        return None
    chosen = cloud_api.normalize_mode(cfg.get("cloud_model"))
    names = dict(cloud_api.MODES)
    name = names.get(chosen, chosen)
    last = getattr(cloud_api, "LAST", {}) or {}
    if last.get("downgraded") and last.get("mode") and last.get("mode") != chosen:
        # выбранная модель не ответила (например, нет ключа cloud.ru для Mico-4): называем ту, что ответила на самом деле
        real = names.get(last["mode"], last.get("model") or last["mode"])
        return (f"В настройках выбрана {name}, но она сейчас недоступна, поэтому последний ответ дала {real} "
                "от GigaChat (Сбер).")
    return f"Сейчас в этом чате отвечает {name} от GigaChat (Сбер)."
