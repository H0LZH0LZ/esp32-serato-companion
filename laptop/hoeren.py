"""Merkt sich, welcher Song wie lange wirklich zu hoeren war. trackende.py meldet dafuer staendig beide Decks.

Datei privat/gehoert.json: nur Nummern und Zeiten, keine Titel. Die Simulation liest sie mit.
"""
import json
import os
import threading
from dataclasses import asdict

from liste import ALLEIN, MINDESTENS, Gehoert

SCHREIBEN = 10              # so oft wird waehrend eines Songs gesichert
PAUSE = 60                  # danach gilt derselbe Song als neu gestartet
VERALTET = 25               # aeltere Datei: Das Programm laeuft nicht mehr


class Hoeren:
    def __init__(self, datei, uhr, nur_lesen=False):
        self.datei, self.uhr, self.nur_lesen = datei, uhr, nur_lesen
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
        with self.schloss:
            self.songs = neu

    def melden(self, decks):
        """decks: je Deck (Kennung des Songs oder None, laeuft, Fader offen)."""
        jetzt = self.uhr()
        dt = min(3, max(0, jetzt - self.vorher)) if self.vorher else 0
        erste, self.vorher = self.vorher is None, jetzt
        laut = [bool(k and laeuft and offen) for k, laeuft, offen in decks]
        if not any(laut):               # nur bei geschlossenem Fader zu hoeren? Dann stimmt eher unser Wissen vom Fader nicht
            laut = [bool(k and laeuft) for k, laeuft, _ in decks]
        with self.schloss:
            wechsel, da = False, set()
            for (k, laeuft, _), hoerbar in zip(decks, laut):
                if not k or not laeuft:
                    continue
                g = self.songs.get(k)
                if hoerbar:
                    if not g or not g.sekunden and not g.mitten:
                        g = self.songs[k] = Gehoert(jetzt, jetzt, stumm=g.stumm if g else 0, mitten=erste)
                    elif not g.jetzt and jetzt - g.zuletzt > PAUSE and g.sekunden >= MINDESTENS:
                        g.frueher, g.beginn, g.mitten = g.frueher or g.beginn, jetzt, False
                    da.add(k)
                    wechsel |= not g.jetzt
                    g.sekunden += dt
                    if sum(laut) == 1:
                        wechsel |= g.allein < ALLEIN <= g.allein + dt      # gleich sichern, damit es sofort erscheint
                        g.allein += dt
                    g.zuletzt, g.jetzt = jetzt, True
                else:
                    g = self.songs.setdefault(k, Gehoert(jetzt, jetzt))
                    g.stumm += dt
            for k, g in self.songs.items():
                if g.jetzt and k not in da:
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
