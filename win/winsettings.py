"""Настройки Windows, которые Mico умеет переключать. Список закрыт: Mico не пишет в реестр всё подряд.

Каждая запись опирается на подтверждённый источник (документация Microsoft, описания Windows 10/11):
  delivery  — «Разрешить загрузки с других устройств»: HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\
              DeliveryOptimization\\Config, DODownloadMode: 0 — выключено, 1 — локальная сеть, 3 — интернет.
              Включение ставит 1 (локальная сеть), как на скриншоте с выбранным пунктом «Устройства в локальной сети».
  hibernate — гибернация: powercfg /hibernate on|off (нужны права администратора).
  monitor   — выключать экран через N минут от сети: powercfg /change monitor-timeout-ac N (0 — никогда).
  sleep     — спящий режим через N минут от сети: powercfg /change standby-timeout-ac N (0 — никогда).

Переключатели из других мест Windows (лимитные подключения, уведомления о перезагрузке, ночной свет, HDR,
динамическая блокировка и т. д.) сюда не добавлены: подтверждённого способа записи для них я не нашёл.
Запись проверяется чтением обратно там, где это возможно (реестр). Для powercfg проверяется код возврата.
"""
import subprocess
import sys

HKLM = "HKLM"
DO_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\DeliveryOptimization\Config"

SETTINGS = {
    "delivery": {
        "title": "Разрешить загрузки с других устройств",
        "words": ("загрузк[аиу]\\w* с других", "других устройств", "раздач\\w* обновлен", "одноранг", "delivery"),
        "kind": "reg",
    },
    "hibernate": {
        "title": "Гибернация",
        "words": ("гибернац",),
        "kind": "power",
    },
    "monitor": {
        "title": "Выключать экран через (минут, 0 — никогда)",
        "words": ("выключ.{0,25}экран", "экран.{0,25}выключ", "экран\\w* через", "гаснет экран", "экран гас"),
        "kind": "timeout",
        "powercfg": "monitor-timeout-ac",
    },
    "sleep": {
        "title": "Спящий режим через (минут, 0 — никогда)",
        "words": ("спящ\\w* режим", "уходит в сон", "режим сна"),
        "kind": "timeout",
        "powercfg": "standby-timeout-ac",
    },
}


class SettingError(Exception):
    """Понятная пользователю ошибка: такой настройки нет, значение не то, Windows отказал."""


def names():
    return list(SETTINGS)


def _coerce(name, value):
    """Значение из запроса → то, что пишем. Для вкл/выкл — bool, для минут — целое 0..1440."""
    spec = SETTINGS[name]
    raw = str(value).strip().lower()
    if spec["kind"] in ("reg", "power"):
        if raw in ("on", "вкл", "включить", "true", "да", "1"):
            return True
        if raw in ("off", "выкл", "выключить", "false", "нет", "0"):
            return False
        raise SettingError("значение: on (включить) или off (выключить)")
    try:
        minutes = int(raw)
    except ValueError:
        raise SettingError("нужно число минут, 0 — никогда")
    if not 0 <= minutes <= 1440:
        raise SettingError("от 0 до 1440 минут")
    return minutes


class Backend:
    """Реальная запись: реестр через winreg и powercfg. В тестах вместо него подставляют заглушку."""

    def reg_set(self, key, name, value):
        import winreg
        k = winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_SET_VALUE)
        try:
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))
        finally:
            winreg.CloseKey(k)

    def reg_get(self, key, name):
        import winreg
        try:
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_QUERY_VALUE)
        except OSError:
            return None
        try:
            return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None
        finally:
            winreg.CloseKey(k)

    def powercfg(self, args):
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(["powercfg"] + args, capture_output=True, text=True, timeout=30, creationflags=flags)
        return r.returncode, (r.stderr or r.stdout or "").strip()


def apply(name, value, backend=None):
    """Переключает настройку. Возвращает текст для чата. Ошибки — SettingError."""
    if name not in SETTINGS:
        raise SettingError(f"такой настройки нет в списке. Есть: {', '.join(SETTINGS)}")
    if backend is None:
        if sys.platform != "win32":
            raise SettingError("настройки Windows меняются только в Windows")
        backend = Backend()
    spec = SETTINGS[name]
    val = _coerce(name, value)
    if spec["kind"] == "reg":
        dword = 1 if val else 0                       # 1 — локальная сеть при включении, 0 — выключено
        try:
            backend.reg_set(DO_KEY, "DODownloadMode", dword)
        except PermissionError:
            raise SettingError("нужны права администратора")
        except OSError as e:
            raise SettingError(f"Windows не записал настройку: {e}")
        if backend.reg_get(DO_KEY, "DODownloadMode") != dword:
            raise SettingError("Windows не сохранил настройку: значение в реестре не совпало")
        return f"«{spec['title']}»: {'включено' if val else 'выключено'}."
    if spec["kind"] == "power":
        code, msg = backend.powercfg(["/hibernate", "on" if val else "off"])
        if code != 0:
            raise SettingError(f"powercfg не сработал: {msg[:200] or 'нужны права администратора'}")
        return f"Гибернация {'включена' if val else 'выключена'}."
    code, msg = backend.powercfg(["/change", spec["powercfg"], str(val)])
    if code != 0:
        raise SettingError(f"powercfg не сработал: {msg[:200]}")
    return ("«" + spec["title"].split(" (")[0] + "»: " + ("никогда" if val == 0 else f"через {val} мин") + ".")


def describe_all(backend=None):
    """Список для чата: что Mico умеет переключать."""
    lines = ["Настройки Windows, которые я умею переключать:"]
    for name, spec in SETTINGS.items():
        lines.append(f"• {spec['title']} — {name}")
    lines.append("Скажите, например: «выключи гибернацию» или «экран выключать через 10 минут».")
    return "\n".join(lines)


def match(query):
    """Какая настройка в просьбе: имя из SETTINGS или None. Нужна, чтобы действие не выполнялось по чужой фразе."""
    import re
    q = (query or "").lower().replace("ё", "е")
    for name, spec in SETTINGS.items():
        if any(re.search(p, q) for p in spec["words"]):
            return name
    return None
