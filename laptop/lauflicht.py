"""Lauflicht fuer den Pioneer DDJ-S1: die Startanimation des Geraets, hin und wieder zurueck.

Die Zeiten sind Bild fuer Bild aus einem Video der echten Animation abgelesen (2026-12-27, 30 Bilder je
Sekunde): Jedes Licht hat seinen Moment. Auf dem Rueckweg laeuft alles rueckwaerts. Die Befehle stehen
in docs/DDJ-S1-Signale.md.

Reine Logik: bild(t) sagt, welches Licht zum Zeitpunkt t an ist.
"""
# Linkes Deck: Nummer (90): an, aus in Sekunden. Die Hot Cues fuellen sich von oben nach unten.
_LINKS = {0x2A: (0.00, 0.54), 0x2B: (0.04, 0.54), 0x2C: (0.08, 0.54), 0x2D: (0.14, 0.54), 0x2E: (0.18, 0.54), 0x2F: (0.24, 0.54),
          0x0C: (0.28, 0.54), 0x0B: (0.34, 0.54), 0x38: (0.38, 0.58), 0x10: (0.41, 0.68), 0x11: (0.51, 0.78), 0x12: (0.66, 0.91),
          0x40: (1.04, 1.24), 0x1B: (1.02, 1.22), 0x1C: (1.06, 1.24), 0x1D: (1.06, 1.24), 0x35: (1.08, 1.24), 0x1A: (1.08, 1.24)}
# Rechtes Deck: 1,30 s spaeter, nur gehen die Hot Cues dort alle auf einmal an
_VERSATZ = 1.30
_GEMEINSAM = {n: (1.61, 1.84) for n in (0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x0C, 0x0B)}
PLAN = {(0x90, n): z for n, z in _LINKS.items()}
PLAN.update({(0x91, n): _GEMEINSAM.get(n, (a + _VERSATZ, b + _VERSATZ)) for n, (a, b) in _LINKS.items()})
PLAN.update({
    (0x90, 0x3D): (1.04, 1.24), (0x94, 0x45): (1.08, 1.31), (0x92, 0x40): (1.14, 1.35), (0x94, 0x46): (1.20, 1.41),     # LOAD A, CRATES, FX1, FILES
    (0x94, 0x54): (1.24, 1.44), (0xB4, 0x69): (1.31, 1.48), (0x94, 0x43): (1.34, 1.54), (0x94, 0x66): (1.34, 1.54),     # CUE A, Pegel A, AREA MOVE, C.F. REV
    (0xB4, 0x6B): (1.38, 1.60), (0x94, 0x55): (1.42, 1.64), (0x94, 0x47): (1.48, 1.68), (0x93, 0x40): (1.54, 1.74),     # Pegel B, CUE B, BROWSE, FX2
    (0x94, 0x48): (1.58, 1.78), (0x91, 0x3D): (1.61, 1.81)})                                                            # PREPARE, LOAD B
MASTER = None                   # mittlere Pegelspalte: (Status, Nummer), sobald bekannt
FLAECHEN = {0: 0.41, 1: 1.71}   # Streifen und Ringe: hier beginnt das Licht links in der Flaeche ...
QUER, NACH = 0.42, 0.25         # ... so lange braucht es bis rechts, so lange leuchtet jede Stelle nach
WEG = 2.54                      # ein Weg
SCHLUSS = (2.70, 3.22)          # danach leuchten beide Streifen und Ringe gemeinsam
RUNDE = 3.40
STUFEN = 10                     # Streifen der Nadelsuche
STANDBY = 0.64                  # Tempo gegenueber dem Original, vom Nutzer gewaehlt
# Am Video ausgemessen (2026-12-27):
#   Ring am Jogwheel (39): 0 dunkel, 1 bis 48 ganzer Ring mit einer wandernden Luecke, ab 49 vier stehende Boegen
#   Streifen (0A): 0 bis 10 von links gefuellt, 11 bis 20 von rechts, 21 bis 30 ein einzelner Punkt
RING_GANZ = RING_BOEGEN = 127


class Lauflicht:
    def __init__(self, tempo=STANDBY):
        self.tempo, self.jetzt = tempo, {}          # tempo 1 = Original; jetzt = was gerade leuchtet

    def bild(self, t):
        weg, t = divmod(t * self.tempo, RUNDE)
        if t >= WEG:
            an = dict.fromkeys(PLAN, 0)
            hell = SCHLUSS[0] <= t < SCHLUSS[1]
            for d in (0, 1):
                an[0xB0 | d, 0x0A], an[0xB0 | d, 0x39] = 10 * hell, RING_GANZ * hell
            if MASTER:
                an[MASTER] = 0
            return an
        if weg % 2:
            t = WEG - t                             # zurueck: alles rueckwaerts
        an = {k: 127 if a <= t < b else 0 for k, (a, b) in PLAN.items()}
        if MASTER:
            an[MASTER] = 127 if 1.32 <= t < 1.54 else 0
        for d, ab in FLAECHEN.items():
            da = ab <= t < ab + QUER + NACH
            an[0xB0 | d, 0x0A] = 21 + min(9, int((t - ab) / (QUER + NACH) * 10)) if da else 0   # der Punkt wandert mit
            an[0xB0 | d, 0x39] = RING_GANZ if da else 0
        return an

    def aenderungen(self, t):
        """Nur was sich seit dem letzten Mal geaendert hat: [(Status, Nummer, Wert)]."""
        neu = self.bild(t)
        diff = [(s, n, w) for (s, n), w in neu.items() if self.jetzt.get((s, n)) != w]
        self.jetzt = neu
        return diff


class Standby(Lauflicht):
    """Ruhiges Licht fuer Pausen: fliesst spiegelbildlich vom Mixer nach aussen und verlischt in derselben Richtung.

    Ein Streifen, der sich von links fuellt, saehe wie ein Songfortschritt aus, eine wandernde Luecke im Ring
    (1 bis 48) wie ein laufender Song. Beides kommt darum nicht vor (Hinweise des Nutzers). Das Geraet kennt nur
    an und aus; weiches Ueberblenden durch schnelles Schalten flackert sichtbar.
    """

    FUELLEN, HALTEN, LEEREN, DUNKEL = 2.4, 2.0, 2.4, 1.6       # Sekunden
    NACH_INNEN = False
    PAARE = ((0x2C,), (0x2B, 0x2D), (0x2A, 0x2E))               # Hot Cue 3, dann 2 und 4, dann 1 und 5

    def __init__(self, tempo=1.0):
        super().__init__(tempo)

    def stand(self, t):
        """(von, bis) in 0..1: Welcher Teil des Wegs leuchtet gerade?"""
        t = t * self.tempo % (self.FUELLEN + self.HALTEN + self.LEEREN + self.DUNKEL)
        if t < self.FUELLEN:
            return 0.0, t / self.FUELLEN
        return min(1.0, max(0.0, (t - self.FUELLEN - self.HALTEN) / self.LEEREN)), 1.0

    def bild(self, t):
        an, (von, bis) = dict.fromkeys(PLAN, 0), self.stand(t)
        paare = self.PAARE[::-1] if self.NACH_INNEN else self.PAARE
        for i, paar in enumerate(paare):
            mitte = (i + 0.5) / len(paare)
            for d in (0, 1):
                for n in paar:
                    an[0x90 | d, n] = 127 if von <= mitte < bis else 0
        fuellt = von == 0
        stufe = round((bis if fuellt else 1 - von) * 10)
        for d in (0, 1):
            # Links kommt das Licht von rechts (vom Mixer), rechts von links; beim Verloeschen bleibt der Rest aussen stehen
            von_rechts = (d == 0) == fuellt
            if self.NACH_INNEN:
                von_rechts = not von_rechts
            an[0xB0 | d, 0x0A] = 0 if not stufe else 21 - stufe if von_rechts else stufe
            an[0xB0 | d, 0x39] = RING_BOEGEN
        return an


class StandbyInnen(Standby):
    """Wie Standby, aber von aussen zum Mixer hin."""
    NACH_INNEN = True


class StandbyWelle(Lauflicht):
    """Die Startanimation hin, eine Pause mit stehenden Boegen, dann zurueck."""

    PAUSE = 5.0

    def bild(self, t):
        weg, t = divmod(t, WEG / self.tempo + self.PAUSE)
        if t * self.tempo >= WEG:
            an = dict.fromkeys(PLAN, 0)
            an.update({(0xB0 | d, n): w for d in (0, 1) for n, w in ((0x0A, 0), (0x39, RING_BOEGEN))})
            return an
        return super().bild(t + weg % 2 * RUNDE / self.tempo)


class Pause:
    """Wann laeuft das Lauflicht? Nach einigen Minuten ohne Song und ohne Beruehrung des Controllers."""

    def __init__(self, minuten):
        self.warten, self.seit = minuten * 60, None

    def zeigen(self, t, spielt, beruehrt):
        if not self.warten or spielt:
            self.seit = t
            return False
        self.seit = max(t if self.seit is None else self.seit, beruehrt)
        return t - self.seit >= self.warten
