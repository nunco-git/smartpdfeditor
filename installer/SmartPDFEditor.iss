#define AppName "스마트PDF Editor"
#define OldPrefix "smartpdfeditor"
#define RunName "SmartPDFEditor"
#define RunArgs ""
#define ExeName "smartpdfeditor.exe"
#ifndef AppVer
  #define AppVer "1.0.0"
#endif

[Setup]
AppId={{7C0E5A3B-5F1D-4E7A-9B3C-2A6D8E41F5B7}}
AppName={#AppName}
AppVersion={#AppVer}
AppPublisher=스마트공 (smartgong.kr)
AppPublisherURL=https://smartgong.kr
DefaultDirName={localappdata}\Programs\SmartPDFEditor
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=smartpdfeditor_setup
SetupIconFile=..\smartpdfeditor.ico
UninstallDisplayIcon={app}\{#ExeName}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ArchitecturesInstallIn64BitMode=x64compatible

#if FileExists(SourcePath + "Korean.isl")
[Languages]
Name: "ko"; MessagesFile: "Korean.isl"
#endif

[Tasks]
Name: "desktopicon"; Description: "바탕화면에 바로가기 만들기"; GroupDescription: "바로가기:"
Name: "startup"; Description: "Windows 시작할 때 자동으로 실행 (시작프로그램 등록)"; GroupDescription: "바로가기:"; Flags: unchecked

[Files]
Source: "..\dist_dir\smartpdfeditor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\스마트PDF Editor.lnk"; Filename: "{app}\{#ExeName}"; AppUserModelID: "smartgong.smartpdfeditor"
Name: "{autodesktop}\스마트PDF Editor.lnk"; Filename: "{app}\{#ExeName}"; AppUserModelID: "smartgong.smartpdfeditor"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "SmartPDFEditor"; ValueData: """{app}\{#ExeName}"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\{#ExeName}"; Description: "{#AppName} 지금 실행"; Flags: nowait postinstall skipifsilent
Filename: "{app}\{#ExeName}"; Flags: nowait skipifnotsilent

[Code]
procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 +
      '작업표시줄에 고정하려면: 실행한 뒤 작업표시줄의 아이콘을 마우스 오른쪽 클릭 → [작업 표시줄에 고정] 을 눌러 주세요. (Windows 보안 정책상 설치 프로그램이 대신 할 수 없습니다)';
end;

{ ---- 예전에 따로 받아 둔 같은 프로그램(.exe)을 찾아 지우고, 시작프로그램 등록을 새 위치로 맞춤 ---- }
var
  OldList: TStringList;
  ScanCount: Integer;

procedure ScanOld(Dir: String; Depth: Integer);
var
  FR: TFindRec;
  P, N: String;
begin
  if (Depth < 0) or (ScanCount > 4000) then
    Exit;
  if not DirExists(Dir) then
    Exit;
  if FindFirst(AddBackslash(Dir) + '*', FR) then
  begin
    try
      repeat
        ScanCount := ScanCount + 1;
        if (FR.Name <> '.') and (FR.Name <> '..') then
        begin
          P := AddBackslash(Dir) + FR.Name;
          if (FR.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then
            ScanOld(P, Depth - 1)
          else
          begin
            N := Lowercase(FR.Name);
            if (Copy(N, 1, Length('{#OldPrefix}')) = '{#OldPrefix}') and (ExtractFileExt(N) = '.exe')
               and (Pos('setup', N) = 0) and (Pos('unins', N) = 0)
               and (CompareText(P, ExpandConstant('{app}\{#ExeName}')) <> 0) then
              OldList.Add(P);
          end;
        end;
      until not FindNext(FR);
    finally
      FindClose(FR);
    end;
  end;
end;

procedure CleanOldCopies;
var
  I, Del: Integer;
  Msg, Left: String;
begin
  OldList := TStringList.Create;
  try
    ScanCount := 0;
    ScanOld(ExpandConstant('{userdesktop}'), 2);
    ScanOld(ExpandConstant('{userdocs}'), 2);
    ScanOld(ExpandConstant('{%USERPROFILE}') + '\Downloads', 2);
    ScanOld(ExpandConstant('{commondesktop}'), 1);
    if OldList.Count = 0 then
      Exit;
    Msg := '예전에 따로 받아 둔 {#AppName} 실행 파일이 ' + IntToStr(OldList.Count) + '개 있습니다.' + #13#10 +
           '예전 버전이 남아 있으면 바로가기를 눌렀을 때 새 버전이 아닌 옛날 프로그램이 실행될 수 있습니다.' + #13#10#13#10;
    for I := 0 to OldList.Count - 1 do
      if I < 8 then
        Msg := Msg + OldList[I] + #13#10;
    if OldList.Count > 8 then
      Msg := Msg + '... 외 ' + IntToStr(OldList.Count - 8) + '개' + #13#10;
    Msg := Msg + #13#10 + '이 파일들을 지울까요? (지금 새 버전은 따로 설치됩니다)';
    if MsgBox(Msg, mbConfirmation, MB_YESNO) = IDYES then
    begin
      Del := 0;
      Left := '';
      for I := 0 to OldList.Count - 1 do
      begin
        if DeleteFile(OldList[I]) then
          Del := Del + 1
        else
          Left := Left + OldList[I] + #13#10;
      end;
      if Left <> '' then
        MsgBox('다음 파일은 실행 중이거나 지울 수 없어 남겨 두었습니다. 프로그램을 끈 뒤 직접 지워 주세요.' + #13#10#13#10 + Left, mbInformation, MB_OK);
    end;
  finally
    OldList.Free;
  end;
end;

procedure FixRunKey;
var
  V, Want: String;
begin
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', '{#RunName}', V) then
  begin
    Want := '"' + ExpandConstant('{app}\{#ExeName}') + '"{#RunArgs}';
    if CompareText(V, Want) <> 0 then
      RegWriteStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', '{#RunName}', Want);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and (not WizardSilent) then
    CleanOldCopies;
  if CurStep = ssPostInstall then
    FixRunKey;
end;
