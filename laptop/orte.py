"""Wo das Programm seine eigenen Daten ablegt (Titel, Cover, Protokoll)."""
import os
import sys

INSTALLIERT = bool(getattr(sys, "frozen", False))           # als EXE installiert, nicht mit Python gestartet


MAC = sys.platform == "darwin"


def privat():
    if INSTALLIERT and MAC:
        return os.path.expanduser("~/Library/Application Support/Serato Companion")
    if INSTALLIERT:                                         # bleibt bei einem Update erhalten
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Serato Companion")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "privat")      # von Git ausgenommen


def zertifikate():
    """Geprueft wird immer. Im Mac-Programm kennt Python aber keine Zertifikate, dort gelten die von macOS."""
    import ssl
    tls = ssl.create_default_context()
    if MAC and not tls.get_ca_certs() and os.path.exists("/etc/ssl/cert.pem"):
        tls.load_verify_locations("/etc/ssl/cert.pem")
    return tls


def beigaben():
    """Mitgelieferte Dateien, zum Beispiel die Symbole der Taskleiste."""
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
