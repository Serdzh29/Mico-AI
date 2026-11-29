"""Обновления Windows: проверка, скачивание с прогрессом, пауза и возобновление.

Источники ключей (проверены по документации и описаниям Windows 10/11):
  пауза — HKLM\\SOFTWARE\\Microsoft\\WindowsUpdate\\UX\\Settings: PauseUpdatesExpiryTime, PauseUpdatesStartTime,
          PauseFeatureUpdatesStartTime; время в формате yyyy-MM-ddTHH:mm:ssZ; снятие — удалить эти строки;
  поиск и установка — COM Microsoft.Update.Session (тот же механизм, что у Центра обновления).
Пауза и снятие паузы пишут в HKLM, поэтому нужны права администратора; без них Mico честно говорит об этом.

Чистая логика (разбор ответов, даты, проценты) проверяется на любой машине; запись в реестр и PowerShell — только Windows.
"""
import datetime
import json
import os
import subprocess
import sys
import threading
import time

UX_KEY = r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
PAUSE_START = ("PauseUpdatesStartTime", "PauseFeatureUpdatesStartTime")
PAUSE_EXPIRY = "PauseUpdatesExpiryTime"
PAUSE_ALL = (PAUSE_EXPIRY, "PauseUpdatesStartTime", "PauseFeatureUpdatesStartTime",
             "PauseFeatureUpdatesEndTime", "PauseFeatureUpdatesStartTime", "PauseQualityUpdatesEndTime",
             "PauseQualityUpdatesStartTime")
PAUSE_MAX_DAYS = 35          # стандартный предел Windows; больше — только правкой системных значений, мы так не делаем

SEARCH = "IsInstalled=0 and Type='Software' and IsHidden=0"

# Текущий прогресс скачивания: окно агента читает его и рисует полоску.
PROGRESS = {"active": False, "title": "", "percent": 0, "done": 0, "total": 0, "message": ""}
_PROGRESS_LOCK = threading.Lock()


class UpdateError(Exception):
    """Понятная пользователю ошибка: нет прав, нет связи, Windows не ответил."""


# ---------- даты и пауза (чистая логика) ----------

def pause_values(days, now=None):
    """Значения реестра для паузы на days дней. Возвращает dict имя → строка."""
    days = int(days)
    if not 1 <= days <= PAUSE_MAX_DAYS:
        raise UpdateError(f"пауза — от 1 до {PAUSE_MAX_DAYS} дней")
    now = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(datetime.timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    expiry = now + datetime.timedelta(days=days)
    values = {name: now.strftime(fmt) for name in PAUSE_START}
    values[PAUSE_EXPIRY] = expiry.strftime(fmt)
    return values


def pause_until_text(value):
    """Строка «до 5 декабря» из PauseUpdatesExpiryTime. Пусто, если значение не разобрать."""
    try:
        when = datetime.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except (TypeError, ValueError):
        return ""
    local = when.astimezone()
    return local.strftime("%d.%m.%Y")


def progress_percent(done_bytes, total_bytes):
    """Процент скачивания для полоски: не больше 99, пока процесс не закончился."""
    if not total_bytes or total_bytes <= 0:
        return 0
    return max(0, min(99, int(done_bytes * 100 / total_bytes)))


# ---------- разбор ответа поиска обновлений (чистая логика) ----------

def parse_search(text):
    """Ответ PowerShell (JSON) → список обновлений. Пустой ответ — пустой список."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        raise UpdateError("Windows вернул непонятный ответ на проверку обновлений")
    if isinstance(data, dict):
        data = [data]
    out = []
    for item in data or []:
        if not isinstance(item, dict) or not item.get("Title"):
            continue
        kb = item.get("KB") or []
        if isinstance(kb, str):
            kb = [kb]
        out.append({
            "title": str(item["Title"]),
            "kb": ", ".join(f"KB{k}" for k in kb if k),
            "size": int(item.get("Size") or 0),
            "downloaded": bool(item.get("Downloaded")),
            "mandatory": bool(item.get("Mandatory")),
            "reboot": bool(item.get("Reboot")),
        })
    return out


def _mb(size):
    return f"{size / (1024 * 1024):.0f} МБ" if size else "размер неизвестен"


def describe_updates(items):
    """Текст для чата: что нашли и спрашиваем, скачивать ли."""
    if not items:
        return "Обновлений Windows нет: система актуальна."
    lines = [f"Нашёл обновлений: {len(items)}. Общий объём примерно "
             f"{_mb(sum(i['size'] for i in items))}."]
    for i in items[:8]:
        tag = " (важное)" if i["mandatory"] else ""
        lines.append(f"• {i['title']}{(' — ' + i['kb']) if i['kb'] else ''}, {_mb(i['size'])}{tag}")
    if len(items) > 8:
        lines.append(f"…и ещё {len(items) - 8}.")
    if any(i["reboot"] for i in items):
        lines.append("После установки понадобится перезагрузка.")
    lines.append("Скачать их сейчас? Скажите «да», и я начну.")
    return "\n".join(lines)


# ---------- PowerShell (только Windows) ----------

SEARCH_PS = (
    "$s = New-Object -ComObject Microsoft.Update.Session; "
    f"$r = $s.CreateUpdateSearcher().Search(\"{SEARCH}\"); $out = @(); "
    "foreach ($u in $r.Updates) { $out += [pscustomobject]@{ Title = $u.Title; Size = [int64]$u.MaxDownloadSize; "
    "Downloaded = [bool]$u.IsDownloaded; Mandatory = [bool]$u.IsMandatory; Reboot = [bool]$u.RebootRequired; "
    "KB = @($u.KBArticleIDs) } }; $out | ConvertTo-Json -Compress -Depth 3"
)

DOWNLOAD_PS = (
    "$s = New-Object -ComObject Microsoft.Update.Session; "
    f"$r = $s.CreateUpdateSearcher().Search(\"{SEARCH}\"); $coll = New-Object -ComObject Microsoft.Update.UpdateColl; "
    "foreach ($u in $r.Updates) { if (-not $u.EulaAccepted) { $u.AcceptEula() }; [void]$coll.Add($u) }; "
    "$d = $s.CreateUpdateDownloader(); $d.Updates = $coll; $res = $d.Download(); "
    "Write-Output (\"RESULT=\" + $res.ResultCode)"
)


def _ps(script, timeout=600):
    if sys.platform != "win32":
        raise UpdateError("обновления Windows проверяются только в Windows")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-Command", script], capture_output=True, text=True, timeout=timeout,
                           creationflags=flags)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise UpdateError(f"PowerShell не ответил: {e}")
    if r.returncode != 0 and not r.stdout.strip():
        raise UpdateError("Windows не смог выполнить проверку: " + (r.stderr or "ошибка").strip()[:200])
    return r.stdout


def check():
    """Поиск обновлений. Ничего не скачивает и не ставит."""
    return parse_search(_ps(SEARCH_PS))


def _download_dir():
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "SoftwareDistribution", "Download")


def _dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def download(items, notify=lambda t: None):
    """Скачивает найденные обновления. Процент — приблизительный: размер папки загрузок против общего объёма.
    Во время работы PROGRESS обновляется, окно агента рисует полоску; notify — строка в чат."""
    total = sum(i["size"] for i in items) or 0
    with _PROGRESS_LOCK:
        PROGRESS.update(active=True, title=items[0]["title"] if items else "", percent=0,
                        done=0, total=total, message="скачиваю")
    box = {}

    def work():
        try:
            box["out"] = _ps(DOWNLOAD_PS, timeout=6 * 3600)
        except UpdateError as e:
            box["err"] = str(e)

    th = threading.Thread(target=work, daemon=True)
    th.start()
    folder = _download_dir()
    last = -1
    while th.is_alive():
        done = _dir_size(folder) if os.path.isdir(folder) else 0
        pct = progress_percent(done, total)
        with _PROGRESS_LOCK:
            PROGRESS.update(percent=pct, done=done, total=total)
        if pct // 10 != last // 10 and pct > 0:
            last = pct
            notify(f"Скачиваю обновления: примерно {pct}%")
        time.sleep(0.5)
    th.join()
    if "err" in box:
        with _PROGRESS_LOCK:
            PROGRESS.update(active=False, message=box["err"])
        raise UpdateError(box["err"])
    result = box.get("out", "")
    ok = "RESULT=2" in result or "RESULT=3" in result            # 2 — успешно, 3 — успешно с предупреждениями
    with _PROGRESS_LOCK:
        PROGRESS.update(active=False, percent=100 if ok else PROGRESS["percent"],
                        message="готово" if ok else "не все обновления скачались")
    if not ok:
        raise UpdateError("Не все обновления скачались. Попробуйте позже или в «Параметрах» → Центр обновления.")
    return "Обновления скачаны. Установка произойдёт по расписанию Windows или после перезагрузки."


# ---------- пауза через реестр (нужны права администратора) ----------

class Registry:
    """Реальный реестр через winreg. В тестах вместо него подставляют словарь с теми же методами."""

    def __init__(self):
        import winreg
        self.w = winreg

    def set(self, name, value):
        key = self.w.CreateKeyEx(self.w.HKEY_LOCAL_MACHINE, UX_KEY, 0, self.w.KEY_SET_VALUE)
        try:
            self.w.SetValueEx(key, name, 0, self.w.REG_SZ, value)
        finally:
            self.w.CloseKey(key)

    def get(self, name):
        try:
            key = self.w.OpenKey(self.w.HKEY_LOCAL_MACHINE, UX_KEY, 0, self.w.KEY_QUERY_VALUE)
        except OSError:
            return None
        try:
            return self.w.QueryValueEx(key, name)[0]
        except OSError:
            return None
        finally:
            self.w.CloseKey(key)

    def delete(self, name):
        try:
            key = self.w.OpenKey(self.w.HKEY_LOCAL_MACHINE, UX_KEY, 0, self.w.KEY_SET_VALUE)
        except OSError:
            return
        try:
            self.w.DeleteValue(key, name)
        except OSError:
            pass
        finally:
            self.w.CloseKey(key)


def pause(days, reg=None, now=None):
    """Ставит паузу и читает значение обратно: так видно, что Windows его принял."""
    reg = reg or Registry()
    values = pause_values(days, now)
    try:
        for name, value in values.items():
            reg.set(name, value)
    except PermissionError:
        raise UpdateError("нужны права администратора: запустите Mico от имени администратора")
    except OSError as e:
        raise UpdateError(f"не получилось записать паузу: {e}")
    written = reg.get(PAUSE_EXPIRY)
    if written != values[PAUSE_EXPIRY]:
        raise UpdateError("Windows не сохранил паузу: значение в реестре не совпало")
    return f"Обновления приостановлены до {pause_until_text(written) or 'выбранной даты'}."


def resume(reg=None):
    reg = reg or Registry()
    try:
        for name in PAUSE_ALL:
            reg.delete(name)
    except PermissionError:
        raise UpdateError("нужны права администратора: запустите Mico от имени администратора")
    if reg.get(PAUSE_EXPIRY) is not None:
        raise UpdateError("Windows не снял паузу: попробуйте «Параметры» → Центр обновления → Возобновить")
    return "Пауза обновлений снята. Windows снова будет проверять и ставить обновления."


def paused_until(reg=None):
    """Текст «до ...» или пусто, если пауза не стоит."""
    reg = reg or Registry()
    return pause_until_text(reg.get(PAUSE_EXPIRY) or "")
