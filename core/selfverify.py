"""Проверка результата действий агента. Не путает ответ инструмента с независимым подтверждением."""
import re

ERROR_HINTS = (
    "не получилось", "не удалось", "не смог", "не запуст", "не найден", "не обнаруж",
    "не выполн", "не поддерж", "не сделаю", "запрещён", "запрещен", "отклон",
    "ошибка:", "error:", "failed", "failed to", "exception",
    "отказано", "not found", "could not", "cannot", "unable to", "unsupported", "invalid mode",
    "invalid argument", "application not found", "process not found",
)

# Инструменты чтения содержимого: чужая веб-страница или дерево окна могут содержать слова «error:»/«not found» в обычном тексте.
CONTENT_READ_TOOLS = {
    "win_Snapshot", "win_Screenshot", "win_Scrape",
    "web_browser_snapshot", "web_browser_take_screenshot",
    "web_browser_console_messages", "web_browser_network_requests",
}


def _status(status, detail):
    return {"status": status, "detail": str(detail or "")[:240]}


def verify(name, args, result, system=None):
    """Возвращает verified/failed/reported. По умолчанию безопасно считает действие непроверенным."""
    text = str(result or "").strip()
    low = text.casefold()
    if not text:
        return _status("failed", "Инструмент не вернул результат.")
    if name in CONTENT_READ_TOOLS:
        # Для чтения контента считаем ошибкой только явный короткий отказ/исключение в начале ответа.
        head = low[:160]
        if len(text) < 260 and (head.startswith(("не сделаю", "не получилось", "не удалось", "ошибка:", "error:"))
                                or "запрещён" in head or "запрещен" in head):
            return _status("failed", text)
    elif any(h in low for h in ERROR_HINTS):
        return _status("failed", text)
    if system is None:
        try:
            from win import system as system
        except Exception:
            system = None
    try:
        if name == "set_volume" and system is not None:
            expected = int(args.get("percent", args.get("volume", args.get("value", -1))))
            actual = system.get_volume()
            if actual is None:
                return _status("reported", "Команда принята, но прочитать фактическую громкость не удалось.")
            return _status("verified" if abs(int(actual) - expected) <= 2 else "failed",
                           f"Громкость: {actual}% (ожидалось {expected}%).")
        if name == "set_brightness" and system is not None:
            expected = int(args.get("percent", args.get("brightness", args.get("value", -1))))
            actual = system.get_brightness()
            if actual is None:
                return _status("reported", "Команда принята, но прочитать фактическую яркость не удалось.")
            return _status("verified" if abs(int(actual) - expected) <= 3 else "failed",
                           f"Яркость: {actual}% (ожидалось {expected}%).")
        if name in ("open_app", "open_file", "open_settings", "open_url", "new_tab", "media"):
            return _status("reported", "Инструмент сообщил об успехе; независимое подтверждение не предусмотрено.")
        if name.startswith(("win_", "web_")):
            # Сервер MCP возвращает структурированный результат. Без отдельного read-back не называем его проверкой.
            return _status("reported", "Получен ответ MCP-инструмента; независимая проверка состояния не выполнялась.")
        if name in ("set_theme", "focus_window", "window_state", "fullscreen"):
            return _status("reported", "Действие выполнено по ответу инструмента; отдельный контроль состояния недоступен.")
    except (TypeError, ValueError, AttributeError, OSError) as exc:
        return _status("reported", f"Не удалось проверить результат: {exc}")
    return _status("reported", "Инструмент вернул ответ, но независимую проверку для этого действия ещё не настроили.")


def label(verdict):
    status = (verdict or {}).get("status")
    return {"verified": "Проверено", "failed": "Не подтверждено", "reported": "Ответ инструмента"}.get(status, "Не проверено")
