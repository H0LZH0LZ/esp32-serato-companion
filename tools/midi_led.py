#!/usr/bin/env python3
"""Laesst Lichter am DDJ-S1 blinken, um Befehle zu finden. Geht auch, waehrend Serato laeuft. Nur Windows.

  python tools/midi_led.py "B0:3" "90:63" "B0:0-119"

Jede Angabe ist eine Gruppe: Status (hex, auch Bereich 92-9F) : Nummern (dezimal, Bereich oder Komma) @ Wert,
mehrere mit + verbunden. Ohne @ gilt 127. Bei Ex (Pitch) und Dx (Kanaldruck) zaehlt nur der Wert, Nummer 0 angeben.
Gruppe 1 blinkt einmal, Gruppe 2 zweimal und so weiter, dann von vorn, bis Strg+C oder --runden N.
Gesendet werden nur Kanalbefehle (Note, Druck, Controller 0 bis 119, Kanaldruck, Pitch), nie SysEx.
"""
import argparse
import ctypes
import re
import sys
import time

from midi_mitschnitt import finde, m

m.midiOutShortMsg.argtypes = [ctypes.c_void_p, ctypes.c_uint32]


def gruppe(text):
    befehle = []
    for teil in text.split("+"):
        teil, _, wert = teil.partition("@")
        status, nummern = teil.split(":")
        von, _, bis = status.partition("-")
        for s in range(int(von, 16), int(bis or von, 16) + 1):
            if s >> 4 not in (0x9, 0xA, 0xB, 0xD, 0xE):
                raise SystemExit("nur 9x, Ax, Bx, Dx und Ex")
            for n in nummern.split(","):
                a, b = (re.fullmatch(r"(\d+)(?:-(\d+))?", n).groups())
                befehle += [(s, k, int(wert or 127)) for k in range(int(a), int(b or a) + 1)
                            if k < (120 if s >> 4 == 0xB else 128)]
    return befehle


def main():
    p = argparse.ArgumentParser()
    p.add_argument("gruppen", nargs="+")
    p.add_argument("--runden", type=int, default=20)
    a = p.parse_args()
    gruppen = [gruppe(g) for g in a.gruppen]
    nr, c = finde(m.midiOutGetNumDevs, m.midiOutGetDevCapsW)
    if nr is None:
        sys.exit("Kein DDJ gefunden")
    h = ctypes.c_void_p()
    if m.midiOutOpen(ctypes.byref(h), nr, None, None, 0):
        sys.exit("Ausgang belegt")

    def sende(befehle, an):
        fehler = 0
        for i, (s, n, wert) in enumerate(befehle):
            wert = wert if an else 0
            fehler += bool(m.midiOutShortMsg(h, s | (wert if s >> 4 == 0xD else n) << 8 | wert << 16))
            if i % 32 == 31:
                time.sleep(0.008)       # in Paketen, damit das Geraet mitkommt
        return fehler

    try:
        for runde in range(a.runden):
            for i, g in enumerate(gruppen, 1):
                fehler = 0
                for _ in range(i):
                    fehler += sende(g, True)
                    time.sleep(0.45)
                    fehler += sende(g, False)
                    time.sleep(0.4)
                if runde == 0:
                    print(f"Gruppe {i}: {a.gruppen[i - 1]}, {len(g)} Befehle, Fehler {fehler}", flush=True)
                time.sleep(2.5)
            print(f"Runde {runde + 1} fertig {time.strftime('%H:%M:%S')}", flush=True)
            time.sleep(4)
    except KeyboardInterrupt:
        pass
    finally:
        for g in gruppen:
            sende(g, False)
        m.midiOutClose(h)


if __name__ == "__main__":
    main()
