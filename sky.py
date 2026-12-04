"""Небо, солнце/луна, туман, освещение и смена дня и ночи."""
import math

from panda3d.core import (
    AmbientLight,
    CardMaker,
    DirectionalLight,
    Fog,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    Point3,
    TransparencyAttrib,
    Vec3,
    Vec4,
)

HOURS_PER_SECOND = 1.0 / 90.0   # 1 игровой час = 90 секунд, сутки = 36 минут

# час, зенит, горизонт, цвет солнца/луны, ambient
KEYS = [
    (0.0,  (0.02, 0.03, 0.08), (0.06, 0.08, 0.15), (0.10, 0.13, 0.28), (0.07, 0.08, 0.14)),
    (5.0,  (0.03, 0.04, 0.10), (0.10, 0.10, 0.18), (0.10, 0.13, 0.28), (0.07, 0.08, 0.14)),
    (6.3,  (0.18, 0.22, 0.42), (0.85, 0.52, 0.35), (1.00, 0.55, 0.30), (0.20, 0.20, 0.28)),
    (8.0,  (0.28, 0.45, 0.75), (0.78, 0.74, 0.66), (1.00, 0.84, 0.66), (0.32, 0.34, 0.40)),
    (12.0, (0.20, 0.40, 0.78), (0.70, 0.80, 0.90), (1.00, 0.96, 0.88), (0.42, 0.46, 0.52)),
    (16.5, (0.26, 0.42, 0.76), (0.80, 0.78, 0.72), (1.00, 0.88, 0.70), (0.38, 0.41, 0.47)),
    (18.0, (0.20, 0.24, 0.48), (0.92, 0.52, 0.30), (1.00, 0.50, 0.25), (0.24, 0.22, 0.30)),
    (19.0, (0.05, 0.06, 0.16), (0.20, 0.14, 0.22), (0.10, 0.13, 0.28), (0.09, 0.09, 0.16)),
    (24.0, (0.02, 0.03, 0.08), (0.06, 0.08, 0.15), (0.10, 0.13, 0.28), (0.07, 0.08, 0.14)),
]


def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def sample(hour):
    for i in range(len(KEYS) - 1):
        h0, h1 = KEYS[i][0], KEYS[i + 1][0]
        if h0 <= hour <= h1:
            t = (hour - h0) / (h1 - h0)
            return tuple(_lerp(KEYS[i][k], KEYS[i + 1][k], t) for k in range(1, 5))
    return KEYS[0][1:]


def _smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Sky:
    RINGS = 14
    SEGS = 28

    def __init__(self, game, start_hour=9.5, shadow_size=2048):
        self.game = game
        self.render = game.render
        self.hour = start_hour
        self._acc = 99.0

        # освещение
        self.amb = AmbientLight("ambient")
        self.render.setLight(self.render.attachNewNode(self.amb))
        self.sun = DirectionalLight("sun")
        self.shadow_size = 0
        self.set_shadow_size(shadow_size)
        self.sun_np = self.render.attachNewNode(self.sun)
        self.render.setLight(self.sun_np)

        # туман
        self.fog = Fog("fog")
        self.fog.setExpDensity(0.0042)
        self.render.setFog(self.fog)

        self._build_dome()
        self._build_sun_disc()
        self._build_stars()
        self.update(0.0, Point3(0, 0, 0))

    # ---- купол неба ----
    def _build_dome(self):
        S, R = self.SEGS, self.RINGS
        vdata = GeomVertexData("sky", GeomVertexFormat.getV3cp(), Geom.UHDynamic)
        vdata.setNumRows((R + 1) * (S + 1))
        vw = GeomVertexWriter(vdata, "vertex")
        cw = GeomVertexWriter(vdata, "color")
        self.dirs = []
        radius = 900.0
        for k in range(R + 1):
            alt = math.radians(-12.0 + k * (102.0 / R))
            for s in range(S + 1):
                az = 2 * math.pi * s / S
                d = Vec3(math.cos(alt) * math.cos(az), math.cos(alt) * math.sin(az), math.sin(alt))
                self.dirs.append(d)
                vw.addData3(d * radius)
                cw.addData4(1, 1, 1, 1)
        prim = GeomTriangles(Geom.UHStatic)
        for k in range(R):
            for s in range(S):
                a = k * (S + 1) + s
                b, c = a + 1, a + S + 1
                prim.addVertices(a, c, b)
                prim.addVertices(b, c, c + 1)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode("sky_dome")
        node.addGeom(geom)
        self.geom = geom
        self.dome = self.render.attachNewNode(node)
        self.dome.setTwoSided(True)
        self.dome.setLightOff(1)
        self.dome.setFogOff(1)
        self.dome.setShaderOff(1)
        self.dome.setDepthWrite(False)
        self.dome.setDepthTest(False)
        self.dome.setBin("background", 0)

    def _build_sun_disc(self):
        cm = CardMaker("sun_disc")
        cm.setFrame(-38, 38, -38, 38)
        self.disc = self.render.attachNewNode(cm.generate())
        self.disc.setBillboardPointEye()
        self.disc.setColor(1.0, 0.95, 0.8, 1)
        self.disc.setLightOff(1)
        self.disc.setFogOff(1)
        self.disc.setShaderOff(1)
        self.disc.setDepthWrite(False)
        self.disc.setDepthTest(False)
        self.disc.setBin("background", 1)

    def set_shadow_size(self, size):
        """0 - без теней. Меняется на лету."""
        if size == self.shadow_size:
            return
        self.shadow_size = size
        try:
            if size:
                self.sun.setShadowCaster(True, size, size)
                lens = self.sun.getLens()
                lens.setFilmSize(130, 130)
                lens.setNearFar(10, 320)
            else:
                self.sun.setShadowCaster(False)
        except Exception as e:
            print("Тени недоступны:", e)

    @property
    def is_night(self):
        return self.hour < 5.5 or self.hour > 19.0

    def _build_stars(self):
        import random as _r
        from panda3d.core import GeomPoints
        rng = _r.Random(3)
        vdata = GeomVertexData("stars", GeomVertexFormat.getV3(), Geom.UHStatic)
        vdata.setNumRows(260)
        vw = GeomVertexWriter(vdata, "vertex")
        prim = GeomPoints(Geom.UHStatic)
        for i in range(260):
            a = rng.uniform(0, 2 * math.pi)
            alt = math.asin(rng.uniform(0.05, 1.0))
            vw.addData3(math.cos(alt) * math.cos(a) * 880, math.cos(alt) * math.sin(a) * 880, math.sin(alt) * 880)
            prim.addVertex(i)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode("stars")
        node.addGeom(geom)
        self.stars = self.render.attachNewNode(node)
        self.stars.setRenderModeThickness(2)
        self.stars.setLightOff(1)
        self.stars.setFogOff(1)
        self.stars.setShaderOff(1)
        self.stars.setDepthWrite(False)
        self.stars.setDepthTest(False)
        self.stars.setBin("background", 1)
        self.stars.setTransparency(TransparencyAttrib.MAlpha)
        cm = CardMaker("moon")
        cm.setFrame(-26, 26, -26, 26)
        self.moon = self.render.attachNewNode(cm.generate())
        self.moon.setBillboardPointEye()
        self.moon.setColor(0.85, 0.9, 1.0, 1)
        for n in (self.moon,):
            n.setLightOff(1)
            n.setFogOff(1)
            n.setShaderOff(1)
            n.setDepthWrite(False)
            n.setDepthTest(False)
            n.setBin("background", 1)

    # ---- обновление ----
    def advance(self, hours):
        self.hour = (self.hour + hours) % 24.0
        self._acc = 99.0

    def set_hour(self, hour):
        self.hour = float(hour) % 24.0
        self._acc = 99.0

    def clock_text(self):
        h = int(self.hour)
        m = int((self.hour - h) * 60)
        return "%02d:%02d" % (h, m)

    def update(self, dt, focus):
        self.hour = (self.hour + dt * HOURS_PER_SECOND) % 24.0
        zen, hor, sun_col, amb = sample(self.hour)

        ang = (self.hour - 6.0) / 12.0 * math.pi
        sun_dir = Vec3(math.cos(ang), 0.35, math.sin(ang))
        sun_dir.normalize()
        moon_dir = Vec3(-0.4, -0.3, 0.85)
        moon_dir.normalize()
        w = _smoothstep(-0.08, 0.08, sun_dir.z)
        key = sun_dir * w + moon_dir * (1.0 - w)
        key.normalize()

        focus = Point3(focus)
        self.sun_np.setPos(focus + key * 130)
        self.sun_np.lookAt(focus)
        self.sun.setColor(Vec4(sun_col[0], sun_col[1], sun_col[2], 1))
        self.amb.setColor(Vec4(amb[0], amb[1], amb[2], 1))
        self.fog.setColor(hor[0], hor[1], hor[2])
        self.game.setBackgroundColor(hor[0], hor[1], hor[2])

        cam_pos = self.game.camera.getPos(self.render)
        self.dome.setPos(cam_pos)
        self.disc.setPos(cam_pos + sun_dir * 800)
        if sun_dir.z < -0.05:
            self.disc.hide()
        else:
            self.disc.show()
        star_a = max(0.0, min(1.0, (0.12 - sun_dir.z) * 4.0))
        self.stars.setPos(cam_pos)
        self.stars.setColorScale(1, 1, 1, star_a)
        self.moon.setPos(cam_pos + moon_dir * 800)
        if star_a > 0.05:
            self.moon.show()
        else:
            self.moon.hide()

        self._acc += dt
        if self._acc >= 0.25:
            self._acc = 0.0
            self._paint_dome(zen, hor, sun_col, sun_dir)

    def _paint_dome(self, zen, hor, sun_col, sun_dir):
        vdata = self.geom.modifyVertexData()
        cw = GeomVertexWriter(vdata, "color")
        low_sun = max(0.0, 1.0 - abs(sun_dir.z) * 2.5)
        for d in self.dirs:
            t = max(0.0, d.z) ** 0.55
            r = hor[0] + (zen[0] - hor[0]) * t
            g = hor[1] + (zen[1] - hor[1]) * t
            b = hor[2] + (zen[2] - hor[2]) * t
            glow = max(0.0, d.dot(sun_dir)) ** 6 * (0.15 + 0.55 * low_sun)
            if sun_dir.z < -0.05:
                glow = 0.0
            cw.setData4(min(1.0, r + sun_col[0] * glow), min(1.0, g + sun_col[1] * glow), min(1.0, b + sun_col[2] * glow), 1.0)
