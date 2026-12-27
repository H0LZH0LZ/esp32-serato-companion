"""Trackende-Warnung mit einem gemalten Serato-Fenster (1920 x 1080), ohne Bildschirm und Controller."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import trackende as t  # noqa: E402

B, H = 1920, 1080
GRAU, SCHWARZ, WEISS, RING = (b"\x26\x26\x26\0", b"\0\0\0\0", b"\xff\xff\xff\0", b"\x98\x98\x98\0")
LEISTE = {0: 87, 1: 368}
X0, X1 = 632, 1287


class Serato:
    """Malt nur, was das Programm liest."""

    def __init__(self):
        self.ort, self.weiss, self.sichtbar, self.verdeckt, self.kaputt = [None, None], [False, False], True, False, False
        self.gelesen, self.bilder = 0, {}

    def lage(self):
        return (0, 0, B, H) if self.sichtbar else None

    def frei(self, x, y):
        return not self.verdeckt

    def zeilen(self, x, y, breite, hoehe):
        self.gelesen += breite * hoehe
        if breite < 300:
            return self.jogwheel(0 if x < B // 2 else 1, breite)
        return [self.zeile(y + k) for k in range(hoehe)]

    def zeile(self, y):
        z = bytearray(GRAU * B)
        if 45 <= y <= 385:
            z[X0 * 4:X1 * 4] = SCHWARZ * (X1 - X0)
        for i, oben in LEISTE.items():
            k = y - oben
            if self.ort[i] is not None and 0 <= k < 11:
                m, halb = round(X0 + self.ort[i] * (X1 - X0)), (11 - k) // 2
                z[(m - halb) * 4:(m + halb + 1) * 4] = WEISS * (2 * halb + 1)
        return bytes(z)

    def jogwheel(self, i, n):
        k = (self.weiss[i], self.kaputt, n)
        if k not in self.bilder:
            self.bilder[k] = self.male_jogwheel(i, n)
        return self.bilder[k]

    def male_jogwheel(self, i, n):
        m, zeilen = (n - 1) / 2, []
        for y in range(n):
            z = b""
            for x in range(n):
                r = math.hypot(x - m, y - m) / m
                z += GRAU if r > 1 else WEISS if r < 0.86 or self.weiss[i] else RING
            zeilen.append(z)
        return [b"\x10\x80\xf0\0" * n] * n if self.kaputt else zeilen


class Streifen:
    def __init__(self):
        self.log = []

    def setze(self, deck, stufe):
        self.log.append((deck, stufe))
        return True


class TrackendeTest(unittest.TestCase):
    def setUp(self):
        self.s, self.st = Serato(), Streifen()
        self.laenge = [200, 0]
        self.w = t.Warnung(lambda: self.laenge, 20, self.s, self.st)

    def spiele(self, von, bis, blinkt=lambda rest: False, tempo=1.0, deck=0):
        """Laesst den Song von..bis (Sekunden) laufen und liefert die gesendeten Stufen."""
        self.st.log.clear()
        zeit = getattr(self, "zeit", 100.0)
        pos = von
        while pos < bis:
            self.s.ort[deck] = pos / 200
            self.s.weiss[deck] = blinkt(200 - pos)
            nah = self.w.schritt(zeit)
            dt = 0.06 if nah else 1
            zeit += dt
            pos += dt * tempo
        self.zeit = zeit
        return list(self.st.log)

    def test_marke_finden(self):
        for f in (0.0, 0.25, 0.5, 0.97, 1.0):
            self.s.ort = [f, 1 - f]
            g = t.suche_leisten(self.s.zeilen(0, 0, B, H * 2 // 5))
            self.assertEqual([(l.x0, l.x1) for _, l in g], [(X0, X1)] * 2, f)
            self.assertAlmostEqual(t.anteil(self.s.zeile(g[0][1].y), g[0][1]), f, delta=0.003)
            self.assertAlmostEqual(t.anteil(self.s.zeile(g[1][1].y), g[1][1]), 1 - f, delta=0.003)

    def test_mitten_im_song_still(self):
        self.assertEqual(self.spiele(20, 170), [])

    def test_folgt_dem_rahmen_in_serato(self):
        blitz = lambda rest: rest <= 20 and rest % 0.8 < 0.2
        log = self.spiele(170, 199, blitz)
        self.assertEqual({d for d, _ in log}, {0})
        stufen = [x for _, x in log]
        self.assertTrue(all(a != b for a, b in zip(stufen, stufen[1:])))
        self.assertAlmostEqual(stufen.count(10), 19 / 0.8, delta=3)     # jeder Blitz genau einmal

    def test_ohne_warnung_in_serato_eigener_takt(self):
        self.assertEqual(self.spiele(170, 180), [])
        self.assertGreater(len(self.spiele(180, 198)), 30)

    def test_rahmen_nicht_lesbar(self):
        self.s.kaputt = True
        self.assertGreater(len(self.spiele(170, 198)), 40)

    def test_pause_und_zurueckspringen(self):
        self.spiele(170, 190)
        self.st.log.clear()
        for _ in range(60):                             # steht still
            self.zeit += 0.06
            self.w.schritt(self.zeit)
        self.assertEqual(self.st.log[-1], (0, 10))      # richtige Anzeige bleibt stehen
        n = len(self.st.log)
        self.w.schritt(self.zeit + 1)
        self.assertEqual(len(self.st.log), n)
        self.zeit += 2
        self.spiele(50, 52)
        self.assertEqual(self.spiele(52, 90), [])

    def test_sprung_in_die_mitte_zeigt_sofort_die_position(self):
        blitz = lambda rest: rest <= 20 and rest % 0.8 < 0.2
        for ende in (189.0, 189.1, 189.3, 189.5, 189.7):        # in jedem Moment des Blitzens
            self.spiele(170, ende, blitz)
            start = self.zeit
            self.st.log.clear()
            self.s.ort[0], self.s.weiss[0] = 0.45, False
            while not self.st.log or self.st.log[-1][1] == 0:
                self.zeit += 0.06
                self.w.schritt(self.zeit)
                self.assertLess(self.zeit - start, 0.3)
            self.assertEqual(self.st.log[-1], (0, 5))
            self.zeit += 2

    def test_verdeckt_mitten_im_blitzen(self):
        self.spiele(170, 189, lambda rest: rest <= 20 and rest % 0.8 < 0.2)
        self.s.verdeckt = True
        self.zeit += 0.5
        self.w.schritt(self.zeit)
        self.assertEqual(self.st.log[-1], (0, 10))

    def test_nicht_sichtbar(self):
        self.s.sichtbar = False
        self.assertEqual(self.spiele(170, 199), [])
        self.assertIn("nicht sichtbar", self.w.stand)
        self.s.sichtbar, self.s.verdeckt = True, True
        self.assertEqual(self.spiele(170, 199), [])

    def test_rechtes_deck(self):
        self.laenge = [200, 200]
        self.s.ort[0] = 0.1
        log = self.spiele(170, 199, lambda r: r <= 20 and r % 0.8 < 0.2, deck=1)
        self.assertEqual({d for d, _ in log}, {1})

    def test_liest_wenig(self):
        self.spiele(20, 40)
        self.s.gelesen = 0
        self.spiele(40, 60)
        self.assertLess(self.s.gelesen, 25 * B)         # eine Zeile je Sekunde


if __name__ == "__main__":
    unittest.main()
