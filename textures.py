"""Процедурные текстуры: асфальт с разметкой, фасады зданий, тротуар."""
import random

from panda3d.core import PNMImage, Texture


def _clamp(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def _to_texture(img, aniso=8):
    tex = Texture()
    tex.load(img)
    tex.setWrapU(Texture.WMRepeat)
    tex.setWrapV(Texture.WMRepeat)
    tex.setMinfilter(Texture.FTLinearMipmapLinear)
    tex.setMagfilter(Texture.FTLinear)
    tex.setAnisotropicDegree(aniso)
    return tex


def _blend(img, px, py, col, a):
    c = img.getXel(px, py)
    img.setXel(
        px, py,
        c[0] + (col[0] - c[0]) * a,
        c[1] + (col[1] - c[1]) * a,
        c[2] + (col[2] - c[2]) * a,
    )


def _rect_m(img, size, meters, x0, y0, x1, y1, col, a=1.0):
    """Прямоугольник в метрах, с «заворачиванием» через края тайла."""
    s = size / meters
    for ox in (-meters, 0.0, meters):
        for oy in (-meters, 0.0, meters):
            px0 = max(0, int((x0 + ox) * s))
            px1 = min(size, int((x1 + ox) * s) + 1)
            row0 = max(0, int(size - (y1 + oy) * s))
            row1 = min(size, int(size - (y0 + oy) * s) + 1)
            for py in range(row0, row1):
                for px in range(px0, px1):
                    _blend(img, px, py, col, a)


def asphalt_tile(size=512, meters=60.0):
    """Тайл 60x60 м. Центры дорог лежат на краях тайла (x=0 и y=0)."""
    rng = random.Random(1)
    img = PNMImage(size, size, 3)
    for y in range(size):
        for x in range(size):
            n = 0.19 + rng.uniform(-0.03, 0.03)
            img.setXel(x, y, n, n, n * 1.03)

    white = (0.80, 0.80, 0.78)
    yellow = (0.80, 0.64, 0.12)
    dark = (0.10, 0.10, 0.10)

    def road(axis_swap):
        def R(x0, y0, x1, y1, col, a=1.0):
            if axis_swap:
                x0, y0, x1, y1 = y0, x0, y1, x1
            _rect_m(img, size, meters, x0, y0, x1, y1, col, a)
        # колеи
        for lane in (-3.5, 3.5):
            R(lane - 0.9, 8, lane - 0.3, 52, dark, 0.35)
            R(lane + 0.3, 8, lane + 0.9, 52, dark, 0.35)
        # двойная сплошная жёлтая
        R(-0.30, 9, -0.18, 51, yellow)
        R(0.18, 9, 0.30, 51, yellow)
        # прерывистые белые, края
        for yy in range(10, 50, 6):
            R(-3.6, yy, -3.45, yy + 3, white)
            R(3.45, yy, 3.6, yy + 3, white)
        R(-6.6, 8, -6.45, 52, white)
        R(6.45, 8, 6.6, 52, white)
        # пешеходные переходы
        for y0 in (7.6, 49.4):
            xx = -6.0
            while xx < 6.0:
                R(xx, y0, xx + 0.6, y0 + 3.0, white, 0.85)
                xx += 1.2

    road(False)
    road(True)
    return _to_texture(img, 8)


def facade_tile(base, glass, trim, seed=0, size=256, cols=4, rows=4, inset=(0.18, 0.16)):
    """Тайл 16x14 м: 4 колонки окон x 4 этажа."""
    rng = random.Random(seed)
    img = PNMImage(size, size, 3)
    for y in range(size):
        for x in range(size):
            n = rng.uniform(-0.03, 0.03)
            img.setXel(x, y, _clamp(base[0] + n), _clamp(base[1] + n), _clamp(base[2] + n))
    cw, ch = size // cols, size // rows
    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            wx0, wx1 = x0 + int(cw * inset[0]), x0 + int(cw * (1 - inset[0]))
            wy0, wy1 = y0 + int(ch * inset[1]), y0 + int(ch * (1 - inset[1] - 0.04))
            for y in range(max(0, wy0 - 2), min(size, wy1 + 2)):
                for x in range(max(0, wx0 - 2), min(size, wx1 + 2)):
                    img.setXel(x, y, *trim)
            k = rng.uniform(0.75, 1.2)
            warm = rng.random() < 0.12
            mid = (wx0 + wx1) // 2
            for y in range(wy0, wy1):
                t = (y - wy0) / max(1, wy1 - wy0)
                shade = k * (1.0 - 0.4 * t)
                for x in range(wx0, wx1):
                    if abs(x - mid) <= 1:
                        img.setXel(x, y, *trim)
                        continue
                    if warm:
                        img.setXel(x, y, _clamp(0.55 * shade), _clamp(0.48 * shade), _clamp(0.32 * shade))
                    else:
                        img.setXel(x, y, _clamp(glass[0] * shade), _clamp(glass[1] * shade), _clamp(glass[2] * shade))
            for x in range(max(0, wx0 - 3), min(size, wx1 + 3)):
                for y in range(max(0, wy1 + 2), min(size, wy1 + 5)):
                    img.setXel(x, y, _clamp(base[0] * 1.15), _clamp(base[1] * 1.15), _clamp(base[2] * 1.15))
    return _to_texture(img, 8)


def sidewalk_tile(size=64):
    rng = random.Random(3)
    img = PNMImage(size, size, 3)
    for y in range(size):
        for x in range(size):
            n = 0.56 + rng.uniform(-0.025, 0.025)
            if x == 0 or y == 0:
                n -= 0.10
            img.setXel(x, y, n, n, n * 0.98)
    return _to_texture(img, 4)


def facade_glow_tile(seed=0, size=256, cols=4, rows=4, inset=(0.18, 0.16), density=0.35):
    """Карта свечения для ночи: чёрная, светятся только случайные окна. Раскладка окон как в facade_tile."""
    rng = random.Random(seed + 1000)
    img = PNMImage(size, size, 3)
    img.fill(0.0, 0.0, 0.0)
    cw, ch = size // cols, size // rows
    for r in range(rows):
        for c in range(cols):
            if rng.random() > density:
                continue
            x0, y0 = c * cw, r * ch
            wx0, wx1 = x0 + int(cw * inset[0]), x0 + int(cw * (1 - inset[0]))
            wy0, wy1 = y0 + int(ch * inset[1]), y0 + int(ch * (1 - inset[1] - 0.04))
            k = rng.uniform(0.7, 1.0)
            col = (1.0 * k, 0.78 * k, 0.45 * k) if rng.random() < 0.8 else (0.55 * k, 0.75 * k, 1.0 * k)
            for y in range(max(0, wy0), min(size, wy1)):
                for x in range(max(0, wx0), min(size, wx1)):
                    img.setXel(x, y, col[0], col[1], col[2])
    return _to_texture(img, 4)
