; NTE Drive Calc 한국어 패치 - Inno Setup 설치 스크립트 (2.4.0)
;
; setup_231.iss 를 공식 2.4.0 용으로 옮긴 것이다. AppId, 마법사 페이지 없이 한 번에 끝나는 흐름, 한국어 안내 문구의
; 형식은 그대로 둔다. 2.4.0 부터 공식 프로그램에 UI 언어 팩 기능이 생겨서, 패치는 다시 만든 실행 파일(게임 데이터 이름·설명,
; 한글 검색, 글꼴, 게임 폴더 보호)과 ko-KR 언어 팩, 두 부분으로 들어간다.
;
; 빌드: python -I -B tools\build_installer_ko240.py --exe <패치 실행 파일> --pack <ko-KR.json> --out <폴더> ...
;   빌드 스크립트가 해시를 모두 계산해 /D 정의로 넘긴다. 직접 컴파일할 때도 아래 정의가 모두 있어야 한다
;   (하나라도 빠지거나 형식이 틀리면 컴파일이 실패한다. 해시는 소문자 16진 SHA-256, 목록은 쉼표로 구분):
;     /DPayload=<폴더>        NTE_Drive_Calc.exe, ko-KR.json, select_locale, README.txt, LICENSE.txt, SOURCE_OFFER.txt,
;                             NOTICE.txt, g1.png..g7.png (한국어 튜토리얼 이미지), app_icon.ico
;     /DOrigList=<목록>       공식 2.4.0 원본 실행 파일
;     /DPatchHash=<해시>      이 패치의 실행 파일
;     /DPrevPatchList=<목록>  같은 2.4.0 의 이전 한글 패치 (2.4.0 첫 배포판이라 비어 있다: /DPrevPatchList=)
;     /DOldVerList=<목록>     2.3.1 이하의 공식 원본·한글 패치 (설치 거부)
;     /DCatalogHash=<해시>    공식 2.4.0 의 _internal\assets\locales\zh-CN.json
;     /DPackHash=<해시>       함께 넣는 ko-KR.json
;     /DGuideKoList=<목록>    한국어 튜토리얼 이미지 1..7.png (7개)
;     /DGuideZhList=<목록>    공식(중국어) 튜토리얼 이미지 1..7.png (7개)
;   시험판: /DTestBuild=1 은 PrivilegesRequired=lowest 와 출력 이름 접미사 _TEST, 이 두 줄만 바꾼다 (UAC 없이 시나리오 시험).
;           /DTestOldVerHash=<해시> 는 시험판에서만 OldVerList 에 시험용 해시 하나를 더한다 (출력 이름 _TEST_OLDVERHASH).
;   /DSavePreprocessed=<파일> 이면 전처리 결과를 그 파일에 저장한다 (빌드 스크립트가 두 변형의 차이를 검사한다).
;
; 설치 전 상태 판정 (설치된 NTE_Drive_Calc.exe 의 SHA256):
;   original  공식 2.4.0 원본             -> 원본을 NTE_Drive_Calc.original.exe 로 백업한 뒤 패치
;                                            (2.3.1 때의 오래된 백업이 남아 있어도 항상 2.4.0 원본으로 덮어쓴다)
;   current   이 패치                     -> 확인 창: [예] 다시 설치 / [아니요] 원본으로 복원 / [취소] 닫기
;   prevpatch 같은 2.4.0 의 이전 한글 패치 -> 그대로 덮어써 갱신 (백업은 이미 2.4.0 원본)
;   oldver    2.3.1 이하 원본·한글 패치    -> 설치 중단, 공식 2.4.0 으로 먼저 업데이트하라고 안내
;   ''        그 밖의 실행 파일           -> 설치 중단 (다국어판(Global) 같은 수정본, 손상, 다른 버전)
; 다음 경우에도 아무것도 바꾸지 않고 설치를 중단한다:
;   - 폴더에 distribution.json 또는 release-files.json 이 있다. 2.4.0 은 시작할 때 그 목록으로 실행 파일을 검증하므로
;     (src\integrations\distribution\metadata.py load_distribution, release_files.py verify_release) 패치한 실행
;     파일로는 시작하지 못한다. 공식 설치판에는 두 파일이 없다.
;   - _internal\assets\locales\zh-CN.json 의 해시가 CatalogHash 와 다르다. ko-KR.json 은 이 목록에 맞춰 검증했고,
;     업스트림은 키 하나만 맞지 않아도 언어 팩 전체를 버린다 (catalog.make_catalog).
;
; 2.4.0 에서 달라진 점:
;   - 언어 팩은 {app}\config\locales\ko-KR.json (일반 설치에서는 데이터 루트가 {app} 이라 그 언어 폴더다).
;     설치·재설치 때마다 표시 파일 {app}\ko_patch\select_locale 을 둔다. 패치한 실행 파일은 시작할 때
;     config\global_ui_preferences.json 에 'locale' 이 없으면 업스트림 select() 로 ko-KR 을 한 번 고르고 표시를 지운다.
;     이미 고른 언어(zh-CN 포함)는 그대로 둔다 (overlay src\ui\startup\application_runtime.py _ko_prepare_locale).
;   - 튜토리얼 이미지: 2.4.0 은 데이터 루트 사본({app}\config\templates\guide)을 읽고, 없는 파일만 _internal 에서 채운다
;     (src\features\accounts\manager.py seed_user_config). 그래서 두 곳 모두(있는 곳만) 한국어로 바꾸고, 곳마다 guide_zh
;     백업을 처음 한 번만 만든다. 백업할 이미지가 이미 한국어(예전 패치)이면 다른 곳의 공식 이미지를 백업한다.
;   - 원본으로 복원(이 패치가 적용된 폴더에서 다시 실행했을 때 확인 창의 '아니요(N)' 단추, 또는 /RESTORE): 백업이
;     공식 2.4.0 원본일 때만 실행 파일과 두 곳의 튜토리얼 이미지를 되돌리고 표시 파일 select_locale 을 지운다.
;     언어 팩 ko-KR.json 은 해시가 PackHash(이 패치가 넣은 파일)일 때만 지우고, 사용자가 고친 파일은 그대로 두고 로그에
;     kept (modified) 로 적는다. global_ui_preferences.json 의 'locale' 은 언어 팩을 남겼을 때도 똑같이 ko-KR 일 때만
;     zh-CN 으로 바꾸고 (같은 길이의 문자열만 바꿔 JSON 형식을 그대로 둔다. 예상과 다른 모양이면 손대지 않고 로그만
;     남긴다), 바꿨을 때만 표시 파일 {app}\ko_patch\restored_locale 을 둔다.
;     계정, 설정, 로그 같은 사용자 데이터와 백업(NTE_Drive_Calc.original.exe, guide_zh, ko_patch 의 안내문)은 지우지 않는다.
;   - 복원 뒤 다시 설치(재설치 포함): 파일을 다 넣은 뒤, restored_locale 이 있을 때만 'locale' 이 zh-CN 이면 ko-KR 로
;     되돌리고 (복원과 같은 바이트 편집, 같은 모양 검사), 다른 언어(복원 뒤 사용자가 고른 언어)면 그대로 둔다. 어느 쪽이든
;     restored_locale 을 지운다. 표시가 없으면 'locale' 에 손대지 않는다 (복원 전에 사용자가 고른 zh-CN 도 그대로).
;   - 판단마다 'KO patch: ' 로 시작하는 줄을 설치 로그(/LOG)에 남긴다 (시나리오 시험이 이 줄을 확인한다).

#if Len("한글") != 2
  #error 이 스크립트는 UTF-8 로 읽혀야 합니다 (Inno Setup 6.7 이상의 ISCC 로 컴파일하세요).
#endif

#define AppVer      "2.4.0"
#define AppExe      "NTE_Drive_Calc.exe"
#define BackupExe   "NTE_Drive_Calc.original.exe"

; ---- 필수 정의 검사 ---------------------------------------------------------------------------------------------
#ifndef Payload
  #error Payload 정의가 없습니다. tools\build_installer_ko240.py 로 빌드하세요 (/DPayload=<payload 폴더>).
#endif
#ifndef OrigList
  #error OrigList 정의가 없습니다 (공식 2.4.0 원본 실행 파일의 SHA256).
#endif
#ifndef PatchHash
  #error PatchHash 정의가 없습니다 (이 패치 실행 파일의 SHA256).
#endif
#ifndef PrevPatchList
  #error PrevPatchList 정의가 없습니다 (이전 한글 패치가 없으면 /DPrevPatchList= 로 비워 둡니다).
#endif
#ifndef OldVerList
  #error OldVerList 정의가 없습니다 (2.3.1 이하 원본·한글 패치의 SHA256 목록).
#endif
#ifndef CatalogHash
  #error CatalogHash 정의가 없습니다 (공식 2.4.0 _internal\assets\locales\zh-CN.json 의 SHA256).
#endif
#ifndef PackHash
  #error PackHash 정의가 없습니다 (ko-KR.json 의 SHA256).
#endif
#ifndef GuideKoList
  #error GuideKoList 정의가 없습니다 (한국어 튜토리얼 이미지 1..7.png 의 SHA256 7개).
#endif
#ifndef GuideZhList
  #error GuideZhList 정의가 없습니다 (공식 튜토리얼 이미지 1..7.png 의 SHA256 7개).
#endif

; ISPP 주의: 전처리 변수는 모두 여기서 먼저 #define 하고, 그 뒤로는 #expr 대입으로만 바꾼다. ISCC 6.7.3 에서는 #sub 를
; 한 번 부른 뒤의 #define 이 전역 변수를 바꾸지 않고 따로 남아서, 나중에 부르는 #sub 가 옛 값을 본다.
#define I 0
#define KoPrivileges "admin"
#define KoOutputSuffix ""
#define KoOldVerList OldVerList
#define KoHexDigits "0123456789abcdef"
#define KoCheckName ""
#define KoCheckList ""
#define KoCheckMin 0
#define KoCheckMax 0
#define KoCheckI 0

; 해시 목록 형식 검사: 소문자 16진 64자리, 쉼표 하나로 구분, 개수는 Min..Max (Min 이 0 이면 비어 있어도 된다)
#sub KoCheckChar
  #if KoCheckI % 65 == 0
    #if Copy(KoCheckList, KoCheckI, 1) != ","
      #pragma error KoCheckName + ": 해시는 쉼표 하나로 구분해야 합니다 (" + Str(KoCheckI) + "번째 글자)"
    #endif
  #elif Pos(Copy(KoCheckList, KoCheckI, 1), KoHexDigits) == 0
    #pragma error KoCheckName + ": 소문자 16진 SHA-256 이 아닙니다 (" + Str(KoCheckI) + "번째 글자)"
  #endif
#endsub
#sub KoCheckHashList
  #if Len(KoCheckList) == 0
    #if KoCheckMin > 0
      #pragma error KoCheckName + ": 비어 있으면 안 됩니다"
    #endif
  #else
    #if (Len(KoCheckList) + 1) % 65 != 0
      #pragma error KoCheckName + ": 길이가 SHA-256 목록이 아닙니다 (" + Str(Len(KoCheckList)) + "자)"
    #endif
    #if (Len(KoCheckList) + 1) / 65 < KoCheckMin || (Len(KoCheckList) + 1) / 65 > KoCheckMax
      #pragma error KoCheckName + ": 해시 개수가 " + Str(KoCheckMin) + ".." + Str(KoCheckMax) + " 이 아닙니다"
    #endif
    #for {KoCheckI = 1; KoCheckI <= Len(KoCheckList); KoCheckI++} KoCheckChar
  #endif
#endsub
#define KoCheck(str Name, str List, int Min, int Max) \
  KoCheckName = Name, KoCheckList = List, KoCheckMin = Min, KoCheckMax = Max, KoCheckHashList
#expr KoCheck("OrigList", OrigList, 1, 16)
#expr KoCheck("PatchHash", PatchHash, 1, 1)
; 빈 정의(/DPrevPatchList=)는 void 라서 문자열로 바꿔 넘긴다
#expr KoCheck("PrevPatchList", "" + PrevPatchList, 0, 64)
#expr KoCheck("OldVerList", OldVerList, 1, 64)
#expr KoCheck("CatalogHash", CatalogHash, 1, 1)
#expr KoCheck("PackHash", PackHash, 1, 1)
#expr KoCheck("GuideKoList", GuideKoList, 7, 7)
#expr KoCheck("GuideZhList", GuideZhList, 7, 7)
#if Pos(PatchHash, OrigList + "," + PrevPatchList + "," + OldVerList) > 0
  #error PatchHash 가 OrigList, PrevPatchList 또는 OldVerList 에 들어 있습니다.
#endif

; ---- 시험판 (/DTestBuild=1): 출시본과 PrivilegesRequired, OutputBaseFilename 두 줄만 다르다 -------------------------
#ifdef TestBuild
  #if TestBuild != "1"
    #error TestBuild 는 1 만 쓸 수 있습니다 (/DTestBuild=1).
  #endif
  #expr KoPrivileges = "lowest"
  #expr KoOutputSuffix = "_TEST"
#endif
#ifdef TestOldVerHash
  #ifndef TestBuild
    #error TestOldVerHash 는 /DTestBuild=1 과 함께만 쓸 수 있습니다 (출시본에는 시험용 해시를 넣지 않는다).
  #endif
  #expr KoCheck("TestOldVerHash", TestOldVerHash, 1, 1)
  #if Pos(TestOldVerHash, OrigList + "," + PatchHash + "," + PrevPatchList + "," + OldVerList) > 0
    #error TestOldVerHash 가 이미 다른 목록에 들어 있습니다.
  #endif
  #expr KoOldVerList = OldVerList + "," + TestOldVerHash
  #expr KoOutputSuffix = KoOutputSuffix + "_OLDVERHASH"
#endif

[Setup]
AppId={{6F1B4A8C-2D53-4E77-9C21-0A5E8F3B7D14}
AppName=NTE Drive Calc 한국어 패치
AppVersion={#AppVer}
AppPublisher=NTE Drive Calc Korean patch contributors
AppCopyright=AGPL-3.0. 원저작물: NTE Drive Calc contributors
AppSupportURL=https://github.com/LuinDe/NTE-Drive-Calc-KO
VersionInfoDescription=NTE Drive Calc {#AppVer} 한국어 UI 패치 설치
VersionInfoProductName=NTE Drive Calc Korean Patch
VersionInfoVersion={#AppVer}.0
VersionInfoCopyright=AGPL-3.0

; 설치 폴더는 코드가 찾아낸 값을 쓴다. 사용자에게 묻지 않는다.
; UsePreviousAppDir=no: 레지스트리의 예전 설치 위치가 코드가 검사한 폴더를 덮어쓰지 못하게 한다.
DefaultDirName={code:GetInstallDir}
CreateAppDir=yes
UsePreviousAppDir=no
Uninstallable=no
PrivilegesRequired={#KoPrivileges}
ArchitecturesInstallIn64BitMode=x64compatible

; 더블클릭 한 번으로 끝나도록 마법사 페이지를 전부 걷어낸다 (진행바 + 완료 화면만 남음)
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableReadyMemo=yes
AllowNoIcons=yes

; 실행 중인 앱은 재시작 관리자로 닫는다 (taskkill 같은 외부 도구를 쓰지 않는다).
; 필터는 공식 2.4.0 설치 파일과 같다. 재시작 관리자는 설치하는 파일만 사용 중인지 보므로, 실제로 닫히는 것은
; NTE_Drive_Calc.exe 를 쓰는 프로세스다. 패치는 _internal 의 nte-*.exe 를 바꾸지 않는다.
CloseApplications=yes
CloseApplicationsFilter=NTE_Drive_Calc.exe,nte-mod-loader.exe,nte-core.exe,nte-analysis-core.exe
RestartApplications=no

WizardStyle=modern
SetupIconFile={#Payload}\app_icon.ico
OutputBaseFilename=NTE_Drive_Calc_{#AppVer}_KO_Patch_Setup{#KoOutputSuffix}
Compression=lzma2/max
SolidCompression=yes
; 설치되는 파일의 시각을 UTC 로 저장한다 (빌드 컴퓨터의 시간대와 상관없이 같은 설치 파일이 나오도록)
TimeStampsInUTC=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"

[Files]
Source: "{#Payload}\{#AppExe}";        DestDir: "{app}";                Flags: ignoreversion
; 언어 팩: 업스트림은 {데이터 루트}\config\locales 의 *.json 만 고를 수 있게 보여 준다 (LocaleFiles.available)
Source: "{#Payload}\ko-KR.json";       DestDir: "{app}\config\locales"; Flags: ignoreversion
; 한국어 자동 선택 표시 (내용은 읽지 않는다). 설치·재설치 때마다 다시 둔다.
Source: "{#Payload}\select_locale";    DestDir: "{app}\ko_patch";       Flags: ignoreversion
Source: "{#Payload}\README.txt";       DestDir: "{app}\ko_patch";       Flags: ignoreversion
Source: "{#Payload}\LICENSE.txt";      DestDir: "{app}\ko_patch";       Flags: ignoreversion
Source: "{#Payload}\SOURCE_OFFER.txt"; DestDir: "{app}\ko_patch";       Flags: ignoreversion
Source: "{#Payload}\NOTICE.txt";       DestDir: "{app}\ko_patch";       Flags: ignoreversion
; 튜토리얼 이미지: 두 곳 중 있는 곳 모두에 들어간다 (2.4.0 원본 7장은 2.3.1 과 같다)
#sub GuideRow
Source: "{#Payload}\g{#I}.png"; DestDir: "{app}\_internal\config\templates\guide"; DestName: "{#I}.png"; Flags: ignoreversion; Check: GuideInternal
Source: "{#Payload}\g{#I}.png"; DestDir: "{app}\config\templates\guide";           DestName: "{#I}.png"; Flags: ignoreversion; Check: GuidePlain
#endsub
#for {I = 1; I <= 7; I++} GuideRow

[Run]
; 2.4.0 실행 파일은 매니페스트가 requireAdministrator 이고(업스트림 build_exe.py --uac-admin), 시작할 때 토큰이 High
; 무결성이 아니면 runas 로 한 번 다시 시작한다(src\ui\startup\process_privileges.py). postinstall 항목은 기본적으로
; 설치를 시작한 원래 사용자(관리자 권한 없음) 권한으로 CreateProcess 를 쓰므로, 2.3.1 처럼 쓰면 이 실행 파일은
; 오류 740(권한 상승 필요)으로 시작하지 못한다. runascurrentuser 는 관리자 권한으로 실행 중인 설치 프로그램의 토큰을
; 그대로 물려주고, shellexec + Verb runas 는 셸이 매니페스트의 권한 요청을 처리하게 한다. 이미 관리자 권한인
; 프로세스에서는 UAC 창이 다시 뜨지 않는다. 공식 2.4.0 설치 파일과 같은 형식이다(업스트림 build_installer.py).
; 앱 내부의 재시작 표시(--admin-restarted)는 넘기지 않는다. 자동(무인) 설치에서는 실행하지 않는다.
Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Verb: "runas"; Description: "지금 NTE Drive Calc 실행"; Flags: shellexec nowait postinstall skipifsilent runascurrentuser

[Code]
const
  HashOrig      = '{#OrigList}';
  HashPatch     = '{#PatchHash}';
  HashPrevPatch = '{#PrevPatchList}';
  HashOldVer    = '{#KoOldVerList}';
  HashCatalog   = '{#CatalogHash}';
  HashPack      = '{#PackHash}';
  HashGuideKo   = '{#GuideKoList}';
  HashGuideZh   = '{#GuideZhList}';
  { 공식 2.4.0 설치 파일의 제거 항목 (업스트림 build_installer.py APP_ID) }
  OfficialUninstallKey = 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{D7DA28BE-8A19-4E05-9216-3F16C4C2C820}_is1';
  CatalogRel = '_internal\assets\locales\zh-CN.json';
  PackRel    = 'config\locales\ko-KR.json';
  MarkerRel  = 'ko_patch\select_locale';
  { 복원이 'locale' 을 ko-KR -> zh-CN 으로 바꿨다는 표시 (다음 설치가 ko-KR 로 되돌린다. 내용은 읽지 않는다) }
  RestoredRel = 'ko_patch\restored_locale';
  PrefsRel   = 'config\global_ui_preferences.json';
  { 업스트림 LocalPreferencesStore 가 읽는 최대 크기 (json_store.py MAX_PREFERENCES_BYTES) }
  MaxPrefsBytes = 65536;

var
  InstallDir: String;
  State: String;     { original | current | prevpatch | oldver | 빈 문자열 }
  ExeHash: String;   { InitializeSetup 에서 본 실행 파일 해시 }

procedure KoLog(S: String);
begin
  Log('KO patch: ' + S);
end;

function YesNo(Value: Boolean): String;
begin
  if Value then Result := 'yes' else Result := 'no';
end;

function GetInstallDir(Param: String): String;
begin
  Result := InstallDir;
end;

function GuideInternal(): Boolean;
begin
  Result := DirExists(ExpandConstant('{app}') + '\_internal\config\templates\guide');
end;

function GuidePlain(): Boolean;
begin
  Result := DirExists(ExpandConstant('{app}') + '\config\templates\guide');
end;

{ 쉼표로 구분한 해시 목록에 들어 있는지 (빈 목록이면 항상 거짓) }
function InList(Hash, List: String): Boolean;
begin
  Result := (Hash <> '') and (List <> '') and (Pos(',' + Hash + ',', ',' + List + ',') > 0);
end;

function FileSha256(Path: String): String;
begin
  Result := '';
  if not FileExists(Path) then exit;
  try
    Result := Lowercase(GetSHA256OfFile(Path));
  except
    Result := '';
  end;
end;

{ 명령줄에 /RESTORE 같은 스위치가 그대로 있는지 (대소문자 무시) }
function HasSwitch(Name: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Name) = 0 then
    begin
      Result := True;
      exit;
    end;
end;

procedure Refuse(Reason, Msg: String);
begin
  KoLog('refused reason=' + Reason + ' (nothing was changed)');
  SuppressibleMsgBox(Msg, mbError, MB_OK, IDOK);
end;

{ ---- 설치 폴더 찾기 ---------------------------------------------------------------------------------------------- }

function DirFromKey(Root: Integer; Key: String): String;
var
  Loc: String;
begin
  Result := '';
  if RegQueryStringValue(Root, Key, 'InstallLocation', Loc) then
  begin
    Loc := RemoveBackslashUnlessRoot(Trim(Loc));
    if (Loc <> '') and FileExists(Loc + '\{#AppExe}') then
      Result := Loc;
  end;
end;

function DirFromUninstallKey(Root: Integer; Key: String): String;
var
  Names: TArrayOfString;
  I: Integer;
begin
  Result := '';
  if not RegGetSubkeyNames(Root, Key, Names) then exit;
  for I := 0 to GetArrayLength(Names) - 1 do
  begin
    Result := DirFromKey(Root, Key + '\' + Names[I]);
    if Result <> '' then exit;
  end;
end;

function FindInstallDir(): String;
var
  P: String;
begin
  P := ExpandConstant('{commonpf}\NTE Drive Calc');
  if FileExists(P + '\{#AppExe}') then begin Result := P; exit; end;

  P := ExpandConstant('{localappdata}\Programs\NTE Drive Calc');
  if FileExists(P + '\{#AppExe}') then begin Result := P; exit; end;

  Result := DirFromKey(HKLM, OfficialUninstallKey);
  if Result <> '' then exit;
  Result := DirFromKey(HKCU, OfficialUninstallKey);
  if Result <> '' then exit;
  Result := DirFromUninstallKey(HKLM, 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall');
  if Result <> '' then exit;
  Result := DirFromUninstallKey(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall');
  if Result <> '' then exit;
  Result := DirFromUninstallKey(HKCU, 'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall');
end;

// ---- 튜토리얼 이미지 ------------------------------------------------------------------------------------------------
// 두 곳: 0 = 설치 폴더\_internal\config\templates (배포판 묶음), 1 = 설치 폴더\config\templates (데이터 루트 사본,
// 2.4.0 이 읽는 곳). 곳마다 guide 옆에 guide_zh 백업을 처음 한 번만 만들고 덮어쓰지 않는다. 공식 이미지와 한국어
// 이미지는 해시로 가린다: 백업할 이미지나 guide_zh 의 이미지가 한국어(예전 패치)이면 다른 곳의 공식 이미지를 대신 쓰고,
// 복원 때 백업에 없던 한국어 이미지도 다른 곳의 공식 이미지로 바꾼다. 복원은 guide_zh 에 있는 이름만 덮어쓰므로,
// guide_zh 에 없는 파일(사용자가 더한 것)은 그대로 남는다.

function TemplatesDir(Index: Integer): String;
begin
  if Index = 0 then
    Result := InstallDir + '\_internal\config\templates'
  else
    Result := InstallDir + '\config\templates';
end;

function PlaceName(Index: Integer): String;
begin
  if Index = 0 then
    Result := '_internal\config\templates'
  else
    Result := 'config\templates';
end;

function IsFile(FR: TFindRec): Boolean;
begin
  Result := (FR.Attributes and FILE_ATTRIBUTE_DIRECTORY) = 0;
end;

{ 다른 곳에 있는 공식(중국어) 이미지 Name 의 경로: 그곳의 guide_zh, 다음으로 guide. 해시가 공식 이미지일 때만. 없으면 ''. }
function OfficialCopy(Index: Integer; Name: String): String;
var
  Other: String;
begin
  Other := TemplatesDir(1 - Index);
  Result := Other + '\guide_zh\' + Name;
  if InList(FileSha256(Result), HashGuideZh) then exit;
  Result := Other + '\guide\' + Name;
  if InList(FileSha256(Result), HashGuideZh) then exit;
  Result := '';
end;

{ guide_zh 백업을 만든다 (이미 있으면 그대로 둔다). 백업을 끝내지 못하면 False (반쯤 만든 guide_zh 는 지운다). }
function BackupGuide(Index: Integer): Boolean;
var
  Guide, Zh, Src: String;
  FR: TFindRec;
  Copied, FromOther, Skipped, Failed: Integer;
begin
  Result := True;
  Guide := TemplatesDir(Index) + '\guide';
  Zh := TemplatesDir(Index) + '\guide_zh';
  if not DirExists(Guide) then
  begin
    KoLog('guide backup ' + PlaceName(Index) + ': no guide folder, nothing to back up');
    exit;
  end;
  if DirExists(Zh) then
  begin
    KoLog('guide backup ' + PlaceName(Index) + ': guide_zh exists, kept unchanged');
    exit;
  end;
  if not CreateDir(Zh) then
  begin
    KoLog('guide backup ' + PlaceName(Index) + ': guide_zh could not be created');
    Result := False;
    exit;
  end;
  Copied := 0;
  FromOther := 0;
  Skipped := 0;
  Failed := 0;
  if FindFirst(Guide + '\*.png', FR) then
  try
    repeat
      if IsFile(FR) then
      begin
        Src := Guide + '\' + FR.Name;
        if InList(FileSha256(Src), HashGuideKo) then
        begin
          { 예전 패치가 남긴 한국어 이미지: 원본 대신 다른 곳의 공식 이미지를 백업한다 }
          Src := OfficialCopy(Index, FR.Name);
          if Src = '' then
            KoLog('guide backup ' + PlaceName(Index) + ': ' + FR.Name + ' is a Korean image and no official copy was found; not backed up')
          else
            FromOther := FromOther + 1;
        end;
        if Src = '' then
          Skipped := Skipped + 1
        else if CopyFile(Src, Zh + '\' + FR.Name, False) then
          Copied := Copied + 1
        else
        begin
          Failed := Failed + 1;
          KoLog('guide backup ' + PlaceName(Index) + ': ' + FR.Name + ' could not be copied');
        end;
      end;
    until not FindNext(FR);
  finally
    FindClose(FR);
  end;
  { Inno 는 [Code] 안에서도 '[' 로 시작하는 줄을 섹션 머리로 읽으므로 인수 목록을 줄 끝에서 연다 }
  KoLog(Format('guide backup %s: guide_zh created (%d files, %d of them official copies from the other place, %d skipped, %d failed)', [
               PlaceName(Index), Copied, FromOther, Skipped, Failed]));
  if Failed > 0 then
  begin
    DelTree(Zh, True, True, True);
    KoLog('guide backup ' + PlaceName(Index) + ': incomplete guide_zh removed');
    Result := False;
  end;
end;

procedure RestoreGuide(Index: Integer);
var
  Guide, Zh, Src: String;
  FR: TFindRec;
  FromZh, FromOther, Left: Integer;
begin
  Guide := TemplatesDir(Index) + '\guide';
  Zh := TemplatesDir(Index) + '\guide_zh';
  if not DirExists(Guide) then
  begin
    KoLog('restore: guide ' + PlaceName(Index) + ': no guide folder, skipped');
    exit;
  end;
  FromZh := 0;
  FromOther := 0;
  Left := 0;
  if not DirExists(Zh) then
    KoLog('restore: guide ' + PlaceName(Index) + ': no guide_zh backup')
  else if FindFirst(Zh + '\*.png', FR) then
  try
    repeat
      if IsFile(FR) then
      begin
        Src := Zh + '\' + FR.Name;
        { 예전 패치가 한국어 이미지를 백업해 둔 경우에는 다른 곳의 공식 이미지를 쓴다 }
        if InList(FileSha256(Src), HashGuideKo) then
          Src := OfficialCopy(Index, FR.Name);
        if Src = '' then
          KoLog('restore: guide ' + PlaceName(Index) + ': guide_zh\' + FR.Name + ' is a Korean image; not used')
        else if CopyFile(Src, Guide + '\' + FR.Name, False) then
          FromZh := FromZh + 1
        else
          KoLog('restore: guide ' + PlaceName(Index) + ': ' + FR.Name + ' could not be restored');
      end;
    until not FindNext(FR);
  finally
    FindClose(FR);
  end;
  { 백업이 없거나 백업에 없던 한국어 이미지(예: 패치 뒤 처음 실행할 때 _internal 에서 채워진 데이터 루트 사본)는
    다른 곳의 공식 이미지로 바꾼다. 해시가 한국어 이미지인 파일만 바꾼다. }
  if FindFirst(Guide + '\*.png', FR) then
  try
    repeat
      if IsFile(FR) then
        if InList(FileSha256(Guide + '\' + FR.Name), HashGuideKo) then
        begin
          Src := OfficialCopy(Index, FR.Name);
          if (Src <> '') and CopyFile(Src, Guide + '\' + FR.Name, False) then
            FromOther := FromOther + 1
          else
          begin
            Left := Left + 1;
            KoLog('restore: guide ' + PlaceName(Index) + ': ' + FR.Name + ' is still the Korean image (no official copy found)');
          end;
        end;
    until not FindNext(FR);
  finally
    FindClose(FR);
  end;
  KoLog(Format('restore: guide %s: %d from guide_zh, %d Korean images replaced by official copies from the other place, %d Korean images left', [
               PlaceName(Index), FromZh, FromOther, Left]));
end;

{ ---- global_ui_preferences.json 의 'locale' --------------------------------------------------------------------------
  업스트림 LocalPreferencesStore 는 json.dumps(indent=2, ensure_ascii=False) + 줄바꿈으로 쓴다. 그래서 최상위 키는
  줄 맨 앞의 공백 두 칸 뒤에 '"locale": "ko-KR"' 로 있다. 파일을 바이트 그대로 읽어 값의 다섯 글자만 바꾼다
  (같은 길이, ASCII). 이 모양이 아니면(키가 여러 번 나옴, 다른 들여쓰기, 한 줄로 줄인 JSON 등) 손대지 않는다.
  복원은 ko-KR -> zh-CN 으로, 복원 뒤 다시 설치할 때는 (ko_patch\restored_locale 이 있을 때만) zh-CN -> ko-KR 로
  같은 함수(SwapLocale)가 같은 검사를 거쳐 바꾼다. }

function BytesAt(const S: AnsiString; P: Integer; const Needle: AnsiString): Boolean;
var
  I: Integer;
begin
  Result := False;
  if (P < 1) or (P + Length(Needle) - 1 > Length(S)) then exit;
  for I := 1 to Length(Needle) do
    if S[P + I - 1] <> Needle[I] then exit;
  Result := True;
end;

{ Needle 이 나오는 횟수, First = 처음 나온 위치 }
function CountBytes(const S: AnsiString; const Needle: AnsiString; var First: Integer): Integer;
var
  P: Integer;
begin
  Result := 0;
  First := 0;
  for P := 1 to Length(S) - Length(Needle) + 1 do
    if BytesAt(S, P, Needle) then
    begin
      if Result = 0 then First := P;
      Result := Result + 1;
    end;
end;

// 값 바로 뒤가 쉼표 + 줄바꿈이거나, 줄바꿈 + 닫는 중괄호인지 (CRLF 도 허용)
function EndsMember(const S: AnsiString; Q: Integer): Boolean;
begin
  Result := BytesAt(S, Q, ',' + #10) or BytesAt(S, Q, ',' + #13#10) or
            BytesAt(S, Q, #10 + '}') or BytesAt(S, Q, #13#10 + '}');
end;

{ 최상위 'locale' 이 FromLoc 이면 ToLoc 으로 바꾼다. 바꿨으면 True. 두 값은 같은 길이의 ASCII 다 ('ko-KR', 'zh-CN').
  Step 은 로그 줄의 머리 ('restore' 또는 'repatch'). }
function SwapLocale(Step: String; FromLoc, ToLoc: AnsiString): Boolean;
var
  Path: String;
  S, Check: AnsiString;
  N, P, Start, I: Integer;
begin
  Result := False;
  Path := InstallDir + '\' + PrefsRel;
  if not FileExists(Path) then
  begin
    KoLog(Step + ': preferences ' + PrefsRel + ' absent, nothing to change');
    exit;
  end;
  if not LoadStringFromFile(Path, S) then
  begin
    KoLog(Step + ': preferences ' + PrefsRel + ' could not be read; left unchanged');
    exit;
  end;
  if Length(S) > MaxPrefsBytes then
  begin
    KoLog(Step + ': preferences unexpected shape (larger than 64 KiB); left unchanged');
    exit;
  end;
  { UTF-8 BOM 은 바이트 값으로 본다 (AnsiString 변환을 거치지 않게) }
  Start := 1;
  if (Length(S) >= 3) and (Ord(S[1]) = $EF) and (Ord(S[2]) = $BB) and (Ord(S[3]) = $BF) then Start := 4;
  if not BytesAt(S, Start, '{') then
  begin
    KoLog(Step + ': preferences unexpected shape (not a JSON object); left unchanged');
    exit;
  end;
  N := CountBytes(S, '"locale"', P);
  if N = 0 then
  begin
    KoLog(Step + ': preferences have no locale key; left unchanged');
    exit;
  end;
  if N > 1 then
  begin
    KoLog(Format('%s: preferences unexpected shape ("locale" appears %d times); left unchanged', [Step, N]));
    exit;
  end;
  if not (BytesAt(S, P - 3, #10 + '  ') and BytesAt(S, P + 8, ': "')) then
  begin
    KoLog(Step + ': preferences unexpected shape (locale is not a top-level key in the indent-2 layout); left unchanged');
    exit;
  end;
  { P+8 .. P+10 은 ': "', 값은 P+11 부터 (다섯 글자면 P+11 .. P+15), 닫는 따옴표 바로 뒤가 P+12+길이 }
  if not (BytesAt(S, P + 8, ': "' + FromLoc + '"') and EndsMember(S, P + 12 + Length(FromLoc))) then
  begin
    if BytesAt(S, P + 8, ': "' + ToLoc + '"') then
      KoLog(Step + ': preferences locale is ' + ToLoc + '; left unchanged')
    else
      KoLog(Step + ': preferences locale is not ' + FromLoc + '; left unchanged');
    exit;
  end;
  for I := 1 to Length(ToLoc) do
    S[P + 10 + I] := ToLoc[I];
  if not SaveStringToFile(Path, S, False) then
  begin
    KoLog(Step + ': preferences could not be written');
    exit;
  end;
  if LoadStringFromFile(Path, Check) and (Length(Check) = Length(S)) and BytesAt(Check, P + 8, ': "' + ToLoc + '"') then
  begin
    KoLog(Step + ': preferences locale ' + FromLoc + ' -> ' + ToLoc);
    Result := True;
  end
  else
    KoLog(Step + ': preferences written but the check after writing failed');
end;

{ ---- 원본으로 복원 ------------------------------------------------------------------------------------------------ }

{ 이 패치가 넣은 파일을 지운다. Shipped(이 패치가 넣은 파일의 해시)가 비어 있지 않으면 해시가 그 값일 때만 지우고,
  다르거나 읽지 못하면(사용자가 고친 파일) 그대로 둔다. 돌려주는 값: 'absent', 'deleted', 'kept', 'failed'. }
function RemovePatchFile(Rel, What, Shipped: String): String;
var
  P, H, Note: String;
begin
  P := InstallDir + '\' + Rel;
  if not FileExists(P) then
  begin
    KoLog('restore: ' + What + ' ' + Rel + ' absent');
    Result := 'absent';
    exit;
  end;
  H := FileSha256(P);
  Note := '';
  if Shipped <> '' then
  begin
    if H = '' then
    begin
      KoLog('restore: ' + What + ' ' + Rel + ' kept (could not be read)');
      Result := 'kept';
      exit;
    end;
    if H <> Shipped then
    begin
      KoLog('restore: ' + What + ' ' + Rel + ' kept (modified: sha256=' + H + ' is not the shipped file)');
      Result := 'kept';
      exit;
    end;
    Note := ' shipped=yes';
  end;
  if DeleteFile(P) then
  begin
    KoLog('restore: ' + What + ' ' + Rel + ' deleted (sha256=' + H + Note + ')');
    Result := 'deleted';
  end
  else
  begin
    KoLog('restore: ' + What + ' ' + Rel + ' could not be deleted');
    Result := 'failed';
  end;
end;

{ 복원이 'locale' 을 ko-KR -> zh-CN 으로 바꿨을 때만 부른다. 다음 설치가 이 표시를 보고 ko-KR 로 되돌린다. }
procedure WriteRestoredMarker();
var
  P: String;
begin
  P := InstallDir + '\' + RestoredRel;
  if ForceDirectories(ExtractFileDir(P)) and SaveStringToFile(P, 'ko-KR -> zh-CN' + #13#10, False) then
    KoLog('restore: marker ' + RestoredRel + ' written')
  else
    KoLog('restore: marker ' + RestoredRel + ' could not be written');
end;

{ 백업을 확인한 뒤 부른다. 실행 파일을 되돌리지 못하면 다른 것은 바꾸지 않는다.
  PackState: 언어 팩에 한 일 (RemovePatchFile 이 돌려준 값). }
function RestoreOriginal(var LocaleReset: Boolean; var PackState: String): Boolean;
var
  I: Integer;
begin
  LocaleReset := False;
  PackState := '';
  Result := CopyFile(InstallDir + '\{#BackupExe}', InstallDir + '\{#AppExe}', False);
  if not Result then
  begin
    KoLog('restore: exe could not be replaced (is the program running?); nothing else was changed');
    exit;
  end;
  KoLog('restore: exe <- {#BackupExe} sha256=' + FileSha256(InstallDir + '\{#AppExe}'));
  for I := 0 to 1 do
    RestoreGuide(I);
  { 언어 팩은 이 패치가 넣은 그대로일 때만 지운다. 남겼을 때도 아래 'locale' 단계는 똑같이 한다. }
  PackState := RemovePatchFile(PackRel, 'pack', HashPack);
  RemovePatchFile(MarkerRel, 'marker', '');
  LocaleReset := SwapLocale('restore', 'ko-KR', 'zh-CN');
  if LocaleReset then
    WriteRestoredMarker()
  else if FileExists(InstallDir + '\' + RestoredRel) then
    KoLog('restore: locale not changed; the marker ' + RestoredRel + ' of an earlier restore is kept')
  else
    KoLog('restore: locale not changed; no marker ' + RestoredRel + ' written');
  KoLog('restore result=ok');
end;

{ 원본(중국어)으로 복원. 백업이 이 버전의 공식 원본일 때만 되돌린다 -
  예전 버전의 백업을 2.4.0 폴더에 넣으면 프로그램이 깨지기 때문이다. }
procedure TryRestore();
var
  BackupHash, Msg, PackState: String;
  LocaleReset: Boolean;
begin
  KoLog('restore requested state=' + State);
  if not FileExists(InstallDir + '\{#BackupExe}') then
  begin
    KoLog('restore refused: {#BackupExe} is missing (nothing was changed)');
    SuppressibleMsgBox('백업 파일 {#BackupExe} 이 없어 복원할 수 없습니다.' #13#10#13#10
                     + '공식 {#AppVer} 설치 파일을 다시 실행하면 원본으로 돌아갑니다.', mbError, MB_OK, IDOK);
    exit;
  end;
  BackupHash := FileSha256(InstallDir + '\{#BackupExe}');
  if not InList(BackupHash, HashOrig) then
  begin
    KoLog('restore refused: backup sha256=' + BackupHash + ' is not the official {#AppVer} exe (nothing was changed)');
    SuppressibleMsgBox('백업 파일 {#BackupExe} 이 공식 {#AppVer} 원본이 아니라서 복원하지 않았습니다.' #13#10
                     + '(이전 버전의 백업이 남아 있는 경우입니다.)' #13#10#13#10
                     + '공식 {#AppVer} 설치 파일을 다시 실행하면 원본으로 돌아갑니다.' #13#10#13#10
                     + '백업 해시: ' + BackupHash, mbError, MB_OK, IDOK);
    exit;
  end;
  KoLog('restore: backup sha256=' + BackupHash + ' is the official {#AppVer} exe');
  if RestoreOriginal(LocaleReset, PackState) then
  begin
    if PackState = 'kept' then
      Msg := '원본(중국어) 실행 파일과 튜토리얼 이미지로 되돌렸습니다.' #13#10
           + '한국어 언어 팩(' + PackRel + ')은 이 패치가 넣은 파일과 내용이 달라 지우지 않았습니다.'
    else if PackState = 'failed' then
      Msg := '원본(중국어) 실행 파일과 튜토리얼 이미지로 되돌렸지만 한국어 언어 팩(' + PackRel + ')은 지우지 못했습니다.'
    else
      Msg := '원본(중국어) 실행 파일과 튜토리얼 이미지로 되돌리고 한국어 언어 팩을 지웠습니다.';
    if LocaleReset then
      Msg := Msg + #13#10 + '화면 언어도 중국어(简体中文)로 되돌렸습니다 (그대로 두면 이 패치를 다시 설치할 때 한국어로 돌아갑니다).';
    SuppressibleMsgBox(Msg + #13#10#13#10 + InstallDir, mbInformation, MB_OK, IDOK);
  end
  else
    SuppressibleMsgBox('복원에 실패했습니다. NTE Drive Calc 가 실행 중이면 종료한 뒤 다시 시도해 주세요.', mbError, MB_OK, IDOK);
end;

{ ---- 설치 전 검사 -------------------------------------------------------------------------------------------------- }

function ManifestOk(): Boolean;
var
  Dist, Files: Boolean;
begin
  Dist := FileExists(InstallDir + '\distribution.json') or DirExists(InstallDir + '\distribution.json');
  Files := FileExists(InstallDir + '\release-files.json') or DirExists(InstallDir + '\release-files.json');
  KoLog('manifest check: distribution.json=' + YesNo(Dist) + ' release-files.json=' + YesNo(Files));
  Result := not (Dist or Files);
  if not Result then
    Refuse('manifest',
           '이 폴더에는 distribution.json 또는 release-files.json 이 있습니다.' #13#10#13#10
         + '공식 설치판이 아닌 배포판(휴대용 등)입니다. 이 배포판은 시작할 때 파일 목록으로 실행 파일을 검사하므로, '
         + '실행 파일을 바꾸면 프로그램이 시작하지 않습니다. 아무것도 바꾸지 않고 설치를 중단했습니다.' #13#10#13#10
         + '공식 {#AppVer} 설치 파일로 설치한 폴더에서 이 파일을 실행해 주세요.' #13#10
         + '(공식 {#AppVer} 설치 파일: https://github.com/NTE-tools/NTE-Drive-Calculator/releases/tag/{#AppVer})' #13#10#13#10
         + '폴더: ' + InstallDir);
end;

function CatalogOk(): Boolean;
var
  Hash: String;
begin
  Hash := FileSha256(InstallDir + '\' + CatalogRel);
  Result := (Hash <> '') and (Hash = HashCatalog);
  if Hash = '' then
    KoLog('catalog check: ' + CatalogRel + ' missing or unreadable expected=' + HashCatalog + ' result=missing')
  else if Result then
    KoLog('catalog check: ' + CatalogRel + ' sha256=' + Hash + ' result=ok')
  else
    KoLog('catalog check: ' + CatalogRel + ' sha256=' + Hash + ' expected=' + HashCatalog + ' result=mismatch');
  if not Result then
    Refuse('catalog',
           '공식 {#AppVer} 의 기본 언어 파일(_internal\assets\locales\zh-CN.json)이 이 패치가 만들어진 공식 {#AppVer} 의 것과 '
         + '달라서 설치를 중단했습니다. 아무것도 바꾸지 않았습니다.' #13#10
         + '한국어 언어 팩은 이 파일에 맞춰 검증한 것이라, 다른 파일에서는 프로그램이 언어 팩 전체를 쓰지 않습니다.' #13#10#13#10
         + '공식 {#AppVer} 을 다시 설치(복구)한 뒤 이 파일을 다시 실행해 주세요.' #13#10
         + '(공식 {#AppVer} 설치 파일: https://github.com/NTE-tools/NTE-Drive-Calculator/releases/tag/{#AppVer})' #13#10#13#10
         + '폴더: ' + InstallDir + #13#10 + '현재 해시: ' + Hash);
end;

function InitializeSetup(): Boolean;
var
  Exe, Picked: String;
  Answer: Integer;
  RestoreRequested: Boolean;
begin
  Result := False;
  RestoreRequested := HasSwitch('/RESTORE');
  KoLog('setup {#AppVer} restore=' + YesNo(RestoreRequested));

  { /TARGET="..." 로 설치 폴더를 직접 지정할 수 있다 (비표준 위치에 설치한 경우).
    Inno 가 예약해 둔 /DIR= 은 쓰지 않는다 - 그쪽은 설치 대상 폴더 상수를 직접 덮어써서, 코드가 검사한
    폴더와 파일이 실제로 설치되는 폴더가 어긋난다. 상대 경로나 '/' 가 섞인 경로는 전체 경로로 바꿔 둔다
    (PrepareToInstall 이 설치 대상 폴더 상수와 이 값을 비교한다). }
  InstallDir := Trim(ExpandConstant('{param:TARGET|}'));
  if InstallDir <> '' then
  begin
    InstallDir := RemoveBackslashUnlessRoot(ExpandFileName(InstallDir));
    if not FileExists(InstallDir + '\{#AppExe}') then
    begin
      Refuse('no_exe', '지정하신 폴더에 {#AppExe} 이 없습니다.' #13#10#13#10 + InstallDir);
      exit;
    end;
  end
  else
    InstallDir := FindInstallDir();
  if InstallDir = '' then
  begin
    if WizardSilent then
    begin
      Refuse('no_folder', 'NTE Drive Calc 설치 폴더를 찾지 못했습니다. /TARGET="<설치 폴더>" 로 지정해 주세요.');
      exit;
    end;
    Picked := '';
    if not BrowseForFolder(
         'NTE Drive Calc 설치 폴더를 찾지 못했습니다.' #13#10 '{#AppExe} 이 있는 폴더를 선택해 주세요.',
         Picked, False) then
    begin
      KoLog('no folder chosen (nothing was changed)');
      exit;
    end;
    InstallDir := RemoveBackslashUnlessRoot(Picked);
  end;

  Exe := InstallDir + '\{#AppExe}';
  if not FileExists(Exe) then
  begin
    Refuse('no_exe', '해당 폴더에 {#AppExe} 이 없습니다.' #13#10#13#10 + InstallDir);
    exit;
  end;

  ExeHash := FileSha256(Exe);
  if InList(ExeHash, HashOrig) then State := 'original'
  else if ExeHash = HashPatch then State := 'current'
  else if InList(ExeHash, HashPrevPatch) then State := 'prevpatch'
  else if InList(ExeHash, HashOldVer) then State := 'oldver'
  else State := '';
  KoLog('folder=' + InstallDir + ' sha256=' + ExeHash + ' state=' + State);

  if State = 'oldver' then
  begin
    Refuse('oldver',
           '이 패치는 NTE Drive Calc {#AppVer} 전용입니다.' #13#10#13#10
         + '지금 설치된 프로그램은 이전 버전(2.3.1 이하의 원본 또는 이전 한글 패치)입니다.' #13#10
         + '실행 파일만 바꾸면 프로그램이 깨지므로 아무것도 바꾸지 않고 설치를 중단했습니다.' #13#10#13#10
         + '프로그램을 공식 {#AppVer}로 먼저 업데이트한 뒤 이 파일을 다시 실행해 주세요.' #13#10
         + '(공식 {#AppVer} 설치 파일: https://github.com/NTE-tools/NTE-Drive-Calculator/releases/tag/{#AppVer})' #13#10#13#10
         + '폴더: ' + InstallDir);
    exit;
  end;

  if State = '' then
  begin
    Refuse('unknown',
           '이 패치는 NTE Drive Calc {#AppVer} 전용입니다.' #13#10#13#10
         + '설치된 실행 파일이 공식 {#AppVer} 원본도, 이 한글 패치도 아니어서 설치를 중단했습니다. 아무것도 바꾸지 않았습니다.' #13#10
         + '다국어판(Global) 같은 수정본이나 다른 버전이 설치되어 있거나, 파일이 손상된 경우입니다.' #13#10#13#10
         + '공식 {#AppVer} 을 설치(재설치)한 뒤 이 파일을 다시 실행해 주세요.' #13#10
         + '(공식 {#AppVer} 설치 파일: https://github.com/NTE-tools/NTE-Drive-Calculator/releases/tag/{#AppVer})' #13#10#13#10
         + '폴더: ' + InstallDir + #13#10 + '현재 해시: ' + ExeHash);
    exit;
  end;

  if RestoreRequested then
  begin
    TryRestore();
    exit;
  end;

  if State = 'current' then
  begin
    Answer := SuppressibleMsgBox('이미 최신 한글 패치가 적용되어 있습니다.' #13#10#13#10
                   + '[예]   다시 설치' #13#10
                   + '[아니요]  원본(중국어)으로 복원' #13#10
                   + '[취소]  닫기' #13#10#13#10
                   + '폴더: ' + InstallDir, mbConfirmation, MB_YESNOCANCEL, IDYES);
    if Answer = IDCANCEL then
    begin
      KoLog('closed by the user (nothing was changed)');
      exit;
    end;
    if Answer = IDNO then
    begin
      TryRestore();
      exit;
    end;
    KoLog('reinstall');
  end;

  if not ManifestOk() then exit;
  if not CatalogOk() then exit;
  Result := True;
end;

{ 실제로 파일을 쓰기 직전. 여기서 빈 문자열이 아닌 값을 돌려주면 설치가 멈춘다 (무인 설치는 종료 코드 7). }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Exe, Backup, OldBackup, Hash: String;
  I: Integer;
begin
  Result := '';
  if CompareText(RemoveBackslashUnlessRoot(ExpandConstant('{app}')), InstallDir) <> 0 then
  begin
    KoLog('prepare: install folder ' + ExpandConstant('{app}') + ' differs from the checked folder; stopped');
    Result := '설치 폴더가 검사한 폴더와 달라서 중단했습니다.' #13#10 + InstallDir;
    exit;
  end;
  Exe := InstallDir + '\{#AppExe}';
  Hash := FileSha256(Exe);
  if Hash <> ExeHash then
  begin
    KoLog('prepare: exe changed since the check (sha256=' + Hash + '); stopped');
    Result := '설치 도중 {#AppExe} 이 바뀌어 중단했습니다. 이 파일을 다시 실행해 주세요.';
    exit;
  end;
  { 원본 상태에서만 백업한다. 재설치 때 패치본으로 백업을 덮어쓰면 복원이 불가능해진다.
    2.3.1 한글 패치를 쓰다가 공식 2.4.0 으로 업데이트한 폴더에는 2.3.1 원본 백업이 남아 있으므로,
    여기서 2.4.0 원본으로 덮어써야 복원이 올바른 버전으로 된다. }
  Backup := InstallDir + '\{#BackupExe}';
  if State = 'original' then
  begin
    OldBackup := FileSha256(Backup);
    if not CopyFile(Exe, Backup, False) or not InList(FileSha256(Backup), HashOrig) then
    begin
      KoLog('backup: {#BackupExe} could not be written; stopped');
      Result := '원본 실행 파일을 {#BackupExe} 로 백업하지 못해 중단했습니다.' #13#10 + InstallDir;
      exit;
    end;
    if OldBackup = '' then
      KoLog('backup: {#BackupExe} <- official exe')
    else if OldBackup = Hash then
      KoLog('backup: {#BackupExe} <- official exe (it was already the official exe)')
    else
      KoLog('backup: {#BackupExe} <- official exe (replaced a stale backup sha256=' + OldBackup + ')');
  end
  else
    KoLog('backup: state=' + State + ', {#BackupExe} left as is (sha256=' + FileSha256(Backup) + ')');
  for I := 0 to 1 do
    if not BackupGuide(I) then
    begin
      Result := '튜토리얼 이미지를 guide_zh 로 백업하지 못해 중단했습니다.' #13#10 + TemplatesDir(I);
      exit;
    end;
end;

{ ---- 복원 뒤 다시 설치 ----------------------------------------------------------------------------------------------
  restored_locale(복원이 'locale' 을 ko-KR -> zh-CN 으로 바꿨다는 표시)이 있을 때만 'locale' 이 zh-CN 이면 ko-KR 로
  되돌린다. 다른 언어(복원 뒤 사용자가 고른 언어)면 그대로 둔다. 어느 쪽이든 표시를 지운다. 표시가 없으면 'locale' 에
  손대지 않는다. 파일을 다 넣은 뒤(ssPostInstall)에만 부른다: 거부되거나 중간에 멈춘 설치는 'locale' 을 바꾸지 않는다. }
procedure RepatchLocale();
var
  P: String;
begin
  P := InstallDir + '\' + RestoredRel;
  if not FileExists(P) then
  begin
    KoLog('repatch: no marker ' + RestoredRel + '; preferences not touched');
    exit;
  end;
  KoLog('repatch: marker ' + RestoredRel + ' found (an earlier restore set the locale ko-KR -> zh-CN)');
  SwapLocale('repatch', 'zh-CN', 'ko-KR');
  if DeleteFile(P) then
    KoLog('repatch: marker ' + RestoredRel + ' deleted')
  else
    KoLog('repatch: marker ' + RestoredRel + ' could not be deleted');
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Exe, Pack: String;
begin
  if CurStep = ssPostInstall then
  begin
    RepatchLocale();
    Exe := FileSha256(InstallDir + '\{#AppExe}');
    Pack := FileSha256(InstallDir + '\' + PackRel);
    KoLog('installed: exe sha256=' + Exe + ' patch=' + YesNo(Exe = HashPatch));
    KoLog('installed: pack ' + PackRel + ' sha256=' + Pack + ' shipped=' + YesNo(Pack = HashPack));
    KoLog('installed: marker ' + MarkerRel + ' present=' + YesNo(FileExists(InstallDir + '\' + MarkerRel)));
    KoLog('installed: guide _internal=' + YesNo(DirExists(TemplatesDir(0) + '\guide'))
        + ' data_root=' + YesNo(DirExists(TemplatesDir(1) + '\guide')));
    KoLog('install finished state=' + State);
  end;
end;
#ifdef SavePreprocessed
  #expr SaveToFile(SavePreprocessed)
#endif
