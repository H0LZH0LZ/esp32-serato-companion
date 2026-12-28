#!/usr/bin/env python3
"""Malt installer/icon.ico: Liste mit Abspielpfeil, wie das Zeichen der Projektseite (braucht Pillow)."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
img = Image.new("RGBA", (S, S))
d = ImageDraw.Draw(img)
u = S / 32
d.rounded_rectangle((0, 0, S - 1, S - 1), 6 * u, fill="#111111")
for y, x in ((10, 19), (16, 19), (22, 14)):
    d.rounded_rectangle((6 * u, (y - 1.6) * u, x * u, (y + 1.6) * u), 1.6 * u, fill="white")
d.polygon([(20.5 * u, 13.5 * u), (28 * u, 18.5 * u), (20.5 * u, 23.5 * u)], fill="white")
img.save(Path(__file__).parent / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
