"""Einstieg der installierten Fassung (SeratoCompanion.exe, gebaut mit installer/bauen.ps1).

  ohne Angabe     Waechter mit Symbol neben der Uhr starten, sagt kurz Bescheid
  --leise         ebenso, ohne Meldung (automatischer Start mit Windows)
  --standby       Standby-Licht sofort starten
  --beenden       alles beenden und warten, bis es zu ist (auch vor Update und Deinstallation)
  --companion     das eigentliche Programm, startet nur der Waechter
"""
import os
import subprocess
import sys
import threading
import time

import einstellungen
import orte

NAME = "Serato Companion"


def sprache(e=None):
    if e and e.sprache:
        return e.sprache
    if orte.MAC:
        import mac
        return mac.sprache()
    try:
        import ctypes
        return {0x07: "de", 0x0A: "es"}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
    except (ImportError, AttributeError):
        return "en"


def version():
    try:
        with open(os.path.join(orte.beigaben(), "version-nummer.txt"), encoding="utf-8") as f:
            return f.read().strip().lstrip("\ufeff")
    except OSError:
        return ""


def melde(was):
    if orte.MAC:
        import mac
        t = einstellungen.TEXTE[sprache(einstellungen.laden())]
        return mac.melde(t.get(was + "_mac", t[was]), NAME)
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, einstellungen.TEXTE[sprache(einstellungen.laden())][was], NAME, 0x10040)     # Info-Zeichen, im Vordergrund


def protokoll():
    return os.path.join(orte.privat(), "protokoll.txt")


def display_verbunden():
    """Steht in der letzten Zeile des Protokolls."""
    try:
        with open(protokoll(), encoding="utf-8", errors="replace") as f:
            return "Display verbunden" in f.read()[-600:].strip().rsplit("\n", 1)[-1]
    except OSError:
        return False


def companion_starten():
    import waechter
    return waechter.Programm([sys.executable, "--companion"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def companion_laufen():
    """Hat kein Fenster: Meldungen gehen ins Protokoll, nur von der letzten Sitzung."""
    os.makedirs(orte.privat(), exist_ok=True)
    sys.stdout = sys.stderr = open(protokoll(), "w", encoding="utf-8", buffering=1)
    import companion
    try:
        sys.argv[1:] = einstellungen.laden().optionen()
        companion.main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise SystemExit(1)


def oeffne(adresse):
    if orte.MAC:
        import mac
        mac.oeffne(adresse)
    else:
        os.startfile(adresse)


def playlist_seite():
    """Immer die vom Programm selbst, auch mit Board: Sie hat grosse Cover, und der PC bleibt im Heimnetz statt im WLAN des Boards."""
    import playlist_lokal
    return playlist_lokal.ADRESSE


def symbol(w):
    """Symbol neben der Uhr fuer den Waechter w"""
    import aktualisieren
    import anzeige
    import waechter

    def erlaubt():
        e = einstellungen.laden()
        return e.updates and e.internet

    updates = aktualisieren.Updates(version(), orte.privat(), waechter.laeuft, erlaubt, melde, **({"wo": aktualisieren.MAC} if orte.MAC else {})).start()

    def update():
        neu = updates.neu()                     # wird jede Sekunde gefragt: nur Rechnen, keine Datei
        return neu["version"] if neu else "", updates.laedt

    def tue(kennung):
        if kennung == einstellungen.STANDBY:
            waechter.Klingel("serato-companion-standby").klingeln()
        elif kennung == einstellungen.PLAYLIST:
            oeffne(playlist_seite())
        elif kennung == einstellungen.UPDATE and orte.MAC:
            oeffne(einstellungen.adresse(einstellungen.HILFE, sprache(einstellungen.laden())))
        elif kennung == einstellungen.ANMELDEN:
            mac.anmelden_umschalten()
        elif kennung == einstellungen.UPDATE:
            threading.Thread(target=updates.installieren, daemon=True).start()
        elif kennung == einstellungen.ENDE:
            waechter.Klingel(waechter.ENDE).klingeln()
        elif einstellungen.adresse(kennung, "de"):
            oeffne(einstellungen.adresse(kennung, sprache(einstellungen.laden())))

    def geaendert():
        w.neu_ab = time.monotonic() + 1.5       # wer mehrere Werte aendert, soll nicht jedes Mal warten

    stand = lambda: "wartet" if not w.kind else "aktiv" if display_verbunden() else "ohne"
    if orte.MAC:
        import mac
        import menueleiste
        return menueleiste.Menueleiste(stand, tue, geaendert, anzeige.ports, sprache, version(), update, mac.anmelden)
    import taskleiste
    return taskleiste.Taskleiste(stand, tue, geaendert,
                                 anzeige.ports, sprache, version(), update=update)


def main():
    import waechter
    was = sys.argv[1] if len(sys.argv) > 1 else ""
    if was == "--companion":
        return companion_laufen()
    if was == "--selbsttest":                               # fuer installer/pruefen.ps1 und pruefen_mac.sh: Was im fertigen Programm fehlen koennte
        import schrift
        import songinfo
        streifen, fehler = schrift.streifen("שלום", schrift.XL), "keine Treffer"
        netz, treffer = songinfo.Netz(), []
        for _ in range(3):                                  # der Dienst antwortet nicht immer beim ersten Mal
            try:
                treffer = treffer or list(netz.deezer("Beethoven"))
            except OSError as e:
                fehler = e
                time.sleep(3)
        if sys.stdout and not treffer:
            print("Internet:", fehler)
        if sys.stdout:                                      # unter Windows hat das Programm keine Ausgabe
            print("Schrift", streifen and len(streifen), "Internet", len(treffer), "Version", version())
        return sys.exit(0 if streifen and treffer and version() else 1)
    if was == "--standby":
        return None if waechter.Klingel("serato-companion-standby").klingeln() else melde("kein_standby")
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
    if orte.MAC:
        import menueleiste
        return menueleiste.laufen(lambda: waechter.wache(companion_starten, symbol))
    waechter.wache(companion_starten, symbol)


if __name__ == "__main__":
    main()
