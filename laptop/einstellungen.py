"""Einstellungen der installierten Fassung: optionen.txt lesen und schreiben, dazu das Menue in der Taskleiste als reine Daten.

In der Datei stehen dieselben Optionen wie hinter start.bat. Unbekanntes bleibt beim Schreiben erhalten."""
import os
import re
import shlex
from dataclasses import dataclass, field

import orte

TEXTE = {
    "de": dict(aktiv="Aktiv, Display verbunden", ohne="Aktiv, kein Display gefunden", wartet="Wartet auf Serato", internet="Titel und Cover online",
               warnung="Warnung am Trackende", ring="Jogwheels blitzen mit", pause="Standby-Licht", zeichen="C.F. REV blinkt", display="Display",
               auto="automatisch", aus="aus", sekunden="{} s", minuten="nach {} min", standby="Standby jetzt starten", sprache="Sprache",
               playlist="Playlist öffnen", suchen="Nach Updates suchen", update="Update auf {} installieren", update_da="Update {} verfügbar", laedt="Update wird geladen …",
               anmelden="Beim Anmelden starten", laeuft_mac="Serato Companion läuft jetzt im Hintergrund.\n\nDas Symbol oben rechts in der Menüleiste zeigt, ob Serato DJ Pro läuft. Ein Klick darauf öffnet die Einstellungen.",
               schon_mac="Serato Companion läuft bereits. Ein Klick auf das Symbol oben rechts in der Menüleiste öffnet die Einstellungen.",
               update_fehler="Das Update hat nicht geklappt. Die bisherige Version läuft weiter.", hilfe="Hilfe", ende="Beenden", laeuft="Serato Companion läuft jetzt im Hintergrund.\n\nDas Symbol unten rechts neben der Uhr pulsiert, sobald Serato DJ Pro läuft. "
               "Ein Klick darauf öffnet die Einstellungen. Ist es nicht zu sehen, liegt es hinter dem Pfeil ^ und lässt sich von dort neben die Uhr ziehen.",
               schon="Serato Companion läuft bereits. Ein Klick auf das Symbol unten rechts neben der Uhr öffnet die Einstellungen.",
               kein_standby="Serato läuft gerade nicht, darum gibt es kein Standby-Licht."),
    "en": dict(aktiv="Active, display connected", ohne="Active, no display found", wartet="Waiting for Serato", internet="Titles and covers online",
               warnung="End-of-track warning", ring="Platters flash too", pause="Standby light", zeichen="C.F. REV blinks", display="Display",
               auto="automatic", aus="off", sekunden="{} s", minuten="after {} min", standby="Start standby now", sprache="Language",
               playlist="Open playlist", suchen="Check for updates", update="Install update {}", update_da="Update {} available", laedt="Downloading update …",
               anmelden="Start at login", laeuft_mac="Serato Companion is now running in the background.\n\nThe icon at the top right in the menu bar shows whether Serato DJ Pro is running. Click it to open the settings.",
               schon_mac="Serato Companion is already running. Click the icon at the top right in the menu bar to open the settings.",
               update_fehler="The update did not work. The previous version keeps running.", hilfe="Help", ende="Quit", laeuft="Serato Companion is now running in the background.\n\nThe icon at the bottom right next to the clock pulses as soon as Serato DJ Pro runs. "
               "Click it to open the settings. If you cannot see it, it is behind the arrow ^ and can be dragged from there next to the clock.",
               schon="Serato Companion is already running. Click the icon at the bottom right next to the clock to open the settings.",
               kein_standby="Serato is not running, so there is no standby light."),
    "es": dict(aktiv="Activo, pantalla conectada", ohne="Activo, sin pantalla", wartet="Esperando a Serato", internet="Títulos y portadas online",
               warnung="Aviso de final de canción", ring="Los platos parpadean", pause="Luz de reposo", zeichen="C.F. REV parpadea", display="Pantalla",
               auto="automático", aus="desactivado", sekunden="{} s", minuten="tras {} min", standby="Iniciar reposo ahora", sprache="Idioma",
               playlist="Abrir playlist", suchen="Buscar actualizaciones", update="Instalar actualización {}", update_da="Actualización {} disponible", laedt="Descargando actualización …",
               anmelden="Abrir al iniciar sesión", laeuft_mac="Serato Companion funciona ahora en segundo plano.\n\nEl icono arriba a la derecha, en la barra de menús, muestra si Serato DJ Pro está en marcha. Haz clic en él para abrir los ajustes.",
               schon_mac="Serato Companion ya está en marcha. Haz clic en el icono arriba a la derecha, en la barra de menús, para abrir los ajustes.",
               update_fehler="La actualización no ha funcionado. La versión anterior sigue en marcha.", hilfe="Ayuda", ende="Cerrar", laeuft="Serato Companion funciona ahora en segundo plano.\n\nEl icono abajo a la derecha, junto al reloj, late en cuanto Serato DJ Pro está en marcha. "
               "Haz clic en él para abrir los ajustes. Si no lo ves, está detrás de la flecha ^ y se puede arrastrar desde allí junto al reloj.",
               schon="Serato Companion ya está en marcha. Haz clic en el icono abajo a la derecha, junto al reloj, para abrir los ajustes.",
               kein_standby="Serato no está en marcha, por eso no hay luz de reposo.")}
SPRACHEN = [("", None), ("de", "Deutsch"), ("en", "English"), ("es", "Español")]
WARNUNGEN, PAUSEN = [10, 15, 20, 30, 45, 60], [1, 2, 3, 5, 10, 15, 30]
SEITE = "https://h0lzh0lz.github.io/esp32-serato-companion/{}?lang={}"
# Kennungen der Menuepunkte. Zahlenwerte stecken in der Kennung selbst: 100 + Sekunden, 2000 + Minuten mal 10
ANMELDEN = 20
INTERNET, RING, ZEICHEN, STANDBY, HILFE, ENDE, PLAYLIST, UPDATE, UPDATES, SPRACHE, WARNUNG, PAUSE, DISPLAY = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 100, 2000, 60000


def zahl(x):
    return f"{x:g}"


@dataclass
class Einstellungen:
    internet: bool = True
    warnung: int = 20
    ring: bool = False
    pause: float = 3
    zeichen: bool = True
    display: str = ""
    sprache: str = ""                           # leer = wie Windows
    rest: list = field(default_factory=list)    # was das Menue nicht kennt, zum Beispiel --datenbank
    updates: bool = True                        # steht als Kommentar in der Datei, companion.py braucht es nicht

    @classmethod
    def lies(cls, text):
        e = cls()
        m = re.search(r"(?m)^#\s*sprache:\s*(de|en|es)\s*$", text)
        e.sprache = m[1] if m else ""
        e.updates = not re.search(r"(?m)^#\s*updates:\s*aus\s*$", text)
        for zeile in text.lstrip("\ufeff").splitlines():        # jede fuer sich: Ein Tippfehler verdirbt nur die eigene
            if zeile.strip() and not zeile.lstrip().startswith("#"):
                try:
                    teile = [x.strip('"') for x in shlex.split(zeile, posix=False)]
                except ValueError:              # offenes Anfuehrungszeichen
                    continue
                e._nimm((teile[0].split("=", 1) if teile[0].startswith("--") else teile[:1]) + teile[1:])
        return e

    def _nimm(self, teile):
        while teile:
            x = teile.pop(0)
            if x == "--ohne-internet":
                self.internet = False
            elif x == "--mit-ring":
                self.ring = True
            elif x == "--ohne-zeichen":
                self.zeichen = False
            elif x in ("--warnung", "--pause", "--display"):
                wert = teile.pop(0) if teile else ""
                try:
                    if x == "--warnung":
                        self.warnung = min(600, max(0, int(wert)))
                    elif x == "--pause":
                        self.pause = min(600, max(0, float(wert.replace(",", "."))))
                    else:
                        self.display = wert
                except ValueError:              # verschrieben: Standard behalten
                    pass
            else:
                self.rest.append(x)

    def optionen(self):
        """Fuer companion.py"""
        return ([] if self.internet else ["--ohne-internet"]) + ["--warnung", str(self.warnung)] + (["--mit-ring"] if self.ring else []) \
            + ["--pause", zahl(self.pause)] + ([] if self.zeichen else ["--ohne-zeichen"]) + (["--display", self.display] if self.display else []) + self.rest

    def text(self):
        zeilen, o = ["# Serato Companion: geändert über das Symbol in der Taskleiste"] + ([f"# sprache: {self.sprache}"] if self.sprache else []) + ([] if self.updates else ["# updates: aus"]), self.optionen()
        while o:
            x = o.pop(0)
            while o and not o[0].startswith("--"):
                x += f' "{o[0]}"' if re.search(r"\s", o[0]) else " " + o[0]
                o.pop(0)
            zeilen.append(x)
        return "\n".join(zeilen) + "\n"


def datei():
    return os.path.join(orte.privat(), "optionen.txt")


def laden():
    try:
        with open(datei(), encoding="utf-8", errors="replace") as f:
            return Einstellungen.lies(f.read())
    except OSError:
        return Einstellungen()


def sichern(e):
    os.makedirs(orte.privat(), exist_ok=True)
    with open(datei() + ".neu", "w", encoding="utf-8-sig") as f:
        f.write(e.text())
    os.replace(datei() + ".neu", datei())


@dataclass
class Punkt:
    text: str = ""                              # leer = Trennlinie
    id: int = 0
    haken: bool = False
    grau: bool = False
    unter: list = None


def menue(e, stand, ports, sprache, version="", update="", laedt=False, mac=False, anmelden=None):
    """stand: aktiv, ohne (Display) oder wartet. update: neuere Version, die bereitliegt.
    mac: ohne alles, was den DDJ-S1 oder die Stelle im Song braucht; das Update oeffnet dort nur die Seite. anmelden: siehe mac.py"""
    t = TEXTE[sprache]
    ports = sorted(set(ports) | ({e.display} if e.display else set()))
    wert = lambda x, form: t[form].format(zahl(x)) if x else t["aus"]
    auswahl = lambda titel, jetzt, werte, form, ab, mal: Punkt(f"{titel}: {wert(jetzt, form)}", unter=[
        Punkt(wert(x, form), ab + round(x * mal), x == jetzt) for x in [0] + sorted({*werte, *([jetzt] if jetzt else [])})])
    punkte = [
        Punkt(" ".join(filter(None, ("Serato Companion", version))), grau=True), Punkt(t[stand], grau=True), Punkt(),
        # Oben, wo es etwas auszuwaehlen gibt, darunter an und aus, dann Aktionen (Wunsch des Nutzers). So ist auch Platz fuer die Untermenues
        auswahl(t["warnung"], e.warnung, WARNUNGEN, "sekunden", WARNUNG, 1),
        auswahl(t["pause"], e.pause, PAUSEN, "minuten", PAUSE, 10),
        Punkt(f"{t['display']}: {e.display or t['auto']}", unter=[Punkt(t["auto"], DISPLAY, not e.display)]
              + [Punkt(p, DISPLAY + 1 + i, p == e.display) for i, p in enumerate(ports)])
        if e.display or len(ports) > 1 else Punkt(f"{t['display']}: {t['auto']}", grau=True),       # nichts zu waehlen
        Punkt(t["sprache"], unter=[Punkt(n or t["auto"], SPRACHE + i, k == e.sprache) for i, (k, n) in enumerate(SPRACHEN)]),
        Punkt(),
        Punkt(t["internet"], INTERNET, e.internet),
        Punkt(t["ring"], RING, e.ring, grau=not e.warnung),
        Punkt(t["zeichen"], ZEICHEN, e.zeichen),
        Punkt(t["suchen"], UPDATES, e.updates, grau=not e.internet),
        Punkt(),
        # nur solange Serato zu ist: Beim Auflegen darf nichts neu starten
        *([Punkt(t["update_da"].format(update), UPDATE)] if update and mac else []),
        *([Punkt(t["laedt"] if laedt else t["update"].format(update), UPDATE, grau=laedt or stand != "wartet")] if update and not mac else []),
        Punkt(t["standby"], STANDBY, grau=stand == "wartet"),
        Punkt(t["playlist"], PLAYLIST),         # geht auch ohne Serato, siehe playlist_lokal.Ruheseite
        Punkt(t["hilfe"], HILFE), Punkt(), Punkt(t["ende"], ENDE)]
    if mac:
        ohne = {t["ring"], t["zeichen"], t["standby"]}
        punkte = [p for p in punkte if p.text not in ohne and not p.text.startswith((t["warnung"] + ":", t["pause"] + ":"))]
        punkte.insert([p.id for p in punkte].index(UPDATES) + 1, Punkt(t["anmelden"], ANMELDEN, bool(anmelden), grau=anmelden is None))
    return punkte


def adresse(kennung, sprache):
    return SEITE.format("", sprache) if kennung == HILFE else None


def aendern(e, kennung, ports=()):
    """Setzt den gewaehlten Wert. True, wenn das Programm dafuer neu starten muss, False sonst, None: keine Einstellung."""
    vorher = e.optionen()
    ports = sorted(set(ports) | ({e.display} if e.display else set()))
    if kennung == INTERNET:
        e.internet = not e.internet
    elif kennung == RING:
        e.ring = not e.ring
    elif kennung == ZEICHEN:
        e.zeichen = not e.zeichen
    elif kennung == UPDATES:
        e.updates = not e.updates
    elif SPRACHE <= kennung < SPRACHE + len(SPRACHEN):
        e.sprache = SPRACHEN[kennung - SPRACHE][0]
    elif WARNUNG <= kennung <= WARNUNG + 600:
        e.warnung = kennung - WARNUNG
    elif PAUSE <= kennung <= PAUSE + 6000:
        e.pause = (kennung - PAUSE) / 10
    elif DISPLAY <= kennung <= DISPLAY + len(ports):
        e.display = ([""] + ports)[kennung - DISPLAY]
    else:
        return None
    return e.optionen() != vorher
