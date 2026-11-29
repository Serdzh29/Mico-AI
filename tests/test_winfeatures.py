"""Характеристики ПК, обновления Windows, настройки Windows и маршрутизация через osagent. Без Windows и Qt.
Запись в реестр и PowerShell подменяются заглушками; проверяется логика и то, что опасное требует «да».
Запуск: python tests/test_winfeatures.py"""
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from win import osagent as O
from win import pcinfo, winfeatures, winsettings, wupdate


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg)


# ---------- обновления: пауза и даты ----------

class FakeReg:
    """Словарь вместо реестра. deny=True — как без прав администратора."""

    def __init__(self, deny=False):
        self.vals, self.deny = {}, deny

    def set(self, name, value):
        if self.deny:
            raise PermissionError("нет прав")
        self.vals[name] = value

    def get(self, name):
        return self.vals.get(name)

    def delete(self, name):
        if self.deny:
            raise PermissionError("нет прав")
        self.vals.pop(name, None)


def test_pause_values_format_and_range():
    now = datetime.datetime(2026, 11, 29, 12, 0, tzinfo=datetime.timezone.utc)
    v = wupdate.pause_values(7, now)
    check(v[wupdate.PAUSE_EXPIRY] == "2026-12-06T12:00:00Z", v)
    check(v["PauseUpdatesStartTime"] == "2026-11-29T12:00:00Z", v)
    for bad in (0, 36, -1):
        try:
            wupdate.pause_values(bad, now)
            check(False, f"пауза на {bad} дней не должна проходить")
        except wupdate.UpdateError:
            pass


def test_pause_writes_and_reads_back():
    reg = FakeReg()
    text = wupdate.pause(5, reg=reg)
    check(reg.get(wupdate.PAUSE_EXPIRY) is not None, "срок паузы записан")
    check("приостановлены до" in text, text)


def test_pause_without_rights_gives_clear_error():
    try:
        wupdate.pause(5, reg=FakeReg(deny=True))
        check(False, "без прав пауза не ставится")
    except wupdate.UpdateError as e:
        check("администратора" in str(e), str(e))


def test_resume_removes_all_pause_values():
    reg = FakeReg()
    wupdate.pause(5, reg=reg)
    text = wupdate.resume(reg=reg)
    check(reg.get(wupdate.PAUSE_EXPIRY) is None, "срок паузы удалён")
    check("снята" in text, text)
    check(wupdate.paused_until(reg=reg) == "", "после снятия паузы нет")


def test_pause_until_text_handles_bad_input():
    check(wupdate.pause_until_text("не дата") == "", "мусор — пусто")
    check(wupdate.pause_until_text("2026-12-06T12:00:00Z") != "", "нормальная дата разбирается")


def test_progress_percent_is_bounded():
    check(wupdate.progress_percent(0, 0) == 0, "нулевой объём — ноль")
    check(wupdate.progress_percent(50, 100) == 50, "половина")
    check(wupdate.progress_percent(100, 100) == 99, "до конца процент не выше 99")
    check(wupdate.progress_percent(500, 100) == 99, "больше объёма — тоже 99")


# ---------- обновления: разбор и текст ----------

SEARCH_JSON = json.dumps([
    {"Title": "2026-11 Cumulative Update for Windows 11", "Size": 734003200, "Downloaded": False,
     "Mandatory": True, "Reboot": True, "KB": ["5070000"]},
    {"Title": "Driver update: Realtek", "Size": 52428800, "Downloaded": True, "Mandatory": False,
     "Reboot": False, "KB": []},
])


def test_parse_search_and_describe():
    items = wupdate.parse_search(SEARCH_JSON)
    check(len(items) == 2 and items[0]["kb"] == "KB5070000", items)
    check(items[0]["mandatory"] and items[0]["reboot"], items[0])
    text = wupdate.describe_updates(items)
    check("Нашёл обновлений: 2" in text and "KB5070000" in text, text)
    check("Скачать их сейчас" in text, "спрашиваем, скачивать ли")
    check("перезагрузка" in text, "предупреждаем о перезагрузке")


def test_parse_search_empty_and_single_object():
    check(wupdate.parse_search("") == [], "пустой ответ — нет обновлений")
    single = wupdate.parse_search(json.dumps({"Title": "Only one", "Size": 0, "KB": None}))
    check(len(single) == 1 and single[0]["kb"] == "", single)
    check("актуальна" in wupdate.describe_updates([]), "без обновлений — честный ответ")


def test_parse_search_rejects_garbage():
    try:
        wupdate.parse_search("<html>ошибка</html>")
        check(False, "мусор не должен разбираться")
    except wupdate.UpdateError:
        pass


def test_download_refuses_outside_windows():
    if sys.platform == "win32":
        return
    try:
        wupdate.check()
        check(False, "на Linux проверка обновлений не запускается")
    except wupdate.UpdateError as e:
        check("только в Windows" in str(e), str(e))


# ---------- характеристики ПК ----------

SPECS_JSON = json.dumps({
    "cpu": [{"Name": "AMD Ryzen 7 5700G", "NumberOfCores": 8, "NumberOfLogicalProcessors": 16,
             "MaxClockSpeed": 3800}],
    "os": [{"Caption": "Microsoft Windows 11 Pro", "BuildNumber": "26100", "OSArchitecture": "64-разрядная",
            "TotalVisibleMemorySize": 33554432}],
    "gpu": [{"Name": "NVIDIA GeForce RTX 3050", "DriverVersion": "32.0.15"}],
    "ram": [{"Capacity": 17179869184, "Speed": 3200}],
    "disk": [{"DeviceID": "C:", "Size": 512110190592, "FreeSpace": 214748364800}],
    "board": [{"Manufacturer": "ASUS", "Product": "B550M"}],
})


def test_specs_formats_known_fields():
    text = pcinfo.format_specs(pcinfo.parse(SPECS_JSON), {"cpu_load": 12.4, "ram_used_pct": 41.0})
    check("Ryzen 7 5700G" in text and "8 ядер / 16 потоков" in text, text)
    check("RTX 3050" in text and "драйвер 32.0.15" in text, text)
    check("Оперативная память: 32.0 ГБ" in text, text)
    check("Диск C:" in text and "свободно 200.0 ГБ" in text, text)
    check("Сейчас загрузка процессора: 12%" in text, text)


def test_specs_empty_and_broken():
    check("Не смог собрать" in pcinfo.format_specs({}), "пустые данные — честное сообщение")
    try:
        pcinfo.parse("")
        check(False, "пустой ответ — ошибка")
    except RuntimeError:
        pass


# ---------- настройки Windows: закрытый список ----------

class FakeBackend:
    def __init__(self, reg_ok=True, power_code=0):
        self.reg, self.calls, self.reg_ok, self.power_code = {}, [], reg_ok, power_code

    def reg_set(self, key, name, value):
        self.calls.append(("reg", key, name, value))
        self.reg[(key, name)] = value if self.reg_ok else 99

    def reg_get(self, key, name):
        return self.reg.get((key, name))

    def powercfg(self, args):
        self.calls.append(("powercfg", tuple(args)))
        return self.power_code, ("ошибка питания" if self.power_code else "")


def test_delivery_on_writes_lan_mode_and_verifies():
    b = FakeBackend()
    text = winsettings.apply("delivery", "on", backend=b)
    check(b.reg[(winsettings.DO_KEY, "DODownloadMode")] == 1, b.reg)
    check("включено" in text, text)


def test_delivery_off_writes_zero_and_mismatch_is_error():
    b = FakeBackend()
    winsettings.apply("delivery", "off", backend=b)
    check(b.reg[(winsettings.DO_KEY, "DODownloadMode")] == 0, b.reg)
    try:
        winsettings.apply("delivery", "on", backend=FakeBackend(reg_ok=False))
        check(False, "несовпадение значения должно быть ошибкой")
    except winsettings.SettingError as e:
        check("не совпало" in str(e), str(e))


def test_hibernate_and_timeouts_use_powercfg():
    b = FakeBackend()
    winsettings.apply("hibernate", "off", backend=b)
    check(("powercfg", ("/hibernate", "off")) in b.calls, b.calls)
    winsettings.apply("monitor", "10", backend=b)
    check(("powercfg", ("/change", "monitor-timeout-ac", "10")) in b.calls, b.calls)
    text = winsettings.apply("sleep", "0", backend=b)
    check("никогда" in text, text)


def test_powercfg_failure_is_reported():
    try:
        winsettings.apply("monitor", "10", backend=FakeBackend(power_code=1))
        check(False, "ошибка powercfg должна быть видна")
    except winsettings.SettingError as e:
        check("powercfg" in str(e), str(e))


def test_only_listed_settings_and_sane_values():
    for bad in ("registry_everything", "run_anything"):
        try:
            winsettings.apply(bad, "on", backend=FakeBackend())
            check(False, f"«{bad}» не из списка")
        except winsettings.SettingError:
            pass
    for value in ("2000", "-5", "много"):
        try:
            winsettings.apply("monitor", value, backend=FakeBackend())
            check(False, f"значение {value!r} должно отклоняться")
        except winsettings.SettingError:
            pass
    try:
        winsettings.apply("hibernate", "может быть", backend=FakeBackend())
        check(False, "вкл/выкл принимаем только явно")
    except winsettings.SettingError:
        pass


def test_match_finds_setting_by_words():
    check(winsettings.match("выключи гибернацию") == "hibernate", "гибернация")
    check(winsettings.match("экран выключать через 10 минут") == "monitor", "экран")
    check(winsettings.match("спящий режим через час") == "sleep", "сон")
    check(winsettings.match("включи блютуз") is None, "чужая настройка — не совпадает")


def test_settings_list_is_honest_about_scope():
    text = winsettings.describe_all()
    check("гибернац" in text.lower() or "Гибернация" in text, text)
    check("Ночной свет" not in text and "HDR" not in text, "то, чего нет в списке, не обещаем")


# ---------- маршрутизация: что выполняется сразу, что после «да» ----------

def test_risk_levels_for_new_actions():
    check(O.risk("pc_specs") == "open" and not O.needs_confirm("pc_specs", 0, {}), "характеристики — без «да»")
    check(O.risk("update_check") == "open" and not O.needs_confirm("update_check", 0, {}), "проверка — без «да»")
    check(O.needs_confirm("update_download", 0, {}), "скачивание — только после «да»")
    check(O.needs_confirm("update_pause", 0, {"days": 5}), "пауза — только после «да»")
    check(O.needs_confirm("update_resume", 0, {}), "снятие паузы — только после «да»")
    check(O.needs_confirm("windows_setting", 0, {"name": "hibernate", "value": "off"}), "настройка — после «да»")


def test_model_call_is_parsed_and_validated():
    name, args = O.parse('{"action": "update_pause", "args": {"days": 7}}')
    check(name == "update_pause" and args == {"days": 7}, (name, args))
    name, args = O.parse('{"action": "windows_setting", "args": {"name": "sleep", "value": 30}}')
    check(args == {"name": "sleep", "value": "30"}, args)


def test_grounding_requires_the_matching_request():
    check(O.grounded("pc_specs", {}, "какие у меня характеристики пк"), "характеристики по просьбе")
    check(not O.grounded("pc_specs", {}, "какая сегодня погода"), "без просьбы о железе — нет")
    check(O.grounded("update_check", {}, "проверь обновления windows"), "проверка по просьбе")
    check(not O.grounded("update_download", {}, "какая погода"), "скачивание без просьбы — нет")
    check(O.grounded("update_pause", {}, "приостанови обновления windows"), "пауза по просьбе")
    check(O.grounded("update_resume", {}, "возобнови обновления"), "снятие по просьбе")
    check(O.grounded("windows_setting", {"name": "hibernate", "value": "off"}, "выключи гибернацию"),
          "настройка названа по имени")
    check(not O.grounded("windows_setting", {"name": "hibernate", "value": "off"}, "включи блютуз"),
          "чужая настройка не выполняется")
    check(not O.grounded("windows_setting", {"name": "sleep", "value": "off"}, "выключи гибернацию"),
          "имя из просьбы должно совпасть с аргументом")


def test_natural_phrases_reach_the_action_catalog():
    check(O.wants_action("проверь обновления windows"), "проверка обновлений попадает в каталог")
    check(O.wants_action("какие у меня характеристики компьютера"), "характеристики попадают в каталог")
    check(O.wants_action("выключи гибернацию"), "гибернация попадает в каталог")
    check(not O.wants_action("расскажи анекдот"), "обычный разговор — не действие")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok  ", name)
    print("OK winfeatures")
