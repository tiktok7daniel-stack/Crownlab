; Crownlab preview installer. Compile only from a reviewed distribution staging folder.
; The smoke test uses synthetic files and a separate application identity.
#ifndef StageDir
  #error StageDir must name the staged package
#endif
#ifndef OutputDir
  #error OutputDir must be specified
#endif
#ifndef PackageVersion
  #error PackageVersion must be specified
#endif
#ifndef PackageId
  #define PackageId "Crownlab.Preview"
#endif

#ifndef ShortcutName
  #define ShortcutName "Crownlab"
#endif

[Setup]
AppId={#PackageId}
AppName=Crownlab
AppVersion={#PackageVersion}
DefaultDirName={localappdata}\Programs\Crownlab
DefaultGroupName=Crownlab
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
Uninstallable=not IsUpdateStage
CreateUninstallRegKey=not IsUpdateStage
UsePreviousAppDir=no
UsePreviousGroup=no
OutputDir={#OutputDir}
OutputBaseFilename=Crownlab-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\..\src\qt_ui\assets\crownlab.ico
UninstallDisplayIcon={app}\Crownlab.exe
CloseApplications=no
RestartApplications=no
AllowNetworkDrive=no
AllowUNCPath=no

[Files]
Source: "{#StageDir}\Crownlab.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#StageDir}\PACKAGE.json"; DestDir: "{app}"; Flags: ignoreversion
#ifdef IncludeBuildManifest
Source: "{#StageDir}\BUILD-MANIFEST.json"; DestDir: "{app}"; Flags: ignoreversion
#endif
Source: "{#StageDir}\app\*"; DestDir: "{app}\app"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\runtime\python\*"; DestDir: "{app}\runtime\python"; Excludes: "Doc\*,include\*,libs\*,Lib\site-packages\torch\include\*,Lib\site-packages\onnx\backend\test\*"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#StageDir}\LICENSES\*"; DestDir: "{app}\LICENSES"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#ShortcutName}"; Filename: "{app}\Crownlab.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Crownlab.exe"; IconIndex: 0; Check: not IsUpdateStage
Name: "{userdesktop}\{#ShortcutName}"; Filename: "{app}\Crownlab.exe"; WorkingDir: "{app}"; IconFilename: "{app}\Crownlab.exe"; IconIndex: 0; Check: not IsUpdateStage

[Run]
Filename: "{app}\Crownlab.exe"; Description: "Launch Crownlab"; Flags: nowait postinstall skipifsilent unchecked; Check: not IsUpdateStage

[Code]
function IsUpdateStage: Boolean;
begin
  Result := ExpandConstant('{param:CROWNLABSTAGE|0}') = '1';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Existing: TFindRec;
begin
  Result := '';
  { Only install into an empty or new folder. The later signed updater owns upgrades. }
  if FindFirst(ExpandConstant('{app}\*'), Existing) then
  begin
    try
      repeat
        if (Existing.Name <> '.') and (Existing.Name <> '..') then
        begin
          Result := 'Choose a new, empty installation folder. Existing files will not be overwritten.';
          Break;
        end;
      until not FindNext(Existing);
    finally
      FindClose(Existing);
    end;
  end;
end;
