# NTE Drive Calc 2.4.0 Korean patch v2.4.0-ko: source tree

The Corresponding Source of the Korean patch v2.4.0-ko for NTE Drive Calc 2.4.0 (https://github.com/NTE-tools/NTE-Drive-Calculator, tag `2.4.0` = commit `5a9e554d1a126093a719fd3d23296108335f7a02`), licensed under the GNU AGPL-3.0 (`LICENSE`; notices in `NOTICE.md`).

Exported by `export/export_source.py` with `export/allowlist.json` from fixed commits of the repositories below. No repository history is included. `SOURCE_MANIFEST.json` lists the size, SHA-256 and origin of every other file of this tree.

## Origins

| Origin | Commit | What |
|---|---|---|
| overlay-240 | `5f5b21692b7642c2e0dc16316e14687db8dd1b29` | KO overlay on upstream 2.4.0: src (upstream 2.4.0's frozen src modules with the KO changes), tests, tools and game-data records. Local repository: its history is never published, only this export of one commit. |
| l10n-240 | `23fc5a71a1b1b102f2faf5a6af1c82af813185d0` | ko-KR UI language pack with its build and validation tools and translation data. Local repository: its history is never published, only this export of one commit. |
| ko-240-release | `456bb160cf6727b0831e956eb51dfa4b6942ed10` | the release folder: the exe build and its gates, the installer, the release documents and this export tool; read from its working tree unless --release-ref names a commit. |
| upstream | `5a9e554d1a126093a719fd3d23296108335f7a02` | upstream NTE Drive Calc at tag 2.4.0 (public). |
| NTE-Drive-Calc-Global | `5c50a254790818bbe1a0b8e33bf0761d18e69b3f` | NTE Drive Calc Global, the maintainer's AGPL-3.0 repository, public tag v2.3.7. |
| NTE-Drive-Calc-KO | `cc222b22f34d7d57acfec6d34367914cff69729e` | the KO repository, at the commit of its branch docs/upstream-move that holds the ReShade/DLSS coexistence guide (pinned, so that a moved branch cannot change the export unnoticed). |

## Layout

| Path | Files | Origin | What |
|---|---:|---|---|
| `src/` | 1422 | overlay-240 | Corresponding Source of the patched exe: the overlay commit's src tree |
| `tests/` `*.py` | 24 | overlay-240 | the overlay's test suites |
| `tools/` `gen_game_ko.py`, `sweep_game_db.py`, `collect_component_hashes_240.py` | 3 | overlay-240 | generators of the generated src modules |
| `data/` `game_ko/decisions.json`, `game_ko/provenance.json`, `game_ko/todo.json`, `component_hashes_240.json` | 4 | overlay-240 | game-data decisions, provenance and records |
| `data/nanoka-cache/` `MANIFEST.json` | 1 | overlay-240 | how to obtain the nanoka cache |
| `l10n/packs/` `ko-KR.json` | 1 | l10n-240 | the ko-KR UI language pack |
| `l10n/data/` `glossary_240.json`, `style_ko.txt`, `han_allowlist.txt`, `ko_assembly_fixes.json`, `ko_review_fixes.json`, `ko_alignment_fixes.json`, `ko_awakening_fixes.json`, `ko_keep_chinese.json` | 8 | l10n-240 | translation data: glossary, style guide, Han allowlist and fix records |
| `l10n/data/` `tm.json` | 1 | l10n-240 | translation memory |
| `l10n/tools/` `*.py`, `tests/*.py` | 24 | l10n-240 | the pack's build and validation tools with their tests |
| `LICENSE` | 1 | upstream | GNU AGPL-3.0 text |
| `tools/rebuild_exe_l10n.py` | 1 | NTE-Drive-Calc-Global | the PYZ rebuild tool |
| `assets/guide_ko/` `1.png`, `2.png`, `3.png`, `4.png`, `5.png`, `6.png`, `7.png` | 7 | NTE-Drive-Calc-Global | the Korean guide images |
| `docs/` `COEXIST_RESHADE_DLSS.ko.md`, `images/*.png` | 5 | NTE-Drive-Calc-KO | the ReShade/DLSS coexistence guide |
| `./` `README.md`, `RELEASE_NOTES.md`, `SOURCE_OFFER.md`, `NOTICE{,.md,.txt}` | 4 | ko-240-release | the 2.4.0 release documents |
| `docs/payload/` | 4 | ko-240-release | the installer's payload texts |
| `tools/` `build_exe_ko240.py`, `build_installer_ko240.py` | 2 | ko-240-release | the exe and installer build scripts |
| `tools/frozen_tree.py` | 1 | ko-240-release | the rule behind src/ |
| `tools/` `stamp_docs_ko240.py` | 1 | ko-240-release | the release documents' stamping tool |
| `tools/` `*.py`, `*.md` | 1 | ko-240-release | the gates and helpers of the exe and installer builds |
| `installer/` `setup_240.iss` | 1 | ko-240-release | the KO installer script |
| `tests/docs/` `test_stamp_docs_ko240.py`, `**` | 1 | ko-240-release | the tests of the stamping tool |
| `tests/` `**/*.{py,ps1,md,json,txt,iss,bat,cmd}` | 1 | ko-240-release | the exe and installer scenario tests |
| `export/` `export_source.py`, `allowlist.json`, `tests/*.py` | 3 | ko-240-release | this export tool, its allowlist and its tests |
| `KO_MODIFICATIONS.diff` | 1 | generated | the changes to upstream's src: 21 modified, 7 added, 0 deleted (git diff against the base) |
| `l10n/data/nanoka/MANIFEST.json` | 1 | generated | URL, size and SHA-256 of the nanoka copies of the pack work, which are not published |
| `SOURCE_TREE.md` | 1 | generated | this file |
| `SOURCE_MANIFEST.json` | 1 | generated | size, SHA-256 and origin of every other file |

## Rebuilding

1. **The exe.** Take `NTE_Drive_Calc.exe` (SHA-256 `3376f0cd526ea4b376600d53f756f2131e51991fef4c9a8e2b7c6da2ccd5eb83`) from the official installer `NTE_Drive_Calc_Setup_2.4.0.exe` (SHA-256 `7becc77f04307909f12e5144641e367bb7d90e7f30f8ef53a1037aba934c0fd9`), then run with CPython 3.11, the version the exe embeds:

   ```
   python -I -B tools/rebuild_exe_l10n.py <official NTE_Drive_Calc.exe> src <new NTE_Drive_Calc.exe> --list-added
   ```

   It recompiles the 21 modified upstream modules, adds the 7 new ones and copies every other part of the exe unchanged, with a new PE checksum. The release builds and their checks are `tools/build_exe_ko240.py`, `tools/build_installer_ko240.py`, `tools/exe_gates_ko240.py` (they export src from a commit of the overlay repository; see their usage). `tools/frozen_tree.py` made the base of `src/` from upstream's tree: only the src modules the official exe froze.
2. **The installer.** `installer/setup_240.iss`, compiled with Inno Setup 6.7.3 (Korean.isl) by `tools/build_installer_ko240.py`, which passes the payload folder and the hashes as /D definitions (the script's header lists them); the payload texts are in `docs/payload` and the Korean guide images in `assets/guide_ko`.
3. **The language pack.** `l10n/packs/ko-KR.json` is the pack itself and is edited directly; `l10n/tools/validate_pack.py` and `l10n/tools/lint_pack.py` check it. How it was made: `l10n/tools/build_packs.py` fills a candidate pack from the translation memory and the glossary, `l10n/tools/assemble_ko.py` assembles the pack from the signed-off candidate, the six translator outputs and the fix records, and `apply_review_fixes.py`, `apply_alignment_fixes.py` and `apply_awakening_fixes.py` then apply the later fix records. The signed-off candidate and the translator outputs are not in this tree (see Not included), so the published tools check and edit the pack but do not rebuild it from scratch (see each tool's usage; they read upstream 2.4.0's base catalog from `official240/app/_internal/assets/locales/zh-CN.json` beside `l10n/`).
4. **The game data.** `tools/gen_game_ko.py` regenerates `src/i18n_data_ko.py`, `src/i18n_desc.py` and `data/game_ko/provenance.json` and `todo.json`. It also needs `data/game_ko/sweep_240.json` (`tools/sweep_game_db.py`, from upstream 2.4.0's databases), the nanoka files listed in `data/nanoka-cache/MANIFEST.json` and `l10n/data/nanoka/MANIFEST.json`, the glossary and the pack in `l10n/`, and the Global 2.3.7 and KO 2.3.1 sources; its usage describes the folder layout (`--work`).
5. **The release documents.** `tools/stamp_docs_ko240.py` fills the release date and the hashes from the exe and installer build records into the documents and the payload texts and writes the GitHub release text. It works on the release folder's layout (`docs/README.md` and the other documents, which this tree keeps at its top); its tests are in `tests/docs`.

## Not included

Every rule of `export/allowlist.json` that leaves files out (file counts are in each export's report, not here, so that this file depends only on the exported inputs):

- **the raw nanoka cache** (`data/nanoka-cache/1.5.4/**` of overlay-240): Third-party game-text JSON copied from static.nanoka.cc; its redistribution terms are unknown, so it is not published. data/nanoka-cache/MANIFEST.json gives the URL, size and SHA-256 of each file instead.
- **the game-DB sweep** (`data/game_ko/sweep_240.json` of overlay-240): An intermediate extraction (2.7 MB) of every display string of upstream's own 2.4.0 databases; tools/sweep_game_db.py regenerates it from data/game_static.sqlite3 and data/role_catalog/game_static.sqlite3 of upstream tag 2.4.0 (public). Not a decision and not needed to rebuild the exe.
- **build and review reports** (`reports/**` of overlay-240): Internal review, integration and coverage records of the build (review records, integration and runtime reports, the draft that the release's SOURCE_OFFER.md replaces, and gen_game_ko.py's regenerable coverage report). The git-ignored scratch folders reports/tmp, reports/review_tmp and reports/share_samples (dry-run exe, test dumps, share-image renders) are in no commit, and this tool reads only commits.
- **the provisional seed** (`tools/provisional_from_ko231.py` of overlay-240): The historical seed of the overlay's first data commit; gen_game_ko.py replaced its output entirely, so it plays no part in building this release.
- **the translator outputs of the pack** (`work/ko_chunk_{1,2,3,4,5,6}.done.json` of l10n-240): The six translator outputs {key: Korean text} that tools/assemble_ko.py reads from l10n/work (its WORKDIR, beside l10n/tools) for the messages the candidate pack left unfilled. They pass every scan, but they alone do not let the published tools rebuild the pack: assemble_ko.py starts from the signed-off candidate packs/ko-KR.candidate.json, which is not published (intermediate Korean packs, below), and tools/build_packs.py does not make that candidate again (from l10n-240 b56f9d3's tm.json and glossary it writes a candidate of 962,801 bytes instead of the signed-off 998,103, and assemble_ko.py then stops with contract problems). So they stay out with the rest of work/; the pack is published in its preferred form and is edited directly.
- **the pack's build records and scratch** (`work/**` of l10n-240): Translator chunks, review, alignment and lint scripts, reports and logs of the pack work, and the tests' cache of upstream files; work/assemble, work/review, work/t5, work/tr4 and work/translator6 name the build machine's home folder. None of it is needed to build the exe or to edit the pack, which is published in its preferred form.
- **the raw nanoka copies of the pack work** (`data/nanoka/**` of l10n-240): The saved nanoka 1.5.4 files the glossary was built from, and names_zh_ko.json that tools/nanoka_names.py extracts from them: third-party data with unknown redistribution terms, like the overlay's nanoka cache. The generated l10n/data/nanoka/MANIFEST.json gives the URL, size and SHA-256 of each saved file instead.
- **the English and Japanese candidate packs** (`packs/en-US.*`, `packs/ja-JP.*`, `packs/coverage.json` of l10n-240): Unreviewed candidate packs of the Global product and their coverage summary; not part of the KO release.
- **intermediate Korean packs** (`packs/ko-KR.candidate.json`, `packs/ko-KR.candidate.provenance.json`, `packs/ko-KR.pre-review.json` of l10n-240): The signed-off step-1 candidate pack with its per-key source record and the pre-review snapshot, superseded by packs/ko-KR.json. tools/build_packs.py fills a new candidate and its record from tm.json and glossary_240.json, but not the signed-off one byte for byte.
- **repository configuration** (`.gitattributes`, `.gitignore`, `**/.gitattributes`, `**/.gitignore` in every origin): Settings of the local repositories, not source; a published repository gets its own.
- **bytecode** (`**/__pycache__/**`, `**/*.pyc`, `**/*.pyo` in every origin): Compiler leftovers, not source.
- **build outputs** (`build/**` of ko-240-release): The exe and installer rehearsal outputs (exe, setup, logs, build records): object code and records, not source.
- **this tool's outputs and reports** (`export/out/**`, `export/reports/**` of ko-240-release): The exported trees, zips, manifests and rehearsal reports: records, not source.
- **executables, logs, archives and signatures** (`**/*.exe`, `**/*.dll`, `**/*.pyd`, `**/*.log`, `**/*.zip`, `**/*.7z`, `**/*.sig`, `**/*.pdb` of ko-240-release): Object code or records, wherever they sit in the release folder; never source.
- **the rest of upstream** (every other file of upstream): Upstream's own public source at tag 2.4.0; src/ carries the modules the exe freezes (with the KO changes), and only LICENSE is taken besides.
- **the rest of NTE Drive Calc Global** (every other file of NTE-Drive-Calc-Global): The Global product, published in its own repository; only the PYZ rebuild tool and the Korean guide images are taken.
- **the rest of the KO repository** (every other file of NTE-Drive-Calc-KO): README.md, RELEASE_NOTES.md and SOURCE_OFFER.md are the 2.3.1 texts that the release's 2.4.0 documents replace; LICENSE is the same AGPL-3.0 text with CRLF line endings (upstream's committed copy is taken); src/ is the KO 2.3.1 source, published at tag v2.3.1-ko.
- **official app language-only variant** (`data/ko_upstream_overrides.json`, `packs/upstream/ko-KR.json` of l10n-240): The upstream contribution variant changes 17 hints for the official app without Korean game data or Korean search. This release ships the full Korean patch in packs/ko-KR.json instead.
- **the KO 2.3.1 translation kit**: the maintainer's private working folder, which the l10n tools read only from --kit or NTE_KO_KIT; no file of it is part of this tree.
