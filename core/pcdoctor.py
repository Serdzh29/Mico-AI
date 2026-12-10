"""PC Doctor: безопасная диагностика Windows/ПК. Только чтение, без удаления и изменения настроек."""
import os
import re
import time

COMMAND_RE = re.compile(r"^\s*(?:проверь\s+(?:мой\s+)?(?:пк|компьютер|ноутбук)|диагностика\s+(?:пк|компьютера)|запусти\s+pc\s*doctor|pc\s*doctor)\s*[.!?]*$", re.I)

def command(text):
    return bool(COMMAND_RE.match(str(text or "").strip()))


def _check(key, title, status, value, detail, recommendation=""):
    return {"id": key, "title": title, "status": status, "value": value,
            "detail": detail, "recommendation": recommendation}


def scan(psutil_module=None, disk_paths=None, now=None):
    if psutil_module is None:
        import psutil as psutil_module
    ps = psutil_module
    now = time.time() if now is None else float(now)
    if disk_paths is not None:
        paths = list(disk_paths)
    elif os.name == "nt":
        # Проверяем локальные диски с буквами (C:, D: и т. д.), пропуская пустые CD-ROM/оптические приводы и сетевые шары.
        try:
            paths = [
                part.mountpoint for part in ps.disk_partitions(all=False)
                if getattr(part, "mountpoint", "") and len(part.mountpoint) >= 2
                and part.mountpoint[1] == ":"
                and "cdrom" not in str(getattr(part, "opts", "")).lower()
                and bool(getattr(part, "fstype", ""))
            ]
        except Exception:
            paths = []
        if not paths:
            paths = ["C:\\"]
    else:
        paths = ["/"]
    checks = []

    try:
        cpu = float(ps.cpu_percent(interval=0.25))
        status = "warning" if cpu >= 90 else "ok"
        checks.append(_check("cpu", "Процессор", status, f"{cpu:.0f}%",
                             "Мгновенная общая загрузка процессора.",
                             "Посмотри список тяжёлых программ, если высокая нагрузка держится долго." if status == "warning" else ""))
    except Exception as exc:
        checks.append(_check("cpu", "Процессор", "unknown", "Недоступно", str(exc)))

    try:
        vm = ps.virtual_memory()
        pct = float(vm.percent)
        status = "warning" if pct >= 90 else "ok"
        checks.append(_check("ram", "Оперативная память", status, f"{pct:.0f}% занято",
                             f"Используется {vm.used / 1024**3:.1f} из {vm.total / 1024**3:.1f} ГБ.",
                             "Закрой ненужные вкладки и приложения, предварительно сохранив работу." if status == "warning" else ""))
    except Exception as exc:
        checks.append(_check("ram", "Оперативная память", "unknown", "Недоступно", str(exc)))

    try:
        swap = ps.swap_memory()
        pct = float(swap.percent)
        status = "warning" if pct >= 80 else "ok"
        checks.append(_check("swap", "Файл подкачки", status, f"{pct:.0f}%",
                             f"Используется {swap.used / 1024**3:.1f} из {swap.total / 1024**3:.1f} ГБ."))
    except Exception:
        pass

    for path in paths:
        try:
            usage = ps.disk_usage(path)
            free_pct = usage.free * 100 / usage.total if usage.total else 0
            status = "warning" if free_pct < 12 else "ok"
            checks.append(_check("disk_" + str(path).replace("\\", "").replace("/", "root"),
                                 f"Свободное место · {path}", status,
                                 f"{free_pct:.0f}% свободно",
                                 f"Свободно {usage.free / 1024**3:.1f} из {usage.total / 1024**3:.1f} ГБ.",
                                 "Проверь крупные файлы и корзину. Перед удалением Mico ничего не меняет." if status == "warning" else ""))
        except Exception as exc:
            checks.append(_check("disk", f"Диск · {path}", "unknown", "Недоступно", str(exc)))

    try:
        boot = float(ps.boot_time())
        hours = max(0, int((now - boot) // 3600))
        checks.append(_check("uptime", "Время работы Windows", "ok", f"{hours // 24} дн. {hours % 24} ч.",
                             "Время с последней загрузки Windows."))
    except Exception:
        pass

    try:
        battery = ps.sensors_battery()
        if battery is not None:
            status = "warning" if battery.percent <= 15 and not battery.power_plugged else "ok"
            value = f"{battery.percent:.0f}%" + (" · питание подключено" if battery.power_plugged else "")
            checks.append(_check("battery", "Батарея", status, value, "Состояние батареи по данным Windows."))
    except Exception:
        pass

    try:
        by_name = {}
        for p in ps.process_iter(["pid", "name", "memory_info"]):
            try:
                info = p.info
                mem = getattr(info.get("memory_info"), "rss", 0) if info.get("memory_info") else 0
                name = str(info.get("name") or "Программа")
                if mem:
                    by_name[name] = by_name.get(name, 0) + mem
            except Exception:
                continue
        top = sorted(((mem, name) for name, mem in by_name.items()), reverse=True)[:3]
        def _fmt_mem(b):
            gb = b / 1024**3
            return f"{gb:.1f} ГБ" if gb >= 0.1 else f"{max(1, int(round(b / 1024**2)))} МБ"
        if top:
            checks.append(_check("top_processes", "Программы с наибольшим расходом памяти", "info",
                                 "; ".join(f"{name}: {_fmt_mem(mem)}" for mem, name in top),
                                 "Суммарная память по приложениям. Это наблюдение, а не рекомендация закрыть программу."))
    except Exception:
        pass

    warnings = sum(c["status"] == "warning" for c in checks)
    unknown = sum(c["status"] == "unknown" for c in checks)
    overall = "warning" if warnings else ("unknown" if unknown else "ok")
    return {"created_at": now, "overall": overall, "checks": checks,
            "summary": f"Проверено показателей: {len(checks)}. Предупреждений: {warnings}."}


def format_report(report):
    out = ["Диагностика Mico PC Doctor", report.get("summary", "")]
    for c in report.get("checks", []):
        mark = {"ok": "✓", "warning": "⚠", "unknown": "?", "info": "•"}.get(c.get("status"), "•")
        out.append(f"{mark} {c.get('title')}: {c.get('value')} — {c.get('detail')}")
        if c.get("recommendation"):
            out.append("  Рекомендация: " + c["recommendation"])
    out.append("\nPC Doctor только анализирует показатели. Он не закрывает программы и не меняет настройки Windows.")
    return "\n".join(out)
