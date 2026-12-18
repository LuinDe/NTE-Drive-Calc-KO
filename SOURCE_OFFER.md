# 대응 소스 코드 고지 / Corresponding Source

AGPL-3.0 §5, §6, §13 이행을 위한 고지입니다. 대상은 릴리스 `v2.4.0-ko`(공식 NTE Drive Calc 2.4.0용 한국어 패치,
2026-12-18 공개)의 설치 파일 `NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe`와 그 안의 파일, 그리고 따로 올린 `ko-KR.json`입니다.

## 소스를 받는 곳 / Where to get it

- 릴리스에 함께 올린 **`NTE_Drive_Calc_2.4.0_KO_source.zip`** (SHA-256은 릴리스 페이지에 있습니다)
- 저장소 https://github.com/LuinDe/NTE-Drive-Calc-KO 의 **태그 `v2.4.0-ko`** 트리. zip과 같은 파일이 들어 있습니다.

소스는 바이너리와 같은 릴리스에서 같은 방법으로 받을 수 있습니다(§6(d)). 로컬 작업 저장소의 기록은 공개하지 않으며,
위 두 곳에는 공개할 파일만 새로 내보낸 것이 들어 있습니다.

*The Corresponding Source is `NTE_Drive_Calc_2.4.0_KO_source.zip`, attached to the same release, and tag `v2.4.0-ko` of
https://github.com/LuinDe/NTE-Drive-Calc-KO, which holds the same files.*

| 폴더 | 들어 있는 것 |
|---|---|
| [`src/`](src) | 패치된 실행 파일에 들어간 소스 전체: 공식 2.4.0 실행 파일에 들어 있는 상류 `src.*` 모듈 1,312개(그중 21개는 한국어 패치가 고침), 새 모듈 7개, 그 옆의 상류 스키마 파일(`.sql`) |
| [`tools/`](tools) | `rebuild_exe_l10n.py`(PYZ 재구성 도구), `build_exe_ko240.py`·`exe_gates_ko240.py`(실행 파일 빌드 제어와 검사), `build_installer_ko240.py`(설치 파일 빌드), `gen_game_ko.py`·`sweep_game_db.py`(게임 데이터 표 생성), `collect_component_hashes_240.py`(게임 폴더 보호의 해시 표 생성), `frozen_tree.py`(상류 트리에서 공식 빌드에 들어간 모듈만 고르는 도구) |
| [`data/`](data) | `game_ko/decisions.json`(게임 데이터 번역의 결정과 근거), `game_ko/provenance.json`(항목마다 출처와 규칙), `game_ko/todo.json`(중국어로 남긴 항목과 이유), `component_hashes_240.json`(해시 표의 출처), `nanoka-cache/MANIFEST.json`(nanoka 데이터 목록) |
| [`l10n/`](l10n) | `packs/ko-KR.json`(한국어 UI 언어 팩, 배포 파일 그 자체), `data/`(번역 메모리 `tm.json`, 용어집 `glossary_240.json`, 스타일 가이드, 한자 허용 목록, 수정 기록, 용어집을 만들 때 쓴 nanoka 파일의 목록 `nanoka/MANIFEST.json`), `tools/`(언어 팩 생성·검사 도구와 그 테스트) |
| [`installer/`](installer) | 설치 스크립트 `setup_240.iss` |
| [`docs/payload/`](docs/payload) | 설치 파일이 `{app}\ko_patch`에 넣는 안내문(README.txt, LICENSE.txt, SOURCE_OFFER.txt, NOTICE.txt) |
| [`assets/guide_ko/`](assets/guide_ko) | 한국어 튜토리얼 이미지 `1.png`…`7.png` |
| [`tests/`](tests) | 바꾼 모듈의 테스트, 개인 정보 검사(`test_personal_data.py`), 설치 파일 시나리오 시험(`installer/run_matrix.py`) |
| [`export/`](export) | 이 소스 묶음을 만드는 도구(`export_source.py`)와 포함 목록(`allowlist.json`), 그 테스트 |
| [`docs/`](docs) | ReShade·DLSS5 가이드 |
| 맨 위 | [`LICENSE`](LICENSE)(AGPL-3.0), `README.md`, `RELEASE_NOTES.md`, `SOURCE_OFFER.md`(이 문서), [`NOTICE.md`](NOTICE.md). 내보내기 도구가 만든 `KO_MODIFICATIONS.diff`(공식 2.4.0 실행 파일에 들어 있는 상류 `5a9e554`의 `src/` 모듈과 비교한 git diff), `SOURCE_TREE.md`(트리 구성, 파일마다의 출처, 다시 만드는 방법, 넣지 않은 것), `SOURCE_MANIFEST.json`(나머지 모든 파일의 크기·SHA-256·출처) |

번역 메모리 `l10n/data/tm.json`은 언어 팩을 만들 때의 주된 입력(NTE Drive Calc Global 2.3.7과 KO 2.3.1의 한국어 번역
모음)입니다.
2.3.1 때 UI 문구 하나에 들어 있던 e-mail 주소(버그 제보용 연락처)는 `<e-mail>`로 가렸습니다. 2.4.0의 카탈로그와
언어 팩에는 없는 문구라 언어 팩에는 영향이 없습니다(`l10n/tools/build_packs.py`의 결과도 가리기 전과 같습니다).

## 배포 파일과 대응 소스 / Distributed files

| 배포 파일 | 대응 소스 |
|---|---|
| `NTE_Drive_Calc_2.4.0_KO_Patch_Setup.exe` (Inno Setup 6.7.3으로 컴파일) | `installer/setup_240.iss`, `docs/payload/`, `tools/build_installer_ko240.py`와 아래 파일들 |
| 패치된 `NTE_Drive_Calc.exe` (설치 파일 안) | `src/`와 `tools/rebuild_exe_l10n.py` (빌드 제어 `tools/build_exe_ko240.py`, 검사 `tools/exe_gates_ko240.py`) |
| `ko-KR.json` (설치 파일 안, 그리고 릴리스에 따로) | `l10n/packs/ko-KR.json`. 배포 파일 그 자체가 편집에 쓰는 형식입니다. 생성·검사 도구는 `l10n/tools/`, 번역 데이터는 `l10n/data/` |
| 한국어 튜토리얼 이미지 7장 (설치 파일 안) | `assets/guide_ko/1.png`…`7.png` |
| `ko_patch` 안내문 (설치 파일 안) | `docs/payload/` |

## 상류 저작물 / Upstream

- 저장소: https://github.com/NTE-tools/NTE-Drive-Calculator (2026-11-20에 옮겨짐. 옛 주소 `hxwd94666/NTE-Drive-Calculator`, 옛 이름 `NTE-Drive-Calc`)
- 기준 커밋: `5a9e554d1a126093a719fd3d23296108335f7a02` (버전 2.4.0, 2026-11-18 커밋, 태그 `2.4.0`)
- 공식 설치 파일: `NTE_Drive_Calc_Setup_2.4.0.exe` (2026-11-19 공개, SHA-256 `7becc77f04307909f12e5144641e367bb7d90e7f30f8ef53a1037aba934c0fd9`)
- 공식 실행 파일: `NTE_Drive_Calc.exe` (SHA-256 `3376f0cd526ea4b376600d53f756f2131e51991fef4c9a8e2b7c6da2ccd5eb83`)
- 저작권: NTE Drive Calc contributors (원저작자 hxwd94666, 지금은 NTE-tools에서 관리)
- 라이선스: GNU Affero General Public License v3.0 ([LICENSE](LICENSE)). 상류의 `NOTICE`는 [NOTICE.md](NOTICE.md)에 그대로 실었습니다.

기준 커밋은 임의로 고른 것이 아닙니다. 공식 2.4.0 실행 파일의 PYZ 아카이브에서 모든 `src.*` 모듈의 바이트코드를 추출해
비교한 결과, **1,312개 모듈 전부가 `5a9e554`와 구조가 일치**했습니다. 이번에는 상류의 태그 `2.4.0`도 이 커밋을 가리킵니다
(2.3.1 때는 태그가 다른 커밋을 가리켰습니다).

*The baseline was not picked by hand: all 1,312 `src.*` modules in the official 2.4.0 binary's PYZ match `5a9e554`
structurally, and this time upstream's tag `2.4.0` points to that commit.*

## 이 파생물의 변경 내용 / What this derivative changes

**수정 날짜: 2026-12-18** (릴리스 `v2.4.0-ko`, AGPL-3.0 §5(a)). 아래 파일은 상류 커밋 `5a9e554`의 `src/`를 바꾸거나 새로 더한
것입니다. 상류 파일에서 바꾼 곳에는 `# KO overlay` 주석을 달았고, 정확한 차이는 맨 위의 `KO_MODIFICATIONS.diff`(공식 실행 파일에
들어 있는 상류 모듈과 비교한 git diff)에 있습니다.
전체 저작물은 계속 AGPL-3.0을 따릅니다(§5(c)).


새로 더한 모듈 7개:

- `src/i18n_display.py`: 한국어 표시 계층. 화면에 그려지는 게임 명칭·설명을 한국어로 바꾸고(Qt 위젯 훅, 용어 치환), 한국어
  화면에서 맑은 고딕을 먼저 쓰며, 게임 폴더 보호 안내를 한국어로 보여 줍니다. 위젯이 돌려주는 값은 중국어 원문 그대로라
  프로그램 안의 비교는 바뀌지 않습니다.
- `src/i18n_desc.py`: 설명문 완전 일치 사전 (`tools/gen_game_ko.py`가 생성)
- `src/i18n_data_ko.py`: 게임 용어·명칭 표 (`tools/gen_game_ko.py`가 생성)
- `src/i18n_ko_texts.py`: 상류 카탈로그에 키가 없는 한국어 패치 전용 문구 7개(공식 업데이트 전 확인 창, 알림 옵션 안내,
  게임 폴더 보호 안내)
- `src/i18n_search.py`: 한글·초성 검색
- `src/integrations/components/game_folder_guard.py`: 게임 폴더 보호(계산기가 배포한 파일인지 판정)
- `src/integrations/components/known_component_hashes.py`: 공식 빌드가 배포한 게임 폴더 컴포넌트의 해시 표
  (`tools/collect_component_hashes_240.py`가 생성)

고친 상류 모듈 21개:

- `src/domain/inventory/warehouse_filter.py`, `src/features/inventory/warehouse/display/cards.py`: 창고 검색에서 한글·초성으로도 찾기
- `src/domain/names/name_search.py`: 이름 검색(`match_pinyin`)에서 한글·초성 일치 허용
- `src/features/static_catalog/controller.py`: 게임 자료실 검색에서 한국어 검색어를 중국어 명칭으로 넓혀 찾기
- `src/features/static_catalog/domain_pages/characters/page.py`, `…/equipment/page.py`, `…/forks/page.py`, `…/mechanics/page.py`,
  `…/monsters/page.py`: 게임 자료실 각 페이지의 한글 검색
- `src/features/settings/updates/controller.py`, `src/features/settings/updates/dialogs.py`: 업데이트 자동 확인 끄기(수동 확인은
  그대로), 공식 업데이트 전 확인 창, 업데이트 창의 알림 옵션 두 개 비활성화
- `src/integrations/components/native_files.py`: 게임 폴더 컴포넌트를 배포·정리할 때 계산기가 배포하지 않은 파일은 덮어쓰거나
  지우지 않음
- `src/integrations/components/legacy_cleanup.py`, `src/integrations/components/legacy_game_proxy.py`: 다른 프로그램의
  `dwmapi.dll`은 정리하지 않고 남김
- `src/services/work_modes/runtime.py`: 작업 모드를 바꿀 때의 정리에도 보호 적용
- `src/services/components/upgrade_guide.py`: 남겨 둔 다른 프로그램의 파일이 있으면 업그레이드 안내에서 알림
- `src/ui/controllers/native_plugin_deployment_ui.py`: 배포를 멈춘 이유와 남겨 둔 파일을 안내
- `src/integrations/sharing/loadout_share_image.py`: 공유 이미지에서 MiSans에 없는 글자를 맑은 고딕으로 그림, 한국어 화면에서
  각성 배지를 'N觉' 대신 'Lv.N'으로 표시
- `src/integrations/sharing/practice_share_image.py`: 연습 공유 이미지의 글자 폭 계산과 번역
- `src/ui/app.py`: 표시 계층 설치 훅(상류가 표시 카탈로그를 설정하기 전에 설치)
- `src/ui/startup/application_runtime.py`: 설치 표시 파일 `ko_patch\select_locale`이 있고 사용자가 언어를 고른 적이 없으면
  한국어를 한 번 선택, 설치 폴더의 한국어 언어 팩을 데이터 폴더와 맞춤

게임 명칭·설명 표시와 한글 검색은 한국어(ko-KR) 화면에서만 켜집니다. 업데이트 규칙(자동 확인 끄기, 확인 창, 알림 옵션
비활성화), 게임 폴더 보호, 공유 이미지의 글꼴 대체는 중국어(zh-CN) 화면에서도 적용됩니다. 시작할 때의 언어 팩 동기화와 설치
표시 파일 처리는 모든 언어에서 실행되지만, 사용자가 고른 언어(중국어 포함)는 바꾸지 않습니다.

실행 파일 밖의 파일: UI 언어 팩 `ko-KR.json`은 상류 카탈로그 `zh-CN.json`(공식 2.4.0의 `_internal\assets\locales\zh-CN.json`)의
한국어 번역입니다. 설치 스크립트, 안내문, 테스트, 빌드 도구는 한국어 패치 쪽에서 만든 것이고(PYZ 재구성 도구는 같은 관리자의
NTE Drive Calc Global 저장소에서 가져옴), 튜토리얼 이미지 7장은 상류 이미지의 한국어판입니다.

## 배포되는 실행 파일 / The published binary

공식 2.4.0 PyInstaller 패키지의 PYZ 아카이브에서 위 모듈만 바꿨습니다. 고친 상류 모듈 21개는 다시 컴파일해 교체하고, 새 모듈
7개를 더했습니다. **src가 아닌 PYZ 항목 1,576개와 PYZ 밖의 모든 아카이브 항목은 원본과 바이트 단위로 같고**, PE 헤더의
CheckSum만 다시 계산했습니다. nte-core, 네이티브 컴포넌트, Qt·Python 런타임, MiSans 글꼴, 공유 이미지 템플릿(NTEUID 아트워크)은
이 패치에 들어 있지 않으며 공식 설치본의 파일이 그대로 쓰입니다.

- 입력: 공식 `NTE_Drive_Calc.exe` `3376f0cd526ea4b376600d53f756f2131e51991fef4c9a8e2b7c6da2ccd5eb83`
- 출력: 패치된 `NTE_Drive_Calc.exe` `4ab9ab36babe51f0511f22ed59e0ff335b20d05740a4bac3a3f5004ec78c04dd`
- 빌드 환경: CPython 3.11.15(64비트, 가상 환경 없음, `-I -B`), `tools/rebuild_exe_l10n.py` SHA-256
  `8018d2bc4bb3ba88ed77a150591beaa58890dee1cecf8781d2d835a019a980d0`(NTE Drive Calc Global 저장소의 커밋 `3984fc4` 이후 바뀌지 않음)
- 릴리스 빌드는 같은 입력으로 두 번 만들어 바이트가 같을 때만 통과하며, 그다음 `tools/exe_gates_ko240.py`로 바뀐 모듈 목록,
  src가 아닌 항목의 동일성, PE CheckSum을 검사합니다.

*Only the `src.*` modules listed above are recompiled (21) or added (7) inside the official PyInstaller PYZ; the 1,576
non-src PYZ entries and every other archive entry stay byte-identical, and only the PE checksum is recomputed. Nothing
else of the official install (nte-core, native components, the Qt and Python runtime, MiSans, the NTEUID artwork) is
shipped.*

## 재현 방법 / Reproducing

실행 파일:

1. 공식 2.4.0을 설치하고 `NTE_Drive_Calc.exe`(SHA-256 `3376f0cd…eb83`)를 준비합니다.
2. CPython 3.11로 이 트리의 맨 위 폴더에서 실행합니다(빌드에는 3.11.15를 썼습니다).

   ```
   python -I -B tools\rebuild_exe_l10n.py "<공식 NTE_Drive_Calc.exe>" src "<출력 폴더>\NTE_Drive_Calc.exe" --list-added
   ```

   `--list-added`는 새로 더한 모듈 7개를 보여 줍니다. 같은 CPython 3.11.15를 쓰면 `4ab9ab36babe51f0511f22ed59e0ff335b20d05740a4bac3a3f5004ec78c04dd`과 같은 파일이 나와야
   합니다. 다른 3.11.x에서는 바이트가 다를 수 있습니다.
3. 도구가 하는 일: CArchive 앞부분과 PYZ 밖의 항목, src가 아닌 PYZ 항목을 그대로 복사하고, `src.*` 모듈을 다시 컴파일해
   원본과 구조가 같으면 원본 레코드를 그대로 쓰고, 마지막에 PE CheckSum을 다시 계산합니다.

언어 팩: `l10n/packs/ko-KR.json`이 배포 파일입니다. 상류 2.4.0이 받아들이는지는 아래로 검사합니다.

```
python -I -B l10n\tools\validate_pack.py l10n\packs\ko-KR.json "<공식 2.4.0의 _internal\assets\locales\zh-CN.json>"
```

설치 파일: `tools\build_installer_ko240.py`로 만듭니다. 이 스크립트가 입력(패치된 실행 파일, `ko-KR.json`, 한국어 튜토리얼
이미지, `docs/payload`의 안내문, 패치하지 않은 공식 2.4.0 설치 폴더)을 확인하고, 해시와 payload 폴더를 `/D` 정의로 넘겨
Inno Setup 6.7.3으로 `installer\setup_240.iss`를 컴파일합니다. 릴리스 빌드는 두 번 컴파일해 바이트가 같은지도 확인합니다.
이 스크립트는 CPython 3.11.15(가상 환경이 아닌 기본 설치, `-I -B`)에서만 실행됩니다.

```
python -I -B tools\build_installer_ko240.py --exe "<패치된 NTE_Drive_Calc.exe>" --pack l10n\packs\ko-KR.json --official "<공식 2.4.0 설치 폴더>" --guides assets\guide_ko --out "<새 출력 폴더>"
```

`setup_240.iss`를 ISCC로 직접 컴파일하려면 그 머리말에 적힌 `/D` 정의(payload 폴더와 해시)를 모두 넘겨야 합니다. 빠진
정의가 있으면 컴파일이 `#error`에서 멈춥니다.

생성된 모듈과 그 입력:

- `src/i18n_data_ko.py`, `src/i18n_desc.py`: `tools/gen_game_ko.py`가 `data/game_ko/decisions.json`, `l10n/data/glossary_240.json`,
  nanoka 1.5.4 데이터(`data/nanoka-cache/MANIFEST.json`과 `l10n/data/nanoka/MANIFEST.json`의 주소에서 받음),
  `data/game_ko/sweep_240.json`(`tools/sweep_game_db.py`로 상류 태그 `2.4.0`의 게임 DB에서 다시 만듦), 언어 팩
  `l10n/packs/ko-KR.json`과 공식 2.4.0의 `zh-CN.json`(명칭 일관성 검사와 UI 라벨), NTE Drive Calc Global 2.3.7(공개 태그
  `v2.3.7`)과 KO 2.3.1(공개 태그 `v2.3.1-ko`)의 번역 표를 읽어 만듭니다. 항목마다의 출처와 규칙은
  `data/game_ko/provenance.json`에 함께 기록됩니다.
- `src/integrations/components/known_component_hashes.py`: `tools/collect_component_hashes_240.py`가 상류 저장소의 모든 태그의
  컴포넌트 목록(`component-bundle.json`)과 공식 2.4.0 설치본에서 만듭니다.
- `src/`의 바탕: `tools/frozen_tree.py`가 상류 `5a9e554`의 `src/`에서 공식 실행 파일에 들어 있는 모듈만 골라 만든 트리입니다.
  그래서 재구성 도구는 한국어 패치의 모듈만 새로 더합니다.

## 포함하지 않은 것 / Not included

- nanoka 원본 데이터: 재배포 조건을 알 수 없어 넣지 않았습니다. 대신 `data/nanoka-cache/MANIFEST.json`(게임 데이터 생성에 쓴
  파일)과 `l10n/data/nanoka/MANIFEST.json`(용어집을 만들 때 쓴 파일, 내보낼 때 생성)에 파일마다 주소·크기·SHA-256을 적었습니다.
- `data/game_ko/sweep_240.json`: 상류의 공개 데이터에서 `tools/sweep_game_db.py`로 다시 만들 수 있는 중간 파일이라 넣지 않았습니다.
- 빌드·검토 보고서, 번역 작업 폴더, 로컬 저장소의 기록: 소스가 아니며 작업 환경 정보가 들어 있어 넣지 않았습니다.
- 실행 파일·DLL·글꼴·DB 같은 바이너리와 공식 프로그램 자체: 공식 2.4.0은 상류 릴리스에서 받으세요.
- 상류의 나머지 소스(`src/` 밖의 파일)는 상류 저장소의 태그 `2.4.0`에 공개되어 있습니다.
- 넣지 않은 파일의 전체 목록과 이유는 맨 위의 `SOURCE_TREE.md`(「Not included」)에 있습니다.

## 텍스트 출처 / Text sources


- 공식 한국어 명칭과 설명: [nanoka](https://nte.nanoka.cc)(데이터 https://static.nanoka.cc/nte/1.5.4/). 스킬 이름과 스킬 설명 문장,
  각성, 공명, 재료는 nanoka에서만 가져오며, nanoka에 한국어가 없으면(예: Exe의 텍스트) 중국어 원문을 그대로 보여 줍니다.
  각성과 돌파는 nanoka의 표기를 따릅니다(觉醒 = 각성, 一觉 = Lv.1 각성, 突破 = 돌파). nanoka, Global 2.3.7, KO 2.3.1 어디에도 없는
  스킬 레벨 힌트 라벨 4개는 nanoka의 공식 단어로만 조합했습니다(예: 「极轨终结」冷却时间 = 「울티메이트」 쿨타임).
- 게임 데이터는 nanoka에 없는 경우에만 NTE Drive Calc Global 2.3.7의 비공식 번역을 씁니다: 이름 82개, 용어집 `glossary_240`의
  Global 용어 151개(능력치 62, 일반 용어 55, 심연 역·전후반 16, 연회 라벨 13, 품질 색 5)와 같은 용어집의 설명 라벨 2개, 스킬 레벨
  힌트 라벨과 수치 템플릿 188개(그중 42개는 공식 명칭으로 갱신), 스킬 외 설명 67개(던전 30, 시즌 버프 13, 메커니즘 상수 12,
  마녀의 축복 7, 아크 유형 적합 문구 5). 스킬 이름과 스킬 설명 문장, 각성, 공명, 재료에는 쓰지 않습니다. KO 2.3.1의 번역은 게임
  데이터에 쓰이지 않았습니다(0개).
- UI 언어 팩 `ko-KR.json`(메시지 10,900개)은 NTE Drive Calc Global 2.3.7과 KO 2.3.1의 한국어 번역(번역 메모리 `l10n/data/tm.json`)을
  바탕으로 합니다.
  7,708개는 그 번역으로 채웠고(두 버전의 번역이 같은 것 7,131개, Global 2.3.7에만 있는 것 171개, KO 2.3.1에만 있는 것 406개),
  3,192개는 2.4.0을 위해 새로 번역했습니다. 그 뒤 검토와 게임 데이터 명칭 맞춤으로 일부 문구를 고쳤습니다.
- 게임 자료: Neverness To Everness / 异环의 명칭, 캐릭터, 아트워크, 텍스트 등의 권리는 각 권리자에게 있습니다. 이 패치는 공식과
  관계없는 비공식 도구입니다.

---

## 中文摘要

对应源码（AGPL-3.0 第 5、6、13 条）：随发布附带的 `NTE_Drive_Calc_2.4.0_KO_source.zip`，以及 https://github.com/LuinDe/NTE-Drive-Calc-KO
的标签 `v2.4.0-ko`（两者文件相同）。上游：https://github.com/NTE-tools/NTE-Drive-Calculator ，基准提交
`5a9e554d1a126093a719fd3d23296108335f7a02`（2.4.0，标签 `2.4.0`；官方可执行文件的 1,312 个 `src.*` 模块与该提交结构一致）。
韩语补丁只在官方 2.4.0 可执行文件的 PYZ 中重新编译 21 个、新增 7 个 `src.*` 模块；其余 1,576 个非 src 的 PYZ 条目及 PYZ 以外的
归档条目与官方逐字节相同（仅重算 PE 校验和）。修改日期：2026-12-18。界面文本以上游格式的语言包 `ko-KR.json` 提供。
官方韩语名称与说明来自 nanoka；nanoka 缺少时，游戏数据只使用 Global 2.3.7 的非官方译文（技能名称与技能说明句、觉醒、共鸣和材料
除外）。启动时的语言包同步与安装标记处理不会更改用户已选择的语言。

## English summary

Corresponding Source (AGPL-3.0 sections 5, 6 and 13): `NTE_Drive_Calc_2.4.0_KO_source.zip`, attached to the release,
and tag `v2.4.0-ko` of https://github.com/LuinDe/NTE-Drive-Calc-KO (the same files). Upstream:
https://github.com/NTE-tools/NTE-Drive-Calculator, base commit `5a9e554d1a126093a719fd3d23296108335f7a02` (2.4.0, tag
`2.4.0`; all 1,312 `src.*` modules of the official binary match it structurally). The Korean patch recompiles 21 and
adds 7 `src.*` modules inside the official 2.4.0 PYZ; the 1,576 non-src PYZ entries and every other archive entry stay
byte-identical, and only the PE checksum is recomputed. Modified on 2026-12-18. The UI text is the upstream-format
language pack `ko-KR.json`. Official Korean names and texts come from nanoka; where nanoka has none, the game data uses
only Global 2.3.7's non-official wordings (never for skill names, skill description sentences, awakenings, resonances
or materials). Startup pack syncing and the install marker never change a language the user has chosen.
