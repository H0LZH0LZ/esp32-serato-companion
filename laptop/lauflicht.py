"""Lauflicht fuer den Pioneer DDJ-S1: eine Lichtwelle wandert quer ueber das Geraet, hin und zurueck.

Reine Logik: bild(t) sagt, welches Licht zum Zeitpunkt t an ist. Die Lage der Lichter (0 = links,
1 = rechts) ist am Produktbild abgemessen, die Befehle stehen in docs/DDJ-S1-Signale.md.
"""
_B = 2576                       # Breite des Produktbilds
_RECHTS = 1519                  # Abstand der beiden Decks darin
_DECK = [(135, 0x2A), (135, 0x2B), (135, 0x2C), (135, 0x2D), (135, 0x2E), (137, 0x2F), (135, 0x0C), (135, 0x0B), (230, 0x38),
         (295, 0x10), (377, 0x11), (480, 0x12), (711, 0x1B), (728, 0x40), (768, 0x1C), (768, 0x1D), (820, 0x35), (820, 0x1A)]
_MITTE = [(820, 0x90, 0x3D), (930, 0x94, 0x45), (968, 0x92, 0x40), (1005, 0x94, 0x46), (1118, 0x94, 0x54), (1208, 0xB4, 0x69),
          (1237, 0x94, 0x43), (1237, 0x94, 0x66), (1268, 0xB4, 0x6B), (1355, 0x94, 0x55), (1470, 0x94, 0x47), (1506, 0x93, 0x40),
          (1545, 0x94, 0x48), (1655, 0x91, 0x3D)]
LICHTER = ([(x / _B, 0x90, n) for x, n in _DECK] + [(x / _B, s, n) for x, s, n in _MITTE]
           + [((x + _RECHTS) / _B, 0x91, n) for x, n in _DECK])
STREIFEN = [(270 / _B, 690 / _B, 0xB0), (1790 / _B, 2205 / _B, 0xB1)]       # Nadelsuche, 0A mit 0 bis 10
BREIT = 0.09                    # halbe Breite der Welle


class Lauflicht:
    def __init__(self, dauer=1.8):
        self.dauer, self.jetzt = dauer, {}          # Sekunden fuer einen Weg; was gerade leuchtet

    def front(self, t):
        """Mitte der Welle; laeuft auf beiden Seiten etwas ueber den Rand hinaus."""
        p = t / self.dauer % 2
        return -BREIT + (p if p < 1 else 2 - p) * (1 + 2 * BREIT)

    def bild(self, t):
        f = self.front(t)
        an = {(s, n): 127 if abs(x - f) < BREIT else 0 for x, s, n in LICHTER}
        for x0, x1, s in STREIFEN:                  # fuellt sich nach rechts und leert sich nach links
            an[(s, 0x0A)] = max(0, min(10, round((f + BREIT / 2 - x0) / (x1 - x0) * 10))) if f < x1 + BREIT else 0
        return an

    def aenderungen(self, t):
        """Nur was sich seit dem letzten Mal geaendert hat: [(Status, Nummer, Wert)]."""
        neu = self.bild(t)
        diff = [(s, n, w) for (s, n), w in neu.items() if self.jetzt.get((s, n)) != w]
        self.jetzt = neu
        return diff
