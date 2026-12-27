import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HIER, os.path.dirname(HIER)]
import companion
import kuenstlich
import liste
import qr
import server
from verlauf import Eintrag, Verlauf

T = 1_800_000_000


def e(i, start, gespielt=True, ende=0, a="A", t=None, laenge=240):
    return Eintrag(i, gespielt, start, ende, a, t or f"Song {i}", laenge)


class ListeTest(unittest.TestCase):
    def bilde(self, eintraege, jetzt=T, beobachtet=None, versteckt=()):
        return liste.bilde(eintraege, beobachtet or {}, set(versteckt), jetzt)

    def test_nur_geladene_songs_fehlen(self):
        lauf, alt = self.bilde([e(1, T - 300), e(2, T - 60), e(3, T - 10, gespielt=False)])
        self.assertEqual((lauf.id, [s.id for s in alt]), (2, [1]))

    def test_beobachtete_zeit_schlaegt_ladezeit(self):
        # Song 1 wurde zuerst geladen, aber erst nach Song 2 abgespielt
        lauf, alt = self.bilde([e(1, T - 500), e(2, T - 400)], beobachtet={1: T - 50})
        self.assertEqual((lauf.id, lauf.zeit, alt[0].id), (1, T - 50, 2))

    def test_vom_deck_genommen_laeuft_nicht(self):
        self.assertEqual(self.bilde([e(1, T - 100, ende=T - 5)])[0], None)

    def test_liegen_gelassener_song_laeuft_nicht_ewig(self):
        self.assertIsNotNone(self.bilde([e(1, T - 400)])[0])
        lauf, alt = self.bilde([e(1, T - 500)])
        self.assertEqual((lauf, len(alt)), (None, 1))

    def test_doppelt_nacheinander_zaehlt_einmal(self):
        lauf, alt = self.bilde([e(1, T - 300, t="X"), e(2, T - 100, t="X")])
        self.assertEqual((lauf.id, lauf.zeit, alt), (1, T - 300, []))

    def test_nur_der_aktuelle_abend(self):
        lauf, alt = self.bilde([e(1, T - 90000), e(2, T - 7000), e(3, T - 100)])
        self.assertEqual((lauf.id, [s.id for s in alt]), (3, [2]))
        self.assertEqual(self.bilde([e(1, T - 50000)]), (None, []))
        self.assertEqual(self.bilde([]), (None, []))

    def test_youtube_reste(self):
        self.assertEqual(liste.huebsch("Band - Topic", "Band - Lied"), ("Band", "Lied"))
        self.assertEqual(liste.huebsch("", "A - B"), ("", "A - B"))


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
        self.zustand = os.path.join(self.tmp.name, "privat", "z.json")
        self.jetzt = T
        self.c = self.neu()

    def tearDown(self):
        self.db.close()
        self.quelle.schliessen()
        self.tmp.cleanup()

    def neu(self):
        return companion.Companion(self.quelle, self.zustand, "http://127.0.0.1/", lambda: self.jetzt)


class DatenbankTest(MitDatenbank, unittest.TestCase):
    def test_wal_und_uebergang_auf_gespielt(self):
        self.c.pruefen()
        i = kuenstlich.laden(self.db, T - 120, "A", "Neu")
        self.c.pruefen()
        self.assertIsNone(self.c.fehler)
        self.assertEqual(self.c.fuer_gaeste(), {"laufend": None, "gespielt": []})
        self.db.execute("UPDATE history_entry SET played=1 WHERE id=?", (i,))
        self.c.pruefen()
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["titel"], "Neu")
        self.assertEqual(self.c.beobachtet, {i: T})
        zweiter = self.neu()    # Neustart: Zeit bleibt erhalten
        self.assertEqual(zweiter.beobachtet, {i: T})

    def test_unveraendert_wird_nicht_neu_gelesen(self):
        self.assertIsNotNone(self.quelle.neu())
        self.assertIsNone(self.quelle.neu())

    def test_liest_ohne_spuren(self):
        kuenstlich.laden(self.db, T, "A", "B", 1)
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
        kuenstlich.laden(self.db, T, "", "", 1, datei="C:\\Users\\Privat\\Lied.mp3")
        self.c.pruefen()
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["titel"], "Lied")

    def test_fehler_behaelt_liste(self):
        kuenstlich.laden(self.db, T, "A", "B", 1)
        self.c.pruefen()
        self.quelle.pfad += ".weg"
        self.c.pruefen()
        self.assertIn("FileNotFoundError", self.c.fehler)
        self.assertEqual(self.c.fuer_gaeste()["laufend"]["titel"], "B")
        self.assertNotIn("fehler", self.c.fuer_gaeste())


class ServerTest(MitDatenbank, unittest.TestCase):
    def setUp(self):
        super().setUp()
        kuenstlich.beispielabend(self.db, T)
        self.c.pruefen()
        self.server = [server.starte(self.c, "127.0.0.1", 0, h) for h in (server.GaesteHandler, server.PcHandler)]
        for s in self.server:
            threading.Thread(target=s.serve_forever, daemon=True).start()
        self.gast, self.pc = [s.server_address[1] for s in self.server]

    def tearDown(self):
        for s in self.server:
            s.shutdown()
            s.server_close()
        super().tearDown()

    def ruf(self, port, methode, pfad, daten=None, **kopf):
        v = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        kopf = {k.replace("_", "-"): w for k, w in kopf.items()}
        if daten is not None:
            kopf.setdefault("Content-Type", "application/json")
        v.request(methode, pfad, None if daten is None else json.dumps(daten), kopf)
        a = v.getresponse()
        text = a.read().decode("utf-8")
        v.close()
        return a.status, text

    def test_gast_sieht_nur_oeffentliches(self):
        status, text = self.ruf(self.gast, "GET", "/api/liste")
        d = json.loads(text)
        self.assertEqual((status, len(d["gespielt"]), set(d), set(d["laufend"])),
                         (200, 9, {"laufend", "gespielt"}, {"zeit", "interpret", "titel"}))
        self.assertNotIn("Geheim", text)

    def test_gast_kann_nichts_steuern(self):
        for methode in ("POST", "PUT", "DELETE"):
            self.assertEqual(self.ruf(self.gast, methode, "/api/ausblenden", {"id": 1, "aus": True})[0], 501)
        self.assertEqual(self.c.versteckt, set())
        for pfad in ("/pc.html", "/../companion.py", "/..%2fcompanion.py", "/api/ausblenden"):
            self.assertEqual(self.ruf(self.gast, "GET", pfad)[0], 404)

    def test_ausblenden_und_wieder_ein(self):
        d = json.loads(self.ruf(self.pc, "GET", "/api/liste")[1])
        lauf, erster = d["laufend"]["id"], d["gespielt"][0]["id"]
        for i in (lauf, erster):
            self.assertEqual(self.ruf(self.pc, "POST", "/api/ausblenden", {"id": i, "aus": True})[0], 200)
        g = self.c.fuer_gaeste()
        self.assertEqual((g["laufend"], len(g["gespielt"])), (None, 8))
        self.assertEqual(self.neu().versteckt, {lauf, erster})
        self.ruf(self.pc, "POST", "/api/ausblenden", {"id": lauf, "aus": False})
        self.assertIsNotNone(self.c.fuer_gaeste()["laufend"])

    def test_pc_seite_weist_fremde_ab(self):
        d = {"id": 1, "aus": True}
        self.assertEqual(self.ruf(self.pc, "GET", "/api/liste", Host="boese.example")[0], 403)
        self.assertEqual(self.ruf(self.pc, "POST", "/api/ausblenden", d, Origin="http://boese.example")[0], 403)
        self.assertEqual(self.ruf(self.pc, "POST", "/api/ausblenden", d, Content_Type="text/plain")[0], 403)
        for falsch in ({}, [], {"id": "1", "aus": True}, {"id": 1, "aus": 1}):
            self.assertEqual(self.ruf(self.pc, "POST", "/api/ausblenden", falsch)[0], 400)
        self.assertEqual(self.c.versteckt, set())

    def test_seiten(self):
        for port in (self.gast, self.pc):
            for pfad in ("/", "/?lang=en", "/font.woff2", "/qr.svg"):
                v = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                v.request("GET", pfad)
                a = v.getresponse()
                self.assertEqual((a.status, len(a.read()) > 500), (200, True))
                v.close()


if __name__ == "__main__":
    unittest.main()
