# Installiert SeratoCompanion-Setup.exe wirklich, prüft Start, Verhalten mit nachgestelltem Serato, Update und Deinstallation.
# Für GitHub Actions. Auf dem eigenen PC nicht benutzen: Es installiert und entfernt das Programm.
param([switch]$Los)
$ErrorActionPreference = 'Stop'
if (-not $Los -and -not $env:CI) { throw 'Nur für GitHub Actions, sonst mit -Los' }
$setup = Join-Path $PSScriptRoot 'out\SeratoCompanion-Setup.exe'
$app = "$env:LOCALAPPDATA\Programs\Serato Companion"
$exe = "$app\SeratoCompanion.exe"
$daten = "$env:LOCALAPPDATA\Serato Companion"
$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'Serato Companion.lnk'
$tmp = Join-Path $env:TEMP 'companion-pruefung'
New-Item -ItemType Directory -Force $tmp | Out-Null

function Starte($datei, $werte, $sekunden = 120) {      # nicht Start-Process -Wait: das wartet auch auf den Wächter
    $p = Start-Process $datei -ArgumentList $werte -PassThru
    if (-not $p.WaitForExit($sekunden * 1000)) { throw "$datei hängt" }
    $p.ExitCode
}
function Laeuft { @(Get-Process SeratoCompanion -ErrorAction SilentlyContinue).Count }
function Warte($was, $sekunden, [scriptblock]$bedingung) {
    $ende = (Get-Date).AddSeconds($sekunden)
    while ((Get-Date) -lt $ende) { if (& $bedingung) { "ok   $was"; return }; Start-Sleep -Milliseconds 500 }
    if (Test-Path "$daten\protokoll.txt") { Get-Content "$daten\protokoll.txt" }
    throw "FEHLER: $was"
}
function Pruefe($was, $gut) { if (-not $gut) { throw "FEHLER: $was" }; "ok   $was" }

Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Pruef {
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr FindWindowW(string klasse, string name);
  [DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l); }'

# Nachgestelltes Serato: ein Programm mit demselben Namen, und eine künstliche Datenbank mit erfundenen Songs
powershell -NoProfile -Command "Add-Type -OutputAssembly '$tmp\Serato DJ Pro.exe' -OutputType ConsoleApplication -TypeDefinition 'class P { static void Main() { System.Threading.Thread.Sleep(600000); } }'"
$bank = "$tmp\master.sqlite"
python -c "import sys,time; sys.path.insert(0,'laptop/tests'); import kuenstlich as k; c=k.anlegen(sys.argv[1]); k.beispielabend(c,time.time()); c.execute('PRAGMA wal_checkpoint(TRUNCATE)')" $bank
if ($LASTEXITCODE) { throw 'Datenbank' }

Pruefe 'Installation' ((Starte $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LANG=de') -eq 0)
Pruefe 'Programm liegt am Platz' (Test-Path $exe)
Pruefe 'automatischer Start eingerichtet' (Test-Path $link)
Pruefe 'Schrift, Internet und Version im fertigen Programm' ((Starte $exe '--selbsttest') -eq 0)
Warte 'Wächter läuft allein' 30 { (Laeuft) -eq 1 }
Warte 'Symbol neben der Uhr' 20 { [Pruef]::FindWindowW('SeratoCompanionTaskleiste', 'Serato Companion') -ne 0 }
if (Test-Path "$daten\taskleiste.txt") { Get-Content "$daten\taskleiste.txt"; throw 'FEHLER: Taskleiste' }
New-Item -ItemType Directory -Force $daten | Out-Null
Add-Content -Encoding utf8 "$daten\optionen.txt" "`n--ohne-internet`n--datenbank `"$bank`""

$serato = Start-Process "$tmp\Serato DJ Pro.exe" -PassThru -WindowStyle Hidden
Warte 'Programm startet mit Serato' 40 { (Test-Path "$daten\protokoll.txt") -and (Get-Content -Raw "$daten\protokoll.txt") -match 'Playlist laeuft' }
Start-Sleep 5
$text = Get-Content -Raw "$daten\protokoll.txt"
$text
Pruefe 'Verlauf lesbar' ($text -match 'Display nicht verbunden' -and $text -notmatch 'nicht lesbar|Traceback|Error')
Pruefe 'zwei Prozesse' ((Laeuft) -eq 2)

# Menü bedienen: 115 = Warnung 15 Sekunden vorher, siehe laptop/einstellungen.py
$vorher = (Get-Process SeratoCompanion).Id
[void][Pruef]::PostMessageW([Pruef]::FindWindowW('SeratoCompanionTaskleiste', 'Serato Companion'), 0x111, 115, 0)
Warte 'Menü ändert die Einstellung' 10 { (Get-Content -Raw "$daten\optionen.txt") -match '--warnung 15' }
Pruefe 'andere Optionen bleiben' ((Get-Content -Raw "$daten\optionen.txt") -match '--ohne-internet' -and (Get-Content -Raw "$daten\optionen.txt") -match 'master.sqlite')
Warte 'Programm startet mit der neuen Einstellung' 30 { (Laeuft) -eq 2 -and @((Get-Process SeratoCompanion).Id | Where-Object { $_ -notin $vorher }).Count -eq 1 }
Start-Sleep 3
Pruefe 'Protokoll ohne Fehler' ((Get-Content -Raw "$daten\protokoll.txt") -match 'Playlist laeuft' -and (Get-Content -Raw "$daten\protokoll.txt") -notmatch 'Traceback|error')

# Playlist vom PC (Menüpunkt „Playlist öffnen“, solange kein Board da ist)
$seite = 'http://127.0.0.1:8322/'
Pruefe 'Playlist vom PC zeigt die Songs' ((Invoke-WebRequest -UseBasicParsing "${seite}api/liste").Content -match 'Lorem Ipsum')
Pruefe 'Playlist vom PC ist die Seite vom Handy' ((Invoke-WebRequest -UseBasicParsing $seite).Content -match 'Live DJ Set')

Pruefe 'Update über das laufende Programm' ((Starte $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LANG=en') -eq 0)
Warte 'läuft nach dem Update wieder' 40 { (Laeuft) -eq 2 }
Pruefe 'Optionen erhalten' ((Get-Content -Raw "$daten\optionen.txt") -match 'master.sqlite')

# Update, das mittendrin scheitert: Eine gesperrte Datei lässt den Installer aufgeben
$sperre = [IO.File]::Open("$app\LICENSE.txt", 'Open', 'Read', 'None')
$code = Starte $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
$sperre.Close()
Pruefe "gescheitertes Update meldet einen Fehler ($code)" ($code -ne 0)
Warte 'alte Fassung läuft danach wieder' 40 { (Laeuft) -eq 2 }
Pruefe 'alte Fassung ist vollständig zurück' ((Test-Path "$app\_internal\web\playlist.html") -and -not (Test-Path "$app\_internal.alt") -and -not (Test-Path "$exe.alt") -and (Test-Path $link))

Stop-Process $serato
Warte 'hört mit Serato auf' 40 { (Laeuft) -eq 1 }
Warte 'Playlist-Seite geht auch ohne Serato' 20 { try { (Invoke-WebRequest -UseBasicParsing "${seite}api/liste" -TimeoutSec 3).Content -match '"ruht": true' } catch { $false } }
Pruefe 'letzte Playlist bleibt stehen' ((Invoke-WebRequest -UseBasicParsing "${seite}api/liste").Content -match 'Lorem Ipsum')
# Update wie nach dem Klick im Menü, erst mit falscher Prüfsumme
$vorher = (Get-Process SeratoCompanion).Id
python laptop/tests/update_probe.py $setup falsch
Pruefe 'falsche Prüfsumme wird nicht installiert' ($LASTEXITCODE -eq 0 -and (Get-Process SeratoCompanion).Id -eq $vorher)
python laptop/tests/update_probe.py $setup gut
Pruefe 'Update aus dem Programm' ($LASTEXITCODE -eq 0)
Warte 'neue Fassung läuft' 40 { (Laeuft) -eq 1 -and (Get-Process SeratoCompanion).Id -ne $vorher }
Warte 'Symbol der neuen Fassung' 20 { [Pruef]::FindWindowW('SeratoCompanionTaskleiste', 'Serato Companion') -ne 0 }     # vorher hört sie noch nicht auf Beenden
Pruefe 'keine Reste, Optionen erhalten' (-not (Test-Path "$app\_internal.alt") -and -not (Test-Path "$app\_internal.weg") -and -not (Test-Path "$exe.alt") -and (Get-Content -Raw "$daten\optionen.txt") -match 'master.sqlite')
Pruefe 'Beenden' ((Starte $exe '--beenden' 40) -eq 0)
Warte 'nichts läuft mehr' 5 { (Laeuft) -eq 0 }

Start-Process $exe '--leise'
Warte 'Wächter läuft wieder' 20 { (Laeuft) -eq 1 }
Pruefe 'Deinstallation' ((Starte "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART') -eq 0)
Warte 'alles entfernt' 30 { -not (Test-Path $exe) -and -not (Test-Path $link) -and (Laeuft) -eq 0 }
Pruefe 'eigene Daten bleiben' (Test-Path "$daten\optionen.txt")
'Installer in Ordnung'
