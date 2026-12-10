"""Микшер звука по приложениям и переключение аудиоустройств Windows (Core Audio / pycaw).
Позволяет фразой менять громкость или заглушать конкретную программу («сделай Discord потише»,
«выключи звук в браузере») и переключать вывод звука («переключи звук на наушники / колонки»)."""
import re

APP_ALIASES = {
    "браузер": ("chrome.exe", "msedge.exe", "browser.exe", "firefox.exe", "opera.exe", "brave.exe", "vivaldi.exe"),
    "яндекс": ("browser.exe",),
    "хром": ("chrome.exe",), "chrome": ("chrome.exe",),
    "эдж": ("msedge.exe",), "edge": ("msedge.exe",),
    "файрфокс": ("firefox.exe",), "firefox": ("firefox.exe",),
    "опера": ("opera.exe",), "opera": ("opera.exe",),
    "дискорд": ("discord.exe",), "discord": ("discord.exe",),
    "телеграм": ("telegram.exe",), "телеграмм": ("telegram.exe",), "telegram": ("telegram.exe",), "тг": ("telegram.exe",),
    "max": ("max.exe",), "макс": ("max.exe",),
    "спотифай": ("spotify.exe",), "spotify": ("spotify.exe",),
    "стим": ("steam.exe",), "steam": ("steam.exe",),
    "вайбер": ("viber.exe",), "viber": ("viber.exe",),
    "ватсап": ("whatsapp.exe",), "whatsapp": ("whatsapp.exe",),
    "плеер": ("vlc.exe", "mpc-hc64.exe", "potplayermini64.exe", "wmplayer.exe", "microsoft.media.player.exe"),
    "музык": ("spotify.exe", "yandexmusic.exe", "browser.exe", "chrome.exe", "msedge.exe"),
}

DEVICE_ALIASES = {
    "наушник": ("headphone", "headset", "earphone", "airpods", "buds", "наушник", "гарнитур",
                "7.1", "surround", "wireless", "bluetooth", "hyperx", "razer", "logitech", "steelseries", "jbl", "sony"),
    "гарнитур": ("headphone", "headset", "гарнитур", "наушник", "7.1", "surround"),
    "колонк": ("speaker", "динамик", "колонк", "realtek", "line out", "high definition audio"),
    "динамик": ("speaker", "динамик", "колонк", "realtek"),
    "монитор": ("hdmi", "display", "monitor", "nvidia", "amd", "монитор"),
    "телевизор": ("hdmi", "tv", "телевизор"),
}

_MUTE_APP = re.compile(
    r"^(?:(?P<act>выключи|отключи|убери|заглуши|включи|верни)\s+звук|(?P<act2>без\s+звука))\s+(?:в|у|для|на)\s+(?P<app>.+?)\W*$",
    re.IGNORECASE,
)
_MUTE_DIRECT = re.compile(r"^(?:заглуши|мут|выключи\s+звук)\s+(?P<app>.+?)\W*$", re.IGNORECASE)
_APP_VOL_REL = re.compile(
    r"^(?:(?:сделай|поставь)\s+)?(?P<app>.+?)\s+(?P<dir>потише|тише|погромче|громче)\W*$",
    re.IGNORECASE,
)
_APP_VOL_PCT = re.compile(
    r"^(?:(?:сделай|поставь)\s+)?(?:(?:громкость|звук)\s+(?:в|у|для)?\s*)?(?P<app>.+?)\s+(?:на\s+)?(?P<pct>\d{1,3})\s*%?\W*$",
    re.IGNORECASE,
)
_DEV_SWITCH = re.compile(
    r"^(?:переключи|переведи|поставь)\s+(?:вывод\s+)?звук(?:а)?\s+на\s+(?P<dev>.+?)\W*$",
    re.IGNORECASE,
)
_DEV_CYCLE = re.compile(
    r"^(?:переключи|смени)\s+(?:вывод\s+|устройство\s+)?звук(?:а)?\W*$",
    re.IGNORECASE,
)
_DEV_LIST = re.compile(
    r"^(?:какие\s+устройства\s+звука(?:\s+есть)?|покажи\s+(?:устройства\s+звука|аудиоустройства)|список\s+(?:устройств\s+звука|аудиоустройств))\W*$",
    re.IGNORECASE,
)

_GLOBAL_SOUND_WORDS = {"звук", "громкость", "музыку", "музыка", "яркость", "экран", "пк", "компьютер", "компьютере",
                       "компьютера", "систему", "системе", "системы", "windows", "виндовс", "микрофон", "тут", "здесь"}


def parse_command(ql):
    """Разбирает команду микшера → dict или None."""
    s = " ".join(str(ql or "").strip().split())
    if not s:
        return None
    if _DEV_LIST.match(s):
        return {"kind": "devices"}
    if _DEV_CYCLE.match(s):
        return {"kind": "switch_device", "device": "__next__"}
    m = _DEV_SWITCH.match(s)
    if m:
        return {"kind": "switch_device", "device": m.group("dev").strip()}
    m = _MUTE_APP.match(s)
    if m:
        act = (m.group("act") or m.group("act2") or "").lower()
        app = m.group("app").strip()
        if app.lower() in _GLOBAL_SOUND_WORDS:
            return None
        return {"kind": "mute", "app": app, "mute": act in ("выключи", "отключи", "убери", "заглуши", "без звука")}
    m = _MUTE_DIRECT.match(s)
    if m:
        app = m.group("app").strip()
        if app.lower() not in _GLOBAL_SOUND_WORDS and not app.lower().startswith(("в ", "на ", "у ")):
            return {"kind": "mute", "app": app, "mute": True}
    m = _APP_VOL_REL.match(s)
    if m:
        app = m.group("app").strip()
        if app.lower() in _GLOBAL_SOUND_WORDS or len(app.split()) > 3:
            return None
        delta = -0.20 if "тиш" in m.group("dir").lower() else 0.20
        return {"kind": "vol_delta", "app": app, "delta": delta}
    if "громкост" in s.lower() or re.search(r"\bзвук\s+(?:в|у|для)\b", s.lower()):
        m = _APP_VOL_PCT.match(s)
        if m:
            app = m.group("app").strip()
            if app and app.lower() not in _GLOBAL_SOUND_WORDS:
                pct = max(0, min(100, int(m.group("pct"))))
                return {"kind": "vol_set", "app": app, "level": pct / 100.0}
    return None


def match_session_name(query, proc_name, display_name=""):
    q = " ".join(str(query or "").lower().replace("ё", "е").split()).strip("«»\"'.,!?")
    p = (proc_name or "").lower()
    d = (display_name or "").lower()
    if not q or (not p and not d):
        return False
    for key, procs in APP_ALIASES.items():
        if q == key or q.startswith(key) or (len(key) >= 4 and key.startswith(q[:max(4, len(q) - 1)])):
            if p in procs:
                return True
    stem = q[:-1] if len(q) >= 5 and q[-1] in "аеиуяы" else q
    return stem in p or (d and stem in d)


def match_device_name(query, dev_name):
    q = " ".join(str(query or "").lower().replace("ё", "е").split()).strip("«»\"'.,!?")
    d = (dev_name or "").lower().replace("ё", "е")
    if not q or not d:
        return False
    for key, aliases in DEVICE_ALIASES.items():
        if key in q:
            if any(a in d for a in aliases):
                return True
    return q in d


def _with_com(fn):
    import comtypes
    comtypes.CoInitialize()
    try:
        return fn()
    finally:
        try:
            comtypes.CoUninitialize()
        except Exception:
            pass


def set_app_volume(app_query, level=None, delta=None, mute=None):
    """Меняет громкость или mute для всех активных аудио-сессий указанного приложения."""
    def _work():
        from pycaw.pycaw import AudioUtilities
        sessions = AudioUtilities.GetAllSessions()
        matched = []
        for s in sessions:
            pname = ""
            if s.Process:
                try:
                    pname = s.Process.name() or ""
                except Exception:
                    pname = ""
            dname = str(getattr(s, "DisplayName", "") or "")
            if not pname and not dname:
                continue
            if match_session_name(app_query, pname, dname):
                vol = s.SimpleAudioVolume
                label = (pname.replace(".exe", "") if pname else dname)
                if mute is not None:
                    vol.SetMute(1 if mute else 0, None)
                    matched.append((label, None))
                elif level is not None:
                    lv = max(0.0, min(1.0, float(level)))
                    vol.SetMasterVolume(lv, None)
                    vol.SetMute(0, None)
                    matched.append((label, int(round(lv * 100))))
                elif delta is not None:
                    cur = float(vol.GetMasterVolume())
                    lv = max(0.05, min(1.0, cur + float(delta)))
                    vol.SetMasterVolume(lv, None)
                    vol.SetMute(0, None)
                    matched.append((label, int(round(lv * 100))))
        return matched

    try:
        matched = _with_com(_work)
    except Exception as e:
        return False, f"Не получилось обратиться к микшеру Windows: {e}"
    if not matched:
        return False, f"Не нашёл активный звук у «{app_query}» — возможно, приложение сейчас ничего не воспроизводит 🔇"
    name = matched[0][0]
    if mute is not None:
        return True, (f"Выключил звук в {name} 🔇" if mute else f"Включил звук в {name} 🔊")
    pct = matched[0][1]
    return True, f"Громкость {name}: {pct}% 🔊"


def _friendly_name(imm_dev):
    """Быстро читает только PKEY_Device_FriendlyName (без перебора 46 свойств и без COMError warnings)."""
    import comtypes
    from ctypes import POINTER, byref
    from pycaw.constants import STGM
    from pycaw.api.mmdeviceapi.depend import PROPERTYKEY
    pkey = PROPERTYKEY()
    pkey.fmtid = comtypes.GUID("{a45c254e-df1c-4efd-8020-67d146a850e0}")
    pkey.pid = 14  # PKEY_Device_FriendlyName
    store = imm_dev.OpenPropertyStore(STGM.STGM_READ.value)
    val = store.GetValue(byref(pkey))
    return str(val.GetValue() or "")


def _default_playback_id():
    def _work():
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import EDataFlow, ERole
        enum = AudioUtilities.GetDeviceEnumerator()
        dev = enum.GetDefaultAudioEndpoint(EDataFlow.eRender.value, ERole.eConsole.value)
        return str(dev.GetId() or "")
    try:
        return _with_com(_work)
    except Exception:
        return ""


def list_playback_devices():
    """Быстрый список активных устройств воспроизведения [(id, friendly_name)] без COMError warnings (~5 мс)."""
    def _work():
        from pycaw.pycaw import AudioUtilities
        from pycaw.constants import DEVICE_STATE, EDataFlow
        enum = AudioUtilities.GetDeviceEnumerator()
        col = enum.EnumAudioEndpoints(EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
        cnt = col.GetCount()
        out = []
        for i in range(cnt):
            try:
                d = col.Item(i)
                did = str(d.GetId() or "")
                name = _friendly_name(d)
                if did and name:
                    out.append((did, name))
            except Exception:
                continue
        return out
    try:
        return _with_com(_work)
    except Exception:
        return []


def switch_playback_device(query):
    """Переключает устройство вывода звука по умолчанию через Windows PolicyConfig COM."""
    devs = list_playback_devices()
    if not devs:
        return False, "Не удалось получить список аудиоустройств Windows 🤔"
    q = str(query or "").strip()
    target = None
    if q == "__next__":
        cur_id = _default_playback_id()
        idx = next((i for i, (did, _) in enumerate(devs) if did == cur_id), -1)
        target = devs[(idx + 1) % len(devs)]
    elif q.isdigit():
        n = int(q)
        if 1 <= n <= len(devs):
            target = devs[n - 1]
    if target is None:
        target = next(((did, name) for did, name in devs if match_device_name(q, name)), None)
    if target is None:
        avail = "\n".join(f"{i}. {n}" for i, (_, n) in enumerate(devs[:8], 1))
        return False, f"Не нашёл устройство «{q}». Доступные:\n{avail}\nСкажи «переключи звук на 1» или укажи название."

    did, friendly = target
    def _switch():
        import comtypes
        from ctypes import HRESULT, c_uint, c_wchar_p
        from comtypes import COMMETHOD, GUID, IUnknown

        class IPolicyConfig(IUnknown):
            _iid_ = GUID("{f8679f50-850a-41cf-9c72-430f290290c8}")
            _methods_ = [
                COMMETHOD([], HRESULT, "GetMixFormat", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "GetDeviceFormat", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "ResetDeviceFormat", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "SetDeviceFormat", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "GetProcessingPeriod", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "SetProcessingPeriod", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "GetShareMode", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "SetShareMode", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "GetPropertyValue", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "SetPropertyValue", (["in"], c_wchar_p, "pszDeviceName")),
                COMMETHOD([], HRESULT, "SetDefaultEndpoint", (["in"], c_wchar_p, "wszDeviceId"), (["in"], c_uint, "eRole")),
                COMMETHOD([], HRESULT, "SetEndpointVisibility", (["in"], c_wchar_p, "pszDeviceName")),
            ]

        clsid = GUID("{870af99c-171d-4f9e-af0d-e63df40c2bc9}")
        policy = comtypes.CoCreateInstance(clsid, interface=IPolicyConfig)
        for role in (0, 1, 2):  # Console, Multimedia, Communications
            policy.SetDefaultEndpoint(did, role)
        return True

    try:
        _with_com(_switch)
        return True, f"Переключил звук на «{friendly}» 🎧"
    except Exception as e:
        return False, f"Не получилось переключить на «{friendly}»: {e}"
