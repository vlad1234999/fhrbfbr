"""Пешеходы ходят по тротуарам вокруг кварталов. Машины и пули их убивают."""
import math
import random

from geom import solid_box

PITCH = 60.0
HALF = 21.5          # петля по тротуару вокруг квартала
SHIRTS = [(0.8, 0.2, 0.2, 1), (0.2, 0.4, 0.8, 1), (0.9, 0.8, 0.2, 1), (0.3, 0.7, 0.4, 1),
          (0.85, 0.85, 0.85, 1), (0.6, 0.3, 0.7, 1), (0.15, 0.15, 0.18, 1)]
SKINS = [(0.87, 0.70, 0.58, 1), (0.70, 0.52, 0.40, 1), (0.45, 0.32, 0.24, 1), (0.93, 0.78, 0.66, 1)]


def loop_pos(s, half=HALF):
    side = 2.0 * half
    s %= 4.0 * side
    k = int(s // side)
    t = s - k * side
    if k == 0:
        return (-half + t, -half), (1, 0)
    if k == 1:
        return (half, -half + t), (0, 1)
    if k == 2:
        return (half - t, half), (-1, 0)
    return (-half, half - t), (0, -1)


class Ped:
    def __init__(self, game, bx, by, rng):
        self.bx, self.by = bx, by
        self.s = rng.uniform(0, 4 * 2 * HALF)
        self.dir = rng.choice((-1, 1))
        self.speed = rng.uniform(1.1, 1.8)
        self.alive = True
        self.dead_t = 0.0
        self.x = self.y = self.h = 0.0
        shirt, skin = rng.choice(SHIRTS), rng.choice(SKINS)
        self.node = game.render.attachNewNode("ped")
        solid_box(self.node, (0.2, 0.2, 0.8), (-0.12, 0, 0), (0.15, 0.17, 0.25, 1))
        solid_box(self.node, (0.2, 0.2, 0.8), (0.12, 0, 0), (0.15, 0.17, 0.25, 1))
        solid_box(self.node, (0.5, 0.28, 0.62), (0, 0, 0.8), shirt)
        solid_box(self.node, (0.22, 0.22, 0.25), (0, 0, 1.42), skin)
        self.node.flattenStrong()
        self.update_pos()

    def update_pos(self):
        (lx, ly), (dx, dy) = loop_pos(self.s)
        self.x, self.y = self.bx + lx, self.by + ly
        self.h = math.degrees(math.atan2(-dx * self.dir, dy * self.dir))
        self.node.setPosHpr(self.x, self.y, 0.18, self.h, 0, 0)

    def kill(self):
        if self.alive:
            self.alive = False
            self.dead_t = 8.0
            self.node.setP(85)
            self.node.setZ(0.3)


class PedManager:
    def __init__(self, game, city):
        self.game = game
        self.blocks = [(i * PITCH, j * PITCH) for i in range(-city.R, city.R + 1) for j in range(-city.R, city.R + 1)]
        self.rng = random.Random(9)
        self.peds = []
        self.target = 28

    def set_count(self, n):
        self.target = n
        while len(self.peds) < n:
            bx, by = self.rng.choice(self.blocks)
            self.peds.append(Ped(self.game, bx, by, self.rng))
        while len(self.peds) > n:
            self.peds.pop().node.removeNode()

    def clear(self):
        for p in self.peds:
            p.node.removeNode()
        self.peds = []

    def update(self, dt, px, py):
        for p in self.peds:
            if p.alive:
                p.s += p.dir * p.speed * dt
                p.update_pos()
            else:
                p.dead_t -= dt
                if p.dead_t <= 0:
                    p.alive = True
                    p.node.setP(0)
                    p.bx, p.by = self.rng.choice(self.blocks)
                    p.s = self.rng.uniform(0, 4 * 2 * HALF)
                    p.update_pos()
            if (p.x - px) ** 2 + (p.y - py) ** 2 > 200.0 ** 2:
                p.node.hide()
            else:
                p.node.show()

    def hit_by_vehicle(self, v):
        """Сбил ли пешеходов едущий автомобиль. Возвращает число убитых."""
        if abs(v.speed) < 4.0:
            return 0
        n = 0
        for p in self.peds:
            if p.alive and (p.x - v.x) ** 2 + (p.y - v.y) ** 2 < (v.radius * 0.7) ** 2 + 1.0:
                p.kill()
                n += 1
        return n

    def nearest_alive(self, x, y, r):
        best, bd = None, r * r
        for p in self.peds:
            if p.alive:
                d = (p.x - x) ** 2 + (p.y - y) ** 2
                if d < bd:
                    best, bd = p, d
        return best
