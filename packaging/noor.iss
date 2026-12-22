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
AppPublisher=SiF8 Labs
AppCopyright=© 2026 Sadman Saqib Sifat
AppPublisherURL=https://github.com/sadmansaq1b/noor-al-qalb
AppSupportURL=https://github.com/sadmansaq1b/noor-al-qalb/issues
DefaultDirName={localappdata}\Programs\{#AppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
; asks for the folder the first time; an update goes where Noor already is
DisableDirPage=auto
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
Name: "{userprograms}\{#AppName}\My photos and settings"; Filename: "{code:DataDir}"
Name: "{userprograms}\{#AppName}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#MoodName}"; Filename: "{app}\NoorWallpaper.exe"; Tasks: desktop
Name: "{userstartup}\{#AppName}"; Filename: "{app}\NoorWallpaper.exe"; Parameters: "-run"; Tasks: startup

[Run]
Filename: "{app}\NoorWallpaper.exe"; Parameters: "-run"; Flags: nowait
Filename: "{app}\NoorWallpaper.exe"; Description: "Choose a mood now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\NoorWallpaper.exe"; Parameters: "-stop"; RunOnceId: "stop"

[Code]
function DataDir(Param: String): String;
begin
  { the same rule as data_dir() in desktop/windows.py }
  if CompareText(ExtractFileDrive(ExpandConstant('{app}')), ExtractFileDrive(ExpandConstant('{localappdata}'))) = 0 then
    Result := ExpandConstant('{localappdata}\NoorWallpaper')
  else
    Result := ExpandConstant('{app}\data');
end;

function FindWindow(ClassName, Title: String): HWND;
external 'FindWindowW@user32.dll stdcall';

procedure CloseWindow;
var
  Window: HWND;
begin
  { the Noor window would keep its files in use }
  Window := FindWindow('TkTopLevel', 'Noor al-Qalb');
  if Window <> 0 then begin
    PostMessage(Window, 16, 0, 0);
    Sleep(1500);
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usUninstall then
    CloseWindow;
  if (Step = usPostUninstall) and not UninstallSilent and DirExists(DataDir('')) then
    if MsgBox('Noor al-Qalb is gone.' + #13#10#13#10 + 'Also delete your settings, saved wallpapers and the photos you added to Noor? '
        + 'Your original photos are not touched.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then begin
      DelTree(DataDir(''), True, True, True);
      DelTree(ExpandConstant('{localappdata}\NoorWallpaper'), True, True, True);
      RemoveDir(ExpandConstant('{app}'));
    end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  CloseWindow;
  { an update: let the running engine finish and exit first }
  if FileExists(ExpandConstant('{app}\NoorWallpaper.exe')) then
    Exec(ExpandConstant('{app}\NoorWallpaper.exe'), '-stop', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
