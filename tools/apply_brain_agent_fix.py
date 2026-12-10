"""Правка core/brain.py для ветки fix/agent-playwright-winmcp (агент Mico Flow).

Запуск один раз из корня проекта:  python tools/apply_brain_agent_fix.py
Что меняет:
  1. Список действий для модели больше не обрезается (раньше system[:6000] отрезал инструменты Windows-MCP и Playwright).
  2. Явные действия в окнах и на сайтах («нажми…», «введи…», «на сайте…») сразу идут агенту, а не обычным командам.
  3. В вопросе «да/нет» виден текст, который агент собирается ввести (в журнале он по-прежнему скрыт).
Каждое место должно найтись ровно один раз, иначе файл не меняется. Повторный запуск ничего не ломает.
После успешного запуска этот скрипт можно удалить."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "core", "brain.py")
MARK = "_AGENT_FIRST"

EDITS = [
    # 1. список действий — отдельно, чтобы его не задела обрезка system[:limit]
    (r'''        system = SYSTEM + ((MOOD_RULE + self._variety_hint()) if mood_tag and not tools else "") + \
            ("\n" + osagent.prompt(only) if tools else "") + \
''',
     r'''        # Список действий добавляем ПОСЛЕ обрезки подсказки (см. messages ниже): раньше system[:limit] отрезал его конец,
        # а инструменты Windows-MCP и Playwright регистрируются последними — модель их не видела.
        tools_block = ("\n" + osagent.prompt(only)) if tools else ""
        system = SYSTEM + ((MOOD_RULE + self._variety_hint()) if mood_tag and not tools else "") + \
'''),
    (r'''        messages = [{"role": "system", "content": system[:limit]}] + history + [''',
     r'''        messages = [{"role": "system", "content": system[:limit] + tools_block}] + history + ['''),
    # 3. в вопросе «да/нет» вводимый текст виден
    (r'''            return commands._ask(f"Сделаю так: {osagent.describe(name, args)}.",''',
     r'''            # в вопросе «да/нет» вводимый текст виден (в журнале он скрыт): иначе человек подтверждает вслепую
            what = (winmcp.describe(osagent.CATALOG[name]["tool"], args, full=True) if osagent.is_mcp(name)
                    else osagent.describe(name, args))
            return commands._ask(f"Сделаю так: {what}.",'''),
    # 2. проверка «это действие в окне или на сайте»
    (r'''    def _confirmed(self, name, args, then=None):
''',
     r'''    # Явные действия в окнах и на сайтах сразу отдаём агенту: иначе их перехватывают multi_step и commands.handle
    _AGENT_FIRST = re.compile(r"нажм|кликн|щелкн|введи|впиши|заполни|прокрути|перетащи|в окне|на сайте|на странице")

    def _agent_first(self, q):
        """Просьба явно про действие в окне или на сайте, и хотя бы один сервер агента включён."""
        ql = (q or "").lower().replace("ё", "е")
        if not self._AGENT_FIRST.search(ql):
            return False
        return any(winmcp.enabled(self.cfg, s) for s in winmcp.SERVERS)

    def _confirmed(self, name, args, then=None):
'''),
    (r'''        if multi_step.is_multi_step(q):
            success, message = multi_step.execute(''',
     r'''        if self.cfg.get("os_agent_on", True) and self._agent_first(q):
            # «нажми ОК в окне», «заполни форму на сайте» — сразу агенту с Windows-MCP и Playwright
            return self._agent_shell(q, followup=False, on_delta=on_delta, agent_task=True)
        if multi_step.is_multi_step(q):
            success, message = multi_step.execute('''),
]


def main():
    with open(PATH, "rb") as f:
        data = f.read().decode("utf-8")
    crlf = "\r\n" in data
    text = data.replace("\r\n", "\n")
    if MARK in text:
        print("Правка уже применена, ничего не меняю.")
        return 0
    for i, (old, new) in enumerate(EDITS, 1):
        n = text.count(old)
        if n != 1:
            print(f"Место {i} найдено {n} раз (нужно ровно 1). Файл не изменён.")
            return 1
        text = text.replace(old, new)
    compile(text, PATH, "exec")                      # проверка синтаксиса до записи
    if crlf:
        text = text.replace("\n", "\r\n")
    with open(PATH, "wb") as f:
        f.write(text.encode("utf-8"))
    print("Готово: core/brain.py исправлен. Теперь запусти тесты: python tests/run_all.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
