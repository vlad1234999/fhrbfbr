"""Сохранения (3 слота, JSON) и настройки. Запись безопасная: temp-файл + резервная копия .bak."""
import datetime
import json
import os
import shutil
import sys

SLOTS = 3
APP = "SunsetCoast"


def data_dir():
    if sys.platform == "android" or "ANDROID_ARGUMENT" in os.environ:
        base = os.environ.get("ANDROID_PRIVATE") or "/sdcard/Download"
    elif sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, APP)
    os.makedirs(path, exist_ok=True)
    return path


def new_save():
    return {
        "version": 1,
        "saved_at": "",
        "play_time": 0.0,
        "money": 500,
        "health": 100.0,
        "wanted": 0,
        "position": [30.0, 30.0, 0.0],   # центр перекрёстка
        "yaw": 0.0,
        "time_of_day": 9.5,
        "mission_index": 0,
        "completed_missions": [],
        "armor": 0.0,
        "weapons": {},            # имя оружия -> патроны
        "phone": "button",        # button / smart
        "sms": [],                # [[отправитель, текст], ...]
        "game_complete": False,
        "stats": {},
    }


def _slot_path(slot):
    return os.path.join(data_dir(), "save_slot%d.json" % slot)


def _read(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        merged = new_save()
        merged.update(data)       # новые поля получат значения по умолчанию
        return merged
    except (OSError, ValueError):
        return None


def load(slot):
    p = _slot_path(slot)
    return _read(p) or _read(p + ".bak")


def save(slot, data):
    try:
        data["saved_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        p = _slot_path(slot)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if os.path.exists(p):
            shutil.copy2(p, p + ".bak")
        os.replace(tmp, p)
        return True
    except OSError as e:
        print("Ошибка сохранения:", e)
        return False


def delete(slot):
    p = _slot_path(slot)
    for f in (p, p + ".bak", p + ".tmp"):
        if os.path.exists(f):
            os.remove(f)


def latest_slot():
    best, best_t = -1, None
    for i in range(SLOTS):
        d = load(i)
        if d is None:
            continue
        try:
            t = datetime.datetime.fromisoformat(d.get("saved_at") or "")
        except ValueError:
            t = datetime.datetime.min
        if best < 0 or t > best_t:
            best, best_t = i, t
    return best


def describe(d):
    when = ""
    try:
        when = datetime.datetime.fromisoformat(d.get("saved_at") or "").strftime("%d.%m %H:%M")
    except ValueError:
        pass
    secs = int(d.get("play_time", 0))
    return "%s  |  $%d  |  %dч %dм" % (when, d.get("money", 0), secs // 3600, (secs // 60) % 60)


# ---- настройки ----

DEFAULT_SETTINGS = {
    "music_vol": 0.7,
    "sfx_vol": 0.8,
    "fullscreen": False,
    "gfx": "medium",          # low / medium / high / ultra
    "controls": "pc",         # pc / touch
    "camera_view": "third",   # third / first
    "fov": 70,
    "sens": 0.15,
    "show_objective": True,
}


def load_settings():
    s = dict(DEFAULT_SETTINGS)
    try:
        with open(os.path.join(data_dir(), "settings.json"), "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except (OSError, ValueError):
        pass
    return s


def save_settings(s):
    try:
        with open(os.path.join(data_dir(), "settings.json"), "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
    except OSError:
        pass
