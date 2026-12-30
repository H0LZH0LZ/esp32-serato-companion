"""Schickt die Liste per USB an das ESP32-Display. Ohne Zusatzpakete, Windows und Mac.

Protokoll, jede Zeile endet mit \\n:
  PC  SC?                 ESP  SERATO-COMPANION 2
  PC  SC! (alle paar s)   ESP  HAVE <crc32 der letzten Liste>
      oder SC! <Stelle ms> <Laenge ms> <1 laeuft, 0 steht>, fuer die Zeitanzeige
  PC  SC1 <laenge> <crc>  ESP  +  (nach der Zeile und nach je 1024 Byte)
  PC  <daten>             ESP  OK oder ERR
  PC  COV <kennung> <laenge> <crc>, dann ebenso: ein Cover (JPEG)
  PC  TXT <crc des Textes> <laenge> <crc>, dann ebenso: Titel oder Interpret in fremder Schrift, gemalt (schrift.py); ab Version 2
Daten: Titel, Interpret, laufender Song als JSON, gespielte Songs als JSON, je eine Zeile.
Gaeste koennen darueber nichts senden: Der ESP antwortet nur auf den PC.
"""
import json
import os
import re
import threading
import time
import zlib

import orte
import schrift

BLOCK = 1024
MAX_DATEN = 60000
MAX_COVER = 250             # so viele der neuesten Songs bekommen ein Cover
STREIFEN = 8                # so viele gemalte Zeilen behaelt der ESP (Feed::STRIPS in feed.h)
PLATZ = 250                 # so viele Cover behaelt der ESP, die aeltesten fallen heraus (COVERS in config.h)


def zeile(t):
    return re.sub(r"\s+", " ", t)


def daten(liste):
    """Fuer_gaeste()-Liste -> Bytes. Zu lange Listen verlieren die aeltesten Songs."""
    lauf, alt = liste["laufend"], list(liste["gespielt"])
    kompakt = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    kopf = (zeile(lauf["titel"]) if lauf else "", zeile(lauf["interpret"]) if lauf else "", kompakt(lauf))
    while True:
        roh = "\n".join((*kopf, kompakt(alt))).encode("utf-8")
        if len(roh) <= MAX_DATEN:
            return roh
        alt = alt[:len(alt) * 9 // 10]


class Verbindung:
    """Das Gespraech mit dem ESP. port braucht write(bytes) und readline() -> bytes."""

    def __init__(self, port):
        self.port = port
        self.cover = []             # was der ESP schon hat, in seiner Reihenfolge
        self.streifen = []
        self.version = 1

    def _antwort(self, *erwartet):
        for _ in range(50):         # Startmeldungen des ESP ueberlesen
            z = self.port.readline().decode("ascii", "replace").strip()
            if not z:
                raise TimeoutError("ESP antwortet nicht")
            if z.split()[0] in erwartet:
                return z
        raise TimeoutError("ESP antwortet nicht")

    def hallo(self):
        self.port.write(b"\nSC?\n")
        self.version = int((self._antwort("SERATO-COMPANION").split() + ["1"])[1])

    def abgleichen(self, roh, cover=(), bild=lambda kennung: None, stelle=None, gemalt=()):
        """Lebenszeichen, dann schicken, was dem ESP fehlt: erst Cover, dann die Liste."""
        self.port.write(b"SC! %d %d %d\n" % (stelle[0] * 1000, stelle[1] * 1000, stelle[2]) if stelle else b"SC!\n")
        stand = self._antwort("HAVE").split()[-1]
        if stand == "none":
            self.cover.clear()      # ESP wurde neu gestartet
            self.streifen.clear()
        for text, bild_ in gemalt if self.version > 1 else ():
            was = text, bild_[0]    # Text und Hoehe
            if was not in self.streifen:
                self._senden(f"TXT {zlib.crc32(text.encode()):08x}", bild_)
                self.streifen = (self.streifen + [was])[-STREIFEN:]
        for kennung in [k for k in reversed(dict.fromkeys(cover)) if k not in self.cover]:
            jpeg = bild(kennung)
            if jpeg:
                self._senden(f"COV {kennung}", jpeg)
                self.cover = (self.cover + [kennung])[-PLATZ:]
        if stand == f"{zlib.crc32(roh):08x}":
            return False
        self._senden("SC1", roh)
        return True

    def _senden(self, kopf, roh):
        self.port.write(f"{kopf} {len(roh)} {zlib.crc32(roh):08x}\n".encode())
        self._antwort("+")
        for i in range(0, len(roh), BLOCK):
            self.port.write(roh[i:i + BLOCK])
            if i + BLOCK < len(roh):
                self._antwort("+", "ERR")
        if self._antwort("OK", "ERR") != "OK":
            raise OSError("Uebertragung fehlerhaft")


if os.name == "nt":
    import ctypes
    import winreg
    from ctypes import wintypes as w

    class _DCB(ctypes.Structure):
        _fields_ = [("DCBlength", w.DWORD), ("BaudRate", w.DWORD), ("fBits", w.DWORD), ("wReserved", w.WORD),
                    ("XonLim", w.WORD), ("XoffLim", w.WORD), ("ByteSize", w.BYTE), ("Parity", w.BYTE),
                    ("StopBits", w.BYTE), ("XonChar", ctypes.c_char), ("XoffChar", ctypes.c_char),
                    ("ErrorChar", ctypes.c_char), ("EofChar", ctypes.c_char), ("EvtChar", ctypes.c_char),
                    ("wReserved1", w.WORD)]

    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    _k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    _k.CreateFileW.restype = w.HANDLE
    _k.GetCommState.argtypes = _k.SetCommState.argtypes = [w.HANDLE, ctypes.POINTER(_DCB)]
    _k.SetCommTimeouts.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD * 5)]
    _k.ReadFile.argtypes = _k.WriteFile.argtypes = [w.HANDLE, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD), w.LPVOID]
    _k.CloseHandle.argtypes = [w.HANDLE]

    class Seriell:
        def __init__(self, name):
            self.h = _k.CreateFileW("\\\\.\\" + name, 0xC0000000, 0, None, 3, 0, None)
            if self.h == w.HANDLE(-1).value:
                self.h = None
                raise ctypes.WinError(ctypes.get_last_error())
            d = _DCB(DCBlength=ctypes.sizeof(_DCB))
            self._ok(_k.GetCommState(self.h, ctypes.byref(d)))
            # Binaer, DTR an, RTS aus: andersherum wuerde der ESP32-S3 neu starten.
            d.BaudRate, d.fBits, d.ByteSize, d.Parity, d.StopBits = 115200, 0x11, 8, 0, 0
            self._ok(_k.SetCommState(self.h, ctypes.byref(d)))
            self.frist(2000)
            self.rest = b""

        def frist(self, ms):
            """Lesen kommt mit dem ersten Byte zurueck, spaetestens nach ms; Schreiben ebenso."""
            self._ok(_k.SetCommTimeouts(self.h, ctypes.byref((w.DWORD * 5)(0xFFFFFFFF, 0xFFFFFFFF, ms, 0, ms))))

        def _ok(self, ergebnis):
            if not ergebnis:
                fehler = ctypes.WinError(ctypes.get_last_error())
                self.close()
                raise fehler

        def write(self, roh):
            n = w.DWORD()
            self._ok(_k.WriteFile(self.h, roh, len(roh), ctypes.byref(n), None))
            if n.value != len(roh):
                raise TimeoutError("ESP nimmt nichts an")

        def readline(self):
            puffer, n = ctypes.create_string_buffer(512), w.DWORD()
            while b"\n" not in self.rest:
                self._ok(_k.ReadFile(self.h, puffer, 512, ctypes.byref(n), None))
                if not n.value or len(self.rest) > 8192:
                    self.rest = b""
                    return b""
                self.rest += puffer.raw[:n.value]
            zeile, self.rest = self.rest.split(b"\n", 1)
            return zeile + b"\n"

        def close(self):
            if self.h is not None:
                _k.CloseHandle(self.h)
                self.h = None

    def _schluessel(pfad):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, pfad) as k:
                return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except OSError:
            return []

    def ports():
        """Angesteckte Boards mit USB-Anschluss von Espressif (VID 303A)."""
        aktiv = set()
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as k:
                aktiv = {winreg.EnumValue(k, i)[1] for i in range(winreg.QueryInfoKey(k)[1])}
        except OSError:
            pass
        usb, gefunden = r"SYSTEM\CurrentControlSet\Enum\USB", set()
        for geraet in _schluessel(usb):
            if geraet.upper().startswith("VID_303A"):
                for nummer in _schluessel(f"{usb}\\{geraet}"):
                    try:
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                            f"{usb}\\{geraet}\\{nummer}\\Device Parameters") as k:
                            gefunden.add(winreg.QueryValueEx(k, "PortName")[0])
                    except OSError:
                        pass
        return sorted(aktiv & gefunden)
else:
    import errno
    import fcntl
    import glob
    import select
    import struct
    import termios

    class Seriell:
        """Dasselbe fuer den Mac. DTR bleibt an, RTS geht aus: andersherum wuerde der ESP32-S3 neu starten."""

        def __init__(self, name):
            self.h, self.rest, self.zeit = None, b"", 2.0
            try:
                self.h = os.open(name, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                fcntl.ioctl(self.h, termios.TIOCEXCL)       # niemand sonst, wie unter Windows
                a = termios.tcgetattr(self.h)
                a[0] = a[1] = a[3] = 0                      # binaer, kein Echo
                a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL     # ohne HUPCL: beim Schliessen kein Neustart
                a[4] = a[5] = termios.B115200
                termios.tcsetattr(self.h, termios.TCSANOW, a)
                try:
                    fcntl.ioctl(self.h, termios.TIOCMBIS, struct.pack("i", termios.TIOCM_DTR))
                    fcntl.ioctl(self.h, termios.TIOCMBIC, struct.pack("i", termios.TIOCM_RTS))
                except OSError:                             # Pseudo-Anschluss im Test hat keine Leitungen
                    pass
            except (OSError, termios.error) as e:
                self.close()
                if e.args[0] in (errno.EBUSY, errno.EACCES):
                    raise PermissionError(*e.args)          # belegt, zum Beispiel wird gerade Firmware aufgespielt
                raise OSError(*e.args)

        def frist(self, ms):
            self.zeit = ms / 1000

        def write(self, roh):
            while roh:
                if not select.select([], [self.h], [], self.zeit)[1]:
                    raise TimeoutError("ESP nimmt nichts an")
                roh = roh[os.write(self.h, roh):]

        def readline(self):
            while b"\n" not in self.rest:
                if not select.select([self.h], [], [], self.zeit)[0] or len(self.rest) > 8192:
                    self.rest = b""
                    return b""
                neu = os.read(self.h, 512)
                if not neu:
                    raise OSError("abgezogen")
                self.rest += neu
            zeile, self.rest = self.rest.split(b"\n", 1)
            return zeile + b"\n"

        def close(self):
            if self.h is not None:
                os.close(self.h)
                self.h = None

    _bekannt = [None, []]

    def ports():
        """Angesteckte Boards mit USB-Anschluss von Espressif (VID 303A). Fragt nur nach, wenn sich etwas geaendert hat."""
        da = sorted(glob.glob("/dev/cu.usbmodem*")) if orte.MAC else []
        if da != _bekannt[0]:
            import mac
            try:
                _bekannt[:] = da, sorted(set(da) & mac.usb_anschluesse()) if da else []
            except Exception:                               # naechstes Mal wieder
                return []
        return _bekannt[1]


class Versuche:
    """Wann lohnt sich der naechste Versuch an einem Anschluss? Reine Logik, Zeiten in Sekunden.

    Fremde Boards bald in Ruhe lassen, aber das eigene wiederfinden, sobald neue Firmware darauf ist."""
    SCHNELL, ABSTAND, GEDULD = 3, 15, 600

    def __init__(self):
        self.stand = {}             # Anschluss -> [Fehlversuche, naechster Versuch, seit wann]

    def angesteckt(self, da):
        self.stand = {p: x for p, x in self.stand.items() if p in da}

    def dran(self, p, t):
        return p not in self.stand or t >= self.stand[p][1]

    def selten(self, p):
        return p in self.stand and self.stand[p][0] >= self.SCHNELL

    def ergebnis(self, p, was, t):
        """was: unser, belegt (zum Beispiel wird gerade Firmware aufgespielt) oder fremd"""
        if was == "unser":
            self.stand.pop(p, None)
        elif was == "belegt":       # danach ist vielleicht unsere Firmware darauf: von vorn zaehlen
            self.stand[p] = [0, t, t]
        else:
            n, _, seit = self.stand.get(p, (0, t, t))
            n += 1
            self.stand[p] = [n, t if n < self.SCHNELL else t + self.ABSTAND if t - seit < self.GEDULD else float("inf"), seit]


class Anzeige:
    """Haelt die Verbindung im Hintergrund. hole() liefert die Liste fuer Gaeste, bild() ein Cover."""

    def __init__(self, hole, bild, port=None, finde=ports, oeffne=None, stelle=lambda: None):
        self.stelle = stelle
        self.hole, self.bild, self.wunsch, self.finde, self.oeffne = hole, bild, port, finde, oeffne or Seriell
        self.versuche = Versuche()
        self.verbunden = None       # Name des Anschlusses, fuer die PC-Seite

    def starten(self):
        threading.Thread(target=self._lauf, daemon=True).start()

    def _lauf(self):
        while True:
            self._runde(time.monotonic)
            time.sleep(2)

    def _runde(self, uhr):
        da = [self.wunsch] if self.wunsch else self.finde()
        self.versuche.angesteckt(da)
        for p in da:
            if self.versuche.dran(p, uhr()):
                self.versuche.ergebnis(p, self._sitzung(p), uhr())

    def _sitzung(self, name):
        """unser, wenn dort unser Display war (auch wenn es inzwischen weg ist), sonst belegt oder fremd."""
        port = None
        try:
            port = self.oeffne(name)
            v = Verbindung(port)
            kurz = self.versuche.selten(name) and hasattr(port, "frist")
            if kurz:                # nur kurz anklopfen, sonst steht der Anschluss dem Aufspielen im Weg
                port.frist(300)
            v.hallo()
            if kurz:
                port.frist(2000)
            self.verbunden = name
            while True:
                l = self.hole()
                songs = ([l["laufend"]] if l["laufend"] else []) + l["gespielt"]
                v.abgleichen(daten(l), [s["cover"] for s in songs[:MAX_COVER] if s["cover"]], self.bild, self.stelle(),
                             schrift.fuer(zeile(l["laufend"]["titel"]), zeile(l["laufend"]["interpret"])) if l["laufend"] else ())
                time.sleep(2)
        except Exception as e:  # abgezogen, belegt, falsches Board: spaeter wieder versuchen
            return "unser" if self.verbunden else "belegt" if port is None and isinstance(e, PermissionError) else "fremd"
        finally:
            self.verbunden = None
            if port:
                port.close()
