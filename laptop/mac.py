"""Was es nur auf dem Mac gibt: Prozesse nachsehen, Anmeldeobjekt, Meldungen, Adressen oeffnen."""
import ctypes
import os
import plistlib
import subprocess
import sys

ANMELDEN = os.path.expanduser("~/Library/LaunchAgents/io.github.h0lzh0lz.serato-companion.plist")
_c = ctypes.CDLL(None)


def laeuft(name):
    """Laeuft ein Programm mit genau diesem Namen? Fragt den Kern direkt, ohne dafuer ein Programm zu starten."""
    pids = (ctypes.c_int * 8192)()
    n, puffer = _c.proc_listallpids(pids, ctypes.sizeof(pids)), ctypes.create_string_buffer(256)
    for pid in pids[:max(0, n)]:
        if _c.proc_name(pid, puffer, 256) > 0 and puffer.value.decode("utf-8", "replace").lower() == name:
            return True
    return False


def usb_anschluesse():
    """Anschluesse von Boards mit USB von Espressif (VID 303A), zum Beispiel /dev/cu.usbmodem1101"""
    gefunden = set()

    def suche(k):
        if "IOCalloutDevice" in k:
            gefunden.add(k["IOCalloutDevice"])
        for x in k.get("IORegistryEntryChildren", ()):
            suche(x)

    def geraete(k):
        if k.get("idVendor") == 0x303A:
            suche(k)
        else:
            for x in k.get("IORegistryEntryChildren", ()):
                geraete(x)
    roh = subprocess.run(["/usr/sbin/ioreg", "-a", "-l", "-r", "-c", "IOUSBHostDevice"], capture_output=True, timeout=10).stdout
    for k in plistlib.loads(roh) if roh.strip() else ():
        geraete(k)
    return gefunden


def oeffne(adresse):
    subprocess.Popen(["/usr/bin/open", adresse], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def melde(text, titel):
    subprocess.run(["/usr/bin/osascript", "-e", "on run a", "-e",
                    'display dialog (item 1 of a) with title (item 2 of a) buttons {"OK"} default button 1 with icon note', "-e", "end run", text, titel],
                   capture_output=True)


def sprache():
    try:
        from Foundation import NSLocale
        return {"de": "de", "es": "es"}.get(str(NSLocale.preferredLanguages()[0])[:2], "en")
    except (ImportError, IndexError):
        return "en"


def anmelden():
    """Startet das Programm mit der Anmeldung? None: geht hier nicht, weil macOS es noch aus einem Zwischenordner startet."""
    return None if "/AppTranslocation/" in sys.executable or sys.executable.startswith("/Volumes/") else os.path.exists(ANMELDEN)


def anmelden_umschalten():
    if os.path.exists(ANMELDEN):
        os.remove(ANMELDEN)
    elif anmelden() is not None:
        os.makedirs(os.path.dirname(ANMELDEN), exist_ok=True)
        with open(ANMELDEN, "wb") as f:
            plistlib.dump({"Label": "io.github.h0lzh0lz.serato-companion", "ProgramArguments": [sys.executable, "--leise"],
                           "RunAtLoad": True, "ProcessType": "Interactive"}, f)
