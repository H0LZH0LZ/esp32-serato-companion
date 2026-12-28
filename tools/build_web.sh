#!/usr/bin/env bash
# Baut alles für die Projektseite: Display als WebAssembly, Demo, Firmware und Manifest für ESP Web Tools.
# Läuft in GitHub Actions und lokal.
#
#   pip install platformio==6.1.18 ziglang==0.15.2
#   bash tools/build_web.sh [ausgabeordner]        Standard: site
#
# NO_FIRMWARE=1 lässt die Firmware weg (schnell, zum Ansehen der Seiten).
# PIO / ZIG: eigene Aufrufe, z. B. PIO="$HOME/.platformio/penv/bin/pio" ZIG="zig"
set -euo pipefail
cd "$(dirname "$0")/.."
PIO="${PIO:-pio}"
ZIG="${ZIG:-python3 -m ziglang}"
OUT="${1:-site}"
mkdir -p "$OUT"

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
$ZIG c++ -target wasm32-wasi -O2 -std=c++17 -fno-exceptions -fno-rtti -mexec-model=reactor -Wall -Wl,--strip-all \
  -o "$tmp/playlist.wasm" emu/emu.cpp playlist_display/{feed,screen,canvas,cover}.cpp -x c++ playlist_display/tjpgd.c
# web/display.wasm steckt auch in Firmware und PC-Programm, darum liegt es im Repository
cmp "$tmp/playlist.wasm" web/display.wasm || { echo "web/display.wasm ist veraltet: playlist.wasm aus dem Bau (Artefakt display) dorthin kopieren, dann python tools/make_assets.py"; mkdir -p "$OUT-wasm"; cp "$tmp/playlist.wasm" "$OUT-wasm/display.wasm"; exit 1; }
python3 tools/make_assets.py --check
python3 tools/gen_pages.py "$OUT" "$tmp/playlist.wasm"

if [ -z "${NO_FIRMWARE:-}" ]; then
  # Vier Teile statt eines Gesamtimages, so bleiben gespeicherte Einstellungen und Favoriten bei Updates erhalten
  $PIO run -e t-display-s3
  build=.pio/build/t-display-s3
  core="$($PIO system info --json-output | python3 -c 'import json,sys; print(json.load(sys.stdin)["core_dir"]["value"])')"
  mkdir -p "$OUT/firmware"
  cp "$build/bootloader.bin" "$build/partitions.bin" "$build/firmware.bin" "$OUT/firmware/"
  cp "$core/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin" "$OUT/firmware/"
fi
python3 tools/make_arduino.py "$OUT/arduino"
cp docs/Schnellstart.pdf docs/Quick-start.pdf docs/Guia-rapida.pdf "$OUT/"
version="$(python3 tools/version.py)"
sed "s/__VERSION__/$version/" web/manifest.json > "$OUT/manifest.json"
sed -i.bak "s/__VERSION__/$version/" "$OUT/index.html" && rm "$OUT/index.html.bak"
echo "Fertig: $OUT (Version $version)"
