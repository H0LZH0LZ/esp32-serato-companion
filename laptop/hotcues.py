"""Welche Hot Cues hat ein Song? Serato speichert sie in der Musikdatei ("Serato Markers2"). Hier wird nur gelesen."""
import base64
import os
import re
import struct


def _b64(roh):
    roh = re.sub(rb"[^A-Za-z0-9+/]", b"", roh)
    if len(roh) % 4 == 1:                       # Serato laesst das letzte Zeichen gern weg
        roh += b"A"
    return base64.b64decode(roh + b"=" * (-len(roh) % 4))


def _nummern(daten):
    """Eintraege: Name, 0, Laenge (4 Byte), Inhalt. CUE: ein leeres Byte, dann die Nummer ab 0."""
    cues, i = set(), 2
    while i < len(daten) and daten[i]:
        ende = daten.index(b"\0", i)
        name, (laenge,) = daten[i:ende], struct.unpack(">I", daten[ende + 1:ende + 5])
        if name == b"CUE":
            cues.add(daten[ende + 6] + 1)
        i = ende + 5 + laenge
    return cues


def lies(kopf):
    """{1, 3} aus dem Anfang einer Datei, leere Menge ohne Hot Cues, None wenn Serato nichts hinterlassen hat."""
    m = re.search(rb"(?i)SERATO_MARKERS_V2=([A-Za-z0-9+/=\s]+)", kopf) \
        or re.search(rb"markersv2.{4}data.{8}([A-Za-z0-9+/=\s]+)", kopf, re.S)
    if m:                                       # FLAC, OGG, M4A: das Ganze noch einmal verpackt
        kopf = _b64(m.group(1))
    m = re.search(rb"Serato Markers2\0\x01\x01([A-Za-z0-9+/=\n]*)", kopf)
    if not m:
        return None
    return _nummern(_b64(m.group(1))) if m.group(1) else set()


def finde(pfad):
    """Serato merkt sich den Pfad ohne Laufwerk."""
    for laufwerk in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.name == "nt" else ():
        if os.path.exists(f"{laufwerk}:/{pfad}"):
            return f"{laufwerk}:/{pfad}"
    return pfad


def aus_datei(pfad, hoechstens=24 << 20):
    try:
        with open(pfad, "rb") as f:
            kopf = f.read(10)
            if kopf[:3] == b"ID3":              # MP3: nur die Beschreibung vorn, nicht die Musik
                hoechstens = min(hoechstens, sum((b & 127) << 7 * (3 - i) for i, b in enumerate(kopf[6:10])) + 10)
            return lies(kopf + f.read(hoechstens))
    except (OSError, ValueError, IndexError, struct.error):
        return None
