"""Розыск: «жар» растёт от преступлений и спадает, когда полиции рядом нет."""

THRESH = [0.0, 1.0, 3.0, 6.0, 10.0, 15.0]   # порог жара для 1..5 звёзд


class Wanted:
    def __init__(self):
        self.heat = 0.0
        self.level = 0
        self.disabled = False       # чит «нет розыска»

    def _recalc(self):
        lvl = 0
        for k in range(1, 6):
            if self.heat >= THRESH[k]:
                lvl = k
        self.level = lvl

    def add(self, amount):
        if self.disabled:
            return
        self.heat = min(20.0, self.heat + amount)
        self._recalc()

    def set_level(self, n):
        n = max(0, min(5, int(n)))
        self.heat = THRESH[n] + 0.4 if n > 0 else 0.0   # чуть выше порога, чтобы не упасть сразу
        self._recalc()

    def clear(self):
        self.heat = 0.0
        self.level = 0

    def update(self, dt, police_near):
        if self.disabled:
            self.clear()
            return
        if self.heat > 0 and not police_near:
            self.heat = max(0.0, self.heat - dt * 0.15)
            self._recalc()
