"""Neue Fassung suchen, laden, pruefen und den Installer starten. Laeuft im Waechter, nur in der installierten Fassung.

Gesucht wird hoechstens einmal am Tag, installiert nur nach einem Klick im Menue. Solange Serato laeuft, geschieht nichts davon.
Angeboten wird jeder Bau, der auf GitHub alle Pruefungen bestanden hat (Release, .github/workflows/pages.yml). Uebertragen wird
nichts ueber den Nutzer. Die Pruefsumme erkennt kaputte Dateien, aber keine Faelschung: Sie kommt vom selben Ort wie die Datei."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request

import orte

RELEASES = "https://github.com/h0lzh0lz/esp32-serato-companion/releases/"
SETUP = "SeratoCompanion-Setup.exe"
MAC = "download/mac/version-mac.json"         # Mac: eigenes Release "mac" (.github/workflows/mac.yml). Dort nur ein Hinweis, geladen wird von Hand
TAG, STUNDE = 86400, 3600
GRENZE = 100_000_000                            # groesser wird der Installer nie


def zahlen(version):
    """0.4.23 ist neuer als 0.4.9; None, wenn es keine Version ist"""
    return tuple(map(int, version.split("."))) if re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}", str(version)) else None


def lies(roh):
    """Beschreibung der freigegebenen Fassung (version.json): None, wenn etwas daran nicht stimmt"""
    try:
        d = json.loads(roh)
        gut = zahlen(d["version"]) and type(d["groesse"]) is int and 0 < d["groesse"] <= GRENZE and re.fullmatch("[0-9a-f]{64}", d["sha256"])
        return {k: d[k] for k in ("version", "groesse", "sha256")} if gut else None
    except (ValueError, KeyError, TypeError):
        return None


class Updates:
    """serato(): laeuft Serato? erlaubt(): Suche eingeschaltet? melde(was): Meldung aus einstellungen.TEXTE zeigen"""

    def __init__(self, version, ordner, serato, erlaubt, melde, releases=RELEASES, wo="latest/download/version.json"):
        self.version, self.ordner, self.serato, self.erlaubt, self.melde, self.releases = version, ordner, serato, erlaubt, melde, releases
        self.wo = wo
        self.laedt, self.nochmal, self.sperre = False, 0, threading.Lock()
        self.merk = self._laden()

    # Merkzettel: wann zuletzt gesucht, was gefunden, welche Fassung gerade installiert wird
    def _datei(self):
        return os.path.join(self.ordner, "update.json")

    def _laden(self):
        try:
            with open(self._datei(), encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _merken(self, **neu):
        self.merk = {k: v for k, v in {**self.merk, **neu}.items() if v is not None}
        os.makedirs(self.ordner, exist_ok=True)
        with open(self._datei() + ".neu", "w", encoding="utf-8") as f:
            json.dump(self.merk, f)
        os.replace(self._datei() + ".neu", self._datei())

    def neu(self):
        """Die angebotene Fassung, wenn sie neuer ist als diese hier"""
        a = lies(json.dumps(self.merk.get("angebot")))
        return a if a and zahlen(self.version) and zahlen(a["version"]) > zahlen(self.version) else None

    def _oeffnen(self, adresse):
        r = urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "SeratoCompanion"}), timeout=15,
                                   context=orte.zertifikate() if adresse.startswith("https:") else None)
        if self.releases.startswith("https:") and not r.url.startswith("https:"):       # Umleitung ohne Verschluesselung
            r.close()
            raise OSError("unverschluesselt")
        return r

    def _fragen(self):
        with self._oeffnen(self.releases + self.wo) as r:
            return lies(r.read(10000))

    def suchen(self, t):
        """Alle paar Sekunden aufrufen, fragt selbst nur einmal am Tag nach. Ohne Internet eine Stunde spaeter wieder."""
        zuletzt = self.merk.get("zeit", 0)
        if not self.erlaubt() or self.laedt or t < self.nochmal or 0 <= t - zuletzt < TAG or self.serato():
            return
        try:
            angebot = self._fragen()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                self.nochmal = t + STUNDE
                return
            angebot = None                      # noch kein Release
        except (OSError, ValueError):
            self.nochmal = t + STUNDE
            return
        self._merken(zeit=t, angebot=angebot)

    def _herunterladen(self, a):
        """Pfad der geprueften Datei; None, wenn Serato dazwischenkommt; OSError, wenn etwas nicht stimmt"""
        ziel = os.path.join(self.ordner, "update", SETUP)
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        summe, da = hashlib.sha256(), 0
        with self._oeffnen(f"{self.releases}download/v{a['version']}/{SETUP}") as r, open(ziel + ".teil", "wb") as f:
            while block := r.read(1 << 18):
                if self.serato():
                    return None
                da += len(block)
                if da > a["groesse"]:
                    raise OSError("zu gross")
                summe.update(block)
                f.write(block)
        if da != a["groesse"] or summe.hexdigest() != a["sha256"]:
            raise OSError("unvollstaendig oder veraendert")
        os.replace(ziel + ".teil", ziel)
        return ziel

    def installieren(self):
        """Nach dem Klick, in einem eigenen Faden. Der Installer beendet dieses Programm und startet danach das neue."""
        with self.sperre:
            if self.laedt or not self.neu() or self.serato():
                return
            self.laedt = True
        try:
            self._merken(zeit=time.time(), angebot=self._fragen())     # inzwischen kann es eine neuere geben
            a = self.neu()
            if not a:
                raise OSError("kein Angebot mehr")
            datei = self._herunterladen(a)
            if not datei or self.serato():
                return
            self._merken(ziel=a["version"])
            self._starten(datei).wait()         # hierher kommt es nur, wenn der Installer vorher aufgibt
            self._merken(ziel=None)
            self._melden()
        except (OSError, ValueError):
            self._melden()
        finally:
            self.laedt = False

    def _starten(self, datei):
        umgebung = {k: v for k, v in os.environ.items() if not k.upper().startswith(("_PYI", "_MEI"))}      # sonst haelt sich das neue Programm fuer ein Kind von diesem
        if os.name == "nt":
            import ctypes
            ctypes.WinDLL("kernel32").SetDllDirectoryW(None)    # der Installer soll nichts aus dem Ordner laden, den er ersetzt
        return subprocess.Popen([datei, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], cwd=os.path.dirname(datei), env=umgebung,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _melden(self):
        if not self.serato():                   # beim Auflegen nie ein Fenster
            self.melde("update_fehler")

    def aufraeumen(self):
        """Nach dem Start: War das ein Update? Dann den Installer loeschen, und Bescheid sagen, falls noch die alte Fassung laeuft."""
        ziel = zahlen(self.merk.get("ziel"))
        shutil.rmtree(os.path.join(self.ordner, "update"), ignore_errors=True)
        if "ziel" in self.merk:
            self._merken(ziel=None)
            if ziel and zahlen(self.version) and zahlen(self.version) < ziel:
                self._melden()

    def lauf(self):
        time.sleep(20)                          # erst Windows und den Installer fertig werden lassen
        aufgeraeumt = False
        while True:
            try:
                if not aufgeraeumt:
                    aufgeraeumt = True
                    self.aufraeumen()
                self.suchen(time.time())
            except Exception:                   # der Waechter darf nie stolpern
                pass
            time.sleep(30)

    def start(self):
        threading.Thread(target=self.lauf, daemon=True).start()
        return self
