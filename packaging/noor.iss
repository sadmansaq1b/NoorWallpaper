; Inno Setup recipe for the Windows installer. Run it through tools/build_app.py, which passes
; AppVersion, Source and Out. Installs for the current user only, so no admin rights are needed.
#ifndef AppName
  #define AppName "Noor al-Qalb"
#endif
#ifndef MoodName
  #define MoodName "Set Mood"
#endif
#ifndef AppGuid
  #define AppGuid "7C0B7B0E-5B0C-4E0B-9C1D-2B6E4C5F1A48"
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisherURL=https://github.com/sadmansaq1b/NoorWallpaper
AppSupportURL=https://github.com/sadmansaq1b/NoorWallpaper/issues
DefaultDirName={localappdata}\Programs\{#AppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
OutputDir={#Out}
OutputBaseFilename=NoorAlQalb-Setup-{#AppVersion}
SetupIconFile=noor.ico
UninstallDisplayIcon={app}\NoorWallpaper.exe
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Tasks]
Name: desktop; Description: "Put a {#MoodName} shortcut on the desktop"
Name: startup; Description: "Start with Windows, so there is a new wallpaper every day"

[InstallDelete]
; files of the previous version that this one may not have
Type: filesandordirs; Name: "{app}\_internal"
; shortcuts from when it was called Noor Wallpaper, or the engine would start twice
Type: files; Name: "{userstartup}\Noor Wallpaper.lnk"; Tasks: startup
Type: filesandordirs; Name: "{userprograms}\Noor Wallpaper"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\{#AppName}\{#MoodName}"; Filename: "{app}\NoorWallpaper.exe"
Name: "{userprograms}\{#AppName}\My photos and settings"; Filename: "{localappdata}\NoorWallpaper"
Name: "{userdesktop}\{#MoodName}"; Filename: "{app}\NoorWallpaper.exe"; Tasks: desktop
Name: "{userstartup}\{#AppName}"; Filename: "{app}\NoorWallpaper.exe"; Parameters: "-run"; Tasks: startup

[Run]
Filename: "{app}\NoorWallpaper.exe"; Parameters: "-run"; Flags: nowait
Filename: "{app}\NoorWallpaper.exe"; Description: "Choose a mood now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\NoorWallpaper.exe"; Parameters: "-stop"; RunOnceId: "stop"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { an update: let the running engine finish and exit first }
  if FileExists(ExpandConstant('{app}\NoorWallpaper.exe')) then
    Exec(ExpandConstant('{app}\NoorWallpaper.exe'), '-stop', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
