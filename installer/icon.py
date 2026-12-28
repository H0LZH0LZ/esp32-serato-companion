#!/usr/bin/env python3
"""Malt das gemeinsame Zeichen des Projekts, eine Liste mit Abspielpfeil (braucht Pillow):

  installer/icon.ico              EXE, Installer und Startmenü
  laptop/symbole/0.ico bis 4.ico  Symbol neben der Uhr, durchsichtig, von schwach bis kräftig: So pulsiert es.
  laptop/symbole/hell-0.ico ...   dasselbe in Dunkel, für eine helle Taskleiste
  laptop/symbole/wartet.ico       solange Serato zu ist: grau, mit Pausezeichen statt Pfeil. Auch als hell-wartet.ico
  web/icon.png                    Startbildschirm am Handy
Im Browser-Tab steht dasselbe Zeichen als SVG, durchsichtig und je nach Windows hell oder dunkel, siehe web/playlist.html und web/project.html.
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


def taskleiste(n, stufe, helle_leiste=False, pause=False):
    """Ohne Hintergrund, etwa so groß und so kräftig wie das WLAN-Zeichen von Windows (Wunsch des Nutzers). stufe 0 bis 1."""
    s = Image.new("RGBA", (n * FEIN, n * FEIN))
    d = ImageDraw.Draw(s)
    farbe = (round(165 - 140 * stufe if helle_leiste else 100 + 155 * stufe),) * 3 + (255,)
    dick, schritt, rand = max(2, round(.11 * n)), round(.3 * n), max(1, round(.05 * n))
    oben, b = (n - 2 * schritt - dick) // 2, n - 2 * rand
    for i, breit in enumerate((b, round(.5 * b), round(.5 * b))):
        y = oben + i * schritt
        d.rounded_rectangle((rand * FEIN, y * FEIN, (rand + breit) * FEIN - 1, (y + dick) * FEIN - 1), .4 * dick * FEIN, fill=farbe)
    x, y0, y1 = rand + round(.62 * b), oben + schritt - round(.04 * n), oben + 2 * schritt + dick
    if pause:                   # zwei Balken auf ganzen Punkten, so hoch wie die beiden unteren Zeilen
        w = round(.13 * n)
        for links in (x, n - rand - w):
            d.rectangle((links * FEIN, (oben + schritt) * FEIN, (links + w) * FEIN - 1, y1 * FEIN - 1), fill=farbe)
        return s.resize((n, n), Image.LANCZOS)
    d.polygon([(x * FEIN, y0 * FEIN), ((n - rand) * FEIN - 1, (y0 + y1) / 2 * FEIN), (x * FEIN, y1 * FEIN)], fill=farbe)
    return s.resize((n, n), Image.LANCZOS)


def ico(pfad, groessen, male=male, **wie):
    bilder = [male(n, **wie) for n in sorted(groessen, reverse=True)]
    bilder[0].save(pfad, sizes=[b.size for b in bilder], append_images=bilder[1:])


if __name__ == "__main__":
    hier = Path(__file__).parent
    ico(hier / "icon.ico", (16, 20, 24, 32, 40, 48, 64, 128, 256))
    for vorn in ("", "hell-"):
        ico(hier.parent / f"laptop/symbole/{vorn}wartet.ico", (16, 20, 24, 28, 32, 40, 48), taskleiste, stufe=.3, helle_leiste=bool(vorn), pause=True)
        for i in range(5):
            ico(hier.parent / f"laptop/symbole/{vorn}{i}.ico", (16, 20, 24, 28, 32, 40, 48), taskleiste, stufe=i / 4, helle_leiste=bool(vorn))
    male(192, ecken=0).convert("L").quantize(16).save(hier.parent / "web/icon.png", optimize=True)     # die Ecken rundet das Handy selbst
