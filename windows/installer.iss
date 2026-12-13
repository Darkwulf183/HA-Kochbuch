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

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktop"; Description: "Verknüpfung auf dem Desktop anlegen"; GroupDescription: "Zusätzlich:"

[Files]
Source: "..\dist\GrannysKitchenBox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Granny's Kitchen Box"; Filename: "{app}\GrannysKitchenBox.exe"
Name: "{userdesktop}\Granny's Kitchen Box"; Filename: "{app}\GrannysKitchenBox.exe"; Tasks: desktop

[Run]
Filename: "{app}\GrannysKitchenBox.exe"; Description: "Granny's Kitchen Box jetzt starten"; Flags: nowait postinstall skipifsilent

; Die Rezepte liegen in %APPDATA%\Granny's Kitchen Box und bleiben beim
; Deinstallieren und bei Updates erhalten.
