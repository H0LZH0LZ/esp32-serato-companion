#!/usr/bin/env python3
"""Laesst den Streifen der Nadelsuche blinken: 20 s links, 20 s rechts, im Wechsel. Zum Testen neben Serato.

  python tools/nadel_blinken.py [Runden]

Befehl: B0 0A (links) und B1 0A (rechts), Wert 0 bis 10 = beleuchtete Stufen.
"""
import ctypes
import sys
import time

from midi_mitschnitt import finde, m


def main():
    nr, _ = finde(m.midiOutGetNumDevs, m.midiOutGetDevCapsW)
    h = ctypes.c_void_p()
    m.midiOutShortMsg.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    if nr is None or m.midiOutOpen(ctypes.byref(h), nr, None, None, 0):
        sys.exit("DDJ-S1 nicht erreichbar")
    try:
        for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 1):
            for kanal, name in ((0, "links"), (1, "rechts")):
                print(time.strftime("%H:%M:%S"), name, flush=True)
                ende, an = time.time() + 20, True
                while time.time() < ende:
                    m.midiOutShortMsg(h, 0xB0 | kanal | 10 << 8 | (10 if an else 0) << 16)
                    an = not an
                    time.sleep(0.35)
    finally:
        m.midiOutClose(h)       # Serato setzt den Streifen bei der naechsten Stufe wieder selbst


if __name__ == "__main__":
    main()
