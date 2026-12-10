"""Минимальный клиент MCP по stdio (JSON-RPC 2.0, одно сообщение — одна строка). Без сторонних пакетов,
чтобы Mico оставалась лёгкой. Сервер (например Windows-MCP) запускается отдельным процессом.

Один вызов за раз: цикл агента и так последовательный. Если сервер упал или перестал отвечать,
следующий вызов запускает его заново. Чистая логика разбора и протокола проверяется на любой машине
(tests/test_winmcp.py запускает настоящий процесс-заглушку вместо Windows-MCP)."""
import collections, json, os, queue, subprocess, threading, time

PROTOCOL = "2024-11-05"
INIT_TIMEOUT = 240       # первый запуск через uvx скачивает Python и зависимости — это минуты
CALL_TIMEOUT = 90        # один вызов инструмента
LOG_TAIL = 40              # сколько последних строк вывода сервера помним (для окна агента)
IMAGE_TEXT = "[снимок экрана получен; модель его не видит, нужен текст из Snapshot]"


INSTALL_HINT = {
    "npx": "Нужен Node.js (с ним ставится npx): установите Node.js LTS с nodejs.org и перезапустите Mico",
    "uvx": "Нужен uv (с ним ставится uvx): установите uv с astral.sh/uv и перезапустите Mico",
}


def missing_hint(exe, label):
    """Понятный текст, когда нужная программа не установлена в системе (например, npx или uvx)."""
    hint = INSTALL_HINT.get(os.path.basename(str(exe)).lower().removesuffix(".cmd").removesuffix(".exe"), "")
    return f"«{label}» не запустился: не найдена команда «{exe}». {hint}".rstrip(". ") + "."


def _kill_tree(proc):
    """Завершает процесс сервера вместе с дочерними. uvx и npx запускают сам сервер отдельным процессом:
    на Windows proc.kill() убивает только uvx/npx, а python/node сервера оставался висеть."""
    try:
        if proc.poll() is not None:
            return
    except Exception:
        return
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=5,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass


class McpError(Exception):
    """Ошибка сервера или связи с ним. Текст понятен пользователю."""


def server_env(base=None):
    """Окружение сервера. Телеметрия Windows-MCP выключена: Mico ничего не отправляет наружу."""
    env = dict(os.environ if base is None else base)
    env.update({"POSTHOG_API_KEY": "",            # пустой ключ — аналитика не создаётся
                "ANONYMIZED_TELEMETRY": "false", "DO_NOT_TRACK": "1",
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    return env


def text_of(result):
    """Текст из ответа инструмента: текстовые куски склеиваем, картинки заменяем короткой пометкой."""
    parts = []
    payload = result or {}
    for block in payload.get("content") or []:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "text":
            parts.append(str(block.get("text", "")))
        elif kind == "image":
            parts.append(IMAGE_TEXT)
        else:
            parts.append(f"[{kind or 'данные'}]")
    # Некоторые MCP-серверы присылают результат только в structuredContent, без content[].text.
    if not any(p.strip() for p in parts) and payload.get("structuredContent") is not None:
        structured = payload.get("structuredContent")
        parts.append(structured if isinstance(structured, str) else json.dumps(structured, ensure_ascii=False))
    return "\n".join(p for p in parts if p).strip()


class StdioClient:
    def __init__(self, argv, env=None, cwd=None, on_stage=None, on_log=None, label="Windows-MCP"):
        self.label = label                                  # как называть сервер в сообщениях пользователю
        self.argv = list(argv)
        self.env = env if env is not None else server_env()
        self.cwd = cwd
        self.proc = None
        self.tools = []
        self._lock = threading.RLock()
        self._inbox = queue.Queue()
        self._next_id = 1
        self.on_stage = on_stage or (lambda text: None)     # этапы запуска: для окна агента
        self.on_log = on_log or (lambda line: None)         # строки вывода сервера (скачивание uvx/npx)
        self.log_tail = collections.deque(maxlen=LOG_TAIL)

    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self):
        """Запускает сервер, знакомится с ним и читает список инструментов. Возвращает список."""
        with self._lock:
            return self._start_locked()

    def call(self, name, arguments=None, timeout=CALL_TIMEOUT):
        """Вызов инструмента. Возвращает текст ответа; при ошибке сервера — McpError."""
        with self._lock:
            if not self.alive():
                self._start_locked()
            result = self._request_locked("tools/call", {"name": name, "arguments": arguments or {}}, timeout)
        text = text_of(result)
        if result.get("isError"):
            raise McpError(text or f"{self.label} сообщил об ошибке")
        return text

    def stop(self):
        """Останавливает сервер. Сначала без замка: если сервер ещё запускается (uvx/npx скачивает пакеты),
        start() держит замок до 4 минут, и окно настроек раньше висело до конца скачивания."""
        proc = self.proc
        if proc is not None:
            _kill_tree(proc)
        self._inbox.put(None)                             # будим запрос, который ждёт ответа: он завершится ошибкой
        with self._lock:
            self._stop_locked()

    # --- внутреннее: всё ниже вызывается с замком ---

    def _start_locked(self):
        self._stage("запускаю сервер (первый раз скачивается пакет)")
        self._spawn()
        self._stage("подключаюсь к серверу")
        self._request_locked("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                            "clientInfo": {"name": "mico-ai", "version": "1"}}, INIT_TIMEOUT)
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._stage("получаю список инструментов")
        self.tools = self._list_tools_locked()
        self._stage("готово")
        return self.tools

    def _stage(self, text):
        try:
            self.on_stage(text)
        except Exception:
            pass                                   # окно не должно ломать запуск сервера

    def _spawn(self):
        self._stop_locked()
        self._inbox = queue.Queue()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)       # без окна консоли на Windows
        try:
            # stderr читаем в фоне: иначе переполненная труба повесит сервер; строки видны в окне агента
            self.proc = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, env=self.env, cwd=self.cwd,
                                         creationflags=flags)
        except OSError as e:
            self.proc = None
            raise McpError(missing_hint(self.argv[0], self.label) if isinstance(e, FileNotFoundError)
                           else f"«{self.label}» не запустился ({self.argv[0]}): {e}")
        threading.Thread(target=self._read_loop, args=(self.proc, self._inbox), daemon=True).start()
        threading.Thread(target=self._drain_err, args=(self.proc,), daemon=True).start()

    def _drain_err(self, proc):
        """Читает stderr сервера: последние строки — в log_tail и в on_log."""
        try:
            for raw in proc.stderr:
                line = raw.decode("utf-8", "replace").strip()
                if line:
                    self.log_tail.append(line)
                    try:
                        self.on_log(line)
                    except Exception:
                        pass
        except (OSError, ValueError):
            pass

    @staticmethod
    def _read_loop(proc, inbox):
        try:
            for raw in proc.stdout:
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                try:
                    inbox.put(json.loads(line))
                except ValueError:
                    continue                  # посторонний вывод не ломает разбор ответов
        except (OSError, ValueError):
            pass                              # трубу закрыли при остановке — это штатно
        finally:
            inbox.put(None)                   # конец потока: сервер закрылся

    def _send(self, msg):
        data = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
        except (OSError, ValueError, AttributeError) as e:
            self._stop_locked()
            raise McpError(f"связь с {self.label} прервалась: {e}")

    def _request_locked(self, method, params, timeout):
        rid = self._next_id
        self._next_id += 1
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        deadline = time.time() + timeout
        while True:
            left = deadline - time.time()
            if left <= 0:
                self._stop_locked()           # зависший сервер перезапустим при следующем вызове
                raise McpError(f"{self.label} не ответил вовремя")
            try:
                msg = self._inbox.get(timeout=left)
            except queue.Empty:
                continue
            if msg is None:
                self._stop_locked()
                raise McpError(f"{self.label} закрылся во время работы")
            if "method" in msg and "id" in msg:   # запрос от сервера к нам
                self._answer_server(msg)
                continue
            if msg.get("id") != rid:              # уведомления и чужие ответы пропускаем
                continue
            if "error" in msg:
                err = msg.get("error") or {}
                raise McpError(str(err.get("message") or err))
            return msg.get("result") or {}

    def _answer_server(self, msg):
        if msg.get("method") == "ping":
            self._send({"jsonrpc": "2.0", "id": msg["id"], "result": {}})
        else:
            self._send({"jsonrpc": "2.0", "id": msg["id"],
                        "error": {"code": -32601, "message": "не поддерживается клиентом Mico"}})

    def _list_tools_locked(self):
        tools, cursor = [], None
        for _ in range(20):                       # страниц не больше двадцати: защита от зацикливания
            params = {"cursor": cursor} if cursor else {}
            res = self._request_locked("tools/list", params, CALL_TIMEOUT)
            tools += [t for t in (res.get("tools") or []) if isinstance(t, dict)]
            cursor = res.get("nextCursor")
            if not cursor:
                break
        return tools

    def _stop_locked(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        _kill_tree(proc)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            try:
                pipe.close()
            except Exception:
                pass
