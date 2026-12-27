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
                    return struct.unpack(f"<{W * H}H", hole("bild")) in (bild(*a), bild(*a, "ip"))
                self.assertNotEqual(bild("", ""), bild("", "", "ip"))
                self.assertTrue(zeigt("", ""))
                sim.anzeige.starten()
                ende = time.time() + 8
                while zeigt("", "") and time.time() < ende:
                    time.sleep(0.1)
                self.assertTrue(zeigt("A", "B"))
                self.assertEqual(json.loads(hole("playlist/api/liste"))["laufend"]["titel"], "A")
                self.assertEqual(hole("playlist/cover/0000000a.jpg"), b"\xff\xd8bild")
                for taste, *ansicht in (("boot", "song"), ("key", "song", "en"), ("boot", "en")):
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
    def code(self, px, text):
        soll = qr.matrix(text)
        n = len(soll)
        m = (H - 4 - 14) // n
        rand = (H - m * n) // 2
        ist = [[px[(rand + y * m + m // 2) * W + rand + x * m + m // 2] == 0 for x in range(n)] for y in range(n)]
        self.assertEqual(ist, soll)
        self.assertGreaterEqual(m, 6)       # gross genug zum Scannen
        for i in range(6, n * m + 6 + 2):   # rundherum weiss
            self.assertEqual({px[(rand - 4) * W + i], px[i * W + rand - 4], px[(rand + n * m + 3) * W + i], px[i * W + rand + n * m + 3]}, {0xFFFF})

    def test_qr_codes(self):
        self.code(bild("A", "B"), "WIFI:T:nopass;S:Playlist;;")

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
        self.assertEqual(bild("", "", "song"), bild("", "", "song", "en"))      # Lautsprecher statt Text
        self.assertGreater(len(set(bild("", "", "song"))), 8)

    def test_lauftext(self):
        kurz, lang = ("Kurz", "B"), ("Ein wirklich sehr langer Titel, der niemals in zwei Zeilen passt (Extended Club Remix)", "B")
        for ansicht in ((), ("song",)):
            z = lambda t, ms: bild(*t, *ansicht, "zeit", str(ms))
            self.assertEqual(z(kurz, 0), z(kurz, 9000))
            self.assertEqual(z(lang, 0), z(lang, 2400))         # erst lesen lassen
            self.assertNotEqual(z(lang, 0), z(lang, 3500))
        a, b = z(lang, 5000), bild(*lang, "zeit", "5000")
        n = 165 + 2                                             # der QR-Code links bleibt unberuehrt
        self.assertTrue(all(b[y * W + x] == bild(*kurz)[y * W + x] for y in range(0, H, 40) for x in range(n)))

    def test_cover(self):
        pfad = os.path.join(TMP.name, "cover.jpg")
        with open(pfad, "wb") as f:
            f.write(COVER)
        px = bild("A", "B", "cover", pfad)
        rot = [p >> 11 for p in (px[85 * W + 45], px[85 * W + 125])]
        self.assertGreater(rot[0], 25)                          # links rot, rechts blau
        self.assertLess(rot[1], 6)
        self.assertNotEqual(px, bild("A", "B"))
        with open(pfad, "wb") as f:
            f.write(COVER[:200])
        self.assertEqual(bild("A", "B", "cover", pfad), bild("A", "B"))     # kaputt: QR-Code bleibt

    def test_schrift_sortiert(self):
        import re
        with open(os.path.join(ROOT, "playlist_display", "fonts.h"), encoding="utf-8") as f:
            tabellen = re.findall(r"_GLYPHS\[\] = \{(.*?)\n\};", f.read(), re.S)
        self.assertEqual(len(tabellen), 5)
        for t in tabellen:
            codes = [int(x) for x in re.findall(r"\{(\d+),", t)]
            self.assertEqual(codes, sorted(codes))      # sonst findet die Suche einzelne Zeichen nicht
            self.assertTrue({0x2013, 0x2019, 0x201E, 0x2026} <= set(codes))

    def test_akzente(self):
        for a, b in (("Devoción", "Devocin"), ("Ñ", "N"), ("Größe", "Grösse")):
            self.assertNotEqual(bild(a, ""), bild(b, ""))


BILDER = {"song": ("Canción de Prueba", "Orquesta Ficticia"), "lang": ("Lorem Ipsum (Extended Club Mix)", "The Placeholders & Lina Beispiel"),
          "leer": ("", ""), "gross": ("Canción de Prueba", "Orquesta Ficticia", "song")}

if __name__ == "__main__":
    if "--bilder" in sys.argv:
        sys.argv.remove("--bilder")
        setUpModule()
        os.makedirs(os.path.join(ROOT, "docs", "img"), exist_ok=True)
        for name, a in BILDER.items():
            png(os.path.join(ROOT, "docs", "img", f"display-{name}.png"), bild(*a))
    unittest.main()
