#!/usr/bin/env bash
# Baut "Serato Companion.app" samt Python und packt sie als ZIP. Nur auf dem Mac, für dessen eigene Architektur.
#   pip install pyinstaller==6.22.3 pyobjc-framework-Cocoa==11.1 pillow
#   bash installer/bauen_mac.sh        Ergebnis: installer/out/Serato-Companion-Mac-<Apple-Silicon|Intel>.zip
set -euo pipefail
cd "$(dirname "$0")/.."
version="$(python3 tools/version.py)"
bau="$PWD/build/mac"; mkdir -p "$bau" installer/out
echo "$version" > "$bau/version-nummer.txt"
web=(); for f in playlist.html font.woff2 icon.png board.js display.wasm playlist.webmanifest; do web+=(--add-data "$PWD/web/$f:web"); done
pyinstaller --noconfirm --clean --onedir --windowed --name "Serato Companion" --paths laptop \
  --add-data "$PWD/laptop/symbole:symbole" --add-data "$bau/version-nummer.txt:." "${web[@]}" \
  --hidden-import AppKit --hidden-import Foundation --hidden-import PyObjCTools.AppHelper \
  --icon "$PWD/installer/icon.ico" --osx-bundle-identifier io.github.h0lzh0lz.serato-companion \
  --exclude-module tkinter --exclude-module unittest --distpath "$bau/dist" --workpath "$bau/work" --specpath "$bau" laptop/programm.py
app="$bau/dist/Serato Companion.app"
plist="$app/Contents/Info.plist"
plutil -replace CFBundleShortVersionString -string "$version" "$plist"
plutil -replace CFBundleVersion -string "$version" "$plist"
plutil -replace LSUIElement -bool true "$plist"                     # nur in der Menüleiste, nicht im Dock
plutil -replace NSHumanReadableCopyright -string "© Christian Holz, MIT. Kein Produkt von Serato, Pioneer DJ oder AlphaTheta" "$plist"
cp LICENSE "$app/Contents/Resources/LICENSE.txt"
# Ohne jede gültige Signatur nennt macOS eine geladene App "beschädigt". Diese ist nur in sich stimmig, nicht von Apple bestätigt
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
art="$([ "$(uname -m)" = arm64 ] && echo Apple-Silicon || echo Intel)"
zip="installer/out/Serato-Companion-Mac-$art.zip"
rm -f "$zip"; ditto -c -k --keepParent "$app" "$zip"
echo "$zip: Version $version, $(du -h "$zip" | cut -f1)"
