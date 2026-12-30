"""Liest den Verlauf von Serato DJ Pro ab Version 4 (geprueft an 5.2.0.646).

Serato fuehrt ihn in %LOCALAPPDATA%\\Serato\\Library\\master.sqlite (SQLite mit WAL), auf dem Mac in
~/Library/Application Support/Serato/Library (laut mehreren fremden Quellen, noch nicht selbst nachgesehen),
Tabelle history_entry. Dieses Modul liest die Dateien nur als Bytes und oeffnet
ausschliesslich eine Kopie: SQLite selbst wuerde auch beim reinen Lesen Sperren
in Seratos Ordner setzen.
"""
import difflib
import os
import re
import sqlite3
import tempfile
import time
import zlib
from dataclasses import dataclass

import orte

MAX_EINTRAEGE = 2000


@dataclass(frozen=True)
class Eintrag:
    id: int
    gespielt: bool
    start: int      # Unixzeit in Sekunden
    ende: int       # 0 = noch auf dem Deck
    interpret: str
    titel: str
    laenge: int     # Sekunden, 0 = unbekannt
    deck: str = ""
    pfad: str = ""  # nur fuer die Hot Cues, geht nie an Gaeste


def namen(interpret, titel, datei):
    """(Interpret, Titel). Hat die Musikdatei fremde Schriftzeichen verloren ('???? ??? Rotem Cohen'), stehen sie oft noch im Dateinamen."""
    interpret, titel, ersatz = (interpret or "").strip(), (titel or "").strip(), _dateiname(datei or "")
    if re.search(r"\?{2,}", interpret + "\n" + titel) and any(ord(z) > 0x24F and z.isalpha() for z in ersatz):
        return "", ersatz
    if re.fullmatch(r"release( - topic)?", interpret, re.I):        # Platzhalter von YouTube: Der Interpret steht im Dateinamen
        gleich = lambda t: difflib.SequenceMatcher(None, t.casefold(), titel.casefold()).ratio()
        teile = sorted(ersatz.split(" - "), key=gleich)
        if len(teile) == 2 and gleich(teile[1]) > 0.7:
            return teile[0].strip(), titel
    return interpret, titel or _dateiname(datei)


def standardpfad():
    if orte.MAC:
        return os.path.expanduser("~/Library/Application Support/Serato/Library/master.sqlite")
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), "Serato", "Library", "master.sqlite")


if os.name == "nt":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _create = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
    _create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _create.restype = wintypes.HANDLE

    def _oeffnen(pfad):
        # Nur lesen und alles freigeben (auch Loeschen), damit Serato nie auf uns wartet.
        h = _create(pfad, 0x80000000, 0x7, None, 3, 0, None)
        if h == wintypes.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), "rb")
else:
    def _oeffnen(pfad):
        return open(pfad, "rb")


def _bytes(pfad, anzahl=-1):
    with _oeffnen(pfad) as f:
        return f.read(anzahl)


class Verlauf:
    def __init__(self, pfad=None):
        self.pfad = pfad or standardpfad()
        self._stand = None
        self._tmp = tempfile.TemporaryDirectory(prefix="serato-companion-")

    def schliessen(self):
        self._tmp.cleanup()

    def _wal(self):
        try:
            return _bytes(self.pfad + "-wal")
        except FileNotFoundError:
            return b""

    def _kennung(self):
        # Zeitstempel der Dateien hinken unter Windows nach. SQLite zaehlt aber jede Aenderung
        # in den ersten 48 Byte der -shm-Datei mit: das Nachsehen kostet so fast nichts.
        try:
            return _bytes(self.pfad + "-shm", 48), _bytes(self.pfad, 100)
        except OSError:
            return zlib.crc32(self._wal()), _bytes(self.pfad, 100)

    def neu(self):
        """Liste der Eintraege, oder None, wenn sich nichts geaendert hat."""
        for _ in range(20):
            stand = self._kennung()
            if stand == self._stand:
                return None
            # Haengt Serato waehrend des Kopierens an die WAL-Datei an, schadet das nicht: SQLite
            # verwirft unvollstaendige Eintraege am Ende. Nur wenn die WAL-Datei neu beginnt (anderer
            # Kopf), koennten Datenbank und WAL nicht zusammenpassen.
            kopf = self._kopf()
            db, wal = _bytes(self.pfad), self._wal()
            if wal[:32] == kopf == self._kopf() and (kopf or self._kennung() == stand):
                eintraege = self._lesen(db, wal)
                self._stand = stand
                return eintraege
            time.sleep(0.05)
        return None     # Serato raeumt gerade auf, beim naechsten Mal wieder

    def sammlung(self):
        """Alle Songs der Bibliothek fuer das Vorladen, oft gespielte zuletzt. Nur Titel, Interpret und Laenge."""
        self._lesen(_bytes(self.pfad), self._wal())
        c = sqlite3.connect(os.path.join(self._tmp.name, "kopie.sqlite"))
        try:
            zeilen = c.execute("SELECT artist, name, file_name, length_ms FROM asset WHERE type='audio' OR type IS NULL OR type<>'video' "
                               "ORDER BY dj_play_count, id").fetchall()
        finally:
            c.close()
        return [Eintrag(0, False, 0, 0, *namen(a, n, d), (l or 0) // 1000) for a, n, d, l in zeilen]

    def _kopf(self):
        try:
            return _bytes(self.pfad + "-wal", 32)
        except FileNotFoundError:
            return b""

    def _lesen(self, db, wal):
        kopie = os.path.join(self._tmp.name, "kopie.sqlite")
        for endung in ("-wal", "-shm"):
            try:
                os.remove(kopie + endung)
            except FileNotFoundError:
                pass
        with open(kopie, "wb") as f:
            f.write(db)
        with open(kopie + "-wal", "wb") as f:
            f.write(wal)
        c = sqlite3.connect(kopie)
        try:
            zeilen = c.execute(
                "SELECT id, played, start_time, end_time, artist, name, file_name, length_ms, deck, portable_id "
                "FROM history_entry ORDER BY id DESC LIMIT ?", (MAX_EINTRAEGE,)).fetchall()
        finally:
            c.close()
        return [Eintrag(i, bool(g), s or 0, max(e or 0, 0), *namen(a, n, d or p),
                        (l or 0) // 1000, str(k or ""), p or "")
                for i, g, s, e, a, n, d, l, k, p in reversed(zeilen)]


def _dateiname(pfad):
    # Nur der Name ohne Ordner und Endung: Pfade gehen Gaeste nichts an.
    name = (pfad or "").replace("\\", "/").rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if "." in name else name
