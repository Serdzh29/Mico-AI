"""Выделенный текст в любой программе: Ctrl+C, чтение буфера и возврат прежнего буфера.

grab() получает три функции снаружи (отправить Ctrl+C, прочитать буфер, записать в буфер), поэтому
логика проверяется на Linux с подставками. В mico.py эти функции работают в главном потоке Qt."""
import time


def grab(send_copy, read_clip, write_clip, settle=0.18, sleep=time.sleep):
    """Возвращает выделенный текст или ''. Прежнее содержимое буфера возвращается на место."""
    before = read_clip()
    write_clip("")                 # пустой буфер: если Ctrl+C сработал, в нём появится выделение
    try:
        send_copy()
        sleep(settle)
        text = read_clip() or ""
    finally:
        write_clip(before if before is not None else "")
    return text.strip()
