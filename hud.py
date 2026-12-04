"""Интерфейс: радар как в Vice City, полоски здоровья и брони, деньги, звёзды розыска, оружие, субтитры, карта."""
import math

from direct.gui.OnscreenText import OnscreenText
from direct.showbase.DirectObject import DirectObject
from panda3d.core import (CardMaker, Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
                          GeomVertexWriter, LineSegs, PNMImage, TextNode, Texture, TransparencyAttrib)

PINK = (1.0, 0.33, 0.64, 1)
CYAN = (0.15, 0.92, 0.95, 1)
RADAR_RANGE = 110.0
RADAR_R = 0.26


def build_map_texture(city, size=256):
    """Вид сверху: дороги, кварталы, здания, парки."""
    L = city.R * 60.0 + 45.0
    img = PNMImage(size, size, 3)
    img.fill(0.08, 0.10, 0.18)

    def px(x):
        return int((x + L) / (2 * L) * size)

    def py(y):
        return size - 1 - int((y + L) / (2 * L) * size)

    def rect(x0, x1, y0, y1, c):
        ax, bx = max(0, px(x0)), min(size - 1, px(x1))
        ay, by = max(0, py(y1)), min(size - 1, py(y0))
        for yy in range(ay, by + 1):
            for xx in range(ax, bx + 1):
                img.setXel(xx, yy, c[0], c[1], c[2])

    e = city.R * 60.0 + 30.0
    rect(-e, e, -e, e, (0.22, 0.22, 0.30))
    for i in range(-city.R, city.R + 1):
        for j in range(-city.R, city.R + 1):
            cx, cy = i * 60.0, j * 60.0
            rect(cx - 23, cx + 23, cy - 23, cy + 23, (0.50, 0.47, 0.58))
    for (cx, cy) in city.parks:
        rect(cx - 23, cx + 23, cy - 23, cy + 23, (0.25, 0.52, 0.32))
    for (x0, x1, y0, y1, _h) in city.colliders:
        rect(x0, x1, y0, y1, (0.36, 0.30, 0.48))
    tex = Texture()
    tex.load(img)
    tex.setWrapU(Texture.WMClamp)
    tex.setWrapV(Texture.WMClamp)
    tex.setMinfilter(Texture.FTLinear)
    tex.setMagfilter(Texture.FTLinear)
    return tex, L


class Hud:
    def __init__(self, game, font, city):
        self.g = game
        self.city = city
        self.font = font
        kw = dict(font=font, mayChange=True, shadow=(0, 0, 0, 0.8))

        # --- радар (слева снизу) ---
        self.bl = game.a2dBottomLeft.attachNewNode("hud_bl")
        self.bl.setPos(0.40, 0, 0.40)
        self.map_tex, self.L = build_map_texture(city)
        self._build_radar()
        self.blips = []
        self.blip_data = []
        cm = CardMaker("blip")
        cm.setFrame(-0.014, 0.014, -0.014, 0.014)
        self._blip_geom = cm.generate()
        for _ in range(48):
            n = self.radar_root.attachNewNode(self._blip_geom)
            n.hide()
            self.blips.append(n)
        cm2 = CardMaker("me")
        cm2.setFrame(-0.016, 0.016, -0.016, 0.016)
        self.me = self.radar_root.attachNewNode(cm2.generate())
        self.me.setColor(1, 1, 1, 1)
        self.me.setR(45)

        # --- здоровье / броня ---
        self.bars = {}
        for name, col, z in (("health", (0.85, 0.15, 0.2, 1), -RADAR_R - 0.06),
                             ("armor", (0.2, 0.5, 0.95, 1), -RADAR_R - 0.10)):
            cm = CardMaker("bg")
            cm.setFrame(0, 0.50, -0.013, 0.013)
            bg = self.bl.attachNewNode(cm.generate())
            bg.setPos(-RADAR_R, 0, z)
            bg.setColor(0, 0, 0, 0.55)
            bg.setTransparency(TransparencyAttrib.MAlpha)
            cm2 = CardMaker("fill")
            cm2.setFrame(0, 0.50, -0.01, 0.01)
            bar = self.bl.attachNewNode(cm2.generate())
            bar.setPos(-RADAR_R, 0, z)
            bar.setColor(*col)
            self.bars[name] = bar

        # --- правый верхний угол ---
        tr = game.a2dTopRight
        self.clock = OnscreenText(text="", parent=tr, pos=(-0.06, -0.10), scale=0.055, fg=(1, 1, 1, 1), align=TextNode.ARight, **kw)
        self.money = OnscreenText(text="", parent=tr, pos=(-0.06, -0.20), scale=0.07, fg=(0.5, 1.0, 0.5, 1), align=TextNode.ARight, **kw)
        self.stars = OnscreenText(text="", parent=tr, pos=(-0.06, -0.30), scale=0.07, fg=(1.0, 0.85, 0.2, 1), align=TextNode.ARight, **kw)
        self.weapon = OnscreenText(text="", parent=tr, pos=(-0.06, -0.39), scale=0.045, fg=(1, 1, 1, 1), align=TextNode.ARight, **kw)
        # --- скорость ---
        self.speed = OnscreenText(text="", parent=game.a2dBottomRight, pos=(-0.08, 0.10), scale=0.09, fg=CYAN, align=TextNode.ARight, **kw)
        # --- цель, субтитры, уведомления ---
        self.objective = OnscreenText(text="", parent=game.a2dTopLeft, pos=(0.08, -0.10), scale=0.045, fg=(1.0, 0.9, 0.4, 1), align=TextNode.ALeft, **kw)
        self.timer = OnscreenText(text="", parent=game.a2dTopLeft, pos=(0.08, -0.17), scale=0.05, fg=(1, 1, 1, 1), align=TextNode.ALeft, **kw)
        self.sub = OnscreenText(text="", parent=game.a2dBottomCenter, pos=(0, 0.16), scale=0.05, fg=(1, 1, 1, 1), align=TextNode.ACenter, **kw)
        self.toast = OnscreenText(text="", parent=game.a2dTopCenter, pos=(0, -0.16), scale=0.055, fg=PINK, align=TextNode.ACenter, **kw)
        self.prompt = OnscreenText(text="", parent=game.a2dBottomCenter, pos=(0, 0.30), scale=0.045, fg=(1, 1, 1, 1), align=TextNode.ACenter, **kw)
        self.cross = OnscreenText(text="+", parent=game.aspect2d, pos=(0, -0.015), scale=0.07, fg=(1, 1, 1, 0.9), align=TextNode.ACenter, **kw)
        self.big = OnscreenText(text="", parent=game.aspect2d, pos=(0, 0.0), scale=0.2, fg=(0.9, 0.1, 0.15, 1), align=TextNode.ACenter, **kw)
        self.sub_t = self.toast_t = 0.0
        self.nodes = [self.bl, self.clock, self.money, self.stars, self.weapon, self.speed, self.objective,
                      self.timer, self.sub, self.toast, self.prompt, self.cross, self.big]
        self.hide()

    # ---- радар ----
    def _build_radar(self):
        N = 48
        vdata = GeomVertexData("radar", GeomVertexFormat.getV3t2(), Geom.UHDynamic)
        vdata.setNumRows(N + 2)
        vw = GeomVertexWriter(vdata, "vertex")
        tw = GeomVertexWriter(vdata, "texcoord")
        vw.addData3(0, 0, 0)
        tw.addData2(0.5, 0.5)
        for k in range(N + 1):
            a = 2 * math.pi * k / N
            vw.addData3(math.cos(a) * RADAR_R, 0, math.sin(a) * RADAR_R)
            tw.addData2(0.5, 0.5)
        prim = GeomTriangles(Geom.UHStatic)
        for k in range(1, N + 1):
            prim.addVertices(0, k, k + 1)
        self.radar_geom = Geom(vdata)
        self.radar_geom.addPrimitive(prim)
        node = GeomNode("radar")
        node.addGeom(self.radar_geom)
        self.radar_root = self.bl.attachNewNode("radar_root")
        self.radar = self.radar_root.attachNewNode(node)
        self.radar.setTexture(self.map_tex)
        self.N = N
        # рамка
        for thick, col, rad in ((7, (0, 0, 0, 0.8), RADAR_R + 0.004), (3, PINK, RADAR_R + 0.002)):
            ls = LineSegs()
            ls.setThickness(thick)
            ls.setColor(*col)
            ls.moveTo(rad, 0, 0)
            for k in range(1, 65):
                a = 2 * math.pi * k / 64
                ls.drawTo(math.cos(a) * rad, 0, math.sin(a) * rad)
            self.radar_root.attachNewNode(ls.create())

    def update_radar(self, px, py, yaw, blips):
        h = math.radians(yaw)
        ch, sh = math.cos(h), math.sin(h)
        inv = 1.0 / (2 * self.L)
        vdata = self.radar_geom.modifyVertexData()
        tw = GeomVertexWriter(vdata, "texcoord")
        tw.setData2(0.5 + px * inv, 0.5 + py * inv)
        for k in range(self.N + 1):
            a = 2 * math.pi * k / self.N
            u, v = math.cos(a), math.sin(a)
            wx = RADAR_RANGE * (u * ch - v * sh)
            wy = RADAR_RANGE * (u * sh + v * ch)
            tw.setData2(0.5 + (px + wx) * inv, 0.5 + (py + wy) * inv)
        # метки
        for i, n in enumerate(self.blips):
            if i < len(blips):
                x, y, col = blips[i]
                dx, dy = x - px, y - py
                rx = dx * ch + dy * sh
                ry = -dx * sh + dy * ch
                d = math.hypot(rx, ry)
                k = RADAR_R / RADAR_RANGE
                if d > RADAR_RANGE:
                    k = RADAR_R * 0.96 / d
                n.setPos(rx * k, 0, ry * k)
                n.setColor(*col)
                n.show()
            else:
                n.hide()

    # ---- показ ----
    def show(self):
        for n in self.nodes:
            n.show()
        self.big.setText("")
        self.cross.hide()
        self.speed.hide()

    def hide(self):
        for n in self.nodes:
            n.hide()

    def set_stars(self, level):
        self.stars.setText("★" * level + "☆" * (5 - level) if level else "")

    def set_bars(self, health, armor):
        self.bars["health"].setSx(max(0.001, health / 100.0))
        self.bars["armor"].setSx(max(0.001, armor / 100.0))
        if armor <= 0:
            self.bars["armor"].hide()
        else:
            self.bars["armor"].show()

    def say(self, text, secs=3.0):
        self.sub.setText(text)
        self.sub_t = secs

    def notify(self, text, secs=3.0):
        self.toast.setText(text)
        self.toast_t = secs

    def tick(self, dt):
        if self.sub_t > 0:
            self.sub_t -= dt
            if self.sub_t <= 0:
                self.sub.setText("")
        if self.toast_t > 0:
            self.toast_t -= dt
            if self.toast_t <= 0:
                self.toast.setText("")


class FullMap(DirectObject):
    """Большая карта (клавиша M или телефон)."""

    def __init__(self, game, font, hud, on_close):
        super().__init__()
        self.g = game
        self.hud = hud
        self.on_close = on_close
        self.root = game.aspect2d.attachNewNode("fullmap")
        self.root.hide()
        cm = CardMaker("bgmap")
        cm.setFrame(-0.92, 0.92, -0.92, 0.92)
        back = self.root.attachNewNode(cm.generate())
        back.setColor(0, 0, 0, 0.85)
        back.setTransparency(TransparencyAttrib.MAlpha)
        cm2 = CardMaker("map")
        cm2.setFrame(-0.88, 0.88, -0.88, 0.88)
        self.map = self.root.attachNewNode(cm2.generate())
        self.map.setTexture(hud.map_tex)
        self.title = OnscreenText(text="КАРТА   (M / Esc - закрыть)", parent=self.root, pos=(0, 0.93), scale=0.05,
                                  fg=PINK, font=font, align=TextNode.ACenter)
        cm3 = CardMaker("pt")
        cm3.setFrame(-0.012, 0.012, -0.012, 0.012)
        self.pts = []
        for _ in range(60):
            n = self.root.attachNewNode(cm3.generate())
            n.hide()
            self.pts.append(n)
        cm4 = CardMaker("me")
        cm4.setFrame(-0.02, 0.02, -0.02, 0.02)
        self.me = self.root.attachNewNode(cm4.generate())
        self.me.setColor(1, 1, 1, 1)
        self.me.setR(45)
        self.is_open = False

    def open(self, px, py, blips):
        self.is_open = True
        self.root.show()
        k = 0.88 / self.hud.L

        def place(n, x, y):
            n.setPos(max(-0.88, min(0.88, x * k)), 0, max(-0.88, min(0.88, y * k)))

        place(self.me, px, py)
        for i, n in enumerate(self.pts):
            if i < len(blips):
                x, y, col = blips[i]
                place(n, x, y)
                n.setColor(*col)
                n.show()
            else:
                n.hide()
        self.accept("m", self.close)
        self.accept("escape", self.close)
        self.accept("enter", self.close)

    def close(self):
        if not self.is_open:
            return
        self.is_open = False
        self.ignoreAll()
        self.root.hide()
        self.on_close()
