#!/usr/bin/env python3
"""Baut Projektseite und Demo für GitHub Pages:

  gen_pages.py <ordner> <wasm>      playlist.js enthält das Display als WebAssembly

Aufgerufen von tools/build_web.sh. Die Seite in der Firmware erzeugt tools/make_assets.py.
"""
import base64
import hashlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTE = "ERZEUGT von tools/gen_pages.py, nicht von Hand ändern."

BOARD = '''
<div id="board"><div class="pcb"><canvas id="lcd" width="320" height="170" role="img" aria-label="Display"></canvas>
<button type="button" class="cap" data-key="key" tabindex="-1" aria-hidden="true" title="KEY"></button><button type="button" class="cap" data-key="boot" tabindex="-1" aria-hidden="true" title="BOOT"></button></div>
<div class="keys"><button type="button" id="kBoot" data-key="boot"><b>BOOT</b><span></span></button><button type="button" id="kKey" data-key="key"><b>KEY</b><span></span></button></div></div>
'''
BOARD_CSS = '''
/* Die gemalten Tasten des Boards lassen sich auch druecken */
.cap{position:absolute;left:89.8%;top:5%;width:7.6%;height:20%;padding:0;border:0;border-radius:22%;background:transparent;cursor:pointer;touch-action:manipulation;-webkit-touch-callout:none} .cap[data-key=boot]{top:74%} .cap:hover{background:#fff3} .cap:active{background:#0005}
/* Aufbau wie in den Demos der anderen Projekte */
#board{max-width:680px;margin:0 auto;padding:16px 16px 0} #board .pcb{position:relative;margin:0 auto;background-color:transparent}
.keys{display:flex;gap:10px;max-width:520px;margin:10px auto 0}
.keys button{flex:1;min-height:58px;padding:6px 8px;line-height:1.25;font:600 15px Raleway,system-ui,sans-serif;color:var(--fg);background:var(--card2);border:1px solid var(--line);border-radius:var(--rad);cursor:pointer;touch-action:manipulation;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
.keys button:hover{background:var(--hov)} .keys button:active{background:var(--acc);color:var(--card)}
.keys b{display:block;font-family:ui-monospace,Consolas,monospace;letter-spacing:.08em} .keys span{display:block;font-size:13px;font-weight:400}
'''


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def put(text, mark, new, times=1):
    assert text.count(mark) == times, mark
    return text.replace(mark, new)


def main(out, wasm):
    out = Path(out)
    (out / "demo").mkdir(parents=True, exist_ok=True)
    js = f"/* {NOTE} */\nwindow.PLAYLIST_WASM='{base64.b64encode(Path(wasm).read_bytes()).decode()}';\n" + read("web/playlist-view.js")
    (out / "playlist.js").write_text(js, encoding="utf-8")
    # Versionskennung, damit Browser nach einer Änderung nicht die alte Datei benutzen
    tag = hashlib.sha256(js.encode()).hexdigest()[:8]
    (out / "index.html").write_text(put(read("web/project.html"), 'src="playlist.js"', f'src="playlist.js?v={tag}"'), encoding="utf-8")
    # Demo: genau die Seite, die das Board ausliefert, darüber nur Display und Tasten. Ersetzt sind Speicher und Anfragen.
    page = read("web/playlist.html")
    assert page.count("localStorage.") == 2
    page = put(page.replace("localStorage.", "demoStorage."), "</style></head>", read("web/board.css") + BOARD_CSS + "</style></head>")
    page = put(page, "\n<main>", BOARD + "<main>")
    page = put(page, "<script>\nconst TEXTE", f'<script src="../playlist.js?v={tag}"></script>\n<script>\n' + read("web/mock-api.js") + "</script>\n<script>\nconst TEXTE")
    (out / "demo/index.html").write_text(page, encoding="utf-8")
    shutil.copytree(ROOT / "web/demo/cover", out / "demo/cover", dirs_exist_ok=True)
    for name in ("font.woff2", "icon.png", "playlist.webmanifest"):
        shutil.copy(ROOT / "web" / name, out / "demo" / name)
    shutil.copytree(ROOT / "web/ewt", out / "ewt", dirs_exist_ok=True)
    shutil.copytree(ROOT / "docs/img", out / "img", dirs_exist_ok=True)
    (out / ".nojekyll").touch()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
