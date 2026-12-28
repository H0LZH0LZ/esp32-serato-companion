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
    # Demo: genau die Seite, die das Board ausliefert. Ersetzt sind nur Speicher und Anfragen.
    page = read("web/playlist.html")
    assert page.count("localStorage.") == 2
    page = page.replace("localStorage.", "demoStorage.")
    page = put(page, "<script>\nconst TEXTE", "<script>\n" + read("web/mock-api.js") + "</script>\n<script>\nconst TEXTE")
    (out / "demo/index.html").write_text(page, encoding="utf-8")
    shutil.copytree(ROOT / "web/demo/cover", out / "demo/cover", dirs_exist_ok=True)
    for name in ("font.woff2", "icon.png", "playlist.webmanifest", "board.js", "display.wasm", "tasten.js"):
        shutil.copy(ROOT / "web" / name, out / "demo" / name)
    shutil.copytree(ROOT / "web/ewt", out / "ewt", dirs_exist_ok=True)
    shutil.copytree(ROOT / "docs/img", out / "img", dirs_exist_ok=True)
    (out / ".nojekyll").touch()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
