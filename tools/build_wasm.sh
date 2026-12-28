#!/usr/bin/env bash
# Baut web/display.wasm aus dem Zeichencode der Firmware und steckt es in Firmware und PC-Programm (make_assets.py).
#   pip install ziglang==0.15.2 && bash tools/build_wasm.sh
set -euo pipefail
cd "$(dirname "$0")/.."
${ZIG:-python3 -m ziglang} c++ -target wasm32-wasi -O2 -std=c++17 -fno-exceptions -fno-rtti -mexec-model=reactor -Wall -Wl,--strip-all \
  -o web/display.wasm emu/emu.cpp playlist_display/{feed,screen,canvas,cover}.cpp -x c++ playlist_display/tjpgd.c
python3 tools/make_assets.py
