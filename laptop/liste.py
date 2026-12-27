"""Macht aus Verlaufseintraegen die Gaesteliste. Reine Logik, ohne Dateien und Netz."""
from dataclasses import dataclass

PAUSE_NEUER_ABEND = 4 * 3600    # so lange nichts geladen: neuer Abend
ALT = 12 * 3600                 # danach verschwindet der letzte Abend
LAENGE_UNBEKANNT = 4 * 60
MINDESTENS = 60                 # kuerzer gelaufen gilt als angespielt
UEBERGANG = 30                  # so lange vor dem Ende darf der naechste uebernehmen


@dataclass(frozen=True)
class Song:
    id: int
    zeit: float
    interpret: str
    titel: str
    cover: str = ""


def abend(eintraege, jetzt):
    """Nur die Eintraege des laufenden Abends, auch ueber Mitternacht und Serato-Neustarts."""
    sortiert = sorted(eintraege, key=lambda e: (e.start, e.id))
    if not sortiert or jetzt - sortiert[-1].start > ALT:
        return []
    i = len(sortiert) - 1
    while i > 0 and sortiert[i].start - sortiert[i - 1].start <= PAUSE_NEUER_ABEND:
        i -= 1
    return sortiert[i:]


def bilde(eintraege, beobachtet, name, jetzt):
    """(laufend oder None, gespielte Songs, neueste zuerst).

    beobachtet: id -> Zeitpunkt, zu dem der Eintrag auf 'gespielt' sprang. Fehlt er
    (Programm spaeter gestartet), gilt die Startzeit von Serato.
    name: Funktion Eintrag -> (Interpret, Titel, Cover-Kennung), siehe songinfo.py

    Serato markiert auch, was nur kurz angespielt oder auf dem zweiten Deck vorgehoert wird.
    Darum zaehlt ein Song erst, wenn er MINDESTENS lief und der vorige vorbei ist: vom Deck
    genommen oder nach seiner Laenge zu Ende. So verraet die Liste nie den naechsten Song.
    """
    gespielt = sorted(((beobachtet.get(e.id, e.start), e.id, e)
                       for e in abend(eintraege, jetzt) if e.gespielt), key=lambda x: x[:2])
    songs = []          # [Schluessel, Song, zuletzt gestartet, Eintrag]
    frei = 0            # ab hier ist der vorige Song vorbei
    for marke, _, e in gespielt:
        if e.ende and e.ende - marke < MINDESTENS:
            continue    # nur angespielt
        info = name(e)
        schluessel = tuple(t.casefold() for t in info[:2])
        doppelt = songs and songs[-1][0] == schluessel      # direkt nacheinander zaehlt einmal
        zeit = marke if doppelt else max(marke, frei)
        if e.ende and e.ende <= zeit:
            zeit = marke
        if jetzt < max(zeit, marke + MINDESTENS):
            continue    # vorgehoert oder gerade erst gestartet
        if doppelt:
            songs[-1][2:] = [zeit, e]
        else:
            songs.append([schluessel, Song(e.id, zeit, *info), zeit, e])
        frei = zeit + (e.laenge or LAENGE_UNBEKANNT) - UEBERGANG
        if e.ende:
            frei = min(frei, e.ende)
    laufend = None
    if songs:
        _, song, zeit, e = songs[-1]
        # Bleibt ein Song nach dem Ende auf dem Deck liegen, laeuft er nicht mehr.
        if not e.ende and jetzt - zeit <= (e.laenge or LAENGE_UNBEKANNT) * 1.5 + 60:
            laufend = song
            songs.pop()
    return laufend, [s[1] for s in reversed(songs)]
