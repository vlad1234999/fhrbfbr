"""Пресеты качества графики (применяются на лету, кроме сглаживания MSAA - оно после перезапуска)."""

ORDER = ["low", "medium", "high", "ultra"]

PRESETS = {
    "low":    dict(label="НИЗКОЕ",   shadow=0,    bloom=False, ao=False, fog=0.0065, traffic=10, peds=14, far=450.0),
    "medium": dict(label="СРЕДНЕЕ",  shadow=1024, bloom=True,  ao=False, fog=0.0048, traffic=18, peds=28, far=700.0),
    "high":   dict(label="ВЫСОКОЕ",  shadow=2048, bloom=True,  ao=False, fog=0.0042, traffic=26, peds=42, far=1000.0),
    "ultra":  dict(label="УЛЬТРА",   shadow=4096, bloom=True,  ao=True,  fog=0.0036, traffic=34, peds=56, far=1400.0),
}


def preset(name):
    return PRESETS.get(name, PRESETS["medium"])


def next_name(name, step=1):
    i = ORDER.index(name) if name in ORDER else 1
    return ORDER[(i + step) % len(ORDER)]
