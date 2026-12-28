#!/usr/bin/env python3
"""Malt installer/icon.ico (Liste mit Abspielpfeil, wie das Zeichen der Projektseite) und die fünf Helligkeiten
für das pulsierende Symbol neben der Uhr, laptop/symbole/0.ico (dunkel) bis 4.ico (hell). Braucht Pillow."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
U = S / 32


def male(hell, rand=0):
    """hell 0..1, rand = wie viel größer das Zeichen in seinem Feld steht (für die winzigen Symbole neben der Uhr)"""
    img = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(img)
    grau = round(70 + 185 * hell)
    farbe = (grau, grau, grau, 255)
    p = lambda x, y: (S / 2 + (x * U - S / 2) * (1 + rand), S / 2 + (y * U - S / 2) * (1 + rand))
    d.rounded_rectangle((0, 0, S - 1, S - 1), 6 * U, fill="#111111")
    for y, x in ((10, 19), (16, 19), (22, 14)):
        d.rounded_rectangle((*p(6, y - 1.6), *p(x, y + 1.6)), 1.6 * U, fill=farbe)
    d.polygon([p(20.5, 13.5), p(28, 18.5), p(20.5, 23.5)], fill=farbe)
    return img


hier = Path(__file__).parent
male(1).save(hier / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
for i in range(5):
    male(i / 4, .15).save(hier.parent / f"laptop/symbole/{i}.ico", sizes=[(n, n) for n in (16, 20, 24, 28, 32, 40, 48)])
