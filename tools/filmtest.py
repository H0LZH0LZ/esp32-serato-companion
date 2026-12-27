#!/usr/bin/env python3
"""Spielt alle Lichtmuster des DDJ-S1 nacheinander ab, damit man sie filmen und danach auswerten kann.

  python tools/filmtest.py

Startzeichen: Alle Hot Cues blinken dreimal. Danach zeigen die rechten Hot Cues die Schrittnummer als
Dualzahl (Hot Cue 1 = 1, 2 = 2, 3 = 4, 4 = 8, 5 = 16; REC MODE wechselt bei jedem Schritt).
"""
import sys
import threading
import time
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "laptop"))
from assistent import Geraet  # noqa: E402
from lauflicht import Standby  # noqa: E402

CUES = (0x2A, 0x2B, 0x2C, 0x2D, 0x2E)


def ablauf():
    """[(Name, Sekunden, [(Status, Nummer, Wert)])], jeder Eintrag ist ein Schritt."""
    schritte = [(f"Streifen {w}", 0.5, [(0xB0, 0x0A, w)]) for w in range(0, 41)]
    schritte += [("Streifen aus", 0.5, [(0xB0, 0x0A, 0)])]
    schritte += [(f"Ring {w}", 0.2, [(0xB0, 0x39, w)]) for w in range(0, 128)]
    schritte += [("Ring aus", 0.5, [(0xB0, 0x39, 0)])]
    for w in (127, 64):
        schritte += [(f"Pegel B4 {n:02X} = {w}", 0.4, [(0xB4, n, w)]) for n in range(0x60, 0x78)]
    return schritte


def main():
    g, schritte = Geraet(), ablauf()
    dauer = sum(s[1] for s in schritte)
    f = tk.Tk()
    f.title("DDJ-S1: Filmtest")
    f.attributes("-topmost", True)
    f.configure(bg="#111", padx=24, pady=20)
    text, lauf = tk.StringVar(value=f"Handy bereit? Der Durchlauf dauert {dauer + 32:.0f} Sekunden."), {"an": True}
    tk.Label(f, textvariable=text, bg="#111", fg="#fff", font=("Segoe UI", 18, "bold"), width=44, height=4, wraplength=720).pack()
    knopf = tk.Button(f, text="Start", font=("Segoe UI", 18, "bold"), width=14, height=2, bg="#fff", fg="#111", relief="flat")
    knopf.pack(pady=(10, 0))

    def sag(t):
        f.after(0, text.set, t)

    def nummer(k):
        for i, n in enumerate(CUES):
            g.sende(0x91, n, 127 if k >> i & 1 else 0)
        g.sende(0x91, 0x2F, 127 * (k & 1))

    def spiele():
        for r in range(8, 0, -1):
            sag(f"Jetzt filmen, das ganze Gerät im Bild.\nStart in {r} ...")
            time.sleep(1)
        sag("Es läuft. Bitte ruhig weiterfilmen.")
        for _ in range(3):
            for w in (127, 0):
                for d in (0x90, 0x91):
                    for n in CUES:
                        g.sende(d, n, w)
                time.sleep(0.25)
        time.sleep(0.5)
        start = naechster = time.perf_counter()
        vorher = []
        for k, (name, s, befehle) in enumerate(schritte):
            if not lauf["an"]:
                return
            for a in vorher:
                if a[:2] not in [b[:2] for b in befehle]:
                    g.sende(a[0], a[1], 0)
            nummer(k % 32)
            print(f"{time.perf_counter() - start:.3f};{k};{name}", flush=True)
            naechster += s
            while time.perf_counter() < naechster:
                for b in befehle:
                    g.sende(*b)                 # laufend, damit Serato nicht dazwischenfunkt
                time.sleep(0.012)
            vorher = befehle
        for a in vorher:
            g.sende(a[0], a[1], 0)
        nummer(0)
        time.sleep(1)
        sag("Zum Schluss das ruhige Standby-Licht.")
        print(f"{time.perf_counter() - start:.3f};-;Standby", flush=True)
        licht, t0 = Standby(), time.perf_counter()
        while lauf["an"] and time.perf_counter() - t0 < 20:
            for x in licht.aenderungen(time.perf_counter() - t0):
                g.sende(*x)
            time.sleep(0.02)
        for (s, n), w in licht.jetzt.items():
            if w:
                g.sende(s, n, 0)
        sag("Fertig! Das Video bitte hier in den Chat schicken.")
        print("Fertig", flush=True)
        f.after(0, lambda: knopf.configure(text="Noch einmal", state="normal"))

    def los():
        knopf.configure(state="disabled")
        threading.Thread(target=spiele, daemon=True).start()

    def zu():
        lauf["an"] = False
        f.after(300, f.destroy)
    knopf.configure(command=los)
    f.protocol("WM_DELETE_WINDOW", zu)
    f.mainloop()
    g.zu()


if __name__ == "__main__":
    main()
