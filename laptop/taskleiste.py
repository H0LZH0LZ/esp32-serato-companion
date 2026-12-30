"""Symbol neben der Uhr mit Menue (Aufbau nach dem Vorbild des eigenen Projekts Clippy). Nur Windows, nur Bordmittel.

Laeuft im Waechter in einem eigenen Faden. Das Symbol pulsiert, solange das Programm arbeitet, im selben Moment wie C.F. REV.
Wartet es auf Serato, steht es grau und mit Pausezeichen still."""
import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes as w

import einstellungen
import orte
from takt import Takt

KLASSE = "SeratoCompanionTaskleiste"
STUFEN = 5                                      # Symbole von schwach bis kraeftig, laptop/symbole/, fuer helle Taskleisten hell-*
RUHE = STUFEN                                   # ohne Serato: eigenes Symbol, grau mit Pausezeichen (Wunsch des Nutzers)
WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_TIMER, WM_NULL, WM_SYMBOL = 2, 0x10, 0x111, 0x113, 0, 0x8001
LRESULT = ctypes.c_ssize_t


def stufe_weiter(stufe, an):
    """Ein Schritt heller oder dunkler, alle 50 ms: Das Licht blendet in 0,2 s auf und ab."""
    return min(STUFEN - 1, stufe + 1) if an else max(0, stufe - 1)


def eigener_takt(t):
    """Ohne Meldung vom Programm, zum Beispiel ohne DDJ-S1: derselbe Rhythmus wie lebenszeichen() in trackende.py."""
    return 3.425 <= t / 2.8 * 18 % 18 < 6.575


def helle_leiste():
    """Hat Windows eine helle Taskleiste? Das Symbol ist durchsichtig, Weiss waere dort nicht zu sehen."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return bool(winreg.QueryValueEx(k, "SystemUsesLightTheme")[0])
    except OSError:
        return False


class Daten(ctypes.Structure):                  # NOTIFYICONDATAW
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT), ("uCallbackMessage", w.UINT), ("hIcon", w.HICON),
                ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256), ("uVersion", w.UINT),
                ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD), ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", w.HICON)]


class Monitor(ctypes.Structure):               # MONITORINFO
    _fields_ = [("cbSize", w.DWORD), ("ganz", w.RECT), ("arbeit", w.RECT), ("dwFlags", w.DWORD)]


class Taskleiste:
    """stand() liefert aktiv, ohne oder wartet; tue(kennung) fuehrt aus, was keine Einstellung ist."""

    def __init__(self, stand, tue, geaendert, ports, sprache, version="", takt=None, update=lambda: ("", False)):
        self.stand, self.tue, self.geaendert, self.ports, self.sprache, self.version = stand, tue, geaendert, ports, sprache, version
        self.takt = takt or Takt()
        self.update, self.neuer = update, ""    # update(): (neuere Version oder "", wird gerade geladen)
        self.h, self.stufe, self.gezeigt, self.jetzt, self.stand_ab = None, RUHE, None, "wartet", 0
        self.bereit = threading.Event()
        threading.Thread(target=self._lauf, daemon=True).start()

    def e(self):
        return einstellungen.laden()

    def zu(self):
        if self.h:
            self.u.PostMessageW(self.h, WM_CLOSE, 0, 0)

    def _funktionen(self):
        u, s, k = self.u, self.s, self.k = ctypes.WinDLL("user32"), ctypes.WinDLL("shell32"), ctypes.WinDLL("kernel32")
        P = ctypes.c_void_p
        self.PROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

        class Klasse(ctypes.Structure):         # WNDCLASSW
            _fields_ = [("style", w.UINT), ("proc", self.PROC), ("clsExtra", ctypes.c_int), ("wndExtra", ctypes.c_int), ("instanz", P), ("icon", P),
                        ("cursor", P), ("grund", P), ("menue", w.LPCWSTR), ("name", w.LPCWSTR)]
        self.Klasse = Klasse
        for f, r, a in ((u.DefWindowProcW, LRESULT, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]), (u.RegisterClassW, w.ATOM, [ctypes.POINTER(Klasse)]),
                        (u.CreateWindowExW, w.HWND, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [P] * 4),
                        (u.DestroyWindow, w.BOOL, [w.HWND]), (u.PostMessageW, w.BOOL, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]),
                        (u.RegisterWindowMessageW, w.UINT, [w.LPCWSTR]), (u.SetTimer, P, [w.HWND, P, w.UINT, P]),
                        (u.GetMessageW, ctypes.c_int, [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]), (u.DispatchMessageW, LRESULT, [ctypes.POINTER(w.MSG)]),
                        (u.PostQuitMessage, None, [ctypes.c_int]), (u.LoadImageW, P, [P, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]),
                        (u.GetSystemMetrics, ctypes.c_int, [ctypes.c_int]), (u.CreatePopupMenu, P, []), (u.DestroyMenu, w.BOOL, [P]),
                        (u.AppendMenuW, w.BOOL, [P, w.UINT, ctypes.c_size_t, w.LPCWSTR]), (u.SetForegroundWindow, w.BOOL, [w.HWND]),
                        (u.TrackPopupMenu, w.BOOL, [P, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, P]),
                        (u.MonitorFromPoint, P, [w.POINT, w.DWORD]), (u.GetMonitorInfoW, w.BOOL, [P, ctypes.POINTER(Monitor)]),
                        (u.GetCursorPos, w.BOOL, [ctypes.POINTER(w.POINT)]), (k.GetModuleHandleW, P, [w.LPCWSTR]),
                        (s.Shell_NotifyIconW, w.BOOL, [w.DWORD, ctypes.POINTER(Daten)])):
            f.restype, f.argtypes = r, a

    def _lauf(self):
        try:
            self._funktionen()
            try:                                # Menue auch bei vergroesserter Anzeige scharf
                self.u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
                self.u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
                self.u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
            except AttributeError:
                pass
            self.proc = self.PROC(self._nachricht)      # muss leben, solange Windows sie ruft
            instanz = self.k.GetModuleHandleW(None)
            self.klasse = self.Klasse(proc=self.proc, instanz=instanz, name=KLASSE)
            self.u.RegisterClassW(ctypes.byref(self.klasse))
            breite, hoehe = self.u.GetSystemMetrics(49), self.u.GetSystemMetrics(50)
            ordner = os.path.join(orte.beigaben(), "symbole")
            self.saetze = [[self.u.LoadImageW(None, os.path.join(ordner, f"{vorn}{i}.ico"), 1, breite, hoehe, 0x10) for i in (*range(STUFEN), "wartet")]
                           for vorn in ("", "hell-")]
            self.symbole = self.saetze[helle_leiste()]
            self.neu_da = self.u.RegisterWindowMessageW("TaskbarCreated")
            self.h = self.u.CreateWindowExW(0, KLASSE, "Serato Companion", 0, 0, 0, 0, 0, None, None, instanz, None)
            self._symbol(0)
            self.u.SetTimer(self.h, 1, 50, None)
            self.bereit.set()
            m = w.MSG()
            while self.u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
                self.u.DispatchMessageW(ctypes.byref(m))
        except Exception:                       # ohne Symbol arbeitet der Waechter trotzdem weiter
            import traceback
            try:
                os.makedirs(orte.privat(), exist_ok=True)
                with open(os.path.join(orte.privat(), "taskleiste.txt"), "w", encoding="utf-8") as f:
                    traceback.print_exc(file=f)
            except OSError:
                pass

    def _symbol(self, was):
        """was: 0 anlegen, 1 aendern, 2 entfernen"""
        t = einstellungen.TEXTE[self.sprache(self.e())] if was != 2 else None
        d = Daten(cbSize=ctypes.sizeof(Daten), hWnd=self.h, uID=1, uFlags=7, uCallbackMessage=WM_SYMBOL, hIcon=self.symbole[self.stufe])
        if t:
            d.szTip = "Serato Companion\n" + t[self.jetzt] + ("\n" + t["update_da"].format(self.neuer) if self.neuer else "")
        gut = self.s.Shell_NotifyIconW(was, ctypes.byref(d))
        self.gezeigt = (self.stufe, self.jetzt, self.neuer) if gut else None
        return gut

    def _puls(self):
        t = time.monotonic()
        if t >= self.stand_ab:
            self.stand_ab, self.jetzt, self.neuer = t + 1, self.stand(), self.update()[0]
            satz = self.saetze[helle_leiste()]
            if satz is not self.symbole:        # Windows wurde auf hell oder dunkel umgestellt
                self.symbole, self.gezeigt = satz, self.gezeigt and (-1, "")
        if self.jetzt == "wartet":
            self.stufe = RUHE
        else:
            an = self.takt.lies(t)
            self.stufe = stufe_weiter(self.stufe, eigener_takt(t) if an is None else an)
        if self.gezeigt is None:                # Taskleiste war noch nicht da: gemaechlich weiter versuchen
            if t >= getattr(self, "nochmal", 0):
                self.nochmal = t + 2
                self._symbol(0) or self._symbol(1)
        elif self.gezeigt != (self.stufe, self.jetzt, self.neuer):
            self._symbol(1)

    def _bau(self, punkte):
        h = self.u.CreatePopupMenu()
        for p in punkte:
            if not p.text:
                self.u.AppendMenuW(h, 0x800, 0, None)
            elif p.unter:
                self.u.AppendMenuW(h, 0x10, self._bau(p.unter), p.text)
            else:
                self.u.AppendMenuW(h, (8 if p.haken else 0) | (1 if p.grau else 0), p.id, p.text.replace("&", "&&"))
        return h

    def _frei(self, ort):
        """Naechster Punkt im Arbeitsbereich: Der Klick liegt in der Taskleiste, dahinter verschwaende das Ende des Menues."""
        m = Monitor(cbSize=ctypes.sizeof(Monitor))
        if not self.u.GetMonitorInfoW(self.u.MonitorFromPoint(ort, 2), ctypes.byref(m)):
            return ort.x, ort.y
        a = m.arbeit
        platz = self.u.GetSystemMetrics(49) * 20         # rechts daneben muss ein Untermenue passen, sonst klappt es nach links auf
        return max(a.left, min(ort.x, a.right - platz)), max(a.top, min(ort.y, a.bottom))

    def _oeffnen(self):
        e, ort = self.e(), w.POINT()
        self.angebot = self.ports()
        h = self._bau(einstellungen.menue(e, self.stand(), self.angebot, self.sprache(e), self.version, *self.update()))
        self.u.GetCursorPos(ctypes.byref(ort))
        self.u.SetForegroundWindow(self.h)      # sonst bleibt das Menue nach einem Klick daneben offen
        x, y = self._frei(ort)                  # 0x10000: auch Untermenues bleiben ueber der Taskleiste
        self.u.TrackPopupMenu(h, 0x10000 | 0x20 | 0x8, x, y, 0, self.h, None)
        self.u.PostMessageW(self.h, WM_NULL, 0, 0)
        self.u.DestroyMenu(h)

    def _gewaehlt(self, kennung):
        e = self.e()
        neu = einstellungen.aendern(e, kennung, getattr(self, "angebot", None) or self.ports())
        if neu is None:
            return self.tue(kennung)
        einstellungen.sichern(e)
        self.gezeigt = self.gezeigt and (-1, "")        # Hinweistext vielleicht in neuer Sprache
        if neu:
            self.geaendert()

    def _nachricht(self, h, m, wp, lp):
        try:
            if m == WM_SYMBOL and lp in (0x202, 0x205):         # linke oder rechte Maustaste losgelassen
                self._oeffnen()
            elif m == WM_COMMAND:
                self._gewaehlt(wp & 0xFFFF)
            elif m == WM_TIMER:
                self._puls()
            elif m == WM_CLOSE:
                self._symbol(2)
                self.u.DestroyWindow(h)
            elif m == WM_DESTROY:
                self.u.PostQuitMessage(0)
            elif m == getattr(self, "neu_da", -1):              # Taskleiste neu gestartet: Symbol wieder anlegen
                self._symbol(0)
            else:
                return self.u.DefWindowProcW(h, m, wp, lp)
        except Exception:
            pass
        return 0
