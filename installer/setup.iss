; Installer für Windows, gebaut von bauen.ps1. Ohne Administratorrechte, nur für den angemeldeten Benutzer.
; Eigene Daten (Titel, Cover, Optionen, Protokoll) liegen in %LOCALAPPDATA%\Serato Companion und bleiben beim Update und beim Entfernen erhalten.
#define Name "Serato Companion"
#define Exe "SeratoCompanion.exe"

[Setup]
AppId={{6E0B0C52-3B1D-4B53-9B0B-5C1F3D7A9E21}
AppName={#Name}
AppVersion={#Version}
AppVerName={#Name} {#Version}
AppPublisher=Christian Holz
AppPublisherURL=https://h0lzh0lz.github.io/esp32-serato-companion/
AppComments=Kein Produkt von Serato, Pioneer DJ oder AlphaTheta
VersionInfoVersion={#Version}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DefaultDirName={localappdata}\Programs\{#Name}
DisableDirPage=yes
DisableProgramGroupPage=yes
DefaultGroupName={#Name}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Name}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no
OutputDir=out
OutputBaseFilename=SeratoCompanion-Setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
de.Autostart=Mit Windows starten und aktiv werden, sobald Serato läuft (empfohlen)
en.Autostart=Start with Windows and become active as soon as Serato runs (recommended)
es.Autostart=Arrancar con Windows y activarse en cuanto Serato esté en marcha (recomendado)
de.Standby=Standby-Licht starten
en.Standby=Start standby light
es.Standby=Iniciar luz de reposo
de.Beenden=Serato Companion beenden
en.Beenden=Quit Serato Companion
es.Beenden=Cerrar Serato Companion

[Messages]
de.FinishedLabel=Serato Companion läuft jetzt im Hintergrund.%n%nDas Symbol unten rechts neben der Uhr pulsiert, sobald Serato DJ Pro läuft. Ein Klick darauf öffnet die Einstellungen. Ist es nicht zu sehen, liegt es hinter dem Pfeil ^ und lässt sich von dort neben die Uhr ziehen.
de.FinishedLabelNoIcons=Serato Companion läuft jetzt im Hintergrund.%n%nDas Symbol unten rechts neben der Uhr pulsiert, sobald Serato DJ Pro läuft. Ein Klick darauf öffnet die Einstellungen. Ist es nicht zu sehen, liegt es hinter dem Pfeil ^ und lässt sich von dort neben die Uhr ziehen.
en.FinishedLabel=Serato Companion is now running in the background.%n%nThe icon at the bottom right next to the clock pulses as soon as Serato DJ Pro runs. Click it to open the settings. If you cannot see it, it is behind the arrow ^ and can be dragged from there next to the clock.
en.FinishedLabelNoIcons=Serato Companion is now running in the background.%n%nThe icon at the bottom right next to the clock pulses as soon as Serato DJ Pro runs. Click it to open the settings. If you cannot see it, it is behind the arrow ^ and can be dragged from there next to the clock.
es.FinishedLabel=Serato Companion funciona ahora en segundo plano.%n%nEl icono abajo a la derecha, junto al reloj, late en cuanto Serato DJ Pro está en marcha. Haz clic en él para abrir los ajustes. Si no lo ves, está detrás de la flecha ^ y se puede arrastrar desde allí junto al reloj.
es.FinishedLabelNoIcons=Serato Companion funciona ahora en segundo plano.%n%nEl icono abajo a la derecha, junto al reloj, late en cuanto Serato DJ Pro está en marcha. Haz clic en él para abrir los ajustes. Si no lo ves, está detrás de la flecha ^ y se puede arrastrar desde allí junto al reloj.

[Tasks]
Name: "autostart"; Description: "{cm:Autostart}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{userstartup}\{#Name}.lnk"
Type: files; Name: "{group}\Optionen.lnk"
Type: files; Name: "{group}\Options.lnk"
Type: files; Name: "{group}\Opciones.lnk"

[Files]
Source: "..\build\windows\dist\SeratoCompanion\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#Name}"; Filename: "{app}\{#Exe}"
Name: "{group}\{cm:Standby}"; Filename: "{app}\{#Exe}"; Parameters: "--standby"
Name: "{group}\{cm:Beenden}"; Filename: "{app}\{#Exe}"; Parameters: "--beenden"
Name: "{userstartup}\{#Name}"; Filename: "{app}\{#Exe}"; Parameters: "--leise"; Tasks: autostart

[Run]
Filename: "{app}\{#Exe}"; Parameters: "--leise"; Flags: nowait

[UninstallRun]
Filename: "{app}\{#Exe}"; Parameters: "--beenden"; RunOnceId: "Beenden"

[Code]
// Vor einem Update das laufende Programm geordnet beenden, damit am Controller kein Licht stehen bleibt
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  if FileExists(ExpandConstant('{app}\{#Exe}')) then
    Exec(ExpandConstant('{app}\{#Exe}'), '--beenden', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
