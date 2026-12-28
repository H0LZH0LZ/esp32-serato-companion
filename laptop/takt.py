"""Sagt der Taskleiste, ob das Lebenszeichen C.F. REV gerade leuchtet, damit das Symbol im selben Moment pulsiert.

Ein kleines Stueck gemeinsamer Speicher zweier Prozesse: Zeit der letzten Meldung und an/aus. time.monotonic() ist
unter Windows die Laufzeit des Rechners, also in beiden Prozessen dieselbe Uhr."""
import mmap
import struct
import time

FORM = "<d?"


class Takt:
    def __init__(self, name="serato-companion-takt"):
        groesse = struct.calcsize(FORM)
        try:
            self.m = mmap.mmap(-1, groesse, tagname="Local\\" + name)
        except TypeError:                       # nicht Windows: nur innerhalb dieses Prozesses, fuer Tests
            self.m = mmap.mmap(-1, groesse)

    def melde(self, an, t=None):
        self.m[:] = struct.pack(FORM, time.monotonic() if t is None else t, bool(an))

    def lies(self, t):
        """True/False, oder None ohne frische Meldung."""
        wann, an = struct.unpack(FORM, self.m[:])
        return an if 0 <= t - wann < 1 else None
