#!/usr/bin/env python3
"""Erzeugt playlist_display/fonts.h aus Raleway (SIL OFL, tools/fonts/). Oeffnet dazu kurz den Browser.

  python tools/make_font.py

Der Browser rastert die Zeichen (Leinwand), darum braucht das Skript keine Zusatzpakete. Nur noetig, wenn sich
Groessen oder Zeichenvorrat aendern; das Ergebnis liegt im Repository.
"""
import http.server
import json
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8196
# Latein mit allen Akzenten westlicher und mitteleuropaeischer Sprachen, dazu Satzzeichen
CHARS = sorted([*range(32, 127), *range(0xA1, 0x180), 0x218, 0x219, 0x21A, 0x21B, 0x1E9E, 0x20AC, 0x2122,
         0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026])     # sortiert: Font::find sucht binaer
SETS = [["FONT_S", 500, 15], ["FONT_M", 700, 18], ["FONT_L", 700, 23], ["FONT_XM", 700, 30], ["FONT_XL", 700, 40]]

HTML = """<!DOCTYPE html><meta charset=utf-8><style>@font-face{font-family:R;src:url(r.ttf);font-weight:100 900}
canvas{font-variant-numeric:lining-nums}</style><canvas id=c width=80 height=80></canvas><p id=p>...</p><script>
(async()=>{const C=%s,S=%s,out=[],x=c.getContext('2d',{willReadFrequently:true});
for(const [name,weight,size] of S){const font=`${weight} ${size}px R`;await document.fonts.load(font);x.font=font;
 const m=x.measureText('A'),asc=Math.ceil(m.fontBoundingBoxAscent),desc=Math.ceil(m.fontBoundingBoxDescent),g=[];
 // fehlende Zeichen erkennen: Mit zwei verschiedenen Ersatzschriften kommt Verschiedenes heraus
 const wide=(ch,f)=>{x.font=`${weight} ${size}px R,${f}`;return x.measureText(ch).width};
 for(const code of C){const ch=String.fromCodePoint(code);
  const shot=f=>{x.font=`${weight} ${size}px R,${f}`;x.fillStyle='#000';x.fillRect(0,0,80,80);x.fillStyle='#fff';x.fillText(ch,20,50);return x.getImageData(0,0,80,80).data};
  const a=shot('monospace'),b=shot('serif');if(a.some((v,i)=>v!==b[i]))continue;
  let x0=80,y0=80,x1=-1,y1=-1;const al=(i,j)=>Math.round(a[(j*80+i)*4]/17);
  for(let j=0;j<80;j++)for(let i=0;i<80;i++)if(al(i,j)){x0=Math.min(x0,i);x1=Math.max(x1,i);y0=Math.min(y0,j);y1=Math.max(y1,j)}
  const px=[];for(let j=y0;j<=y1;j++)for(let i=x0;i<=x1;i++)px.push(al(i,j));
  g.push({code,w:Math.max(0,x1-x0+1),h:Math.max(0,y1-y0+1),x:x1<0?0:x0-20,y:y1<0?0:y0-50+asc,adv:Math.round(wide(ch,'serif')),px})}
 out.push({name,asc,desc,g})}
await fetch('done',{method:'POST',body:JSON.stringify(out)});p.textContent='Fertig, das Fenster kann zu.'})()</script>"""


def header(fonts):
    out = ["// ERZEUGT von tools/make_font.py, nicht von Hand ändern.",
           "// Schrift: Raleway, Copyright 2010 The Raleway Project Authors, SIL Open Font License 1.1 (tools/fonts/Raleway-OFL.txt)",
           '#pragma once', '#include "canvas.h"', "", "namespace sc {", ""]
    for f in fonts:
        bits, table = [], []
        for g in f["g"]:
            table.append(f'  {{{g["code"]},{g["w"]},{g["h"]},{g["x"]},{g["y"]},{g["adv"]},{len(bits)}}},')
            for y in range(g["h"]):
                row = g["px"][y * g["w"]:(y + 1) * g["w"]] + [0]
                bits += [row[x] << 4 | row[x + 1] for x in range(0, g["w"], 2)]
        n = f["name"]
        out.append(f"static const uint8_t {n}_BITS[] = {{")
        out += ["  " + ",".join(map(str, bits[i:i + 40])) + "," for i in range(0, len(bits), 40)]
        out += ["};", f"static const Glyph {n}_GLYPHS[] = {{", *table, "};",
                f'static const Font {n} = {{{n}_GLYPHS, {len(f["g"])}, {f["asc"] + f["desc"]}, {f["asc"]}, {n}_BITS}};', ""]
        print(f'{n}: {len(f["g"])} von {len(CHARS)} Zeichen, {len(bits)} Bytes')
    return "\n".join(out + ["}  // namespace sc", ""])


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, typ):
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/r.ttf":
            self.send((ROOT / "tools/fonts/Raleway.ttf").read_bytes(), "font/ttf")
        else:
            self.send((HTML % (json.dumps(CHARS), json.dumps(SETS))).encode(), "text/html")

    def do_POST(self):
        fonts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        (ROOT / "playlist_display/fonts.h").write_text(header(fonts), encoding="utf-8", newline="\n")
        self.send(b"ok", "text/plain")
        self.server.done = True


s = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
s.done = False
print(f"http://127.0.0.1:{PORT}/", flush=True)
if "--kein-browser" not in sys.argv:
    webbrowser.open(f"http://127.0.0.1:{PORT}/")
while not s.done:
    s.handle_request()
