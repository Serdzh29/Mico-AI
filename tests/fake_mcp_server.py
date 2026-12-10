"""Заглушка MCP-сервера по stdio для проверок tests/test_winmcp.py. Говорит тем же протоколом, что Windows-MCP,
но ничего не делает в Windows. Имя файла не начинается с test_, поэтому run_all.py его не запускает.

Инструменты: Snapshot (текст), Screenshot (картинка), Click (текст с аргументами), PowerShell (ошибка при
команде «fail»), Sleep (не отвечает — проверка таймаута), Crash (сервер выходит — проверка перезапуска),
Garbage (сервер шлёт посторонний мусор и запрос ping — клиент должен это пережить)."""
import json
import sys

TOOLS_PAGE_1 = [
    {"name": "Snapshot", "description": "Дерево элементов окна",
     "inputSchema": {"type": "object", "properties": {"use_dom": {"type": "boolean"}}}},
    {"name": "Screenshot", "description": "Снимок экрана", "inputSchema": {"type": "object", "properties": {}}},
]
TOOLS_PAGE_2 = [
    {"name": "Click", "description": "Клик по координатам или по номеру элемента",
     "inputSchema": {"type": "object", "properties": {
         "loc": {"anyOf": [{"type": "array", "items": {"type": "integer"}}, {"type": "string"}, {"type": "null"}]},
         "label": {"type": "integer"},
         "button": {"type": "string", "enum": ["left", "right", "middle"]}}}},
    {"name": "PowerShell", "description": "Команда PowerShell",
     "inputSchema": {"type": "object", "properties": {"command": {"type": "string"}},
                     "required": ["command"]}},
    {"name": "Sleep", "description": "Не отвечает", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "Crash", "description": "Сервер выходит", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "Garbage", "description": "Мусор в потоке", "inputSchema": {"type": "object", "properties": {}}},
]


def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def text(t):
    return {"content": [{"type": "text", "text": t}], "isError": False}


def main():
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        msg = json.loads(raw)
        method, mid = msg.get("method"), msg.get("id")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                "serverInfo": {"name": "fake", "version": "0"}}})
        elif method == "notifications/initialized" or mid is None:
            continue
        elif method == "tools/list":
            cursor = (msg.get("params") or {}).get("cursor")
            if cursor is None:
                send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS_PAGE_1, "nextCursor": "p2"}})
            else:
                send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS_PAGE_2}})
        elif method == "tools/call":
            p = msg.get("params") or {}
            name, args = p.get("name"), p.get("arguments") or {}
            if name == "Snapshot":
                send({"jsonrpc": "2.0", "id": mid, "result": text("Окно «Блокнот»: элементы 1..3 " + "x" * 900)})
            elif name == "Screenshot":
                send({"jsonrpc": "2.0", "id": mid, "result": {"content": [
                    {"type": "image", "data": "AAAA", "mimeType": "image/png"}], "isError": False}})
            elif name == "Click":
                send({"jsonrpc": "2.0", "id": mid, "result": text(f"клик {json.dumps(args, ensure_ascii=False)}")})
            elif name == "PowerShell":
                if "fail" in str(args.get("command", "")):
                    send({"jsonrpc": "2.0", "id": mid, "result": {"content": [
                        {"type": "text", "text": "ошибка: доступ запрещён"}], "isError": True}})
                else:
                    send({"jsonrpc": "2.0", "id": mid, "result": text("ok")})
            elif name == "Sleep":
                continue                          # молчим: клиент должен сдаться по таймауту
            elif name == "Crash":
                sys.exit(3)
            elif name == "Garbage":
                sys.stdout.write("это не JSON\n")
                send({"jsonrpc": "2.0", "id": 900, "method": "ping"})   # сервер просит ping
                send({"jsonrpc": "2.0", "id": mid, "result": text("после мусора")})
            else:
                send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"нет инструмента {name}"}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "нет метода"}})


if __name__ == "__main__":
    main()
