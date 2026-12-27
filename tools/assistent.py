#!/usr/bin/env python3
"""Gefuehrter Test des DDJ-S1 in einem Fenster, neben laufendem Serato.

  python tools/assistent.py            alles
  python tools/assistent.py tasten     nur Bedienelemente anlernen (oder: blinken, lichter)
  python tools/assistent.py ring       Ring am Jogwheel suchen
  python tools/assistent.py feinheiten Werte des Rings, Ring rechts, Pegel MASTER
  python tools/assistent.py master     Pegel MASTER gruendlich suchen
  python tools/assistent.py masterflut dasselbe, aber ununterbrochen gesendet
  python tools/assistent.py ringlage   welcher Wert wo auf dem Ring leuchtet
  python tools/assistent.py streifen   Muster der Nadelsuche
  python tools/assistent.py streifenmitte  Werte um die Mitte
  python tools/assistent.py helligkeit Bestimmt der Wert die Helligkeit der Tasten?
  python tools/assistent.py streifensuche  restliche Werte der Nadelsuche durchsehen
  python tools/assistent.py entwuerfe  Entwuerfe fuer das Standby-Licht vergleichen
  python tools/assistent.py vinyl      Schaltet das Licht der VINYL-Taste auch den Modus?
  python tools/assistent.py cfrev      Laesst sich das Licht von C.F. REV dimmen?
  python tools/assistent.py standby    eigenes Standby-Licht ansehen
  python tools/assistent.py lauflicht  Lauflicht ansehen, Tempo waehlen
  python tools/assistent.py anzeigen   Pegel, Tempo-Pfeile, Ring am Jogwheel suchen
  python tools/assistent.py mitte      nur Mixer, Effekte, Browser und Stichproben rechts
  python tools/assistent.py nachfrage  sechs Elemente, die beim ersten Mal unklar blieben

Teil 1: Blinkt die Nadelsuche bei laufender Musik?  Teil 2: nennt Bedienelemente und lernt ihr Signal.
Teil 3: prueft die Lichter der Tasten in der Mitte.  Ergebnis: privat/midi/zuordnung.json
"""
import ctypes
import json
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "laptop"))
import lauflicht
from lauflicht import Lauflicht
from led_finder import Finder
from midi_led import gruppe
from midi_mitschnitt import CB, finde, m

ZIEL = Path(__file__).resolve().parent.parent / "privat" / "midi" / "zuordnung.json"
JOG = {(s, n) for s in (0xB0, 0xB1) for n in (1, 2, 33, 34)} | {(0x90, 54), (0x91, 54)}

LEER = "Bitte jetzt BEIDE DECKS LEEREN (⏏ in Serato).\nSonst setzen die Hot-Cue-Tasten Cue-Punkte in deinen Songs."
DECK = ["PLAY/PAUSE", "CUE (große Taste)", "SHIFT (kurz drücken)", "SYNC", "HOT CUE 1", "HOT CUE 2", "HOT CUE 3", "HOT CUE 4",
        "HOT CUE 5", "REC MODE", "LOOP IN", "LOOP OUT", "RELOOP/EXIT", "LOOP SELECT", "LOOP AUTO drehen", "LOOP AUTO drücken",
        "REV", "SLIP", "VINYL (JOG MODE)", "TEMPO RANGE", "MASTER TEMPO", "TEMPO-Fader ganz hoch und runter",
        "Jogwheel außen am Rand drehen", "Jogwheel oben berühren und drehen", "SHIFT halten + PLAY/PAUSE", "SHIFT halten + SYNC",
        "SHIFT halten + LOOP IN"]
MITTE = ["CRATES", "FILES", "BACK", "Browse-Regler drehen", "Browse-Regler drücken", "LOAD PREPARE", "BROWSE (Taste)", "PREPARE",
         "AREA MOVE", "FX1: FX CH SELECT", "FX1: EFFECT SELECT", "FX1: PARAMETER", "FX1: LEVEL/DEPTH", "FX1: ON/OFF", "FX1: TAP",
         "Kanal A: TRIM", "Kanal A: HI", "Kanal A: MID", "Kanal A: LOW", "Kanal A: CUE (Kopfhörer)", "Kanal A: Lautstärke-Fader",
         "Crossfader", "FADER START links", "C.F. REV (Schalter)", "Crossfader-Kurve (Schalter)", "MASTER LEVEL",
         "HEADPHONES MIXING", "HEADPHONES LEVEL"]
RECHTS = ["PLAY/PAUSE", "HOT CUE 1", "SYNC", "TEMPO-Fader"]
ENDE = ["FX2: ON/OFF", "Kanal B: HI", "Kanal B: CUE (Kopfhörer)", "Kanal B: Lautstärke-Fader", "LOAD A", "LOAD B"]
ELEMENTE = ([f"LINKS: {x}" for x in DECK] + [f"MITTE: {x}" for x in MITTE] + [f"RECHTS: {x}" for x in RECHTS]
            + [f"MITTE: {x}" for x in ENDE])

# Laut Bild des Geraets mit LED; die uebrigen Tasten (BACK, LOAD PREPARE, TAP, SELECT, TEMPO RANGE ...) haben keine
LEDS = [("AREA MOVE", 0x94, 0x43), ("FX1: ON/OFF", 0x92, 0x40), ("FX2: ON/OFF", 0x93, 0x40), ("CRATES", 0x94, 0x45),
        ("FILES", 0x94, 0x46), ("BROWSE (Taste)", 0x94, 0x47), ("PREPARE", 0x94, 0x48), ("CUE Kopfhörer, Kanal A", 0x94, 0x54),
        ("CUE Kopfhörer, Kanal B", 0x94, 0x55), ("LOAD A", 0x90, 0x3D), ("LOAD B", 0x91, 0x3D)]
_MITTE = ["B4:0-119", "94:0-127", "B4:0-119@10", "94:0-127@10", "B4:0-119@64", "B0-B3:0-119", "90-93:0-127"]
_DECK = ["90:0-127", "B0:0-119", "B0:0-119@10", "B0:0-119@64", "90:0-127@10"]
ANZEIGEN = [("Pegelanzeige in der Mitte, Spalte A (links)", _MITTE), ("Pegelanzeige, Spalte MASTER (Mitte)", _MITTE),
            ("Pegelanzeige, Spalte B (rechts)", _MITTE), ("C.F. REV, kleines Licht unter der Pegelanzeige", _MITTE),
            ("grüner Pfeil OBEN am linken Tempo-Fader", _DECK), ("grüner Pfeil UNTEN am linken Tempo-Fader", _DECK),
            ("leuchtender Ring am linken Jogwheel", _DECK)]

NACHFRAGE = ["FX1: EFFECT SELECT drehen", "FX1: PARAMETER drehen", "FX1: ON/OFF drücken", "FX1: TAP drücken",
             "MASTER LEVEL ganz durchdrehen", "HEADPHONES MIXING ganz durchdrehen"]

FRAGEN = [  # (Text, was blinkt)
    ("Lade LINKS einen Song und spiel ihn ab.\nBlinkt der Streifen links gleichmäßig weiter?", [0]),
    ("Spring LINKS ein paar Mal mit der Nadelsuche.\nBlinkt der Streifen danach weiter?", [0]),
    ("Spiel jetzt auch RECHTS einen Song ab.\nBlinken beide Streifen gleichmäßig?", [0, 1]),
    ("Das Blinken ist jetzt aus. Lass die Songs ca. 30 Sekunden laufen.\nZeigen die Streifen wieder die richtige Position?", []),
]


class Sammler:
    """Sammelt die Signale zu einem Bedienelement. Kennt weder Fenster noch MIDI."""

    def __init__(self, name, vorher=()):
        self.jog, self.vorher = "Jogwheel" in name, set(vorher)
        self.shift = "SHIFT halten" in name
        self.werte, self.zuletzt, self.start = {}, None, None

    def neu(self, t, s, n, w):
        k = (s, n)
        if self.start is None:
            self.start = t
        if k in JOG and not self.jog:
            return                              # das Jogwheel zittert schon bei Beruehrung des Tellers
        if k not in self.werte and s >> 4 == 9 and w == 0:
            return                              # Loslassen der vorigen Taste
        if k in self.vorher and not self.jog and n != 0x7F:
            return                              # wer noch am vorigen Element dreht, verschiebt sonst alles um eins
        self.werte.setdefault(k, []).append(w)
        self.zuletzt = t

    def fertig(self, t):
        if self.zuletzt is None or t - self.zuletzt < (1.4 if self.shift else 0.9):
            return False
        # bei gehaltener Taste (letzter Wert nicht 0) aufs Loslassen warten
        return all(w[-1] == 0 for (s, _), w in self.werte.items() if s >> 4 == 9)

    def ergebnis(self):
        return [{"status": f"{s:02X}", "nummer": n, "min": min(w), "max": max(w), "anzahl": len(w),
                 "stufen": len(set(w)), "erste": w[:6]} for (s, n), w in self.werte.items()]


class Geraet:
    def __init__(self):
        self.post = queue.SimpleQueue()
        ein, _ = finde(m.midiInGetNumDevs, m.midiInGetDevCapsW)
        aus, _ = finde(m.midiOutGetNumDevs, m.midiOutGetDevCapsW)
        self.rueckruf = CB(lambda h, art, u, a, b: self.post.put((time.time(), a or 0)) if art == 0x3C3 else None)
        self.i, self.o, self.schloss = ctypes.c_void_p(), ctypes.c_void_p(), threading.Lock()
        m.midiOutShortMsg.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        if (ein is None or aus is None or m.midiInOpen(ctypes.byref(self.i), ein, self.rueckruf, None, 0x30000)
                or m.midiOutOpen(ctypes.byref(self.o), aus, None, None, 0)):
            sys.exit("DDJ-S1 nicht erreichbar")
        m.midiInStart(self.i)

    def lesen(self):
        while True:
            try:
                t, a = self.post.get_nowait()
            except queue.Empty:
                return
            if a & 0xFF < 0xF0:
                yield t, a & 255, a >> 8 & 127, a >> 16 & 127

    def sende(self, s, n, w):
        with self.schloss:
            m.midiOutShortMsg(self.o, s | n << 8 | w << 16)

    def zu(self):
        for f in (m.midiInStop, m.midiInReset, m.midiInClose):
            f(self.i)
        m.midiOutClose(self.o)


class Fenster:
    def __init__(self, geraet, teile):
        self.g, self.teile = geraet, list(teile)
        self.daten = {"blinken": {}, "elemente": {}, "lichter": {}}
        try:
            self.daten.update(json.loads(ZIEL.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        self.blinkt, self.an, self.sammler, self.flut = [], True, None, False
        w = self.w = tk.Tk()
        w.title("DDJ-S1: Assistent")
        w.attributes("-topmost", True)
        w.configure(bg="#111", padx=24, pady=18)
        self.kopf, self.text, self.info = tk.StringVar(), tk.StringVar(), tk.StringVar()
        tk.Label(w, textvariable=self.kopf, bg="#111", fg="#c4c4c4", font=("Segoe UI", 12)).pack()
        tk.Label(w, textvariable=self.text, bg="#111", fg="#fff", font=("Segoe UI", 19, "bold"), width=46, height=4, wraplength=760).pack()
        tk.Label(w, textvariable=self.info, bg="#111", fg="#7fd48a", font=("Segoe UI", 13), height=2).pack()
        self.reihe = tk.Frame(w, bg="#111")
        self.reihe.pack(pady=(8, 0))
        w.protocol("WM_DELETE_WINDOW", self.schluss)
        threading.Thread(target=self._blinken, daemon=True).start()
        self.weiter_teil()

    def knoepfe(self, *liste):
        for k in self.reihe.winfo_children():
            k.destroy()
        for i, (t, f) in enumerate(liste):
            tk.Button(self.reihe, text=t, command=f, font=("Segoe UI", 14, "bold"), padx=14, pady=8, relief="flat",
                      bg="#fff" if i == 0 else "#444", fg="#111" if i == 0 else "#fff").pack(side="left", padx=7)

    def sichern(self):
        ZIEL.parent.mkdir(parents=True, exist_ok=True)
        ZIEL.write_text(json.dumps(self.daten, ensure_ascii=False, indent=1), encoding="utf-8")

    def _blinken(self):
        an = True
        while self.an:
            liste, ende = list(self.blinkt), time.time() + 0.5
            for s, n, w in liste:
                self.g.sende(s, n, w if an else 0)
            while self.flut and an and liste and liste == self.blinkt and time.time() < ende:
                for i, (s, n, w) in enumerate(liste):       # gegen Serato ansenden, das staendig ueberschreibt
                    self.g.sende(s, n, w)
                    if i % 32 == 31:
                        time.sleep(0.001)
                time.sleep(0.004)
            an = not an
            time.sleep(0.45 if len(self.blinkt) > 20 else 0.35)

    def weiter_teil(self):
        self.blinkt = []
        if not self.teile:
            self.kopf.set("")
            self.text.set("Geschafft, vielen Dank!")
            self.info.set("Das Fenster schließt sich gleich.")
            self.knoepfe()
            self.w.after(2500, self.schluss)
            return
        getattr(self, "teil_" + self.teile.pop(0))()

    # --- Teil 1
    def teil_blinken(self, i=0):
        if i == len(FRAGEN):
            return self.weiter_teil()
        text, decks = FRAGEN[i]
        self.kopf.set(f"Teil 1: Blinken bei laufender Musik ({i + 1} von {len(FRAGEN)})")
        self.text.set(text)
        self.info.set("")
        self.blinkt = [(0xB0 | d, 10, 10) for d in decks]

        def antwort(a):
            self.daten["blinken"][text.replace("\n", " ")] = a
            print("Blinken", i + 1, a, flush=True)
            self.sichern()
            self.teil_blinken(i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Ja", "Ja, aber es stockt", "Nein")])

    # --- Teil 2
    def teil_tasten(self):
        self.kopf.set("Teil 2: Bedienelemente anlernen")
        self.text.set(LEER)
        self.info.set("Danach nennt das Fenster ein Element, du bedienst es, und es geht von selbst weiter.")
        self.knoepfe(("Decks sind leer, los", lambda: self.element(0)), ("Teil überspringen", self.weiter_teil))

    def element(self, i, nochmal=False):
        i = max(i, 0)
        if i == len(ELEMENTE):
            self.sammler = None
            return self.weiter_teil()
        name = ELEMENTE[i]
        self.nr = i
        self.kopf.set(f"Teil 2: Element {i + 1} von {len(ELEMENTE)}")
        self.text.set(name)
        vorher = self.sammler.werte if self.sammler and not nochmal else ()
        self.sammler = Sammler(name, vorher)
        self.knoepfe(("Überspringen / reagiert nicht", lambda: self.fertig(None)), ("Zurück", lambda: self.element(i - 1, True)),
                     ("Teil beenden", self.weiter_teil))
        self.lauf = object()
        self.pruefe(self.lauf)

    def pruefe(self, lauf):
        if lauf is not self.lauf or not self.an:
            return
        for t, s, n, w in self.g.lesen():
            self.sammler.neu(t, s, n, w)
        if self.sammler.fertig(time.time()):
            return self.fertig(self.sammler.ergebnis())
        self.w.after(40, self.pruefe, lauf)

    def fertig(self, e):
        self.lauf = None
        name = ELEMENTE[self.nr]
        self.daten["elemente"][name] = e
        kurz = ", ".join(f"{x['status']} {x['nummer']:02X}" for x in e) if e else "übersprungen"
        self.info.set(f"✓ {name}: {kurz}")
        print(f"{name}: {kurz}", [(x["min"], x["max"], x["anzahl"], x["erste"]) for x in e or []], flush=True)
        self.sichern()
        self.element(self.nr + 1)

    def teil_mitte(self):
        self.kopf.set("Mixer, Effekte und Browser")
        self.text.set(LEER)
        self.info.set("Lautstärke und Kopfhörer vorher leise drehen.")
        self.knoepfe(("Decks sind leer, los", lambda: self.element(len(DECK))), ("Abbrechen", self.weiter_teil))

    def teil_nachfrage(self):
        ELEMENTE[:] = NACHFRAGE
        self.kopf.set("Kurze Nachfrage")
        self.text.set("Noch sechs Elemente.\nBitte beide Decks leer lassen.")
        self.info.set("Erst bedienen, wenn der Name erscheint, und danach kurz loslassen.")
        self.knoepfe(("Los", lambda: self.element(0)), ("Abbrechen", self.weiter_teil))

    # --- Teil 3: nur Elemente, die laut Bild des Geraets wirklich eine LED haben
    def teil_lichter(self, i=0):
        self.aus()
        if i >= len(LEDS):
            return self.weiter_teil()
        name, s, n = LEDS[i]
        self.kopf.set(f"Lichter prüfen ({i + 1} von {len(LEDS)})")
        self.text.set(f"Blinkt jetzt genau diese Taste?\n{name}")
        self.info.set(f"{s:02X} {n:02X}")
        self.blinkt = [(s, n, 127)]

        def antwort(a):
            self.daten["lichter"][name] = a
            print("Licht", name, f"{s:02X} {n:02X}", a, flush=True)
            self.sichern()
            self.teil_lichter(i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Ja", "Nein", "Eine andere")], ("Teil beenden", self.weiter_teil))

    # --- Teil 4: Anzeigen ohne Taste suchen
    def teil_anzeigen(self, i=0):
        self.aus()
        if i >= len(ANZEIGEN):
            return self.weiter_teil()
        name, stufen = ANZEIGEN[i]
        self.finder = Finder([gruppe(x) for x in stufen])

        def zeige():
            self.kopf.set(f"Anzeige suchen ({i + 1} von {len(ANZEIGEN)}), Schritt {self.finder.schritt + 1}")
            self.text.set(f"Achte nur auf:\n{name}\nÄndert sich dort etwas im Takt?")
            self.blinkt = list(self.finder.probe)

        def druck(ja):
            r = self.finder.antwort(ja)
            self.aus()
            if r is None:
                return zeige()
            print("Anzeige", name, "->", r, flush=True)
            self.daten.setdefault("anzeigen", {})[name] = r
            self.info.set(f"✓ {name}: {r}")
            self.sichern()
            self.teil_anzeigen(i + 1)
        self.knoepfe(("Ja", lambda: druck(True)), ("Nein", lambda: druck(False)),
                     ("Diese Anzeige überspringen", lambda: self.teil_anzeigen(i + 1)), ("Beenden", self.weiter_teil))
        zeige()

    # --- Ring am Jogwheel
    def teil_ring(self):
        self.kopf.set("Ring am Jogwheel")
        self.text.set("Bitte links einen Song laden und pausieren.\nEs blinkt gleich etwas am linken Deck.")
        self.info.set("")

        def los():
            self.text.set("Was blinkt jetzt am linken Deck?")
            self.blinkt = [(0x90, 0x1D, 127)]
            self.knoepfe(*[(a, lambda a=a: erste(a)) for a in ("Nur der Pfeil am Tempo-Fader", "Nur der Ring", "Beides", "Nichts davon")])

        def erste(a):
            print("90 1D:", a, flush=True)
            self.aus()
            if "Ring" in a or a == "Beides":
                return ende("90 1D")
            suche()

        def suche():
            raus = {(0x90, 0x1C), (0x90, 0x1D), (0xB0, 0x0A)}
            self.finder = Finder([[k for k in gruppe(x) if k[:2] not in raus] for x in
                                  ("90:0-127", "B0:0-119", "B0:0-119@64", "B0:0-119@10", "B0:0-119@1", "90:0-127@1", "92-9F:0-127", "B2-BF:0-119")])
            zeige()

        def zeige():
            self.kopf.set(f"Ring suchen, Schritt {self.finder.schritt + 1}")
            self.text.set("Ändert sich der RING am linken Jogwheel im Takt?\nAlle anderen Lichter bitte ignorieren.")
            self.blinkt = list(self.finder.probe)
            self.knoepfe(("Ja, der Ring", lambda: druck(True)), ("Nein", lambda: druck(False)), ("Aufhören", lambda: ende("nicht gefunden")))

        def druck(ja):
            r = self.finder.antwort(ja)
            self.aus()
            if r is None:
                return zeige()
            if len(self.finder.kandidaten) != 1 or not self.finder.sicher:
                return ende("nicht gefunden: " + r)
            self.blinkt = list(self.finder.kandidaten)
            self.kopf.set("Gegenprobe: " + r)
            self.text.set("Jetzt sende ich nur noch diesen einen Befehl.\nBlinkt wirklich der Ring?")
            self.knoepfe(("Ja", lambda: ende(r)), ("Nein, noch mal suchen", lambda: (self.aus(), suche())))

        def ende(r):
            self.aus()
            print("RING:", r, flush=True)
            self.daten.setdefault("anzeigen", {})["Ring links"] = r
            self.info.set("Ring: " + r)
            self.sichern()
            self.weiter_teil()
        self.knoepfe(("Song liegt links, los", los), ("Teil überspringen", self.weiter_teil))

    # --- Ringe und Pegel MASTER genauer ansehen
    def teil_feinheiten(self):
        self.kopf.set("Feinheiten (1 von 3): Ring links")
        self.text.set("Der Ring links bekommt nacheinander alle Werte.\nWas macht er?")
        lauf = self.lauf = object()

        def wert(w=0):
            if self.lauf is not lauf or not self.an:
                return self.g.sende(0xB0, 0x39, 0)
            self.g.sende(0xB0, 0x39, w)
            self.info.set(f"Wert {w}")
            self.w.after(110, wert, (w + 1) % 128)

        def antwort(a):
            print("Ring, Werte 0-127:", a, "| zuletzt", self.info.get(), flush=True)
            self.lauf = None
            rechts()

        def rechts():
            self.kopf.set("Feinheiten (2 von 3): Ring rechts")
            self.text.set("Blinkt jetzt der Ring RECHTS?")
            self.info.set("")
            self.blinkt = [(0xB1, 0x39, 127)]
            self.knoepfe(*[(a, lambda a=a: (print("Ring rechts B1 39:", a, flush=True), self.aus(), master(0))) for a in ("Ja", "Nein")])

        liste = [(s, n) for n in (0x6A, 0x68, 0x6C, 0x67, 0x6D, 0x66, 0x6E) for s in (0xB4,)] + [(0xB5, 0x69), (0xB6, 0x69), (0xBF, 0x69)]

        def master(i):
            self.aus()
            if i == len(liste):
                print("MASTER: nicht gefunden", flush=True)
                return self.weiter_teil()
            s, n = liste[i]
            self.kopf.set(f"Feinheiten (3 von 3): Pegel MASTER, Versuch {i + 1} von {len(liste)}")
            self.text.set("Blinkt jetzt die MITTLERE Spalte\nder Pegelanzeige (MASTER)?")
            self.info.set(f"{s:02X} {n:02X}")
            self.blinkt = [(s, n, 127)]
            self.knoepfe(("Ja", lambda: gefunden(s, n)), ("Nein", lambda: master(i + 1)))

        def gefunden(s, n):
            print(f"MASTER: {s:02X} {n:02X}", flush=True)
            lauflicht.MASTER = (s, n)
            self.aus()
            self.weiter_teil()
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Ein Abschnitt wandert", "Er füllt sich", "Er wird heller", "Nur an und aus")])
        wert()

    # --- Pegel MASTER, gruendliche Suche
    def teil_master(self, stufen=None):
        bekannt = {(0xB4, 0x69), (0xB4, 0x6B)}      # A und B
        stufen = stufen or [("Kanal 5, Regler, Wert 127", "B4:0-119"), ("Kanal 5, Regler, Wert 100", "B4:0-119@100"), ("Kanal 5, Regler, Wert 64", "B4:0-119@64"),
                  ("Kanal 5, Regler, Wert 32", "B4:0-119@32"), ("Kanal 5, Regler, Wert 7", "B4:0-119@7"), ("Kanal 5, Tasten", "94:0-127"),
                  ("Kanal 5, Tasten, Wert 64", "94:0-127@64"), ("Kanal 6 bis 16, Regler", "B5-BF:0-119"), ("Kanal 6 bis 16, Regler, Wert 64", "B5-BF:0-119@64"),
                  ("Kanal 6 bis 16, Regler, Wert 7", "B5-BF:0-119@7"), ("Kanal 6 bis 16, Tasten", "95-9F:0-127"), ("Kanal 1 bis 4", "B0-B3:0-119+90-93:0-127"),
                  ("Druck und Pitch", "D0-DF:0+E0-EF:0+A0-AF:0-127")]
        self.finder = f = Finder([[k for k in gruppe(x) if k[:2] not in bekannt] for _, x in stufen])

        def zeige():
            self.kopf.set("Pegel MASTER: " + (f"eingrenzen, noch {len(f.kandidaten)}" if f.sicher else f"{stufen[f.phase][0]} ({f.phase + 1} von {len(stufen)})"))
            self.text.set("Ändert sich die MITTLERE Pegelspalte (MASTER)?\nA, B und alles andere bitte ignorieren.")
            self.blinkt = list(f.probe)
            self.knoepfe(("Ja, MASTER", lambda: druck(True)), ("Nein", lambda: druck(False)), ("Aufhören", lambda: ende("abgebrochen")))

        def druck(ja):
            e = f.antwort(ja)
            self.aus()
            if e is None:
                return zeige()
            if len(f.kandidaten) != 1 or not f.sicher:
                return ende(e)
            self.blinkt = list(f.kandidaten)
            self.kopf.set("Gegenprobe: " + e)
            self.text.set("Jetzt sende ich nur noch diesen einen Befehl.\nBlinkt MASTER?")
            self.knoepfe(("Ja", lambda: ende(e)), ("Nein", lambda: ende("Gegenprobe gescheitert: " + e)))

        def ende(e):
            self.aus()
            print("MASTER:", e, flush=True)
            self.flut = False
            self.daten.setdefault("anzeigen", {})["Pegel MASTER"] = e
            self.sichern()
            self.weiter_teil()
        self.info.set("")
        zeige()

    def teil_masterflut(self):
        """Wie teil_master, aber ununterbrochen gesendet: Serato koennte den Pegel sonst sofort ueberschreiben."""
        self.flut = True
        self.teil_master([("Kanal 5, Regler", "B4:0-119"), ("Kanal 5, Regler, Wert 100", "B4:0-119@100"), ("Kanal 5, Regler, Wert 64", "B4:0-119@64"),
                          ("Kanal 5, Regler, Wert 10", "B4:0-119@10"), ("Kanal 5, Tasten", "94:0-127"), ("Kanal 1 und 2, Regler", "B0-B1:0-119"),
                          ("Kanal 3 und 4, Regler", "B2-B3:0-119"), ("Kanal 6 und 7, Regler", "B5-B6:0-119"), ("Kanal 8 bis 11, Regler", "B7-BA:0-119"),
                          ("Kanal 12 bis 16, Regler", "BB-BF:0-119")])

    # --- Welcher Wert leuchtet wo auf dem Ring?
    def teil_ringlage(self, i=0):
        werte = (0, 1, 16, 32, 48, 64, 96, 127)
        if i == len(werte):
            self.g.sende(0xB0, 0x39, 0)
            return self.weiter_teil()
        w = werte[i]
        self.kopf.set(f"Ring links ({i + 1} von {len(werte)})")
        self.text.set("Wo leuchtet der Abschnitt auf dem linken Ring?\n(Mitte des Abschnitts)")
        self.info.set(f"Wert {w}")
        self.g.sende(0xB0, 0x39, w)

        def antwort(a):
            print("Ringlage Wert", w, a, flush=True)
            self.daten.setdefault("ring", {})[str(w)] = a
            self.sichern()
            self.teil_ringlage(i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Oben", "Rechts", "Unten", "Links", "Dunkel", "Ganzer Ring")])

    # --- Kann der Streifen der Nadelsuche mehr als von links fuellen?
    def teil_streifen(self, i=0):
        werte = (5, 11, 12, 14, 16, 18, 20, 21, 24, 28, 32, 40, 48, 56)
        if i == len(werte):
            self.g.sende(0xB0, 0x0A, 0)
            return self.weiter_teil()
        w = werte[i]
        self.kopf.set(f"Streifen der Nadelsuche links ({i + 1} von {len(werte)})")
        self.text.set("Bitte links einen Song laden und pausieren.\nWie leuchtet der Streifen jetzt?")
        self.info.set(f"Wert {w}")
        self.g.sende(0xB0, 0x0A, 0)
        self.w.after(250, lambda: self.g.sende(0xB0, 0x0A, w))

        def antwort(a):
            print("Streifen Wert", w, a, flush=True)
            self.teil_streifen(i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Dunkel", "Von links gefüllt", "Um die Mitte", "Nur ein Abschnitt", "Ganz voll", "Von rechts gefüllt")])

    # --- Streifen: genaue Werte um die Mitte
    def teil_streifenmitte(self, i=0):
        werte = tuple(range(21, 33))
        if i == len(werte):
            self.g.sende(0xB0, 0x0A, 0)
            return self.weiter_teil()
        w = werte[i]
        self.kopf.set(f"Streifen um die Mitte ({i + 1} von {len(werte)})")
        self.text.set("Links ist ein Song geladen und pausiert.\nWie breit leuchtet die MITTE des Streifens links?")
        self.info.set(f"Wert {w}")
        self.g.sende(0xB0, 0x0A, w)

        def antwort(a):
            print("Mitte Wert", w, a, flush=True)
            self.teil_streifenmitte(i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Dunkel", "Schmal", "Mittel", "Breit", "Ganz voll", "Nicht um die Mitte")])

    # --- Eigene Standby-Animation ansehen
    def teil_standby(self, takt=1.0):
        self.teil_lauflicht(takt, lauflicht.Standby)
        self.kopf.set("Dein Standby-Licht")
        self.text.set("Ruhige Fassung: Alles atmet langsam gemeinsam.\nWie gefällt es dir?")

    # --- Bestimmt der gesendete Wert die Helligkeit?
    def teil_helligkeit(self, i=0):
        proben = [("Hot Cue 1 bis 5 links bekommen die Werte 1, 16, 32, 64 und 127.\nLeuchten sie unterschiedlich hell?",
                   [(0x90, 0x2A + k, w) for k, w in enumerate((1, 16, 32, 64, 127))]),
                  ("Jetzt Hot Cue 1 bis 5 links mit 2, 4, 8, 12 und 127.\nLeuchten sie unterschiedlich hell?",
                   [(0x90, 0x2A + k, w) for k, w in enumerate((2, 4, 8, 12, 127))])]
        self.aus()
        if i == len(proben):
            return self.weiter_teil()
        text, self.gesetzt = proben[i]
        self.kopf.set(f"Helligkeit ({i + 1} von {len(proben)})")
        self.text.set(text)
        self.info.set("Am besten auch ein Foto davon machen.")
        for x in self.gesetzt:
            self.g.sende(*x)

        def antwort(a):
            print("Helligkeit", [x[2] for x in self.gesetzt], "->", a, flush=True)
            for s_, n, _ in self.gesetzt:
                self.g.sende(s_, n, 0)
            self.w.after(300, self.teil_helligkeit, i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Ja, unterschiedlich hell", "Alle gleich hell", "Einige bleiben dunkel")])

    # --- Hat der Streifen noch unbekannte Muster?
    def teil_streifensuche(self, von=31):
        self.kopf.set("Streifen der Nadelsuche: die restlichen Werte")
        self.text.set("Schau nur auf den roten Streifen LINKS.\nKlick sofort, sobald dort etwas leuchtet.")
        lauf, stelle = object(), [von]
        self.lauf = lauf

        def weiter():
            if self.lauf is not lauf or not self.an:
                return
            if stelle[0] > 127:
                return ende()
            self.info.set(f"Wert {stelle[0]} von 127")
            self.g.sende(0xB0, 0x0A, stelle[0])
            stelle[0] += 1
            self.w.after(350, weiter)

        def leuchtet():
            self.lauf = None
            w = max(von, stelle[0] - 3)                 # die Reaktion dauert etwas: langsam noch einmal ab hier
            print("Streifen leuchtet um Wert", stelle[0] - 1, flush=True)
            einzeln(w, w + 14)

        def einzeln(w, bis):
            if w > min(bis, 127):
                return self.teil_streifensuche(w) if w <= 127 else ende()
            self.g.sende(0xB0, 0x0A, 0)
            self.w.after(150, lambda: self.g.sende(0xB0, 0x0A, w))
            self.text.set("Wie leuchtet der Streifen bei diesem Wert?")
            self.info.set(f"Wert {w}")
            self.knoepfe(*[(a, lambda a=a: (print("Streifen Wert", w, a, flush=True), einzeln(w + 1, bis)))
                           for a in ("Dunkel", "Aus der Mitte, schmal", "Aus der Mitte, breit", "Ganz voll", "Anders")])

        def ende():
            self.lauf = None
            self.g.sende(0xB0, 0x0A, 0)
            print("Streifensuche zu Ende", flush=True)
            self.weiter_teil()
        self.knoepfe(("Jetzt leuchtet etwas!", leuchtet), ("Überspringen", ende))
        weiter()

    # --- C.F. REV: dimmbar?
    def teil_cfrev(self):
        self.kopf.set("Kleines Licht von C.F. REV unter der Pegelanzeige")
        self.text.set("Wird das Licht langsam heller und wieder dunkler?")
        self.info.set("Ein Durchgang dauert 4 Sekunden.")
        lauf = self.lauf = object()

        def bild():
            while self.lauf is lauf and self.an:
                p = time.time() % 4 / 2
                self.g.sende(0x94, 0x66, round(127 * (p if p < 1 else 2 - p)))
                time.sleep(0.02)

        def antwort(a):
            self.lauf = None
            print("C.F. REV:", a, flush=True)
            self.weiter_teil()
        threading.Thread(target=bild, daemon=True).start()
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in ("Ja, es dimmt", "Nur an und aus", "Es flackert", "Nichts zu sehen")])

    # --- VINYL: nur das Licht oder auch der Modus?
    def teil_vinyl(self, i=0):
        halten = "Leg die Hand kurz OBEN auf den linken Teller.\nWas macht der Song?"
        antworten = ("Er hält an", "Er läuft weiter", "Weiß nicht")
        schritte = [
            ("Bitte LINKS einen Song laufen lassen.\nLeuchtet die Taste VINYL links? Sonst einmal drücken.", ("Sie leuchtet jetzt", "Geht nicht"), None),
            (halten, antworten, None),
            ("Ich habe das Licht gerade ausgeschaltet.\nWie sieht VINYL links aus?", ("Dunkel", "Leuchtet noch"), 0),
            (halten, antworten, None),
            ("Drück VINYL links genau EINMAL.\nWie sieht die Taste jetzt aus?", ("Sie leuchtet", "Sie ist dunkel"), None),
            (halten, antworten, None)]
        if i == len(schritte):
            print("VINYL-Test zu Ende", flush=True)
            return self.weiter_teil()
        text, wahl, licht = schritte[i]
        for _ in self.g.lesen():
            pass
        if licht is not None:
            self.g.sende(0x90, 0x35, licht)
        self.kopf.set("Taste VINYL: nur das Licht oder auch die Funktion?")
        self.text.set(text)
        self.info.set(f"Schritt {i + 1} von {len(schritte)}")

        def antwort(a):
            signale = sorted({f"{x:02X} {n:02X}" for _, x, n, _ in self.g.lesen()})
            print(f"VINYL Schritt {i + 1}: {a} | Signale: {', '.join(signale) or 'keine'}", flush=True)
            self.teil_vinyl(i + 1)
        self.knoepfe(*[(a, lambda a=a: antwort(a)) for a in wahl])

    # --- Entwuerfe fuer das Standby-Licht vergleichen
    def teil_entwuerfe(self, i=0):
        arten = [("A: Sanfte Welle aus der Mitte", lauflicht.Standby),
                 ("B: Dein Favorit, Hot Cues wandern mit dem Punkt", lauflicht.StandbyPunktWeich),
                 ("C: wie B, aber PLAY und CUE leuchten durchgehend", lauflicht.StandbyTastenAn)]
        name, art = arten[i]
        self.kopf.set("Standby-Licht: Welcher Entwurf gefällt dir?")
        self.text.set(name)
        self.info.set("Du kannst beliebig oft hin und her schalten.")
        licht, start = art(), time.time()
        lauf = self.lauf = object()

        def bild():
            while self.lauf is lauf and self.an:
                for x in licht.aenderungen(time.time() - start):
                    self.g.sende(*x)
                licht.halten(self.g.sende)

        def aus():
            faden.join(0.3)
            for (s, n), w in licht.jetzt.items():
                if w:
                    self.g.sende(s, n, 0)
            licht.loslassen(self.g.sende)
            licht.jetzt = {}

        def nimm():
            self.lauf = None
            aus()
            print("GEWAEHLT:", name, flush=True)
            self.weiter_teil()

        def keiner():
            self.lauf = None
            aus()
            print("GEWAEHLT: keiner", flush=True)
            self.weiter_teil()

        def zeig(k):
            self.lauf = None
            aus()
            print("angesehen", arten[k][0], flush=True)
            self.teil_entwuerfe(k)
        self.knoepfe(("Den nehme ich", nimm), *[(f"{a[0][0]} ansehen", lambda k=k: zeig(k)) for k, a in enumerate(arten) if k != i], ("Keiner davon", keiner))
        faden = threading.Thread(target=bild, daemon=True)
        faden.start()

    # --- Lauflicht ansehen
    def teil_lauflicht(self, takt=1.0, art=Lauflicht):
        self.kopf.set("Lauflicht für Pausen")
        self.text.set("Die Welle läuft hin und zurück.\nWie gefällt dir das Tempo?")
        self.info.set("Tempo wie im Original" if takt == 1 else f"{takt:.0%} des Originaltempos")
        licht, lauf = art(takt), object()
        self.lauf, start = lauf, time.time()

        def bild():
            if self.lauf is not lauf or not self.an:
                return
            for s, n, w in licht.aenderungen(time.time() - start):
                self.g.sende(s, n, w)
            if art is Lauflicht:
                self.w.after(25, bild)

        def tempo(a, neu):
            print(art.__name__, f"Tempo {takt:.2f}:", a, flush=True)
            if neu:
                return self.teil_standby(neu) if art is lauflicht.Standby else self.teil_lauflicht(neu)
            self.lauf = None
            for (s, n), w in licht.jetzt.items():
                if w:
                    self.g.sende(s, n, 0)
            self.text.set("Das Lauflicht ist aus.\nLeuchten wieder die richtigen Tasten, so wie vorher?")
            self.info.set("")
            self.knoepfe(*[(b, lambda b=b: danach(b)) for b in ("Ja, alles richtig", "Nein, einige sind dunkel")])

        def danach(b):
            print("Lichter danach:", b, flush=True)
            if b.startswith("Ja"):
                return self.weiter_teil()
            self.text.set("Drück bitte einmal kurz SHIFT links\nund danach VINYL links zweimal. Kommen die Lichter zurück?")
            self.knoepfe(*[(c, lambda c=c: (print("Nach SHIFT und VINYL:", c, flush=True), self.weiter_teil()))
                           for c in ("Alle sind zurück", "Nur VINYL", "Nein")])
        self.knoepfe(("Passt so", lambda: tempo("passt", None)), ("Zu schnell", lambda: tempo("zu schnell", takt * 0.8)),
                     ("Zu langsam", lambda: tempo("zu langsam", takt * 1.25)), ("Es flackert", lambda: tempo("flackert", None)))
        if art is Lauflicht:
            return bild()

        def schnell():                              # weiches Licht braucht rund 200 Bilder je Sekunde
            while self.lauf is lauf and self.an:
                bild()
                time.sleep(0.02)
        threading.Thread(target=schnell, daemon=True).start()

    def aus(self):
        alt, self.blinkt = self.blinkt, []
        for s, n, _ in alt:
            self.g.sende(s, n, 0)

    def schluss(self):
        self.an = False
        self.sichern()
        self.w.destroy()


if __name__ == "__main__":
    g = Geraet()
    for kanal in (0, 1):                    # Reste eines abgebrochenen Fensters
        g.sende(0xB0 | kanal, 0x39, 0)
    f = Fenster(g, sys.argv[1:] or ("blinken", "tasten", "lichter"))
    f.w.mainloop()
    f.an = False
    time.sleep(0.5)
    for a in f.blinkt:
        g.sende(a[0], a[1], 0)
    g.zu()
    print("Fertig", flush=True)
