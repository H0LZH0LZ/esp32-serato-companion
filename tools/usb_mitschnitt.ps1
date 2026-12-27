# Zeichnet mit Bordmitteln von Windows den USB-Verkehr auf, um zu sehen, was Serato an den DDJ-S1 schickt.
# Braucht Administratorrechte, installiert nichts, sendet nichts.
#
# Achtung: Erfasst werden ALLE USB-Geraete, auch eine USB-Tastatur. Waehrenddessen nichts tippen.
# Die Datei bleibt in privat\usb (nicht im Repository) und wird nach der Auswertung geloescht.
param([ValidateRange(5, 60)][int]$Sekunden = 25)
$ErrorActionPreference = 'Stop'
$name = 'serato-companion-usb'
$ordner = Join-Path (Split-Path $PSScriptRoot) 'privat\usb'
New-Item -ItemType Directory -Force $ordner | Out-Null
$datei = Join-Path $ordner 'mitschnitt.etl'
$protokoll = Join-Path $ordner 'mitschnitt.txt'
try {
    # 0x101 = Default + FullDataBusTrace, hoechstens 200 MB
    & logman.exe start $name -ets -o $datei -bs 256 -nb 64 256 -max 200 -p Microsoft-Windows-USB-UCX 0x101 | Out-File $protokoll -Encoding utf8
    "Start: $LASTEXITCODE $(Get-Date -Format HH:mm:ss)" | Out-File $protokoll -Append -Encoding utf8
    if ($LASTEXITCODE -eq 0) { Start-Sleep -Seconds $Sekunden }
} finally {
    & logman.exe stop $name -ets | Out-File $protokoll -Append -Encoding utf8
    "Ende: $(Get-Date -Format HH:mm:ss)" | Out-File $protokoll -Append -Encoding utf8
}
