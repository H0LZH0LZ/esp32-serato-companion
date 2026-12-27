#!/usr/bin/env python3
"""Zeichnet auf, was der DDJ-S1 per MIDI schickt. Geht auch, waehrend Serato laeuft. Nur Windows, ohne Zusatzpakete.

  python tools/midi_mitschnitt.py             lauscht bis Strg+C, sendet nichts
  python tools/midi_mitschnitt.py --kennung   fragt zusaetzlich einmal nach Hersteller und Version (SysEx-Standard)

Rohdaten landen in privat/midi/ (nicht im Repository): Uhrzeit;Status;Daten1;Daten2
"""
import ctypes
import os
import queue
import sys
import time
from ctypes import wintypes as w
from pathlib import Path

m = ctypes.WinDLL("winmm")


class Caps(ctypes.Structure):       # Anfang von MIDIINCAPS und MIDIOUTCAPS
    _fields_ = [("mid", w.WORD), ("pid", w.WORD), ("version", w.DWORD), ("name", w.WCHAR * 32), ("rest", w.WORD * 6)]


class Hdr(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("size", w.DWORD), ("used", w.DWORD), ("user", ctypes.c_void_p),
                ("flags", w.DWORD), ("next", ctypes.c_void_p), ("res", ctypes.c_void_p), ("offset", w.DWORD),
                ("res2", ctypes.c_void_p * 8)]


CB = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, w.UINT, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
m.midiInOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), w.UINT, CB, ctypes.c_void_p, w.DWORD]
m.midiOutOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.DWORD]
for f in (m.midiInStart, m.midiInStop, m.midiInReset, m.midiInClose, m.midiOutClose):
    f.argtypes = [ctypes.c_void_p]
for f in (m.midiInPrepareHeader, m.midiInAddBuffer, m.midiOutPrepareHeader, m.midiOutLongMsg):
    f.argtypes = [ctypes.c_void_p, ctypes.POINTER(Hdr), w.UINT]


def finde(anzahl, caps, teil="DDJ"):
    for i in range(anzahl()):
        c = Caps()
        caps(i, ctypes.byref(c), 84 if caps is m.midiOutGetDevCapsW else 76)
        if teil in c.name:
            return i, c
    return None, None


ART = {0x8: "Note aus", 0x9: "Note", 0xA: "Druck", 0xB: "CC", 0xC: "Programm", 0xD: "Kanaldruck", 0xE: "Pitch"}


def main():
    nr, c = finde(m.midiInGetNumDevs, m.midiInGetDevCapsW)
    if nr is None:
        sys.exit("Kein DDJ gefunden")
    post = queue.SimpleQueue()

    def empfang(h, art, nutzer, a, b):          # laeuft im Thread von Windows: nur weiterreichen
        post.put((time.time(), art, a or 0))

    rueckruf, h = CB(empfang), ctypes.c_void_p()
    if m.midiInOpen(ctypes.byref(h), nr, rueckruf, None, 0x30000):
        sys.exit("Eingang belegt")
    puffer = ctypes.create_string_buffer(1024)
    kopf = Hdr(data=ctypes.cast(puffer, ctypes.c_void_p).value, size=1024)
    m.midiInPrepareHeader(h, ctypes.byref(kopf), ctypes.sizeof(Hdr))
    m.midiInAddBuffer(h, ctypes.byref(kopf), ctypes.sizeof(Hdr))
    m.midiInStart(h)
    print(f"{time.strftime('%H:%M:%S')} lausche auf {c.name} (Hersteller {c.mid}, Produkt {c.pid}, Treiber {c.version:#x})", flush=True)

    if "--kennung" in sys.argv:
        aus, _ = finde(m.midiOutGetNumDevs, m.midiOutGetDevCapsW)
        o = ctypes.c_void_p()
        if aus is not None and not m.midiOutOpen(ctypes.byref(o), aus, None, None, 0):
            frage = ctypes.create_string_buffer(bytes([0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7]), 6)
            hk = Hdr(data=ctypes.cast(frage, ctypes.c_void_p).value, size=6, used=6)
            m.midiOutPrepareHeader(o, ctypes.byref(hk), ctypes.sizeof(Hdr))
            print("Kennung angefragt:", m.midiOutLongMsg(o, ctypes.byref(hk), ctypes.sizeof(Hdr)), flush=True)
            time.sleep(0.5)
            m.midiOutClose(o)

    ordner = Path(__file__).resolve().parent.parent / "privat" / "midi"
    ordner.mkdir(parents=True, exist_ok=True)
    werte, offen, gemeldet = {}, {}, time.time()
    with open(ordner / time.strftime("%Y%m%d-%H%M%S.csv"), "w") as f:
        try:
            while True:
                try:
                    t, art, a = post.get(timeout=0.5)
                    if art == 0x3C3:
                        s, d1, d2 = a & 255, a >> 8 & 255, a >> 16 & 255
                        f.write(f"{t:.3f};{s:02X};{d1};{d2}\n")
                        k = (s, d1)
                        v = werte.setdefault(k, [0, 127, 0, set()])
                        v[0] += 1
                        v[1], v[2] = min(v[1], d2), max(v[2], d2)
                        v[3].add(d2)
                        z = offen.setdefault(k, [t, []])
                        z[1].append(d2)
                    elif art == 0x3C4:
                        n = kopf.used
                        print("SysEx:", puffer.raw[:n].hex(" "), flush=True)
                        m.midiInAddBuffer(h, ctypes.byref(kopf), ctypes.sizeof(Hdr))
                except queue.Empty:
                    pass
                if offen and time.time() - gemeldet > 3:        # alle 3 s eine Zeile je bewegtem Element
                    for (s, d1), (t, l) in sorted(offen.items(), key=lambda x: x[1][0]):
                        kurz = ",".join(map(str, l[:4])) + ("" if len(l) < 5 else f" .. {l[-1]} ({len(l)}x, {min(l)}-{max(l)})")
                        print(f"{time.strftime('%H:%M:%S', time.localtime(t))} {s:02X} {d1:3d}  {ART.get(s >> 4, '?')} Kanal {(s & 15) + 1}: {kurz}", flush=True)
                    f.flush()
                    offen.clear()
                    gemeldet = time.time()
        except KeyboardInterrupt:
            pass
    m.midiInStop(h)
    m.midiInReset(h)
    m.midiInClose(h)
    print(f"\n{len(werte)} verschiedene Signale")
    for (s, d1), v in sorted(werte.items()):
        print(f"{s:02X} {d1:3d}  {v[0]:6d}x  Werte {v[1]}-{v[2]} ({len(v[3])} verschiedene)")


if __name__ == "__main__":
    main()
