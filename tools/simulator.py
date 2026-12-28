#!/usr/bin/env python3
"""Das Playlist-Display ohne Board: zeigt die Playlist wie auf dem Handy im Browser, das Board steckt im Bereich "Display".

  python tools/simulator.py                startet und oeffnet den Browser (oder Doppelklick auf laptop/simulator.bat)
  python tools/simulator.py --ohne-browser
  python tools/simulator.py --beispiel     erfundene Songs statt der echten

Echt sind: Zeichencode und USB-Empfang der Firmware (mit g++ uebersetzt), das USB-Protokoll des Laptop-Programms,
die Playlist-Seite aus webpage.h und die Songs aus Serato (nur gelesen). Nicht dabei: WLAN, Chip, Speichergrenzen.
Nur auf diesem PC erreichbar (127.0.0.1), nicht im WLAN.
"""
import argparse
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path[:0] = [os.path.join(ROOT, "laptop"), os.path.join(ROOT, "laptop", "tests")]
import anzeige  # noqa: E402
import companion  # noqa: E402
import hoeren  # noqa: E402
import kuenstlich  # noqa: E402
import playlist_lokal  # noqa: E402
import songinfo  # noqa: E402
import verlauf  # noqa: E402

PORT = 8321


def daten():
    """Wo das Programm gerade mitschreibt, was laeuft: Die installierte Fassung hat einen eigenen Ordner."""
    orte = [companion.PRIVAT, os.path.join(os.environ.get("LOCALAPPDATA", ""), "Serato Companion")]
    alter = lambda o: os.path.getmtime(os.path.join(o, "gehoert.json")) if os.path.exists(os.path.join(o, "gehoert.json")) else 0
    return max(orte, key=alter)


def uebersetze(ordner):
    cxx = next((c for c in (os.environ.get("CXX"), shutil.which("g++"), shutil.which("clang++"),
                            *glob.glob(r"C:\Program Files*\Dev-Cpp\MinGW64\bin\g++.exe")) if c), None)
    if not cxx:
        sys.exit("Kein C++-Compiler gefunden (g++, zum Beispiel aus Dev-Cpp).")
    ziel = os.path.join(ordner, "board.exe")
    quellen = [os.path.join(HIER, "simulator.cpp")] + [os.path.join(ROOT, "playlist_display", f) for f in ("feed.cpp", "screen.cpp", "canvas.cpp", "cover.cpp", "tjpgd.c")]
    subprocess.run([cxx, "-std=c++11", "-O1", "-static", *quellen, "-o", ziel], check=True,
                   env=dict(os.environ, PATH=os.path.dirname(cxx) + os.pathsep + os.environ["PATH"]))
    return ziel


def aus_webpage_h(name):
    """Genau die Bytes, die auch das Board ausliefert."""
    with open(os.path.join(ROOT, "playlist_display", "webpage.h"), encoding="utf-8") as f:
        return bytes(map(int, re.findall(r"\d+", re.search(name + r"\[\] PROGMEM = \{(.*?)\}", f.read(), re.S)[1])))


class Board:
    def __init__(self, exe):
        self.exe, self.schloss, self.p = exe, threading.Lock(), None
        self.einschalten()

    def einschalten(self):
        with self.schloss:
            self._aus()
            self.p = subprocess.Popen([self.exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _aus(self):
        if self.p:
            self.p.stdin.close()
            self.p.wait(5)
            self.p.stdout.close()
            self.p = None

    def aus(self):
        with self.schloss:
            self._aus()

    def frage(self, art, inhalt=b""):
        with self.schloss:
            if not self.p:
                raise OSError("aus")
            self.p.stdin.write(art + struct.pack("<I", len(inhalt)) + inhalt)
            self.p.stdin.flush()
            n = struct.unpack("<I", self.p.stdout.read(5)[1:])[0]
            return self.p.stdout.read(n)


class Kabel:
    """Verhaelt sich fuer das Laptop-Programm wie der USB-Anschluss des Boards."""

    def __init__(self, sim):
        self.sim, self.rest = sim, b""

    def write(self, roh):
        if not self.sim.kabel:
            raise OSError("abgezogen")
        self.rest += self.sim.board.frage(b"U", roh)

    def readline(self):
        zeile, ende, self.rest = self.rest.partition(b"\n")
        return zeile + ende

    def close(self):
        pass


class Simulation:
    def __init__(self, exe, echt):
        self.seit = time.time()
        self.favoriten = b""         # am Board je Handy, hier gibt es nur eines
        self.board, self.echt, self.kabel, self.beispiel, self.nummer = Board(exe), echt, True, False, 3
        self.anzeige = anzeige.Anzeige(self.liste, echt.info.bild, finde=lambda: ["Simulation"] if self.kabel else [], oeffne=lambda name: Kabel(self), stelle=self.stelle)

    def liste(self):
        if not self.beispiel:
            return self.echt.fuer_gaeste()
        songs, jetzt = kuenstlich.SONGS, time.time()
        song = lambda i: {"zeit": time.strftime("%H:%M", time.localtime(jetzt - (self.nummer - i) * 230)), "interpret": songs[i % len(songs)][0],
                          "titel": songs[i % len(songs)][1], "cover": ""}
        return {"laufend": song(self.nummer), "gespielt": [song(i) for i in range(self.nummer - 1, -1, -1)]}

    def stelle(self):
        if not self.beispiel:
            return self.echt.stelle()
        return min(230, time.time() - self.seit), 230, True

    def tue(self, was):
        if was == "boot":
            self.board.frage(b"B")
        elif was == "key":
            self.board.frage(b"K")
        elif was == "boot-lang":
            self.board.frage(b"L")
        elif was == "key-lang":
            self.board.frage(b"E")
        elif was == "kabel":
            self.kabel = not self.kabel
        elif was == "beispiel":
            self.beispiel = not self.beispiel
        elif was == "weiter":
            self.nummer += 1
            self.seit = time.time()
        else:
            return False
        return True

    def stand(self):
        return {"kabel": self.kabel, "beispiel": self.beispiel, "verbunden": bool(self.anzeige.verbunden),
                "fehler": self.echt.fehler or ""}


def dienst(sim, port=PORT):
    seite, schrift, symbol, manifest = map(aus_webpage_h, ("PAGE_GZ", "FONT_WOFF2", "ICON_PNG", "MANIFEST"))

    class Antwort(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _sende(self, roh, art, code=200, **kopf):
            self.send_response(code)
            for k, v in {"Content-Type": art, "Content-Length": str(len(roh)), "Cache-Control": "no-store", **kopf}.items():
                self.send_header(k.replace("_", "-"), v)
            self.end_headers()
            self.wfile.write(roh)

        def _fremd(self):
            """Andere Webseiten im Browser duerfen hier nicht mitlesen."""
            erlaubt = {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}
            herkunft = self.headers.get("Origin")
            if self.headers.get("Host") in erlaubt and (not herkunft or herkunft.split("//")[-1] in erlaubt):
                return False
            self._sende(b"", "text/plain", 403)
            return True

        def do_GET(self):
            if self._fremd():
                return
            pfad = self.path.split("?")[0]
            cover = re.fullmatch(r"/playlist/cover/([0-9a-f]{8})\.jpg", pfad)
            if pfad == "/":
                self._sende(b"", "text/plain", 302, Location="/playlist/")
            elif pfad == "/bild":
                self._sende(sim.board.frage(b"P"), "application/octet-stream")
            elif pfad == "/stand":
                self._sende(json.dumps(sim.stand()).encode(), "application/json")
            elif pfad == "/playlist/":
                self._sende(seite, "text/html; charset=utf-8", Content_Encoding="gzip")
            elif pfad == "/playlist/api/liste":
                self._sende(sim.board.frage(b"J"), "application/json")
            elif pfad == "/playlist/api/stelle":
                self._sende(playlist_lokal.stelle_json(sim.stelle()), "application/json")
            elif pfad == "/playlist/api/favoriten":
                self._sende(sim.favoriten, "application/json", 200 if sim.favoriten else 204)
            elif pfad in ("/playlist/board.js", "/playlist/display.wasm"):
                name = "BOARD_GZ" if pfad.endswith("js") else "WASM_GZ"
                self._sende(aus_webpage_h(name), "text/javascript" if name == "BOARD_GZ" else "application/wasm", Content_Encoding="gzip")
            elif pfad in ("/playlist/font.woff2", "/font.woff2"):
                self._sende(schrift, "font/woff2")
            elif pfad == "/playlist/icon.png":
                self._sende(symbol, "image/png")
            elif pfad == "/playlist/playlist.webmanifest":
                self._sende(manifest, "application/manifest+json")
            elif cover:
                jpeg = sim.board.frage(b"C", cover[1].encode())
                self._sende(jpeg, "image/jpeg", 200 if jpeg else 404)
            else:
                self._sende(b"", "text/plain", 404)

        def do_POST(self):
            if self._fremd():
                return
            roh = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 24001))
            if self.path == "/playlist/api/favoriten":
                gut = len(roh) <= 24000 and roh[:1] == b"["
                if gut:
                    sim.favoriten = b"" if roh == b"[]" else roh
                self._sende(b"", "text/plain", 204 if gut else 400)
                return
            self._sende(b"", "text/plain", 200 if sim.tue(self.path.strip("/")) else 404)

    return ThreadingHTTPServer(("127.0.0.1", port), Antwort)


def main():
    p = argparse.ArgumentParser(description="Playlist-Display ohne Board, im Browser")
    p.add_argument("--ohne-browser", action="store_true")
    p.add_argument("--ohne-internet", action="store_true", help="Titel nicht abgleichen, keine neuen Cover holen")
    p.add_argument("--beispiel", action="store_true", help="erfundene Songs statt der echten")
    a = p.parse_args()
    adresse = f"http://127.0.0.1:{PORT}/"
    with tempfile.TemporaryDirectory(prefix="serato-simulator-") as ordner:
        print("Einen Moment, die Firmware wird uebersetzt ...", flush=True)
        exe = uebersetze(ordner)
        # Kopie: Das echte Programm laeuft vielleicht daneben und schreibt in seinen Ordner
        privat, ort = os.path.join(ordner, "privat"), daten()
        os.makedirs(privat)
        for name in ("songs.json", "zeiten.json"):
            if os.path.exists(os.path.join(ort, name)):
                shutil.copy(os.path.join(ort, name), privat)
        if os.path.isdir(os.path.join(ort, "cover")):
            shutil.copytree(os.path.join(ort, "cover"), os.path.join(privat, "cover"))
        quelle = verlauf.Verlauf(None)
        echt = companion.Companion(quelle, privat, netz=None if a.ohne_internet else songinfo.Netz(),
                                   gehoert=hoeren.Hoeren(os.path.join(ort, "gehoert.json"), time.time, nur_lesen=True))
        echt.info.starten()
        echt.pruefen()
        sim = Simulation(exe, echt)
        sim.beispiel = a.beispiel
        try:
            server = dienst(sim)
        except OSError:
            sim.board.aus()
            quelle.schliessen()
            print("Die Simulation laeuft schon:", adresse)
            if not a.ohne_browser:
                webbrowser.open(adresse)
            return
        sim.anzeige.starten()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("Simulation:", adresse, "  Beenden mit Strg+C", flush=True)
        if not a.ohne_browser:
            webbrowser.open(adresse)
        try:
            while True:
                time.sleep(2)
                echt.pruefen()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            sim.board.aus()
            quelle.schliessen()


if __name__ == "__main__":
    main()
