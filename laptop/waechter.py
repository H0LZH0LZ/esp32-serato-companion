"""Startet companion.py, sobald Serato DJ Pro laeuft, und beendet es, wenn Serato zu ist.

Laeuft unsichtbar (unter Windows pythonw) und schaut nur alle paar Sekunden nach dem Programm. Eingerichtet wird er
mit autostart.ps1. Meldungen stehen in privat/protokoll.txt, Songtitel sind nicht dabei.
"""
import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes as w

import orte
import playlist_lokal

HIER = os.path.dirname(os.path.abspath(__file__))
PROTOKOLL = os.path.join(orte.privat(), "protokoll.txt")
NAME, ENDE = "serato-companion-waechter", "serato-companion-waechter-ende"
SERATO = "serato dj pro" if orte.MAC else "serato dj pro.exe"


class _KlingelWindows:
    """Signal zwischen zwei Programmen desselben Nutzers (benanntes Ereignis von Windows)."""

    def __init__(self, name):
        self.k = ctypes.WinDLL("kernel32")
        for f, art, werte in ((self.k.CreateEventW, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]),
                              (self.k.OpenEventW, ctypes.c_void_p, [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]),
                              (self.k.SetEvent, ctypes.c_int, [ctypes.c_void_p]), (self.k.CloseHandle, ctypes.c_int, [ctypes.c_void_p]),
                              (self.k.WaitForSingleObject, ctypes.c_uint32, [ctypes.c_void_p, ctypes.c_uint32])):
            f.restype, f.argtypes = art, werte
        self.name, self.h = "Local\\" + name, None

    def anlegen(self):
        self.h = self.k.CreateEventW(None, 0, 0, self.name)     # setzt sich nach dem Abholen selbst zurueck

    def geklingelt(self):
        return bool(self.h) and self.k.WaitForSingleObject(self.h, 0) == 0

    def klingeln(self):
        """False, wenn niemand zuhoert."""
        h = self.k.OpenEventW(2, 0, self.name)
        if not h:
            return False
        gut = self.k.SetEvent(h)
        self.k.CloseHandle(h)
        return bool(gut)


def _datei(name):
    ordner = os.path.join(orte.privat(), "signale")
    os.makedirs(ordner, exist_ok=True)
    return os.path.join(ordner, name)


def _sperren(name, warten=0.0):
    """Mac: Datei gesperrt halten, bis der Prozess endet. None, wenn sie schon jemand haelt."""
    import fcntl
    h, ende = os.open(_datei(name), os.O_RDWR | os.O_CREAT, 0o600), time.monotonic() + warten
    while True:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return h
        except OSError:
            if time.monotonic() >= ende:
                os.close(h)
                return None
            time.sleep(0.02)                    # vielleicht sieht nur gerade jemand nach (gibt_es)


def _gesperrt(name):
    h = _sperren(name)
    if h is not None:
        os.close(h)
    return h is None


class _KlingelMac:
    """Dasselbe mit zwei kleinen Dateien: Eine haelt fest, dass jemand zuhoert, die andere ist das Klingeln."""

    def __init__(self, name):
        self.name, self.h = name, None

    def anlegen(self):
        self.h = _sperren(self.name + ".da", 0.5)
        self.geklingelt()                       # altes Klingeln vergessen

    def geklingelt(self):
        try:
            os.remove(_datei(self.name + ".ruf"))
            return self.h is not None
        except FileNotFoundError:
            return False

    def klingeln(self):
        """False, wenn niemand zuhoert."""
        if not _gesperrt(self.name + ".da"):
            return False
        open(_datei(self.name + ".ruf"), "w").close()
        return True


Klingel = _KlingelWindows if os.name == "nt" else _KlingelMac


def einmalig(name):
    """True, wenn es dieses Programm noch nicht gibt. Der Name bleibt belegt, bis der Prozess endet."""
    if os.name != "nt":
        h = _sperren(name + ".nur-einmal", 0.5)
        einmalig.halter = getattr(einmalig, "halter", []) + [h]
        return h is not None
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype, k.CreateMutexW.argtypes = ctypes.c_void_p, [ctypes.c_void_p, w.BOOL, w.LPCWSTR]
    einmalig.halter = getattr(einmalig, "halter", []) + [k.CreateMutexW(None, False, name)]
    return ctypes.get_last_error() != 183


def gibt_es(name):
    """Haelt gerade ein anderes Programm diesen Namen (siehe einmalig)?"""
    if os.name != "nt":
        return _gesperrt(name + ".nur-einmal")
    k = ctypes.WinDLL("kernel32")
    k.OpenMutexW.restype, k.OpenMutexW.argtypes = ctypes.c_void_p, [w.DWORD, w.BOOL, w.LPCWSTR]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k.OpenMutexW(0x00100000, False, name)
    if h:
        k.CloseHandle(h)
    return bool(h)


class _Prozess(ctypes.Structure):
    _fields_ = [("groesse", w.DWORD), ("nutzung", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("modul", w.DWORD),
                ("threads", w.DWORD), ("eltern", w.DWORD), ("prio", w.LONG), ("flags", w.DWORD), ("name", w.WCHAR * 260)]


def laeuft(name=SERATO):
    if orte.MAC:
        import mac
        return mac.laeuft(name)
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Prozess)]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    h, p = k.CreateToolhelp32Snapshot(2, 0), _Prozess(groesse=ctypes.sizeof(_Prozess))
    try:
        gefunden = k.Process32FirstW(h, ctypes.byref(p))
        while gefunden:
            if p.name.lower() == name:
                return True
            gefunden = k.Process32NextW(h, ctypes.byref(p))
        return False
    finally:
        k.CloseHandle(h)


class Waechter:
    """Reine Logik: entscheidet, wann gestartet und beendet wird."""

    def __init__(self, serato, starten, danach=lambda: None):
        self.serato, self.starten, self.danach = serato, starten, danach      # danach: wenn das Programm weg ist
        self.kind, self.weg_seit, self.ab = None, None, 0
        self.neu_ab = 0             # dann das Programm neu starten, 0 = gar nicht

    def schritt(self, t):
        if self.serato():
            self.weg_seit = None
            if self.kind and self.kind.poll() is not None:      # abgestuerzt oder von Hand beendet
                self.kind, self.ab = None, t + 30
                self.danach()
            if not self.kind and t >= self.ab:
                self.kind = self.starten()
        elif self.kind:
            self.weg_seit = self.weg_seit or t
            if t - self.weg_seit >= 5:                          # Serato startet bei Updates kurz neu
                self.schluss()

    def schluss(self):
        """Das Programm beenden, falls es laeuft."""
        if self.kind:
            self.kind.terminate()
            self.kind, self.ab = None, 0
            self.danach()


class Programm(subprocess.Popen):
    def terminate(self):
        """Erst bitten, damit kein Licht am Controller stehen bleibt, dann hart beenden."""
        if Klingel("serato-companion-ende").klingeln():
            try:
                self.wait(8)
                return
            except subprocess.TimeoutExpired:
                pass
        super().terminate()


def lebenszeichen_aus():
    """Das Programm ist weg: Sein Licht an C.F. REV darf nicht stehen bleiben, auch nicht nach einem Absturz."""
    try:
        from trackende import CF_REV, Streifen
        s = Streifen()
        s.sende(*CF_REV, 0)
        s.zu()
    except Exception:                                           # der Waechter selbst darf nie stolpern
        pass


def starte_companion():
    os.makedirs(os.path.dirname(PROTOKOLL), exist_ok=True)
    f = open(PROTOKOLL, "w", encoding="utf-8")                  # nur die letzte Sitzung
    python = os.path.join(os.path.dirname(sys.executable), "python.exe")
    return Programm([python, "-u", os.path.join(HIER, "companion.py"), *sys.argv[1:]], stdout=f, stderr=f, stdin=subprocess.DEVNULL,
                            creationflags=0x08000000, env=dict(os.environ, PYTHONIOENCODING="utf-8"))


def wache(starten, leiste=None):
    """Laeuft, bis jemand mit ENDE klingelt (Beenden, Update oder Deinstallation).
    leiste(waechter): legt das Symbol in der Taskleiste an, siehe programm.py"""
    if not einmalig(NAME):
        return
    ende = Klingel(ENDE)
    ende.anlegen()
    ruhe = playlist_lokal.Ruheseite(orte.privat())      # die Playlist-Seite, solange Serato zu ist

    def los():
        ruhe.aus()
        return starten()

    def danach():
        lebenszeichen_aus()
        if not schluss:
            ruhe.an()
    schluss = []
    waechter, naechster = Waechter(laeuft, los, danach), 0
    ruhe.an()
    symbol = leiste(waechter) if leiste else None
    while not ende.geklingelt():
        if waechter.neu_ab and time.monotonic() >= waechter.neu_ab:     # Einstellung geaendert: mit den neuen Werten starten
            waechter.neu_ab = naechster = 0
            waechter.schluss()
        if time.monotonic() >= naechster:
            waechter.schritt(time.monotonic())
            naechster = time.monotonic() + 4
        time.sleep(0.5)
    schluss.append(True)
    if symbol:
        symbol.zu()
    waechter.schluss()
    ruhe.aus()


if __name__ == "__main__":
    wache(starte_companion)
