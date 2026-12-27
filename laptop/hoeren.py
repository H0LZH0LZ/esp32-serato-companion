"""Merkt sich, welcher Song wie lange wirklich zu hoeren war. trackende.py meldet dafuer staendig beide Decks.

Datei privat/gehoert.json: nur Nummern und Zeiten, keine Titel. Die Simulation liest sie mit.
"""
import json
import os
import threading
from dataclasses import asdict

from liste import ALLEIN, MINDESTENS, Gehoert

SCHREIBEN = 10              # so oft wird waehrend eines Songs gesichert
ANLAUF = 3                  # beim Laden laeuft kurz die Nummer des alten Songs mit: erst danach zaehlt ein Song
PAUSE = 60                  # danach gilt derselbe Song als neu gestartet
VERALTET = 25               # aeltere Datei: Das Programm laeuft nicht mehr


class Hoeren:
    def __init__(self, datei, uhr, nur_lesen=False):
        self.datei, self.uhr, self.nur_lesen = datei, uhr, nur_lesen
        self.anlauf = {}            # Song -> [Beginn, Sekunden, davon allein, lief beim Programmstart schon]
        self.songs, self.vorher, self.gesichert, self.kennung = {}, None, 0, None
        self.schloss = threading.Lock()
        self._laden()

    def _laden(self):
        try:
            with open(self.datei, encoding="utf-8") as f:
                neu = {int(k): Gehoert(**v) for k, v in json.load(f).items()}
        except (OSError, ValueError, TypeError, AttributeError):
            return
        for g in neu.values():
            g.jetzt = g.jetzt and self.nur_lesen
            if g.frueher and g.zuletzt - g.beginn < ANLAUF:     # frueherer Fehler: kein echter Neustart
                g.beginn, g.frueher = g.frueher, 0
        with self.schloss:
            self.songs = neu

    def melden(self, decks):
        """decks: je Deck (Kennung des Songs oder None, laeuft, Fader offen, Stelle in Sekunden oder None)."""
        jetzt = self.uhr()
        dt = min(3, max(0, jetzt - self.vorher)) if self.vorher else 0
        erste, self.vorher = self.vorher is None, jetzt
        laut = [bool(k and laeuft and offen) for k, laeuft, offen, *_ in decks]
        if not any(laut):               # nur bei geschlossenem Fader zu hoeren? Dann stimmt eher unser Wissen vom Fader nicht
            laut = [bool(k and laeuft) for k, laeuft, *_ in decks]
        with self.schloss:
            wechsel, da = False, set()
            for (k, laeuft, *_), hoerbar in zip(decks, laut):
                if not k or not laeuft:
                    continue
                g = self.songs.get(k)
                if hoerbar:
                    da.add(k)
                    if not g or not g.jetzt:            # faengt gerade an: erst einmal abwarten
                        a = self.anlauf.setdefault(k, [jetzt, 0, 0, erste])
                        a[1] += dt * (jetzt > a[0])
                        a[2] += dt * (jetzt > a[0] and sum(laut) == 1)
                        if a[1] < ANLAUF:
                            continue
                        del self.anlauf[k]
                        if not g or not g.sekunden and not g.mitten:
                            g = self.songs[k] = Gehoert(a[0], jetzt, stumm=g.stumm if g else 0, mitten=a[3])
                        elif a[0] - g.zuletzt > PAUSE and g.sekunden >= MINDESTENS:
                            g.frueher, g.beginn, g.mitten = g.frueher or g.beginn, a[0], False
                        g.sekunden += a[1]
                        g.allein += a[2]
                        wechsel = True
                    else:
                        g.sekunden += dt
                        if sum(laut) == 1:
                            wechsel |= g.allein < ALLEIN <= g.allein + dt      # gleich sichern, damit es sofort erscheint
                            g.allein += dt
                    g.zuletzt, g.jetzt = jetzt, True
                else:
                    g = self.songs.setdefault(k, Gehoert(jetzt, jetzt))
                    g.stumm += dt
            for k, _, _, *stelle in decks:                      # auch angehalten: Die Anzeige bleibt dann stehen
                if k in self.songs and stelle and stelle[0] is not None:
                    self.songs[k].ort, self.songs[k].um = round(stelle[0], 2), jetzt
            self.anlauf = {k: a for k, a in self.anlauf.items() if k in da}
            if bool(self.anlauf) != (0 in self.songs):          # Nummer 0: Gleich kommt ein neuer Song, der alte bleibt so lange stehen
                wechsel = True
                if self.anlauf:
                    self.songs[0] = Gehoert(jetzt, jetzt, jetzt=True)
                else:
                    del self.songs[0]
            for k, g in self.songs.items():
                if k and g.jetzt and k not in da:
                    g.jetzt, wechsel = False, True
            if wechsel or da and jetzt - self.gesichert >= SCHREIBEN:
                self.gesichert = jetzt
                self._sichern(jetzt)

    def _sichern(self, jetzt):
        self.songs = {k: g for k, g in self.songs.items() if jetzt - g.zuletzt < 24 * 3600}
        os.makedirs(os.path.dirname(self.datei), exist_ok=True)
        with open(self.datei + ".neu", "w", encoding="utf-8") as f:
            json.dump({k: asdict(g) for k, g in self.songs.items()}, f)
        os.replace(self.datei + ".neu", self.datei)

    def stand(self):
        """Kopie fuer liste.bilde()."""
        if self.nur_lesen:
            try:
                s = os.stat(self.datei)
                if (s.st_mtime_ns, s.st_size) != self.kennung:
                    self.kennung = s.st_mtime_ns, s.st_size
                    self._laden()
                alt = self.uhr() - s.st_mtime > VERALTET
            except OSError:
                alt = True
            if alt:
                for g in self.songs.values():
                    g.jetzt = False
        with self.schloss:
            return {k: Gehoert(**asdict(g)) for k, g in self.songs.items()}
