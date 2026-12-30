"""Fuer installer/pruefen.ps1: laedt den Installer von einem kleinen Server auf diesem PC und startet ihn wie nach dem Klick im Menue.

  python laptop/tests/update_probe.py <Installer> gut|falsch      falsch: Die Pruefsumme passt nicht, es darf nichts geschehen"""
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import aktualisieren

roh = open(sys.argv[1], "rb").read()
gut = sys.argv[2] == "gut"
info = json.dumps({"version": "999.0.0", "groesse": len(roh), "sha256": hashlib.sha256(roh if gut else roh + b"x").hexdigest()}).encode()


class Dienst(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        antwort = {"/latest/download/version.json": info, "/download/v999.0.0/" + aktualisieren.SETUP: roh}.get(self.path)
        self.send_response(200 if antwort else 404)
        self.send_header("Content-Length", str(len(antwort or b"")))
        self.end_headers()
        self.wfile.write(antwort or b"")


s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Dienst)
threading.Thread(target=s.serve_forever, daemon=True).start()
meldungen, codes = [], []
u = aktualisieren.Updates("0.0.1", tempfile.mkdtemp(), lambda: False, lambda: True, meldungen.append, f"http://127.0.0.1:{s.server_port}/")
echt = u._starten


def starten(datei):
    p = echt(datei)
    codes.append(p.wait(120))
    return p


u._starten = starten
u.suchen(1e9)
assert u.neu(), "kein Angebot"
u.installieren()
print("Installer beendet mit", codes, "Meldungen", meldungen)
sys.exit(0 if codes == ([0] if gut else []) and meldungen == ["update_fehler"] else 1)    # hier laeuft das Programm weiter, darum immer die Meldung
