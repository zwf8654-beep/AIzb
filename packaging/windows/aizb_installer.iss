; 「AI直播」(AIzb) Inno Setup 6 标准安装包脚本
#ifndef AppVariant
  #define AppVariant "DirectML"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\DirectML\AI直播"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\dist"
#endif
#ifndef OutputBaseName
  #define OutputBaseName "AIzb-v1.0.0-Windows-DirectML-Setup"
#endif

[Setup]
AppId={{8F9B3C4E-6E8A-4D4B-9C4E-A12B00001000}
AppName=AI直播
AppVersion=1.0.0
AppVerName=AI直播 v1.0.0 ({#AppVariant})
AppPublisher=AIzb Studio
AppPublisherURL=https://github.com/zwf8654-beep/AIzb
DefaultDirName={autopf}\AI直播
DefaultGroupName=AI直播
AllowNoIcons=yes
LicenseFile=..\..\LICENSE
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBaseName}
SetupIconFile=..\..\assets\icons\aizb.ico
UninstallDisplayIcon={app}\AI直播.exe
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式(&D)"; GroupDescription: "附加任务:"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AI直播"; Filename: "{app}\AI直播.exe"
Name: "{group}\卸载 AI直播"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AI直播"; Filename: "{app}\AI直播.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AI直播.exe"; Description: "立即启动 AI直播"; Flags: nowait postinstall skipifsilent
