"""Оружие и арсенал игрока."""
import math

WEAPONS = {
    "fist":    dict(label="Кулаки",    dmg=0,  delay=0.5,  pellets=0, spread=0.0,   range=0.0,  pack=0,   price=0),
    "pistol":  dict(label="Пистолет",  dmg=34, delay=0.32, pellets=1, spread=0.004, range=90.0, pack=40,  price=300),
    "smg":     dict(label="ПП",        dmg=18, delay=0.09, pellets=1, spread=0.02,  range=70.0, pack=120, price=1100),
    "shotgun": dict(label="Дробовик",  dmg=14, delay=0.85, pellets=8, spread=0.07,  range=35.0, pack=24,  price=1400),
}
ORDER = ["fist", "pistol", "smg", "shotgun"]


class Arsenal:
    def __init__(self):
        self.ammo = {}
        self.current = "fist"
        self.infinite = False
        self.cool = 0.0

    def load(self, d):
        self.ammo = {k: int(v) for k, v in (d or {}).items() if k in WEAPONS}
        self.current = "fist"

    def dump(self):
        return dict(self.ammo)

    def has(self, name):
        return name == "fist" or name in self.ammo

    def give(self, name, ammo):
        self.ammo[name] = self.ammo.get(name, 0) + int(ammo)

    def clear(self):
        self.ammo = {}
        self.current = "fist"

    def switch(self, step):
        owned = [n for n in ORDER if self.has(n)]
        i = owned.index(self.current) if self.current in owned else 0
        self.current = owned[(i + step) % len(owned)]

    def select_slot(self, idx):
        if 0 <= idx < len(ORDER) and self.has(ORDER[idx]):
            self.current = ORDER[idx]

    @property
    def spec(self):
        return WEAPONS[self.current]

    def ammo_left(self):
        return 9999 if self.infinite else self.ammo.get(self.current, 0)

    def can_fire(self):
        return self.current != "fist" and self.cool <= 0 and (self.infinite or self.ammo.get(self.current, 0) > 0)

    def consume(self):
        self.cool = self.spec["delay"]
        if not self.infinite:
            self.ammo[self.current] = max(0, self.ammo.get(self.current, 0) - 1)

    def tick(self, dt):
        if self.cool > 0:
            self.cool -= dt


def ray_sphere(ox, oy, oz, dx, dy, dz, cx, cy, cz, r):
    """Расстояние до пересечения луча со сферой или None."""
    ex, ey, ez = ox - cx, oy - cy, oz - cz
    b = ex * dx + ey * dy + ez * dz
    c = ex * ex + ey * ey + ez * ez - r * r
    disc = b * b - c
    if disc < 0:
        return None
    t = -b - math.sqrt(disc)
    return t if t > 0 else None
