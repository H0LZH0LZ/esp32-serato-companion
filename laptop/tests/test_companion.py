import ctypes
import json
import os
import re
import sys
import tempfile
import time
import unittest
from unittest import mock

HIER = os.path.dirname(os.path.abspath(__file__))
LAPTOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HIER, os.path.dirname(HIER)]
import anzeige
import companion
import kuenstlich
import liste
import qr
import songinfo
import hoeren
import waechter
from verlauf import Eintrag, Verlauf

T = 1_800_000_000


def e(i, start, gespielt=True, ende=0, a="A", t=None, laenge=240):
    return Eintrag(i, gespielt, start, ende, a, t or f"Song {i}", laenge)


class ListeTest(unittest.TestCase):
    def bilde(self, eintraege, jetzt=T, beobachtet=None):
        return liste.bilde(eintraege, beobachtet or {}, lambda x: (x.interpret, x.titel, ""), jetzt)

    def ids(self, *a, **k):
        lauf, alt = self.bilde(*a, **k)
        return lauf and lauf.id, [s.id for s in alt]

    def test_nur_geladene_songs_fehlen(self):
        self.assertEqual(self.ids([e(1, T - 400, ende=T - 100), e(2, T - 100), e(3, T - 90, gespielt=False)]), (2, [1]))

    def test_beobachtete_zeit_schlaegt_ladezeit(self):
        # Song 1 wurde zuerst geladen, aber erst nach Song 2 abgespielt
        lauf, alt = self.bilde([e(1, T - 900), e(2, T - 800, ende=T - 100)], beobachtet={1: T - 90})
        self.assertEqual((lauf.id, lauf.zeit, alt[0].id), (1, T - 90, 2))

    def test_angespielt_zaehlt_nicht(self):
        self.assertEqual(self.ids([e(1, T - 200), e(2, T - 150, ende=T - 100)]), (1, []))
        self.assertEqual(self.ids([e(1, T - 59)]), (None, []))
        self.assertEqual(self.ids([e(1, T - 60)]), (1, []))

    def test_vorgehoerter_song_bleibt_geheim_bis_der_vorige_vorbei_ist(self):
        paar = [e(1, T - 1000, laenge=240), e(2, T - 900)]      # 2 wird vorgehoert, waehrend 1 laeuft
        for spaeter, soll in ((61, (1, [])), (100, (1, [])), (209, (1, [])), (210, (2, [1]))):
            self.assertEqual(self.ids(paar, jetzt=T - 1000 + spaeter), soll, spaeter)
        # vorher vom Deck genommen: der naechste uebernimmt sofort, mit dieser Uhrzeit
        paar[0] = e(1, T - 1000, ende=T - 830, laenge=240)
        lauf, _ = self.bilde(paar, jetzt=T - 829)
        self.assertEqual((lauf.id, lauf.zeit), (2, T - 830))

    def test_vom_deck_genommen_laeuft_nicht(self):
        self.assertEqual(self.ids([e(1, T - 100, ende=T - 5)]), (None, [1]))

    def test_liegen_gelassener_song_laeuft_nicht_ewig(self):
        self.assertEqual(self.ids([e(1, T - 400)]), (1, []))
        self.assertEqual(self.ids([e(1, T - 500)]), (None, [1]))

    def test_doppelt_nacheinander_zaehlt_einmal(self):
        lauf, alt = self.bilde([e(1, T - 300, t="X"), e(2, T - 100, t="X")])
        self.assertEqual((lauf.id, lauf.zeit, alt), (1, T - 300, []))

    def test_nur_der_aktuelle_abend(self):
        lauf, alt = self.bilde([e(1, T - 90000), e(2, T - 7000, ende=T - 6000), e(3, T - 100)])
        self.assertEqual((lauf.id, [s.id for s in alt]), (3, [2]))
        self.assertEqual(self.bilde([e(1, T - 50000)]), (None, []))
        self.assertEqual(self.bilde([]), (None, []))


class QrTest(unittest.TestCase):
    def test_bekannte_werte_aus_der_norm(self):
        daten = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr.korrektur(daten, 10), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])
        self.assertEqual(f"{qr.format_bits(0):015b}", "101010000010010")

    def test_groessen(self):
        for laenge, kante in ((14, 21), (15, 25), (42, 29), (43, 33), (106, 41)):
            self.assertEqual(len(qr.matrix("x" * laenge)), kante)
        with self.assertRaises(ValueError):
            qr.matrix("x" * 107)


class MitDatenbank:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = os.path.join(self.tmp.name, "master.sqlite")
        self.db = kuenstlich.anlegen(self.pfad)
        self.quelle = Verlauf(self.pfad)
        self.zustand = os.path.join(self.tmp.name, "privat")
        self.jetzt = T
        self.c = self.neu()

    def tearDown(self):
        self.db.close()
        self.quelle.schliessen()
        self.tmp.cleanup()

    def neu(self):
        return companion.Companion(self.quelle, self.zustand, lambda: self.jetzt)


class DatenbankTest(MitDatenbank, unittest.TestCase):
    def test_verlorene_schriftzeichen(self):
        import verlauf
        datei = "Musik/\u05db\u05dc \u05db\u05da \u05d9\u05e4\u05d4 \u05dc\u05da \u00b7 Muster.mp3"
        ganz = "\u05db\u05dc \u05db\u05da \u05d9\u05e4\u05d4 \u05dc\u05da \u00b7 Muster"
        self.assertEqual(verlauf.namen("???? ??? Muster", "???? ??? Muster", datei), ("", ganz))
        self.assertEqual(verlauf.namen("Muster", ganz, datei), ("Muster", ganz))                # nichts verloren
        self.assertEqual(verlauf.namen("X", "Was??", "Musik/Was.mp3"), ("X", "Was??"))          # Fragezeichen gehoeren zum Titel
        self.assertEqual(verlauf.namen(None, None, "Musik/A - B.mp3"), ("", "A - B"))
        self.assertEqual(verlauf.namen("Release - Topic", "Atrévelo", "Musik/Atrvelo - Muster.mp3"), ("Muster", "Atrévelo"))
        self.assertEqual(verlauf.namen("Release - Topic", "Lied", "Musik/Lied.mp3"), ("Release - Topic", "Lied"))

    def test_wal_und_uebergang_auf_gespielt(self):
        self.c.pruefen()
        i = kuenstlich.laden(self.db, T - 120, "A", "Neu")
        self.c.pruefen()
        self.assertIsNone(self.c.fehler)
        self.assertEqual(self.c.fuer_gaeste(), {"laufend": None, "gespielt": []})
        self.db.execute("UPDATE history_entry SET played=1 WHERE id=?", (i,))
        self.c.pruefen()
        self.assertEqual(self.c.beobachtet, {i: T})
        self.assertIsNone(self.c.fuer_gaeste()["laufend"])      # erst eine Minute laufen lassen
        self.jetzt = T + 60
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["titel"], "Neu")
        zweiter = self.neu()    # Neustart: Zeit bleibt erhalten
        self.assertEqual(zweiter.beobachtet, {i: T})

    def test_unveraendert_wird_nicht_neu_gelesen(self):
        self.assertIsNotNone(self.quelle.neu())
        self.assertIsNone(self.quelle.neu())

    def test_liest_ohne_spuren(self):
        kuenstlich.laden(self.db, T - 90, "A", "B", 1)
        def stand():
            inhalt = {}
            for n in ("master.sqlite", "master.sqlite-wal"):
                with open(os.path.join(self.tmp.name, n), "rb") as f:
                    inhalt[n] = f.read()
            return inhalt

        vorher, namen = stand(), sorted(os.listdir(self.tmp.name))
        self.quelle.neu()
        self.assertEqual((stand(), sorted(os.listdir(self.tmp.name))), (vorher, namen))

    def test_kein_pfad_fuer_gaeste(self):
        kuenstlich.laden(self.db, T - 90, "", "", 1, datei="C:\\Users\\Privat\\Lied.mp3")
        self.c.pruefen()
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["titel"], "Lied")

    def test_fehler_behaelt_liste(self):
        kuenstlich.laden(self.db, T - 90, "A", "B", 1)
        self.c.pruefen()
        self.quelle.pfad += ".weg"
        self.c.pruefen()
        self.assertIn("FileNotFoundError", self.c.fehler)
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["titel"], "B")
        self.assertNotIn("fehler", self.c.fuer_gaeste())
        self.c.warnung = 0
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["warnung"], 0)       # am PC ausgeschaltet: dann blinkt auch die Seite nicht


class AnzeigeTest(unittest.TestCase):
    def test_andere_boards_werden_in_ruhe_gelassen(self):
        offen = []

        class Stumm:
            def __init__(self, name): offen.append(name)
            def write(self, roh): pass
            def readline(self): return b""
            def close(self): offen.append("zu")

        a = anzeige.Anzeige(dict, dict, oeffne=Stumm)
        self.assertEqual(a._sitzung("COM99"), "fremd")
        self.assertEqual((offen, a.verbunden), (["COM99", "zu"], None))

    def board(self):
        """Ein Anschluss, an dem nacheinander Verschiedenes steckt: .art = fremd, belegt, unser. Zeit laeuft in .zeit."""
        test = self
        test.zeit, test.art, test.versucht, test.fristen, test.da = 0.0, "fremd", [], [], ["COM9"]

        class Port:
            def __init__(self, name):
                test.versucht.append(test.zeit)
                if test.art == "belegt":
                    raise PermissionError(13, "Zugriff verweigert")
                self.offen = True
            def frist(self, ms): test.fristen.append(ms)
            def write(self, roh): self.hallo = b"SC?" in roh
            def readline(self): return b"SERATO-COMPANION 1\n" if test.art == "unser" and self.hallo else b""
            def close(self): self.offen = False

        def liste():                    # so weit kommt nur, wer verbunden ist; danach wird abgezogen
            test.verbunden_um.append(test.zeit)
            raise OSError("abgezogen")
        test.verbunden_um = []
        a = anzeige.Anzeige(liste, dict, finde=lambda: test.da, oeffne=Port)

        def warte(sekunden):
            ende = test.zeit + sekunden
            while test.zeit < ende:
                a._runde(lambda: test.zeit)
                test.zeit += 2
        return warte

    def test_findet_das_board_nach_dem_aufspielen_wieder(self):
        warte = self.board()
        warte(10)                       # leeres Board: dreimal gefragt, dann nur noch selten und kurz
        self.assertEqual(self.versucht, [0, 2, 4])
        warte(40)
        self.assertLess(len(self.versucht), 7)
        self.assertEqual(set(self.fristen), {300})
        self.art = "belegt"             # der Browser spielt auf, der Anschluss bleibt die ganze Zeit angesteckt
        warte(90)
        self.art, um = "unser", self.zeit
        warte(4)
        self.assertEqual(self.verbunden_um[0], um)      # beim ersten Blick danach

    def test_findet_das_board_auch_nach_spaetem_neustart(self):
        warte = self.board()
        self.art = "belegt"
        warte(60)
        self.art = "fremd"              # aufgespielt, aber RST noch nicht gedrueckt
        warte(120)
        self.assertEqual(self.verbunden_um, [])
        self.art, um = "unser", self.zeit
        warte(20)
        self.assertLessEqual(self.verbunden_um[0] - um, 16)
        self.assertEqual(self.fristen[-2:].count(300) + self.fristen[-2:].count(2000), 2)

    @unittest.skipUnless(os.name == "nt", "nur Windows")
    def test_windows_meldet_belegt_als_zugriff_verweigert(self):
        import ctypes
        self.assertIsInstance(ctypes.WinError(5), PermissionError)

    @unittest.skipIf(os.name == "nt", "Pseudo-Anschluss gibt es nur auf dem Mac und unter Linux")
    def test_anschluss_mac(self):
        import pty
        import threading
        ende, geraet = pty.openpty()
        s = anzeige.Seriell(os.ttyname(geraet))
        roh, da = bytes(range(256)) * 40, bytearray()       # auch Zeichen, die ein Terminal sonst umwandelt

        def lies():
            while len(da) < len(roh):
                da.extend(os.read(ende, 4096))
        t = threading.Thread(target=lies, daemon=True)
        t.start()
        s.write(roh)
        t.join(5)
        self.assertEqual(bytes(da), roh)
        os.write(ende, b"SERATO-COMPANION 2\r\nHAVE ")
        self.assertEqual(s.readline(), b"SERATO-COMPANION 2\r\n")
        os.write(ende, b"none\n")
        self.assertEqual(s.readline(), b"HAVE none\n")
        s.frist(50)
        self.assertEqual(s.readline(), b"")
        s.close()
        os.close(geraet)
        os.close(ende)
        with self.assertRaises(OSError):
            anzeige.Seriell("/dev/gibt-es-nicht")

    def test_fremde_boards_bald_in_ruhe_lassen(self):
        warte = self.board()
        warte(3600)
        self.assertLess(len(self.versucht), 45)
        self.assertLess(self.versucht[-1], 620)
        self.da = []                    # abziehen und wieder anstecken: von vorn
        warte(4)
        self.da, um = ["COM9"], self.zeit
        warte(2)
        self.assertEqual(self.versucht[-1], um)


class VorladenTest(unittest.TestCase):
    def test_vorrat_haelt_den_abend_nicht_auf(self):
        with tempfile.TemporaryDirectory() as ordner:
            i = songinfo.Songinfo(ordner, None, lambda: T)
            i.bekannt["A\tBekannt\t240"] = {"titel": "x", "interpret": "y", "cover": "0", "zeit": T, "stand": songinfo.STAND}
            i.vorrat = [e(1, T, t="Selten"), e(2, T, t="Oft"), e(3, T, t="Bekannt")]
            i._nachschub()
            self.assertEqual([x.titel for x in i.offen.values()], ["Oft"])      # Bekanntes uebersprungen, Wichtiges zuerst
            i.vormerken([e(4, T, t="Laeuft gerade")])
            self.assertEqual(list(i.offen.values())[-1].titel, "Laeuft gerade")  # der neueste kommt als naechstes dran

    def test_cover_nicht_vom_sampler(self):
        for album, titel, wer, various, soll in (("Best Of 2017", "Believer", "Imagine Dragons", "", True), ("Evolve", "Believer", "Imagine Dragons", "", False),
                                                 ("Bachata Hits 2024", "Limbo", "Muster", "", True), ("Best of Muster", "Limbo", "Muster", "", False), ("Fórmula, Vol. 2 (Deluxe Edition)", "7 Días", "Romeo Santos", "", False),
                                                 ("Bachata 2024", "Limbo", "Muster", "", True), ("1989", "Style", "Muster", "", False),
                                                 ("Limbo (Radio Mix)", "Limbo", "Muster", "", False), ("Evolve", "Believer", "X", "Various Artists", True)):
            self.assertEqual(songinfo.sampler(album, titel, wer, various), soll, album)

        class Netz:
            def deezer(self, text):
                return [{"titel": "Believer", "namen": ["Imagine Dragons"], "laenge": l, "cover": c, "sampler": s} for l, c, s in ((203, "sampler", True), (204, "album", False))]

            def apple(self, text): return []
            def mitwirkende(self, t): return t["namen"]

        for titel, soll in (("Imagine Dragons - Believer", "album"), ("Imagine Dragons - Believer (DJ Alejandro Bachata Remix)", "")):
            self.assertEqual(songinfo.suche(Netz(), "", titel, 203)["cover"], soll)        # das Cover vom Original waere beim Remix falsch

        class Nur(Netz):                        # im Zweifel kein Cover: nur ein Sampler, oder nur der Titel ist gleich
            def deezer(self, text): return [self.t]
        Nur.t = {"titel": "Believer", "namen": ["Imagine Dragons"], "laenge": 203, "cover": "sampler", "sampler": True}
        self.assertEqual(songinfo.suche(Nur(), "Imagine Dragons", "Believer", 203), {"titel": "Believer", "interpret": "Imagine Dragons", "cover": ""})
        Nur.t = {"titel": "Believer", "namen": ["Jemand Anders"], "laenge": 203, "cover": "fremd"}
        r = songinfo.suche(Nur(), "Imagine Dragons", "Believer", 203)
        self.assertEqual(r and (r["interpret"], r["cover"]), ("Imagine Dragons", ""))

    def test_remix_bleibt_remix(self):
        class Netz:                             # kennt nur die Originale und fremde Remixe
            def deezer(self, text):
                return [{"titel": t, "namen": [n], "laenge": l, "cover": t} for t, n, l in (
                    ("Crash", "Usher", 211), ("greedy (cassö remix)", "Tate McRae", 190), ("greedy", "Tate McRae", 131), ("Te Vas", "Ozuna", 240),
                    ("Your Love (9PM) (Tiësto Remix)", "ATB", 193), ("Your Love (9PM)", "ATB", 150)) if set(songinfo.woerter(t.split("(")[0])) <= set(songinfo.woerter(text))]

            def apple(self, text): return []
            def mitwirkende(self, t): return t["namen"]

        for interpret, titel, laenge, soll in (
                ("", "Usher - Crash - DJ Soltrix Bachata Remix", 193, ("Usher, DJ Soltrix", "Crash (DJ Soltrix Bachata Remix)", "")),
                ("DJ Soltrix", "Tate McRae - Greedy (DJ Soltrix Bachata Remix)", 191, ("Tate McRae, DJ Soltrix", "greedy (DJ Soltrix Bachata Remix)", "")),
                ("Ozuna", "Te Vas (Cover) DJ Tronky Bachata Remix", 200, ("Ozuna, DJ Tronky", "Te Vas (DJ Tronky Bachata Remix)", "")),
                ("", "ATB A7S Your Love 9PM DJ Soltrix Remix", 192, ("ATB, DJ Soltrix", "Your Love (DJ Soltrix Remix)", "")),
                ("Usher", "Crash", 211, ("Usher", "Crash", "Crash"))):
            r = songinfo.suche(Netz(), interpret, titel, laenge)
            self.assertEqual(r and (r["interpret"], r["titel"], r["cover"]), soll)

    def test_sucht_vereinfacht(self):
        g = songinfo.grobe_anfragen
        self.assertEqual(g("", "Song Eins · Erste Person, Zweite Person")[0], "Song Eins Erste Person")
        self.assertIn("Erste Person Song Eins", g("Erste Person, Zweite Person", "Song Eins (Official Video) Bachata"))


class HoerenTest(unittest.TestCase):
    """Zwei Decks und ein Mixer: Was sieht das Publikum?"""

    def setUp(self):
        self.ordner = tempfile.TemporaryDirectory()
        self.datei = os.path.join(self.ordner.name, "gehoert.json")
        self.jetzt = T
        self.h = hoeren.Hoeren(self.datei, lambda: self.jetzt)

    def tearDown(self):
        self.ordner.cleanup()

    def spiele(self, sekunden, *decks):
        for _ in range(sekunden):
            self.jetzt += 1
            self.h.melden(decks)

    def sicht(self, *eintraege, stand=None):
        lauf, alt = liste.bilde(eintraege, {}, lambda x: (x.interpret, x.titel, ""), self.jetzt, stand or self.h.stand())
        return lauf and lauf.id, [s.id for s in alt]

    def test_serato_markiert_nichts(self):
        a = e(1, T, gespielt=False)
        self.spiele(4, (1, True, True), (None, False, True))
        self.assertEqual(self.sicht(a), (None, []))
        self.spiele(57, (1, True, True), (None, False, True))
        self.assertEqual(self.sicht(a), (1, []))
        self.spiele(300, (1, False, True), (None, False, True))     # angehalten
        self.assertEqual(self.sicht(a), (None, [1]))

    def test_beide_laufen_ein_fader_offen(self):
        a, b = e(1, T), e(2, T + 60)                                # Serato markiert beide
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(200, (1, True, True), (2, True, False))         # rechts laeuft stumm mit
        self.assertEqual(self.sicht(a, b), (1, []))
        self.spiele(3, (1, True, False), (2, True, True))           # Fader hinueber, links laeuft stumm weiter
        self.assertEqual(self.sicht(a, b), (1, []))
        self.spiele(7, (1, True, False), (2, True, True))
        self.assertEqual(self.sicht(a, b), (2, [1]))
        self.assertFalse(self.h.stand()[2].mitten)
        zeit = liste.bilde([a, b], {}, lambda x: (x.interpret, x.titel, ""), self.jetzt, self.h.stand())[0].zeit
        self.assertAlmostEqual(zeit, T + 301, delta=2)              # ab dem Moment, in dem er zu hoeren war

    def test_song_laeuft_ganz_nebenher(self):
        a, b, c = e(1, T), e(2, T + 60), e(3, T + 400, gespielt=False)
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(200, (1, True, True), (2, True, True))
        self.spiele(100, (1, True, True), (2, False, True))
        self.assertEqual(self.sicht(a, b), (1, [2]))                # der aeltere laeuft weiter
        self.spiele(20, (1, False, True), (3, True, True))
        self.assertEqual(self.sicht(a, b, c), (3, [2, 1]))
        alt = liste.bilde([a, b, c], {}, lambda x: (x.interpret, x.titel, ""), self.jetzt, self.h.stand())[1]
        self.assertAlmostEqual(alt[0].zeit, T + 101, delta=2)

    def test_alter_song_laeuft_noch_einmal(self):
        a, b = e(1, T), e(2, T + 60)
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(100, (1, False, True), (2, True, True))
        self.assertEqual(self.sicht(a, b), (2, [1]))
        self.spiele(100, (1, True, True), (2, True, True))
        self.assertEqual(self.sicht(a, b), (2, [1]))                # der wieder gestartete verdraengt niemanden
        self.spiele(5, (1, True, True), (2, False, True))
        self.assertEqual(self.sicht(a, b), (1, [2]))

    def test_angespielt_und_liegen_gelassen(self):
        a = e(1, T)                                                 # Serato hat ihn als gespielt markiert
        self.spiele(1, (1, False, True), (None, False, True))
        self.spiele(20, (1, True, True), (None, False, True))
        self.assertEqual(self.sicht(a), (1, []))
        self.spiele(600, (1, False, True), (None, False, True))
        self.assertEqual(self.sicht(a), (None, []))

    def test_alte_nummer_beim_laden(self):
        a, b = e(1, T), e(2, T + 60)
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(100, (1, False, True), (2, True, True))
        self.spiele(2, (1, True, True), (2, True, True))            # neuer Song auf Deck 1, Serato meldet noch den alten
        self.spiele(60, (3, True, True), (2, True, True))
        self.assertEqual((self.h.stand()[1].beginn, self.h.stand()[1].frueher), (T + 1, 0))

    def test_stelle_fuer_die_zeitanzeige(self):
        a = e(1, T, laenge=200)
        c = companion.Companion(None, self.ordner.name, lambda: self.jetzt, gehoert=self.h)
        c.eintraege = [a]
        self.assertIsNone(c.stelle())
        for i in range(70):
            self.jetzt += 1
            self.h.melden([(1, True, True, 40.0 + i), (None, False, True, None)])
        self.jetzt += 1.5                                           # seit der letzten Meldung
        self.assertEqual(c.stelle(), (110.5, 200, True))
        self.h.melden([(1, False, True, 111.0), (None, False, True, None)])
        self.jetzt += 3
        self.assertEqual(c.stelle(), (111.0, 200, False))            # angehalten: bleibt stehen

    def test_fuenf_sekunden(self):
        a, b = e(1, T, gespielt=False), e(2, T + 60, gespielt=False)
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(28, (1, False, True), (2, False, True))
        self.assertEqual(self.sicht(a, b), (1, []))
        self.spiele(4, (1, False, True), (2, False, True))
        self.assertEqual(self.sicht(a, b), (None, [1]))             # nach 30 s Stille: stumm
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(3, (1, False, True), (2, False, True))
        for _ in range(4):
            self.spiele(1, (1, False, True), (2, True, True))
            self.assertEqual(self.sicht(a, b), (1, []))             # kein kurzes Stumm-Symbol beim Wechsel
        self.spiele(3, (1, False, True), (2, True, True))
        self.assertEqual(self.sicht(a, b), (2, [1]))

    def test_wechsel_ohne_luecke(self):
        for pause in range(30):                                     # so lange ist zwischen zwei Songs Stille
            self.setUp()
            a, b = e(1, T, gespielt=False), e(2, T + 60, gespielt=False)
            self.spiele(100, (1, True, True), (None, False, True))
            gezeigt = []
            for i in range(pause + 12):
                self.spiele(1, (1, False, True), (2, i >= pause, True))
                gezeigt.append(self.sicht(a, b)[0])
            self.assertEqual((sorted(set(gezeigt)), gezeigt == sorted(gezeigt)), ([1, 2], True), pause)     # erst der alte, dann der neue, nie nichts

    def test_kurz_allein_angespielt(self):
        a, b = e(1, T, gespielt=False), e(2, T + 60, gespielt=False)
        self.spiele(100, (1, True, True), (None, False, True))
        self.spiele(15, (1, False, True), (2, True, True))
        self.assertEqual(self.sicht(a, b), (2, [1]))                # sonst laeuft nichts: gleich zeigen
        self.spiele(30, (1, False, True), (2, False, True))         # doch nur angespielt: verschwindet wieder
        self.assertEqual(self.sicht(a, b), (None, [1]))

    def test_langer_uebergang(self):
        a, b = e(1, T), e(2, T + 60)
        self.spiele(150, (1, True, True), (None, False, True))
        self.spiele(90, (1, True, True), (2, True, True))
        self.assertEqual(self.sicht(a, b), (1, []))                 # der alte ist noch zu hoeren
        self.spiele(2, (1, False, True), (2, True, True))
        self.assertEqual(self.sicht(a, b), (2, [1]))

    def test_nur_vorgehoert_erscheint_nie(self):
        a, b = e(1, T), e(2, T + 60, ende=T + 300)
        self.spiele(400, (1, True, True), (2, True, False))
        self.assertEqual(self.sicht(a, b), (1, []))

    def test_fader_falsch_verstanden(self):
        self.spiele(70, (1, True, False), (None, False, True))      # nur ein Song laeuft: Dann ist er auch zu hoeren
        self.assertEqual(self.sicht(e(1, T)), (1, []))

    def test_neustart_und_simulation(self):
        a = e(1, T, gespielt=False)
        self.spiele(90, (1, True, True), (None, False, True))
        os.utime(self.datei, (self.jetzt, self.jetzt))
        leser = hoeren.Hoeren(self.datei, lambda: self.jetzt, nur_lesen=True)
        self.assertEqual(self.sicht(a, stand=leser.stand()), (1, []))
        self.jetzt += 120                                           # Programm ist weg
        self.assertEqual(self.sicht(a, stand=leser.stand()), (None, [1]))
        self.h = hoeren.Hoeren(self.datei, lambda: self.jetzt)
        self.assertEqual(self.sicht(a), (None, [1]))
        self.spiele(5, (1, True, True), (None, False, True))        # derselbe Song laeuft noch
        self.assertEqual(self.sicht(a), (1, []))

    def test_programm_startet_mitten_im_song(self):
        a = e(1, T - 90)                                            # laut Serato schon 90 s auf dem Deck
        self.spiele(80, (1, True, True), (None, False, True))
        zeit = liste.bilde([a], {}, lambda x: (x.interpret, x.titel, ""), self.jetzt, self.h.stand())[0].zeit
        self.assertEqual(zeit, T - 90)

    def test_wiederholung_zeigt_neueste_zeit(self):
        lauf, alt = liste.bilde([e(1, T, ende=T + 200, t="X"), e(2, T + 3000, ende=T + 3240, t="X")], {},
                                lambda x: (x.interpret, x.titel, ""), T + 4000)
        self.assertEqual([(s.id, s.zeit) for s in alt], [(2, T + 3000)])


class WaechterTest(unittest.TestCase):
    def test_folgt_serato(self):
        class Kind:
            ende = None
            def poll(self): return self.ende
            def terminate(self): self.ende = 1

        da, kinder, aus = [False], [], []
        g = waechter.Waechter(lambda: da[0], lambda: kinder.append(Kind()) or kinder[-1], lambda: aus.append(1))
        g.schritt(0)
        self.assertEqual(kinder, [])
        da[0] = True
        for t in (4, 8, 12):
            g.schritt(t)
        self.assertEqual(len(kinder), 1)
        da[0] = False
        g.schritt(16)                               # kurz weg, zum Beispiel beim Neustart
        self.assertIsNone(kinder[0].ende)
        g.schritt(22)
        self.assertEqual((kinder[0].ende, len(aus)), (1, 1))    # Lebenszeichen am Controller aus
        da[0] = True
        g.schritt(26)
        self.assertEqual(len(kinder), 2)
        kinder[1].ende = 3                          # abgestuerzt: nicht sofort wieder und wieder starten
        g.schritt(30)
        self.assertEqual(len(aus), 2)               # auch nach dem Absturz
        g.schritt(50)
        self.assertEqual(len(kinder), 2)
        g.schritt(61)
        self.assertEqual(len(kinder), 3)

    @unittest.skipIf(os.name == "nt", "nur Mac, geht auch unter Linux")
    def test_signale_mac(self):
        with tempfile.TemporaryDirectory() as o, mock.patch.object(waechter.orte, "privat", lambda: o):
            ruf, ohr = waechter.Klingel("probe"), waechter.Klingel("probe")
            self.assertFalse(ruf.klingeln())                # niemand da
            ohr.anlegen()
            self.assertFalse(ohr.geklingelt())
            self.assertTrue(ruf.klingeln())
            self.assertEqual((ohr.geklingelt(), ohr.geklingelt()), (True, False))
            self.assertFalse(waechter.gibt_es("eins"))
            self.assertTrue(waechter.einmalig("eins"))
            self.assertTrue(waechter.gibt_es("eins"))
            self.assertFalse(waechter.einmalig("eins"))
            os.close(waechter.einmalig.halter[-2])          # wie das Ende des Prozesses
            self.assertFalse(waechter.gibt_es("eins"))
            os.close(ohr.h)
            self.assertFalse(ruf.klingeln())

    @unittest.skipUnless(sys.platform == "darwin", "nur Mac")
    def test_mac(self):
        import mac
        import subprocess
        p = subprocess.Popen(["/bin/sleep", "20"])
        time.sleep(0.3)
        self.assertTrue(waechter.laeuft("sleep"))
        p.kill()
        p.wait()
        self.assertFalse(waechter.laeuft("gibt es nicht"))
        self.assertIsInstance(mac.usb_anschluesse(), set)
        self.assertEqual(anzeige.ports(), [])
        with tempfile.TemporaryDirectory() as o, mock.patch.object(mac, "ANMELDEN", os.path.join(o, "a", "b.plist")):
            self.assertIs(mac.anmelden(), False)
            mac.anmelden_umschalten()
            self.assertIs(mac.anmelden(), True)
            self.assertEqual(subprocess.run(["plutil", "-lint", mac.ANMELDEN], capture_output=True).returncode, 0)
            mac.anmelden_umschalten()
            self.assertIs(mac.anmelden(), False)

    @unittest.skipUnless(sys.platform == "darwin" and __import__("importlib.util").util.find_spec("AppKit"), "nur Mac mit PyObjC")
    def test_menueleiste(self):
        from unittest.mock import MagicMock
        import einstellungen as n
        import menueleiste
        getan = []
        with tempfile.TemporaryDirectory() as o, mock.patch.object(n.orte, "privat", lambda: o), mock.patch("PyObjCTools.AppHelper.callAfter", MagicMock()):
            m = menueleiste.Menueleiste(lambda: "wartet", getan.append, lambda: getan.append("neu"), lambda: [], lambda e: "de", "1.2.3",
                                        lambda: ("1.2.4", False), lambda: True)
            m._anlegen()
            menue = m.symbol.menu()
            m.ziel.menuNeedsUpdate_(menue)
            punkte = {str(i.title()): i for i in menue.itemArray()}
            self.assertIn("Update 1.2.4 verfügbar", punkte)
            self.assertEqual((punkte["Beim Anmelden starten"].state(), punkte["Serato Companion 1.2.3"].isEnabled()), (1, False))
            self.assertEqual(punkte["Sprache"].submenu().numberOfItems(), 4)
            for titel in ("Playlist öffnen", "Titel und Cover online"):
                i = menue.indexOfItemWithTitle_(titel)
                menue.performActionForItemAtIndex_(i)
            self.assertEqual(getan, [n.PLAYLIST, "neu"])
            self.assertFalse(n.laden().internet)
            self.assertFalse(os.path.exists(os.path.join(o, "taskleiste.txt")))
            m._weg()

    @unittest.skipUnless(os.name == "nt", "nur Windows")
    def test_erkennt_programme_und_doppelstart(self):
        self.assertTrue(waechter.laeuft(os.path.basename(sys.executable).lower()))
        self.assertFalse(waechter.laeuft("gibt es nicht.exe"))
        self.assertTrue(waechter.einmalig("serato-companion-test"))
        self.assertFalse(waechter.einmalig("serato-companion-test"))


class InstalliertTest(unittest.TestCase):
    def test_optionen_lesen_und_schreiben(self):
        from einstellungen import Einstellungen as E
        self.assertEqual(E.lies("# nur\n#--warnung 5\n\n"), E())
        self.assertEqual(E().optionen(), ["--warnung", "20", "--pause", "3"])
        e = E.lies('\ufeff--ohne-internet\r\n--warnung=0\n--pause 2,5 --mit-ring\n--ohne-zeichen\n--display COM9\n# sprache: es\n--datenbank "C:\\Mein Ordner\\master.sqlite"\n')
        self.assertEqual(e, E(False, 0, True, 2.5, False, "COM9", "es", ["--datenbank", "C:\\Mein Ordner\\master.sqlite"]))
        self.assertEqual(E.lies(e.text()), e)                   # Rundreise
        self.assertEqual(E.lies('--warnung viele\n--pause\n--display "offen\n--mit-ring\n').ring, True)      # Unsinn schadet nicht

    def test_menue(self):
        import einstellungen as n
        e = n.Einstellungen(warnung=25, display="COM7")
        for sprache in n.TEXTE:
            self.assertEqual(n.TEXTE[sprache].keys(), n.TEXTE["de"].keys())
            m = n.menue(e, "aktiv", ["COM3"], sprache, "1.2.3")
            alle = [x for p in m for x in [p] + (p.unter or [])]
            nummern = [x.id for x in alle if x.id]
            self.assertEqual(len(nummern), len(set(nummern)))
            self.assertLess(max(nummern), 0x10000)
        m = n.menue(e, "wartet", ["COM3"], "de", "1.2.3")
        self.assertEqual((m[0].text, m[1].text), ("Serato Companion 1.2.3", "Wartet auf Serato"))
        breiteste = max(len(x.text) for l in n.TEXTE for p in n.menue(e, "ohne", ["COM3"], l, "", "10.10.100") + n.menue(e, "ohne", ["COM3"], l, "", "1.0.0", True) for x in [p] + (p.unter or []))
        self.assertLess(breiteste, 34)                          # sonst passt rechts kein Untermenue mehr daneben
        self.assertEqual([p.text for p in m if p.unter][:3], ["Warnung am Trackende: 25 s", "Standby-Licht: nach 3 min", "Display: COM7"])
        self.assertEqual([x.text for x in m[3].unter if x.haken], ["25 s"])     # auch Werte dazwischen
        self.assertEqual([x.text for x in m[3].unter][:2], ["aus", "10 s"])

    def test_menue_aendert(self):
        import einstellungen as n
        e = n.Einstellungen()
        punkt = lambda text: next(x for p in n.menue(e, "aktiv", ["COM3", "COM5"], "de") for x in [p] + (p.unter or []) if x.text == text)
        klick = lambda text: n.aendern(e, punkt(text).id, ["COM3", "COM5"])
        self.assertTrue(klick("30 s") and klick("nach 10 min") and klick("Titel und Cover online") and klick("COM5"))
        self.assertEqual((e.warnung, e.pause, e.internet, e.display), (30, 10, False, "COM5"))
        self.assertFalse(klick("30 s"))                  # nichts geaendert: kein Neustart
        self.assertIs(klick("Español"), False)                  # Sprache auch ohne Neustart
        self.assertEqual(e.sprache, "es")
        self.assertIsNone(klick("Beenden"))
        self.assertIsNone(klick("Playlist öffnen"))
        gruppen = [[]]
        for p in n.menue(e, "aktiv", ["COM3", "COM5"], "de"):
            gruppen[-1].append(p) if p.text else gruppen.append([])
        self.assertEqual([len(g) for g in gruppen], [2, 4, 4, 3, 1])
        self.assertTrue(all(p.unter for p in gruppen[1]) and not any(p.unter for g in gruppen[2:] for p in g))      # Auswahl oben, Schalter darunter
        for ports, fest, da in (([], "", False), (["COM3"], "", False), (["COM3", "COM5"], "", True), ([], "COM7", True)):
            d = next(p for p in n.menue(n.Einstellungen(display=fest), "aktiv", ports, "de") if p.text.startswith("Display:"))
            self.assertEqual((bool(d.unter), d.grau), (da, not da))     # nichts zu waehlen: grau, kein Untermenue
        self.assertTrue(n.aendern(e, n.WARNUNG) and punkt("Jogwheels blitzen mit").grau)
        self.assertTrue(n.adresse(n.HILFE, "es").startswith("http"))

    def test_menue_update(self):
        import einstellungen as n
        e = n.Einstellungen()
        da = lambda *a: next((p for p in n.menue(e, *a) if p.id == n.UPDATE), None)
        self.assertIsNone(da("wartet", [], "de", "0.5.0"))
        self.assertEqual((da("wartet", [], "de", "0.5.0", "0.6.0").text, da("wartet", [], "de", "0.5.0", "0.6.0").grau), ("Update auf 0.6.0 installieren", False))
        self.assertTrue(da("aktiv", [], "de", "0.5.0", "0.6.0").grau and da("ohne", [], "de", "0.5.0", "0.6.0").grau)      # Serato laeuft
        self.assertTrue(da("wartet", [], "de", "0.5.0", "0.6.0", True).grau)
        self.assertIs(n.aendern(e, n.UPDATES), False)           # ohne Neustart
        self.assertNotIn("updates", " ".join(e.optionen()))     # companion.py kennt es nicht
        self.assertFalse(n.Einstellungen.lies(e.text()).updates)
        self.assertTrue(n.Einstellungen.lies("--warnung 5").updates)
        self.assertIsNone(n.aendern(e, n.UPDATE))

    def test_menue_mac(self):
        import einstellungen as n
        for s in n.TEXTE:
            m = n.menue(n.Einstellungen(), "wartet", [], s, "1.2.3", "1.2.4", mac=True, anmelden=False)
            self.assertEqual([p.id for p in m if p.id], [n.INTERNET, n.UPDATES, n.ANMELDEN, n.UPDATE, n.PLAYLIST, n.HILFE, n.ENDE])
            self.assertFalse(any(not a.text and not b.text for a, b in zip(m, m[1:])))      # keine doppelten Linien
        self.assertIsNone(n.aendern(n.Einstellungen(), n.ANMELDEN))
        self.assertTrue(next(p for p in n.menue(n.Einstellungen(), "aktiv", [], "de", mac=True) if p.id == n.ANMELDEN).grau)

    def test_puls_im_takt(self):
        import taskleiste
        import trackende
        from takt import Takt
        for ms in range(0, 30000, 7):                           # gleicher Rhythmus wie C.F. REV
            t = 1000 + ms / 1000
            self.assertEqual(taskleiste.eigener_takt(t), trackende.lebenszeichen(t, t, False))
        k = Takt("test")
        self.assertIsNone(k.lies(50.0))
        k.melde(True, 50.0)
        self.assertEqual((k.lies(50.5), k.lies(51.5)), (True, None))     # haengt das Programm, pulsiert nichts Falsches
        stufe, hoechste = 0, 0
        for an in [True] * 10 + [False] * 10:
            stufe = taskleiste.stufe_weiter(stufe, an)
            hoechste = max(hoechste, stufe)
        self.assertEqual((hoechste, stufe), (taskleiste.STUFEN - 1, 0))
        for i in range(taskleiste.STUFEN):
            for vorn in ("", "hell-"):
                self.assertTrue(os.path.exists(os.path.join(LAPTOP, "symbole", f"{vorn}{i}.ico")))

    def test_playlist_immer_vom_pc(self):
        import playlist_lokal
        import programm
        self.assertEqual(programm.playlist_seite(), playlist_lokal.ADRESSE)     # auch mit Board, der PC bleibt im Heimnetz

    def test_nicht_gefunden_richtig_zerlegen(self):
        fans = {"Esma": 900, "Muster": 50000, "Kanal": 0, "Lied": 90}.get
        for vorher, nachher in {
            ("", "Lied · A B, C D"): ("A B, C D", "Lied"),
            ("", "Lied - A B, DJ C x D"): ("A B, DJ C x D", "Lied"),
            ("", "A B - Lied"): ("A B", "Lied"),
            ("", "Lied (feat. A, B & C)"): ("A, B & C", "Lied"),
            ("Kanal", "Esma - Achtung (Bachata)"): ("Esma", "Achtung (Bachata)"),
            ("Kanal", "Lied - Muster"): ("Muster", "Lied"),
            ("", "Muster - Lied - DJ C Bachata Remix"): ("Muster", "Lied (DJ C Bachata Remix)"),
            ("", "360 (Bachata Version) - A B"): ("A B", "360 (Bachata Version)"),
            ("", "360 (Bachata Version) -A B & DJ C"): ("A B & DJ C", "360 (Bachata Version)"),
            ("", "Muster - Lied (DJ C Remix)"): ("Muster", "Lied (DJ C Remix)"),
            ("", "Lied - Muster (DJ C Bachata Remix)"): ("Muster", "Lied (DJ C Bachata Remix)"),
            ("", "A B - Lied (Cover) DJ C Bachata Remix"): ("A B", "Lied (Cover) DJ C Bachata Remix"),
            ("", "Muster - Lied (DJ C - Bachata Remix)"): ("Muster", "Lied (DJ C - Bachata Remix)"),
            ("", "Lied - Spanish Bachata Version Dj C x A B"): ("Dj C x A B", "Lied (Spanish Bachata Version Dj C x A B)"),
            ("", "Lied (Bachata Remix by DJ C)"): ("DJ C", "Lied (Bachata Remix by DJ C)"),
            ("", "Lied (Salsa Version)"): ("", "Lied (Salsa Version)"),
            ("Muster", "Lied - Teil Zwei"): ("Muster", "Lied - Teil Zwei"),        # bekannter Interpret bleibt
            ("Muster", "Lied (Remix)"): ("Muster", "Lied (Remix)"),
            ("Muster", "Lied (feat. A)"): ("Muster", "Lied (feat. A)"),
        }.items():
            self.assertEqual(songinfo.zerlegen(*vorher, lambda n: fans(n, 0)), nachher)
        self.assertEqual(songinfo.aufraeumen("DJ Tron", "malu sin nada dj tron bachata remix"), ("DJ Tron", "malu sin nada (DJ Tron Bachata Remix)"))
        for vorher, nachher in {("Muster, DJ Tron", "lied dj tron bachata remix"): "lied (DJ Tron Bachata Remix)",
                                ("Muster, DJ Tron", "lied zwei bachata remix by dj tron"): "lied zwei (DJ Tron Bachata Remix)",
                                ("Muster, DJ Sol", "Lied - DJ Sol Bachata Remix"): "Lied (DJ Sol Bachata Remix)",
                                ("Muster", "Lied - DJ Fremd Remix"): "Lied - DJ Fremd Remix",
                                ("Muster", "Lied _ leise"): "Lied"}.items():
            self.assertEqual(songinfo.aufraeumen(*vorher), (vorher[0], nachher))
        class Nur:
            mitwirkende = staticmethod(lambda t: t["alle"])
        a, b = ({"id": i, "titel": "Lied", "alle": w} for i, w in enumerate((["Muster"], ["Muster", "DJ Sol"])))
        self.assertIs(songinfo._mit_dj(Nur, "Muster, DJ Sol", a, {0: (2, a), 1: (1.5, b)}), b)
        self.assertIs(songinfo._mit_dj(Nur, "Muster", a, {0: (2, a), 1: (1.5, b)}), a)
        self.assertIs(songinfo._mit_dj(Nur, "Muster, DJ Mond", a, {0: (2, a), 1: (1.5, b)}), a)
        self.assertEqual(songinfo.bewerte("Muster, DJ Sol", "Lied (DJ Sol Bachata Remix)", 200, {"titel": "Lied", "namen": ["Muster"], "laenge": 200}), 0)
        self.assertIn("Muster Lied", songinfo.anfragen("Muster, DJ Sol", "Lied (DJ Sol Bachata Remix)"))
        self.assertEqual(songinfo.fassung("One Dance (Cover) DJ Sol Bachata Remix", "One Dance", ["Muster"]), ("DJ Sol Bachata Remix", "DJ Sol"))
        self.assertEqual(songinfo.aufraeumen("DJ Tron", "nico el lied cover"), ("DJ Tron", "nico el lied (Cover)"))
        self.assertIn("malu sin nada", songinfo.anfragen("DJ Tron", "malu sin nada (DJ Tron Bachata Remix)"))

    def test_fremde_schriften_erkennen(self):
        import schrift
        for t in ("שיר לדוגמה", "Lied أغنية", "测试", "Песня", "Bài thử"):
            self.assertTrue(schrift.fremd(t), t)
        for t in ("", "Größe Ñ ğ ș", "Song 🌍 ❤️", "N\u0303", "10 € – „x“"):
            self.assertFalse(schrift.fremd(t), t)
        self.assertTrue(schrift.rechts_nach_links("2025 שיר Remix"))
        self.assertFalse(schrift.rechts_nach_links("Remix שיר"))
        self.assertEqual(schrift.fuer("Song", "Jemand"), [])

    @unittest.skipUnless(os.name == "nt" or sys.platform == "darwin" and __import__("importlib.util").util.find_spec("AppKit"), "malt mit Windows oder macOS")
    def test_fremde_schriften_malen(self):
        import schrift
        for t in ("שיר", "测试歌曲", "เพลงที่", "شِيرٌ", "שיר ארוך " * 40):
            bilder = schrift.fuer(t, t)
            self.assertEqual([b[0] for _, b in bilder], [35, 47, 21, 27])
            for _, b in bilder:
                breit = b[2] | b[3] << 8
                self.assertEqual(len(b), 4 + (breit + 1) // 2 * b[0])
                self.assertLessEqual(breit, schrift.BREIT)
                self.assertTrue(any(b[4:]))
        self.assertEqual([schrift.fuer(t, "")[0][1][1] for t in ("שיר", "测试")], [1, 0])

    def test_playlist_vom_pc(self):
        import threading
        import urllib.error
        import urllib.request

        import playlist_lokal
        abend = {"laufend": {"zeit": "20:00", "interpret": "B", "titel": "Größe", "cover": "0000000a"}, "gespielt": []}
        s = playlist_lokal.dienst(lambda: abend, {"0000000a": b"\xff\xd8bild"}.get, 0, lambda: (83.4, 230, True), {"0000000a": b"\xff\xd8gross"}.get)
        threading.Thread(target=s.serve_forever, daemon=True).start()

        def hole(pfad, daten=None, **kopf):
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}/{pfad}", daten, kopf), timeout=5) as r:
                return r.read()
        try:
            with open(os.path.join(playlist_lokal.WEB, "playlist.html"), "rb") as f:
                self.assertEqual(hole("?lang=de"), f.read())        # genau die Seite vom Handy, nichts dazu
            self.assertEqual(json.loads(hole("api/liste")), {**abend, "gross": True})
            self.assertEqual(json.loads(hole("api/stelle")), {"ort": 83400, "laenge": 230000, "laeuft": True})
            self.assertEqual(playlist_lokal.stelle_json(None), b"null")
            self.assertEqual(hole("cover/0000000a.jpg"), b"\xff\xd8bild")
            self.assertEqual(hole("cover/0000000a-gross.jpg"), b"\xff\xd8gross")
            self.assertTrue(hole("font.woff2") and hole("icon.png") and hole("board.js") and hole("display.wasm") and hole("playlist.webmanifest"))
            hole("api/favoriten", b'[{"titel":"A","interpret":"B"}]')
            self.assertEqual(json.loads(hole("api/favoriten"))[0]["titel"], "A")
            for pfad, kopf in (("cover/0000000b.jpg", {}), ("cover/0000000b-gross.jpg", {}), ("..%2fREADME.md", {}), ("api/liste", {"Host": "boese.example"}), ("api/liste", {"Origin": "http://boese.example"})):
                with self.assertRaises(urllib.error.HTTPError):
                    hole(pfad, **kopf)
        finally:
            s.shutdown()
            s.server_close()

    def test_seite_ohne_serato(self):
        """Der Waechter liefert die Seite, solange Serato zu ist, und gibt den Anschluss an das Programm ab und zurueck."""
        import socket
        import time
        import urllib.request

        import playlist_lokal
        with socket.socket() as frei:
            frei.bind(("127.0.0.1", 0))
            port = frei.getsockname()[1]

        def liste(passt, bis=5):
            ende = time.monotonic() + bis
            while True:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/liste", timeout=2) as r:
                        d = json.load(r)
                    if passt(d):
                        return d
                except OSError:
                    pass
                self.assertLess(time.monotonic(), ende, "Seite nicht erreichbar")
                time.sleep(0.05)
        song = {"zeit": "20:00", "interpret": "B", "titel": "Größe", "cover": "0000000a"}
        abend = {"laufend": {**song, "warnung": 20}, "gespielt": [{**song, "titel": "Davor"}]}
        with tempfile.TemporaryDirectory() as ordner:
            ruhe = playlist_lokal.Ruheseite(ordner, port)
            ruhe.an()
            self.assertEqual(liste(lambda d: d["ruht"])["gespielt"], [])    # noch nie gespielt
            playlist_lokal.merken(abend, ordner)
            d = liste(lambda d: d["gespielt"])
            self.assertEqual(([s["titel"] for s in d["gespielt"]], d["laufend"], d["gross"]), (["Größe", "Davor"], None, False))
            self.assertIsNone(ruhe.bild("0000000a"))
            playlist_lokal.merken({"laufend": None, "gespielt": []}, ordner)            # neue Sitzung ohne Songs loescht nichts
            self.assertEqual(len(ruhe.liste()["gespielt"]), 2)
            for _ in range(3):                                              # Serato auf, Serato zu
                ruhe.aus()
                programm = playlist_lokal.dienst(lambda: abend, lambda k: None, port)       # sofort frei, sonst OSError
                playlist_lokal.oeffnen(lambda: programm)
                self.assertEqual(liste(lambda d: d["laufend"])["laufend"]["titel"], "Größe")
                ruhe.an()                                                   # noch belegt: wartet, bis das Programm weg ist
                time.sleep(0.1)
                programm.shutdown()
                programm.server_close()
                liste(lambda d: d.get("ruht"))
            ruhe.aus()
            ruhe.an()
            ruhe.aus()                                                      # sofort wieder aus: darf nicht haengen
            time.sleep(0.7)
            playlist_lokal.dienst(lambda: abend, lambda k: None, port).server_close()

    @unittest.skipUnless(os.name == "nt", "nur Windows")
    def test_taskleiste(self):
        import einstellungen as n
        import orte
        import taskleiste
        with tempfile.TemporaryDirectory() as ordner, mock.patch.object(orte, "privat", lambda: ordner):
            getan, neu = [], []
            s = taskleiste.Taskleiste(lambda: "aktiv", getan.append, lambda: neu.append(1), lambda: ["COM3"], lambda e: "de")
            self.assertTrue(s.bereit.wait(10), os.listdir(ordner))
            self.assertTrue(s.h and all(s.saetze[0] + s.saetze[1]), s.saetze)
            self.assertEqual({len(x) for x in s.saetze}, {taskleiste.RUHE + 1})     # das letzte: wartet auf Serato
            self.assertEqual((taskleiste.stufe_weiter(taskleiste.RUHE, False), taskleiste.stufe_weiter(taskleiste.RUHE, True)), (4, 4))
            unten = taskleiste.w.POINT(s.u.GetSystemMetrics(0) - 5, s.u.GetSystemMetrics(1) - 5)     # Klick in der Taskleiste
            m = taskleiste.Monitor(cbSize=ctypes.sizeof(taskleiste.Monitor))
            s.u.GetMonitorInfoW(s.u.MonitorFromPoint(unten, 2), ctypes.byref(m))
            self.assertLessEqual(s._frei(unten)[1], m.arbeit.bottom)
            self.assertEqual(s._frei(taskleiste.w.POINT(300, 300)), (300, 300))
            h = s._bau(n.menue(n.Einstellungen(), "aktiv", ["COM3"], "de"))
            self.assertEqual(s.u.GetMenuItemCount(ctypes.c_void_p(h)), len(n.menue(n.Einstellungen(), "aktiv", ["COM3"], "de")))
            s.u.PostMessageW(s.h, taskleiste.WM_COMMAND, n.WARNUNG + 45, 0)
            s.u.PostMessageW(s.h, taskleiste.WM_COMMAND, n.STANDBY, 0)
            ende = time.time() + 5
            while time.time() < ende and not getan:
                time.sleep(0.05)
            self.assertEqual((n.laden().warnung, getan, neu), (45, [n.STANDBY], [1]))
            s.zu()

    def test_ordner(self):
        import orte
        self.assertEqual(os.path.basename(orte.privat()), "privat")

    @unittest.skipUnless(os.name == "nt", "nur Windows")
    def test_gibt_es(self):
        self.assertFalse(waechter.gibt_es("serato-companion-test-2"))
        self.assertTrue(waechter.einmalig("serato-companion-test-2"))
        self.assertTrue(waechter.gibt_es("serato-companion-test-2"))


class NetzTest(unittest.TestCase):
    def test_zertifikate_werden_geprueft(self):
        import ssl
        tls = songinfo.Netz().tls
        self.assertEqual((tls.verify_mode, tls.check_hostname), (ssl.CERT_REQUIRED, True))


class UpdateTest(unittest.TestCase):
    ROH = b"Installer" * 100000

    def setUp(self):
        import hashlib
        import http.server
        import threading
        import aktualisieren
        self.a, test = aktualisieren, self
        self.fragen, self.code, self.datei = [], 200, self.ROH
        self.info = {"version": "0.5.10", "groesse": len(self.ROH), "sha256": hashlib.sha256(self.ROH).hexdigest()}

        class Dienst(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                test.fragen.append((self.path, dict(self.headers)))
                roh = json.dumps(test.info).encode() if self.path.endswith("version.json") else test.datei
                self.send_response(test.code)
                self.end_headers()                  # ohne Laenge: Ein Abbruch faellt nur beim Pruefen auf
                self.wfile.write(roh)
        self.dienst = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Dienst)
        threading.Thread(target=self.dienst.serve_forever, daemon=True).start()
        self.ordner = tempfile.TemporaryDirectory()
        self.serato, self.an, self.meldungen, self.gestartet = False, True, [], []
        self.u = self.neu("0.5.9")

    def tearDown(self):
        self.dienst.shutdown()
        self.dienst.server_close()
        self.ordner.cleanup()

    def neu(self, version):
        u = self.a.Updates(version, self.ordner.name, lambda: self.serato, lambda: self.an, self.meldungen.append, f"http://127.0.0.1:{self.dienst.server_port}/")

        def starten(datei):
            with open(datei, "rb") as f:
                self.gestartet.append(f.read())
            return type("P", (), {"wait": lambda s: 5})()
        u._starten = starten
        return u

    def test_version_als_zahl(self):
        z = self.a.zahlen
        self.assertGreater(z("0.4.23"), z("0.4.9"))
        self.assertEqual([z(x) for x in ("", "1.2", "1.2.3/../x", None, "v1.2.3")], [None] * 5)
        gut = dict(self.info)
        self.assertEqual(self.a.lies(json.dumps(gut)), gut)
        for k, v in (("version", "../1"), ("groesse", 10 ** 9), ("groesse", True), ("groesse", "5"), ("sha256", "abc"), ("sha256", 5)):
            self.assertIsNone(self.a.lies(json.dumps({**gut, k: v})), (k, v))
        self.assertIsNone(self.a.lies(b"<html>"))
        self.assertIsNone(self.a.lies(b"[]"))

    def test_sucht_einmal_am_tag_und_nie_bei_serato(self):
        t = 2e9
        self.serato = True
        self.u.suchen(t)
        self.serato, self.an = False, False
        self.u.suchen(t)
        self.assertEqual(self.fragen, [])
        self.an = True
        self.u.suchen(t)
        self.u.suchen(t + 3600)
        self.neu("0.5.9").suchen(t + 7200)              # auch nach einem Neustart
        self.assertEqual(len(self.fragen), 1)
        self.assertEqual({k.lower() for k in self.fragen[0][1]}, {"host", "user-agent", "accept-encoding", "connection"})
        self.assertEqual(self.fragen[0][1]["User-Agent"], "SeratoCompanion")        # nichts ueber den Nutzer
        self.u.suchen(t + 90000)
        self.assertEqual(len(self.fragen), 2)
        self.assertEqual(self.neu("0.5.9").neu()["version"], "0.5.10")
        self.assertIsNone(self.neu("0.5.10").neu())
        self.assertIsNone(self.neu("0.6.0").neu())      # nie zurueck

    def test_ohne_antwort(self):
        self.code = 404                                 # nichts freigegeben: das war die Frage fuer heute
        self.u.suchen(2e9)
        self.assertIsNone(self.u.neu())
        self.u.suchen(2e9 + 4000)
        self.assertEqual(len(self.fragen), 1)
        u = self.neu("0.5.9")
        u.releases, u.merk = "http://127.0.0.1:1/", {}
        u.suchen(2e9)
        self.assertEqual((u.neu(), u.nochmal, self.meldungen), (None, 2e9 + 3600, []))

    def test_installiert_nur_gepruefte_dateien(self):
        self.u.suchen(2e9)
        for datei in (self.ROH[:-1], self.ROH + b"x", b"X" + self.ROH[1:]):
            self.datei = datei
            self.u.installieren()
        self.assertEqual((self.gestartet, self.meldungen, self.u.laedt), ([], ["update_fehler"] * 3, False))
        self.datei = self.ROH
        self.u.installieren()
        self.assertEqual(self.gestartet, [self.ROH])
        self.info["version"] = "0.5.12"                 # seit der Suche kam noch eine: die neueste nehmen
        self.u.installieren()
        self.assertTrue(self.fragen[-1][0].endswith("/download/v0.5.12/SeratoCompanion-Setup.exe"))
        self.info["version"] = "0.5.10"
        self.u._merken(angebot=dict(self.info))
        self.u.installieren()
        self.assertTrue(self.fragen[-1][0].endswith("/download/v0.5.10/SeratoCompanion-Setup.exe"))

    def test_serato_geht_vor(self):
        self.u.suchen(2e9)
        self.serato = True
        self.u.installieren()
        self.assertEqual(len(self.fragen), 1)
        antworten = iter([False, False])
        self.u.serato = lambda: next(antworten, True)   # Serato startet waehrend des Ladens
        self.u.installieren()
        self.assertEqual((self.gestartet, self.meldungen, self.u.laedt), ([], [], False))

    def test_nach_dem_update(self):
        for version, meldungen in (("0.5.10", []), ("0.5.9", ["update_fehler"])):
            u = self.neu(version)
            u._merken(ziel="0.5.10")
            os.makedirs(os.path.join(self.ordner.name, "update"))
            u.aufraeumen()
            self.assertFalse(os.path.exists(os.path.join(self.ordner.name, "update")))
            self.assertEqual(self.meldungen, meldungen)
            self.neu(version).aufraeumen()              # nur einmal sagen
            self.assertEqual(self.meldungen, meldungen)


class SonginfoTest(unittest.TestCase):
    def test_aufraeumen(self):
        for roh, soll in {
            ("Band - Topic", "Band - Lied"): ("Band", "Lied"),
            ("", "Lied - schnell"): ("", "Lied"),
            ("X", "Lied - VERRY GOOD !!!"): ("X", "Lied"),
            ("X", "Lied (Letra) - Top"): ("X", "Lied"),
            ("X", "Lied #BACHATA 2024"): ("X", "Lied"),
            ("X", "Lied - Bachata 2025"): ("X", "Lied"),
            ("X", "Lied | Video Oficial (Bachata Version)"): ("X", "Lied (Bachata Version)"),
            ("X", "Lied (Y Remix) OFFICIAL VIDEO 2018"): ("X", "Lied (Y Remix)"),
            ("X", "Lied - Official Music Video"): ("X", "Lied"),
            ("X", "Lied [Visulaiser]"): ("X", "Lied"),
            ("X", "Lied (OFFICAL VIDEO)"): ("X", "Lied"),
            ("X", "Lied Visualizer"): ("X", "Lied"),
            ("X", "Lied Music Video 4K"): ("X", "Lied"),
            ("X", "Video Killed the Star"): ("X", "Video Killed the Star"),
            ("X", "Visual"): ("X", "Visual"),
            ("X", "Videoclip"): ("X", "Videoclip"),
            ("", "Jemand Lied BACHATA 2023"): ("", "Jemand Lied"),
            ("X", "Lied Video Lyrics - max. 95% Geschw."): ("X", "Lied"),
            ("Kanal", "Lied - Jemand | BCHTA RISING Vol. 2 (Official Lyric Video)"): ("Kanal", "Lied - Jemand"),
            ("A B (DJ C Bachata Remix)", "Lied (Bachata)"): ("A B", "Lied (DJ C Bachata Remix)"),
            ("A B, feat. DJ C Bachata Remix", "Lied (Bachata)"): ("A B", "Lied (DJ C Bachata Remix)"),
            ("DJ Tron", "Karla Mund, DJ Tron - Lied"): ("Karla Mund, DJ Tron", "Lied"),
            ("Kiko Ultra Official", "Lied - Marius feat Kiko Ultra"): ("Marius feat Kiko Ultra", "Lied"),
            ("Monte", "MONTE MAGDA & VALERIA - LIED"): ("Monte", "MONTE MAGDA & VALERIA - LIED"),
            ("DJ Sol", "Tatjana - Lied (DJ Sol Bachata Remix)"): ("DJ Sol", "Tatjana - Lied (DJ Sol Bachata Remix)"),
            ("X", "Lied (Bachata 2024\U0001F30D) - START"): ("X", "Lied"),
            ("A & B A & B A & B", "Lied"): ("A & B", "Lied"),
            ("X", "Lied (Bachata Version) - slow"): ("X", "Lied (Bachata Version)"),
            ("X", "Slow"): ("X", "Slow"), ("X", "Top (Remix)"): ("X", "Top (Remix)"), ("X", "Ay! No"): ("X", "Ay! No"),
        }.items():
            self.assertEqual(songinfo.aufraeumen(*roh), soll)

    def wert(self, interpret, titel, laenge, t, name, l):
        return songinfo.bewerte(interpret, titel, laenge, {"titel": t, "namen": [name], "laenge": l})

    def test_nur_sichere_treffer(self):
        self.assertGreater(self.wert("", "Limbo · Müller", 180, "Limbo", "Muller", 181), 1)
        self.assertEqual(self.wert("Müller", "Limbo", 180, "Limbo", "Meier", 180), 0)         # anderer Interpret
        self.assertEqual(self.wert("Müller", "Limbo", 180, "Tango", "Müller", 180), 0)        # anderer Titel
        self.assertEqual(self.wert("Müller", "Limbo", 180, "Limbo", "Müller", 240), 0)        # andere Laenge
        self.assertEqual(self.wert("Müller", "Limbo", 180, "Limbo (Remix)", "Müller", 190), 0)
        self.assertGreater(self.wert("Müller", "Limbo (Remix)", 180, "Limbo (Remix)", "Müller", 181), 1)

    def test_unsicher_gibt_den_aehnlichsten(self):
        class Netz:
            def deezer(self, text):
                return [{"titel": t, "namen": [n], "laenge": l, "cover": ""} for t, n, l in (
                    ("Limbo", "Meier", 100), ("Limbo", "Müller", 300), ("Tango", "Müller", 180))]
            apple = deezer
            def mitwirkende(self, t): return t["namen"]

        s = songinfo.suche(Netz(), "Müller", "Limbo", 180)      # Laenge passt nicht, Name und Titel schon
        self.assertEqual((s["titel"], s["interpret"]), ("Limbo", "Müller"))
        self.assertIsNone(songinfo.suche(Netz(), "Q", "Ganz etwas anderes", 180))
        self.assertEqual(songinfo.suche(Netz(), "Schulze", "Limbo", 700)["interpret"], "Schulze")

    def test_suche_im_hintergrund(self):
        class Netz:
            da, anfragen = False, 0

            def deezer(self, text):
                self.anfragen += 1
                if not self.da:
                    raise OSError("kein Internet")
                return [{"titel": "Limbo", "namen": ["Müller"], "laenge": 240, "cover": "u"}] if "Limbo" in text else []

            def apple(self, text): return []
            def mitwirkende(self, t): return ["Müller", "Meier"]
            def bild(self, url): return b"\xff\xd8bild"
            grosse = 0

            def grossbild(self, url):
                self.grosse += 1
                return b"\xff\xd8gross" if url == "u" and self.da else None

        netz = Netz()
        with tempfile.TemporaryDirectory() as ordner:
            s = songinfo.Songinfo(ordner, netz, lambda: T)
            gut, fremd = e(1, T, a="Müller", t="Müller - Limbo - gut"), e(2, T, a="Q", t="Nix")
            s.vormerken([gut, fremd])
            self.assertFalse(s.eins())
            self.assertEqual(s.name(gut), ("Müller", "Limbo", ""))
            netz.da = True
            self.assertTrue(s.eins() and s.eins())
            interpret, titel, cover = s.name(gut)
            self.assertEqual((interpret, titel, s.bild(cover)), ("Müller, Meier", "Limbo", b"\xff\xd8bild"))
            self.assertEqual(s.name(fremd), ("Q", "Nix", ""))
            vorher = netz.anfragen      # beide sind gemerkt, auch nach einem Neustart
            s = songinfo.Songinfo(ordner, netz, lambda: T)
            s.vormerken([gut, fremd])
            self.assertTrue(s.eins())
            self.assertEqual((netz.anfragen, s.name(gut)[2]), (vorher, cover))
            self.assertIsNone(s.bild("../songs"))
            for x in ("../songs", "0000000b"):
                self.assertIsNone(s.grossbild(x))
            for d in s.bekannt.values():
                d.pop("url", None)              # von einer aelteren Fassung gemerkt: Die Adresse wird nachgeholt
            netz.da = False
            self.assertIsNone(s.grossbild(cover))
            netz.da = True
            self.assertIsNone(s.grossbild(cover))       # erst nach zehn Minuten wieder versuchen
            s.ohne_gross.clear()
            self.assertEqual([s.grossbild(cover), s.grossbild(cover), netz.grosse], [b"\xff\xd8gross"] * 2 + [1])
            self.assertEqual(os.listdir(os.path.join(ordner, "cover")), [cover + ".jpg"])      # nichts davon auf der Festplatte
            for n in range(3):                  # drei weitere Songs: Das erste grosse Cover ist wieder weg
                k = s._cover_ablegen(b"\xff\xd8" + bytes([n]))
                s.bekannt[str(n)] = {"titel": "t", "interpret": "i", "cover": k, "zeit": T, "url": "u"}
                self.assertTrue(s.grossbild(k))
            self.assertEqual((len(s.grosse), cover in s.grosse), (2, False))


if __name__ == "__main__":
    unittest.main()
