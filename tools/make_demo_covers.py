#!/usr/bin/env python3
"""Malt die erfundenen Cover der Demo: web/demo/cover/c0ffee00.jpg bis c0ffee09.jpg (braucht Pillow).

Kein Bild stammt von einem echten Album. Größe und Format wie die Cover, die das PC-Programm ans Board schickt.
"""
import colorsys
import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "web/demo/cover"
S = 640                                           # viermal so groß gemalt, danach verkleinert


def farbe(h, s, v):
    return tuple(int(255 * c) for c in colorsys.hsv_to_rgb(h % 1, s, v))


def male(i):
    h = i * 0.37 % 1
    img = Image.new("RGB", (S, S), farbe(h, .75, .28))
    d = ImageDraw.Draw(img)
    art = i % 5
    if art == 0:                                  # Ringe
        for k in range(9, 0, -1):
            r = k * 46
            d.ellipse((400 - r, 230 - r, 400 + r, 230 + r), fill=farbe(h + k * .012, .7, .25 + .08 * (k % 2) * 5))
    elif art == 1:                                # Sonne über Streifen
        d.ellipse((140, 90, 500, 450), fill=farbe(h + .1, .6, .95))
        for k in range(8):
            d.rectangle((0, 330 + k * 40, S, 330 + k * 40 + 10 + k * 3), fill=farbe(h, .8, .22))
    elif art == 2:                                # Balken wie ein Pegel
        for k in range(10):
            hoch = 120 + 380 * abs(math.sin(k * 1.3 + i))
            d.rectangle((30 + k * 60, S - hoch, 72 + k * 60, S), fill=farbe(h + k * .02, .65, .9))
    elif art == 3:                                # Dreiecke
        for k in range(6):
            d.polygon([(k * 130 - 120, S), (k * 130 + 40, 150 + 60 * (k % 3)), (k * 130 + 200, S)], fill=farbe(h + k * .03, .6, .45 + .09 * k))
    else:                                         # Punkte
        for y in range(8):
            for x in range(8):
                r = 10 + 26 * abs(math.sin((x + y) * .6 + i))
                d.ellipse((40 + x * 80 - r, 40 + y * 80 - r, 40 + x * 80 + r, 40 + y * 80 + r), fill=farbe(h + .45, .55, .9))
    return img.resize((160, 160), Image.LANCZOS)


OUT.mkdir(parents=True, exist_ok=True)
for n in range(10):
    male(n).save(OUT / f"c0ffee{n:02d}.jpg", quality=85, optimize=False, progressive=False)
print(f"{OUT}: 10 Cover")
