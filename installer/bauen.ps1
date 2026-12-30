# Baut SeratoCompanion-Setup.exe: Programm samt Python mit PyInstaller, Installer mit Inno Setup 6.
#   pip install pyinstaller==6.22.3
#   powershell -ExecutionPolicy Bypass -File installer/bauen.ps1        Ergebnis: installer/out/
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$version = (python tools/version.py).Trim()
if ($LASTEXITCODE -or $version -notmatch '^\d+\.\d+\.\d+$') { throw "Version unbekannt: $version" }
$bau = Join-Path (Get-Location) 'build\windows'
New-Item -ItemType Directory -Force $bau | Out-Null

$z = ($version -replace '\.', ', ') + ', 0'
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($z), prodvers=($z), mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('000004b0', [
    StringStruct('CompanyName', 'Christian Holz'), StringStruct('ProductName', 'Serato Companion'),
    StringStruct('FileDescription', 'Serato Companion'), StringStruct('FileVersion', '$version'),
    StringStruct('ProductVersion', '$version'), StringStruct('LegalCopyright', '(c) Christian Holz, MIT')])]),
    VarFileInfo([VarStruct('Translation', [0, 1200])])])
"@ | Set-Content -Encoding utf8 "$bau\version.txt"

Set-Content -Encoding utf8 "$bau\version-nummer.txt" $version

pyinstaller --noconfirm --clean --onedir --windowed --noupx --name SeratoCompanion --paths laptop `
    --add-data "$PWD\laptop\symbole;symbole" --add-data "$bau\version-nummer.txt;." `
    --add-data "$PWD\web\playlist.html;web" --add-data "$PWD\web\font.woff2;web" --add-data "$PWD\web\icon.png;web" --add-data "$PWD\web\board.js;web" --add-data "$PWD\web\display.wasm;web" --add-data "$PWD\web\playlist.webmanifest;web" `
    --icon "$PSScriptRoot\icon.ico" --version-file "$bau\version.txt" --exclude-module tkinter --exclude-module unittest `
    --distpath "$bau\dist" --workpath "$bau\work" --specpath $bau laptop/programm.py
if ($LASTEXITCODE) { throw 'PyInstaller fehlgeschlagen' }
Copy-Item LICENSE "$bau\dist\SeratoCompanion\LICENSE.txt"
$python = (python -c "import sys; print(sys.base_prefix)").Trim()
Copy-Item (Join-Path $python 'LICENSE.txt') "$bau\dist\SeratoCompanion\LICENSE-Python.txt"

$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup 6 fehlt: https://jrsoftware.org/isinfo.php' }
& $iscc /Qp "/DVersion=$version" "$PSScriptRoot\setup.iss"
if ($LASTEXITCODE) { throw 'Inno Setup fehlgeschlagen' }
# Beschreibung für die Update-Suche (laptop/aktualisieren.py), liegt bei jeder Freigabe neben dem Installer
$setup = Get-Item "$PSScriptRoot\out\SeratoCompanion-Setup.exe"
$summe = (Get-FileHash -Algorithm SHA256 $setup).Hash.ToLower()
[IO.File]::WriteAllText("$PSScriptRoot\out\version.json", "{`"version`": `"$version`", `"groesse`": $($setup.Length), `"sha256`": `"$summe`"}`n")
Get-Item "$PSScriptRoot\out\SeratoCompanion-Setup.exe" | ForEach-Object { "{0}: Version {1}, {2:N1} MB" -f $_.Name, $version, ($_.Length / 1MB) }
