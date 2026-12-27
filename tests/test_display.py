"""Prueft den Firmware-Code am PC: Uebertragung vom Laptop-Programm und Bilder des Displays.

  python tests/test_display.py            Tests
  python tests/test_display.py --bilder   zusaetzlich docs/img/display-*.png neu erzeugen

Braucht einen C++-Compiler (g++, clang++ oder Umgebungsvariable CXX).
"""
import glob
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "laptop"))
import anzeige  # noqa: E402
import qr  # noqa: E402

CXX = next((c for c in (os.environ.get("CXX"), shutil.which("g++"), shutil.which("clang++"),
                        *glob.glob(r"C:\Program Files*\Dev-Cpp\MinGW64\bin\g++.exe")) if c), None)
TMP = tempfile.TemporaryDirectory()
HOST = os.path.join(TMP.name, "host.exe")
W, H = 320, 170


def setUpModule():
    if not CXX:
        raise unittest.SkipTest("kein C++-Compiler gefunden")
    umgebung = dict(os.environ, PATH=os.path.dirname(CXX) + os.pathsep + os.environ["PATH"])
    quellen = [os.path.join(ROOT, *p.split("/")) for p in (
        "tests/host.cpp", "playlist_display/feed.cpp", "playlist_display/screen.cpp", "playlist_display/canvas.cpp")]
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


class BildTest(unittest.TestCase):
    def code(self, px, text):
        soll = qr.matrix(text)
        n = len(soll)
        m = (H - 4) // (n + 8)
        rand = (H - m * (n + 8)) // 2
        ist = [[px[(rand + (y + 4) * m + m // 2) * W + rand + (x + 4) * m + m // 2] == 0 for x in range(n)] for y in range(n)]
        self.assertEqual(ist, soll)
        self.assertGreaterEqual(m, 4)       # gross genug zum Scannen

    def test_qr_codes(self):
        self.code(bild("A", "B"), "WIFI:T:nopass;S:Playlist;;")
        self.code(bild("A", "B", "adresse"), "http://192.168.4.1/")

    def test_nichts_ragt_hinaus(self):
        leer = bild("", "")
        for t in ("W" * 80, "Donaudampfschifffahrtsgesellschaftskapitän", "ÄÖÜ ÅÇÉ " * 20, "a", "🌍", " "):
            for i in ("", "M" * 90, "찬별"):
                px = bild(t, i)
                self.assertTrue(all(px[y * W + x] == leer[y * W + x] for y in range(H) for x in range(W - 3, W)), t)
                self.assertTrue(all(px[y * W + x] == leer[y * W + x] for y in (0, H - 1) for x in range(W)), t)

    def test_akzente(self):
        for a, b in (("Devoción", "Devocin"), ("Ñ", "N"), ("Größe", "Grösse")):
            self.assertNotEqual(bild(a, ""), bild(b, ""))


BILDER = {"song": ("Canción de Prueba", "Orquesta Ficticia"), "lang": ("Lorem Ipsum (Extended Club Mix)", "The Placeholders & Lina Beispiel"),
          "leer": ("", ""), "adresse": ("", "", "adresse")}

if __name__ == "__main__":
    if "--bilder" in sys.argv:
        sys.argv.remove("--bilder")
        setUpModule()
        os.makedirs(os.path.join(ROOT, "docs", "img"), exist_ok=True)
        for name, a in BILDER.items():
            png(os.path.join(ROOT, "docs", "img", f"display-{name}.png"), bild(*a))
    unittest.main()
