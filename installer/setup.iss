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
de.Optionen=Optionen
en.Optionen=Options
es.Optionen=Opciones
de.Beenden=Serato Companion beenden
en.Beenden=Quit Serato Companion
es.Beenden=Cerrar Serato Companion

[Messages]
de.FinishedLabel=Serato Companion läuft jetzt unsichtbar im Hintergrund.%n%nSobald Serato DJ Pro läuft, schickt es die Songs an das Display. Optionen und Standby-Licht findest du im Startmenü.
de.FinishedLabelNoIcons=Serato Companion läuft jetzt unsichtbar im Hintergrund.%n%nSobald Serato DJ Pro läuft, schickt es die Songs an das Display. Optionen und Standby-Licht findest du im Startmenü.
en.FinishedLabel=Serato Companion is now running invisibly in the background.%n%nAs soon as Serato DJ Pro runs, it sends the tracks to the display. Options and standby light are in the Start menu.
en.FinishedLabelNoIcons=Serato Companion is now running invisibly in the background.%n%nAs soon as Serato DJ Pro runs, it sends the tracks to the display. Options and standby light are in the Start menu.
es.FinishedLabel=Serato Companion funciona ahora en segundo plano, sin ventana.%n%nEn cuanto Serato DJ Pro esté en marcha, enviará las canciones a la pantalla. Las opciones y la luz de reposo están en el menú Inicio.
es.FinishedLabelNoIcons=Serato Companion funciona ahora en segundo plano, sin ventana.%n%nEn cuanto Serato DJ Pro esté en marcha, enviará las canciones a la pantalla. Las opciones y la luz de reposo están en el menú Inicio.

[Tasks]
Name: "autostart"; Description: "{cm:Autostart}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{userstartup}\{#Name}.lnk"

[Files]
Source: "..\build\windows\dist\SeratoCompanion\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#Name}"; Filename: "{app}\{#Exe}"
Name: "{group}\{cm:Standby}"; Filename: "{app}\{#Exe}"; Parameters: "--standby"
Name: "{group}\{cm:Optionen}"; Filename: "{app}\{#Exe}"; Parameters: "--optionen"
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
