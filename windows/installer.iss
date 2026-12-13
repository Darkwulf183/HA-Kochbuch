; Inno-Setup-Skript für die Windows-Version von Granny's Kitchen Box.
; Wird vom GitHub-Workflow gebaut: iscc /DVersion=1.3.0 windows\installer.iss
; Installation nur für den aktuellen Benutzer – keine Administratorrechte nötig.

#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6F3B2A8E-4C1D-4E7A-9B2F-6A1C0D9E5B41}
AppName=Granny's Kitchen Box
AppVersion={#Version}
AppVerName=Granny's Kitchen Box {#Version}
AppPublisher=Ralf N
AppPublisherURL=https://github.com/Darkwulf183/HA-Kochbuch
DefaultDirName={localappdata}\Programs\Grannys Kitchen Box
DefaultGroupName=Granny's Kitchen Box
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=GrannysKitchenBox-Setup-{#Version}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\GrannysKitchenBox.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
ChangesAssociations=yes

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktop"; Description: "Verknüpfung auf dem Desktop anlegen"; GroupDescription: "Zusätzlich:"

[Files]
Source: "..\dist\GrannysKitchenBox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Granny's Kitchen Box"; Filename: "{app}\GrannysKitchenBox.exe"
Name: "{userdesktop}\Granny's Kitchen Box"; Filename: "{app}\GrannysKitchenBox.exe"; Tasks: desktop

[Registry]
; .granny-Dateien (geteilte Rezepte) per Doppelklick öffnen – nur für diesen Benutzer
Root: HKCU; Subkey: "Software\Classes\.granny"; ValueType: string; ValueName: ""; ValueData: "GrannysKitchenBox.Rezept"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\GrannysKitchenBox.Rezept"; ValueType: string; ValueName: ""; ValueData: "Rezept für Granny's Kitchen Box"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\GrannysKitchenBox.Rezept\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\GrannysKitchenBox.exe,0"
Root: HKCU; Subkey: "Software\Classes\GrannysKitchenBox.Rezept\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\GrannysKitchenBox.exe"" ""%1"""

[Run]
Filename: "{app}\GrannysKitchenBox.exe"; Description: "Granny's Kitchen Box jetzt starten"; Flags: nowait postinstall skipifsilent

; Die Rezepte liegen in %APPDATA%\Granny's Kitchen Box und bleiben beim
; Deinstallieren und bei Updates erhalten.
