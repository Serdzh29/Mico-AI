"""Что тормозит компьютер: самые прожорливые программы. Закрываем только по подтверждению и вежливо —
через окно (WM_CLOSE), программа сама спросит про несохранённое. Системные процессы не трогаем никогда."""
import os, re, time

PHRASE = re.compile(
    r"^(?:что\s+(?:сейчас\s+)?(?:тормозит|грузит|жрёт|жрет|нагружает|съедает)\w*"
    r"(?:\s+(?:компьютер\w*|ноутбук\w*|пк|систем\w*|процессор\w*|память|озу))?"
    r"|кто\s+(?:сейчас\s+)?(?:грузит|тормозит|жрёт|жрет)\w*(?:\s+(?:процессор\w*|память|озу))?"
    r"|почему\s+(?:(?:компьютер\w*|ноутбук\w*|пк|система)\s+)?(?:тормозит|медленно\w*|лагает|тупит)"
    r"(?:\s+(?:компьютер\w*|ноутбук\w*|пк|система))?)$")

# Процессы, которые нельзя трогать ни при каких условиях: система, оболочка, сама Mico AI.
PROTECTED = {
    "system", "system idle process", "registry", "memory compression", "idle",
    "explorer.exe", "dwm.exe", "svchost.exe", "csrss.exe", "winlogon.exe", "lsass.exe", "services.exe",
    "wininit.exe", "smss.exe", "fontdrvhost.exe", "sihost.exe", "taskhostw.exe", "audiodg.exe",
    "msmpeng.exe", "runtimebroker.exe", "searchhost.exe", "startmenuexperiencehost.exe",
    "shellexperiencehost.exe", "textinputhost.exe", "ctfmon.exe", "conhost.exe", "spoolsv.exe",
    "python.exe", "pythonw.exe", "mico.exe", "dllhost.exe", "wudfhost.exe",
}
CPU_MIN = 15          # % всего процессора
MEM_MIN = 800 * 1024 * 1024   # байт: от 800 МБ памяти уже заметно


PHRASE_STARTUP = re.compile(
    r"^(?:что\s+в\s+автозагрузке|покажи\s+автозагрузку|программы\s+в\s+автозагрузке|список\s+автозагрузки)\W*$",
    re.IGNORECASE,
)


def command(ql):
    return bool(PHRASE.match((ql or "").lower().strip(" .!?").replace("ё", "е")))


def is_startup_query(ql):
    return bool(PHRASE_STARTUP.match((ql or "").lower().strip(" .!?").replace("ё", "е")))


def startup_items():
    """Читает список программ из автозагрузки Windows (реестр Run + папка Startup). Только чтение."""
    items = []
    seen = set()
    try:
        import winreg
        for hive, scope in ((winreg.HKEY_CURRENT_USER, "Пользователь"), (winreg.HKEY_LOCAL_MACHINE, "Система")):
            try:
                with winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
                    i = 0
                    while True:
                        try:
                            name, val, _t = winreg.EnumValue(key, i)
                            i += 1
                            if name and name.lower() not in seen:
                                seen.add(name.lower())
                                items.append({"name": name, "cmd": str(val), "scope": scope})
                        except OSError:
                            break
            except OSError:
                continue
    except ImportError:
        pass
    startup_dir = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
    if startup_dir and os.path.isdir(startup_dir):
        try:
            for fn in sorted(os.listdir(startup_dir)):
                if fn.lower().endswith((".lnk", ".exe", ".bat", ".cmd")) and fn.lower() not in seen:
                    seen.add(fn.lower())
                    items.append({"name": os.path.splitext(fn)[0], "cmd": os.path.join(startup_dir, fn), "scope": "Папка Startup"})
        except OSError:
            pass
    return items


def format_startup(items):
    if not items:
        return "В автозагрузке Windows ничего лишнего не нашлось 👌"
    lines = [f"В автозагрузке Windows ({len(items)}):"]
    for it in items[:15]:
        lines.append(f"• {it['name']} ({it['scope']})")
    if len(items) > 15:
        lines.append(f"… и ещё {len(items) - 15}")
    lines.append("Отключить ненужные программы можно в «Диспетчере задач → Автозагрузка».")
    return "\n".join(lines)


def is_protected(name, pid=None):
    return (name or "").lower() in PROTECTED or pid in (None, 0, 4, os.getpid())


def pick(samples, limit=3):
    """samples: [{'name', 'pid', 'cpu' (% всего ПК), 'mem' (байт)}]. Возвращает самые заметные, без системных."""
    rows = [s for s in samples if not is_protected(s.get("name"), s.get("pid"))
            and (s.get("cpu", 0) >= CPU_MIN or s.get("mem", 0) >= MEM_MIN)]
    rows.sort(key=lambda s: (-s.get("cpu", 0), -s.get("mem", 0)))
    return rows[:limit]


def describe(s):
    return f"{s['name']}: процессор {s.get('cpu', 0):.0f}%, память {s.get('mem', 0) / 1024 ** 3:.1f} ГБ"


def sample(wait=0.28):
    """Быстрый замер нагрузки пользовательских программ за короткий промежуток. Только чтение."""
    import psutil
    procs = []
    for p in psutil.process_iter(["name", "pid"]):
        try:
            nm = p.info.get("name") or ""
            if is_protected(nm, p.info.get("pid")):
                continue
            p.cpu_percent(None)
            procs.append((p, nm))
        except psutil.Error:
            pass
    time.sleep(wait)
    cores = psutil.cpu_count() or 1
    out = []
    for p, nm in procs:
        try:
            out.append({"name": nm or p.name(), "pid": p.pid,
                        "cpu": p.cpu_percent(None) / cores, "mem": p.memory_info().rss})
        except psutil.Error:
            continue
    return out


def windows_of(pid):
    """Видимые окна верхнего уровня этого процесса: [hwnd]."""
    import win32process
    from win import system as winctl
    found = []
    for hwnd in winctl._enum_top_hwnds():
        try:
            if win32process.GetWindowThreadProcessId(hwnd)[1] == pid:
                found.append(hwnd)
        except Exception:
            continue
    return found


def close_gently(pid):
    """Просит окна закрыться (WM_CLOSE). Возвращает число окон, которым отправили запрос. 0 — окон нет."""
    from win import system as winctl
    hwnds = windows_of(pid)
    for h in hwnds:
        winctl.close_window(h)
    return len(hwnds)
