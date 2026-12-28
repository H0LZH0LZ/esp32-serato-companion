"""Die Playlist-Seite vom PC, falls kein Board da ist: dieselbe Seite wie am Handy (web/playlist.html), dieselbe Schnittstelle.

Nur auf diesem PC erreichbar (127.0.0.1), nicht im WLAN. Laeuft im Programm mit und kostet nur Zeit, solange die Seite offen ist."""
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import orte

PORT = 8322
ADRESSE = f"http://127.0.0.1:{PORT}/"
WEB = os.path.join(orte.beigaben(), "web") if orte.INSTALLIERT else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
DATEIEN = {"/": ("playlist.html", "text/html; charset=utf-8"), "/font.woff2": ("font.woff2", "font/woff2"), "/icon.png": ("icon.png", "image/png"),
           "/board.js": ("board.js", "text/javascript"), "/display.wasm": ("display.wasm", "application/wasm"),
           "/playlist.webmanifest": ("playlist.webmanifest", "application/manifest+json")}


def stelle_json(s):
    """(Sekunden, Laenge, laeuft) wie von Companion.stelle, oder None"""
    return json.dumps(s and {"ort": round(s[0] * 1000), "laenge": round(s[1] * 1000), "laeuft": bool(s[2])}).encode()


def dienst(liste, bild, port=PORT, stelle=lambda: None, gross=None):
    """liste() wie Companion.fuer_gaeste, bild(kennung) liefert ein JPEG oder None, stelle() wie Companion.stelle.
    gross(kennung): grosse Fassung des Covers. Die Seite fragt nur danach, wenn die Liste sie ankuendigt; das Board hat keine."""
    favoriten = [b""]                           # am Board je Handy, hier gibt es nur einen Browser; er merkt sie sich auch selbst

    class Antwort(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60

        def log_message(self, *a):
            pass

        def _sende(self, roh=b"", art="text/plain", code=200):
            self.send_response(code)
            for k, v in (("Content-Type", art), ("Content-Length", str(len(roh))), ("Cache-Control", "no-store")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(roh)

        def _fremd(self):
            """Andere Webseiten im Browser duerfen hier nicht mitlesen."""
            erlaubt = {f"{h}:{self.server.server_port}" for h in ("127.0.0.1", "localhost")}
            herkunft = self.headers.get("Origin")
            if self.headers.get("Host") in erlaubt and (not herkunft or herkunft.split("//")[-1] in erlaubt):
                return False
            self.close_connection = True
            self._sende(code=403)
            return True

        def do_GET(self):
            if self._fremd():
                return
            pfad = self.path.split("?")[0]
            cover = re.fullmatch(r"/cover/([0-9a-f]{8})(-gross)?\.jpg", pfad)
            if pfad in DATEIEN:
                name, art = DATEIEN[pfad]
                with open(os.path.join(WEB, name), "rb") as f:
                    self._sende(f.read(), art)
            elif pfad == "/api/liste":
                self._sende(json.dumps({**liste(), "gross": bool(gross)}, ensure_ascii=False).encode(), "application/json")
            elif pfad == "/api/stelle":
                self._sende(stelle_json(stelle()), "application/json")
            elif pfad == "/api/favoriten":
                self._sende(favoriten[0], "application/json", 200 if favoriten[0] else 204)
            else:
                jpeg = cover and ((gross(cover[1]) if gross else None) if cover[2] else bild(cover[1]))
                self._sende(jpeg or b"", "image/jpeg" if jpeg else "text/plain", 200 if jpeg else 404)

        def do_POST(self):
            if self._fremd():
                return
            roh = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 24001))
            gut = self.path == "/api/favoriten" and len(roh) <= 24000 and roh[:1] == b"["
            if gut:
                favoriten[0] = b"" if roh == b"[]" else roh
            else:
                self.close_connection = True
            self._sende(code=204 if gut else 400)

    class Server(ThreadingHTTPServer):
        allow_reuse_address = os.name != "nt"   # unter Windows liefen sonst zwei auf demselben Anschluss
        daemon_threads = True

        def handle_error(self, *a):             # Browser hat mittendrin zugemacht
            pass

    return Server(("127.0.0.1", port), Antwort)


def starten(liste, bild, stelle=lambda: None, gross=None):
    """None, wenn der Anschluss belegt ist: Alles andere geht dann trotzdem."""
    try:
        s = dienst(liste, bild, stelle=stelle, gross=gross)
    except OSError:
        return None
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
