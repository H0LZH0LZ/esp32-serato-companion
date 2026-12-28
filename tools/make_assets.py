#!/usr/bin/env python3
"""Erzeugt playlist_display/webpage.h (Playlist-Seite, gzip, Schrift und das versteckte Board), web/board.js und qr_codes.h.

  python tools/make_assets.py           nach jeder Aenderung an web/playlist.html, playlist-view.js, board.css, display.wasm oder AP_NAME
  python tools/make_assets.py --check   nur pruefen, ob alles aktuell ist
"""
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "laptop"))
import qr  # noqa: E402

D = ROOT / "playlist_display"
NOTE = "// ERZEUGT von tools/make_assets.py, nicht von Hand ändern.\n"


def page():
    return (ROOT / "web/playlist.html").read_bytes().replace(b"\r\n", b"\n")


def board():
    """Das Board ueber der Seite: Zeichnung (board.css) und Code (playlist-view.js) in einer Datei. Das Bild rechnet display.wasm."""
    css = (ROOT / "web/board.css").read_text(encoding="utf-8")
    return (NOTE + "(function () { var s = document.createElement('style'); s.textContent = " + json.dumps(css, ensure_ascii=False) + "; document.head.append(s); })();\n"
            + (ROOT / "web/playlist-view.js").read_text(encoding="utf-8")).encode()


def array(name, data):
    rows = "\n".join("  " + ",".join(map(str, data[i:i + 40])) + "," for i in range(0, len(data), 40))
    return f"static const uint8_t {name}[] PROGMEM = {{\n{rows}\n}};\nstatic const size_t {name}_LEN = {len(data)};\n"


def code(name, text):
    m = qr.matrix(text)
    bits = "".join("1" if x else "0" for r in m for x in r)
    data = [int(bits[i:i + 8].ljust(8, "0"), 2) for i in range(0, len(bits), 8)]
    return (f"// {text}\nstatic constexpr int {name}_SIZE = {len(m)};\n"
            f"static const uint8_t {name}[] = {{{','.join(map(str, data))}}};\n")


def wifi(name):
    return "WIFI:T:nopass;S:" + re.sub(r'([\\;,:"])', r"\\\1", name) + ";;"


config = (D / "config.h").read_text(encoding="utf-8")
ap, address = (re.search(rf'define {k} "(.*?)"', config)[1] for k in ("AP_NAME", "AP_ADDRESS"))
codes = (NOTE + "#pragma once\n#include <stdint.h>\n\n" + code("QR_WIFI", wifi(ap)))
web = D / "webpage.h"

if "--check" in sys.argv:
    old = web.read_text(encoding="utf-8")
    inside = lambda name: gzip.decompress(bytes(map(int, re.findall(r"\d+", re.search(name + r"\[\] PROGMEM = \{(.*?)\}", old, re.S)[1]))))
    ok = inside("PAGE_GZ") == page() and inside("BOARD_GZ") == board() and inside("WASM_GZ") == (ROOT / "web/display.wasm").read_bytes()
    ok &= (ROOT / "web/board.js").read_bytes().replace(b"\r\n", b"\n") == board()
    ok &= (D / "qr_codes.h").read_text(encoding="utf-8") == codes
    sys.exit(0 if ok else "Veraltet, bitte ausfuehren: python tools/make_assets.py")

gz = gzip.compress(page(), 9, mtime=0)
web.write_text(NOTE + "// Quelle: web/playlist.html; Schrift Raleway, SIL Open Font License (web/font-OFL.txt)\n"
               "#pragma once\n#include <Arduino.h>\n\n" + array("PAGE_GZ", gz)
               + array("BOARD_GZ", gzip.compress(board(), 9, mtime=0)) + array("WASM_GZ", gzip.compress((ROOT / "web/display.wasm").read_bytes(), 9, mtime=0))
               + array("FONT_WOFF2", (ROOT / "web/font.woff2").read_bytes())
               + array("ICON_PNG", (ROOT / "web/icon.png").read_bytes())
               + array("MANIFEST", (ROOT / "web/playlist.webmanifest").read_bytes().replace(b"\r\n", b"\n")), encoding="utf-8", newline="\n")
(ROOT / "web/board.js").write_bytes(board())
(D / "qr_codes.h").write_text(codes, encoding="utf-8", newline="\n")
print(f"Seite {len(page())} Bytes, gepackt {len(gz)}; WLAN {ap}")
