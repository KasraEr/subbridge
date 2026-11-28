; Inno Setup script - build with:  iscc /DAppVersion=0.1.0 packaging\windows\installer.iss
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6F1E0B6A-5C7B-4C2E-9C1E-5B2B1D3A9E41}
AppName=SubBridge
AppVersion={#AppVersion}
AppPublisher=KasraEr
AppPublisherURL=https://github.com/KasraEr/subbridge
DefaultDirName={localappdata}\Programs\SubBridge
DefaultGroupName=SubBridge
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=SubBridge-{#AppVersion}-Windows-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\SubBridge.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Dirs]
; translated videos are kept here (next to the program); uninstalling leaves them in place
Name: "{app}\Videos"

[Files]
Source: "..\..\dist\SubBridge\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\SubBridge"; Filename: "{app}\SubBridge.exe"
Name: "{group}\SubBridge Videos"; Filename: "{app}\Videos"
Name: "{group}\Uninstall SubBridge"; Filename: "{uninstallexe}"
Name: "{userdesktop}\SubBridge"; Filename: "{app}\SubBridge.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SubBridge.exe"; Description: "{cm:LaunchProgram,SubBridge}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; tools, models and settings live in %LOCALAPPDATA%\SubBridge and are kept on purpose (they are large to re-download)
