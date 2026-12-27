"""Zwei getrennte Webserver: Gaeste (WLAN, nur lesen) und PC (nur 127.0.0.1, darf ausblenden)."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


def _datei(name):
    with open(os.path.join(WEB, name), "rb") as f:
        return f.read()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"   # unter Windows koennten sonst zwei Programme denselben Port nehmen

    def handle_error(self, request, client_address):
        pass    # abgebrochene Verbindungen sind bei Handys normal


class _Basis(BaseHTTPRequestHandler):
    timeout = 10
    server_version = "SeratoCompanion"
    sys_version = ""

    def log_message(self, *a):
        pass

    def antwort(self, code, inhalt=b"", typ="text/plain; charset=utf-8", cache="no-store"):
        if isinstance(inhalt, str):
            inhalt = inhalt.encode("utf-8")
        self.send_response(code)
        for k, v in (("Content-Type", typ), ("Content-Length", str(len(inhalt))), ("Cache-Control", cache),
                     ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                     ("Referrer-Policy", "no-referrer"),
                     ("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                                 "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(inhalt)

    def json(self, daten, code=200):
        self.antwort(code, json.dumps(daten, ensure_ascii=False), "application/json; charset=utf-8")

    def gemeinsam(self, pfad, seite):
        if pfad == "/":
            self.antwort(200, _datei(seite), "text/html; charset=utf-8")
        elif pfad == "/font.woff2":
            self.antwort(200, _datei("font.woff2"), "font/woff2", "max-age=86400")
        elif pfad == "/qr.svg":
            self.antwort(200, self.server.companion.qr, "image/svg+xml")
        else:
            self.antwort(404, "Nicht gefunden")


class GaesteHandler(_Basis):
    """Kennt nur GET. Alles andere beantwortet BaseHTTPRequestHandler mit 501."""

    def do_GET(self):
        pfad = self.path.split("?")[0]
        if pfad == "/api/liste":
            self.json(self.server.companion.fuer_gaeste())
        else:
            self.gemeinsam(pfad, "gaeste.html")


class PcHandler(_Basis):
    def _erlaubt(self):
        # Fremde Webseiten im selben Browser duerfen hier nichts lesen oder ausloesen.
        port = self.server.server_address[1]
        hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
        herkunft = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            herkunft is None or herkunft in [f"http://{h}" for h in hosts])

    def do_GET(self):
        if not self._erlaubt():
            return self.antwort(403, "Verboten")
        pfad = self.path.split("?")[0]
        if pfad == "/api/liste":
            self.json(self.server.companion.fuer_pc())
        else:
            self.gemeinsam(pfad, "pc.html")

    def do_POST(self):
        if not self._erlaubt() or self.headers.get("Content-Type") != "application/json":
            return self.antwort(403, "Verboten")
        if self.path != "/api/ausblenden":
            return self.antwort(404, "Nicht gefunden")
        try:
            laenge = int(self.headers.get("Content-Length", 0))
            if not 0 < laenge <= 1000:
                raise ValueError
            d = json.loads(self.rfile.read(laenge))
            if type(d["id"]) is not int or type(d["aus"]) is not bool:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.antwort(400, "Ungueltig")
        self.server.companion.ausblenden(d["id"], d["aus"])
        self.json({"ok": True})


def starte(companion, adresse, port, handler):
    s = Server((adresse, port), handler)
    s.companion = companion
    return s
