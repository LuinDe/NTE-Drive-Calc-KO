NTE Drive Calc 2.4.0 한국어 패치 (v2.4.0-ko)
==============================================


이 폴더(ko_patch)는 한국어 패치 설치 파일이 넣은 안내문입니다.
이 패치는 NTE Drive Calc의 비공식 수정판이며, 원작자(NTE Drive Calc contributors, 지금은 NTE-tools에서 관리)가
배포하는 공식 빌드가 아닙니다.

- 한국어 패치: https://github.com/LuinDe/NTE-Drive-Calc-KO
- 원본 프로그램: https://github.com/NTE-tools/NTE-Drive-Calculator
- 적용 대상: 공식 NTE Drive Calc 2.4.0 전용
- 공개: 2026-12-18

[이 폴더의 파일]
README.txt        이 안내문
LICENSE.txt       GNU AGPL-3.0 전문
SOURCE_OFFER.txt  대응 소스 안내
NOTICE.txt        수정 고지, 구성 요소와 라이선스, 출처

[패치가 하는 일]
- 화면 문구: 한국어 UI 언어 팩(config\locales\ko-KR.json)을 공식 2.4.0의 언어 팩 기능으로 적용합니다.
- 실행 파일(NTE_Drive_Calc.exe): 공식 실행 파일을 바탕으로 다시 만든 것으로 바꿉니다. 게임 데이터의 한국어 명칭·설명
  (nanoka의 한국 서버 공식 텍스트), 한글·초성 검색, 공유 이미지의 한글 글꼴(맑은 고딕) 대체, 게임 폴더 보호(계산기가
  배포한 파일만 덮어쓰고 지움)가 들어 있습니다.
- 업데이트를 자동으로 확인하지 않습니다. 설정 → 소프트웨어 업데이트의 「업데이트 확인」으로 직접 확인할 수 있고,
  공식 업데이트를 받기 전에 확인 창이 뜹니다.
- 처음 실행할 때 언어를 고른 적이 없으면 한국어를 한 번 고릅니다.
- "사용 방법" 튜토리얼 이미지 7장을 한국어판으로 바꿉니다.

원본 실행 파일은 NTE_Drive_Calc.original.exe로, 원본 튜토리얼 이미지는 guide_zh 폴더로 백업됩니다.

[한국어로 시작하지 않을 때]
설정에서 언어를 이미 고른 적이 있으면(简体中文 포함) 그 선택을 그대로 둡니다.
설정 → 인터페이스 언어 (미리 보기)에서 「한국어」를 고르고 「언어 선택 확인」을 누른 뒤 프로그램을 다시 시작하세요.
중국어 화면에서는 设置 → 界面语言（预备） → 한국어 → 确认语言 → 다시 시작 순서입니다.

[되돌리기]
설치 파일 NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe를 다시 실행하고 확인 창에서 「아니요(N)」(원본으로 복원)를
누르세요(명령줄에서는 /RESTORE).
공식 실행 파일과 원본 튜토리얼 이미지로 돌아가고, 화면 언어가 한국어이면 중국어(简体中文)로 되돌립니다.
나중에 패치를 다시 설치하면 이렇게 중국어로 돌린 화면 언어는 한국어로 돌아갑니다(그 사이에 다른 언어를
골랐다면 그대로 둡니다).
한국어 언어 팩(config\locales\ko-KR.json)은 이 패치가 넣은 그대로일 때만 지우고, 직접 고친 파일은 남겨 둡니다.
패치를 다시 설치하면 언어 팩은 패치에 든 파일로 덮어쓰니, 고친 파일은 미리 다른 곳에 복사해 두세요.

[알아두실 점]
- 공식 2.4.0 전용입니다. 다른 버전(2.3.x 등)이나 다국어판(Global) 같은 수정본에서는 설치 파일이 아무것도 바꾸지 않습니다.
- 데이터 변환은 되돌릴 수 없습니다. 2.4.0(공식판이든 이 패치든)은 처음 실행할 때 사용자 데이터를 새 형식으로 바꾸며,
  바뀐 데이터는 2.3.x(한글 패치 2.3.1, Global 2.3.7 포함)에서 열 수 없습니다. 이 변환은 공식 2.4.0의 동작입니다.
- 공식 업데이트를 설치하면 패치된 실행 파일이 공식 실행 파일로 바뀌어 한국어 게임 명칭·설명, 한글 검색, 게임 폴더 보호가
  사라집니다. 공식 2.4.0을 다시 설치했다면 이 설치 파일을 다시 실행하고, 새 버전으로 올렸다면 그 버전용 한국어 패치를 쓰세요.
- 게임 클라이언트 언어는 简体中文로 두셔야 스캔/감정(OCR)이 동작합니다.
- 설치 파일은 관리자 권한으로 실행됩니다.
- 중국어 화면으로 바꿔 써도 게임 폴더 보호, 업데이트 자동 확인 끄기, 공유 이미지의 한글 글꼴 대체는 그대로 적용됩니다.

[아직 한국어가 아닌 것]
- Exe의 스킬 7개, 각성 6개, 공명 2개의 이름과 설명(nanoka에 아직 한국어가 없음)
- 한국어 출처가 없는 일부 이름과 설명(새 시즌·던전 이름, 연회 효과 설명, 일부 스킬 레벨 힌트 라벨 등)은 반쪽 번역을
  피하려고 이름이나 문장 전체를 중국어로 둡니다.
- 로그와 내부 진단 문구는 공식판처럼 중국어 그대로입니다.
자세한 목록은 한국어 패치 저장소의 README와 릴리스 노트에 있습니다.

[원작자 허락]
원작자의 배포 허락은 첫 한국어 패치(2.2.1용, 2026-09-10 공개) 때 받은 것입니다.

[라이선스]
GNU AGPL-3.0 (LICENSE.txt). 대응 소스는 SOURCE_OFFER.txt, 구성 요소별 고지와 출처는 NOTICE.txt를 보세요.
게임 자료(Neverness To Everness / 异环)의 권리는 각 권리자에게 있습니다. 이 패치는 공식과 관계없는 비공식 도구입니다.

[中文]
NTE Drive Calc 官方 2.4.0 的非官方韩文补丁（v2.4.0-ko，2026-12-18）。界面文本使用上游格式的语言包 ko-KR.json；
游戏数据的韩文名称与说明、韩文与初声检索、分享图片的韩文字体回退和游戏目录保护由重新构建的可执行文件提供。
补丁版不会自动检查更新。恢复官方文件：重新运行补丁安装程序，在提示框中按「아니요(N)」（N 键，恢复原版），
或使用 /RESTORE。恢复时若界面语言为韩语会改回简体中文，之后再次安装补丁会改回韩语
（期间若选了其他语言则保留）；修改过的 ko-KR.json 不会被删除（再次安装补丁时会被覆盖）。
原作者的许可是在首次发布（2.2.1 补丁，2026-09-10）时取得的。
许可证：GNU AGPL-3.0（LICENSE.txt），源码见 SOURCE_OFFER.txt。

[English]
Unofficial Korean patch for the official NTE Drive Calc 2.4.0 (v2.4.0-ko, 2026-12-18). The UI text is the
upstream-format language pack ko-KR.json; Korean game-data names and descriptions, Hangul and initial-consonant search,
a Hangul font fallback for share images and game-folder protection come from a rebuilt executable. The patched build
does not check for updates automatically. To restore the official files, run the patch installer again and press No
(아니요, N key) in the dialog (or use /RESTORE). Restoring switches a Korean UI language to Simplified Chinese;
installing the patch again later switches it back to Korean unless another language was chosen in between.
An edited ko-KR.json is kept on restore (installing the patch again overwrites it). The original author's
permission was given for the first Korean patch (2.2.1, 2026-09-10).
License: GNU AGPL-3.0 (LICENSE.txt); source: SOURCE_OFFER.txt.
