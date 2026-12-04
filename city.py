"""Город: сетка дорог, тротуары, здания с текстурами, парки, коллизии, лучи (для камеры и стрельбы)."""
import math
import random

from panda3d.core import CardMaker, Point2, TextureStage

from geom import box_geom_node, solid_box
from textures import asphalt_tile, facade_glow_tile, facade_tile, sidewalk_tile

PITCH = 60.0        # шаг сетки кварталов, м
ROAD = 14.0         # ширина дороги
BLOCK = PITCH - ROAD
SIDEWALK = 3.0
CURB_H = 0.18

FACADES = {
    "concrete": dict(base=(0.60, 0.58, 0.55), glass=(0.22, 0.30, 0.38), trim=(0.32, 0.32, 0.33), seed=11),
    "stone": dict(base=(0.72, 0.66, 0.56), glass=(0.20, 0.27, 0.34), trim=(0.40, 0.37, 0.32), seed=12),
    "brick": dict(base=(0.50, 0.29, 0.24), glass=(0.18, 0.22, 0.28), trim=(0.75, 0.72, 0.66), seed=13),
    "glass": dict(base=(0.26, 0.33, 0.39), glass=(0.30, 0.45, 0.58), trim=(0.16, 0.18, 0.20), seed=14, inset=(0.04, 0.04)),
}


def _ray_box(ox, oy, oz, dx, dy, dz, x0, x1, y0, y1, z0, z1):
    tmin, tmax = 0.0, 1e9
    for o, d, lo, hi in ((ox, dx, x0, x1), (oy, dy, y0, y1), (oz, dz, z0, z1)):
        if abs(d) < 1e-9:
            if o < lo or o > hi:
                return None
        else:
            t1 = (lo - o) / d
            t2 = (hi - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            if t1 > tmin:
                tmin = t1
            if t2 < tmax:
                tmax = t2
            if tmin > tmax:
                return None
    return tmin


class City:
    def __init__(self, game, radius=4, seed=7, glow=True):
        self.game = game
        self.R = radius
        self.limit = radius * PITCH + PITCH / 2 - 4.0
        self.spawn = (PITCH / 2, PITCH / 2, 0.0)  # центр перекрёстка
        self.colliders = []          # (x0, x1, y0, y1, высота)
        self.grid = {}               # (bi, bj) -> список колайдеров квартала
        self.parks = []              # центры парков
        self.root = game.render.attachNewNode("city")
        self.night = False
        rng = random.Random(seed)

        self._ground()
        self.sidewalks = self.root.attachNewNode("sidewalks")
        self.sidewalks.setTexture(sidewalk_tile())
        self.parks_np = self.root.attachNewNode("parks")
        self.props = self.root.attachNewNode("props")
        self.buildings = {}
        self.glow_tex = {}
        self.glow_stage = TextureStage("glow")
        self.glow_stage.setMode(TextureStage.MAdd)
        for kind, kw in FACADES.items():
            np = self.root.attachNewNode("bld_" + kind)
            np.setTexture(facade_tile(**kw))
            self.buildings[kind] = np
            if glow:
                try:
                    self.glow_tex[kind] = facade_glow_tile(seed=kw["seed"], inset=kw.get("inset", (0.18, 0.16)))
                except Exception as e:
                    print("Свечение окон отключено:", e)
                    self.glow_tex = {}
                    break

        for i in range(-radius, radius + 1):
            for j in range(-radius, radius + 1):
                self._block(rng, i * PITCH, j * PITCH, i, j)

        for np in (self.sidewalks, self.parks_np, self.props, *self.buildings.values()):
            np.flattenStrong()

    # ---- ночь: светящиеся окна ----
    def set_night(self, on):
        if on == self.night:
            return
        self.night = on
        for kind, np in self.buildings.items():
            tex = self.glow_tex.get(kind)
            if tex is None:
                continue
            try:
                if on:
                    np.setTexture(self.glow_stage, tex)
                else:
                    np.clearTexture(self.glow_stage)
            except Exception:
                pass

    # ---- земля ----
    def _ground(self):
        n = 2 * self.R + 1
        x0 = -(self.R * PITCH + PITCH / 2)  # центр дороги, начало тайла
        cm = CardMaker("roads")
        cm.setFrame(x0, x0 + n * PITCH, x0, x0 + n * PITCH)
        cm.setUvRange(Point2(0, 0), Point2(n, n))
        roads = self.root.attachNewNode(cm.generate())
        roads.setP(-90)
        roads.setTexture(asphalt_tile())

        cm2 = CardMaker("terrain")
        cm2.setFrame(-4000, 4000, -4000, 4000)
        terrain = self.root.attachNewNode(cm2.generate())
        terrain.setP(-90)
        terrain.setZ(-0.05)
        terrain.setColor(0.30, 0.34, 0.27, 1)

    # ---- кварталы ----
    @staticmethod
    def _lots(rng):
        h = (BLOCK - 2 * SIDEWALK) / 2.0
        p = rng.random()
        if p < 0.25:
            return [(-h, h, -h, h)]
        if p < 0.5:
            return [(-h, -1, -h, h), (1, h, -h, h)]
        if p < 0.75:
            return [(-h, h, -h, -1), (-h, h, 1, h)]
        return [(-h, -1, -h, -1), (1, h, -h, -1), (-h, -1, 1, h), (1, h, 1, h)]

    def _block(self, rng, cx, cy, bi, bj):
        slab = box_geom_node("slab", BLOCK, BLOCK, CURB_H, side_uv=(3.0, 3.0), top_uv=(3.0, 3.0))
        if rng.random() < 0.12 and not (bi == 0 and bj == 0):
            np = self.parks_np.attachNewNode(slab)
            np.setPos(cx, cy, 0)
            np.setTextureOff(1)
            np.setColor(0.27, 0.42, 0.21, 1)
            self.parks.append((cx, cy))
            for _ in range(9):
                tx = cx + rng.uniform(-19, 19)
                ty = cy + rng.uniform(-19, 19)
                s = rng.uniform(0.8, 1.4)
                solid_box(self.props, (0.5, 0.5, 3.0 * s), (tx, ty, CURB_H), (0.35, 0.25, 0.15, 1))
                solid_box(self.props, (3.2 * s, 3.2 * s, 3.0 * s), (tx, ty, CURB_H + 2.5 * s), (0.20, 0.38, 0.18, 1))
            return
        np = self.sidewalks.attachNewNode(slab)
        np.setPos(cx, cy, 0)
        for (x0, x1, y0, y1) in self._lots(rng):
            self._building(rng, cx, cy, x0, x1, y0, y1, bi, bj)

    def _building(self, rng, cx, cy, x0, x1, y0, y1, bi, bj):
        m = rng.uniform(0.3, 1.2)
        bx0, bx1, by0, by1 = x0 + m, x1 - m, y0 + m, y1 - m
        w, d = bx1 - bx0, by1 - by0
        f = 1.0 - min(1.0, math.hypot(cx, cy) / (self.R * PITCH + 1))
        floors = max(3, int(rng.uniform(3, 7) + f * rng.uniform(0, 17)))
        h = floors * 3.5
        kind = "glass" if floors >= 14 else rng.choice(("concrete", "stone", "brick"))
        node = box_geom_node("b", w, d, h, side_uv=(16.0, 14.0))
        np = self.buildings[kind].attachNewNode(node)
        np.setPos(cx + (bx0 + bx1) / 2, cy + (by0 + by1) / 2, CURB_H)
        rect = (cx + bx0, cx + bx1, cy + by0, cy + by1, h + CURB_H)
        self.colliders.append(rect)
        self.grid.setdefault((bi, bj), []).append(rect)

    # ---- коллизии ----
    def collides(self, x, y, r):
        bi = int(round(x / PITCH))
        bj = int(round(y / PITCH))
        grid = self.grid
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for (x0, x1, y0, y1, _h) in grid.get((bi + di, bj + dj), ()):
                    if x0 - r < x < x1 + r and y0 - r < y < y1 + r:
                        return True
        return False

    def segment_clear(self, x0, y0, x1, y1, r=0.6):
        """Нет ли зданий на прямой между точками (для зрения полиции и т.п.)."""
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        n = max(1, int(dist / 4.0))
        for i in range(1, n):
            t = i / n
            if self.collides(x0 + dx * t, y0 + dy * t, r):
                return False
        return True

    def raycast(self, ox, oy, oz, dx, dy, dz, maxd):
        """Расстояние до ближайшего здания/земли вдоль луча или None."""
        best = None
        n = int(maxd / 20.0) + 1
        seen = set()
        for k in range(n + 1):
            t = min(maxd, k * 20.0)
            bi = int(round((ox + dx * t) / PITCH))
            bj = int(round((oy + dy * t) / PITCH))
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    key = (bi + di, bj + dj)
                    if key in seen:
                        continue
                    seen.add(key)
                    for (x0, x1, y0, y1, h) in self.grid.get(key, ()):
                        t_hit = _ray_box(ox, oy, oz, dx, dy, dz, x0, x1, y0, y1, 0.0, h)
                        if t_hit is not None and t_hit <= maxd and (best is None or t_hit < best):
                            best = t_hit
        if dz < -1e-6:
            tg = (0.25 - oz) / dz
            if 0 < tg <= maxd and (best is None or tg < best):
                best = tg
        return best
