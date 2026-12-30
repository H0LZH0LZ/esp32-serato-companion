#!/usr/bin/env bash
# Startet die gepackte Mac-App wirklich, mit nachgestelltem Serato und erfundenen Songs. Für GitHub Actions, nicht für den eigenen Mac:
# Es legt eine künstliche Datenbank dorthin, wo Serato seine hat.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${CI:-}" ] || { echo "Nur für GitHub Actions"; exit 1; }
daten="$HOME/Library/Application Support/Serato Companion"; serato="$HOME/Library/Application Support/Serato/Library"
[ ! -e "$serato" ] || { echo "Hier gibt es ein echtes Serato, Abbruch"; exit 1; }
tmp="$(mktemp -d)"; bilder="installer/out/bilder"; mkdir -p "$bilder" "$serato"
ditto -x -k installer/out/Serato-Companion-Mac-*.zip "$tmp"
app="$tmp/Serato Companion.app"; exe="$app/Contents/MacOS/Serato Companion"; seite=http://127.0.0.1:8322/
zeige() {   # rechtes Ende der Menüleiste als Text ins Protokoll, dort lässt es sich ohne Download ansehen
  screencapture -x "$bilder/$1.png" || return 0
  python3 - "$bilder/$1.png" "$1" <<'P' || true
import base64, io, sys
from PIL import Image
b = Image.open(sys.argv[1]).convert("L"); m = b.width / 1024
b = b.crop((int(b.width - 520 * m), 0, b.width, int(40 * m))); b.thumbnail((780, 80))
o = io.BytesIO(); b.save(o, "PNG", optimize=True)
print("BILD", sys.argv[2], base64.b64encode(o.getvalue()).decode())
P
}
laeuft() { pgrep -f "$exe" | wc -l | tr -d ' '; }
warte() {   # was, Sekunden, Bedingung
  local ende=$((SECONDS + $2))
  until eval "$3" > /dev/null 2>&1; do
    if [ $SECONDS -ge $ende ]; then
      echo "FEHLER: $1"; cat "$daten"/*.txt 2>/dev/null || true; ls -la "$daten" "$daten/signale" 2>/dev/null || true; pgrep -fl "Serato" || true; screencapture -x "$bilder/fehler.png" || true; exit 1
    fi
    sleep 0.5
  done
  echo "ok   $1"
}
codesign --verify --deep --strict "$app"; echo "ok   Signatur in sich stimmig"
"$exe" --selbsttest; echo "ok   Schrift, Zertifikate und Version im fertigen Programm"
python3 - "$serato/master.sqlite" <<'P'
import os, sys, time
sys.path.insert(0, 'laptop/tests')
import kuenstlich as k
c = k.anlegen(sys.argv[1]); k.beispielabend(c, time.time())
os._exit(0)       # wie bei laufendem Serato: Neues steht nur in der WAL-Datei
P
open -n "$app" --args --leise
warte 'Wächter läuft allein' 40 '[ "$(laeuft)" = 1 ]'
warte 'Playlist-Seite geht ohne Serato' 20 'curl -sf ${seite}api/liste | grep -q "\"ruht\": true"'
sleep 2; [ ! -e "$daten/taskleiste.txt" ] || { cat "$daten/taskleiste.txt"; echo "FEHLER: Menüleiste"; exit 1; }
echo 'ok   Menüleiste ohne Fehler'; zeige wartet
printf '#include <unistd.h>\nint main(){sleep(600);return 0;}\n' > "$tmp/s.c"; cc -o "$tmp/Serato DJ Pro" "$tmp/s.c"
"$tmp/Serato DJ Pro" & s=$!
warte 'Programm startet mit Serato' 40 'grep -q "Playlist laeuft" "$daten/protokoll.txt"'
warte 'zwei Prozesse' 5 '[ "$(laeuft)" = 2 ]'
warte 'Playlist zeigt die Songs' 40 'curl -sf ${seite}api/liste | grep -q "Lorem Ipsum" && curl -sf ${seite}api/liste | grep -q "Unbekannte Größe"'
curl -sf ${seite}api/liste | cut -c1-300; echo
if curl -sf ${seite}api/liste | grep -q "nur geladen"; then echo "FEHLER: verrät den nächsten Song"; exit 1; fi
curl -sf $seite | grep -q 'Live DJ Set'; echo 'ok   Seite wie am Handy'
cat "$daten/protokoll.txt"
if grep -q 'nicht lesbar\|Traceback\|Error' "$daten/protokoll.txt"; then echo 'FEHLER: Protokoll'; exit 1; fi
sleep 2; zeige aktiv
kill $s
warte 'hört mit Serato auf' 40 '[ "$(laeuft)" = 1 ]'
warte 'letzte Playlist bleibt stehen' 20 'curl -sf ${seite}api/liste | grep -q "\"ruht\": true" && curl -sf ${seite}api/liste | grep -q "Lorem Ipsum"'
"$exe" --beenden
warte 'Beenden' 10 '[ "$(laeuft)" = 0 ]'
[ ! -e "$daten/taskleiste.txt" ] || { cat "$daten/taskleiste.txt"; exit 1; }
echo 'Mac-App in Ordnung'
