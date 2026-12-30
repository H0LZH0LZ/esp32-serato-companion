"""Serato-Companion: Playlist. Start: python laptop/companion.py  (Hilfe: --help)"""
import argparse
import json
import os
import threading
import time

import anzeige
import hoeren
import hotcues
import liste
import orte
import playlist_lokal
import songinfo
import takt
import trackende
import verlauf

PRIVAT = orte.privat()


class Companion:
    warnung = 20                # Sekunden vor dem Ende, ab denen die Playlist-Seite blinkt, 0 = aus

    def __init__(self, quelle, ordner=PRIVAT, uhr=time.time, netz=None, gehoert=None):
        self.quelle, self.uhr = quelle, uhr
        self.datei = os.path.join(ordner, "zeiten.json")
        self.gehoert = gehoert or hoeren.Hoeren(os.path.join(ordner, "gehoert.json"), uhr)
        self.info = songinfo.Songinfo(ordner, netz, uhr)
        self.eintraege, self.beobachtet = None, {}
        self.fehler, self.vorgemerkt = None, set()
        self.schloss = threading.Lock()
        try:
            with open(self.datei, encoding="utf-8") as f:
                self.beobachtet = {int(k): v for k, v in json.load(f).items()}
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def _sichern(self):
        os.makedirs(os.path.dirname(self.datei), exist_ok=True)
        with open(self.datei + ".neu", "w", encoding="utf-8") as f:
            json.dump(self.beobachtet, f)
        os.replace(self.datei + ".neu", self.datei)

    def pruefen(self):
        """Einmal nachsehen. Fehler merken statt abstuerzen: Die Gaeste behalten die letzte Liste."""
        try:
            neu = self.quelle.neu()
            if neu is not None:
                self._uebernehmen(neu)
            self._vormerken()
            self.fehler = None
        except Exception as e:      # Datei fehlt, gesperrt, neues Format nach einem Update ...
            self.fehler = f"{type(e).__name__}: {e}"

    def _uebernehmen(self, neu):
        with self.schloss:
            if self.eintraege is not None:
                schon = {e.id for e in self.eintraege if e.gespielt}
                frisch = [e.id for e in neu if e.gespielt and e.id not in schon and e.id not in self.beobachtet]
                if frisch:
                    vorhanden = {e.id for e in neu}
                    self.beobachtet = {i: t for i, t in self.beobachtet.items() if i in vorhanden}
                    self.beobachtet.update((i, self.uhr()) for i in frisch)
                    self._sichern()
            self.eintraege = neu

    def _vormerken(self):
        """Nur nach Songs im Internet suchen, die wirklich liefen."""
        gehoert = self.gehoert.stand()
        faellig = {e.id: e for e in liste.abend(self.eintraege or [], self.uhr())
                   if e.gespielt or e.id in gehoert and gehoert[e.id].sekunden > 10}
        if faellig.keys() != self.vorgemerkt:
            self.vorgemerkt = set(faellig)
            self.info.vormerken(faellig.values())

    def _liste(self):
        with self.schloss:
            return liste.bilde(self.eintraege or [], self.beobachtet, self.info.name, self.uhr(), self.gehoert.stand())

    def auf_den_decks(self):
        """Je Deck (Kennung, Laenge in Sekunden, gespielt) des Songs, der jetzt dort liegt, sonst None."""
        with self.schloss:
            offen = {e.deck: e for e in self.eintraege or [] if not e.ende and self.uhr() - e.start < 12 * 3600}
        return [(offen[d].id, offen[d].laenge, offen[d].gespielt) if d in offen and offen[d].laenge else None
                for d in ("1", "2")]

    def hotcues(self, deck):
        """Nummern der Hot Cues im Song auf Deck 0 oder 1. Der Pfad bleibt hier drin, Gaeste sehen ihn nie."""
        with self.schloss:
            e = {e.deck: e for e in self.eintraege or [] if not e.ende}.get(str(deck + 1))
        return hotcues.aus_datei(hotcues.finde(e.pfad)) if e and e.pfad else None

    def stelle(self):
        """(Sekunden, Laenge, laeuft) des laufenden Songs fuer die Zeitanzeige, sonst None."""
        laufend = self._liste()[0]
        g = laufend and self.gehoert.stand().get(laufend.id)
        with self.schloss:
            laenge = next((e.laenge for e in self.eintraege or [] if laufend and e.id == laufend.id), 0)
        if not g or not laenge or g.ort < 0:
            return None
        return min(laenge, g.ort + (max(0, self.uhr() - g.um) if g.jetzt else 0)), laenge, g.jetzt

    def fuer_gaeste(self):
        laufend, gespielt = self._liste()
        offen = lambda s: {"zeit": time.strftime("%H:%M", time.localtime(s.zeit)), "interpret": s.interpret,
                           "titel": s.titel, "cover": s.cover}
        return {"laufend": {**offen(laufend), "warnung": self.warnung} if laufend else None, "gespielt": [offen(s) for s in gespielt]}


def leise():
    """Hintergrundmodus von Windows: Rechenzeit und Festplatte bekommt immer zuerst Serato."""
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x00100000)
    elif orte.MAC:
        os.nice(10)


def main():
    p = argparse.ArgumentParser(description="Schickt die Playlist aus Serato DJ Pro an das ESP32-Display")
    p.add_argument("--display", metavar="COM9", help="Anschluss des Displays, sonst automatisch")
    p.add_argument("--ohne-internet", action="store_true", help="Titel nicht abgleichen, keine Cover holen")
    p.add_argument("--vorladen", action="store_true", help="Titel und Cover der ganzen Sammlung nach und nach vorab holen, fuer Abende ohne Internet")
    p.add_argument("--warnung", type=int, default=20, metavar="SEKUNDEN",
                   help="Nadelsuche am DDJ-S1 blinkt so lange vor dem Trackende, 0 = aus")
    p.add_argument("--pause", type=float, default=3, metavar="MINUTEN",
                   help="Lauflicht am DDJ-S1 nach so vielen Minuten ohne Song, 0 = aus")
    p.add_argument("--original", action="store_true", help="in Pausen die Startanimation des DDJ-S1 statt des ruhigen Lichts")
    p.add_argument("--ohne-zeichen", action="store_true", help="C.F. REV nicht als Lebenszeichen blinken lassen")
    p.add_argument("--mit-ring", action="store_true", help="am Trackende auch die Jogwheels blinken lassen, nicht nur die Nadelsuche")
    p.add_argument("--standby", action="store_true", help="dem laufenden Programm sagen: Standby-Licht sofort starten")
    p.add_argument("--ende", action="store_true", help="das laufende Programm geordnet beenden, seine Lichter gehen aus")
    p.add_argument("--datenbank", help="Pfad zu master.sqlite")
    a = p.parse_args()
    if os.name == "nt" or orte.MAC:
        import waechter
        standby = waechter.Klingel("serato-companion-standby")
        if a.standby:
            print("Standby-Licht startet." if standby.klingeln() else "Das Programm laeuft gerade nicht.")
            return
        standby.anlegen()
        ende_bitte = waechter.Klingel("serato-companion-ende")
        if a.ende:
            print("Das Programm hoert auf." if ende_bitte.klingeln() else "Das Programm laeuft gerade nicht.")
            return
        ende_bitte.anlegen()
        if not waechter.einmalig("serato-companion"):
            print("Das Programm laeuft schon, zum Beispiel ueber den automatischen Start.")
            return
    leise()
    quelle = verlauf.Verlauf(a.datenbank)
    c = Companion(quelle, netz=None if a.ohne_internet else songinfo.Netz())
    c.warnung = a.warnung
    if a.vorladen and not a.ohne_internet:
        try:
            c.info.vorrat = quelle.sammlung()
        except Exception as e:
            print("Vorladen geht nicht:", type(e).__name__, e, flush=True)
    c.info.starten()
    c.pruefen()
    d = anzeige.Anzeige(c.fuer_gaeste, c.info.bild, a.display, stelle=c.stelle)
    d.starten()
    playlist_lokal.starten(c.fuer_gaeste, c.info.bild, c.stelle, c.info.grossbild)
    ende = trackende.Warnung(c.auf_den_decks, a.warnung, pause=a.pause, ring=a.mit_ring, zeichen=not a.ohne_zeichen,
                             original=a.original, ausloeser=standby.geklingelt if os.name == "nt" else None,
                             cues=c.hotcues, hoeren=c.gehoert.melden, takt=takt.Takt().melde)
    if (a.warnung > 0 or a.pause > 0) and os.name == "nt":
        ende.starten()
    print("Playlist laeuft. Beenden mit Strg+C", flush=True)

    def merken():                       # fuer die Seite, wenn Serato zu ist
        try:
            playlist_lokal.merken(c.fuer_gaeste(), c.info.ordner)
        except OSError:
            pass
    gemeldet = None
    try:
        while not ((os.name == "nt" or orte.MAC) and ende_bitte.geklingelt()):
            stand = (f"Display verbunden an {d.verbunden}" if d.verbunden else "Display nicht verbunden",
                     ende.stand, f"Verlauf nicht lesbar: {c.fehler}" if c.fehler else "")
            if stand != gemeldet:
                print(time.strftime("%H:%M"), *filter(None, stand), sep="  ", flush=True)
                gemeldet = stand
            time.sleep(2)
            c.pruefen()
            merken()
    except KeyboardInterrupt:
        pass
    finally:
        ende.beenden()
        quelle.schliessen()


if __name__ == "__main__":
    main()
