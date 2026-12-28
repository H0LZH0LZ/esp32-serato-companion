#!/usr/bin/env python3
"""Erneuert docs/img/playlist-handy.jpg und playlist-tv.jpg aus der Demo (nur erfundene Songs). Braucht nur Chrome, keine Zusatzpakete.

  python tools/make_page_images.py        nach sichtbaren Aenderungen an web/playlist.html
"""
import base64
import functools
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHROME = next((c for c in (os.environ.get("CHROME"), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           shutil.which("google-chrome"), shutil.which("chromium")) if c and os.path.exists(c)), None)


class Tab:
    """Kleinster WebSocket-Client fuer das DevTools-Protokoll"""

    def __init__(self, url):
        ort, pfad = url.split("//")[1].split("/", 1)
        self.s = socket.create_connection((ort.split(":")[0], int(ort.split(":")[1])), 20)
        self.s.sendall(f"GET /{pfad} HTTP/1.1\r\nHost: {ort}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        kopf = b""
        while not kopf.endswith(b"\r\n\r\n"):
            kopf += self.s.recv(1)
        self.n = 0

    def _lies(self, n):
        roh = b""
        while len(roh) < n:
            roh += self.s.recv(n - len(roh)) or sys.exit("Chrome ist weg")
        return roh

    def __call__(self, methode, **werte):
        self.n += 1
        roh, maske = json.dumps({"id": self.n, "method": methode, "params": werte}).encode(), os.urandom(4)
        self.s.sendall(b"\x81" + (bytes([128 | len(roh)]) if len(roh) < 126 else b"\xfe" + struct.pack(">H", len(roh))) + maske
                       + bytes(b ^ maske[i % 4] for i, b in enumerate(roh)))
        while True:
            text, ende = b"", False
            while not ende:
                a, b = self._lies(2)
                n = b & 127
                n = struct.unpack(">H", self._lies(2))[0] if n == 126 else struct.unpack(">Q", self._lies(8))[0] if n == 127 else n
                text, ende = text + self._lies(n), a & 128
            antwort = json.loads(text)
            if antwort.get("id") == self.n:
                return antwort["result"] if "result" in antwort else sys.exit(str(antwort))


def main():
    if not CHROME:
        sys.exit("Chrome nicht gefunden, Pfad in der Umgebungsvariable CHROME angeben")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        subprocess.run([sys.executable, ROOT / "tools/gen_pages.py", Path(tmp) / "site", ROOT / "web/display.wasm"], check=True, cwd=ROOT)

        class Leise(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Leise, directory=str(Path(tmp) / "site")))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chrome = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={tmp}/profil", "--no-first-run", "about:blank"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            datei = Path(tmp) / "profil/DevToolsActivePort"
            for _ in range(100):
                if datei.exists() and datei.read_text().count("\n"):
                    break
                time.sleep(.1)
            port = datei.read_text().split()[0]
            tab = Tab(next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")) if t["type"] == "page")["webSocketDebuggerUrl"])
            for name, b, h, scharf in (("handy", 390, 844, 2), ("tv", 1280, 720, 1)):
                tab("Emulation.setDeviceMetricsOverride", width=b, height=h, deviceScaleFactor=scharf, mobile=False)
                tab("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
                tab("Emulation.setScrollbarsHidden", hidden=True)
                tab("Page.navigate", url=f"http://127.0.0.1:{server.server_port}/demo/?lang=de")
                time.sleep(2.5)
                tab("Runtime.evaluate", expression="(async()=>{for(let i=0;i<5;i++){demo.next();await laden()}})()", awaitPromise=True)
                time.sleep(1.5)
                bild = tab("Page.captureScreenshot", format="jpeg", quality=88)["data"]
                (ROOT / f"docs/img/playlist-{name}.jpg").write_bytes(base64.b64decode(bild))
                print(f"docs/img/playlist-{name}.jpg")
        finally:
            chrome.terminate()
            chrome.wait()
            server.shutdown()


main()
