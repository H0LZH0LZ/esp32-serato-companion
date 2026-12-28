"""Macht aus Verlaufseintraegen die Playlist. Reine Logik, ohne Dateien und Netz."""
from dataclasses import dataclass

PAUSE_NEUER_ABEND = 4 * 3600    # so lange nichts geladen: neuer Abend
ALT = 12 * 3600                 # danach verschwindet der letzte Abend
LAENGE_UNBEKANNT = 4 * 60
MINDESTENS = 60                 # kuerzer gelaufen gilt als angespielt
UEBERGANG = 30                  # so lange vor dem Ende darf der naechste uebernehmen
ALLEIN = 5                      # laeuft sonst nichts, gilt ein Song schon nach so vielen Sekunden
NACHKLANG = 30                  # so lange bleibt ein verstummter Song stehen, sonst erschiene bei jedem Wechsel kurz "nichts laeuft" (Wunsch des Nutzers)
ABLOESUNG = NACHKLANG + 15      # ... und so lange, wenn schon ein neuer laeuft und gleich uebernimmt. Laenger, damit dazwischen keine Luecke bleibt


@dataclass
class Gehoert:
    """Was das Programm selbst beobachtet hat, siehe hoeren.py. Zeiten in Unixsekunden."""
    beginn: float
    zuletzt: float
    sekunden: float = 0         # so lange war der Song zu hoeren
    allein: float = 0           # davon ohne einen zweiten Song daneben
    stumm: float = 0            # so lange lief er nur bei geschlossenem Fader
    jetzt: bool = False
    frueher: float = 0          # Beginn vor einer laengeren Pause, danach zaehlt der Song als neu gestartet
    ort: float = -1             # Stelle im Song in Sekunden, -1 = unbekannt ...
    um: float = 0               # ... und wann sie galt
    mitten: bool = False        # lief beim Programmstart schon: Der echte Beginn liegt davor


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


def bilde(eintraege, beobachtet, name, jetzt, gehoert={}):
    """(laufend oder None, gespielte Songs, neueste zuerst).

    beobachtet: id -> Zeitpunkt, zu dem der Eintrag auf 'gespielt' sprang. Fehlt er
    (Programm spaeter gestartet), gilt die Startzeit von Serato.
    name: Funktion Eintrag -> (Interpret, Titel, Cover-Kennung), siehe songinfo.py

    Serato markiert auch, was nur kurz angespielt oder auf dem zweiten Deck vorgehoert wird.
    Darum zaehlt ein Song erst, wenn er MINDESTENS lief und der vorige vorbei ist: vom Deck
    genommen oder nach seiner Laenge zu Ende. So verraet die Liste nie den naechsten Song.

    gehoert: id -> Gehoert. Serato vergisst die Markierung manchmal ganz, darum zaehlt vor allem, was das
    Programm selbst gehoert hat. Dann ist ein Song vorbei, sobald er verstummt (Pause, Ende oder Fader zu).
    """
    def genug(e):
        g = gehoert.get(e.id)
        return bool(g) and (g.sekunden >= MINDESTENS or g.jetzt and g.allein >= ALLEIN)

    # von Anfang an beobachtet und zu kurz oder nur stumm gelaufen: Seratos Markierung zaehlt dann nicht
    nur_angespielt = lambda e: e.id in gehoert and not gehoert[e.id].mitten
    seit = lambda e: gehoert[e.id].beginn if genug(e) and not gehoert[e.id].mitten else beobachtet.get(e.id, e.start)
    gespielt = sorted(((seit(e), e.id, e)
                       for e in abend(eintraege, jetzt) if genug(e) or e.gespielt and not nur_angespielt(e)), key=lambda x: x[:2])
    songs = []          # [Schluessel, Song, zuletzt gestartet, Eintrag]
    nebenher = []       # lief ganz neben einem anderen Song und war vor ihm zu Ende: zaehlt, loest ihn aber nicht ab
    frei = 0            # ab hier ist der vorige Song vorbei
    for marke, _, e in gespielt:
        g = gehoert[e.id] if genug(e) else None
        if not g and e.ende and e.ende - marke < MINDESTENS:
            continue    # nur angespielt
        info = name(e)
        schluessel = tuple(t.casefold() for t in info[:2])
        doppelt = songs and songs[-1][0] == schluessel      # direkt nacheinander zaehlt einmal
        if g and not g.jetzt and not doppelt and songs and songs[-1][3].id in gehoert and g.zuletzt < frei:
            nebenher.append(Song(e.id, marke, *info))
            continue
        zeit = marke if doppelt else max(marke, frei)
        if e.ende and e.ende <= zeit:
            zeit = marke
        if g and g.frueher and jetzt < zeit:
            nebenher.append(Song(e.id, g.frueher, *info))       # laeuft noch einmal neben einem anderen: bleibt in der Liste
            continue
        if jetzt < (zeit if g else max(zeit, marke + MINDESTENS)):
            continue    # vorgehoert oder gerade erst gestartet
        if doppelt:
            if marke - songs[-1][2] > (e.laenge or LAENGE_UNBEKANNT):       # spaeter noch einmal gespielt: neueste Zeit
                songs[-1][1] = Song(e.id, marke if g else zeit, *info)
            songs[-1][2:] = [zeit, e]
        else:
            songs.append([schluessel, Song(e.id, marke if g else zeit, *info), zeit, e])     # gezeigt wird der echte Beginn
        frei = zeit + (e.laenge or LAENGE_UNBEKANNT) - UEBERGANG
        if e.ende:
            frei = min(frei, e.ende)
        if g:
            frei = float("inf") if g.jetzt else g.zuletzt
    laufend = None
    if songs:
        _, song, zeit, e = songs[-1]
        # Bleibt ein Song nach dem Ende auf dem Deck liegen, laeuft er nicht mehr.
        if genug(e):
            still = jetzt - gehoert[e.id].zuletzt
            laeuft = gehoert[e.id].jetzt or still < (ABLOESUNG if any(g.jetzt for g in gehoert.values()) else NACHKLANG)
        else:
            laeuft = not e.ende and jetzt - zeit <= (e.laenge or LAENGE_UNBEKANNT) * 1.5 + 60
        if laeuft:
            laufend = song
            songs.pop()
    return laufend, sorted([s[1] for s in reversed(songs)] + nebenher, key=lambda s: -s.zeit)
