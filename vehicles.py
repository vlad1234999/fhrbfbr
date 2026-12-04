"""Машины: модели из коробок, характеристики, аркадная физика для игрока."""
import math

from geom import solid_box

KINDS = {
    "sedan":  dict(label="Седан",     maxv=32.0, accel=12.0, brake=24.0, turn=95.0,  grip=26.0, hp=100.0, price=1500,  w=2.0, l=4.5, cab=2.3, h=0.6),
    "sports": dict(label="Спорткар",  maxv=48.0, accel=20.0, brake=30.0, turn=105.0, grip=34.0, hp=100.0, price=12000, w=2.0, l=4.3, cab=1.8, h=0.5),
    "super":  dict(label="Гиперкар",  maxv=68.0, accel=34.0, brake=36.0, turn=112.0, grip=46.0, hp=140.0, price=60000, w=2.0, l=4.4, cab=1.6, h=0.45),
    "truck":  dict(label="Грузовик",  maxv=24.0, accel=8.0,  brake=18.0, turn=70.0,  grip=20.0, hp=180.0, price=4000,  w=2.4, l=6.6, cab=1.9, h=0.9),
    "police": dict(label="Полиция",   maxv=44.0, accel=18.0, brake=30.0, turn=108.0, grip=34.0, hp=140.0, price=0,     w=2.0, l=4.6, cab=2.3, h=0.6),
}

NPC_COLORS = [
    (0.75, 0.12, 0.14, 1), (0.12, 0.28, 0.62, 1), (0.82, 0.82, 0.80, 1), (0.10, 0.10, 0.12, 1),
    (0.85, 0.65, 0.12, 1), (0.20, 0.50, 0.30, 1), (0.55, 0.55, 0.58, 1), (0.50, 0.20, 0.45, 1),
]
GLASS = (0.10, 0.14, 0.18, 1)
TIRE = (0.04, 0.04, 0.05, 1)


def build_car_node(parent, kind, color):
    s = KINDS[kind]
    w, l, h = s["w"], s["l"], s["h"]
    root = parent.attachNewNode("car_" + kind)
    body = root.attachNewNode("body")
    solid_box(body, (w, l, h), (0, 0, 0.32), color)
    cab_l = s["cab"]
    if kind == "truck":
        solid_box(body, (w * 0.95, 1.9, 1.3), (0, l * 0.28, 0.9), color)
        solid_box(body, (w * 0.98, l - 2.4, 1.0), (0, -1.1, 0.95), (0.55, 0.55, 0.58, 1))
    else:
        solid_box(body, (w * 0.86, cab_l, 0.5), (0, -0.2, 0.32 + h), GLASS)
        solid_box(body, (w * 0.80, cab_l * 0.85, 0.08), (0, -0.2, 0.32 + h + 0.5), color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            solid_box(body, (0.28, 0.72, 0.72), (sx * (w / 2 - 0.05), sy * l * 0.3, 0.0), TIRE)
    if kind == "police":
        solid_box(body, (w * 0.98, 0.12, h), (0, l / 2 - 0.6, 0.32), (0.05, 0.05, 0.08, 1))
    body.flattenStrong()

    lights = root.attachNewNode("lights")
    lights.setLightOff()
    for sx in (-1, 1):
        solid_box(lights, (0.45, 0.12, 0.22), (sx * w * 0.32, l / 2, 0.62), (1.0, 0.95, 0.75, 1))
        solid_box(lights, (0.45, 0.12, 0.2), (sx * w * 0.32, -l / 2, 0.62), (0.9, 0.05, 0.05, 1))
    lights.flattenStrong()

    bar_r = bar_b = None
    if kind == "police":
        bar_r = solid_box(root, (0.7, 0.35, 0.18), (-0.45, -0.2, 0.32 + h + 0.55), (1.0, 0.1, 0.1, 1))
        bar_b = solid_box(root, (0.7, 0.35, 0.18), (0.45, -0.2, 0.32 + h + 0.55), (0.15, 0.3, 1.0, 1))
        bar_r.setLightOff()
        bar_b.setLightOff()
    return root, lights, bar_r, bar_b


class Vehicle:
    def __init__(self, game, kind, x, y, h, color=None, driver="none"):
        self.game = game
        self.kind = kind
        self.spec = KINDS[kind]
        self.x, self.y, self.h = float(x), float(y), float(h)
        self.speed = 0.0
        self.health = self.spec["hp"]
        self.driver = driver            # none / player / npc / police
        self.ai = None
        self.wreck_t = 0.0
        self.siren_t = 0.0
        if color is None:
            color = (0.95, 0.95, 0.97, 1) if kind == "police" else NPC_COLORS[int(abs(x * 7 + y * 13)) % len(NPC_COLORS)]
        self.color = color
        self.node, self.lights, self.bar_r, self.bar_b = build_car_node(game.render, kind, color)
        self.set_pose()

    # ---- состояние ----
    @property
    def wrecked(self):
        return self.health <= 0.0

    @property
    def radius(self):
        return self.spec["l"] / 2.0

    def forward(self):
        r = math.radians(self.h)
        return -math.sin(r), math.cos(r)

    def right(self):
        r = math.radians(self.h)
        return math.cos(r), math.sin(r)

    def set_pose(self):
        self.node.setPosHpr(self.x, self.y, 0.0, self.h, 0.0, 0.0)

    def set_night(self, on):
        if on:
            self.lights.show()
        else:
            self.lights.hide()

    def damage(self, amount):
        if self.wrecked:
            return
        self.health = max(0.0, self.health - amount)
        if self.wrecked:
            self.node.setColorScale(0.18, 0.18, 0.18, 1)
            self.speed = 0.0
            self.wreck_t = 25.0

    def destroy(self):
        self.node.removeNode()

    def tick_siren(self, dt):
        if self.bar_r is None:
            return
        self.siren_t += dt
        on = int(self.siren_t * 6) % 2 == 0
        if on:
            self.bar_r.show()
            self.bar_b.hide()
        else:
            self.bar_r.hide()
            self.bar_b.show()

    # ---- столкновения (3 круга вдоль кузова) ----
    def hits_city(self, city, x=None, y=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        fx, fy = self.forward()
        off = self.spec["l"] * 0.3
        r = self.spec["w"] / 2.0 - 0.1
        for k in (-off, 0.0, off):
            if city.collides(x + fx * k, y + fy * k, r):
                return True
        return False

    # ---- управление игрока ----
    def drive(self, dt, throttle, steer, handbrake, city):
        """Аркадная езда. Возвращает силу удара о здание (0, если не бились)."""
        s = self.spec
        if self.wrecked:
            self.speed *= max(0.0, 1.0 - 3.0 * dt)
            return 0.0
        sp = self.speed
        if throttle > 0:
            acc = s["accel"] * throttle * max(0.0, 1.0 - max(0.0, sp) / s["maxv"])
            if sp < 0:
                acc += s["brake"] * throttle
        elif throttle < 0:
            if sp > 0.8:
                acc = -s["brake"] * (-throttle)
            else:
                acc = s["accel"] * 0.6 * throttle * max(0.0, 1.0 - (-sp) / (s["maxv"] * 0.3))
        else:
            acc = 0.0
        drag = sp * 0.12 + (1.4 if sp > 0 else -1.4 if sp < 0 else 0.0)
        acc -= drag
        if handbrake:
            acc -= (s["brake"] * 1.3) * (1 if sp > 0 else -1 if sp < 0 else 0)
        sp += acc * dt
        sp = max(-s["maxv"] * 0.3, min(s["maxv"], sp))
        if abs(sp) < 0.05 and throttle == 0:
            sp = 0.0
        self.speed = sp

        steer_gain = min(1.0, abs(sp) / 5.0) / (1.0 + abs(sp) / s["grip"])
        rate = steer * s["turn"] * steer_gain * (1.35 if handbrake else 1.0)
        self.h -= rate * dt * (1 if sp >= 0 else -1)

        fx, fy = self.forward()
        nx, ny = self.x + fx * sp * dt, self.y + fy * sp * dt
        impact = 0.0
        lim = city.limit
        if self.hits_city(city, nx, ny) or abs(nx) > lim or abs(ny) > lim:
            impact = abs(sp)
            self.speed = -sp * 0.3
            if impact > 6.0:
                self.damage(impact * 1.2)
        else:
            self.x, self.y = nx, ny
        self.set_pose()
        return impact
