#ifndef Version
#define Version "1.1.0-rc.2"
#endif
#define Payload "..\.local\build-win\payload"
#define AppName "Cache Sentinel"
#define Activator "1DD27AB6-E487-4620-A1F6-116EA41F27AA"
#define Identity "Vvisix.CacheSentinel"
#define Base "{localappdata}\Programs\Cache Sentinel"
#define Menu "{userprograms}\Cache Sentinel"
#define Startup "{userstartup}\Cache Sentinel Monitor"
#define OldStartup "{userstartup}"
#define Skill "{%USERPROFILE}\.agents\skills\cache-sentinel"
#ifdef TestBuild
  #define Identity "Vvisix.CacheSentinel.IsolatedTest"
  #define Base "{src}\Sandbox\Program"
  #define Menu "{userprograms}\Cache Sentinel (isolated RC2 test)"
  #undef Activator
  #define Activator "924ED732-8B25-420F-A4C4-0E57747DDA5A"
  #define Startup "{app}\..\Startup\Cache Sentinel Monitor"
  #define OldStartup "{app}\..\Startup"
  #define Skill "{app}\..\Skill"
#endif

[Setup]
AppId={#Identity}
AppName={#AppName}
AppVersion={#Version}
AppPublisher=Cache Sentinel contributors
VersionInfoVersion=1.1.0.2
VersionInfoProductName=Cache Sentinel
VersionInfoDescription=Cache Sentinel Setup
PrivilegesRequired=lowest
AllowCancelDuringInstall=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DefaultDirName={#Base}
DisableDirPage=yes
UsePreviousAppDir=no
DisableProgramGroupPage=yes
DisableWelcomePage=no
WizardStyle=modern
WizardImageFile=..\.local\build-win\banner.bmp
WizardSmallImageFile=..\.local\build-win\logo.bmp
WizardImageStretch=yes
SetupIconFile={#Payload}\CacheSentinel.ico
UninstallDisplayIcon={app}\CacheSentinel.ico
OutputDir=..\dist
#ifdef TestBuild
OutputBaseFilename=CacheSentinel-Test
#else
OutputBaseFilename=CacheSentinel-Setup
#endif
Compression=lzma2/max
SolidCompression=yes
CloseApplications=no
RestartApplications=no
ChangesAssociations=yes
ShowLanguageDialog=yes
UsePreviousTasks=yes
SetupMutex={#Identity}.Setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
en.Startup=Start Cache Sentinel when I sign in to Windows
es.Startup=Iniciar Cache Sentinel al ingresar a Windows
en.Alerts=Show Windows notifications for cache events
es.Alerts=Mostrar notificaciones de Windows sobre la caché
en.Skill=Add the optional Codex skill for local reports
es.Skill=Agregar la skill opcional de Codex para consultar informes locales
en.Launch=Start Cache Sentinel now
es.Launch=Iniciar Cache Sentinel ahora
en.Stop=Stop Cache Sentinel
es.Stop=Detener Cache Sentinel
en.Error=Close Cache Sentinel and try again. Your local data will be kept.
es.Error=Cerrá Cache Sentinel y volvé a intentarlo. Se conservarán tus datos locales.
en.Conflict=An existing local Codex skill will be preserved.
es.Conflict=Se conservará la skill local de Codex que ya tenés instalada.
en.Details=Monitors Codex locally in the background. Open the Start menu to start or stop monitoring. Run this installer again to change options.
es.Details=Monitorea Codex en segundo plano en tu equipo. Usá el menú Inicio para iniciar o detener el monitor. Volvé a ejecutar el instalador para cambiar las opciones.

[Tasks]
Name: "startup"; Description: "{cm:Startup}"; Flags: unchecked
Name: "notifications"; Description: "{cm:Alerts}"
Name: "skill"; Description: "{cm:Skill}"; Flags: unchecked; Check: OfferSkill

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs; Excludes: "__pycache__\*,*.pyc"
Source: "{#Payload}\skill.md"; DestDir: "{#Skill}"; DestName: "SKILL.md"; Tasks: skill; Flags: ignoreversion uninsneveruninstall; Check: MayWriteSkill; AfterInstall: RecordSkill

[INI]
Filename: "{app}\preferences.ini"; Section: "monitor"; Key: "notifications"; String: "1"; Tasks: notifications
Filename: "{app}\preferences.ini"; Section: "monitor"; Key: "notifications"; String: "0"; Tasks: not notifications
Filename: "{app}\preferences.ini"; Section: "monitor"; Key: "language"; String: "{language}"

[Registry]
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\{#Identity}"; ValueType: string; ValueName: "DisplayName"; ValueData: "Cache Sentinel"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\AppUserModelId\{#Identity}"; ValueType: string; ValueName: "IconUri"; ValueData: "{app}\CacheSentinel.ico"

[Icons]
Name: "{#Menu}\Cache Sentinel"; Filename: "{app}\Cache Sentinel.exe"; Parameters: "-I ""{app}\launch.py"" open"; IconFilename: "{app}\CacheSentinel.ico"; AppUserModelID: "{#Identity}"; AppUserModelToastActivatorCLSID: "{#Activator}"; WorkingDir: "{app}"
Name: "{#Menu}\{cm:Stop}"; Filename: "{app}\Cache Sentinel.exe"; Parameters: "-I ""{app}\launch.py"" stop-menu"; IconFilename: "{app}\CacheSentinel.ico"; WorkingDir: "{app}"
Name: "{#Startup}"; Filename: "{app}\Cache Sentinel.exe"; Parameters: "-I ""{app}\launch.py"" login"; IconFilename: "{app}\CacheSentinel.ico"; Tasks: startup; WorkingDir: "{app}"

[InstallDelete]
Type: files; Name: "{#Startup}.lnk"; Tasks: not startup
Type: files; Name: "{#Menu}\Stop Cache Sentinel.lnk"; Languages: es
Type: files; Name: "{#Menu}\Detener Cache Sentinel.lnk"; Languages: en

[UninstallDelete]
Type: files; Name: "{app}\identity.txt"
Type: files; Name: "{app}\watch.lock"
Type: files; Name: "{app}\preferences.ini"

[Run]
Filename: "{app}\Cache Sentinel.exe"; Parameters: "-I ""{app}\launch.py"" open"; Description: "{cm:Launch}"; Flags: postinstall nowait skipifsilent

[Code]
var
  SkillInstalled: Boolean;

procedure RecordSkill;
begin
  SkillInstalled := True;
end;

function RunControl(Action: String): Boolean;
var
  Exe: String;
  Code: Integer;
begin
  Exe := ExpandConstant('{app}\cache-sentinel.exe');
  Result := True;
  if FileExists(Exe) then
    Result := Exec(Exe, '-I "' + ExpandConstant('{app}\launch.py') + '" ' + Action,
                   ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

function StopMonitor: Boolean;
begin
  Result := RunControl('stop-installed');
end;

function SkillPath: String;
begin
  Result := ExpandConstant('{#Skill}\SKILL.md');
end;

function ManagedBy(Directory, FileName: String): Boolean;
begin
  Result := False;
  if FileExists(FileName) then
    try
      Result := GetSHA256OfFile(FileName) = GetIniString('monitor', 'skillhash', '', Directory + '\preferences.ini');
    except
      Log('Cannot verify the existing skill. Preserving it.');
    end;
end;

function OfferSkill: Boolean;
var
  Directory, FileName: String;
begin
  { The task list is built before the wizard resolves the app constant. }
  Directory := ExpandConstant('{#Base}');
#ifdef TestBuild
  FileName := Directory + '\..\Skill\SKILL.md';
#else
  FileName := SkillPath;
#endif
  Result := not FileExists(FileName) or ManagedBy(Directory, FileName);
end;

function OwnedSkill: Boolean;
begin
  Result := ManagedBy(ExpandConstant('{app}'), SkillPath);
end;

function MayWriteSkill: Boolean;
begin
  Result := not FileExists(SkillPath) or OwnedSkill;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not StopMonitor then
    Result := CustomMessage('Error');
end;

procedure RemoveSkill;
begin
  if OwnedSkill then begin
    DeleteFile(SkillPath);
    RemoveDir(ExtractFileDir(SkillPath));
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Preferences: String;
begin
  if CurStep = ssPostInstall then begin
    Preferences := ExpandConstant('{app}\preferences.ini');
    if not SaveStringToFile(ExpandConstant('{app}\identity.txt'), '{#Identity}', False) then
      RaiseException(CustomMessage('Error'));
    if not RunControl('migrate "' + ExpandConstant('{#OldStartup}') + '"') then
      RaiseException(CustomMessage('Error'));
    if SkillInstalled and FileExists(SkillPath) then begin
      if GetSHA256OfFile(SkillPath) = GetSHA256OfFile(ExpandConstant('{app}\skill.md')) then
        SetIniString('monitor', 'skillhash', GetSHA256OfFile(SkillPath), Preferences);
    end else if not WizardIsTaskSelected('skill') then
      RemoveSkill;
  end;
end;

procedure InitializeWizard;
begin
  WizardForm.WelcomeLabel2.Caption := CustomMessage('Details');
  if not OfferSkill then
    WizardForm.WelcomeLabel2.Caption := WizardForm.WelcomeLabel2.Caption + #13#10#13#10 + CustomMessage('Conflict');
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID = wpWelcome) and not FileExists(ExpandConstant('{#Base}\preferences.ini')) and
    FileExists(ExpandConstant('{#OldStartup}\Cache Sentinel.lnk')) and
    FileExists(ExpandConstant('{localappdata}\CacheSentinel\installed.json')) then
    WizardSelectTasks('startup');
end;

function InitializeUninstall: Boolean;
begin
  Result := StopMonitor and RunControl('restore "' + ExpandConstant('{#OldStartup}') + '"');
  if not Result then
    MsgBox(CustomMessage('Error'), mbError, MB_OK);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RemoveSkill;
end;
