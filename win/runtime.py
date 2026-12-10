"""Свои копии Node.js и uv для агента Mico Flow (папка %APPDATA%/Mico/runtime).

Пользователю ничего не нужно ставить вручную: при первом запуске сервера Mico скачивает официальный архив
(nodejs.org, github.com/astral-sh/uv), сверяет SHA-256 и распаковывает в свою папку.
npx запускаем как node.exe + npx-cli.js: файл npx.cmd функция Popen без оболочки не находит.
Если скачать не вышло, берём системные Node.js и uv. Вне Windows модуль ничего не меняет."""
import hashlib, os, platform, shutil, sys, tempfile, threading, zipfile

NODE_VERSION = "22.12.0"                 # LTS. Меняешь версию — обнови и хеши ниже (или оставь пустыми)
UV_VERSION = "0.5.11"
# Хеши архивов. Пустые — берём из официального списка рядом с архивом (SHASUMS256.txt, .sha256).
# Вписанный сюда хеш надёжнее скачанного: https://nodejs.org/dist/v<версия>/SHASUMS256.txt
NODE_SHA256 = {"x64": "", "arm64": ""}
UV_SHA256 = {"x64": "", "arm64": ""}

_lock = threading.Lock()


def root():
    return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Mico", "runtime")


def _arch():
    return "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"


def node_dir():
    return os.path.join(root(), f"node-v{NODE_VERSION}-win-{_arch()}")


def uv_dir():
    return os.path.join(root(), f"uv-{UV_VERSION}-{_arch()}")


def _get(url, stream=False):
    import requests
    r = requests.get(url, timeout=(15, 60), stream=stream)
    r.raise_for_status()
    return r


def _download(url, dest, on_log):
    """Скачивает файл и считает SHA-256. Строки журнала понимает win/agentsetup.Tracker: шкала работает сама."""
    name = url.rsplit("/", 1)[-1]
    h = hashlib.sha256()
    with _get(url, stream=True) as r:
        size = int(r.headers.get("Content-Length") or 0)
        on_log(f"Downloading {name} ({size / 1048576:.1f}MiB)" if size else f"Downloading {name}")
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                if chunk:
                    f.write(chunk)
                    h.update(chunk)
    on_log(f"Downloaded {name}")
    return h.hexdigest()


def _safe_extract(zpath, dest):
    """Распаковка с защитой от путей за пределами папки (zip slip)."""
    base = os.path.realpath(dest)
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            p = os.path.realpath(os.path.join(base, m.filename))
            if p != base and not p.startswith(base + os.sep):
                raise RuntimeError("в архиве путь за пределами папки, не распаковываю")
        z.extractall(base)


def _install(url, want, target, marker, on_stage, on_log):
    os.makedirs(root(), exist_ok=True)
    fd, zpath = tempfile.mkstemp(suffix=".zip", dir=root())
    os.close(fd)
    tmp = target + ".part"
    name = url.rsplit("/", 1)[-1]
    try:
        if not want:
            raise RuntimeError(f"не нашёл контрольную сумму для {name}")
        got = _download(url, zpath, on_log)
        if got.lower() != want.strip().lower():
            raise RuntimeError(f"контрольная сумма {name} не совпала, файл не использую")
        on_stage("распаковываю " + os.path.basename(target))
        shutil.rmtree(tmp, ignore_errors=True)
        _safe_extract(zpath, tmp)
        src = next((d for d, _dirs, files in os.walk(tmp) if marker in files), None)
        if src is None:
            raise RuntimeError(f"в архиве {name} нет {marker}")
        shutil.rmtree(target, ignore_errors=True)
        os.replace(src, target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            os.remove(zpath)
        except OSError:
            pass


def _sha_from_list(text, name):
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name:
            return parts[0]
    return ""


def ensure_node(on_stage=lambda t: None, on_log=lambda l: None):
    """Папка своей копии Node.js. Если её нет — скачивает (один раз)."""
    d = node_dir()
    if not os.path.isfile(os.path.join(d, "node.exe")):
        with _lock:
            if not os.path.isfile(os.path.join(d, "node.exe")):
                name = f"node-v{NODE_VERSION}-win-{_arch()}.zip"
                base = f"https://nodejs.org/dist/v{NODE_VERSION}/"
                on_stage("скачиваю Node.js для Playwright")
                want = NODE_SHA256.get(_arch()) or _sha_from_list(_get(base + "SHASUMS256.txt").text, name)
                _install(base + name, want, d, "node.exe", on_stage, on_log)
    return d


def ensure_uv(on_stage=lambda t: None, on_log=lambda l: None):
    """Папка своей копии uv (uv.exe и uvx.exe). Если её нет — скачивает (один раз)."""
    d = uv_dir()
    if not os.path.isfile(os.path.join(d, "uvx.exe")):
        with _lock:
            if not os.path.isfile(os.path.join(d, "uvx.exe")):
                triple = "aarch64-pc-windows-msvc" if _arch() == "arm64" else "x86_64-pc-windows-msvc"
                url = f"https://github.com/astral-sh/uv/releases/download/{UV_VERSION}/uv-{triple}.zip"
                on_stage("скачиваю uv для Windows-MCP")
                want = UV_SHA256.get(_arch()) or (_get(url + ".sha256").text.split() or [""])[0]
                _install(url, want, d, "uvx.exe", on_stage, on_log)
    return d


def _system(exe):
    """Системная программа: по PATH (shutil.which учитывает PATHEXT и находит npx.cmd) и в обычных папках
    установки. Папки нужны, если Node.js или uv поставили уже после запуска Mico: PATH у процесса старый."""
    found = shutil.which(exe)
    if found:
        return found
    home = os.path.expanduser("~")
    for d in (os.path.join(os.environ.get("ProgramFiles") or "C:/Program Files", "nodejs"),
              os.path.join(os.environ.get("LOCALAPPDATA") or home, "Programs", "nodejs"),
              os.path.join(home, ".local", "bin"), os.path.join(home, ".cargo", "bin")):
        for ext in (".exe", ".cmd", ""):
            p = os.path.join(d, exe + ext)
            if os.path.isfile(p):
                return p
    return None


def _npx_cli(node_folder):
    return os.path.join(node_folder, "node_modules", "npm", "bin", "npx-cli.js")


def _kind(exe):
    n = os.path.basename(exe).lower()
    for suf in (".exe", ".cmd"):
        if n.endswith(suf):
            n = n[:-len(suf)]
    return n


def _cached_uvx_tool(argv):
    """Ищет уже собранный uv-кэш для «uvx --from <pkg==ver> <tool> ...» (без похода в PyPI при каждом старте).
    Экономит минуты на медленном PyPI и не ломается, когда выходит новая транзитивная зависимость."""
    if len(argv) < 4 or argv[1] != "--from":
        return None
    spec = str(argv[2]).strip()
    tool = str(argv[3]).strip()
    tail = argv[4:]
    if not tool or any(ch in tool for ch in ("/", "\\", ":")):
        return None
    pkg_name, pkg_ver = (spec.split("==", 1) + [""])[:2]
    dist_prefix = pkg_name.lower().replace("-", "_") + (f"-{pkg_ver}" if pkg_ver else "-")
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    roots = [
        os.path.join(local, "uv", "cache", "archive-v0"),
        os.path.join(local, "uv", "tools"),
    ]
    best = None  # (mtime, exe_path)
    for rdir in roots:
        if not os.path.isdir(rdir):
            continue
        try:
            entries = os.listdir(rdir)
        except OSError:
            continue
        for sub in entries:
            exe = os.path.join(rdir, sub, "Scripts", f"{tool}.exe")
            if not os.path.isfile(exe):
                continue
            sp = os.path.join(rdir, sub, "Lib", "site-packages")
            if not os.path.isdir(sp):
                continue
            try:
                ok = any(n.lower().startswith(dist_prefix) and n.lower().endswith(".dist-info")
                         for n in os.listdir(sp))
            except OSError:
                ok = False
            if not ok:
                continue
            try:
                mt = os.path.getmtime(exe)
            except OSError:
                mt = 0.0
            if best is None or mt > best[0]:
                best = (mt, exe)
    if best is None:
        return None
    exe = best[1]
    return [exe] + tail, [os.path.dirname(exe)]


def prepare(argv, on_stage=lambda t: None, on_log=lambda l: None):
    """Команда сервера -> (argv с полными путями, папки для начала PATH). Node.js и uv при нужде скачивает.
    Полный путь из настроек не трогаем; кавычки вокруг пути убираем (shlex с posix=False их оставляет)."""
    argv = [str(a).strip('"') for a in argv]
    if sys.platform != "win32" or not argv or os.path.isabs(argv[0]):
        return argv, []
    kind = _kind(argv[0])
    if kind not in ("npx", "uvx"):
        found = _system(argv[0])
        return ([found] + argv[1:] if found else argv), []
    # 0. Для uvx: если нужная версия пакета уже полностью собрана в кэше uv — запускаем напрямую (0 мс, без PyPI)
    if kind == "uvx":
        cached = _cached_uvx_tool(argv)
        if cached is not None:
            on_stage("запускаю из локального кэша")
            return cached
    # 1. Если своя копия уже скачана ранее — берём сразу (0 мс)
    if kind == "npx":
        d = node_dir()
        if os.path.isfile(os.path.join(d, "node.exe")) and os.path.isfile(_npx_cli(d)):
            return [os.path.join(d, "node.exe"), _npx_cli(d)] + argv[1:], [d]
        # 2. Если системный Node.js уже установлен — используем сразу, без скачивания с сети
        node = _system("node")
        if node and os.path.isfile(_npx_cli(os.path.dirname(node))):
            return [node, _npx_cli(os.path.dirname(node))] + argv[1:], [os.path.dirname(node)]
    else:
        d = uv_dir()
        if os.path.isfile(os.path.join(d, "uvx.exe")):
            return [os.path.join(d, "uvx.exe")] + argv[1:], [d]
        # 2. Если системный uvx уже установлен — используем сразу (не виснем на скачивании с GitHub)
        sys_uvx = _system("uvx")
        if sys_uvx:
            return [sys_uvx] + argv[1:], [os.path.dirname(sys_uvx)]

    # 3. В системе нет — скачиваем свою портативную копию
    try:
        if kind == "npx":
            d = ensure_node(on_stage, on_log)
            return [os.path.join(d, "node.exe"), _npx_cli(d)] + argv[1:], [d]
        d = ensure_uv(on_stage, on_log)
        return [os.path.join(d, "uvx.exe")] + argv[1:], [d]
    except Exception as e:
        on_log(f"своя копия не готова: {e}")
        found = _system(kind)
        if not found:
            what = "Node.js" if kind == "npx" else "uv"
            raise RuntimeError(f"не удалось скачать {what}: {e}. Проверь интернет и включи сервер ещё раз")
        return [found] + argv[1:], [os.path.dirname(found)]


def env(base, paths):
    """Окружение сервера: своя папка Node.js или uv идёт первой в PATH (npm запускает node по PATH)."""
    e = dict(base)
    if paths:
        e["PATH"] = os.pathsep.join(list(paths) + [e.get("PATH", "")])
    e.update({"npm_config_update_notifier": "false", "npm_config_fund": "false", "npm_config_audit": "false"})
    return e
