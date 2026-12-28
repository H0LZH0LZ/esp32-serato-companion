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
        self.ruhe, self.dreht, self.zeiger, self.blicke = False, 1, 0, 0

    def lage(self):
        return (0, 0, B, H) if self.sichtbar else None

    def frei(self, x, y):
        return not self.verdeckt

    def minimiert(self):
        return not self.sichtbar

    def ungestoert(self):
        return self.ruhe

    def blick(self, lesen):
        """Aufblenden: Serato zeigt erst zweimal das alte Bild, dann das richtige."""
        self.blicke += 1
        self.sichtbar, echt = True, (self.ort, self.zeiger)
        for k in range(12):
            if k < 2:
                self.ort, self.zeiger = [0.1, 0.1], 0
            else:
                self.ort, self.zeiger = echt[0], echt[1] + k * self.dreht
            e = lesen()
            if e:
                break
        self.sichtbar, (self.ort, self.zeiger) = False, echt
        return e

    def abmalen(self, breite, hoehe):
        self.zeiger += self.dreht
        return self.ganz(hoehe * 2 // 5)

    def ganz(self, hoehe):
        """Ganzes oberes Feld mit beiden Jogwheels; der Zeiger ist ein einzelner wandernder Punkt."""
        z = [bytearray(self.zeile(y)) for y in range(hoehe)]
        for i, mx in ((0, 464), (1, 1456)):
            for k, reihe in enumerate(self.jogwheel(i, 181)):
                z[264 - 90 + k][(mx - 90) * 4:(mx + 91) * 4] = reihe
            z[264][(mx + self.zeiger % 40) * 4:(mx + self.zeiger % 40 + 1) * 4] = SCHWARZ
        return [bytes(q) for q in z]

    def zeilen(self, x, y, breite, hoehe):
        self.gelesen += breite * hoehe
        if breite < 300:
            return self.jogwheel(0 if x < B // 2 else 1, breite)
        if hoehe == H * 2 // 5 and self.ruhe:
            return self.ganz(hoehe)
        return [self.zeile(y + k) for k in range(hoehe)]

    def zeile(self, y):
        k = (y, *(self.ort[i] if self.ort[i] is not None and o <= y < o + 11 else None for i, o in LEISTE.items()))
        if k not in self.bilder:
            self.bilder[k] = self.male_zeile(y)
        return self.bilder[k]

    def male_zeile(self, y):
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
        self.log, self.licht = [], []

    def sende(self, *x):
        self.licht.append(x)

    def setze(self, deck, stufe):
        self.log.append((deck, stufe))
        return True


class Controller:
    weckte = None

    def __init__(self):
        self.post, self.beruehrt, self.cf_rev, self.cues = [], 0.0, False, [[], []]

    def signale(self, zeit):
        alles, self.post = self.post, []
        return [(*x, zeit)[:4] for x in alles]


class TrackendeTest(unittest.TestCase):
    def setUp(self):
        self.s, self.st = Serato(), Streifen()
        self.laenge, self.c, self.lied, self.gespielt = [200, 0], Controller(), [1, 2], True
        self.w = t.Warnung(lambda: [(k, l, self.gespielt) if l else None for k, l in zip(self.lied, self.laenge)],
                           20, self.s, self.st, self.c)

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

    def test_ring_blitzt_mit(self):
        self.spiele(170, 199, lambda rest: rest <= 20 and rest % 0.8 < 0.2)
        ring = [x for x in self.st.licht if x[:2] == (0xB0, 0x39)]
        self.assertEqual({w for _, _, w in ring}, {0, 127})
        self.assertEqual(ring[-1][2] if self.w.ring_an[0] else ring[-1], 127 if self.w.ring_an[0] else (0xB0, 0x39, 0))
        aus = sum(a[2] == 127 and b[2] == 0 for a, b in zip(ring, ring[1:]))
        self.assertAlmostEqual(aus, 19 / 0.8, delta=3)
        self.w._loslassen(0)
        self.st.licht.clear()
        self.w.ring = False
        self.spiele(170, 199, lambda rest: rest <= 20 and rest % 0.8 < 0.2)
        self.assertEqual(self.st.licht, [])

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
        self.s.sichtbar = False
        log = self.warte(16)
        self.assertGreater(len(log), 20)                # blinkt weiter bis zum Ende
        self.assertAlmostEqual(log[-1][0], 11, delta=1.5)
        self.assertEqual(log[-1][1], 10)                # und bleibt nicht dunkel

    def test_nicht_sichtbar(self):
        """Song lief schon beim Programmstart, Serato war nie zu sehen: alle 20 s um einen Blick bitten."""
        self.zeit, self.s.sichtbar = 100.0, False
        log = self.warte(39)
        self.assertEqual([x for _, x in log], [0, 10] * 6)      # zweimal drei Blinker, endet hell
        self.assertAlmostEqual(log[6][0] - log[0][0], 20, delta=1.5)
        self.assertIn("öffnen", self.w.stand)
        self.s.sichtbar = True                          # einmal kurz geoeffnet ...
        self.spiele(130, 134)
        self.s.sichtbar = False                         # ... ab da zaehlt das Programm selbst
        log = self.warte(70)
        self.assertAlmostEqual(log[0][0], 46, delta=2)
        self.assertEqual(log[-1][1], 10)

    def test_nie_gesehen_aber_nadelsuche(self):
        self.zeit, self.s.sichtbar = 100.0, False
        self.c.post = [(0, t.NADEL, 100)]               # sagt die Position genau, 42 s vor dem Ende
        self.assertAlmostEqual(self.warte(50)[0][0], 22.5, delta=2)

    def test_lauflicht_in_der_pause(self):
        self.w = t.Warnung(lambda: [(1, 200, True), None], 20, self.s, self.st, self.c, pause=3)
        self.spiele(60, 90)
        self.assertEqual(self.st.licht, [])
        self.dreht, start = 0, self.zeit                # Song steht
        while self.zeit < start + 179:
            self.w.schritt(self.zeit)
            self.zeit += 1
        self.assertEqual(self.st.licht, [])
        for _ in range(200):
            self.w.schritt(self.zeit)
            self.zeit += 0.05
        self.assertGreater(len(self.st.licht), 60)
        self.assertIsNotNone(self.w.licht)
        self.c.beruehrt = self.zeit                     # jemand fasst den Controller an: sofort aus
        self.w.schritt(self.zeit)
        self.assertIsNone(self.w.licht)
        an = {}
        for status, nummer, wert in self.st.licht:
            an[status, nummer] = wert
        # nichts bleibt haengen; PLAY und CUE auf dem Deck mit Song schaltet Serato selbst
        self.assertEqual({k for k, w in an.items() if w}, {(0x90, 0x0B), (0x90, 0x0C), (0xB0, 0x39), (0xB0, 0x0A)})
        self.assertIn(an[0xB0, 0x39], range(1, 49))     # Ring wieder wie von Serato, rechts ohne Song dunkel
        self.assertEqual((an[0xB0, 0x0A], an[0xB1, 0x0A]), (5, 0))
        n = len(self.st.licht)
        self.st.log.clear()
        self.spiele(90, 95)                             # Serato meldet nur neue Zehntel: das Programm fuehrt nach
        self.assertIn((0, 5), self.st.log)
        self.spiele(95, 120)
        self.assertEqual(self.st.log[-1], (0, 6 if (0, 6) in self.st.log else 5))
        self.assertEqual(len(self.st.licht), n)

    def test_lauflicht_kurz_nach_dem_hochfahren(self):
        """Die Laufzeit des Rechners darf keine Rolle spielen: schritt() rechnet nur mit der uebergebenen Zeit."""
        from unittest import mock
        for uhr in (5.0, 1e6):
            with self.subTest(uhr=uhr), mock.patch.object(t.time, "monotonic", return_value=uhr):
                self.setUp()
                self.__dict__.pop("zeit", None)
                self.test_lauflicht_in_der_pause()

    def test_lauflicht_wie_im_original(self):
        import lauflicht
        l = lauflicht.Lauflicht(1)
        an = lambda t, status, nummern: [l.bild(t)[status, n] > 0 for n in nummern]
        cues = (0x2A, 0x2B, 0x2C, 0x2D, 0x2E)
        self.assertEqual(an(0.10, 0x90, cues), [True, True, True, False, False])        # links einzeln von oben
        self.assertEqual(an(0.50, 0x90, cues), [True] * 5)
        self.assertEqual(an(0.56, 0x90, cues), [False] * 5)                             # gemeinsam aus
        self.assertEqual(an(1.60, 0x91, cues), [False] * 5)
        self.assertEqual(an(1.62, 0x91, cues), [True] * 5)                              # rechts alle auf einmal
        self.assertEqual([l.bild(3.0)[0xB0 | d, 0x0A] for d in (0, 1)], [10, 10])
        ring = [l.bild(x / 100)[0xB0, 0x39] for x in range(41, 108)]
        self.assertEqual(set(ring), {127})
        punkt = [l.bild(x / 100)[0xB0, 0x0A] for x in range(41, 108)]
        self.assertEqual((punkt[0], punkt[-1], punkt == sorted(punkt)), (21, 30, True))
        zurueck = lauflicht.RUNDE + lauflicht.WEG
        self.assertEqual(an(zurueck - 0.10, 0x90, cues), an(0.10, 0x90, cues))          # Rueckweg rueckwaerts
        self.assertEqual(sum(l.bild(lauflicht.RUNDE - 0.05).values()), 0)
        gesehen = {k for x in range(340) for k, w in l.bild(x / 100).items() if w}
        self.assertEqual(gesehen, set(l.bild(0)))                                       # jedes Licht kommt vor

    def test_lebenszeichen(self):
        an = lambda x, gearbeitet=None, rev=False: t.lebenszeichen(x, x if gearbeitet is None else gearbeitet, rev)
        wechsel = [an(x / 100) for x in range(1400)]
        self.assertEqual(sum(a != b for a, b in zip(wechsel, wechsel[1:])), 10)     # normaler Betrieb: 5 Mal in 14 s
        self.assertFalse(an(100, gearbeitet=93))        # Programm haengt: kein Zeichen
        self.assertFalse(an(0, gearbeitet=float("-inf")))
        self.assertTrue(an(0, rev=True))                # Schalter umgelegt: Licht bleibt an
        c = t.Controller()
        folge = []
        for signal in (0x0165B4, 0x7F0B90, 0x0065B4):   # Schalter an, andere Taste, Schalter aus
            c._empfang(None, 0x3C3, None, signal, 0)
            folge.append(c.cf_rev)
        self.assertEqual(folge, [True, True, False])    # der Schalter hat Vorrang, bis er zurueckgelegt wird

    def test_beide_decks_gleich(self):
        import lauflicht
        l = lauflicht.StandbyTastenAn()
        for x in range(0, 9000, 3):
            b = l.bild(x / 1000)
            for (s, n), w in b.items():
                self.assertEqual(w, b.get((s ^ 1, n), w))                    # rechts zeigt im selben Moment dasselbe wie links

    def test_pfeile_zeigen_die_richtung(self):
        import lauflicht
        l = lauflicht.StandbyTastenAn()
        for x in range(0, 16800, 10):
            b, spaeter = l.bild(x / 1000), l.bild(x / 1000 + 0.7)
            self.assertNotEqual(b[0x90, 0x1C], b[0x90, 0x1D])       # immer genau einer
            if b[0x90, 0x1D] == spaeter[0x90, 0x1D]:
                runter = b[0x90, 0x1D] > 0
                self.assertEqual(spaeter[0xB0, 0x0A] > b[0xB0, 0x0A], runter, x)

    def test_kopfhoerer_cue_doppelt_so_schnell(self):
        import lauflicht
        l = lauflicht.StandbyTastenAn()
        bilder = [l.bild(x / 1000) for x in range(0, 5600)]
        an = lambda *k: [i for i in range(1, 5600) if bilder[i][k] and not bilder[i - 1][k]]
        self.assertEqual((len(an(0x94, 0x54)), len(an(0x90, 0x2C))), (4, 2))    # alle 1,4 s und alle 2,8 s
        self.assertTrue(all(b[0x94, 0x54] == b[0x94, 0x55] for b in bilder))
        for start in an(0x90, 0x2C):                                      # in der Mitte von Hot Cue 3 leuchten beide
            self.assertTrue(bilder[start + 490][0x94, 0x54])

    def test_hot_cues_laufen_gleichmaessig(self):
        import lauflicht
        l = lauflicht.StandbyTastenAn()
        bild = lambda x: tuple(n + 1 for n in range(5) if l.bild(x / 1000)[0x90, 0x2A + n])
        folge = []                                      # [Tasten, Dauer in ms]
        for x in range(28000, 33600):
            if folge and folge[-1][0] == bild(x):
                folge[-1][1] += 1
            else:
                folge.append([bild(x), 1])
        allein = [d for tasten, d in folge if len(tasten) == 1 and tasten[0] in (2, 3, 4)]
        self.assertEqual(len(allein), 6)                # hin und zurueck
        self.assertLessEqual(max(allein) - min(allein), 2)

    def test_standby_laesst_andere_lichter_in_ruhe(self):
        # Serato meldet Loops, SYNC, VINYL, Effekte ... danach nicht neu, also duerfen sie gar nicht erst ausgehen
        erlaubt = {(0x90 | d, n) for d in (0, 1) for n in (0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x0B, 0x0C, 0x1C, 0x1D)} \
            | {(0xB0 | d, n) for d in (0, 1) for n in (0x0A, 0x39)} | {(0x94, 0x54), (0x94, 0x55), t.CF_REV}
        w = t.Warnung(lambda: [(1, 200, True), None], 20, self.s, self.st, self.c, pause=3, cues=lambda i: {1, 4})
        w.pause.sofort = 100
        for x in range(100, 130):
            w.schritt(x)
        self.c.cues[0] += [(5, True), (4, False)]       # seit dem Laden gesetzt und geloescht
        self.c.beruehrt = 131
        w.schritt(131)
        self.assertEqual({x[:2] for x in self.st.licht}, erlaubt)
        ende = {(s, n): x for s, n, x in self.st.licht}
        self.assertEqual([n for n in range(1, 6) if ende[0x90, 0x29 + n]], [1, 5])
        self.assertEqual([n for n in range(1, 6) if ende[0x91, 0x29 + n]], [])      # leeres Deck: dunkel
        w.songs = lambda: [(2, 200, False), None]
        w.schritt(140)
        self.assertEqual(self.c.cues[0], [])            # neuer Song: von vorn

    def test_fader(self):
        c = t.Controller()
        auf = lambda *signale: ([c._empfang(None, 0x3C3, None, x, 0) for x in signale], [c.offen_fuer(0), c.offen_fuer(1)])[1]
        self.assertEqual(auf(), [True, True])                       # noch nichts bewegt
        self.assertEqual(auf(0x000AB4), [True, False])              # Crossfader ganz links
        self.assertEqual(auf(0x400AB4), [True, True])
        self.assertEqual(auf(0x7F0AB4), [False, True])
        self.assertEqual(auf(0x0165B4), [True, False])              # C.F. REV dreht um
        self.assertEqual(auf(0x0065B4, 0x400AB4, 0x0008B4), [False, True])      # Kanalfader links zu

    def test_meldet_was_laeuft(self):
        gemeldet = []
        self.c.offen_fuer = lambda deck: True
        self.w.hoeren = gemeldet.append
        self.spiele(60, 70)
        self.assertEqual(gemeldet[-1][0][:3], (1, True, True))
        self.assertAlmostEqual(gemeldet[-1][0][3], 70, delta=1.5)       # auch die Stelle im Song
        self.dreht = 0
        for _ in range(60):
            self.w.schritt(self.zeit)
            self.zeit += 0.1
        self.assertEqual((gemeldet[-1][0][:3], gemeldet[-1][1][:3]), ((1, False, True), (None, False, True)))

    def test_hot_cue_tasten(self):
        c = t.Controller()
        for x in (0x7F2A90, 0x002A90, 0x7F6A91, 0x7F3690):      # Hot Cue 1 links, loslassen, SHIFT + 5 rechts, Teller
            c._empfang(None, 0x3C3, None, x, 0)
        self.assertEqual(c.cues, [[(1, True)], [(5, False)]])

    def test_hot_cues_aus_datei(self):
        import base64
        import hotcues
        cue = lambda n: b"CUE\0" + (13).to_bytes(4, "big") + bytes([0, n]) + bytes(11)
        innen = b"\x01\x01" + b"COLOR\0" + (4).to_bytes(4, "big") + bytes(4) + cue(0) + cue(3) + b"\0"
        innen = b"Serato Markers2\0\x01\x01" + base64.b64encode(innen).rstrip(b"=") + bytes(20)
        self.assertEqual(hotcues.lies(b"ID3...GEOB...\0" + innen), {1, 4})
        aussen = base64.b64encode(b"application/octet-stream\0\0" + innen).rstrip(b"=")
        self.assertEqual(hotcues.lies(b"fLaC...SERATO_MARKERS_V2=" + aussen + b"\0\0"), {1, 4})
        self.assertIsNone(hotcues.lies(b"nur Musik"))
        self.assertIsNone(hotcues.aus_datei("gibt es nicht"))

    def test_ringwert(self):
        self.assertEqual([t.ringwert(x) for x in (0, 0.45, 0.9, 1.79, 1.81)], [1, 13, 25, 48, 1])

    def test_ring_nach_anhalten_am_trackende(self):
        self.spiele(170, 185)                           # blitzt schon
        self.dreht = 0
        for _ in range(80):
            self.w.schritt(self.zeit)
            self.zeit += 0.1
        ring = [w for s, n, w in self.st.licht if (s, n) == (0xB0, 0x39)]
        self.assertIn(127, ring)
        self.assertIn(ring[-1], range(1, 49))

    def test_cf_rev_genau_mit_kopfhoerer_cue(self):
        w = t.Warnung(lambda: [None, None], 20, self.s, self.st, self.c, pause=3)
        w.pause.sofort = 100
        stand, wechsel = {}, 0
        for x in range(1200):
            self.st.licht.clear()
            w.schritt(100 + x / 100)
            alt = stand.get(t.CF_REV)
            stand.update({(s, n): v for s, n, v in self.st.licht})
            self.assertEqual({stand[t.CF_REV]}, {stand[k] for k in t.KOPFHOERER}, x)
            wechsel += alt is not None and alt != stand[t.CF_REV]
        self.assertGreater(wechsel, 14)                 # alle 1,4 s an und wieder aus
        self.c.cf_rev = True                            # Schalter umgelegt: durchgehend an
        for x in range(200):
            self.st.licht.clear()
            w.schritt(112 + x / 100)
            self.assertIn((*t.CF_REV, 127), self.st.licht)

    def test_aufwecken_gibt_sofort_frei(self):
        for taste in ((0x90, 0x7F), *t.KOPFHOERER):
            with self.subTest(taste=taste):
                self.setUp()
                w = t.Warnung(lambda: [(1, 200, False), None], 20, self.s, self.st, self.c, pause=3, cues=lambda i: {2})
                w.pause.sofort = 100
                x = 100
                while not (w.licht and w.licht.jetzt[t.KOPFHOERER[0]]):
                    w.schritt(x)
                    x += 0.01
                self.c.beruehrt, self.c.weckte = x, taste
                gehalten = []
                w.licht.halten(lambda *a: gehalten.append(a), geweckt=w._geweckt)
                self.assertEqual(gehalten, [])          # nach der Beruehrung kein Standby-Licht mehr
                beim_messen = []
                w.songs = lambda: beim_messen.append(w.licht) or [(1, 200, False), None]
                self.st.licht.clear()
                w.marke_ab = 0
                w.schritt(x + 0.01)
                self.assertEqual(beim_messen, [None])   # frei, bevor irgendetwas anderes Zeit braucht
                gesendet = {(s, n): v for s, n, v in self.st.licht}
                for k in t.KOPFHOERER:                  # die gedrueckte Taste schaltet Serato selbst
                    self.assertEqual(gesendet.get(k), None if k == taste else 0)
                self.assertEqual(gesendet[0x90, 0x2B], 127)     # Hot Cue 2 des geladenen Songs ist wieder da
                self.assertFalse(gesendet.get((0x90, 0x1C)) or gesendet.get((0x90, 0x1D)))
                self.st.licht.clear()
                for k in range(200):                    # danach mischt sich das Programm nicht mehr ein
                    w.schritt(x + 1 + k / 10)
                self.assertEqual(self.st.licht, [])
                w.schritt(x + 200)
                self.assertIsNotNone(w.licht)           # nach drei Minuten Ruhe wieder Standby

    def test_aufwecken_wartet_auf_nichts(self):
        import threading, time
        gelesen, lesen = [], threading.Event()

        def cues(i):                                    # langsames Laufwerk
            time.sleep(0.2)
            gelesen.append(i)
            return {2}

        def songs():                                    # Lesen haengt, wie beim Bild von Serato
            if lesen.is_set():
                time.sleep(0.6)
            return [(1, 200, False), None]
        c = t.Controller()
        c.signale = lambda x: ()                        # kein echtes Geraet oeffnen
        w = t.Warnung(songs, 20, self.s, self.st, c, pause=3, cues=cues)
        w.pause.sofort = time.monotonic()
        w.starten()
        try:
            ende = time.monotonic() + 5
            while not w.vorrat[0] and time.monotonic() < ende:
                time.sleep(0.02)
            lesen.set()
            time.sleep(0.3)                             # _lauf steckt jetzt im Lesen
            self.assertIsNotNone(w.licht)
            self.st.licht.clear()
            start = time.perf_counter()
            c._empfang(None, 0x3C3, None, 0x4007B0, 0)  # ein Regler
            while w.licht and time.perf_counter() - start < 2:
                time.sleep(0.001)
            self.assertLess(time.perf_counter() - start, 0.1)
            self.assertEqual(gelesen, [0])              # nicht noch einmal aus der Datei
            self.assertIn((0x90, 0x2B, 127), self.st.licht)
            time.sleep(0.8)
            self.assertIsNone(w.licht)                  # der alte Durchgang schaltet nichts wieder ein
            self.assertFalse([x for x in self.st.licht if x[:2] in t.KOPFHOERER and x[2]])
        finally:
            w.beenden()

    def test_ende_laesst_kein_licht_stehen(self):
        w = t.Warnung(lambda: [None, None], 20, self.s, self.st, self.c, pause=3)
        w.pause.sofort = 100
        for x in range(100, 105):
            w.schritt(x)
        self.st.sende(*t.CF_REV, 127)
        an = lambda: {(s, n) for (s, n), x in {(s, n): x for s, n, x in self.st.licht}.items() if x}
        self.assertGreater(len(an()), 5)
        w.beenden()
        self.assertEqual(an(), set())
        t.Warnung(lambda: [None, None]).beenden()       # nie gestartet: nichts zu tun

    def test_standby_von_hand(self):
        import lauflicht
        p = lauflicht.Pause(3)
        self.assertFalse(p.zeigen(100, False, 99))
        p.sofort = 101
        self.assertTrue(p.zeigen(101, False, 99))       # sofort, auch kurz nach einer Beruehrung
        self.assertTrue(p.zeigen(110, False, 99))
        self.assertFalse(p.zeigen(111, False, 110.5))   # Beruehrung beendet es, danach wieder 3 Minuten
        self.assertFalse(p.zeigen(200, False, 110.5))
        self.assertTrue(p.zeigen(291, False, 110.5))
        p.sofort = 300
        self.assertFalse(p.zeigen(300, True, 0))        # nie, waehrend ein Song laeuft
        self.assertFalse(p.zeigen(301, False, 0))
        import waechter
        a, b = waechter.Klingel("serato-companion-test"), waechter.Klingel("serato-companion-test")
        self.assertFalse(b.klingeln())
        a.anlegen()
        self.assertFalse(a.geklingelt())
        self.assertTrue(b.klingeln())
        self.assertEqual([a.geklingelt(), a.geklingelt()], [True, False])

    def test_standby_trotz_song_am_ende(self):
        for ende in (190, 199.9):                       # kurz vor Schluss angehalten, durchgelaufen
            with self.subTest(ende=ende):
                self.setUp()
                self.w = t.Warnung(lambda: [(1, 200, True), None], 20, self.s, self.st, self.c, pause=3)
                self.spiele(150, ende)
                self.dreht = 0
                start = self.zeit
                while self.zeit < start + 185:
                    self.w.schritt(self.zeit)
                    self.zeit += 0.5
                self.assertIsNotNone(self.w.licht)
                self.st.log.clear()
                self.w.schritt(self.zeit)
                self.assertEqual(self.st.log, [])       # die Warnung funkt nicht dazwischen

    def test_beruehrung_beendet_standby(self):
        def weckt(*signale):
            c = t.Controller()
            for x in signale:
                c._empfang(None, 0x3C3, None, x, 0)
            return c.beruehrt > 0
        # PLAY, Teller gedrueckt links und rechts, EQ, Crossfader-Schalter, Browse, FX, Nadelsuche
        for x in (0x7F0B90, 0x7F3690, 0x7F3691, 0x4007B0, 0x0165B4, 0x0140B4, 0x7F4092, 0x2003B1):
            self.assertTrue(weckt(x), hex(x))
        vor, zurueck = (0x0001B0, 0x0121B0), (0x7F01B0, 0x7F21B0)       # ein Schritt am Rand, wie am Geraet gemessen
        self.assertFalse(weckt(*vor))
        self.assertFalse(weckt(*zurueck, *vor, *zurueck, *vor))         # zittert nur
        self.assertTrue(weckt(*vor, *vor))                              # jemand dreht
        self.assertTrue(weckt(*zurueck, *zurueck))
        self.assertTrue(weckt(0x7F01B1, 0x7D21B1))                      # rechts, drei Schritte auf einmal
        self.assertFalse(weckt(0x0001B0, 0x0121B0, 0x0001B1, 0x0121B1))     # links und rechts zaehlen getrennt
        self.assertFalse(weckt(0xF8))                           # Takt oder Ruhesignal des Geraets

    def test_standby_ist_ruhig(self):
        import lauflicht
        for art in (lauflicht.Standby, lauflicht.StandbyPunktWeich, lauflicht.StandbyTastenAn, lauflicht.StandbyWelle):
            with self.subTest(art=art.__name__):
                l, zuletzt, wechsel, ringe = art(), {}, 0, set()
                l.aenderungen(0)                        # erstes Bild: alles wird einmal gesetzt
                for x in range(0, 60000, 20):
                    for s, n, w in l.aenderungen(x / 1000):
                        if (s, n) in getattr(l, "SCHNELL", ()):
                            continue                            # wird staendig nachgesendet, eigener Test
                        if n in (0x0B, 0x0C) and isinstance(l, lauflicht.Standby):
                            self.assertEqual(w, l.TASTEN)       # haelt gegen das Blinken von Serato
                            continue
                        if s >> 4 == 9:                         # keine Taste flackert
                            self.assertGreater(x - zuletzt.get((s, n), -9999), 140)
                            zuletzt[s, n] = x
                        wechsel += 1
                    ringe.add(l.jetzt[0xB0, 0x39])
                self.assertFalse(ringe & set(range(1, 49)))     # nie die Luecke: die bedeutet 'Song laeuft'
                self.assertLess(wechsel / 60, 45)
        l = lauflicht.Standby()
        punkt = [l.bild(x / 1000)[0xB0, 0x0A] for x in range(5, 2800, 156)]
        cues = lambda t: [i + 1 for i in range(5) if l.bild(t)[0x90, 0x2A + i]]
        self.assertEqual(punkt, [*range(21, 31), *range(29, 21, -1)])       # hin und her, ohne Stocken an den Enden
        for weg in (0, 1.4, 2.8):                       # an jedem Ende beginnt die Welle neu bei der 3
            self.assertIn(l.bild(weg + 0.02)[0xB0, 0x0A], (21, 30))
            folge = [cues(weg + 0.02 + k * 1.4 / 9) for k in range(9)]
            self.assertEqual([f for k, f in enumerate(folge) if not k or f != folge[k - 1]],
                             [[3], [2, 3, 4], [2, 4], [1, 2, 4, 5], [1, 5], []])
        gesendet = []
        lauflicht.StandbyTastenAn().loslassen(lambda *x: gesendet.append(x), [True, False])
        self.assertEqual(gesendet, [(0x91, 0x0B, 0), (0x91, 0x0C, 0)])      # Deck 1 hat einen Song: Serato schaltet selbst
        gesendet = []
        l.halten(lambda *x: gesendet.append(x))
        self.assertEqual(set(gesendet), {(s, n, 0) for s in (0x90, 0x91) for n in (0x0B, 0x0C)})
        alt = None
        for x in range(0, 11200, 5):                    # Hot Cues wechseln nur im selben Moment wie der Punkt
            neu = cues(x / 1000), l.bild(x / 1000)[0xB0, 0x0A]
            if alt and alt[0] != neu[0]:
                self.assertNotEqual(alt[1], neu[1])
            alt = neu

    def test_durchgelaufener_song_ohne_marke(self):
        """Am Ende verschwindet die Marke: keine Hinweis-Blinker, keine falsche Meldung."""
        self.zeit, self.s.ort[0] = 100.0, None
        self.assertEqual(self.warte(60), [])
        self.assertEqual(self.w.stand, "Trackende-Warnung bereit")

    def test_durchgelaufen_und_verdeckt(self):
        """Programmstart mit zu Ende gelaufenem Song, Serato halb verdeckt: gilt als stehend, sonst kaeme nie das Standby-Licht."""
        self.zeit, self.s.ort[0], self.s.verdeckt, self.dreht, self.s.dreht = 100.0, None, True, 0, 0
        self.warte(20)
        self.assertFalse(self.w.schaetzer[0].laeuft)

    def test_nur_geladen_und_nie_gesehen(self):
        self.zeit, self.s.sichtbar, self.gespielt = 100.0, False, False
        self.assertEqual(self.warte(60), [])
        self.c.post = [(0, t.PLAY, 127)]
        self.assertAlmostEqual(self.warte(190)[0][0], 180, delta=2)

    def test_verdeckt_wird_unsichtbar_abgelesen(self):
        """Song lief schon beim Start, Serato liegt hinter einem anderen Fenster; auch Spruenge kommen mit."""
        self.zeit, self.s.verdeckt, pos, log = 100.0, True, 60.0, []
        while pos < 200:
            if 90 < pos < 91:
                pos = 150.0                             # Hot Cue
            self.s.ort[0] = pos / 200
            n = len(self.st.log)
            nah = self.w.schritt(self.zeit)
            log += [(pos, x[1]) for x in self.st.log[n:]]
            dt = 0.06 if nah else 1
            self.zeit, pos = self.zeit + dt, pos + dt
        self.assertAlmostEqual(log[0][0], 180, delta=1.5)
        self.assertGreater(len(log), 40)
        self.assertEqual(self.s.blicke, 0)

    def test_minimiert_und_ungestoert_kurz_aufblenden(self):
        self.zeit, self.s.sichtbar, self.s.ruhe = 100.0, False, True
        self.s.ort[0] = 0.7                             # noch 60 s
        log = self.warte(65)
        self.assertEqual(self.s.blicke, 1)              # einmal genuegt
        self.assertAlmostEqual(log[0][0], 40, delta=2)

    def test_aufblenden_zeigt_pause(self):
        self.zeit, self.s.sichtbar, self.s.ruhe, self.s.dreht = 100.0, False, True, 0
        self.s.ort[0] = 0.7
        self.assertEqual(self.warte(100), [])
        self.assertEqual(self.s.blicke, 1)

    def test_nach_hot_cue_wieder_genau(self):
        self.spiele(60, 100)
        self.s.sichtbar, self.s.ruhe, self.s.ort[0] = False, True, 0.8
        self.c.post = [(0, (0x90, 0x2B), 127)]
        log = self.warte(39)
        self.assertEqual(self.s.blicke, 1)
        self.assertAlmostEqual(log[0][0], 20, delta=2)
        self.assertGreater(len(log), 40)                # schnelles Blinken: wieder sicher

    def test_nie_aufblenden_wenn_jemand_am_pc_ist(self):
        self.zeit, self.s.sichtbar = 100.0, False
        self.warte(60)
        self.assertEqual(self.s.blicke, 0)

    def warte(self, sekunden):
        """Zeit vergehen lassen, Serato nicht zu sehen. Liefert [(Sekunde, Stufe)]."""
        start, log = self.zeit, []
        while self.zeit - start < sekunden:
            n = len(self.st.log)
            nah = self.w.schritt(self.zeit)
            log += [(self.zeit - start, x[1]) for x in self.st.log[n:]]
            self.zeit += 0.06 if nah else 1
        return log

    def test_minimiert_wird_weitergezaehlt(self):
        for tempo in (1.0, 1.06, 0.94):
            with self.subTest(tempo=tempo):
                self.setUp()
                self.zeit = 100.0
                self.spiele(60, 120, tempo=tempo)       # 60 s sichtbar, dann minimiert bei 80 s Rest
                self.s.sichtbar = False
                log = self.warte(80 / tempo + 5)
                self.assertAlmostEqual(log[0][0], 80 / tempo - 22, delta=1.5)     # zwei Sekunden Vorlauf
                self.assertGreater(len(log), 40)
                self.assertAlmostEqual(log[-1][0], 80 / tempo, delta=2)     # hoert am Ende auf
                self.assertEqual(log[-1][1], 10)

    def test_minimiert_pause_nadel_und_play(self):
        self.spiele(60, 100)
        self.s.sichtbar = False
        self.c.post = [(0, t.PLAY, 127), (0, t.PLAY, 0)]
        self.assertEqual(self.warte(200), [])           # angehalten: nie warnen
        self.c.post = [(0, t.NADEL, 100), (0, t.PLAY, 127)]     # 100/127 = 42 s vor dem Ende
        log = self.warte(50)
        self.assertAlmostEqual(log[0][0], 22.5, delta=2)

    def test_zeit_des_tastendrucks_zaehlt(self):
        self.spiele(60, 100)
        self.s.sichtbar = False
        self.warte(3)
        self.c.post = [(0, t.NADEL, 100, self.zeit - 0.9)]      # kam schon vor 0,9 s an
        self.w.schritt(self.zeit)
        self.assertAlmostEqual(self.w.schaetzer[0].position(self.zeit), 100 / 127 * 200 + 0.9, delta=0.15)

    def test_minimiert_neuer_song(self):
        self.spiele(60, 100)
        self.s.sichtbar, self.lied[0], self.laenge[0], self.gespielt = False, 7, 90, False
        self.assertEqual(self.warte(100), [])           # nur geladen
        self.c.post, self.gespielt = [(0, t.PLAY, 127)], True
        self.assertAlmostEqual(self.warte(95)[0][0], 70, delta=2)

    def test_neuer_song_ohne_controller_gestartet(self):
        self.spiele(60, 100)
        self.s.sichtbar, self.lied[0], self.laenge[0], self.gespielt = False, 7, 90, False
        self.warte(10)
        self.gespielt = True
        self.assertAlmostEqual(self.warte(95)[0][0], 70, delta=2)

    def test_minimiert_nach_hot_cue_langsam(self):
        self.spiele(60, 160)
        self.s.sichtbar = False
        self.c.post = [(0, (0x90, 0x2B), 127)]
        log = self.warte(39)
        self.assertGreater(len(log), 10)
        self.assertLess(len(log), 30)                   # sonst rund 55 Wechsel

    def test_wieder_sichtbar_gilt_das_bild(self):
        self.spiele(60, 160)
        self.s.sichtbar = False
        self.warte(25)
        self.s.sichtbar = True
        self.spiele(60, 61)                             # eine halbe Sekunde gilt das Bild noch nicht
        self.assertEqual(self.st.log[-1], (0, 4))       # danach sofort die echte Stufe
        self.assertEqual([x for x in self.spiele(61, 90) if x[1] == 0], [])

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
