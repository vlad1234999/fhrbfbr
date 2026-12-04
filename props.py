"""Уличные фонари, светофоры и светящиеся маркеры (миссии, магазины)."""
from panda3d.core import TransparencyAttrib

from geom import solid_box

LAMP_COLORS = {"R": (1.0, 0.15, 0.10, 1), "Y": (1.0, 0.80, 0.10, 1), "G": (0.10, 1.0, 0.30, 1)}
GREY = (0.22, 0.23, 0.25, 1)


def signal_states(t):
    """Состояния светофоров для осей x и y: 'G' зелёный, 'Y' жёлтый, 'R' красный. Цикл 24 секунды."""
    t = t % 24.0
    if t < 10.0:
        return "G", "R"
    if t < 12.0:
        return "Y", "R"
    if t < 22.0:
        return "R", "G"
    return "R", "Y"


class Props:
    def __init__(self, game, city):
        self.game = game
        self.root = game.render.attachNewNode("props_root")
        static = self.root.attachNewNode("static")
        self.lamps = self.root.attachNewNode("street_lamps")
        self.lamps.setLightOff()
        self.lit = {}
        for axis in "xy":
            for c in "RYG":
                np = self.root.attachNewNode("lit_%s_%s" % (axis, c))
                np.setLightOff()
                self.lit[(axis, c)] = np
        self.state = (None, None)

        R = city.R
        centers = [30.0 + 60.0 * k for k in range(-R - 1, R + 1)]
        for cx in centers:
            for cy in centers:
                for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                    px, py = cx + sx * 8.4, cy + sy * 8.4
                    solid_box(static, (0.25, 0.25, 6.5), (px, py, 0.0), GREY)
                    # консоль и фонарь, смотрит на дорогу
                    ax, ay = -sx * 1.1, -sy * 1.1
                    solid_box(static, (2.2, 0.2, 0.2), (px + ax, py, 6.3), GREY)
                    solid_box(self.lamps, (0.7, 0.4, 0.15), (px + 2 * ax, py, 6.15), (1.0, 0.85, 0.55, 1))
                    # светофор: ось Y управляют углы (+,-) и (-,+), ось X - углы (-,-) и (+,+)
                    axis = "y" if sx * sy < 0 else "x"
                    fx, fy = (0.0, float(sy)) if axis == "y" else (float(sx), 0.0)
                    solid_box(static, (0.38, 0.38, 1.15), (px, py, 3.6), (0.08, 0.08, 0.09, 1))
                    for c, z in (("R", 4.55), ("Y", 4.2), ("G", 3.85)):
                        solid_box(self.lit[(axis, c)], (0.22, 0.22, 0.22), (px + fx * 0.2, py + fy * 0.2, z - 0.1), LAMP_COLORS[c])
        static.flattenStrong()
        self.lamps.flattenStrong()
        for np in self.lit.values():
            np.flattenStrong()
        self.lamps.hide()
        self.set_signals("G", "R")

    def set_night(self, on):
        if on:
            self.lamps.show()
        else:
            self.lamps.hide()

    def set_signals(self, sx, sy):
        if (sx, sy) == self.state:
            return
        self.state = (sx, sy)
        for (axis, c), np in self.lit.items():
            cur = sx if axis == "x" else sy
            if c == cur:
                np.show()
            else:
                np.hide()


def make_marker(parent, color, height=16.0, size=1.6):
    """Полупрозрачный светящийся столб-маркер."""
    np = solid_box(parent, (size, size, height), (0.0, 0.0, 0.0), color, name="marker")
    np.setLightOff()
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setDepthWrite(False)
    np.setTwoSided(True)
    return np
