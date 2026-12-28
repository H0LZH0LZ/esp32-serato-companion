"""Prueft den Firmware-Code am PC: Uebertragung vom Laptop-Programm und Bilder des Displays.

  python tests/test_display.py            Tests
  python tests/test_display.py --bilder   zusaetzlich docs/img/display-*.png neu erzeugen

Braucht einen C++-Compiler (g++, clang++ oder Umgebungsvariable CXX).
"""
import glob
import json
import os
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "laptop"), os.path.join(ROOT, "laptop", "tests"), os.path.join(ROOT, "tools")]
import anzeige  # noqa: E402
import companion  # noqa: E402
import kuenstlich  # noqa: E402
import qr  # noqa: E402
import simulator  # noqa: E402
import verlauf  # noqa: E402

CXX = next((c for c in (os.environ.get("CXX"), shutil.which("g++"), shutil.which("clang++"),
                        *glob.glob(r"C:\Program Files*\Dev-Cpp\MinGW64\bin\g++.exe")) if c), None)
TMP = tempfile.TemporaryDirectory()
HOST = os.path.join(TMP.name, "host.exe")
W, H = 320, 170
with open(os.path.join(ROOT, "tests", "cover.jpg"), "rb") as f:
    COVER = f.read()       # kuenstlich: links rot, rechts blau


def setUpModule():
    if not CXX:
        raise unittest.SkipTest("kein C++-Compiler gefunden")
    umgebung = dict(os.environ, PATH=os.path.dirname(CXX) + os.pathsep + os.environ["PATH"])
    quellen = [os.path.join(ROOT, *p.split("/")) for p in (
        "tests/host.cpp", "playlist_display/feed.cpp", "playlist_display/screen.cpp", "playlist_display/canvas.cpp",
        "playlist_display/cover.cpp", "playlist_display/tjpgd.c")]
    subprocess.run([CXX, "-std=c++11", "-O1", "-Wall", "-static", *quellen, "-o", HOST], check=True, env=umgebung)


def bild(titel, interpret, *optionen):
    text, ziel = os.path.join(TMP.name, "text"), os.path.join(TMP.name, "bild")
    with open(text, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{titel}\n{interpret}")
    subprocess.run([HOST, "bild", ziel, text, *optionen], check=True)
    with open(ziel, "rb") as f:
        return struct.unpack(f"<{W * H}H", f.read())


def png(pfad, px, zoom=2):
    zeilen = b""
    for y in range(H):
        z = b"".join(bytes(((p >> 11) * 255 // 31, (p >> 5 & 63) * 255 // 63, (p & 31) * 255 // 31)) * zoom
                     for p in px[y * W:(y + 1) * W])
        zeilen += (b"\0" + z) * zoom
    teil = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(pfad, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + teil(b"IHDR", struct.pack(">IIBBBBB", W * zoom, H * zoom, 8, 2, 0, 0, 0))
                + teil(b"IDAT", zlib.compress(zeilen, 9)) + teil(b"IEND", b""))


class Port:
    """Tut fuer das Laptop-Programm so, als waere der Firmware-Code ein USB-Anschluss."""

    def __init__(self, stoeren=False):
        self.p = subprocess.Popen([HOST], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.stoeren = stoeren

    def write(self, roh):
        if self.stoeren and len(roh) > 60:
            roh, self.stoeren = roh[:50] + b"#" + roh[51:], False
        self.p.stdin.write(roh)
        self.p.stdin.flush()

    def readline(self):
        return self.p.stdout.readline()

    def webseite(self):
        self.write(b"\x01")
        return json.loads(self.readline())

    def close(self):
        self.p.stdin.close()
        self.p.wait()
        self.p.stdout.close()


def liste(anzahl):
    return {"laufend": {"zeit": "21:00", "interpret": "Müller", "titel": "Canción \"Ñ\"\nzwei"},
            "gespielt": [{"zeit": "20:00", "interpret": "찬별", "titel": f"Söng {i} 🌍"} for i in range(anzahl)]}


class UebertragungTest(unittest.TestCase):
    def setUp(self):
        self.port = Port()
        self.v = anzeige.Verbindung(self.port)

    def tearDown(self):
        self.port.close()

    def test_alle_groessen(self):
        self.v.hallo()
        for n in (0, 1, 14, 15, 16, 200):
            self.assertTrue(self.v.abgleichen(anzeige.daten(liste(n))))
            self.assertFalse(self.v.abgleichen(anzeige.daten(liste(n))))
            self.assertEqual(self.port.webseite(), liste(n))

    def test_genaue_blockgrenze(self):
        for ziel in (1023, 1024, 1025, 2048):
            leer = anzeige.daten({"laufend": None, "gespielt": [{"titel": ""}]})
            l = {"laufend": None, "gespielt": [{"titel": "x" * (ziel - len(leer))}]}
            self.assertEqual(len(anzeige.daten(l)), ziel)
            self.assertTrue(self.v.abgleichen(anzeige.daten(l)))
            self.assertEqual(self.port.webseite(), l)

    def test_zu_lange_liste_verliert_die_aeltesten(self):
        roh = anzeige.daten(liste(3000))
        self.assertLessEqual(len(roh), anzeige.MAX_DATEN)
        self.assertTrue(self.v.abgleichen(roh))
        self.assertEqual(self.port.webseite()["gespielt"][0], liste(1)["gespielt"][0])

    def test_uebertragungsfehler(self):
        self.v.abgleichen(anzeige.daten(liste(2)))
        self.port.stoeren = True
        with self.assertRaises(OSError):
            self.v.abgleichen(anzeige.daten(liste(5)))
        self.assertEqual(self.port.webseite(), liste(2))        # alte Liste bleibt
        self.assertTrue(self.v.abgleichen(anzeige.daten(liste(5))))

    def test_cover(self):
        bilder = {f"{i:08x}": bytes([0xFF, 0xD8, 1, 2, 10, 13, i]) * (150 + 700 * i) for i in range(4)}
        roh = anzeige.daten(liste(2))
        self.assertTrue(self.v.abgleichen(roh, ["00000003", "00000001", "00000003", "0000000f"], bilder.get))
        self.assertEqual(self.v.cover, ["00000001", "00000003"])        # neuestes zuletzt, fehlendes uebergangen
        self.port.write(b"\x02")
        kennung, laenge, crc = self.port.readline().split()
        self.assertEqual((kennung, int(laenge), int(crc, 16)),
                         (b"00000003", len(bilder["00000003"]), zlib.crc32(bilder["00000003"])))
        self.assertEqual(self.port.webseite(), liste(2))
        self.assertFalse(self.v.abgleichen(roh, ["00000002", "00000001"], bilder.get))
        self.assertEqual(self.v.cover, ["00000001", "00000003", "00000002"])

    def test_unsinn(self):
        for z in (b"SC1 0 0\n", b"SC1 99999999 0\n", b"SC1 x\n", b"COV ../../ab 5 0\n", b"COV 0123 5 0\n", b"COV 00000001 99999 0\n"):
            self.port.write(z)
            self.assertEqual(self.port.readline(), b"ERR\n")
        self.port.write(b"\x00\xff" * 500 + b"\n")
        self.v.hallo()


class KetteTest(unittest.TestCase):
    """Vom Eintrag in Seratos Datenbank bis zur Antwort des Boards, mit dem echten Code beider Seiten."""

    def test_ganzer_weg(self):
        with tempfile.TemporaryDirectory() as ordner:
            db = kuenstlich.anlegen(os.path.join(ordner, "m.sqlite"))
            quelle, uhr = verlauf.Verlauf(os.path.join(ordner, "m.sqlite")), [1_800_000_000]
            c = companion.Companion(quelle, os.path.join(ordner, "p"), lambda: uhr[0])
            port = Port()
            v = anzeige.Verbindung(port)
            v.hallo()

            def runde():
                c.pruefen()
                self.assertIsNone(c.fehler)
                v.abgleichen(anzeige.daten(c.fuer_gaeste()))
                s = port.webseite()
                return s["laufend"] and s["laufend"]["titel"], [g["titel"] for g in s["gespielt"]]

            self.assertEqual(runde(), (None, []))
            a = kuenstlich.laden(db, uhr[0], "X", "Eins", laenge=200)
            self.assertEqual(runde(), (None, []))               # nur geladen
            db.execute("UPDATE history_entry SET played=1 WHERE id=?", (a,))
            runde()
            uhr[0] += 60
            self.assertEqual(runde(), ("Eins", []))
            b = kuenstlich.laden(db, uhr[0], "X", "Zwei", deck="2")
            db.execute("UPDATE history_entry SET played=1 WHERE id=?", (b,))
            runde()
            uhr[0] += 70
            self.assertEqual(runde(), ("Eins", []))             # Zwei wird noch vorgehoert
            db.execute("UPDATE history_entry SET end_time=? WHERE id=?", (uhr[0], a))
            self.assertEqual(runde(), ("Zwei", ["Eins"]))
            port.close()
            quelle.schliessen()
            db.close()

    def test_datenbank_unter_last(self):
        """Serato schreibt pausenlos und raeumt auf, waehrend wir lesen: kein Fehler, kein Stau, keine halben Daten."""
        with tempfile.TemporaryDirectory() as ordner:
            pfad = os.path.join(ordner, "m.sqlite")
            kuenstlich.anlegen(pfad).close()
            schluss, probleme, laengste = threading.Event(), [], [0]

            def serato():
                db = sqlite3.connect(pfad, isolation_level=None, timeout=0)     # 0: jede Sperre von uns faellt auf
                n = 0
                while not schluss.is_set():
                    n += 1
                    t = time.perf_counter()
                    try:
                        db.execute("BEGIN IMMEDIATE")
                        for _ in range(5):
                            kuenstlich.laden(db, 1_800_000_000 + n, "X", f"Song {n}" + "x" * 500, 1)
                        db.execute("COMMIT")
                        if n % 20 == 0:
                            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    except sqlite3.Error as e:
                        probleme.append(repr(e))
                        return
                    laengste[0] = max(laengste[0], time.perf_counter() - t)
                    time.sleep(0.005)       # ohne Pause raeumt er alle 30 ms auf, schneller als jedes Kopieren: Dann liest niemand je etwas
                db.close()

            schreiber = threading.Thread(target=serato)
            schreiber.start()
            quelle, gelesen, ende = verlauf.Verlauf(pfad), 0, time.time() + 6
            try:
                while time.time() < ende:
                    e = quelle.neu()
                    if e:
                        gelesen += 1
                        self.assertEqual(len(e) % 5, 0)         # nie eine halbe Transaktion
                        self.assertEqual([x.id for x in e], list(range(e[0].id, e[0].id + len(e))))
            finally:
                schluss.set()
                schreiber.join()
                quelle.schliessen()
            self.assertEqual(probleme, [])
            self.assertGreater(gelesen, 0)
            print(f"[{gelesen}x gelesen, laengstes Schreiben {laengste[0] * 1000:.0f} ms]", end=" ")

    def test_zufallsdaten(self):
        cover = os.path.join(TMP.name, "cover.jpg")
        with open(cover, "wb") as f:
            f.write(COVER)
        self.assertEqual(subprocess.run([HOST, "stress", cover], capture_output=True, text=True).stdout.strip(), "gut")


class SimulatorTest(unittest.TestCase):
    def test_vom_kabel_bis_zum_browser(self):
        import urllib.error
        import urllib.request

        class Echt:
            fehler = None
            stelle = staticmethod(lambda: (10, 200, False))
            fuer_gaeste = staticmethod(lambda: {"laufend": {"zeit": "20:00", "interpret": "B", "titel": "A", "cover": "0000000a"}, "gespielt": []})

            class info:
                bild = staticmethod(lambda kennung: b"\xff\xd8bild")

        with tempfile.TemporaryDirectory() as ordner:
            sim = simulator.Simulation(simulator.uebersetze(ordner), Echt)
            server = simulator.dienst(sim, 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()

            def hole(pfad, daten=None, **kopf):
                a = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/{pfad}", daten, kopf)
                with urllib.request.urlopen(a, timeout=5) as r:
                    return r.read()
            try:
                def zeigt(*a):          # Name und IP-Adresse wechseln sich ab
                    a += ("stelle", "10000", "200000") if "song" in a else ()
                    # Links tanzt ohne Cover der Equalizer, in der Ansicht mit Cover zaehlt darum nur der Text rechts
                    rechts = (lambda px: [p for i, p in enumerate(px) if i % W > 165]) if a[2:4] == ("ansicht", "2") else tuple
                    return rechts(struct.unpack(f"<{W * H}H", hole("bild"))) in (rechts(bild(*a)), rechts(bild(*a, "ip")))
                self.assertNotEqual(bild("", ""), bild("", "", "ip"))
                self.assertTrue(zeigt("", ""))
                sim.anzeige.starten()
                ende = time.time() + 8
                while zeigt("", "") and time.time() < ende:
                    time.sleep(0.1)
                self.assertTrue(zeigt("A", "B"))
                self.assertEqual(json.loads(hole("playlist/api/liste"))["laufend"]["titel"], "A")
                self.assertEqual(hole("playlist/cover/0000000a.jpg"), b"\xff\xd8bild")
                for taste, *ansicht in (("boot", "ansicht", "1"), ("boot", "ansicht", "2"), ("boot", "song"), ("key-lang", "song", "grau"),
                                        ("key-lang", "song", "hell"), ("boot-lang", "ansicht", "0", "hell"), ("key", "ansicht", "0", "hell", "de")):
                    hole(taste, b"")
                    self.assertTrue(zeigt("A", "B", *ansicht), (taste, ansicht))
                hole("playlist/api/favoriten", b'[{"titel":"A","interpret":"B"}]')
                self.assertEqual(json.loads(hole("playlist/api/favoriten")), [{"titel": "A", "interpret": "B"}])
                with self.assertRaises(urllib.error.HTTPError):
                    hole("playlist/api/favoriten", b"Unsinn")
                hole("playlist/api/favoriten", b"[]")
                self.assertEqual(hole("playlist/api/favoriten"), b"")
                for kopf in ({"Host": "boese.example"}, {"Origin": "http://boese.example"}):
                    with self.assertRaises(urllib.error.HTTPError):
                        hole("stand", **kopf)
            finally:
                sim.kabel = False
                server.shutdown()
                server.server_close()
                time.sleep(0.2)
                sim.board.aus()


class BildTest(unittest.TestCase):
    def code(self, px, text, punkt):
        soll, m, links, oben = qr.matrix(text), 6, 10, 10       # 6 Punkte je Modul, gross genug zum Scannen
        n = len(soll)
        ist = [[px[(oben + y * m + m // 2) * W + links + x * m + m // 2] == punkt for x in range(n)] for y in range(n)]
        self.assertEqual(ist, soll)
        for i in range(-10, n * m + 10):                        # ruhiger Rand: zwei Module rundherum frei
            for d in range(1, 11):
                for x, y in ((links + i, oben - d), (links + i, oben + n * m + d - 1), (links - d, oben + i), (links + n * m + d - 1, oben + i)):
                    self.assertNotEqual(px[y * W + x], punkt)

    def test_qr_codes(self):
        self.code(bild("A", "B"), "WIFI:T:nopass;S:Playlist;;", 0xFFFF)
        self.code(bild("A", "B", "hell"), "WIFI:T:nopass;S:Playlist;;", 0)
        self.code(bild("A", "B", "grau"), "WIFI:T:nopass;S:Playlist;;", 0xFFFF)

    def test_nichts_ragt_hinaus(self):
        leer = bild("", "")
        for t in ("W" * 80, "Donaudampfschifffahrtsgesellschaftskapitän", "ÄÖÜ ÅÇÉ " * 20, "a", "🌍", " "):
            for i in ("", "M" * 90, "찬별"):
                px = bild(t, i)
                self.assertTrue(all(px[y * W + x] == leer[y * W + x] for y in range(H) for x in range(W - 3, W)), t)
                self.assertTrue(all(px[y * W + x] == leer[y * W + x] for y in (0, H - 1) for x in range(W)), t)

    def test_song_ansicht(self):
        def rand(px):       # der weisse Balken links darf bis oben und unten reichen
            return {px[y * W + x] for y in range(H) for x in range(W) if (y in (0, H - 1) and x > 10) or x > W - 8 or x < 5}
        for t in ("", "W" * 80, "Donaudampfschifffahrtsgesellschaftskapitän", "ÄÖÜ ÅÇÉgjpq " * 20, "Kurz"):
            for i in ("", "Mgjpq" * 30):
                px = bild(t, i, "song")
                grund = {px[y * W + x] for y in range(H) for x in range(4)}         # leicht gerastert, darum mehrere Werte
                self.assertLessEqual(rand(px), grund, (t, i))                       # nichts ragt an den Rand
        self.assertEqual(bild("", "", "song"), bild("", "", "song", "de"))      # Lautsprecher statt Text
        self.assertGreater(len(set(bild("", "", "song"))), 8)
        self.assertEqual(len({bild("", ""), bild("", "", "de"), bild("", "", "es")}), 3)     # drei Sprachen

    def test_lauftext(self):
        kurz, lang = ("Kurz", "B"), ("Ein wirklich sehr langer Titel, der niemals in zwei Zeilen passt (Extended Club Remix)", "B")
        for ansicht in ((), ("song",)):
            z = lambda t, ms: bild(*t, *ansicht, "zeit", str(ms))
            self.assertEqual(z(kurz, 0), z(kurz, 9000))
            self.assertEqual(z(lang, 0), z(lang, 2400))         # erst lesen lassen
            self.assertNotEqual(z(lang, 0), z(lang, 3500))
        a, b = z(lang, 5000), bild(*lang, "zeit", "5000")
        # Titel und Interpret laufen zusammen los, auch in jeder weiteren Runde
        beide = (lang[0], "Interpret Eins, Interpret Zwei, Interpret Drei, Interpret Vier und noch einer")
        nur = lambda px, von, bis: [px[y * W + x] for y in range(von, bis) for x in range(20, W)]
        bilder = [bild(*beide, "song", "zeit", str(ms)) for ms in range(0, 70000, 250)]
        ruhe = lambda von, bis: [nur(x, von, bis) == nur(bilder[0], von, bis) for x in bilder]
        titel, wer = ruhe(20, 85), ruhe(110, 135)
        starts = lambda r: [i for i in range(1, len(r)) if r[i - 1] and not r[i]]
        self.assertGreater(len(starts(titel)), 1)
        self.assertEqual(starts(titel), starts(wer))
        n = 165                                                 # der QR-Code links bleibt unberuehrt
        self.assertTrue(all(b[y * W + x] == bild(*kurz)[y * W + x] for y in range(0, H, 40) for x in range(n)))

    def test_cover(self):
        pfad = os.path.join(TMP.name, "cover.jpg")
        with open(pfad, "wb") as f:
            f.write(COVER)
        px = bild("A", "B", "cover", pfad)
        rot = [p >> 11 for p in (px[85 * W + 40], px[85 * W + 115])]
        self.assertGreater(rot[0], 25)                          # links rot, rechts blau
        self.assertLess(rot[1], 6)
        self.assertNotEqual(px, bild("A", "B"))
        with open(pfad, "wb") as f:
            f.write(COVER[:200])
        self.assertEqual(bild("A", "B", "cover", pfad), bild("A", "B"))     # kaputt: kein halbes Bild
        self.assertNotEqual(bild("A", "B", "platzhalter"), bild("A", "B"))
        self.assertEqual(bild("", "", "platzhalter")[W * 20:W * 60], bild("", "")[W * 20:W * 60])     # ohne Song immer der QR-Code

    def test_wechsel_wartet_auf_lauftext(self):
        def wechsel(titel, wer):
            datei = os.path.join(TMP.name, "text")
            with open(datei, "w", encoding="utf-8", newline="\n") as f:
                f.write(f"{titel}\n{wer}")
            zeilen = subprocess.run([HOST, "wechsel", datei], capture_output=True, text=True).stdout.split("\n")[:-1]
            return [tuple(map(int, z.split())) for z in zeilen]
        self.assertEqual({(t // 100, lief) for t, lief in wechsel("SIRI", "Ledes")}, {(60, 0)})
        mittel = wechsel("Ein Titel mit etwas Text", "Ledes")
        self.assertGreater(len(mittel), 4)
        self.assertEqual({lief for _, lief in mittel}, {0})             # nie mitten im Lauftext
        self.assertTrue(all(6000 <= t < 20000 for t, _ in mittel))
        lang = wechsel("Ein unendlich langer Titel " * 8, "Ledes")
        self.assertTrue(lang and all(t <= 20100 for t, _ in lang))      # aber nie laenger als 20 s

    def test_tasten(self):
        for zeiten, soll in (((100, 500), "K"), ((800, 500), "L"), ((100, 150, 100, 500), "L"), ((100, 150, 900, 500), "L"),
                             ((100, 600, 100, 600), "KK"), ((10, 500), ""), ((100, 5, 100, 500), "K"), ((100, 150, 100, 150, 100, 500), "LK")):
            ist = subprocess.run([HOST, "taste", *map(str, zeiten)], capture_output=True, text=True).stdout
            self.assertEqual(ist, soll, zeiten)

    def test_equalizer_ohne_cover(self):
        def balken(ms, *mehr):                          # Hoehe der vier Balken im Feld des Covers
            px = bild("A", "B", "platzhalter", "zeit", str(ms), *mehr)
            voll = 0 if "hell" in mehr else 31
            return [sum(abs((px[y * W + x] >> 11) - voll) <= 2 for y in range(H)) for x in (40, 70, 100, 130)]
        hoehen = [balken(ms) for ms in range(0, 2600, 50)]
        for reihe in zip(*hoehen):
            self.assertGreater(max(reihe), 105)         # gross
            self.assertLess(min(reihe), 40)
            self.assertLess(max(abs(a - b) for a, b in zip(reihe, reihe[1:])), 45)      # springt nicht
        self.assertGreater(len({tuple(h) for h in hoehen}), 40)
        self.assertGreater(max(balken(330, "hell")), 80)        # auf Weiss dunkel

    def test_cover_des_laufenden_songs(self):
        self.assertEqual(subprocess.run([HOST, "cover"], capture_output=True, text=True).stdout.strip(), "gut")

    def test_zeit(self):
        self.assertEqual(subprocess.run([HOST, "uhr"], capture_output=True, text=True).stdout.split(),
                         ["-", "12000/200000", "12000/200000", "90000/200000", "90100/200000", "200000/200000", "-"])
        z = lambda *a: bild("A", "B", "song", *a)
        self.assertNotEqual(z(), z("stelle", "1000", "200000"))
        self.assertNotEqual(z("stelle", "1000", "200000"), z("stelle", "3000", "200000"))
        self.assertEqual(bild("A", "B"), bild("A", "B", "stelle", "1000", "200000"))      # nur in der Textansicht
        self.assertEqual(bild("", "", "song"), bild("", "", "song", "stelle", "1", "2"))   # ohne Song kein Balken

    def test_textansicht_auf_einer_kante(self):
        links = lambda px, von, bis: min(x for y in range(von, bis) for x in range(14, W) if px[y * W + x] >> 11 > 20)
        # E und 5 haben links einen geraden Strich ohne Abstand
        px = bild("EEE", "EEE", "song", "stelle", "115000", "230000")
        titel, wer, balken = links(px, 25, 70), links(px, 80, 100), links(px, 134, 139)
        self.assertLessEqual(max(titel, wer, balken) - min(titel, wer, balken), 4)      # nur der Weissraum der Buchstaben
        oben = lambda wer: next(y for y in range(H) if any(p >> 11 > 20 for p in bild("EEE", wer, "song", "stelle", "1", "230000")[y * W + 18:y * W + 60]))
        self.assertEqual(oben("Kurz"), oben("Ein deutlich laengerer Interpret & Co"))

    def test_stelle_ueber_usb(self):
        port = Port()
        v = anzeige.Verbindung(port)
        roh = anzeige.daten(liste(1))
        self.assertTrue(v.abgleichen(roh, stelle=(83.4, 266, True)))
        self.assertFalse(v.abgleichen(roh, stelle=(85.4, 266, False)))
        port.close()

    def test_vier_ansichten(self):
        # Ansicht, dann: QR-Code mit Name, mit IP-Adresse, Cover gesehen? Kurz benannt?
        self.assertEqual(subprocess.run([HOST, "ansichten"], capture_output=True, text=True).stdout.strip(), "01111 11101 20011 31001 0")

    def test_text_springt_nicht(self):
        rechts = lambda px: [px[y * W + x] for y in range(H) for x in range(165, W)]
        a = ("Adrenalina", "DJ Husky, Dimelo Cupido, Charles Luis")
        self.assertEqual(rechts(bild(*a)), rechts(bild(*a, "platzhalter")))     # beim Wechsel aendert sich nur das Feld links

    def test_schrift_sortiert(self):
        import re
        with open(os.path.join(ROOT, "playlist_display", "fonts.h"), encoding="utf-8") as f:
            tabellen = re.findall(r"_GLYPHS\[\] = \{(.*?)\n\};", f.read(), re.S)
        self.assertEqual(len(tabellen), 5)
        for t in tabellen:
            codes = [int(x) for x in re.findall(r"\{(\d+),", t)]
            self.assertEqual(codes, sorted(codes))      # sonst findet die Suche einzelne Zeichen nicht
            self.assertTrue({0x2013, 0x2019, 0x201E, 0x2026} <= set(codes))

    def test_fremde_schrift(self):
        def streifen(text, hoch, breit, rtl, zeile):        # kuenstlich: jede Zeile gleich
            roh = bytes((hoch, rtl, breit & 255, breit >> 8)) + zeile * hoch
            return b"TXT %08x %d %08x\n" % (zlib.crc32(text.encode()), len(roh), zlib.crc32(roh)) + roh
        t, pfad = "测试", os.path.join(TMP.name, "streifen")
        def zeigt(inhalt, *mehr):
            with open(pfad, "wb") as f:
                f.write(inhalt)
            px = bild(t, "B", "song", "streifen", pfad, *mehr)
            return [px[60 * W + x] >> 11 > 25 for x in range(W)]
        self.assertEqual(bild(t, "B", "song"), bild("Unknown title", "B", "song"))      # nichts Gemaltes da: sagen, dass etwas fehlt
        self.assertEqual(bild(t, "B", "song", "de"), bild("Unbekannter Titel", "B", "song", "de"))
        self.assertEqual([i for i, an in enumerate(zeigt(streifen(t, 47, 40, 0, b"\xff" * 20))) if an and i > 14], list(range(18, 58)))
        lang = b"\xff" * 50 + b"\0" * 200                     # 500 breit, nur die ersten 100 Punkte hell
        for rtl, zeile in ((0, lang), (1, lang[::-1])):       # Anfang links oder rechts, laeuft in Leserichtung hinaus
            hell = [i for i, an in enumerate(zeigt(streifen(t, 47, 500, rtl, zeile))) if an and i > 14]
            spaeter = [i for i, an in enumerate(zeigt(streifen(t, 47, 500, rtl, zeile), "zeit", "3500")) if an and i > 14]
            self.assertEqual((hell[0], hell[-1]), (208, 307) if rtl else (18, 117))
            self.assertEqual((spaeter[0], spaeter[-1]), (240, 307) if rtl else (18, 85))

    def test_fremde_schrift_ueber_usb(self):
        port = Port()
        v = anzeige.Verbindung(port)
        v.hallo()
        self.assertEqual(v.version, 2)
        gemalt = [("测试", bytes((h, 0, 9, 0)) + b"\x5a" * 5 * h) for h in (35, 47)]
        roh = anzeige.daten(liste(1))
        self.assertTrue(v.abgleichen(roh, gemalt=gemalt))
        self.assertEqual(len(v.streifen), 2)
        self.assertFalse(v.abgleichen(roh, gemalt=gemalt))
        for schlecht in (b"\x23\0\x09\0abc", b"\0\0\0\0\0"):
            with self.assertRaises(OSError):
                v._senden("TXT 00000001", schlecht)
        port.close()

    def test_akzente(self):
        for a, b in (("Devoción", "Devocin"), ("Ñ", "N"), ("Größe", "Grösse")):
            self.assertNotEqual(bild(a, ""), bild(b, ""))


BILDER = {"song": ("Canción de Prueba", "Orquesta Ficticia"), "lang": ("Lorem Ipsum (Extended Club Mix)", "The Placeholders & Lina Beispiel"),
          "leer": ("", ""), "stumm": ("", "", "song"), "hell": ("Canción de Prueba", "Orquesta Ficticia", "hell"), "grau": ("Canción de Prueba", "Orquesta Ficticia", "grau"), "cover": ("Canción de Prueba", "Orquesta Ficticia", "cover", os.path.join(ROOT, "web", "demo", "cover", "c0ffee05.jpg")), "gross": ("Canción de Prueba", "Orquesta Ficticia", "song", "stelle", "83000", "230000")}

if __name__ == "__main__":
    if "--bilder" in sys.argv:
        sys.argv.remove("--bilder")
        setUpModule()
        os.makedirs(os.path.join(ROOT, "docs", "img"), exist_ok=True)
        for name, a in BILDER.items():
            png(os.path.join(ROOT, "docs", "img", f"display-{name}.png"), bild(*a))
    unittest.main()
