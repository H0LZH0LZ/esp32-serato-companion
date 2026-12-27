# Richtet den automatischen Start mit Serato ein: eine Verknuepfung im Autostart-Ordner dieses Benutzers.
#   autostart.ps1          einrichten und gleich starten
#   autostart.ps1 -Aus     wieder entfernen und beenden
param([switch]$Aus)
$ErrorActionPreference = 'Stop'
$datei = Join-Path ([Environment]::GetFolderPath('Startup')) 'Serato Companion.lnk'
$waechter = Join-Path $PSScriptRoot 'waechter.py'
if ($Aus) {
    if (Test-Path $datei) { Remove-Item $datei }
    & py -3 (Join-Path $PSScriptRoot 'companion.py') --ende | Out-Null      # schaltet seine Lichter am Controller aus
    Start-Sleep 4
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*$waechter*" -or $_.CommandLine -like "*$(Join-Path $PSScriptRoot 'companion.py')*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
    'Automatischer Start ist aus.'
    return
}
$python = & py -3 -c "import sys, os; print(os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'))"
if (-not (Test-Path $python)) { throw 'Python 3 nicht gefunden.' }
$l = (New-Object -ComObject WScript.Shell).CreateShortcut($datei)
$l.TargetPath = $python
$l.Arguments = '"' + $waechter + '"'
$l.WorkingDirectory = $PSScriptRoot
$l.Description = 'Playlist und Trackende-Warnung, sobald Serato laeuft'
$l.Save()
Start-Process $python -ArgumentList ('"' + $waechter + '"') -WorkingDirectory $PSScriptRoot
"Eingerichtet: $datei"
