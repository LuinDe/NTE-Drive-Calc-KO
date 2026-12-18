# NOTICE — NTE Drive Calc 2.4.0 한국어 패치 (v2.4.0-ko)


한국어 패치 배포물의 고지입니다. 맨 아래에 상류 NTE Drive Calc의 `NOTICE`를 원문 그대로 실었습니다.

## 수정 고지 (AGPL-3.0 §5(a))

이 배포물은 NTE Drive Calc의 **비공식 수정판**이며, 상류(NTE-tools)가 만든 공식 배포물이 아닙니다.

- 원저작물: NTE Drive Calc 2.4.0 — https://github.com/NTE-tools/NTE-Drive-Calculator, 커밋
  `5a9e554d1a126093a719fd3d23296108335f7a02` (Copyright 2026 NTE Drive Calc contributors, GNU AGPL-3.0)
- 수정: LuinDe (https://github.com/LuinDe)
- 수정 날짜: **2026-12-18** (릴리스 `v2.4.0-ko`). 앞선 한국어 패치는 `v2.2.1-ko`(2026-09-10, 09-12 갱신), `v2.3.0-ko`(2026-09-27,
  09-28 갱신), `v2.3.1-ko`(2026-10-07, 10-08 갱신)입니다.
- 바꾼 내용: 실행 파일 안의 `src.*` 모듈 21개를 고치고 7개를 더했습니다(게임 데이터의 한국어 표시, 한글·초성 검색, 공유
  이미지의 한글 글꼴 대체, 게임 폴더 보호, 업데이트 자동 확인 끄기, 한국어 자동 선택). 한국어 UI 언어 팩과 한국어 튜토리얼
  이미지를 더했습니다. 파일별 목록은 [SOURCE_OFFER.md](SOURCE_OFFER.md)의 「이 파생물의 변경 내용」에 있습니다.
  
- 라이선스: 수정판 전체가 GNU AGPL-3.0을 따릅니다([LICENSE](LICENSE)). 상류의 고지는 그대로 둡니다(§5(b)). 대응 소스를 받는 곳은
  [SOURCE_OFFER.md](SOURCE_OFFER.md)에 있습니다.

## 이 배포물에 들어 있는 것

| 파일 | 내용 | 권리·라이선스 |
|---|---|---|
| `NTE_Drive_Calc.exe` (패치된 실행 파일) | 공식 2.4.0 실행 파일의 PYZ에서 `src.*` 모듈 28개를 바꾸거나 더한 것 | 아래 「실행 파일 안의 구성 요소」 |
| `config\locales\ko-KR.json`, 릴리스의 `ko-KR.json` | 한국어 UI 언어 팩(상류 카탈로그 `zh-CN.json`의 번역) | GNU AGPL-3.0 |
| 튜토리얼 이미지 `1.png`…`7.png` (`templates\guide` 폴더) | 상류 "사용 방법" 이미지의 한국어판 | GNU AGPL-3.0 (상류 이미지의 수정판) |
| `ko_patch\README.txt`, `SOURCE_OFFER.txt`, `NOTICE.txt`, `LICENSE.txt` | 안내문과 AGPL-3.0 전문 | 안내문은 이 패치의 문서, `LICENSE.txt`는 GNU AGPL-3.0 원문 |
| `ko_patch\select_locale` | 첫 실행 때 한국어를 한 번 고르게 하는 표시 파일(쓰고 나면 지워짐) | — |
| `NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe` | 위 파일을 넣는 설치 프로그램 | 설치 스크립트는 GNU AGPL-3.0. 설치 엔진은 Inno Setup 6.7.3(Copyright (C) 1997-2026 Jordan Russell, Portions Copyright (C) 2000-2026 Martijn Laan, https://jrsoftware.org/)이며 Inno Setup 라이선스를 따릅니다. |


## 실행 파일 안의 구성 요소

패치된 실행 파일은 공식 2.4.0의 PyInstaller 패키지 구조를 그대로 둡니다. 한국어 패치가 바꾼 것은 `src.*` 모듈뿐이며, 아래의
나머지 구성 요소는 공식 빌드와 바이트 단위로 같습니다.

- **NTE Drive Calc 소스**(`src.*`의 상류 모듈과 한국어 패치의 모듈, 상류의 시작 스크립트 `main`): GNU AGPL-3.0.
  공유 이미지 모듈(`src/integrations/sharing/loadout_share_image.py`, `practice_share_image.py`)은 상류 `NOTICE`에 적힌 대로
  NTEUID(Wuyi, https://github.com/hxwd94666/NTEUID)의 템플릿을 바탕으로 하며, NTEUID의 코드는 GPL-3.0입니다(GPL-3.0 §13에 따라
  AGPL-3.0 저작물과 함께 쓸 수 있습니다). 한국어 패치는 이 두 모듈에서 글꼴 대체, 글자 폭 계산, 번역, 각성 배지 표기만 고쳤습니다.
- **PyInstaller** 6.x(상류 `uv.lock` 기준 6.21.0)가 실행 파일에 넣는 부트로더와 모듈(`pyiboot01_bootstrap`, `pyimod01`…`pyimod04`,
  `pyi_rth_*`, `_pyi_rth_utils`): PyInstaller의 라이선스를 따릅니다. 부트로더와 로더는 GPL-2.0-or-later와 부트로더 예외(만든
  실행 파일에 넣어 제한 없이 배포할 수 있음), 런타임 훅은 Apache-2.0입니다.
- **Python 3.11 표준 라이브러리**(공식 빌드에 들어 있는 3.11.9의 순수 파이썬 모듈): PSF License 2.0.
- **파이썬 패키지**: 실행 파일 안에는 아래 패키지의 순수 파이썬 모듈만 들어 있습니다. 확장 모듈(`.pyd`), DLL, 데이터는 공식
  설치본의 `_internal` 폴더에 있으며 이 패치에 들어 있지 않습니다. 버전은 상류 `uv.lock`과 공식 설치본의 패키지 정보를 따릅니다.

| 패키지 | 버전 | 라이선스 |
|---|---|---|
| annotated-types | 0.7.0 | MIT |
| ast-serialize | 0.6.0 | MIT (PyPI의 0.6.0 배포 정보와 [소스 저장소](https://github.com/mypyc/ast_serialize)의 `LICENSE`) |
| colorama | 0.4.6 | BSD-3-Clause |
| keyboard | 0.13.5 | MIT\* |
| librt | 0.13.0 | MIT AND PSF-2.0 AND BSD-2-Clause (PyPI의 0.13.0 배포 정보는 MIT, [소스 저장소](https://github.com/mypyc/librt)의 `LICENSE`에 따르면 일부 파일은 PSF-2.0·BSD-2-Clause) |
| loguru | 0.7.3 | MIT |
| MouseInfo | 0.1.3 | GPL-3.0-or-later\* |
| mss | 10.2.0 | MIT\* |
| mypy | 2.3.0 | MIT\* |
| mypy-extensions | 1.1.0 | MIT\* |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| onnxruntime-directml | 1.24.4 | MIT |
| openvino | 2024.0.0 | Apache-2.0 |
| openvino-telemetry | 2025.2.0 | Apache-2.0\* |
| packaging | 26.2 | Apache-2.0 OR BSD-2-Clause\* |
| Pillow (`PIL`) | 12.3.0 | MIT-CMU |
| PyAutoGUI | 0.9.54 | BSD-3-Clause\* |
| pyclipper | 1.4.0 | MIT\* |
| pydantic | 2.13.4 | MIT |
| pydantic-core | 2.46.4 | MIT |
| PyGetWindow | 0.0.9 | BSD-3-Clause\* |
| PyMsgBox | 2.0.1 | BSD-3-Clause\* |
| pyperclip | 1.11.0 | BSD-3-Clause\* |
| pypinyin | 0.55.0 | MIT |
| PyRect | 0.2.0 | BSD-3-Clause\* |
| PyScreeze | 1.0.1 | MIT\* |
| PySide6, shiboken6 | 6.11.1 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only |
| pytweening | 1.2.0 | MIT\* |
| PyYAML (`yaml`) | 6.0.3 | MIT |
| rapidocr-onnxruntime, rapidocr-openvino | 1.4.4 | Apache-2.0 |
| scipy | 1.17.1 | BSD-3-Clause |
| setuptools (`_distutils_hack` 포함) | 83.0.0 | MIT\* |
| shapely | 2.1.2 | BSD-3-Clause\* |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.2 | MIT |
| vgamepad | 0.1.0 | MIT\* |
| win32-setctime | 1.2.0 | MIT |

\* 공식 설치본(`_internal`의 패키지 정보와 `licenses` 폴더)과 상류 `third_party`에 이 패키지의 라이선스 파일이 없어 각 프로젝트의 공개 정보를 따른 값입니다.


## 이 패치에 들어 있지 않은 것

공식 설치본의 다른 구성 요소(nte-core, 네이티브 캡처 런타임과 D3D 진입점, mod loader, ViGEmBus, OCR 모델, MiSans 글꼴, NTEUID
아트워크를 쓴 공유 이미지 템플릿, 랭크 아트워크, Qt·Python 런타임 바이너리)는 이 패치에 들어 있지 않으며 바꾸지도 않습니다.
공식 설치본의 파일이 그대로 쓰이고, 그 고지는 아래 상류 `NOTICE`와 공식 설치본의 `_internal\licenses` 폴더에 있습니다.

- 공유 이미지 템플릿은 공식 설치본의 `_internal\assets\loadout_share`에 그대로 있습니다. 상류 `NOTICE`에 따르면 그 아트워크는
  복사·수정·포함·재배포에 작가의 서면 허락이 필요합니다. 이 패치는 그 아트워크를 넣지 않고, 소스 묶음에도 넣지 않았습니다.
- Xiaomi의 MiSans Bold 글꼴도 공식 설치본에 그대로 있으며, 이 패치는 넣지도 바꾸지도 않습니다.
- 맑은 고딕(Malgun Gothic)은 Windows에 들어 있는 Microsoft의 글꼴입니다. 패치는 실행 중에 Windows 글꼴 폴더에서 읽기만 하며
  재배포하지 않습니다.

## 출처와 감사


- 원작: NTE Drive Calc — hxwd94666 및 NTE Drive Calc contributors. 2026-11-20부터 [NTE-tools](https://github.com/NTE-tools)
  조직에서 관리합니다.
- [nanoka](https://nte.nanoka.cc)(데이터 https://static.nanoka.cc/nte/1.5.4/): 한국 서버 공식 명칭과 텍스트. 스킬 이름과 스킬 설명
  문장, 각성, 공명, 재료는 nanoka에서만 가져오며, 각성과 돌파는 nanoka의 표기를 따릅니다(觉醒 = 각성, 一觉 = Lv.1 각성, 突破 = 돌파).
  nanoka, Global 2.3.7, KO 2.3.1 어디에도 없는 스킬 레벨 힌트 라벨 4개(「变轨技能：律动音浪」冷却时间, 「极轨终结」冷却时间,
  「泛音列」释放环合值, 「音域」释放环合值)는 nanoka의 공식 단어로만 조합했습니다.
- NTE Drive Calc Global 2.3.7: nanoka에 없는 게임 데이터의 비공식 번역. 이름 82개, 용어집 `glossary_240`의 Global 용어 151개(능력치
  62, 일반 용어 55, 심연 역·전후반 16, 연회 라벨 13, 품질 색 5)와 같은 용어집의 설명 라벨 2개, 스킬 레벨 힌트 라벨과 수치 템플릿
  188개(그중 42개는 공식 명칭으로 갱신), 스킬 외 설명 67개(던전 30, 시즌 버프 13, 메커니즘 상수 12, 마녀의 축복 7, 아크 유형 적합
  문구 5). 스킬 이름, 스킬 설명 문장, 각성, 공명, 재료에는 쓰지 않았습니다. 한국어 튜토리얼 이미지 7장도 Global 저장소의
  한국어판입니다(이전 한글 패치의 이미지와 같음).
- UI 언어 팩 `ko-KR.json`(메시지 10,900개)은 NTE Drive Calc Global 2.3.7과 KO 2.3.1의 한국어 번역(번역 메모리)을 바탕으로 합니다.
  7,708개는 그 번역으로 채웠고(두 번역이 같은 것 7,131개, Global 2.3.7에만 있는 것 171개, KO 2.3.1에만 있는 것 406개), 3,192개는
  2.4.0을 위해 새로 번역했습니다. 그 뒤 검토와 게임 데이터 명칭 맞춤으로 일부 문구를 고쳤습니다.
- NTE Drive Calc KO 2.3.1(이전 한글 패치): 위 번역 메모리와, 2.4.0으로 옮긴 게임 폴더 보호 설계. 게임 데이터에는 KO 2.3.1의
  번역을 쓰지 않았습니다(0개).
- 항목별 출처: 게임 데이터는 소스의 `data/game_ko/provenance.json`, UI 언어 팩은 `l10n/` 아래의 기록에 있습니다.

## 원작자 허락

원작자의 배포 허락은 첫 한국어 패치(2.2.1용, 2026-09-10 공개) 때 받은 것입니다.

## 게임 자료

Neverness To Everness / 异环의 명칭, 캐릭터, 아트워크, 로고, 텍스트 등 게임 자료의 권리는 각 권리자에게 있습니다. 이 패치는
공식과 관계없는 비공식 플레이어 도구입니다.

## Modification notice (English)

This is an unofficial modified version of NTE Drive Calc 2.4.0 (https://github.com/NTE-tools/NTE-Drive-Calculator, commit
`5a9e554`), modified by LuinDe (https://github.com/LuinDe) on 2026-12-18 (release `v2.4.0-ko`). It recompiles 21 and
adds 7 `src.*` modules inside the official executable (Korean game-data display, Hangul and initial-consonant search, a Hangul
font fallback for share images, game-folder protection, no automatic update check, Korean selected on first start) and adds a
Korean UI language pack and Korean guide images. The whole work remains under the GNU AGPL-3.0; see `SOURCE_OFFER.md` for
the Corresponding Source and the per-file list of changes. The patch ships none of the official install's other components
(native components, ViGEmBus, OCR models, MiSans, the NTEUID share artwork, the Qt and Python runtime). The original
author's permission was given for the first Korean patch (2.2.1, 2026-09-10).

## 상류 NOTICE (원문 그대로) / Upstream NOTICE (verbatim)

상류 커밋 `5a9e554`의 `NOTICE`입니다. 공식 설치본의 `_internal\licenses\NOTICE`와 내용이 같습니다.

```text
NTE Drive Calc
Copyright 2026 NTE Drive Calc contributors

This product includes components with separate license terms:

- nte-core, supplied by the kongbaiz/nte-dps-toolkit collaboration project,
  is distributed under AGPL-3.0. Its binary, license, source location and
  third-party notices are in third_party/nte-core/.
- config/gameplay_effect_semantics.json is adapted from the same AGPL-3.0
  collaboration project's localized GameplayEffect semantic table.
- The native capture runtime and D3D entry are distributed with their license,
  source attribution and dependency notices in third_party/native-capture/.
- The optional nte-mod-loader.exe is supplied by the same project under
  AGPL-3.0 and includes MinHook (BSD-2-Clause) and Simple Manual Map Injector
  (MIT). Its binary, source record and dependency notices are in
  third_party/mod-loader/.
- ViGEmBus is distributed under BSD-3-Clause. Its license and attribution are
  in third_party/vigembus/.
- Npcap is not bundled. The application only links users to its official
  installer; any future bundled redistribution requires a separate Npcap OEM
  redistribution authorization.
- Loadout and practice-share templates are adapted from NTEUID, by Wuyi
  (https://github.com/hxwd94666/NTEUID). Upstream code uses GPL-3.0;
  the accompanying artwork has separate terms requiring the author's written
  permission for copying, modification, embedding and redistribution.
  Extraction/provenance records are not proof of permission. Maintainers must
  confirm permission before public distribution. The upstream license is
  retained in assets/loadout_share/UPSTREAM_LICENSE.
- Share rank artwork comes from Rainnight's NTE-score-yuye project
  (https://github.com/lingweiliang2510579032/NTE-score-yuye). Source revisions,
  hashes and image processing are recorded in assets/loadout_share/manifest.json.
- Share images use Xiaomi's complete, unmodified MiSans Bold font. Copyright
  belongs to Xiaomi Inc.; its license is retained in
  assets/loadout_share/fonts/MiSans-license.pdf. Font provenance is recorded
  in the same asset manifest.

Neverness To Everness / 异环 names, characters, artwork, logos and other game
materials are property of their respective rights holders. NTE Drive Calc is
an unofficial, unaffiliated player tool.
```
