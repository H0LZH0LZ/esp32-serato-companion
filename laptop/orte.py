"""Wo das Programm seine eigenen Daten ablegt (Titel, Cover, Protokoll)."""
import os
import sys

INSTALLIERT = bool(getattr(sys, "frozen", False))           # als EXE installiert, nicht mit Python gestartet


def privat():
    if INSTALLIERT:                                         # bleibt bei einem Update erhalten
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Serato Companion")
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "privat")      # von Git ausgenommen


def beigaben():
    """Mitgelieferte Dateien, zum Beispiel die Symbole der Taskleiste."""
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
