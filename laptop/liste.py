"""Macht aus Verlaufseintraegen die Gaesteliste. Reine Logik, ohne Dateien und Netz."""
import re
from dataclasses import dataclass

PAUSE_NEUER_ABEND = 4 * 3600    # so lange nichts geladen: neuer Abend
ALT = 12 * 3600                 # danach verschwindet der letzte Abend
LAENGE_UNBEKANNT = 10 * 60


@dataclass(frozen=True)
class Song:
    id: int
    zeit: float
    interpret: str
    titel: str
    versteckt: bool = False


def abend(eintraege, jetzt):
    """Nur die Eintraege des laufenden Abends, auch ueber Mitternacht und Serato-Neustarts."""
    sortiert = sorted(eintraege, key=lambda e: (e.start, e.id))
    if not sortiert or jetzt - sortiert[-1].start > ALT:
        return []
    i = len(sortiert) - 1
    while i > 0 and sortiert[i].start - sortiert[i - 1].start <= PAUSE_NEUER_ABEND:
        i -= 1
    return sortiert[i:]


def huebsch(interpret, titel):
    """YouTube-Reste entfernen: 'X - Topic' und den im Titel wiederholten Interpreten."""
    interpret = re.sub(r"\s+-\s+Topic$", "", interpret)
    if interpret:
        kurz = re.sub(r"^" + re.escape(interpret) + r"\s+[-–—]\s+", "", titel, flags=re.I)
        titel = kurz or titel
    return interpret, titel


def bilde(eintraege, beobachtet, versteckt, jetzt):
    """(laufend oder None, gespielte Songs, neueste zuerst).

    beobachtet: id -> Zeitpunkt, zu dem der Eintrag auf 'gespielt' sprang. Fehlt er
    (Programm spaeter gestartet), gilt die Startzeit von Serato.
    """
    gespielt = sorted(((beobachtet.get(e.id, e.start), e.id, e)
                       for e in abend(eintraege, jetzt) if e.gespielt), key=lambda x: x[:2])
    gruppen = []    # derselbe Song direkt hintereinander zaehlt einmal
    for zeit, _, e in gespielt:
        name = huebsch(e.interpret, e.titel)
        schluessel = tuple(t.casefold() for t in name)
        if gruppen and gruppen[-1][0] == schluessel:
            gruppen[-1][2:] = [zeit, e]
        else:
            gruppen.append([schluessel, Song(e.id, zeit, *name, e.id in versteckt), zeit, e])
    laufend = None
    if gruppen:
        _, song, zeit, e = gruppen[-1]
        # Bleibt ein Song nach dem Ende auf dem Deck liegen, laeuft er nicht mehr.
        grenze = (e.laenge or LAENGE_UNBEKANNT) * 1.5 + 60
        if not e.ende and jetzt - zeit <= grenze:
            laufend = song
            gruppen.pop()
    return laufend, [g[1] for g in reversed(gruppen)]
