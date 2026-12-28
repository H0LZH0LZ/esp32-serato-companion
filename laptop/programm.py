"""Einstieg der installierten Fassung (SeratoCompanion.exe, gebaut mit installer/bauen.ps1).

  ohne Angabe     Waechter im Hintergrund starten, sagt kurz Bescheid
  --leise         ebenso, ohne Meldung (automatischer Start mit Windows)
  --standby       Standby-Licht sofort starten
  --optionen      optionen.txt im Editor oeffnen
  --beenden       alles beenden und warten, bis es zu ist (auch vor Update und Deinstallation)
  --companion     das eigentliche Programm, startet nur der Waechter
"""
import os
import shlex
import subprocess
import sys
import time

import orte

NAME = "Serato Companion"
TEXTE = {
    "de": {"laeuft": "Serato Companion läuft jetzt unsichtbar im Hintergrund.\n\nSobald Serato DJ Pro läuft, schickt es die Songs an das Display.",
           "schon": "Serato Companion läuft bereits im Hintergrund.",
           "aus": "Serato läuft gerade nicht, darum gibt es kein Standby-Licht.",
           "optionen": "# Optionen für Serato Companion. Gewünschte Zeile ohne das # davor schreiben und speichern.\n# Sie gelten, sobald Serato das nächste Mal startet.\n\n"
                       "# Titel nicht mit dem Internet abgleichen, keine Cover holen:\n#--ohne-internet\n\n# Warnung so viele Sekunden vor dem Trackende, 0 = aus:\n#--warnung 20\n\n"
                       "# Standby-Licht nach so vielen Minuten ohne Song, 0 = aus:\n#--pause 3\n\n# Am Trackende blitzen auch die Jogwheels:\n#--mit-ring\n\n"
                       "# C.F. REV nicht als Lebenszeichen blinken lassen:\n#--ohne-zeichen\n\n# Anschluss des Displays selbst angeben:\n#--display COM9\n"},
    "en": {"laeuft": "Serato Companion is now running invisibly in the background.\n\nAs soon as Serato DJ Pro runs, it sends the tracks to the display.",
           "schon": "Serato Companion is already running in the background.",
           "aus": "Serato is not running, so there is no standby light.",
           "optionen": "# Options for Serato Companion. Remove the # in front of a line you want and save.\n# They apply the next time Serato starts.\n\n"
                       "# Do not check titles on the internet, do not fetch covers:\n#--ohne-internet\n\n# Warning this many seconds before the end of a track, 0 = off:\n#--warnung 20\n\n"
                       "# Standby light after this many minutes without a track, 0 = off:\n#--pause 3\n\n# The platters flash too at the end of a track:\n#--mit-ring\n\n"
                       "# Do not blink C.F. REV as a sign of life:\n#--ohne-zeichen\n\n# Choose the port of the display yourself:\n#--display COM9\n"},
    "es": {"laeuft": "Serato Companion funciona ahora en segundo plano, sin ventana.\n\nEn cuanto Serato DJ Pro esté en marcha, enviará las canciones a la pantalla.",
           "schon": "Serato Companion ya está funcionando en segundo plano.",
           "aus": "Serato no está en marcha, por eso no hay luz de reposo.",
           "optionen": "# Opciones de Serato Companion. Quita el # delante de la línea que quieras y guarda.\n# Se aplican la próxima vez que arranque Serato.\n\n"
                       "# No comparar títulos en internet ni buscar portadas:\n#--ohne-internet\n\n# Aviso tantos segundos antes del final de la canción, 0 = desactivado:\n#--warnung 20\n\n"
                       "# Luz de reposo tras tantos minutos sin canción, 0 = desactivada:\n#--pause 3\n\n# Al final de la canción parpadean también los platos:\n#--mit-ring\n\n"
                       "# C.F. REV no parpadea como señal de vida:\n#--ohne-zeichen\n\n# Indicar el puerto de la pantalla:\n#--display COM9\n"}}


def optionen(text):
    """optionen.txt -> Liste fuer companion.py. Zeilen mit # zaehlen nicht."""
    return [x.strip('"') for z in text.lstrip("\ufeff").splitlines() if z.strip() and not z.lstrip().startswith("#")
            for x in shlex.split(z, posix=False)]


def sprache():
    try:
        import ctypes
        return {0x07: "de", 0x0A: "es"}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
    except (ImportError, AttributeError):
        return "en"


def text(was):
    return TEXTE[sprache()][was]


def melde(was):
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, text(was), NAME, 0x10040)        # Info-Zeichen, im Vordergrund


def optionendatei():
    pfad = os.path.join(orte.privat(), "optionen.txt")
    if not os.path.exists(pfad):
        os.makedirs(orte.privat(), exist_ok=True)
        with open(pfad, "w", encoding="utf-8-sig") as f:    # mit Kennung, damit der Editor Umlaute richtig zeigt
            f.write(text("optionen"))
    return pfad


def companion_starten():
    import waechter
    return waechter.Programm([sys.executable, "--companion"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def companion_laufen():
    """Hat kein Fenster: Meldungen gehen ins Protokoll, nur von der letzten Sitzung."""
    os.makedirs(orte.privat(), exist_ok=True)
    sys.stdout = sys.stderr = open(os.path.join(orte.privat(), "protokoll.txt"), "w", encoding="utf-8", buffering=1)
    import companion
    try:
        with open(optionendatei(), encoding="utf-8") as f:
            sys.argv[1:] = optionen(f.read())
        companion.main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)


def main():
    import waechter
    was = sys.argv[1] if len(sys.argv) > 1 else ""
    if was == "--companion":
        return companion_laufen()
    if was == "--optionen":
        return os.startfile(optionendatei())
    if was == "--standby":
        return None if waechter.Klingel("serato-companion-standby").klingeln() else melde("aus")
    if was == "--beenden":
        if not waechter.Klingel(waechter.ENDE).klingeln():  # kein Waechter: vielleicht laeuft das Programm allein
            waechter.Klingel("serato-companion-ende").klingeln()
        ende = time.monotonic() + 25
        while time.monotonic() < ende and (waechter.gibt_es(waechter.NAME) or waechter.gibt_es("serato-companion")):
            time.sleep(0.2)
        return None
    if waechter.gibt_es(waechter.NAME):
        return None if was == "--leise" else melde("schon")
    if was != "--leise":                                    # der Waechter laeuft weiter, waehrend die Meldung offen ist
        subprocess.Popen([sys.executable, "--leise"])
        return melde("laeuft")
    optionendatei()
    waechter.wache(companion_starten)


if __name__ == "__main__":
    main()
