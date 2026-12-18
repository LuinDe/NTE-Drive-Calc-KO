# NTE Drive Calc 한국어 패치

[NTE Drive Calc](https://github.com/NTE-tools/NTE-Drive-Calculator) (异环 드라이브 계산기)를 한국어로 번역한 패치입니다.
원작자의 배포 허락은 첫 한국어 패치(2.2.1용, 2026-09-10 공개) 때 받은 것입니다.


현재 버전: **2.4.0** (공식 2.4.0 전용, 릴리스 `v2.4.0-ko`)

> **2026-12-18 안내: 공식 2.4.0용 한국어 패치 `v2.4.0-ko`를 공개했습니다.**
> 2.4.0부터 공식 프로그램에 언어 팩 기능이 생겨 패치 방식이 바뀌었습니다. 화면 문구는 한국어 언어 팩(`ko-KR.json`)으로,
> 게임 명칭·설명, 한글 검색, 게임 폴더 보호는 공식 실행 파일을 바탕으로 다시 만든 실행 파일로 제공합니다.
> 2.3.1용 패치(`v2.3.1-ko`)는 공식 2.3.1 전용이라 2.4.0에서는 쓸 수 없습니다.
> 2.4.0은 처음 실행할 때 데이터를 새 형식으로 바꾸고, 바뀐 데이터는 2.3.x에서 열 수 없습니다(아래 「주의」).

## 설치

1. 공식 프로그램 **2.4.0을 먼저 설치**하세요. 이 패치에는 원본 프로그램이 들어 있지 않습니다.
   → https://github.com/NTE-tools/NTE-Drive-Calculator/releases/tag/2.4.0 (`NTE_Drive_Calc_Setup_2.4.0.exe`)
2. [Releases](../../releases)에서 `NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe`를 받아 **더블클릭**합니다.
3. UAC 창에서 "예"를 누르면 끝입니다(관리자 권한이 필요합니다). 설치 폴더는 자동으로 찾고, 프로그램이 켜져 있으면 알아서 닫습니다.
   비표준 위치에 설치했다면 `NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe /TARGET="D:\내폴더\NTE Drive Calc"`
4. 프로그램을 실행하면 **한국어로 시작**합니다.

설치 파일은 패치된 실행 파일, 한국어 언어 팩(`config\locales\ko-KR.json`), 한국어 튜토리얼 이미지를 넣습니다.
원본 실행 파일은 `NTE_Drive_Calc.original.exe`로, 원본 튜토리얼 이미지는 `guide_zh` 폴더로 자동 백업됩니다.

**되돌리려면** 설치 파일을 다시 실행하고 확인 창에서 「아니요(N)」(원본으로 복원)를 누르세요(명령줄에서는 `/RESTORE`).
공식 실행 파일과 원본 튜토리얼 이미지로 돌아가고, 화면 언어가 한국어이면 중국어(简体中文)로 되돌립니다.
나중에 패치를 다시 설치하면 이렇게 중국어로 돌린 화면 언어는 한국어로 돌아갑니다(그 사이에 다른 언어를 골랐다면 그대로 둡니다).
한국어 언어 팩(`config\locales\ko-KR.json`)은 이 패치가 넣은 그대로일 때만 지우고, 직접 고친 파일은 남겨 둡니다.
패치를 다시 설치하면 언어 팩은 패치에 든 파일로 덮어쓰니, 고친 파일은 미리 다른 곳에 복사해 두세요.


### 한국어로 시작하지 않을 때

설치한 뒤 처음 실행할 때 한국어를 한 번 자동으로 고릅니다. 다만 2.4.0의 설정에서 언어를 이미 고른 적이 있으면(简体中文 포함)
그 선택을 그대로 둡니다. 이때는 **설정 → 인터페이스 언어 (미리 보기)** 에서 「한국어」를 고르고 「언어 선택 확인」을 누른 뒤
프로그램을 다시 시작하세요.
중국어 화면에서는 **设置 → 界面语言（预备）** 에서 「한국어」를 고르고 「确认语言」을 누르면 됩니다.

### 2.3.1 한글 패치를 쓰던 분

- 2.3.1(공식이든 한글 패치든)이 설치된 상태에서는 이 설치 파일이 **아무것도 바꾸지 않고 중단**합니다.
- 프로그램의 업데이트 기능이나 공식 설치 파일로 **2.4.0으로 먼저 업데이트**하세요. 화면이 중국어로 돌아가는 것은 정상입니다.
  그다음 이 설치 파일을 실행하면 됩니다.
- 2.3.1 때 만들어진 원본 백업(`NTE_Drive_Calc.original.exe`)은 설치 중에 **2.4.0 원본으로 자동 교체**되어, 복원도 2.4.0 원본으로 됩니다.
- 2.4.0은 처음 실행할 때 데이터를 새 형식으로 바꿉니다. 2.3.x로 돌아갈 가능성이 있다면 2.4.0을 처음 실행하기 전에 설치 폴더를
  통째로 백업해 두세요.

## 번역 범위

- **화면 문구**: 한국어 UI 언어 팩 `ko-KR.json`(메시지 10,900개). 공식 2.4.0의 언어 팩 기능으로 적용됩니다.
  공식 언어 팩 기능은 아직 「미리 보기」 단계라 일부 문구는 중국어로 남을 수 있습니다.
- **게임 데이터**: 캐릭터·아크·드라이브·스킬·각성·공명·몬스터·재료 등의 이름과 설명을 [nanoka](https://nte.nanoka.cc)의
  **한국 서버 공식 텍스트**로 보여 줍니다. 2.4.0의 새 캐릭터 엘림도 포함합니다.
  nanoka에 없는 스킬 레벨 힌트 라벨(스킬 수치 항목의 이름)은 NTE Drive Calc Global 2.3.7의 번역을 가져와 공식 명칭을 최신으로 맞췄습니다.
- **한글·초성 검색**: 게임 자료실, 창고, 캐릭터·아크 선택 등의 검색창에서 한글과 초성(예: `ㅇㄹ` → 엘림)으로 찾을 수 있습니다.
  중국어·병음 검색도 그대로 됩니다.
- **글꼴**: 한국어 화면에서는 맑은 고딕을 먼저 씁니다. 공유 이미지(장비 세팅·연습 공유)의 한글은 Windows에 들어 있는
  맑은 고딕(Malgun Gothic)으로 그립니다. 공유 이미지에 쓰이는 MiSans 글꼴에는 한글이 없어 네모로 나오던 부분입니다.
  이미지 템플릿과 'Wuyi / NTEUID' 표기는 그대로이고, 한국어 화면에서는 각성 배지를 'N觉' 대신 'Lv.N'으로 표시합니다.
  패치는 공유 이미지용 파일(`_internal\assets\loadout_share`의 템플릿 이미지와 MiSans 글꼴)을 넣거나 바꾸지 않습니다.
  맑은 고딕은 Windows에 있는 글꼴을 실행 중에 읽기만 하며 패치에 들어 있지 않습니다.
- "사용 방법" 튜토리얼 이미지 7장 한국어판

### 각성·돌파 표기

각성과 돌파는 nanoka(한국 서버 공식)의 표기를 따릅니다.

| 원문 | 이 패치의 표기 |
|---|---|
| 觉醒 | 각성 |
| 觉醒等级 | 각성 레벨 |
| 一觉 … 六觉 (觉醒一 … 觉醒六) | Lv.1 각성 … Lv.6 각성 |
| 零觉 | Lv.0 각성 |
| 三觉共鸣 등 (N觉共鸣) | Lv.3 각성 공명 등 (Lv.N 각성 공명) |
| 突破 | 돌파 |
| 等级突破 | 레벨 돌파 |
| 角色突破 / 弧盘突破 | 캐릭터 돌파 / 아크 돌파 |

**예전 표기는 더 이상 쓰지 않습니다.** 이전 한글 패치(2.3.1까지)의 「1각성…6각성」, 「0각성」은 「Lv.1 각성…Lv.6 각성」,
「Lv.0 각성」으로 바뀌었습니다(「각성」, 「돌파」라는 말은 이전과 같습니다). NTE Drive Calc Global(다국어판)의
「돌파 효과 ①…⑥」(觉醒 = 돌파, 零觉 = 0돌파, 突破 = 레벨 돌파)도 쓰지 않습니다. Global에서 가져온 번역에서도 위 표기로 바꿨습니다.
그 밖의 화면 용어는 이전 한글 패치의 번역을 이어 씁니다(예: 倾陷 = 붕괴, 援护技 = 서포트 스킬, 配装 = 장비 세팅).

## 아직 한국어가 아닌 것

- **Exe(1074)의 스킬 7개, 각성 6개, 공명 2개**의 이름과 설명은 중국어로 나옵니다. nanoka에 아직 한국어가 없기 때문입니다.
  이름 Exe, 아크 「점선 너머」, 아크 효과 「희미해진 동행의 기억」은 한국어입니다. nanoka에 한국어가 생기면 다음 갱신에서 반영할 예정입니다.
- **출처가 없는 스킬 레벨 힌트 라벨 2개**(`攻击提升持续时间`, `「音域」传导伤害提升`)는
  nanoka·Global·이전 한글 패치 어디에도 번역이 없고 공식 단어만으로 옮길 수 없어 중국어 그대로 둡니다.
- 한국어 출처가 없는 일부 이름과 설명은 반쪽 번역을 피하려고 **이름이나 문장 전체를 중국어로** 둡니다. 새 시즌·던전 이름,
  연회 효과 설명, nanoka에 없는 스킬 이름 6개, 2.4.0에서 새로 생긴 속성 저항 관통 능력치 6개(`光属性异能抗性穿透` 등) 등이
  여기에 해당합니다. 목록은 [릴리스 노트](RELEASE_NOTES.md)에 있습니다.
- **로그와 내부 진단 문구**는 공식판처럼 중국어 그대로입니다. 버그를 상류에 알릴 때도 그대로 쓸 수 있습니다.
- 게임 안에 표시되는 플러그인 문구처럼 네이티브 컴포넌트 안에 있는 문자열은 공식 파일 그대로라 바뀌지 않습니다.

## 게임 폴더 보호

계산기는 게임 폴더에 동기화·플러그인용 컴포넌트(`d3d12.dll`, `plugins\NTE_Plugin*.dll` 등)를 배포하고 정리합니다. 공식 2.4.0은
같은 이름의 파일이 있으면 내용을 확인하지 않고 덮어쓰거나 지울 수 있습니다. 이 패치는 2.3.1 때처럼 **계산기가 배포한 파일만**
덮어쓰고 지웁니다(공식 빌드의 해시, 설치된 프로그램의 컴포넌트 목록, 배포 기록으로 확인하며, 2.4.0에서 새로 생긴
`NTE_PluginTraining`도 포함합니다).
ReShade의 `d3d12.dll`처럼 다른 프로그램의 파일은 그대로 두고, 배포를 멈춘 뒤 어떤 파일인지 알려 줍니다.

## ReShade·DLSS5와 함께 쓰기

ReShade(`d3d12.dll`)와 DLSS5 애드온을 쓰면서 계산기의 네이티브 기능도 쓰려면 로드 방식을 **네이티브 Loader (예비)** 로 바꾸세요. 이 방식은 게임 폴더에 계산기 파일을 두지 않습니다. 설정 순서, 백업, 빌드별 차이(공식판은 ReShade의 `d3d12.dll`을 지우거나 덮어쓸 수 있음)는 가이드에 정리했습니다.

→ [가이드: ReShade·DLSS5와 함께 쓰기 (Loader 방식)](docs/COEXIST_RESHADE_DLSS.ko.md)

> 가이드와 실제 게임 확인(2026-10-14, PC 한 대)은 2.3.1 기준입니다. 2.4.0에서는 아직 다시 확인하지 않았습니다. DLSS5 애드온은 최신 버전이어야 합니다. RTSS(RivaTuner/MSI Afterburner)를 함께 쓴다면 [가이드의 RTSS 절](docs/COEXIST_RESHADE_DLSS.ko.md#rtssrivatunermsi-afterburner와-함께-쓰기)에 있는 설정이 필요합니다.

## 업데이트

- 이 패치가 적용된 실행 파일은 **업데이트를 자동으로 확인하지 않습니다**(공식판은 시작할 때 MirrorChyan으로 확인합니다).
  설정 → 소프트웨어 업데이트의 「업데이트 확인」으로 직접 확인할 수는 있고, 공식 업데이트를 받기 전에 한국어 경고 창이 한 번 더 뜹니다.
  업데이트 창의 알림 옵션 두 개는 이 실행 파일에서 쓸 수 없게 해 두었습니다.
- 공식 업데이트(프로그램 안 업데이트나 공식 설치 파일)를 설치하면 패치된 실행 파일이 공식 실행 파일로 바뀌어 한국어 게임 명칭·설명,
  한글 검색, 게임 폴더 보호가 사라집니다. 언어 팩 파일은 남지만 새 버전과 맞지 않으면 화면도 중국어로 돌아갑니다.
  공식 2.4.0을 다시 설치한 경우라면 이 설치 파일을 다시 실행하면 되고, 새 버전으로 올렸다면 그 버전용 한국어 패치가 필요합니다.

## 주의

- 게임 클라이언트 언어는 **简体中文**로 두셔야 스캔/감정(OCR)이 동작합니다. 프로그램이 중국어
  텍스트를 인식하는 방식이라 그렇습니다.
- 이 패치는 **공식 2.4.0 전용**입니다. 다른 버전(2.3.x 등)이나 다국어판(Global) 같은 수정본에서는 아무것도 바꾸지 않고 설치가 중단됩니다.
- **데이터 변환은 되돌릴 수 없습니다.** 2.4.0(공식판이든 이 패치든)은 처음 실행할 때 사용자 데이터를 새 형식으로 바꾸고,
  바뀐 데이터는 2.3.x(한글 패치 2.3.1, Global 2.3.7 포함)에서 열 수 없습니다. 이 변환은 공식 2.4.0의 동작이며 한국어 패치와는 관계없습니다.
- 설치 파일은 관리자 권한으로 실행됩니다. 2.4.0 프로그램도 관리자 권한이 아니면 스스로 관리자 권한으로 다시 시작합니다(공식 동작).
- 중국어 화면으로 바꿔 써도 게임 폴더 보호, 업데이트 자동 확인 끄기, 공유 이미지의 한글 글꼴 대체는 그대로 적용됩니다.

## 언어 팩만 쓰기 (`ko-KR.json`)

실행 파일은 공식 그대로 두고 화면 문구만 한국어로 쓰려면 [Releases](../../releases)에서 `ko-KR.json`만 받아 가져오면 됩니다.

1. 공식 2.4.0에서 **设置 → 界面语言（预备） → 导入文本补丁**을 눌러 받은 `ko-KR.json`을 고릅니다.
2. 「下次启动使用：」 목록에서 「한국어」를 고르고 **确认语言**을 누른 뒤 프로그램을 다시 시작합니다.

이렇게 쓰면 게임 데이터의 한국어 이름·설명(중국어 그대로), 한글·초성 검색, 게임 폴더 보호는 **빠집니다**.
공유 이미지의 한글은 네모로 보일 수 있고, 업데이트 자동 확인도 공식판 그대로입니다.
이 언어 팩은 공식 2.4.0(카탈로그 `zh-CN.json` SHA256 `9345ee65…`)에 맞춘 것입니다. 공식 언어 팩 기능은 카탈로그에 없는 키가
하나라도 있거나 `{이름}` 자리 표시자가 하나라도 다르면 팩 전체를 거부합니다(팩에 빠진 문구는 중국어로 나옵니다).
그래서 카탈로그가 바뀐 다른 버전에서는 거부될 수 있습니다.

## 파일 확인

현재 버전(2.4.0)의 SHA256입니다. 다른 버전은 [Releases](../../releases) 노트에 있습니다.

```
f630e6985a06a2bdd2b85b874b489882e7f59e8ec7ad0d6373d1ea4ea2dca8bd  NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe
4ab9ab36babe51f0511f22ed59e0ff335b20d05740a4bac3a3f5004ec78c04dd  패치된 NTE_Drive_Calc.exe
5c10e629502fb41e0270baefe15d0e3ef8a7e3b13ca068643ba6219a605b1203  ko-KR.json (한국어 UI 언어 팩)
3376f0cd526ea4b376600d53f756f2131e51991fef4c9a8e2b7c6da2ccd5eb83  공식 2.4.0 원본 NTE_Drive_Calc.exe
7becc77f04307909f12e5144641e367bb7d90e7f30f8ef53a1037aba934c0fd9  공식 설치 파일 NTE_Drive_Calc_Setup_2.4.0.exe
```

설치 후 아래로 직접 확인하실 수 있습니다.

```
certutil -hashfile "C:\Program Files\NTE Drive Calc\NTE_Drive_Calc.exe" SHA256
certutil -hashfile "C:\Program Files\NTE Drive Calc\config\locales\ko-KR.json" SHA256
```

## 라이선스 / 대응 소스

NTE Drive Calc는 **AGPL-3.0**으로 배포되는 프로그램이며, 이 패치는 그 파생물입니다.

배포되는 실행 파일·언어 팩·설치 파일에 대응하는 소스는 이 저장소의 태그 `v2.4.0-ko`와, 릴리스에 함께 올린
`NTE_Drive_Calc_2.4.0_KO_source.zip`에 있습니다. 두 곳에 같은 파일이 들어 있습니다.

- [`src/`](src): 실행 파일에 들어간 소스 전체 (공식 2.4.0 실행 파일에 들어 있는 상류 모듈과, 한국어 패치가 바꾸거나 더한 모듈)
- [`tools/`](tools): 실행 파일 재구성 도구(`rebuild_exe_l10n.py`), 실행 파일·설치 파일 빌드 스크립트와 검사 도구,
  게임 데이터·해시 표 생성기
- [`data/`](data): 게임 데이터 번역의 결정·출처·남은 항목 기록, nanoka 데이터 목록(`nanoka-cache/MANIFEST.json`)
- [`l10n/`](l10n): 한국어 UI 언어 팩 `ko-KR.json`, 번역 메모리 `tm.json`, 용어집·스타일 가이드·수정 기록,
  용어집을 만들 때 쓴 nanoka 데이터 목록(`data/nanoka/MANIFEST.json`), 언어 팩 생성·검사 도구와 그 테스트
- [`installer/`](installer): 설치 스크립트 `setup_240.iss`
- [`docs/payload/`](docs/payload): 설치 파일이 `ko_patch` 폴더에 넣는 안내문(README, LICENSE, SOURCE_OFFER, NOTICE)
- [`assets/`](assets): 한국어 튜토리얼 이미지 7장(`assets/guide_ko`)
- [`tests/`](tests): 바꾼 모듈의 테스트, 개인 정보 검사, 설치 파일 시나리오 시험(`tests/installer`)
- [`export/`](export): 이 소스 묶음을 만드는 도구와 포함 목록, 그 테스트
- [`docs/`](docs): ReShade·DLSS5 가이드
- 맨 위: [`LICENSE`](LICENSE)(AGPL-3.0), 이 README, `RELEASE_NOTES.md`, `SOURCE_OFFER.md`, `NOTICE.md`와, 내보내기 도구가 만든
  `KO_MODIFICATIONS.diff`(공식 실행 파일에 들어 있는 상류 모듈과의 차이), `SOURCE_TREE.md`(트리 구성·출처·다시 만드는 방법),
  `SOURCE_MANIFEST.json`(파일마다 크기·SHA-256·출처)

자세한 고지는 [SOURCE_OFFER.md](SOURCE_OFFER.md)와 [NOTICE.md](NOTICE.md)를 참고하세요.

- 원저작권: NTE Drive Calc contributors ([@hxwd94666](https://github.com/hxwd94666)), 지금은 [NTE-tools](https://github.com/NTE-tools)에서 관리
- 게임 텍스트: [nanoka](https://nte.nanoka.cc) (한국 서버 공식 텍스트)
- 한국어 번역: [@LuinDe](https://github.com/LuinDe) (NTE Drive Calc Global 2.3.7과 이전 한글 패치의 번역을 바탕으로 함)

---

## 中文 / English

**这是什么** — [NTE Drive Calc](https://github.com/NTE-tools/NTE-Drive-Calculator) 的韩文本地化补丁，仅适用于官方 2.4.0。
自 2.4.0 起采用上游的语言包机制：界面文本由上游格式的语言包 `ko-KR.json` 提供；游戏数据的名称与说明（nanoka 提供的韩服官方文本）、
韩文与初声检索、分享图片的韩文字体回退（Malgun Gothic）和游戏目录保护，则由重新构建的可执行文件提供——只替换或新增
PyInstaller PYZ 中的 28 个 `src.*` 模块，其余归档条目与官方逐字节相同（仅重算 PE 校验和）。补丁版不会自动检查官方更新（仍可手动检查，开始官方更新前会先弹出确认），
日志与内部诊断保持中文。部署/清理游戏目录组件时只覆盖或删除本程序部署过的文件（按哈希判断），不会动 ReShade 等其他程序的同名文件。
恢复官方文件：重新运行补丁安装程序，在提示框中按「아니요(N)」（或使用 `/RESTORE`）。恢复时若界面语言为韩语会改回简体中文，
之后再次安装补丁会改回韩语（期间若选了其他语言则保留）；修改过的 `ko-KR.json` 不会被删除（再次安装补丁时会被覆盖）。
原作者的许可是在首次发布（2.2.1 补丁，2026-09-10）时取得的。

**A Korean localization patch** for NTE Drive Calc, for the official 2.4.0 only. Since 2.4.0 it uses upstream's language-pack
mechanism: the UI text is the upstream-format pack `ko-KR.json`. Korean game-data names and descriptions (official Korean-server
text from nanoka), Hangul and initial-consonant search, a Hangul font fallback (Malgun Gothic) for share images and game-folder
protection come from a rebuilt executable that replaces or adds 28 `src.*` modules inside the PyInstaller PYZ; every other archive
entry stays byte-identical to the official build (only the PE checksum is recomputed). The patched build does not check for
official updates automatically (a manual check still works, and a confirmation appears before an official update starts), and
logs and internal diagnostics stay Chinese. When deploying or cleaning up components in the game folder, it
only overwrites or deletes files this app deployed (checked by hash), so a same-named file from another program such as ReShade is
left alone. To restore the official files, run the patch installer again and press No (아니요, N key) in the dialog (or use
`/RESTORE`). Restoring switches a Korean UI language to Simplified Chinese; installing the patch again later switches it back
to Korean unless another language was chosen in between. An edited `ko-KR.json` is kept on restore (installing the patch
again overwrites it). The original author's permission was given for the first release (the 2.2.1 patch, 2026-09-10).

The corresponding source required by AGPL-3.0 is tag `v2.4.0-ko` of this repository and `NTE_Drive_Calc_2.4.0_KO_source.zip`.
See [SOURCE_OFFER.md](SOURCE_OFFER.md) and [NOTICE.md](NOTICE.md).
