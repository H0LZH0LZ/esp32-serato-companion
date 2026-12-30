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
de.Belegt=Serato Companion lässt sich nicht beenden. Es wurde nichts geändert.
en.Belegt=Serato Companion could not be closed. Nothing was changed.
es.Belegt=No se pudo cerrar Serato Companion. No se ha cambiado nada.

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

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal.alt"
Type: filesandordirs; Name: "{app}\_internal.weg"
Type: files; Name: "{app}\{#Exe}.alt"

[Code]
// Ein Update darf das Programm nie kaputt hinterlassen: Die alte Fassung wird umbenannt statt gelöscht. Klappt etwas nicht,
// kommt sie zurück und startet wieder. Nur nach einem Stromausfall mittendrin muss man den Installer noch einmal starten.
var
  Beendet, Gesichert, Fertig: Boolean;

function App(Name: String): String;
begin
  Result := ExpandConstant('{app}\') + Name;
end;

function Sichern: Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to 40 do begin                      // Windows gibt die Dateien erst kurz nach dem Ende frei
    if DirExists(App('_internal.alt')) or RenameFile(App('_internal'), App('_internal.alt')) then begin
      if FileExists(App('{#Exe}.alt')) or RenameFile(App('{#Exe}'), App('{#Exe}.alt')) then begin
        Result := True;
        Exit;
      end;
    end;
    Sleep(250);
  end;
  if not FileExists(App('{#Exe}.alt')) and not DirExists(App('_internal')) then
    RenameFile(App('_internal.alt'), App('_internal'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  DelTree(App('_internal.weg'), True, True, True);
  if DirExists(App('_internal.alt')) and FileExists(App('{#Exe}.alt')) then begin
    // Der letzte Versuch wurde mittendrin abgewürgt: Was da liegt, ist unvollständig, die Sicherung ist gut
    DelTree(App('_internal'), True, True, True);
    DeleteFile(App('{#Exe}'));
    Gesichert := True;
  end else if FileExists(App('{#Exe}')) then begin
    // Geordnet beenden, damit am Controller kein Licht stehen bleibt
    Exec(App('{#Exe}'), '--beenden', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Beendet := True;
    Gesichert := Sichern;
    if not Gesichert then
      Result := CustomMessage('Belegt');
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    Fertig := True;
    if not WizardIsTaskSelected('autostart') then
      DeleteFile(ExpandConstant('{userstartup}\{#Name}.lnk'));
    // Erst umbenennen: Bleibt beim Löschen etwas liegen, gilt es beim nächsten Mal nicht als Sicherung
    RenameFile(App('_internal.alt'), App('_internal.weg'));
    DelTree(App('_internal.weg'), True, True, True);
    DeleteFile(App('{#Exe}.alt'));
  end;
end;

procedure DeinitializeSetup;
var
  Code: Integer;
begin
  if Fertig then
    Exit;
  if Gesichert then begin
    DelTree(App('_internal'), True, True, True);
    DeleteFile(App('{#Exe}'));
    RenameFile(App('_internal.alt'), App('_internal'));
    RenameFile(App('{#Exe}.alt'), App('{#Exe}'));
  end;
  if Beendet or Gesichert then
    Exec(App('{#Exe}'), '--leise', '', SW_SHOWNORMAL, ewNoWait, Code);
end;
