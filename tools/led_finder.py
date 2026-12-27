#!/usr/bin/env python3
"""Findet den Befehl fuer eine Anzeige am DDJ-S1: ein Fenster mit Ja und Nein, den Rest macht die Halbierungssuche.

  python tools/led_finder.py

Geht, waehrend Serato laeuft. Wichtig: Song auf dem linken Deck laden, in die Mitte springen, pausieren.
Mit leerem Deck bleibt der Streifen der Nadelsuche dunkel. Gesendet werden nur Noten und Controller 0 bis 119.
"""
import ctypes
import sys
import threading
import time
import tkinter as tk

from midi_led import gruppe
from midi_mitschnitt import finde, m

START = [("Regler links", "B0:0-119"), ("Tasten links", "90:0-127"), ("Regler links, mittel", "B0:0-119@64"),
         ("Regler links, klein", "B0:0-119@10"), ("Tasten links, klein", "90:0-127@10"),
         ("Regler, andere Kanäle", "B1-BF:0-119"), ("Tasten, andere Kanäle", "91-9F:0-127")]


class Finder:
    def __init__(self, stufen=None):
        self.stufen = stufen or [gruppe(t) for _, t in START]
        self.phase = self.schritt = 0
        self.kandidaten = self.probe = self.stufen[0]
        self.sicher = False         # kam schon ein Ja?
        self.protokoll = []

    def antwort(self, ja):
        """Naechste Probe festlegen. Liefert None oder das Ergebnis als Text."""
        self.schritt += 1
        self.protokoll.append((len(self.probe), self.probe[0], self.probe[-1], ja))
        if ja:
            self.sicher, self.kandidaten = True, self.probe
        elif not self.sicher:
            self.phase += 1
            if self.phase == len(self.stufen):
                return "nichts gefunden"
            self.kandidaten = self.probe = self.stufen[self.phase]
            return None
        else:
            weg = set(self.probe)
            self.kandidaten = [k for k in self.kandidaten if k not in weg]
        if not self.kandidaten:
            return "widerspruechlich"
        if len(self.kandidaten) == 1:
            s, n, w = self.kandidaten[0]
            return f"{s:02X} {n:02X} (Nummer {n}, Wert {w})"
        self.probe = self.kandidaten[:(len(self.kandidaten) + 1) // 2]
        return None


def main():
    nr, _ = finde(m.midiOutGetNumDevs, m.midiOutGetDevCapsW)
    h = ctypes.c_void_p()
    if nr is None or m.midiOutOpen(ctypes.byref(h), nr, None, None, 0):
        sys.exit("DDJ-S1 nicht erreichbar")
    schloss = threading.Lock()

    def sende(befehle, an):
        with schloss:
            for i, (s, n, w) in enumerate(befehle):
                m.midiOutShortMsg(h, s | n << 8 | (w if an else 0) << 16)
                if i % 32 == 31:
                    time.sleep(0.005)

    f, lauf = Finder(), {"an": True, "modus": "suche"}
    sende(gruppe("B2-BF:0-119+92-9F:0-127"), False)     # Reste frueherer Versuche ausschalten

    def blinken():
        while lauf["an"]:
            if lauf["modus"] == "werte":                # gefundenen Befehl durch alle Werte schieben
                s, n, _ = f.kandidaten[0]
                for w in (*range(0, 128, 8), 127):
                    if lauf["modus"] != "werte" or not lauf["an"]:
                        break
                    sende([(s, n, w)], True)
                    fenster.after(0, text.set, f"Wert {w}\nWandert der Streifen mit?")
                    time.sleep(0.35)
                continue
            probe = f.probe
            sende(probe, True)
            time.sleep(0.4)
            sende(probe, False)
            time.sleep(0.35)

    fenster = tk.Tk()
    fenster.title("DDJ-S1: Nadelsuche")
    fenster.attributes("-topmost", True)
    fenster.configure(bg="#111", padx=24, pady=20)
    text = tk.StringVar()

    def zeige():
        text.set(f"Schritt {f.schritt + 1}\nBlinkt der Streifen der Nadelsuche links?")

    def druck(ja):
        if lauf["modus"] == "werte":
            print("Wandert mit den Werten:", "ja" if ja else "nein", flush=True)
            return ende()
        ergebnis = f.antwort(ja)
        print(f"Schritt {f.schritt}: {f.protokoll[-1]}", flush=True)
        if ergebnis is None:
            zeige()
        else:
            print("ERGEBNIS:", ergebnis, flush=True)
            if len(f.kandidaten) == 1 and f.sicher:
                lauf["modus"] = "werte"
            else:
                ende()

    def ende():
        lauf["an"] = False
        fenster.after(900, fenster.destroy)
        text.set("Fertig, danke!")

    tk.Label(fenster, textvariable=text, bg="#111", fg="#fff", font=("Segoe UI", 18), width=36, height=3).pack()
    reihe = tk.Frame(fenster, bg="#111")
    reihe.pack(pady=(14, 0))
    for t, w, farbe in (("Ja, blinkt", True, "#fff"), ("Nein", False, "#444")):
        tk.Button(reihe, text=t, command=lambda w=w: druck(w), font=("Segoe UI", 18, "bold"), width=11, height=2,
                  bg=farbe, fg="#111" if w else "#fff", relief="flat").pack(side="left", padx=10)
    zeige()
    threading.Thread(target=blinken, daemon=True).start()
    fenster.protocol("WM_DELETE_WINDOW", ende)
    fenster.mainloop()
    lauf["an"] = False
    time.sleep(0.9)
    m.midiOutClose(h)


if __name__ == "__main__":
    main()
