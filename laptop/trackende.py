"""Warnung am Trackende: Der Streifen der Nadelsuche am Pioneer DDJ-S1 blinkt in den letzten Sekunden.

Serato warnt selbst: Ab 20 s vor dem Ende blitzt der Rahmen des Jogwheels auf dem Bildschirm weiss
auf, zum Schluss immer schneller. Dieser Rahmen wird abgelesen und der Streifen folgt ihm im Takt.
Damit nicht staendig gelesen werden muss, sagt die Positionsmarke (weisses Dreieck auf der kleinen
Wellenform) mal Songlaenge aus dem Verlauf, wann es so weit ist. Laesst sich der Rahmen nicht lesen
oder ist die Warnung in Serato aus, blinkt der Streifen nach der Positionsmarke in eigenem Takt.

Ist Serato verdeckt, malt Windows das Fenster unsichtbar ab. Ist es minimiert, zaehlt das Programm
von der letzten Position weiter und hoert PLAY, Nadelsuche, CUE und LOAD am Controller mit. Ist die
Position unbekannt oder nach Hot Cues und Loops unsicher, wird Serato fuer einen Augenblick
aufgeblendet, aber nur, wenn gerade niemand Maus, Tastatur oder Touch benutzt. Geht das nicht, bittet
der Streifen um einen Blick: drei langsame Blinker alle 20 s, am geschaetzten Ende langsames Blinken.

Gespeichert wird nichts. Gelesen wird die Ansicht "Horizontal" mit zwei Decks.
"""
import math
import os
import queue
import re
import threading
import time
from dataclasses import dataclass

from lauflicht import RING_GANZ, Lauflicht, Pause, StandbyTastenAn

HELL = rb"[\xd2-\xff]{3}."                      # ein (fast) weisser Bildpunkt, BGRX
LAUF = re.compile(rb"(?:" + HELL + rb"){5,30}", re.S)
RAND = 0.93                                     # Mitte des Rahmens, 1 = Kante des Ausschnitts
PAUSE = 1.25                                    # laengste gemessene Pause zwischen zwei Blitzen: 1,05 s
VORSICHT = 2                                    # geschaetzt lieber etwas frueher warnen (Nadelsuche: 1/127 des Songs)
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


# Signale des DDJ-S1, siehe docs/DDJ-S1-Signale.md (Status ohne Kanal, Nummer)
PLAY, CUE, NADEL = (0x90, 0x0B), (0x90, 0x0C), (0xB0, 0x03)
SPRUNG = {(0x90, n) for n in (0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x10, 0x11, 0x12, 0x14, 0x38, 0x40, 0x47, 0x4C)} | {(0xB0, 0x13)}
WICHTIG = {PLAY, CUE, NADEL} | SPRUNG
CF_REV, CF_SCHALTER = (0x94, 0x66), (0xB4, 0x65)        # Licht und Schalter, fuer beide Decks gemeinsam
KOPFHOERER = StandbyTastenAn.SCHNELL                    # CUE fuer den Kopfhoerer, links und rechts


def ringwert(ort):
    """Normale Anzeige am Jogwheel: 1 bis 48, die Luecke wandert mit 33 1/3 Umdrehungen je Minute. ort in Sekunden."""
    return 1 + int(ort / 1.8 % 1 * 48) % 48


def lebenszeichen(t, gearbeitet, cf_rev, ab=0.0):
    """Licht von C.F. REV: an und aus, solange das Programm arbeitet. gearbeitet = letzter gelungener Durchgang.
    Alle 2,8 Sekunden; im Standby schaltet _pausenlicht es zusammen mit CUE fuer den Kopfhoerer. ab = Beginn des letzten Standby-Lichts, danach ist es erst dunkel."""
    if cf_rev:
        return True                             # Crossfader ist umgedreht: durchgehend an, wie von Serato
    return t - gearbeitet < 6 and 3.425 <= (t - ab) / 2.8 * 18 % 18 < 6.575


class Schaetzer:
    """Wo ist der Song, wenn man Serato nicht sieht? Reine Logik, Zeiten in Sekunden."""

    def __init__(self):
        self.lied, self.laenge, self.ort, self.um, self.tempo = None, 0, None, 0.0, 1.0
        self.laeuft, self.sicher, self.anker, self.play_um = False, True, None, -9.0
        self.bild_um = -99.0                    # zuletzt vom Bild abgelesen

    def song(self, t, lied, laenge, gespielt):
        """Neuer Song auf dem Deck: Anfang, steht."""
        if lied != self.lied:
            neu = self.lied is not None or not gespielt
            self.__init__()
            self.lied, self.laenge, self.um = lied, laenge, t
            self.ort = 0.0 if lied is not None and neu else None    # beim Programmstart mitten im Song: unbekannt
            self.laeuft = lied is not None and not neu
            self.gespielt = gespielt

    def markiert(self, t, gespielt):
        """Serato hat den Song als gespielt markiert. Nach den Tasten aufrufen: PLAY kam dann schon an."""
        if gespielt and not self.gespielt and not self.laeuft and self.ort == 0.0:
            self._stelle(t)
            self.laeuft = True                  # mit Maus oder Tastatur gestartet
        self.gespielt = gespielt

    def position(self, t):
        if self.ort is None:
            return None
        return min(self.laenge, self.ort + (t - self.um) * self.tempo if self.laeuft else self.ort)

    def _stelle(self, t, ort=None):
        self.ort, self.um = self.position(t) if ort is None else ort, t

    def gemessen(self, t, ort, bewegt):
        """Vom Bildschirm abgelesen: Position in Sekunden und ob sich die Marke bewegt."""
        soll = self.position(t)
        if t - self.play_um > 2:                # direkt nach PLAY weiss die Taste es besser als das Bild
            if self.laeuft != bewegt:
                self.anker = None
            self.laeuft = bewegt
        if soll is None or abs(ort - soll) > 1.2 or not self.laeuft:
            self._stelle(t, ort)
            self.anker = (t, ort) if self.laeuft else None
        else:
            self._stelle(t, soll + (ort - soll) * 0.1)      # die Marke springt punktweise, darum glaetten
            self.anker = self.anker or (t, ort)
            if t - self.anker[0] > 15:
                self.tempo = min(1.6, max(0.5, (ort - self.anker[1]) / (t - self.anker[0])))
        self.sicher, self.bild_um = True, t

    def taste(self, t, signal, wert):
        """Ein Signal vom Controller."""
        if signal == PLAY and wert:
            self._stelle(t)
            self.laeuft, self.play_um, self.anker = not self.laeuft, t, None
        elif signal == CUE and wert and self.laeuft:
            self._stelle(t)                     # springt zum Cue-Punkt und haelt dort
            self.laeuft, self.sicher, self.anker = False, False, None
        elif signal == NADEL and self.laenge:
            self._stelle(t, wert / 127 * self.laenge)
            self.sicher, self.anker = True, None
        elif signal in SPRUNG and wert:
            self.sicher = False

    gespielt = False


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
            (_m.midiOutShortMsg, w.UINT, [_H, w.DWORD]), (_m.midiOutGetDevCapsW, w.UINT, [_H, _H, w.UINT]),
            (_u.ShowWindow, w.BOOL, [_H, ctypes.c_int]), (_u.GetForegroundWindow, _H, []),
            (_u.SetForegroundWindow, w.BOOL, [_H]), (_u.PrintWindow, w.BOOL, [_H, _H, w.UINT]),
            (_u.GetLastInputInfo, w.BOOL, [_H]),
            (_m.midiInGetDevCapsW, w.UINT, [_H, _H, w.UINT]), (_m.midiInStart, w.UINT, [_H]),
            (_m.midiInOpen, w.UINT, [ctypes.POINTER(_H), w.UINT, _H, _H, w.DWORD])):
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

        def minimiert(self):
            return bool(self.h) and bool(_u.IsIconic(self.h))

        def abmalen(self, breite, hoehe):
            """Oberer Teil des Fensters, auch wenn es hinter anderen liegt. Auf dem Bildschirm aendert sich nichts."""
            return self.zeilen(0, 0, breite, hoehe * 2 // 5, self.h, hoehe)

        def ungestoert(self, sekunden=3):
            """Seit einigen Sekunden keine Maus, Tastatur oder Touch, dazu kein Spiel, Vortrag oder Sperrbildschirm."""
            letzte, art = (w.DWORD * 2)(8, 0), ctypes.c_int(5)
            _u.GetLastInputInfo(letzte)
            ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(art))
            ruhe = (ctypes.windll.kernel32.GetTickCount() - letzte[1]) & 0xFFFFFFFF
            return ruhe >= sekunden * 1000 and art.value not in (1, 3, 4)

        def blick(self, lesen):
            """Minimiertes Serato aufblenden, bis lesen() etwas liefert (hoechstens 0,9 s), und wieder minimieren."""
            vorher, ergebnis = _u.GetForegroundWindow(), None
            _u.ShowWindow(self.h, 9)
            try:
                ende = time.monotonic() + 0.9
                while ergebnis is None and time.monotonic() < ende:
                    time.sleep(0.03)
                    ergebnis = lesen()
            finally:
                _u.ShowWindow(self.h, 6)
                if vorher and vorher != self.h:
                    time.sleep(0.05)
                    if _u.GetForegroundWindow() != vorher:
                        _u.SetForegroundWindow(vorher)
            return ergebnis

        @staticmethod
        def zeilen(x, y, breite, hoehe, fenster=None, ganz=0):
            """Bildpunkte vom Bildschirm, oder von einem Fenster der Hoehe ganz (dann nur der obere Teil)."""
            zeigen, hoehe = hoehe, ganz or hoehe
            kopf = (w.DWORD * 10)(40, breite, ctypes.c_uint32(-hoehe).value, 1 | 32 << 16)
            schirm, daten = _u.GetDC(None), _H()
            dc = _g.CreateCompatibleDC(schirm)
            bild = _g.CreateDIBSection(dc, kopf, 0, ctypes.byref(daten), None, 0)
            try:
                alt = _g.SelectObject(dc, bild)
                ok = (_u.PrintWindow(fenster, dc, 3) if fenster        # nur Innenflaeche, vollstaendig
                      else _g.BitBlt(dc, 0, 0, breite, hoehe, schirm, x, y, 0x00CC0020))
                roh = ctypes.string_at(daten, breite * zeigen * 4) if ok else b""
                _g.SelectObject(dc, alt)
            finally:
                _g.DeleteObject(bild)
                _g.DeleteDC(dc)
                _u.ReleaseDC(None, schirm)
            return [roh[i:i + breite * 4] for i in range(0, len(roh), breite * 4)]

    class Streifen:
        """Die Anzeige der Nadelsuche: B0 0A links, B1 0A rechts, Wert 0 bis 10."""

        def __init__(self):
            self.h, self.schloss = None, threading.Lock()       # auch das Lebenszeichen sendet hierueber

        def setze(self, deck, stufe):
            return self.sende(0xB0 | deck, 0x0A, stufe)

        def sende(self, status, nummer, wert):
            with self.schloss:
                if self.h is None and not self._oeffnen():
                    return False
                if _m.midiOutShortMsg(self.h, status | nummer << 8 | wert << 16):
                    self.zu()                   # abgezogen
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


if os.name == "nt":
    class Controller:
        """Hoert die wenigen wichtigen Signale mit. Sendet nichts, Serato bekommt alles wie immer."""

        def __init__(self):
            self.post, self.offen, self.versuch, self.beruehrt = queue.SimpleQueue(), False, 0.0, 0.0
            self.da_um, self.cf_rev = 0.0, False
            self.weckte = None                  # (Status, Nummer) der letzten Beruehrung
            self.wach = threading.Event()       # weckt _wecken
            self.rand, self.grob = [[], []], [0, 0]
            self.fader = {}                     # Kanalfader 08 links, 09 rechts, Crossfader 0A; unbekannt bis zur ersten Bewegung
            self.cues = [[], []]                # je Deck (Hot Cue 1 bis 5, True gesetzt oder False geloescht) seit dem Laden
            self.rueckruf = ctypes.WINFUNCTYPE(None, _H, w.UINT, _H, _H, _H)(self._empfang)

        def _empfang(self, h, art, nutzer, a, b):       # laeuft in einem Thread von Windows: nur vormerken
            if art == 0x3C3 and a:
                s, n = a & 0xFF, a >> 8 & 0x7F
                if s < 0xF0:
                    self._geweckt(time.monotonic(), s, n, a >> 16 & 0x7F)
                if s in (0x90, 0x91) and a >> 16 & 0x7F:
                    for ab, an in ((0x2A, True), (0x66, False)):        # mit SHIFT: Nummer + 3C, loescht
                        if ab <= n < ab + 5:
                            self.cues[s & 1].append((n - ab + 1, an))
                if s == 0xB4 and n in (0x08, 0x09, 0x0A):
                    self.fader[n] = a >> 16 & 0x7F
                if (s, n) == CF_SCHALTER:
                    self.cf_rev = bool(a >> 16 & 0x7F)
                if s & 0x0F < 2 and (s & 0xF0, n) in WICHTIG:
                    self.post.put((s & 0x0F, (s & 0xF0, n), a >> 16 & 0x7F, time.monotonic()))
            elif art == 0x3C2:
                self.offen = False                      # abgezogen

        def offen_fuer(self, deck):
            """Kommt das Deck durch den Mixer? Unbekannte Fader gelten als offen."""
            kreuz = self.fader.get(0x0A, 64)
            if deck ^ self.cf_rev:
                kreuz = 127 - kreuz
            return self.fader.get(0x08 + deck, 127) > 1 and kreuz < 126

        def _geweckt(self, t, s, n, wert):
            """Jede Taste, jeder Regler und der Druck auf den Teller zaehlen sofort. Der Rand des Jogwheels zittert
            schon beim Vorbeigehen um einen Schritt hin oder her: erst ab zwei Schritten Weg in eine Richtung."""
            if s in (0xB0, 0xB1) and n == 0x01:         # oberer Teil der 14 Bit, der untere folgt gleich
                self.grob[s & 1] = wert
                return
            if s in (0xB0, 0xB1) and n == 0x21:
                schritte = self.grob[s & 1] << 7 | wert
                schritte -= 16384 * (schritte > 8191)
                self.rand[s & 1] = [x for x in self.rand[s & 1] if t - x[0] < 3] + [(t, schritte)]
                if abs(sum(x[1] for x in self.rand[s & 1])) < 2:
                    return
                self.rand[s & 1] = []
            self.weckte, self.beruehrt = (s, n), t
            self.wach.set()

        def signale(self, t):
            if self.offen and t >= self.da_um:          # abgezogen? Dann spaeter neu oeffnen
                self.da_um = t + 2
                self.offen = _m.midiInGetNumDevs() > 0
            if not self.offen and t >= self.versuch:
                self.versuch = t + 3
                for i in range(_m.midiInGetNumDevs()):
                    caps = ctypes.create_string_buffer(76)
                    if not _m.midiInGetDevCapsW(i, caps, 76) and "DDJ-S1" in caps.raw[8:72].decode("utf-16-le"):
                        h = _H()
                        if not _m.midiInOpen(ctypes.byref(h), i, ctypes.cast(self.rueckruf, _H), None, 0x30000):
                            _m.midiInStart(h)
                            self.offen = True
            while True:
                try:
                    yield self.post.get_nowait()
                except queue.Empty:
                    return


class Warnung:
    """songs() liefert je Deck (Kennung, Laenge in Sekunden, gespielt) oder None fuer ein leeres Deck."""

    TAKT = 0.35

    def __init__(self, songs, sekunden=20, fenster=None, streifen=None, controller=None, pause=0, ring=True, original=False, zeichen=True, ausloeser=None, cues=None, hoeren=None, takt=None):
        self.art = Lauflicht if original else StandbyTastenAn
        self.ring, self.ring_an = ring, [False, False]
        self.pause, self.licht, self.licht_ab = Pause(pause), None, 0
        self.songs, self.fenster, self.streifen, self.controller = songs, fenster, streifen, controller
        self.schaetzer, self.eigen = [Schaetzer(), Schaetzer()], [False, False]
        self.sekunden, self.decks = sekunden, [Deck(sekunden), Deck(sekunden)]
        self.leisten, self.groesse, self.suche_ab, self.suche_alle, self.lieder = {}, None, 0, 2, None
        self.gesendet = [None, None]                    # zuletzt gesetzte Stufe, solange wir den Streifen steuern
        self.zuletzt = None                             # Ergebnis des letzten Aufblendens, fuer die Fehlersuche
        self.hinweis_ab, self.teller = [None, None], [None, None]
        self.weiss_um, self.lange = [None, None], [0, 0]
        self.nachziehen = [0, 0]                        # bis wann der Streifen nach dem Standby-Licht nachgefuehrt wird
        self.sichtbar_ab = 0
        self.marke_ab = self.blick_ab = self.malen_ab = 0
        self.stand = ""
        self.faeden, self.schluss, self.ring_fremd, self.jetzt = [], False, [False, False], 0.0
        self.hoeren = hoeren                            # bekommt je Deck (Song, laeuft, Fader offen, Stelle in s)
        self.cues = cues                                # Deck -> Nummern der Hot Cues im geladenen Song
        self.ausloeser = ausloeser                      # liefert True, wenn jemand das Standby-Licht von Hand startet
        self.zeichen, self.gearbeitet = zeichen, float("-inf")
        self.takt = takt or (lambda an: None)           # erfaehrt, ob C.F. REV gerade leuchtet (Symbol in der Taskleiste)
        self.sperre = threading.RLock()                 # wer im Standby Lichter schaltet: _lauf oder _wecken
        self.vorrat = [None, None]                      # je Deck (Song, Hot Cues), zu Beginn des Standby gelesen

    def starten(self):
        self.streifen = self.streifen or Streifen()
        self.controller = self.controller or Controller()
        self.faeden = [threading.Thread(target=f, daemon=True) for f in (self._lauf, self._wecken, self._zeigen)[:2 + bool(self.zeichen)]]
        for f in self.faeden:
            f.start()

    def _wecken(self):
        """Beruehrung im Standby: sofort freigeben, auch wenn _lauf gerade das Bild von Serato liest."""
        while not self.schluss:
            if self.controller.wach.wait(0.5):
                self.controller.wach.clear()
                self._freigeben()

    def _freigeben(self, t=None):
        with self.sperre:
            if self.licht and self._geweckt():
                self._standby_aus(time.monotonic() if t is None else t)

    def _zeigen(self):
        alt, wieder = None, 0
        while not self.schluss:
            jetzt = time.monotonic()
            if self.licht and jetzt - self.gearbeitet < 6:          # Standby: _pausenlicht schaltet es im selben Moment wie CUE
                alt = None
                time.sleep(0.015)
                continue
            an = lebenszeichen(jetzt, self.gearbeitet, self.controller.cf_rev, self.licht_ab)
            self.takt(an)
            if an != alt and jetzt >= wieder:
                alt = an if self.streifen.sende(*CF_REV, 127 * an) else None
                wieder = jetzt if alt is not None else jetzt + 1        # nicht verbunden: gemaechlich weiterversuchen
            time.sleep(0.015 if alt is not None else 0.05)

    def _lauf(self):
        self.fenster = self.fenster or Fenster()        # die DPI-Einstellung gilt je Thread
        while not self.schluss:
            try:
                nah = self.schritt(time.monotonic())
                self.gearbeitet = time.monotonic()
            except Exception as e:                      # nie Serato oder die Playlist stoeren
                self.stand, nah = f"Trackende-Warnung: {type(e).__name__}: {e}", False
                time.sleep(5)
            with self.sperre:
                licht = self.licht
                if licht:
                    licht.halten(self.streifen.sende, geweckt=self._geweckt)
            if licht:
                continue
            time.sleep(0.015 if any(self.ring_an) else 0.06 if nah else 1)

    def schritt(self, t):
        """Einmal nachsehen. True, solange ein Song kurz vor dem Ende ist."""
        self.jetzt = t
        self._freigeben(t)                              # vor allem anderen: Serato schaltet seine Lichter gleich selbst
        messen = t >= self.marke_ab
        if messen:
            self.marke_ab = t + 0.12
            songs = self.songs()
            self.lange = [x[1] if x else 0 for x in songs]
            if songs != self.lieder:
                self.lieder, self.suche_ab, self.suche_alle = songs, 0, 2       # neuer Song: gleich wieder suchen
            for i, (z, x) in enumerate(zip(self.schaetzer, songs)):
                if (x[0] if x else None) != z.lied:
                    self.controller.cues[i].clear()
                z.song(t, *(x or (None, 0, False)))
        for i, signal, wert, wann in self.controller.signale(t):
            self.schaetzer[i].taste(min(wann, t), signal, wert)     # Zeit des Tastendrucks, nicht der Abfrage
        if messen:
            for z, x in zip(self.schaetzer, songs):
                z.markiert(t, bool(x and x[2]))
            self._aufblenden(t)
            for i, ort in enumerate(self._positionen(t, self.lange)):
                self._bewerte(t, i, ort)
                d = self.decks[i]
                if t < self.nachziehen[i] and d.rest is not None and d.rest > self.sekunden + 5 and not self.licht:
                    self.streifen.setze(i, d.stufe())   # Serato schickt erst beim naechsten Zehntel wieder etwas
            if self.hoeren:
                self.hoeren([(z.lied, z.laeuft and (z.position(t) is None or z.position(t) < l), self.controller.offen_fuer(i), z.position(t))
                             for i, (z, l) in enumerate(zip(self.schaetzer, self.lange))])
        nah = False
        for i, d in enumerate(self.decks):
            z = self.schaetzer[i]
            if self.licht:                      # das Standby-Licht gehoert allen Lichtern, bis ein Song laeuft
                continue
            if d.rest is None and self.lange[i] and z.position(t) is None and z.laeuft:
                nah = self._hinweis(t, i) or nah
                continue
            self.hinweis_ab[i] = None
            if not self.sekunden or d.rest is None or d.rest > self.sekunden + 5:
                self._loslassen(i)              # weggesprungen oder leer: sofort die echte Position zeigen
                continue
            nah = True
            weiss = self._rahmen(i)
            if weiss:
                self.weiss_um[i] = t
            if self.weiss_um[i] is not None and t - self.weiss_um[i] < PAUSE and weiss is not None:
                an = weiss                              # im Takt von Serato
            elif self.eigen[i] and (weiss is None or d.rest < self.sekunden - 2):
                takt = self.TAKT if self.schaetzer[i].sicher else self.TAKT * 2.5
                an = int(t / takt) % 2 == 0             # eigener Takt, langsam = unsicher
            else:
                self._loslassen(i)
                continue
            self._setze(i, STUFEN if an else 0)
            self._ring(i, an)
        with self.sperre:
            self._pausenlicht(t)
        return nah

    def _hinweis(self, t, i):
        """Position unbekannt: drei langsame Blinker alle 20 s. True, solange geblinkt wird."""
        if self.hinweis_ab[i] is None:
            self.hinweis_ab[i] = t + 6                  # erst abwarten, ob Serato gleich zu sehen ist
        self.stand = "Trackende-Warnung: Bitte Serato einmal kurz öffnen, die Position ist noch unbekannt"
        k = int((t - self.hinweis_ab[i]) % 20 / (self.TAKT * 2.5)) if t >= self.hinweis_ab[i] else 9
        if k < 6:                                       # dunkel, hell, dunkel, hell, dunkel, hell
            self._setze(i, STUFEN * (k % 2))
            return True
        self.gesendet[i] = None                         # den Rest macht Serato bei der naechsten Stufe
        return False

    def _bewerte(self, t, i, ort):
        d, z, laenge = self.decks[i], self.schaetzer[i], self.lange[i]
        if ort is not None and laenge:
            self.eigen[i] = d.neu(t, ort, laenge)
            z.gemessen(t, ort * laenge, d.laeuft())
            return
        stelle = z.position(t) if laenge else None
        d.neu(t, None, laenge)
        self.eigen[i] = False
        if stelle is not None:                          # nicht zu sehen: weiterzaehlen
            d.anteil = stelle / laenge
            d.rest = (laenge - stelle) / z.tempo
            vorlauf = 0 if t - z.bild_um < 4 else VORSICHT      # gerade erst abgelesen: genau
            self.eigen[i] = z.laeuft and 0 < d.rest <= self.sekunden + vorlauf

    def _geweckt(self):
        return self.controller.beruehrt > self.licht_ab

    def _pausenlicht(self, t):
        if self.ausloeser and self.ausloeser():
            self.pause.sofort = t
        # Nur laufende Songs zaehlen: Ein durchgelaufener oder kurz vor dem Ende angehaltener Song liegt oft noch auf dem Deck
        spielt = any(l and z.laeuft and (z.position(t) is None or z.position(t) < l)
                     for l, z in zip(self.lange, self.schaetzer))
        if self.pause.zeigen(t, spielt, self.controller.beruehrt):
            if not self.licht:
                self.licht, self.licht_ab = self.art(), t
                threading.Thread(target=self._vorlesen, daemon=True).start()
            for s, n, w in self.licht.aenderungen(t - self.licht_ab):
                self.streifen.sende(s, n, w)
            if self.zeichen:
                an = self.licht.jetzt.get(KOPFHOERER[0], 0)
                self.streifen.sende(*CF_REV, 127 if self.controller.cf_rev else an)     # der Schalter hat Vorrang
                self.takt(self.controller.cf_rev or an)
        elif self.licht:
            self._standby_aus(t)

    def _vorlesen(self):
        """Hot Cues schon jetzt aus den Musikdateien holen: Beim Aufwecken kostete das bis zu einer halben Sekunde."""
        for i, z in enumerate(self.schaetzer):
            lied = z.lied
            if lied is not None and self.cues:
                self.vorrat[i] = lied, self.cues(i)

    def _standby_aus(self, t):
        for i, d in enumerate(self.decks):              # zuerst, was am meisten auffaellt
            self.streifen.sende(0xB0 | i, 0x0A, d.stufe())
            self._ring_zurueck(i)
        selbst = self.controller.weckte if self._geweckt() else None
        for (s, n), w in self.licht.jetzt.items():
            if s >> 4 == 0xB or (s, n) == selbst and selbst in KOPFHOERER:
                continue                                # schon gestellt, oder gerade gedrueckt: Serato schickt den Zustand
            if w:
                self.streifen.sende(s, n, 0)
        self.licht.loslassen(self.streifen.sende, [bool(l) for l in self.lange])
        if self.zeichen and not self.controller.cf_rev:
            self.streifen.sende(*CF_REV, 0)             # ab jetzt wieder das ruhige Lebenszeichen aus _zeigen
        for i in (0, 1):
            self._cues_zurueck(i)
        self.nachziehen = [t + 60, t + 60]
        self.licht = None

    def beenden(self):
        """Geordnet aufhoeren: kein eigenes Licht bleibt stehen."""
        self.schluss = True
        if not self.streifen:                           # nie gestartet
            return
        for f in self.faeden:
            f.join(3)
        if self.licht:
            self._standby_aus(time.monotonic())
        for i in (0, 1):
            self._loslassen(i)
        if self.zeichen and not self.controller.cf_rev:
            self.streifen.sende(*CF_REV, 0)

    def _cues_zurueck(self, i):
        """Hot Cues wie vorher: laut Musikdatei, dazu die Tastendruecke seit dem Laden (setzen, mit SHIFT loeschen)."""
        if self.vorrat[i] and self.vorrat[i][0] == self.schaetzer[i].lied:
            cues = set(self.lange[i] and self.vorrat[i][1] or ())
        else:
            cues = set((self.cues and self.lange[i] and self.cues(i)) or ())
        for n, an in list(self.controller.cues[i]) if self.lange[i] else ():
            (cues.add if an else cues.discard)(n)
        for n in cues & {1, 2, 3, 4, 5}:
            self.streifen.sende(0x90 | i, 0x29 + n, 127)

    def _setze(self, i, stufe):
        if self.gesendet[i] != stufe:
            self.gesendet[i] = stufe if self.streifen.setze(i, stufe) else None

    def _ring(self, i, an):
        """Ring am Jogwheel mitblitzen lassen. Serato dreht darin staendig weiter, darum jedes Mal neu senden."""
        if self.ring and (an or self.ring_an[i]):
            self.streifen.sende(0xB0 | i, 0x39, RING_GANZ if an else 0)
        self.ring_an[i] = self.ring and an
        self.ring_fremd[i] = self.ring_fremd[i] or self.ring_an[i]

    def _ring_zurueck(self, i):
        """Bei stehendem Song schickt Serato nichts Neues: die normale Anzeige selbst wieder herstellen."""
        ort = self.schaetzer[i].position(self.jetzt) if self.lange[i] else None
        self.streifen.sende(0xB0 | i, 0x39, ringwert(ort or 0) if self.lange[i] else 0)
        self.ring_an[i] = self.ring_fremd[i] = False

    def _loslassen(self, i):
        if self.ring_fremd[i]:
            self._ring_zurueck(i)
        if self.gesendet[i] is not None:
            self.streifen.setze(i, self.decks[i].stufe())       # richtige Anzeige hinterlassen
        self.gesendet[i] = self.weiss_um[i] = None

    def _rahmen(self, i):
        lage = self.fenster.lage()
        if not lage:
            return None
        x, y, breite, hoehe = lage
        r = round(breite * 0.0471)                      # gemessen bei 1920 x 1080 und 1456 x 819
        mx, my = round(breite * (0.2419 if i == 0 else 0.7581)), round(hoehe * 0.2449)
        if not self.fenster.frei(x + mx, y + my):
            return None
        return rahmen(self.fenster.zeilen(x + mx - r, y + my - r, 2 * r + 1, 2 * r + 1))

    def _suche(self, t, breite, hoehe, bild):
        """Noch unbekannte Wellenformen suchen. Kostet rund 0,1 s Rechenzeit, darum selten und immer seltener."""
        if (breite, hoehe) != self.groesse:
            self.groesse, self.leisten, self.suche_ab, self.suche_alle = (breite, hoehe), {}, 0, 2
        fehlt = [i for i in (0, 1) if self.lange[i] and i not in self.leisten]
        if not fehlt or t < self.suche_ab:
            return
        self.suche_ab, self.suche_alle = t + self.suche_alle, min(60, self.suche_alle * 2)
        for _, l in suche_leisten(bild()):
            i = 0 if l.y < hoehe // 5 else 1            # Deck 1 oben, Deck 2 unten
            if i in fehlt:
                self.leisten[i] = l

    def _alles(self, t, zeilen, breite, hoehe):
        """Aus dem oberen Teil des Fensters: {Deck: Position} und die Bilder beider Jogwheels."""
        if len(zeilen) < hoehe * 2 // 5:
            return {}, []
        self._suche(t, breite, hoehe, lambda: zeilen)
        orte = {i: anteil(zeilen[l.y], l) for i, l in self.leisten.items()}
        r, my = round(breite * 0.0471), round(hoehe * 0.2449)
        teller = [[z[(mx - r) * 4:(mx + r + 1) * 4] for z in zeilen[my - r:my + r + 1]]
                  for mx in (round(breite * 0.2419), round(breite * 0.7581))]
        return orte, teller

    def _aufblenden(self, t):
        """Position unbekannt oder unsicher und Serato minimiert: kurz nachsehen, wenn es niemanden stoert."""
        offen = [i for i, z in enumerate(self.schaetzer)
                 if self.lange[i] and z.laeuft and (z.position(t) is None or not z.sicher)]
        if not offen or t < self.blick_ab or self.fenster.lage() or not self.fenster.minimiert():
            return
        if not self.fenster.ungestoert():
            return
        self.blick_ab = t + 20
        erstes, versuche = [], [0]

        def lesen():
            lage = self.fenster.lage()
            if not lage:
                return None
            x, y, breite, hoehe = lage
            self.suche_ab = 0                           # hier zaehlt jeder Versuch
            orte, teller = self._alles(t, self.fenster.zeilen(x, y, breite, hoehe * 2 // 5), breite, hoehe)
            if not teller or any(rahmen(b) is None for b in teller):
                return None                             # noch nicht fertig gezeichnet
            erstes.append(teller)
            versuche[0] += 1
            dreht = [erstes[0][i] != teller[i] for i in (0, 1)]
            # Direkt nach dem Aufblenden steht noch das alte Bild da: Erst wenn sich der Zeiger bewegt, stimmt es
            return (orte, dreht) if all(dreht[i] for i in offen) or versuche[0] >= 5 else None

        ergebnis = self.fenster.blick(lesen)
        if not ergebnis:
            return
        orte, dreht = ergebnis
        for i in offen:
            z = self.schaetzer[i]
            if orte.get(i) is not None:
                z.gemessen(t, orte[i] * self.lange[i], dreht[i])
            elif not dreht[i]:
                z.gemessen(t, self.lange[i], False)     # am Ende verschwindet die Marke
            z.laeuft = dreht[i]
        self.zuletzt = (time.strftime("%H:%M:%S"), {i + 1: (orte.get(i), dreht[i]) for i in offen})

    def _positionen(self, t, laengen):
        lage = self.fenster.lage()
        if not lage:
            self.sichtbar_ab = t + 0.5
            self.stand = "Trackende-Warnung schätzt: Serato ist nicht sichtbar"
            return [None, None]
        x, y, breite, hoehe = lage
        orte = [None, None]
        if t < self.sichtbar_ab:                        # gerade aufgetaucht: noch das alte Bild
            return orte
        # Wellenformen in der Mitte und beide Jogwheels: Schon ein halb davor liegendes Fenster stoert das Ablesen
        if any(laengen) and not all(self.fenster.frei(x + int(breite * a), y + int(hoehe * b)) for a, b in
                                    ((0.5, 0.2), (0.34, 0.08), (0.42, 0.08), (0.58, 0.08), (0.66, 0.08), (0.34, 0.43), (0.66, 0.43), (0.24, 0.25), (0.76, 0.25))):
            if t >= self.malen_ab:
                nah = any(d.rest is not None and d.rest < self.sekunden + 20 for d in self.decks)
                self.malen_ab = t + (1 if nah else 3)
                gemalt, teller = self._alles(t, self.fenster.abmalen(breite, hoehe), breite, hoehe)
                for i, z in enumerate(self.schaetzer):  # dazwischen zaehlt der Schaetzer weiter
                    if laengen[i] and gemalt.get(i) is not None:
                        dreht = teller[i] != self.teller[i] if self.teller[i] else z.laeuft
                        z.gemessen(t, gemalt[i] * laengen[i], dreht)
                    elif laengen[i] and teller and self.teller[i] == teller[i] and rahmen(teller[i]) is not None:
                        if z.position(t) is None:       # keine Marke, und das Jogwheel steht: Der Song ist durchgelaufen
                            z.gemessen(t, laengen[i], False)
                        z.laeuft = False
                self.teller = teller or [None, None]
            self.stand = "Trackende-Warnung bereit (Serato ist verdeckt)"
            return orte
        self.teller = [None, None]
        self._suche(t, breite, hoehe, lambda: self.fenster.zeilen(x, y, breite, hoehe * 2 // 5))
        for i, l in self.leisten.items():
            if laengen[i] and self.fenster.frei(x + (l.x0 + l.x1) // 2, y + l.y):
                z = self.fenster.zeilen(x, y + l.y, breite, 1)
                orte[i] = anteil(z[0], l) if z else None
        ohne = [i for i in (0, 1) if laengen[i] and orte[i] is None]
        for i in ohne[:]:
            if self._rahmen(i) is not None:             # Jogwheel da, Marke weg: Der Song ist durchgelaufen
                ohne.remove(i)
                z = self.schaetzer[i]
                if z.position(t) is None:
                    z.gemessen(t, laengen[i], False)
                    z.laeuft = False
        self.stand = ("Trackende-Warnung findet die Position in Serato nicht (Ansicht Horizontal?)"
                      if ohne else "Trackende-Warnung bereit")
        return orte
