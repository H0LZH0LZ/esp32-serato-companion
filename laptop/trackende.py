"""Warnung am Trackende: Der Streifen der Nadelsuche am Pioneer DDJ-S1 blinkt in den letzten Sekunden.

Serato warnt selbst: Ab 20 s vor dem Ende blitzt der Rahmen des Jogwheels auf dem Bildschirm weiss
auf, zum Schluss immer schneller. Dieser Rahmen wird abgelesen und der Streifen folgt ihm im Takt.
Damit nicht staendig gelesen werden muss, sagt die Positionsmarke (weisses Dreieck auf der kleinen
Wellenform) mal Songlaenge aus dem Verlauf, wann es so weit ist. Laesst sich der Rahmen nicht lesen
oder ist die Warnung in Serato aus, blinkt der Streifen nach der Positionsmarke in eigenem Takt.

Gespeichert wird nichts. Voraussetzung: Serato ist sichtbar, zwei Decks in der Ansicht
"Horizontal". Sonst gibt es keine Warnung, Serato selbst laeuft davon unberuehrt weiter.
"""
import math
import os
import re
import threading
import time
from dataclasses import dataclass

HELL = rb"[\xd2-\xff]{3}."                      # ein (fast) weisser Bildpunkt, BGRX
LAUF = re.compile(rb"(?:" + HELL + rb"){5,30}", re.S)
RAND = 0.93                                     # Mitte des Rahmens, 1 = Kante des Ausschnitts
PAUSE = 1.25                                    # laengste gemessene Pause zwischen zwei Blitzen: 1,05 s
STUFEN = 10                                     # Streifen am DDJ-S1


@dataclass(frozen=True)
class Leiste:
    y: int          # Bildzeile durch den oberen Teil des Dreiecks
    x0: int         # linkes und rechtes Ende der Wellenform
    x1: int


def _laeufe(zeile):
    """(Anfang, Ende) heller Strecken in Bildpunkten. Nur Treffer auf Punktgrenzen."""
    pos = 0
    while True:
        t = LAUF.search(zeile, pos)
        if not t:
            return
        a = t.start()
        if a % 4:
            pos = a + 1
            continue
        yield a // 4, t.end() // 4
        pos = t.end()


def _dunkel(zeile, x):
    b = zeile[x * 4:x * 4 + 3]
    return len(b) == 3 and max(b) < 0x18


def suche_leisten(zeilen):
    """Findet die Positionsdreiecke in einem Bild (Liste von BGRX-Zeilen): [(Mitte, Leiste)] von oben nach unten.

    Ein Dreieck beginnt breit, wird nach unten gleichmaessig schmaler und steht in einem schwarzen Feld.
    """
    gefunden = []
    weite = len(zeilen[0]) // 4 if zeilen else 0
    for y in range(len(zeilen) - 6):
        for a, b in _laeufe(zeilen[y]):
            mitte, breite = (a + b) / 2, b - a
            if not weite * 0.25 < mitte < weite * 0.75:
                continue                        # die Wellenformen stehen in der Mitte des Fensters
            if any(abs(l.y - y) < 14 and abs(m - mitte) < 6 for m, l in gefunden):
                continue
            if y and any(p < b and q > a for p, q in _laeufe(zeilen[y - 1])):
                continue                        # nicht die oberste Zeile
            letzte, zeile = breite, y
            while zeile + 1 < len(zeilen):
                n = [(p, q) for p, q in _alle_hellen(zeilen[zeile + 1], a - 1, b + 1)]
                if len(n) != 1 or n[0][1] - n[0][0] > letzte + 1 or abs((n[0][0] + n[0][1]) / 2 - mitte) > 1.6:
                    break
                letzte, zeile = n[0][1] - n[0][0], zeile + 1
            hoehe = zeile - y + 1
            if letzte > breite / 2 or not breite * 0.3 <= hoehe <= breite * 1.6:
                continue
            leiste = _enden(zeilen[y], a, b, y)
            if leiste:
                gefunden.append((mitte, leiste))
    return gefunden


def _alle_hellen(zeile, von, bis):
    a = None
    for x in range(max(von, 0), min(bis, len(zeile) // 4)):
        hell = min(zeile[x * 4:x * 4 + 3]) >= 0xD2
        if hell and a is None:
            a = x
        elif not hell and a is not None:
            yield a, x
            a = None
    if a is not None:
        yield a, bis


def _enden(zeile, a, b, y):
    """Das schwarze Feld links und rechts der Marke; dahinter kommt das Grau der Bedienflaeche."""
    n = len(zeile) // 4
    grau = lambda x: 0x1C <= min(zeile[x * 4:x * 4 + 3]) and max(zeile[x * 4:x * 4 + 3]) <= 0x34
    x0 = a
    while x0 > 3 and not all(grau(x0 - k) for k in (1, 2, 3)):
        x0 -= 1
    x1 = b
    while x1 < n - 4 and not all(grau(x1 + k) for k in (0, 1, 2)):
        x1 += 1
    if x0 <= 3 or x1 >= n - 4 or x1 - x0 < 150:
        return None
    # Am Anfang und Ende ragt die Marke ueber das Feld hinaus. Es sitzt genau mittig, also zaehlt die kuerzere Seite.
    halb = min((n - 1) / 2 - x0, x1 - (n - 1) / 2)
    x0, x1 = round((n - 1) / 2 - halb), round((n - 1) / 2 + halb)
    dunkel = sum(_dunkel(zeile, x) for x in range(x0, x1, 5)) / ((x1 - x0) / 5)
    return Leiste(y, x0, x1) if dunkel > 0.4 else None


def anteil(zeile, leiste):
    """Position 0..1 aus einer Bildzeile, oder None ohne (eindeutiges) Dreieck."""
    laeufe = [(a, b) for a, b in _laeufe(zeile) if leiste.x0 - 8 <= (a + b) / 2 <= leiste.x1 + 8]
    if len(laeufe) != 1:
        return None
    a, b = laeufe[0]
    return min(1.0, max(0.0, ((a + b) / 2 - leiste.x0) / (leiste.x1 - leiste.x0)))


def rahmen(bild):
    """Rahmen des Jogwheels in einem quadratischen Ausschnitt: True = weiss, False = normal, None = nicht erkannt."""
    n = len(bild)
    if not n or len(bild[0]) != n * 4:
        return None
    m, werte = (n - 1) / 2, []
    for k in range(16):
        w = 2 * math.pi * (k + 0.5) / 16
        x, y = round(m + m * RAND * math.cos(w)), round(m + m * RAND * math.sin(w))
        b = bild[y][x * 4:x * 4 + 3]
        if max(b) - min(b) > 12:
            return None                         # bunt: dort ist kein Jogwheel
        werte.append(min(b))
    # weiss 255, grau 152, schwarz 0 (abgelaufener Teil); der Zeiger verdeckt hoechstens zwei Punkte
    if sum(v >= 235 for v in werte) >= 13:
        return True
    return False if sum(130 <= v <= 175 or v <= 25 for v in werte) >= 14 else None


class Deck:
    """Entscheidet aus Position und Songlaenge, ob gewarnt wird. Reine Logik."""

    def __init__(self, sekunden=20):
        self.sekunden, self.spur, self.rest, self.anteil = sekunden, [], None, None

    def neu(self, t, pos, laenge):
        """True = warnen. pos 0..1 oder None (nicht sichtbar oder leer), laenge in Sekunden."""
        if pos is not None or not laenge:
            self.anteil = pos                   # verdeckt: die letzte bekannte Position behalten
        if pos is None or not laenge:
            self.spur, self.rest = [], None
            return False
        self.spur = [(a, p) for a, p in self.spur if t - a <= 3] + [(t, pos)]
        self.rest = (1 - pos) * laenge
        return self.rest <= self.sekunden and self.laeuft()

    def laeuft(self):
        """Hat sich die Marke in den letzten Sekunden vorwaerts bewegt?"""
        if len(self.spur) < 2 or self.spur[-1][0] - self.spur[0][0] < 0.6:
            return False
        jung = [p for a, p in self.spur if self.spur[-1][0] - a <= 1.6]
        return jung[-1] > jung[0]

    def stufe(self):
        return 0 if self.anteil is None else min(STUFEN, int(self.anteil * STUFEN) + 1)


if os.name == "nt":
    import ctypes
    from ctypes import wintypes as w

    _u, _g, _m = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("winmm")
    _H = ctypes.c_void_p
    for _f, _r, _a in (
            (_u.GetDC, _H, [_H]), (_u.ReleaseDC, ctypes.c_int, [_H, _H]), (_u.IsIconic, w.BOOL, [_H]),
            (_u.IsWindowVisible, w.BOOL, [_H]), (_u.GetWindowTextW, ctypes.c_int, [_H, w.LPWSTR, ctypes.c_int]),
            (_u.GetWindowThreadProcessId, w.DWORD, [_H, ctypes.POINTER(w.DWORD)]), (_u.WindowFromPoint, _H, [w.POINT]),
            (_u.GetAncestor, _H, [_H, w.UINT]), (_u.GetClientRect, w.BOOL, [_H, ctypes.POINTER(w.RECT)]),
            (_u.ClientToScreen, w.BOOL, [_H, ctypes.POINTER(w.POINT)]), (_g.CreateCompatibleDC, _H, [_H]),
            (_g.CreateDIBSection, _H, [_H, _H, w.UINT, ctypes.POINTER(_H), _H, w.DWORD]), (_g.SelectObject, _H, [_H, _H]),
            (_g.DeleteObject, w.BOOL, [_H]), (_g.DeleteDC, w.BOOL, [_H]),
            (_g.BitBlt, w.BOOL, [_H] + [ctypes.c_int] * 4 + [_H, ctypes.c_int, ctypes.c_int, w.DWORD]),
            (_m.midiOutOpen, w.UINT, [ctypes.POINTER(_H), w.UINT, _H, _H, w.DWORD]), (_m.midiOutClose, w.UINT, [_H]),
            (_m.midiOutShortMsg, w.UINT, [_H, w.DWORD]), (_m.midiOutGetDevCapsW, w.UINT, [_H, _H, w.UINT])):
        _f.restype, _f.argtypes = _r, _a
    _ENUM = ctypes.WINFUNCTYPE(w.BOOL, _H, _H)
    _u.EnumWindows.argtypes = [_ENUM, _H]

    class Fenster:
        """Liest Bildzeilen aus Seratos Fenster, wie sie auf dem Bildschirm stehen."""

        def __init__(self, titel="Serato DJ Pro"):
            self.titel, self.h = titel, None
            try:                                # echte Bildpunkte, auch bei vergroesserter Anzeige
                _u.SetThreadDpiAwarenessContext.restype = _H
                _u.SetThreadDpiAwarenessContext.argtypes = [_H]
                _u.SetThreadDpiAwarenessContext(_H(-4))
            except AttributeError:
                pass

        def lage(self):
            """(x, y, Breite, Hoehe) der Innenflaeche auf dem Bildschirm, None wenn minimiert oder zu."""
            text = ctypes.create_unicode_buffer(64)
            if not self.h or not _u.GetWindowTextW(self.h, text, 64) or text.value != self.titel:
                treffer = []

                def pruefe(h, _):
                    _u.GetWindowTextW(h, text, 64)
                    if text.value == self.titel and _u.IsWindowVisible(h):
                        treffer.append(h)
                    return True
                _u.EnumWindows(_ENUM(pruefe), None)
                self.h = treffer[0] if treffer else None
            if not self.h or _u.IsIconic(self.h):
                return None
            r, p = w.RECT(), w.POINT(0, 0)
            _u.GetClientRect(self.h, ctypes.byref(r))
            _u.ClientToScreen(self.h, ctypes.byref(p))
            return (p.x, p.y, r.right, r.bottom) if r.right > 400 else None

        def frei(self, x, y):
            """Liegt an dieser Stelle Serato oben und kein anderes Fenster?"""
            h = _u.WindowFromPoint(w.POINT(x, y))
            return bool(h) and _u.GetAncestor(h, 2) == self.h

        @staticmethod
        def zeilen(x, y, breite, hoehe):
            kopf = (w.DWORD * 10)(40, breite, ctypes.c_uint32(-hoehe).value, 1 | 32 << 16)
            schirm, daten = _u.GetDC(None), _H()
            dc = _g.CreateCompatibleDC(schirm)
            bild = _g.CreateDIBSection(dc, kopf, 0, ctypes.byref(daten), None, 0)
            try:
                alt = _g.SelectObject(dc, bild)
                ok = _g.BitBlt(dc, 0, 0, breite, hoehe, schirm, x, y, 0x00CC0020)
                roh = ctypes.string_at(daten, breite * hoehe * 4) if ok else b""
                _g.SelectObject(dc, alt)
            finally:
                _g.DeleteObject(bild)
                _g.DeleteDC(dc)
                _u.ReleaseDC(None, schirm)
            return [roh[i:i + breite * 4] for i in range(0, len(roh), breite * 4)]

    class Streifen:
        """Die Anzeige der Nadelsuche: B0 0A links, B1 0A rechts, Wert 0 bis 10."""

        def __init__(self):
            self.h = None

        def setze(self, deck, stufe):
            if self.h is None and not self._oeffnen():
                return False
            if _m.midiOutShortMsg(self.h, 0xB0 | deck | 10 << 8 | stufe << 16):
                self.zu()                       # abgezogen
                return False
            return True

        def _oeffnen(self):
            for i in range(_m.midiOutGetNumDevs()):
                caps = ctypes.create_string_buffer(84)
                if not _m.midiOutGetDevCapsW(i, caps, 84) and "DDJ-S1" in caps.raw[8:72].decode("utf-16-le"):
                    h = _H()
                    if not _m.midiOutOpen(ctypes.byref(h), i, None, None, 0):
                        self.h = h
                        return True
            return False

        def zu(self):
            if self.h is not None:
                _m.midiOutClose(self.h)
                self.h = None


class Warnung:
    """laengen() liefert die Songlaengen der beiden Decks in Sekunden, 0 = leer oder unbekannt."""

    TAKT = 0.35

    def __init__(self, laengen, sekunden=20, fenster=None, streifen=None):
        self.laengen, self.fenster, self.streifen = laengen, fenster, streifen
        self.sekunden, self.decks = sekunden, [Deck(sekunden), Deck(sekunden)]
        self.leisten, self.groesse, self.suche_ab = {}, None, 0
        self.gesendet = [None, None]                    # zuletzt gesetzte Stufe, solange wir den Streifen steuern
        self.weiss_um, self.lange = [None, None], [0, 0]
        self.marke_ab = 0
        self.stand = ""

    def starten(self):
        threading.Thread(target=self._lauf, daemon=True).start()

    def _lauf(self):
        self.fenster = self.fenster or Fenster()        # die DPI-Einstellung gilt je Thread
        self.streifen = self.streifen or Streifen()
        while True:
            try:
                nah = self.schritt(time.monotonic())
            except Exception as e:                      # nie Serato oder die Playlist stoeren
                self.stand, nah = f"Trackende-Warnung: {type(e).__name__}: {e}", False
                time.sleep(5)
            time.sleep(0.06 if nah else 1)

    def schritt(self, t):
        """Einmal nachsehen. True, solange ein Song kurz vor dem Ende ist."""
        if t >= self.marke_ab:
            self.marke_ab = t + 0.12
            self.lange = self.laengen()
            orte = self._positionen(t, self.lange)
            self.eigen = [d.neu(t, o, l) for d, o, l in zip(self.decks, orte, self.lange)]
        nah = False
        for i, d in enumerate(self.decks):
            if d.rest is None or d.rest > self.sekunden + 5:
                self._loslassen(i)              # weggesprungen, leer oder verdeckt: sofort die echte Position zeigen
                continue
            nah = True
            weiss = self._rahmen(i)
            if weiss:
                self.weiss_um[i] = t
            if self.weiss_um[i] is not None and t - self.weiss_um[i] < PAUSE and weiss is not None:
                an = weiss                              # im Takt von Serato
            elif self.eigen[i] and (weiss is None or d.rest < self.sekunden - 2):
                an = int(t / self.TAKT) % 2 == 0        # eigener Takt
            else:
                self._loslassen(i)
                continue
            self._setze(i, STUFEN if an else 0)
        return nah

    def _setze(self, i, stufe):
        if self.gesendet[i] != stufe:
            self.gesendet[i] = stufe if self.streifen.setze(i, stufe) else None

    def _loslassen(self, i):
        if self.gesendet[i] is not None:
            self.streifen.setze(i, self.decks[i].stufe())       # richtige Anzeige hinterlassen
        self.gesendet[i] = self.weiss_um[i] = None

    def _rahmen(self, i):
        x, y, breite, hoehe = self.groesse
        r = round(breite * 0.0471)                      # gemessen bei 1920 x 1080 und 1456 x 819
        mx, my = round(breite * (0.2419 if i == 0 else 0.7581)), round(hoehe * 0.2449)
        if not self.fenster.frei(x + mx, y + my):
            return None
        return rahmen(self.fenster.zeilen(x + mx - r, y + my - r, 2 * r + 1, 2 * r + 1))

    def _positionen(self, t, laengen):
        lage = self.fenster.lage()
        if not lage:
            self.stand = "Trackende-Warnung wartet: Serato ist nicht sichtbar"
            return [None, None]
        x, y, breite, hoehe = lage
        if lage != self.groesse:
            self.groesse, self.leisten, self.suche_ab = lage, {}, 0
        fehlt = [i for i in (0, 1) if laengen[i] and i not in self.leisten]
        if fehlt and t >= self.suche_ab:                # selten: das ganze obere Feld absuchen
            self.suche_ab = t + 5
            for _, l in suche_leisten(self.fenster.zeilen(x, y, breite, hoehe * 2 // 5)):
                i = 0 if l.y < hoehe // 5 else 1        # Deck 1 oben, Deck 2 unten
                if i in fehlt:
                    self.leisten[i] = l
        orte = [None, None]
        for i, l in self.leisten.items():
            if laengen[i] and self.fenster.frei(x + (l.x0 + l.x1) // 2, y + l.y):
                z = self.fenster.zeilen(x, y + l.y, breite, 1)
                orte[i] = anteil(z[0], l) if z else None
        self.stand = ("Trackende-Warnung findet die Position in Serato nicht (Ansicht Horizontal?)"
                      if [i for i in (0, 1) if laengen[i] and i not in self.leisten] else "Trackende-Warnung bereit")
        return orte
