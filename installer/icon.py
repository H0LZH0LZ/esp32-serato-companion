#!/usr/bin/env python3
"""Malt das gemeinsame Zeichen des Projekts, eine Liste mit Abspielpfeil (braucht Pillow):

  installer/icon.ico              EXE, Installer und Startmenü
  laptop/symbole/0.ico bis 4.ico  Symbol neben der Uhr, von dunkel bis hell: So pulsiert es.
  web/icon.png                    Startbildschirm am Handy
Im Browser-Tab steht dasselbe Zeichen als SVG, siehe web/playlist.html und web/project.html.
"""
from pathlib import Path

from PIL import Image, ImageDraw

FEIN = 8                        # so viel größer gemalt, für glatte Ecken


def male(n, hell=1.0, ecken=.19):
    """Ein Bild mit n Punkten Kantenlänge. Die Zeilen liegen auf ganzen Punkten, sonst sind sie bei 16 Punkten matschig."""
    s = Image.new("RGBA", (n * FEIN, n * FEIN))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle((0, 0, n * FEIN - 1, n * FEIN - 1), ecken * n * FEIN, fill="#111111")
    farbe = (round(75 + 180 * hell),) * 3 + (255,)
    dick, schritt, links = max(2, round(.11 * n)), max(4, round(.2 * n)), max(2, round(.16 * n))
    oben = (n - 2 * schritt - dick) // 2
    for i, breit in enumerate((.47, .36, .25)):
        y = oben + i * schritt
        d.rounded_rectangle((links * FEIN, y * FEIN, (links + round(breit * n)) * FEIN - 1, (y + dick) * FEIN - 1), .4 * dick * FEIN, fill=farbe)
    x, y, r = .61 * n, oben + 1.5 * schritt + dick / 2, .185 * n
    d.polygon([(x * FEIN, (y - r) * FEIN), ((x + 1.45 * r) * FEIN, y * FEIN), (x * FEIN, (y + r) * FEIN)], fill=farbe)
    return s.resize((n, n), Image.LANCZOS)


def ico(pfad, groessen, **wie):
    bilder = [male(n, **wie) for n in sorted(groessen, reverse=True)]
    bilder[0].save(pfad, sizes=[b.size for b in bilder], append_images=bilder[1:])


if __name__ == "__main__":
    hier = Path(__file__).parent
    ico(hier / "icon.ico", (16, 20, 24, 32, 40, 48, 64, 128, 256))
    for i in range(5):
        ico(hier.parent / f"laptop/symbole/{i}.ico", (16, 20, 24, 28, 32, 40, 48), hell=i / 4)
    male(192, ecken=0).convert("L").quantize(16).save(hier.parent / "web/icon.png", optimize=True)     # die Ecken rundet das Handy selbst
