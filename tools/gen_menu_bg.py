"""Генерирует фон главного меню (закат, солнце, океан, город, пальмы) -> assets/menu_bg.png.
Запуск: python tools/gen_menu_bg.py   (нужны numpy и pillow: pip install numpy pillow)
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

W, H = 1920, 1080
SS = 2  # суперсэмплинг для силуэтов (сглаживание)


def ramp(stops, t):
    ts = [s[0] for s in stops]
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    return np.stack([np.interp(t, ts, cols[:, k]) for k in range(3)], axis=-1)


def base_image():
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    Y = (H - 1) - ys                      # y вверх
    hz = H * 0.34
    sun_c = (W * 0.66, hz + H * 0.27)
    sun_r = H * 0.24

    sky = [(0.0, (1.00, 0.62, 0.25)), (0.22, (0.98, 0.28, 0.55)),
           (0.55, (0.45, 0.08, 0.45)), (1.0, (0.07, 0.02, 0.20))]
    water = [(0.0, (0.40, 0.10, 0.42)), (0.4, (0.14, 0.06, 0.30)), (1.0, (0.03, 0.02, 0.12))]

    t_sky = np.clip((Y - hz) / (H - hz), 0, 1)
    img = ramp(sky, t_sky)

    d = np.hypot(xs - sun_c[0], Y - sun_c[1])
    halo = np.exp(-np.maximum(d - sun_r, 0) / (sun_r * 0.55)) * 0.55
    glow = np.where(d > sun_r, halo, 0.0)[..., None] * np.array([1.0, 0.35, 0.45], dtype=np.float32)
    img = img + glow

    # диск солнца с полосами
    k = (sun_c[1] - Y) / sun_r                      # -1 сверху ... +1 снизу
    g = np.clip((1 - k) / 2, 0, 1)[..., None]       # 1 сверху, 0 снизу
    sun_col = np.array([1.0, 0.25, 0.50]) * (1 - g) + np.array([1.0, 0.93, 0.38]) * g
    period = 30.0
    cut = (k > -0.1) & (((Y % period) / period) < np.clip((k + 0.1) / 1.1, 0, 1) * 0.75)
    in_sun = (d <= sun_r) & (~cut)
    img = np.where(in_sun[..., None], sun_col, img)

    # океан
    wt = np.clip((hz - Y) / hz, 0, 1)
    water_img = ramp(water, wt)
    half = W * (0.035 + 0.10 * wt)
    dx = np.abs(xs - sun_c[0])
    a = np.clip(1 - dx / np.maximum(half, 1), 0, 1) * (1 - wt) * 0.9
    band = np.where((np.floor(Y / (4.0 + wt * 10.0)) % 2) == 0, 1.0, 0.25)
    refl = (a * band)[..., None]
    water_img = water_img * (1 - refl) + np.array([1.0, 0.55, 0.35]) * refl
    img = np.where((Y < hz)[..., None], water_img, img)

    # виньетка
    vx, vy = xs / W - 0.5, ys / H - 0.5
    v = np.clip(1 - 0.9 * (vx * vx + vy * vy), 0, 1)[..., None]
    img = np.clip(img * v, 0, 1)
    return Image.fromarray((img * 255).astype(np.uint8), "RGB")


def bez(a, b, c, t):
    u = 1 - t
    return (u * u * a[0] + 2 * u * t * b[0] + t * t * c[0],
            u * u * a[1] + 2 * u * t * b[1] + t * t * c[1])


def stamp(draw, p, r, fill=255):
    draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=fill)


def line(draw, a, b, r):
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1])))
    for i in range(n + 1):
        t = i / n
        stamp(draw, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), r)


def palm(draw, base, top, bend, scale, rng):
    """Координаты в пикселях суперсэмплированной маски, y вниз."""
    s = scale * SS
    ctrl = ((base[0] + top[0]) / 2 + bend, (base[1] + top[1]) / 2)
    for i in range(0, 361):
        t = i / 360
        stamp(draw, bez(base, ctrl, top, t), (16 - 8.5 * t) * s * 0.9)
    for ang in (-20, 15, 45, 75, 105, 135, 165, 200):
        length = (190 + rng.random() * 70) * s
        rad = math.radians(ang)
        dx, dy = math.cos(rad), -math.sin(rad)
        end = (top[0] + dx * length, top[1] + dy * length + length * 0.45)
        c1 = (top[0] + dx * length * 0.55, top[1] + dy * length * 0.55 - length * 0.30)
        prev = None
        for i in range(0, 121):
            t = i / 120
            p = bez(top, c1, end, t)
            stamp(draw, p, (9 - 7.4 * t) * s * 0.9)
            if i % 5 == 0 and i > 10:
                q = bez(top, c1, end, min(1, t + 0.02))
                tx, ty = q[0] - p[0], q[1] - p[1]
                n = math.hypot(tx, ty) or 1
                px_, py_ = -ty / n, tx / n
                ll = (44 - 32 * t) * s
                for sgn in (1, -1):
                    e = (p[0] + sgn * px_ * ll, p[1] + sgn * py_ * ll + ll * 0.5)
                    line(draw, p, e, 2.4 * s * 0.9)


def silhouettes(img):
    rng = random.Random(7)
    big = (W * SS, H * SS)
    mask = Image.new("L", big, 0)
    d = ImageDraw.Draw(mask)
    hz_img = H - H * 0.34                  # y горизонта в координатах «вниз»
    # город
    x = 0
    lights = []
    while x < W:
        bw, bh = rng.randint(20, 60), rng.randint(16, 140)
        d.rectangle((x * SS, (hz_img - bh) * SS, (x + bw - 4) * SS, (hz_img + 4) * SS), fill=255)
        for _ in range(rng.randint(0, 5)):
            wx = x + rng.randint(2, max(3, bw - 8))
            wy = hz_img - rng.randint(6, max(7, bh - 6))
            lights.append((wx, wy))
        x += bw
    city = mask.resize((W, H), Image.LANCZOS)
    layer = Image.new("RGB", (W, H), (23, 8, 43))
    img.paste(layer, (0, 0), city)
    dd = ImageDraw.Draw(img)
    for wx, wy in lights:
        dd.rectangle((wx, wy, wx + 2, wy + 4), fill=(255, 190, 115))

    # пальмы
    pm = Image.new("L", big, 0)
    pd = ImageDraw.Draw(pm)
    palm(pd, (W * 0.97 * SS, (H + 20) * SS), (W * 0.86 * SS, H * 0.20 * SS), W * 0.05 * SS, 1.0, rng)
    palm(pd, (W * 0.78 * SS, (H + 20) * SS), (W * 0.74 * SS, H * 0.48 * SS), -W * 0.03 * SS, 0.75, rng)
    pm = pm.resize((W, H), Image.LANCZOS)
    img.paste(Image.new("RGB", (W, H), (10, 3, 20)), (0, 0), pm)
    return img


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "menu_bg.png")
    img = silhouettes(base_image())
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, optimize=True)
    print("saved", os.path.abspath(out))


if __name__ == "__main__":
    main()
