"""Характеристики ПК по запросу: процессор, память, видеокарта, диски, Windows.

Данные берутся из WMI (Get-CimInstance) через PowerShell, живая загрузка и занятая память — через psutil,
если он установлен. Разбор и текст ответа — чистая логика, проверяется на любой машине.
"""
import json
import subprocess
import sys

PS = (
    "$o = [pscustomobject]@{ "
    "cpu = @(Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed); "
    "os = @(Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture, TotalVisibleMemorySize); "
    "gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion); "
    "ram = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity, Speed); "
    "disk = @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Select-Object DeviceID, Size, FreeSpace); "
    "board = @(Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer, Product) }; "
    "$o | ConvertTo-Json -Depth 4 -Compress"
)


def parse(text):
    """JSON от PowerShell → словарь с списками. Пустой или битый ответ даёт понятную ошибку."""
    text = (text or "").strip()
    if not text:
        raise RuntimeError("Windows не вернул данные о компьютере")
    try:
        data = json.loads(text)
    except ValueError:
        raise RuntimeError("Windows вернул непонятный ответ о компьютере")
    if not isinstance(data, dict):
        raise RuntimeError("Windows вернул непонятный ответ о компьютере")
    return data


def _as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _gb(n):
    return f"{int(n) / (1024 ** 3):.1f} ГБ" if n else "?"


def format_specs(data, live=None):
    """Текст для чата. live — словарь {'cpu_load': %, 'ram_used_pct': %} или None."""
    lines = []
    cpu = _as_list(data.get("cpu"))
    if cpu:
        c = cpu[0]
        ghz = (c.get("MaxClockSpeed") or 0) / 1000
        lines.append(f"Процессор: {str(c.get('Name', '?')).strip()}, "
                     f"{c.get('NumberOfCores', '?')} ядер / {c.get('NumberOfLogicalProcessors', '?')} потоков, "
                     f"до {ghz:.2f} ГГц")
    os_ = _as_list(data.get("os"))
    total_ram = 0
    if os_:
        o = os_[0]
        total_ram = int(o.get("TotalVisibleMemorySize") or 0) * 1024        # WMI отдаёт килобайты
        lines.append(f"Windows: {o.get('Caption', '?')}, сборка {o.get('BuildNumber', '?')}, "
                     f"{o.get('OSArchitecture', '')}")
    if total_ram:
        lines.append(f"Оперативная память: {_gb(total_ram)}")
    ram = _as_list(data.get("ram"))
    if ram:
        sticks = ", ".join(f"{_gb(r.get('Capacity'))}" + (f" {r.get('Speed')} МГц" if r.get("Speed") else "")
                           for r in ram)
        lines.append(f"Планки памяти: {sticks}")
    for g in _as_list(data.get("gpu")):
        if g.get("Name"):
            lines.append(f"Видеокарта: {str(g['Name']).strip()}" +
                         (f", драйвер {g['DriverVersion']}" if g.get("DriverVersion") else ""))
    for d in _as_list(data.get("disk")):
        size, free = d.get("Size") or 0, d.get("FreeSpace") or 0
        lines.append(f"Диск {d.get('DeviceID', '?')}: свободно {_gb(free)} из {_gb(size)}")
    board = _as_list(data.get("board"))
    if board and board[0].get("Product"):
        b = board[0]
        lines.append(f"Материнская плата: {b.get('Manufacturer', '')} {b.get('Product')}".strip())
    if live:
        if live.get("cpu_load") is not None:
            lines.append(f"Сейчас загрузка процессора: {live['cpu_load']:.0f}%")
        if live.get("ram_used_pct") is not None:
            lines.append(f"Сейчас занято памяти: {live['ram_used_pct']:.0f}%")
    if not lines:
        return "Не смог собрать характеристики: Windows ничего не вернул."
    return "\n".join(lines)


def live_numbers():
    """Загрузка процессора и память прямо сейчас. Без psutil — пусто (не ошибка)."""
    try:
        import psutil
    except ImportError:
        return None
    return {"cpu_load": psutil.cpu_percent(interval=0.5), "ram_used_pct": psutil.virtual_memory().percent}


def specs(run=None):
    """Главная функция: собрать и отформатировать. run — подмена для тестов (возвращает текст JSON)."""
    if run is None:
        if sys.platform != "win32":
            raise RuntimeError("характеристики ПК собираются только в Windows")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS],
                           capture_output=True, text=True, timeout=120, creationflags=flags)
        run = lambda: r.stdout
    return format_specs(parse(run()), live_numbers())
