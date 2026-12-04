"""Дорожная сеть, ИИ машин (трафик и полиция), светофоры, припаркованные машины."""
import math
import random

from vehicles import KINDS, NPC_COLORS, Vehicle

PITCH = 60.0
LANE = 3.5


def angle_diff(target, current):
    return (target - current + 180.0) % 360.0 - 180.0


def heading_of(dx, dy):
    return math.degrees(math.atan2(-dx, dy))


class Net:
    """Дороги идут по линиям x = 30 + 60k и y = 30 + 60k."""

    def __init__(self, radius):
        self.centers = [30.0 + PITCH * k for k in range(-radius - 1, radius + 1)]
        self.lo, self.hi = self.centers[0], self.centers[-1]

    def nearest(self, v):
        return min(self.centers, key=lambda c: abs(c - v))

    def has(self, cx, cy):
        return self.lo - 0.1 <= cx <= self.hi + 0.1 and self.lo - 0.1 <= cy <= self.hi + 0.1

    def next_int(self, p, d):
        x, y = p
        if d[1] != 0:
            xc = self.nearest(x)
            ahead = [c for c in self.centers if (c - y) * d[1] > 2.0]
            if not ahead:
                return None
            return xc, min(ahead, key=lambda c: abs(c - y))
        yc = self.nearest(y)
        ahead = [c for c in self.centers if (c - x) * d[0] > 2.0]
        if not ahead:
            return None
        return min(ahead, key=lambda c: abs(c - x)), yc

    def lane_pose(self, rng, margin=12.0):
        """Случайная точка на полосе: (x, y, heading)."""
        c = rng.choice(self.centers)
        s = rng.choice((-1, 1))
        along = rng.uniform(self.lo + margin, self.hi - margin)
        if rng.random() < 0.5:
            d = (0, s)
            x, y = c + s * LANE, along
        else:
            d = (s, 0)
            x, y = along, c - s * LANE
        return x, y, heading_of(d[0], d[1])


class LaneAI:
    def __init__(self, net, veh, cruise, chase=False):
        self.net, self.v = net, veh
        self.cruise = cruise
        self.chase = chase
        self.rng = random.Random()
        self.path, self.ints = [], []
        self.dir = self._snap_dir(veh.h)
        self.hold = 0.0
        self.stuck = 0.0
        self.cool = 0.0
        self.direct = False
        self.lost = False

    @staticmethod
    def _snap_dir(h):
        return ((0, 1), (-1, 0), (0, -1), (1, 0))[int(round(h / 90.0)) % 4]

    def reset_path(self):
        self.path, self.ints = [], []
        self.dir = self._snap_dir(self.v.h)

    # ---- планирование маршрута по перекрёсткам ----
    def plan(self, ctx):
        guard = 0
        while len(self.path) < 2 and guard < 4:
            guard += 1
            base = self.path[-1] if self.path else (self.v.x, self.v.y)
            d = self.dir
            nxt = self.net.next_int(base, d)
            if nxt is None:
                self.lost = True
                return
            cx, cy = nxt
            rt, lf = (d[1], -d[0]), (-d[1], d[0])
            opts = [h2 for h2 in (d, rt, lf) if self.net.has(cx + h2[0] * PITCH, cy + h2[1] * PITCH)]
            if not opts:
                self.lost = True
                return
            if self.chase and ctx.get("player"):
                px, py = ctx["player"]
                h2 = min(opts, key=lambda h: (cx + h[0] * PITCH - px) ** 2 + (cy + h[1] * PITCH - py) ** 2 + self.rng.random() * 400.0)
            else:
                weights = [0.6 if h == d else 0.2 for h in opts]
                h2 = self.rng.choices(opts, weights)[0] if hasattr(self.rng, "choices") else opts[0]
            r1, r2 = (d[1], -d[0]), (h2[1], -h2[0])
            if h2 == d:
                pts = [(cx + r1[0] * LANE + d[0] * 9.0, cy + r1[1] * LANE + d[1] * 9.0)]
            else:
                corner = (cx + r1[0] * LANE + r2[0] * LANE, cy + r1[1] * LANE + r2[1] * LANE)
                exitp = (cx + r2[0] * LANE + h2[0] * 9.0, cy + r2[1] * LANE + h2[1] * 9.0)
                pts = [corner, exitp]
            self.path.extend(pts)
            self.ints.append((cx, cy, d))
            self.dir = h2

    # ---- движение ----
    def _accelerate(self, dt, target, brake=14.0):
        v = self.v
        if v.speed < target:
            v.speed = min(target, v.speed + 6.0 * dt * (2.0 if self.chase else 1.0))
        else:
            v.speed = max(target, v.speed - brake * dt)

    def _move(self, dt):
        v = self.v
        fx, fy = v.forward()
        v.x += fx * v.speed * dt
        v.y += fy * v.speed * dt
        v.set_pose()

    def update(self, dt, ctx):
        v = self.v
        if v.wrecked:
            v.speed *= max(0.0, 1.0 - 3.0 * dt)
            return
        if self.cool > 0:
            self.cool -= dt
        if self.hold > 0:
            self.hold -= dt
            v.speed = 0.0
            return
        if self.chase and ctx.get("player") and self.cool <= 0:
            px, py = ctx["player"]
            dist = math.hypot(px - v.x, py - v.y)
            if dist < 45.0 and ctx["city"].segment_clear(v.x, v.y, px, py):
                self.direct = True
                self._direct(dt, ctx, px, py, dist)
                return
        if self.direct:
            self.direct = False
            self.reset_path()
        self._lane(dt, ctx)

    def _direct(self, dt, ctx, px, py, dist):
        v = self.v
        diff = angle_diff(heading_of(px - v.x, py - v.y), v.h)
        v.h += max(-140.0, min(140.0, diff * 5.0)) * dt
        target = min(v.spec["maxv"] * 0.85, 10.0 + dist * 0.9)
        if dist < 9.0:
            target = min(target, ctx.get("player_speed", 0.0) + 6.0)
        self._accelerate(dt, target, 22.0)
        fx, fy = v.forward()
        nx, ny = v.x + fx * v.speed * dt, v.y + fy * v.speed * dt
        if v.hits_city(ctx["city"], nx, ny):
            v.speed = -v.speed * 0.3
        else:
            v.x, v.y = nx, ny
        if abs(v.speed) < 2.0:
            self.stuck += dt
            if self.stuck > 2.0:
                self.stuck = 0.0
                self.cool = 3.0
                self.direct = False
                self.reset_path()
        else:
            self.stuck = 0.0
        v.set_pose()

    def _lane(self, dt, ctx):
        v = self.v
        self.plan(ctx)
        if self.lost:
            return
        while self.ints:
            cx, cy, d_in = self.ints[0]
            if (cx - v.x) * d_in[0] + (cy - v.y) * d_in[1] < -1.0:
                self.ints.pop(0)
            else:
                break
        tx, ty = self.path[0]
        if (tx - v.x) ** 2 + (ty - v.y) ** 2 < 9.0:
            self.path.pop(0)
        diff = angle_diff(heading_of(tx - v.x, ty - v.y), v.h)
        v.h += max(-140.0, min(140.0, diff * 5.0)) * dt

        target = self.cruise
        if abs(diff) > 20.0:
            target = min(target, 7.0)
        # светофор
        if self.ints and not self.chase:
            cx, cy, d_in = self.ints[0]
            dist = (cx - v.x) * d_in[0] + (cy - v.y) * d_in[1]
            stop_dist = dist - 9.0
            st = ctx["signal"]("x" if d_in[0] != 0 else "y")
            if st != "G" and -1.0 < stop_dist < 40.0 and not (st == "Y" and stop_dist < v.speed * 0.8):
                target = min(target, math.sqrt(max(0.0, 2.0 * 6.0 * max(0.0, stop_dist))))
        # машина впереди / пешеход
        fx, fy = v.forward()
        for (ox, oy, osp, ofx, ofy, who) in ctx["obstacles"]:
            if who is v:
                continue
            rx, ry = ox - v.x, oy - v.y
            ahead = rx * fx + ry * fy
            if ahead <= 0.5 or ahead > 22.0:
                continue
            if abs(rx * fy - ry * fx) > 2.4 or ofx * fx + ofy * fy < -0.3:
                continue
            target = min(target, max(0.0, osp + (ahead - 7.5) * 0.9))
        self._accelerate(dt, target)
        self._move(dt)


POLICE_COUNT = {0: 0, 1: 2, 2: 3, 3: 5, 4: 6, 5: 8}


class TrafficManager:
    def __init__(self, game, city, net):
        self.game, self.city, self.net = game, city, net
        self.rng = random.Random(5)
        self.vehicles = []
        self.target_npc = 18
        self.police_level = 0
        self.spawn_t = 0.0
        self.night = False

    # ---- создание ----
    def add(self, kind, x, y, h, driver="none", color=None):
        v = Vehicle(self.game, kind, x, y, h, color=color, driver=driver)
        v.set_night(self.night)
        self.vehicles.append(v)
        return v

    def spawn_npc(self, player_pos=None):
        for _ in range(12):
            x, y, h = self.net.lane_pose(self.rng)
            if player_pos and math.hypot(x - player_pos[0], y - player_pos[1]) < 55.0:
                continue
            kind = self.rng.choice(("sedan", "sedan", "sedan", "sports", "truck"))
            v = self.add(kind, x, y, h, "npc", color=self.rng.choice(NPC_COLORS))
            v.ai = LaneAI(self.net, v, self.rng.uniform(11.0, 16.0))
            v.ai.rng = random.Random(self.rng.random())
            return v
        return None

    def spawn_police(self, player_pos):
        for _ in range(16):
            x, y, h = self.net.lane_pose(self.rng)
            d = math.hypot(x - player_pos[0], y - player_pos[1])
            if d < 80.0 or d > 260.0:
                continue
            v = self.add("police", x, y, h, "police")
            v.ai = LaneAI(self.net, v, 22.0, chase=True)
            v.ai.rng = random.Random(self.rng.random())
            return v
        return None

    def spawn_parked(self, count, avoid=None):
        made = 0
        for _ in range(count * 6):
            if made >= count:
                break
            c = self.rng.choice(self.net.centers)
            k = self.rng.choice(self.net.centers[:-1])
            along = k + self.rng.uniform(16.0, 44.0)
            s = self.rng.choice((-1, 1))
            if self.rng.random() < 0.5:
                x, y, d = c + s * 5.4, along, (0, s)
            else:
                x, y, d = along, c - s * 5.4, (s, 0)
            if avoid and math.hypot(x - avoid[0], y - avoid[1]) < 25.0:
                continue
            self.add(self.rng.choice(("sedan", "sedan", "sports", "truck")), x, y, heading_of(*d), "none",
                     color=self.rng.choice(NPC_COLORS))
            made += 1

    def remove(self, v):
        if v in self.vehicles:
            self.vehicles.remove(v)
        v.destroy()

    def clear(self, keep_player_car=None):
        for v in list(self.vehicles):
            if v is not keep_player_car:
                self.remove(v)

    def nearest_free(self, x, y, maxd=3.8):
        best, bd = None, maxd
        for v in self.vehicles:
            if v.driver == "player" or v.wrecked:
                continue
            d = math.hypot(v.x - x, v.y - y)
            if d < bd:
                best, bd = v, d
        return best

    # ---- кадр ----
    def set_night(self, on):
        if on == self.night:
            return
        self.night = on
        for v in self.vehicles:
            v.set_night(on)

    def police_near(self, x, y, r):
        for v in self.vehicles:
            if v.driver == "police" and not v.wrecked and math.hypot(v.x - x, v.y - y) < r:
                return True
        return False

    def update(self, dt, ctx):
        px, py = ctx["player"]
        obstacles = []
        for v in self.vehicles:
            if v.driver != "none" and not v.wrecked:
                fx, fy = v.forward()
                obstacles.append((v.x, v.y, v.speed, fx, fy, v))
        if ctx.get("foot"):
            obstacles.append((ctx["foot"][0], ctx["foot"][1], 0.0, 0.0, 0.0, None))
        ctx["obstacles"] = obstacles

        npc_count = 0
        for v in list(self.vehicles):
            if v.driver in ("npc", "police") and v.ai is not None:
                v.ai.update(dt, ctx)
                if v.ai.lost:
                    v.ai.lost = False
                    x, y, h = self.net.lane_pose(self.rng)
                    v.x, v.y, v.h, v.speed = x, y, h, 0.0
                    v.ai.reset_path()
                    v.set_pose()
                if v.driver == "npc":
                    npc_count += 1
                v.tick_siren(dt)
            if v.wrecked:
                v.wreck_t -= dt
                if v.wreck_t <= 0 and v.driver != "player":
                    self.remove(v)

        # поддерживаем нужное число машин
        self.spawn_t -= dt
        if self.spawn_t <= 0:
            self.spawn_t = 0.35
            if npc_count < self.target_npc:
                self.spawn_npc((px, py))
            elif npc_count > self.target_npc + 2:
                far = max((v for v in self.vehicles if v.driver == "npc"),
                          key=lambda v: (v.x - px) ** 2 + (v.y - py) ** 2, default=None)
                if far is not None:
                    self.remove(far)

        # полиция по уровню розыска
        want = POLICE_COUNT.get(self.police_level, 0)
        cops = [v for v in self.vehicles if v.driver == "police"]
        if len(cops) < want and self.spawn_t <= 0.35 and self.police_level > 0:
            self.spawn_police((px, py))
        for c in cops:
            c.ai.chase = self.police_level > 0
            if self.police_level == 0:
                c.ai.cruise = 12.0
                if math.hypot(c.x - px, c.y - py) > 110.0:
                    self.remove(c)
            else:
                c.ai.cruise = 24.0
