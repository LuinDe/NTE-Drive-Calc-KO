# KO overlay: integration - end-to-end ko-KR/zh-CN scenarios, data contract, pack consistency and the game-DB sweep.
"""End-to-end checks of the assembled KO overlay for upstream 2.4.0 (tests/run_all.py runs them with every suite).

Every scenario runs in a fresh child process (the Qt hooks are process-wide) and goes end to end:

1. A temp install as the KO installer leaves it: ``{app}\\_internal`` holds copies of the official 2.4.0 base
   catalog, game DB (+ manifest), shared DB and share-image assets; ``{app}\\config\\locales\\ko-KR.json`` is the
   l10n-240 pack.  ko-KR: the ``{app}\\ko_patch\\select_locale`` marker; zh-CN: the user chose zh-CN.
2. Upstream's real ``prepare_application_runtime`` (normal install: data root = {app}), then the statements of
   ``MainWindow.__init__`` in the tree's own ``src/ui/app.py`` from the catalog freeze through
   ``set_display_catalog``, executed as written (dialog defaults, KO install, upstream projection: the app order).
3. Real 2.4.0 widgets and helpers: QLabel/QPushButton/QComboBox/QListWidget/item views, SearchableComboBox, line and
   text editors with typed keys, the battle-target panel's save path (target_vitals.py), WarehouseInventoryModel and
   both warehouse filters, match_pinyin, the static-catalog controller over the real providers (SQL search),
   StaticGameDataDao on the temp DB copy, and the loadout share renderer inside ``share_text_translation(project)``
   as the share dialog runs it.

ko-KR (overlay tree): catalog lines projected by the pack, game names shown in Korean and read back in Chinese,
whole game texts never cut by a catalog template, the review round 1 cases on real widgets (R01: the '...提升' names
after a projected prefix render whole; R03: a pre-filled name the user edits reads back in Chinese, also through the
target panel's save; 'A通': the feast candidate lines keep their difficulty word; R02: Korean static-catalog searches
complete about as fast as a Chinese one, timings recorded), the game-folder protection messages in Korean, DESC Korean
through the real reader, Hangul and choseong search, a Korean share image whose every drawn glyph exists in the font
it is drawn with, tr()/desc() over every display string of data/game_ko/sweep_240.json (leftover Chinese explained
by data/game_ko/todo.json; Exe and no-source texts shown entirely in Chinese), and the ko-KR pack against the game
data (decision D-pack: the same Korean name in every catalog message, or a documented reason).

Fix round 2 (the round-2 verifier findings), on the same real widgets: battle-report buff lines built by the real
battle-report code whose names end in 提升 render every name whole (V2-N02); a Chinese catalog line carrying a user's
Hangul value shows the catalog's Korean on the surfaces only the KO layer hooks, as on an upstream-wrapped label, and
a line upstream already projected stays whole there (V2-N03); an Exe (1074) text inside a longer line keeps its own
punctuation, also in an edited field (V2-N06); names a user typed match squashed and initial-consonant queries across
their spaces while a game text keeps its fields (V2-N04, search); the skill titles 귀소 and 강펀치! replace the voice-line
and profile wordings (game data); the six pack lines reported after round 1 now read the game data's names.

Fix round 3, on the same real widgets: battle-report lines joining analysis-rule names with '、' show every name as the
catalog does, joined with ', ' (V3-M02, display guard rule 5; 恶魔之血 = 악마의 피 is a TERMS name now); the loadout
share image's awakening badge reads 'Lv.3' under ko-KR and keeps upstream's '3觉' under zh-CN (share decision); the
static catalog's skill record and the character page's skill tab show the skill level-hint labels and value templates
nanoka lacks in their Global 2.3.7 wording (D-src as amended by the maintainer on 2026-12-01); the awakening and
breakthrough lines follow nanoka's notation (D-rules as amended on 2026-12-01: 觉醒 = 각성, 一觉 = Lv.1 각성, 零觉 =
Lv.0 각성, 突破 = 돌파), and the withdrawn notation (돌파 for 觉醒, 돌파 효과 ①, 0돌파, 레벨 돌파 for 突破) shows nowhere in
the rendered game-DB sweep or the ko-KR pack.

Fix round 4 (findings K02-K04), on the same real widgets: the battle-report labels the code builds from awakening and
breakthrough words that no catalog line matches whole (K02: Zankou's form buffs '狩（觉醒一）' / '惑（零觉）' from the
real BattleZankouFormBuffService, in the battle-report lines built from them, and the battle editor's change summary
set by the real BattleMarginalPage method) show 'Lv.1 각성' / 'Lv.0 각성' and 돌파 전/후/미상; the skill level-hint
labels of coordinator decision K03 show as decided on the static catalog's skill records (compositions of official
nanoka words, the Global wording where Global has the label, the rest Chinese as a whole); the credits of the release
documents carry the counts of data/game_ko/provenance.json and of the pack's build records (K04, CreditTests).

Fix round 5 (coordinator rulings J01, J02b, J04 and CS), on the same real widgets: the level-hint label 全队攻击提升
keeps its Chinese as a whole (J01: an identity TERMS key, shown exactly as stored after the R01 prefixes, inside the
battle-report buff lines and on the Raven ultimate's skill records); the level-hint label 暴击伤害提升 shows the
Global/KO wording 치명 피해 증가 on GA_Nanally_Skill's record while every other path keeps the TERMS stat name 치명 피해
상승 (J02b: the battle-report lines of the 森林萤火之心 suit buff, the R01 lines); the full-width parentheses of
translated runtime labels show half-width with the pack's spacing (J04: '사냥 (Lv.1 각성)' like the pack's '카덴차 악장
(Lv.5 각성)', 'Lv.80(돌파 전)' with the pack's suffix line '(돌파 전)'); the battle editor's change summary reads entirely
in Korean, each part as the pack writes it (CS, display guard rule 6: 호감도 10, 아크 Lv.60(돌파 미상)/재련1, 스킬
10/10/10).

Fix round 6 (coordinator rulings K01-K04 and K06), on the same real widgets: the change summary reads entirely in
Korean also for an arc at level 1-9, which has no breakthrough suffix, and for a profile without an arc level (K01:
'아크 Lv.1/재련1', '아크 Lv.9/재련1'; its tooltip too); every line render_battle_event_type writes projects once,
project(project(x)) == project(x), and shows the same on a QLabel, a table item and upstream's ElidedTextLabel and
TextActionButton (which project the caption again), also when set again from its own text(), and so does the hit log's
type column as the real BattleAnalysisLogMixin._render_log fills it (K02); the Korean lines the runtime code builds
with full-width parentheses (the analysis progress '… (3/10)', marginal gains '+12,345 (+5.00%)', durations
'12.3s (15.0s)', the battle-analysis environment names '… · Abyss_14 (11-13—11-27) · …', the identification counter)
show them half-width with the pack's spacing, while a path keeps its marks to the end of its line and an editable field
the text a user may have typed (K03); the share image's fork line, built by the real share service, shows the pack's
재련 (K04: 'Lv.80 · 템플릿 · 재련 1 · 설정'); the level-hint label 「致约清算」伤害提升至 shows nanoka's label word 피해
증가 on its skill record, through the DAO (K06: a recorded 'label word' decision).

zh-CN (decision D-zh): the overlay tree and the pristine base tree (commit a681cd9, read with ``git archive``) run
the same scenario.  The display and search layer is a strict no-op: nothing is installed and every display/search
observation (texts, getters, edits, DESC rows, search results, share PNG bytes, Qt class attributes) is identical.
The exe-level KO behaviour stays on in every UI language and is asserted as the intended difference: game-folder
protection (a deploy over a foreign d3d12.dll is refused, cleanups keep it), no automatic official-update check,
the KO confirmation (in Chinese) before an official update plus the disabled reminder options, and the share-image
fallback that draws only the glyphs MiSans lacks with Malgun Gothic (upstream draws missing-glyph boxes).

In-process: the data contract of src/i18n_data_ko.py and src/i18n_desc.py, import lightness of the new modules, the
source-offer module lists, and a rebuild dry run (Global's build_tools/rebuild_exe_l10n.py on the official exe,
output in a temp folder, parsed read-only and never executed): exactly the changed upstream modules are recompiled
and the new ones added.

``python tests/test_integration_e2e.py --dump DIR`` runs the three scenarios, writes their JSON results and the
share images into DIR (use reports/tmp/e2e, which is git-ignored) and prints a summary.
"""
from __future__ import annotations

import ast
import builtins
import collections
import contextlib
import dataclasses
import hashlib
import io
import itertools
import json
import math
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import types
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OVERLAY = HERE.parent
WORK = OVERLAY.parent
OFFICIAL_INTERNAL = WORK / "official240" / "app" / "_internal"
L10N = WORK / "l10n-240"
PACK = L10N / "packs" / "ko-KR.json"
GLOSSARY = L10N / "data" / "glossary_240.json"
KEEP_CHINESE = L10N / "data" / "ko_keep_chinese.json"
ALIGNMENT_FIXES = L10N / "data" / "ko_alignment_fixes.json"
PROVENANCE = OVERLAY / "data" / "game_ko" / "provenance.json"
SOURCE_OFFER = OVERLAY / "reports" / "SOURCE_OFFER_240.draft.md"
INTEGRATION_REPORT = OVERLAY / "reports" / "integration.md"
GENERATOR = OVERLAY / "tools" / "gen_game_ko.py"
BASE_COMMIT = "a681cd9"  # upstream 2.4.0 (5a9e554) src, exactly the modules the official exe freezes
KO, ZH = "ko-KR", "zh-CN"

_CJK_RANGE = f"{chr(0x4E00)}-{chr(0x9FFF)}"
CJK = re.compile(f"[{_CJK_RANGE}]")
CJK_RUN = re.compile(f"[{_CJK_RANGE}]+")
HANGUL = re.compile(f"[{chr(0x1100)}-{chr(0x11FF)}{chr(0x3130)}-{chr(0x318F)}{chr(0xAC00)}-{chr(0xD7A3)}]")
# The 19 initial consonants (compatibility jamo) in syllable order.
CHOSEONG = "".join(chr(code) for code in (0x3131, 0x3132, 0x3134, 0x3137, 0x3138, 0x3139, 0x3141, 0x3142, 0x3143,
                                           0x3145, 0x3146, 0x3147, 0x3148, 0x3149, 0x314A, 0x314B, 0x314C, 0x314D,
                                           0x314E))
CREDIT = "Wuyi / NTEUID"
STUBBED_IF_MISSING = ("mss", "mss.tools", "cv2")  # shipped in the exe, absent from the test env, never used here
REQUIRED_INPUTS = (OFFICIAL_INTERNAL / "assets" / "locales" / "zh-CN.json", OFFICIAL_INTERNAL / "data" / "game_static.sqlite3",
                   OFFICIAL_INTERNAL / "assets" / "loadout_share" / "manifest.json",
                   OFFICIAL_INTERNAL / "component-bundle.json", PACK)

# Review round 1 (reports/review_round1.json).  R01: the 13 game names a second projection re-cut, and the prefixes
# of the reviewer's reproduction lines; the scenario checks every TERMS name ending in 提升 that has a Korean form
# (the review's names among them) and, since fix round 5, the review's names kept Chinese as a whole (R01_KEPT).
R01_NAMES = ("伤害提升", "充能效率提升", "全队攻击提升", "敌方光抗性提升", "敌方咒抗性提升", "敌方攻击力提升",
             "敌方暗抗性提升", "敌方灵抗性提升", "敌方生命值提升", "敌方相抗性提升", "敌方魂抗性提升", "暴击伤害提升",
             "暴击率提升")
R01_PREFIXES = ("技能 · ", "说明：", "资产：")
# Fix round 5, coordinator ruling J01: the level-hint label 全队攻击提升 (黑羽's ultimate; no nanoka, Global or KO
# wording and no composition, K03) keeps the Chinese as a whole: an identity TERMS key, shown exactly as stored.
R01_KEPT = ("全队攻击提升",)
# Integration TODO 'A通': the feast candidate template with two adjacent placeholders.
FEAST_TEMPLATE = "auto.services.battle_report.targets.encounter.catalog.feast_candidates.fd875a0a9"
# R02: the reviewer's Korean queries and the Chinese baseline, global search (domain "").
CATALOG_BASELINE = "攻击"
CATALOG_QUERIES = ("제로", "치명", "공격", chr(0x3131), chr(0x314A), "피해")
# Fix round 2.  V2-N02: buff names of projected modifiers as the battle analysis names them; the real battle-report
# code (topple, replay support, hit explanation) builds the lines.  '{damage_type}提升' starts with a placeholder and
# took the end of the last name ('Buff：伤害 증가').  Round 3: 恶魔之血 = 악마의 피 is a TERMS name (nanoka, game data),
# so 'Buff：恶魔之血：伤害提升' shows the catalog's Korean of the rule-target line DEMON_RULE (악마의 피: 피해 증가).
# Fix round 5: 全队攻击提升 keeps the Chinese as a whole (J01) and is shown exactly as stored inside the lines; the
# 森林萤火之心 suit buff (J02B_SUIT) keeps the TERMS stat name 치명 피해 상승 in each of its lines (J02b).
BUFF_GROUPS = (("伤害提升",), ("恶魔之血：伤害提升",), ("暴击率提升", "伤害提升"), ("全队攻击提升", "敌方光抗性提升"),
               ("暴击率提升", "恶魔之血：伤害提升"), ("森林萤火之心：暴击伤害提升",))
N02_LINES = ("Buff：伤害提升", "Buff：恶魔之血：伤害提升", "暴击率提升、伤害提升")  # the lines the verifier saw cut
DEMON_RULE = "auto.services.battle_report.buffs.equipment_suits.module.t263dcad1"  # '恶魔之血：伤害提升'
HIT_SOURCES = "battle_report.hit_explanation.projection.line"  # '…\n  来源：{sources}'
# Fix round 3.  V3-M02 (display guard rule 5): the battle report joins analysis-rule names, each a registered catalog
# line (or a line a registered template renders) only on its own.  The review's names (the feast rule, now a TERMS
# name too: Global 2.3.7 wording; 恶魔之血：伤害提升), the 休息日 rule template (a name holding '、' itself) and rule
# lines the term pass alone leaves half Chinese, picked at run time.
FEAST_RULE = "auto.services.battle_report.characters.skill_buffs.load_rules.t4e68ce97"  # '千钧隆重的饕餮宴：队友攻击力'
RISHI_RULE = "auto.services.battle_report.forks.damage_completion.rules_rishi.f5926af63"  # '休息日：日蚀持续 {duration} 秒、…'
RISHI_VALUES = {"duration": "40", "energy": "10", "stack_limit": "5", "cooldown": "300"}
NAME_SEPARATOR, NAME_JOIN = "、", ", "
# Share decision: under ko-KR the awakening badge reads 'Lv.N' instead of upstream's 'N觉' (the value the 2.4.0 share
# service writes: no catalog, so the suffix is the Chinese fallback 觉); zh-CN keeps upstream's badge.
AWAKENING_VALUE, AWAKENING_BADGE_KO = "3觉", "Lv.3"
# D-rules as amended by the maintainer on 2026-12-01 ("각성으로 바꿔 줘", nanoka's notation): the decided Korean of the
# awakening and breakthrough terms.  The withdrawn rule (觉醒 = 돌파, 一觉 = 돌파 효과 ①, 零觉 = 0돌파, 突破 = 레벨 돌파)
# must show nowhere (withdrawn_notation).
LEVELS = "一二三四五六"
AWAKENING_DECIDED = {
    "觉醒": "각성", "觉醒等级": "각성 레벨", "觉醒效果": "각성 효과", "突破": "돌파", "突破等级": "돌파 레벨",
    "等级突破": "레벨 돌파", "角色突破": "캐릭터 돌파", "弧盘突破": "아크 돌파", "零觉": "Lv.0 각성",
    **{f"{level}觉": f"Lv.{number} 각성" for number, level in enumerate(LEVELS, 1)},
    **{f"觉醒{level}": f"Lv.{number} 각성" for number, level in enumerate(LEVELS, 1)},
    "三觉共鸣": "Lv.3 각성 공명", "六觉共鸣": "Lv.6 각성 공명"}
# Catalog templates naming a breakthrough stage and an awakening count, with the values the check fills in.
AWAKENING_TEMPLATES = {"static_catalog.skills.passive.unlock_stage": {"stage": "3"},
                       "teams.target_view.growth": {"level": "80", "stage": "6", "awake": "3"}}
AWAKENING_LEVEL_ZH = re.compile(r"零觉|[一二三四五六]觉(?!醒)|觉醒[一二三四五六]|\d级觉醒|\d觉(?!醒)|\{\w*\}觉(?!醒)")
AWAKENING_SLOT_ZH = re.compile(r"觉醒|[零一二三四五六]觉|\d觉|\{\w*\}觉")  # one 각성 each
# Fix round 4, K02: labels the battle-report code builds from awakening/breakthrough words, which no catalog line
# matches whole.  Zankou (1036): f"{name}（{form_label}）" with form_label 觉醒一 (awakening Effect1 on) or 零觉 (off),
# zankou.py; the battle editor's change summary (marginal page) joins character_level_summary's 'Lv.80（突破前）' and
# fork_level_summary's '弧盘 Lv.60（突破未知）/精1' with other parts.
ZANKOU_ID = 1036
ZANKOU_FORMS = {"觉醒一": "Lv.1 각성", "零觉": "Lv.0 각성"}
# Fix round 5, coordinator ruling J04 (l10n-240 data/style_ko.txt section 3): the full-width parentheses of translated
# text show half-width, spaced as the ko-KR pack writes them: ' (' after a word for an explanation (the pack's
# battle-report awakening labels, PACK_AWAKENING_LABEL: 华彩乐章（觉醒五） = '카덴차 악장 (Lv.5 각성)'), no space after a
# number or at the start of a text (the pack's suffix lines '（突破前）' = '(돌파 전)', which the page appends to 'Lv.80').
BREAKTHROUGH_SUFFIXES = {"（突破前）": "(돌파 전)", "（突破后）": "(돌파 후)", "（突破未知）": "(돌파 미상)"}
PACK_AWAKENING_LABEL = re.compile(r"[^（）]+（(觉醒[一二三四五六]|[一二三四五六]觉共鸣)）")
# The marginal page's other parts that no catalog line matches inside the joined summary ('好感10' / '未启用好感10',
# '技能 10/10/10', and the '精1' of fork_level_summary, which the page calls without the catalog) were shown in Chinese
# until fix round 4; since fix round 5 (coordinator ruling CS, display guard rule 6) each reads as the pack writes it
# alone (CHANGE_SUMMARY_PARTS), so nothing is left.
CHANGE_SUMMARY_LEFT: frozenset[str] = frozenset()
# The profiles _observe_change_summary hands the page (character breakthrough stage, arc breakthrough stage, 好感10
# on, arc level) and the suffixes the page's character_level_summary / fork_level_summary give them with its stand-in
# details (Lv.80 between the stages 5 and 6; the arc's Lv.60, the cap of its stage 3).  Fix round 6 (coordinator ruling
# K01): an arc at level 1-9 has no breakthrough suffix ('弧盘 Lv.1/精1', '弧盘 Lv.9/精1'), and a profile without an
# arc level is Lv.1 (change_summary.py: 'int(profile.get("fork_level") or 1)').
CHANGE_SUMMARY_PROFILES = ((5, None, True, "（突破前）", "（突破未知）", 60), (6, 3, False, "（突破后）", "（突破前）", 60),
                           (5, 4, True, "（突破前）", "（突破后）", 60), (5, None, True, "（突破前）", "", 1),
                           (6, None, False, "（突破后）", "", 9), (5, None, True, "（突破前）", "", None))
CHANGE_SUMMARY_TOOLTIP = "ui.battle_report.refresh_change_summary.change_summary_4"  # the tooltip's catalog line
# CS: the catalog lines of the summary's parts (key, values, the 2.4.0 zh-CN base text the page writes or calls).
_SUMMARY_KEYS = "auto.features.battle_report.marginal.page.refresh_change_summary."
CHANGE_SUMMARY_PARTS = {
    "awakening": (_SUMMARY_KEYS + "f08c19bf8", {"awakening_count": "3"}, "{awakening_count}觉"),
    "like_on": (_SUMMARY_KEYS + "t4eae82ab", {}, "好感10"),
    "like_off": (_SUMMARY_KEYS + "e5c9c848", {}, "未启用好感10"),
    "fork": ("auto.features.battle_report.editing.change_summary.fork_level_summary.f97c1ce7c",
             {"level": "60", "refinement": "1"}, "弧盘 Lv.{level}{suffix}/精{refinement}"),
    "skills": ("official_role.native_profiles.label.skill_with_id", {"skill_id": "10/10/10"}, "技能 {skill_id}"),
    "equipment": (_SUMMARY_KEYS + "f022c219a", {"core_count": "1", "drive_count": "2"},
                  "空幕{core_count}/驱动{drive_count}"),
}
# K03 (coordinator decision of 2026-12-01): a skill level-hint label nanoka, Global 2.3.7 and KO 2.3.1 all lack
# shows a composition of official nanoka words (data/game_ko/decisions.json desc_composed); where Global has the
# label, its wording with the official names refreshed wins; the others keep the Chinese as a whole.
K03_COMPOSED = {"「泛音列」释放环合值": "「오버톤」 발동 시 사이클 수치", "「音域」释放环合值": "「음역」 발동 시 사이클 수치",
                "「变轨技能：律动音浪」冷却时间": "「바이레일 스킬: 그루브 사운드」 쿨타임",
                "「极轨终结」冷却时间": "「울티메이트」 쿨타임"}
K03_GLOBAL = {"「泛音列」传导倍率提升": "「오버톤」 전도 배율 증가량"}  # Global 2.3.7: 「배음렬」 전도 배율 증가량
K03_KEPT = ("「音域」传导伤害提升", "攻击提升持续时间", *R01_KEPT)  # fix round 5, J01: 全队攻击提升 too
# Fix round 5, coordinator ruling J02b: the skill level-hint label 暴击伤害提升 (GA_Nanally_Skill, ordinal 3) shows the
# Global 2.3.7 / KO 2.3.1 wording; skill level-hint labels are exempt from the terms-consistent replacement, so the
# TERMS stat name stays for every other path (the 森林萤火之心 suit buff's battle-report lines, the R01 lines).
J02B_LABEL, J02B_WORDING, J02B_TERMS = "暴击伤害提升", "치명 피해 증가", "치명 피해 상승"
J02B_RECORD = ("GA_Nanally_Skill", 3)
J02B_SUIT = "森林萤火之心：暴击伤害提升"  # services/battle_report/buffs/equipment_suits.py: the one runtime name with it
# Fix round 6, coordinator ruling K02: every line render_battle_event_type writes (the hit log's type column,
# features/battle_report/hits/log.py; the classifications, attack types and attributes of its tables, the attributes in
# lower case too, and empty, unknown and custom values) projects once and shows the same on every widget.  Only the
# classification 未知分类 (render_battle_classification's fallback) has no pack line and no TERMS name.
EVENT_TYPE_EXTRAS = {"classification": ("", "custom_class"), "attack": ("", "custom_attack"),
                     "attribute": ("", "unknown", "none", "custom_attribute")}
UNKNOWN_CLASSIFICATION = "未知分类"
HIT_LOG_TYPE_COLUMN, HIT_LOG_PAGE_SIZE = 4, 200  # analysis/view.py: the log table's type column and page size
# K03: Korean lines the runtime code builds with full-width parentheses: the analysis progress (progress.py, the
# service's messages translated by the pack, then '（{completed}/{total}）'), the marginal gain (results.py
# _team_gain_text), the duration metric (page.py set_analysis, DURATION_FORMAT), the battle-analysis environment names
# (encounter catalog, outer_realm_period.py's period label) and the identification counter (identification/page.py).
PROGRESS_MESSAGES = ("正在读取战报并计算页面…", "正在整理页面结果…")  # services/battle_report/analysis/native_page.py
DURATION_FORMAT = "{0:.1f}s（{1:.1f}s）"  # src/features/battle_report/page.py set_analysis: metric_labels["duration"]
IDENT_COUNTER = "identification.page.render_identify_result_page.ident_summary.state"
MARKS = re.compile("[；。，、：（）]")
# A path (from its drive letter to the end of the line) and the text of an editable field keep their marks.
MARKED_PATH = "D:\\게임（백업）\\NTE；보관\\app.log"
CODE_LOCATION = "work_modes.inspection.detail.code_location"  # '代码位置：{location}'
TYPED_TEXT = "메모（1）：끝"
# K04: the share image's fork line as the real share service builds it without a catalog (2.4.0's share dialog), drawn
# when the arc has no stat rows; '精炼 {n}' shows the pack's equipment.share.fork.refinement and the number.
SHARE_FORK_SOURCES = ("template", "account")
SHARE_FORK_KEYS = ("equipment.share.source.template", "equipment.share.fork.refinement",
                   "equipment.share.source.account")
SHARE_FORK_KO = "Lv.80 · 템플릿 · 재련 1 · 설정"
# K06: 伤害提升 = 피해 증가 is a recorded nanoka label word (data/game_ko/decisions.json old_renderings, nanoka record
# 'label word': character/1039.json abilities[2].param_rows[12].label), so refresh() writes it into the one Global/KO
# label that still read 피해 상승; the level-hint labels with a 'label_words' provenance record show it on their records.
K06_LABEL, K06_WORDING, K06_GLOBAL = "「致约清算」伤害提升至", "「계약 청산」 피해 증가 후 수치", "「계약 청산」 피해 상승 후 수치"
K06_WORD = ("伤害提升", "피해 증가", "character/1039.json:.abilities[2].param_rows[12].label")
K06_RECORD = ("GA_Kuhara_UltraSkill", 3)
DECISIONS = OVERLAY / "data" / "game_ko" / "decisions.json"
SWEEP = OVERLAY / "data" / "game_ko" / "sweep_240.json"
# K04: the pack's build records in WORK\l10n-240 (the TM-filled candidate pack with its per-key provenance, and the
# translator outputs for the messages the TM did not fill), the inputs of tools/assemble_ko.py.
CANDIDATE_PROVENANCE = L10N / "packs" / "ko-KR.candidate.provenance.json"
TRANSLATOR_CHUNKS = tuple(L10N / "work" / f"ko_chunk_{n}.done.json" for n in range(1, 7))
SOURCE_TODO = OVERLAY / "reports" / "source_release_todo.md"
# V2-N03: catalog templates the verifier rendered with a user's Hangul value on KO-only surfaces.
USER_HANGUL = "김철수"
USER_TEMPLATES = ("teams.loadout.title", "teams.target_view.growth", "ui.official_role.refresh.damage_label")
SKILL_CAPTION = "ui.static_catalog.detail_sections.caption_3"  # '技能 · {value}': a line upstream projects first
# V2-N04: names a user typed (team, custom role, tab names) and the item each query must select.
USER_NAMES = ("고양이 탐정", "메인 팀")
USER_QUERIES = {"고양이탐정": 0, "ㄱㅇㅇㅌㅈ": 0, "양이탐": 0, "인팀": 1, "ㅁㅇㅌ": 1}
# Game data, fix round 2: skill titles outrank voice lines and profile sections (the replaced wordings).
ROUND2_NAMES = {"归巢": "귀소", "重拳出击！": "강펀치!", "普通攻击:重拳出击！": "일반 공격: 강펀치!"}
OUTRANKED = {"归巢": "둥지", "重拳出击！": "파워풀 펀치!"}
ROUND2_TITLE = "<Title>普通攻击：重拳出击！</>"  # the DB title (gameplay_ability_description.title_zh)
# Share-image fallback probe (D-zh): a slot name a user typed with Hangul, which MiSans cannot draw.
HANGUL_SLOT_NAME = "备用 슬롯 이름"
UPDATE_URL = "https://synthetic.invalid/setup"
NOT_PASSED = "not passed"

# D-pack consistency: catalog lines where a TERMS key stands in another sense (reviewed; no naming conflict).
OTHER_SENSE = {
    ("属性", "主副属性"): "主副属性 = main/sub stats (메인·서브 스탯), not the element 속성",
    ("属性", "公式属性"): "攻击／公式属性方 = the formula's attribute side (능력치), not the element 속성",
    ("其他", "其他队伍"): "其他 = 'other' inside a sentence (다른 팀 기능), not the label 기타",
    ("其他", "其他角色"): "其他 = 'other' inside a sentence (다른 캐릭터), not the label 기타",
    ("限定", "限定时间"): "限定时间 = a time limit (제한 시간), not the limited banner 한정",
    ("角色", "组件角色"): "组件角色 = a component role (역할), not a game character",
    ("驱动", "事件驱动"): "事件驱动 = event-driven (기반), not the drive equipment (glossary_240 note)",
    ("聚合", "聚合攻击力"): "aggregate attack (집계), not the arc type 结合",
    ("额外得分", "额外得分 {score}"): "the generic 'extra score' of monster buff options (추가 점수); the identity "
                                    "TERMS key keeps Exe's kit text Chinese",
    ("配装", "匹配装备"): "匹配 + 装备 (unmatched equipment): the characters 配装 only straddle two words",
}
# D-pack consistency: pack wordings that differ from the game data's name, reported for the pack owner.  None since
# fix round 2; a new difference fails test_the_pack_uses_the_game_data_names until it is fixed, explained or listed.
KNOWN_PACK_DIFFERENCES: dict[tuple[str, str], str] = {}
# The six differences reported after review round 1, settled by the pack in fix round 2 (WORK\l10n-240
# data/ko_alignment_fixes.json): five lines now read the game data's wording ("same"); 总评分资料不足 = 총점 데이터 부족 is
# a reviewed line the pack keeps (its 'kept' section: no game text has 总评分, Global 2.3.7 and KO 2.3.1 read 총점).
ROUND1_PACK_DIFFERENCES = {
    ("analysis_core.template.t205a96082d", "下半场"): "same",  # 上下半场: 상/하 하프 -> 전반/후반
    ("auto.features.toolbox.rewind.slot_picker.init.t4b4035eb", "评分"): "reviewed-kept",
    ("auto.services.official_role.detail.detail_model.assemble_official_role_detail.f023af3d2", "配装"): "same",
    ("auto.services.official_role.detail.inventory_contexts.load_role_inventory_contexts.fae58b891", "配装"): "same",
    ("inventory.equipment.badge.game_imported", "配装"): "same",  # 游戏配装: 게임 세팅 -> 게임 장비 세팅
    ("inventory.equipment.badge.game_incomplete", "配装"): "same",
}


def choseong(text: str) -> str:
    return "".join(CHOSEONG[(ord(ch) - 0xAC00) // 588] for ch in text if 0xAC00 <= ord(ch) <= 0xD7A3)


def _norm(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def withdrawn_notation(zh: str, ko: str) -> list[str]:
    """The renderings of the withdrawn awakening rule in ``ko`` (the Korean shown for ``zh``), read independently of
    the generator: 돌파 효과 (一觉 = 돌파 효과 ①, 觉醒效果), a circled awakening level, more 돌파 than ``zh`` has 破
    (觉醒 = 돌파, 零觉 = 0돌파; 突破 = 돌파 and 破袭 = 돌파 are the legitimate ones), more 레벨 돌파 than ``zh`` has 等级突破
    (突破 = 레벨 돌파; nanoka writes 等级突破 so) and an awakening level written N돌파 / N각성 / {n}돌파 (Lv.N 각성)."""
    found = []
    if re.search(r"돌파\s?효과", ko) and "突破效果" not in zh:
        found.append("돌파 효과")
    if re.search(r"(?:돌파|각성)(?:\s?효과)?\s?[①-⑥]", ko):
        found.append("circled level")
    if ko.count("돌파") > zh.count("破"):
        found.append("돌파 for 觉醒")
    if ko.count("레벨 돌파") > zh.count("等级突破"):
        found.append("레벨 돌파 for 突破")
    if AWAKENING_LEVEL_ZH.search(zh) and re.search(r"(?<![\w.{])[0-6]\s?(?:돌파|각성)|(?<!Lv\.)\{\w*\}\s?(?:돌파|각성)",
                                                   ko):
        found.append("N돌파/N각성 for Lv.N 각성")
    return found


# ═════════════════════════════════════════════════════════════════════════ child process: one scenario ═══


def _stub_missing_modules() -> list[str]:
    import importlib.util

    class _Stub(types.ModuleType):
        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            value = type(name, (), {"__init__": lambda self, *args, **kwargs: None})
            setattr(self, name, value)
            return value

    stubbed = []
    for name in STUBBED_IF_MISSING:
        if name in sys.modules:
            continue
        parent, _, leaf = name.rpartition(".")
        if parent:
            if not isinstance(sys.modules.get(parent), _Stub):
                continue
        elif importlib.util.find_spec(name) is not None:
            continue
        module = _Stub(name)
        module.__path__ = []
        sys.modules[name] = module
        if parent:
            setattr(sys.modules[parent], leaf, module)
        stubbed.append(name)
    return stubbed


def _qt_snapshot() -> dict[str, int]:
    """Every Python function sitting on a PySide6 class (a monkeypatch always leaves one there), by identity."""
    from PySide6 import QtCore, QtGui, QtWidgets

    snapshot = {}
    for module in (QtCore, QtGui, QtWidgets):
        for class_name, cls in list(vars(module).items()):
            if not isinstance(cls, type):
                continue
            for name, value in list(vars(cls).items()):
                function = value.__func__ if isinstance(value, (staticmethod, classmethod)) else value
                if isinstance(function, types.FunctionType):
                    snapshot[f"{module.__name__}.{class_name}.{name}"] = id(function)
    return snapshot


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def _app_block(src_root: Path):
    """The MainWindow.__init__ statements from the catalog freeze through set_display_catalog, as written."""
    path = src_root / "src" / "ui" / "app.py"
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    window = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "MainWindow")
    init = next(node for node in window.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")

    def freezes_catalog(stmt) -> bool:
        return isinstance(stmt, ast.Assign) and any(
            isinstance(target, ast.Attribute) and target.attr == "text_catalog" for target in stmt.targets)

    def sets_display_catalog(stmt) -> bool:
        return (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                and getattr(stmt.value.func, "id", None) == "set_display_catalog")

    start = next(index for index, stmt in enumerate(init.body) if freezes_catalog(stmt))
    end = next(index for index, stmt in enumerate(init.body) if sets_display_catalog(stmt))
    body = init.body[start:end + 1]
    lines = text.splitlines()[body[0].lineno - 1:body[-1].end_lineno]
    bound = {"self"}
    for node in ast.walk(ast.Module(body=body, type_ignores=[])):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            bound.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            bound.add(node.id)
    free = sorted({node.id for node in ast.walk(ast.Module(body=body, type_ignores=[]))
                   if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)} - bound - set(dir(builtins)))
    code = compile(ast.Module(body=body, type_ignores=[]), "src/ui/app.py", "exec")
    return code, free, [line.strip() for line in lines if line.strip()]


def _shown(obj, getter: str, *args):
    """What Qt itself displays: the original Qt getter in place before any KO hook."""
    display = sys.modules.get("src.i18n_display")
    originals = getattr(display, "_originals", {}) if display is not None else {}
    for cls in type(obj).__mro__:
        original = originals.get((cls, getter))
        if original is not None:
            return original(obj, *args)
    return getattr(obj, getter)(*args)


def _keys(widget, text: str) -> None:
    """Type ``text`` key by key, each key event carrying its character as an input method sends it.

    QTest.keyClicks is not used: PySide 6.12 aborts the process on characters outside Latin-1 (Hangul)."""
    from PySide6 import QtCore, QtGui
    from PySide6.QtWidgets import QApplication

    for char in text:
        for kind in (QtCore.QEvent.Type.KeyPress, QtCore.QEvent.Type.KeyRelease):
            QApplication.sendEvent(widget, QtGui.QKeyEvent(kind, 0, QtCore.Qt.KeyboardModifier.NoModifier, char))


def _type_at_end(widget, text: str) -> None:
    """What a user does: put the cursor at the end of the field and type."""
    from PySide6 import QtGui
    from PySide6.QtWidgets import QLineEdit

    if isinstance(widget, QLineEdit):
        widget.setFocus()
        widget.end(False)
    else:
        cursor = widget.textCursor()
        cursor.movePosition(QtGui.QTextCursor.MoveOperation.End)
        widget.setTextCursor(cursor)
    _keys(widget, text)


def _wait_until(predicate, timeout: float) -> bool:
    from PySide6.QtWidgets import QApplication

    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        QApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    QApplication.processEvents()
    return bool(predicate())


def _pump(seconds: float) -> None:
    _wait_until(lambda: False, seconds)


_CMAP_CACHE: dict[str, frozenset[int]] = {}


def _cmap(path: str) -> frozenset[int]:
    """Code points with a glyph in a TrueType/OpenType font: cmap formats 4 and 12 (independent of the overlay)."""
    cached = _CMAP_CACHE.get(path)
    if cached is not None:
        return cached
    data = Path(path).read_bytes()
    if data[:4] == b"ttcf":
        data_offset = struct.unpack_from(">I", data, 12)[0]
    else:
        data_offset = 0
    (tables,) = struct.unpack_from(">H", data, data_offset + 4)
    cmap = None
    for index in range(tables):
        tag, _checksum, offset, _length = struct.unpack_from(">4sIII", data, data_offset + 12 + 16 * index)
        if tag == b"cmap":
            cmap = offset
    points: set[int] = set()
    if cmap is not None:
        (count,) = struct.unpack_from(">H", data, cmap + 2)
        for index in range(count):
            platform, encoding, offset = struct.unpack_from(">HHI", data, cmap + 4 + 8 * index)
            if (platform, encoding) not in ((3, 1), (3, 10), (0, 3), (0, 4)):
                continue
            start = cmap + offset
            (fmt,) = struct.unpack_from(">H", data, start)
            if fmt == 4:
                segments = struct.unpack_from(">H", data, start + 6)[0] // 2
                ends = struct.unpack_from(f">{segments}H", data, start + 14)
                starts = struct.unpack_from(f">{segments}H", data, start + 16 + 2 * segments)
                deltas = struct.unpack_from(f">{segments}h", data, start + 16 + 4 * segments)
                range_base = start + 16 + 6 * segments
                ranges = struct.unpack_from(f">{segments}H", data, range_base)
                for seg in range(segments):
                    for code in range(starts[seg], ends[seg] + 1):
                        if code == 0xFFFF:
                            continue
                        if ranges[seg] == 0:
                            glyph = (code + deltas[seg]) & 0xFFFF
                        else:  # the 16-bit subtable length is unreliable for big tables: no bound from it
                            where = range_base + 2 * seg + ranges[seg] + 2 * (code - starts[seg])
                            glyph = struct.unpack_from(">H", data, where)[0] if where + 2 <= len(data) else 0
                            if glyph:
                                glyph = (glyph + deltas[seg]) & 0xFFFF
                        if glyph:
                            points.add(code)
            elif fmt == 12:
                (groups,) = struct.unpack_from(">I", data, start + 12)
                for group in range(groups):
                    first, last, glyph = struct.unpack_from(">III", data, start + 16 + 12 * group)
                    for code in range(first, last + 1):
                        if glyph + (code - first):
                            points.add(code)
    result = frozenset(points)
    _CMAP_CACHE[path] = result
    return result


def _pick_inputs(paths, display, projection) -> dict:
    """Samples for every scenario, picked at runtime from the overlay data (ko-KR run only)."""
    from pypinyin import lazy_pinyin

    from src import i18n_data_ko as data, i18n_desc
    from src.domain.names.name_search import match_pinyin
    from src.integrations.preferences.locale_files import bundled_text_catalog, literal_keys
    from src.integrations.static_catalog.game_names import official_game_names

    excluded = official_game_names(paths.static_database_path)
    terms, categories = data.TERMS, data.CATEGORIES

    def names(category: str, count: int, *, official: bool, plain: bool = False) -> list[str]:
        out = [key for key in sorted(terms) if categories.get(key) == category and 2 <= len(key) <= 8
               and HANGUL.search(terms[key]) and not CJK.search(terms[key])
               and not re.search(r"[A-Za-z0-9\s]", key) and (key in excluded or not official)
               and (not plain or CJK_RUN.fullmatch(key))]
        return out[:count]

    # Three official character names whose queries (Korean, choseong, Chinese, pinyin) each find only their own
    # name, so every "typed query selects item N" check is unambiguous.
    characters: list[dict] = []
    for name in names("character", 200, official=True, plain=True):
        korean = terms[name]
        squashed = "".join(korean.split())
        entry = {"zh": name, "queries": {
            "ko_full": korean, "ko_part": squashed[:2], "ko_initials": choseong(korean), "zh_part": name[:2],
            "pinyin": "".join(part[0] for part in lazy_pinyin(name) if part).lower()[:3]}}
        if len(entry["queries"]["ko_initials"]) < 2 or not all(match_pinyin(name, q) for q in entry["queries"].values()):
            continue
        if any(match_pinyin(other["zh"], q) for other in characters for q in entry["queries"].values()) or any(
                match_pinyin(name, q) for other in characters for q in other["queries"].values()):
            continue
        characters.append(entry)
        if len(characters) == 3:
            break
    keys = literal_keys()
    cancel = next(text for text, key in keys.items() if key == "common.cancel")
    with_term = next((text for text in sorted(keys) if 4 <= len(text) <= 40 and "\n" not in text
                      and display.tr(text) != text and projection.project(text) != text), None)
    original = display._originals.get((projection, "_project_cached"))
    # TERMS keys upstream's projection alone would cut with a catalog template (the projection guard's cases).
    template_cut = [key for key in sorted(terms) if "\n" not in key and HANGUL.search(terms[key])
                    and key not in projection._keys and original is not None and original(key) != key]
    # Game-folder protection messages exactly as the guard builds them (Chinese, service layer).
    from src.integrations.components import game_folder_guard as folder_guard

    by_key = {key: text for text, key in keys.items()}
    files = ["d3d12.dll", "plugins/NTE_PluginTraining.dll"]
    protection = [
        folder_guard.deploy_refusal(files),
        folder_guard.with_kept(
            by_key["auto.integrations.components.native_files.cleanup_native_component_files.tc48175da"], files),
        folder_guard.upgrade_reason(files[:1]) + "\n" + folder_guard.loader_hint(),
        by_key["ui.controllers.deploy_native_plugin_from_settings.qmessagebox_3"] + "\n\n"
        + folder_guard.kept_line(["dwmapi.dll"]),
    ]
    connection = sqlite3.connect(f"{Path(paths.static_database_path).as_uri()}?mode=ro", uri=True)
    try:
        desc_character, desc_text = next(
            (int(cid), text) for cid, text in connection.execute(
                "SELECT character_id, description_zh FROM character_awaken_effect ORDER BY character_id, effect_id")
            if isinstance(text, str) and _norm(text) in i18n_desc.DESC and CJK.search(text))
    finally:
        connection.close()
    # R01: every TERMS name ending in 提升 that has a Korean form, after each of the review's prefixes; fix round 5
    # (J01): the review's names that keep the Chinese as a whole (identity TERMS keys), after the same prefixes.
    cut_names = [key for key in sorted(terms) if key.endswith("提升") and len(key) >= 4
                 and HANGUL.search(terms[key]) and not CJK.search(terms[key])]
    kept_cut_names = [name for name in R01_NAMES if terms.get(name) == name]
    # 'A通': every feast candidate line of the game-DB sweep (the template's literal start).
    feast_prefix = bundled_text_catalog().messages[FEAST_TEMPLATE].split("{", 1)[0]
    sweep = json.loads((OVERLAY / "data" / "game_ko" / "sweep_240.json").read_text(encoding="utf-8"))
    feast_lines = sorted({row["text"].strip() for row in sweep["strings"] if row["text"].startswith(feast_prefix)})
    # Fix round 2.  V2-N06: an Exe (1074) text (identity TERMS key the term scan finds) with Chinese punctuation.
    tables = display._load_tables()
    exe_text = next(key for key in sorted(terms) if terms[key] == key and categories.get(key) == "exe-todo"
                    and key in tables.scan and "\n" not in key and not key.startswith("<")
                    and display._PUNCT_RE.search(key))
    # V2-N02/N06: a kept-Chinese text (identity TERMS key) the battle report lists like a buff name: one ending in 提升
    # when the data has one, else the first holding 提升 (round 3 gave the 17 kept skill labels ending in 提升 their
    # Global 2.3.7 wording, D-src as amended on 2026-12-01), else any.
    kept_texts = [key for key in sorted(terms) if terms[key] == key and "\n" not in key and not key.startswith("<")]
    kept_buff = next((key for key in kept_texts if key.endswith("提升")),
                     next((key for key in kept_texts if "提升" in key), kept_texts[0]))
    # Fix round 3, V3-M02: registered battle-report rule lines '<name>：<effect>' (no parameters, not a TERMS key) that
    # the term pass alone leaves half Chinese while the catalog shows them in Korean, and the review's names.
    base = bundled_text_catalog()
    registered = projection._keys
    half_rules = [text for text in sorted(registered) if registered[text].startswith("auto.services.battle_report.")
                  and "：" in text and NAME_SEPARATOR not in text and "\n" not in text
                  and not base.parameters.get(registered[text]) and text not in terms
                  and CJK.search(display.tr(text)) and not CJK.search(display.tr(projection.project(text)))]
    feast, demon = base.messages[FEAST_RULE], base.messages[DEMON_RULE]
    rishi = base.messages[RISHI_RULE].format(**RISHI_VALUES)
    rule_groups = [[feast], [rishi], [half_rules[0]], [feast, demon], [rishi, half_rules[1], "伤害提升"],
                   [half_rules[2], half_rules[3], kept_buff]]
    # V2-N04 (R05 kept): a game text joining two stat names, and a query bridging their Korean names that no TERMS
    # name contains, so no name can legitimately match it.
    squashed = {key: "".join(value.split()).casefold() for key, value in terms.items()}
    stats = [key for key in sorted(terms) if categories.get(key) == "stat" and CJK_RUN.fullmatch(key)
             and 2 <= len(key) <= 6 and re.fullmatch(f"[{chr(0xAC00)}-{chr(0xD7A3)} ]+", terms[key])]
    game_fields = next(
        {"text": f"{a} {b}", "bridge": squashed[a][-1] + squashed[b][0],
         "spaced": f"{squashed[a][-1]} {squashed[b][0]}"}
        for a in stats for b in stats
        if a != b and a not in b and b not in a
        and not any(squashed[a][-1] + squashed[b][0] in value for value in squashed.values()))
    return {
        "characters": characters,
        "fork": names("fork", 1, official=True)[0],
        "suits": names("suit", 2, official=False),
        "stats": names("stat", 4, official=False),
        "catalog_lines": [line for line in (cancel, with_term) if line],
        "guard_samples": template_cut[:8],
        "guard_total": len(template_cut),
        "desc_character_id": desc_character,
        "desc_text": desc_text,
        "protection_messages": protection,
        "protection_files": files + ["dwmapi.dll"],
        "cut_names": cut_names,
        "kept_cut_names": kept_cut_names,
        "cut_lines": [prefix + name for name in cut_names + kept_cut_names for prefix in R01_PREFIXES],
        "edit_name": names("monster", 1, official=True)[0],
        "feast_lines": feast_lines,
        "buff_groups": [list(group) for group in BUFF_GROUPS] + [[kept_buff, "伤害提升"]],
        "exe_text": exe_text,
        "game_fields": game_fields,
        "rule_groups": rule_groups,
        "skill_page": _pick_skill_page(paths),
        "awakening_lines": _awakening_lines(base, terms),
        "k03_abilities": _k03_abilities(paths),
        **_j02b_inputs(paths),
        **_label_word_inputs(paths),
    }


def _awakening_lines(base, terms) -> list[str]:
    """D-rules (amended 2026-12-01): the awakening and breakthrough lines the check shows: every catalog line that is
    exactly one of the decided terms, the catalog templates of AWAKENING_TEMPLATES filled in, and the decided terms
    the game data has as TERMS keys."""
    literal = sorted({text for text in base.messages.values() if text in AWAKENING_DECIDED})
    filled = [base.messages[key].format(**values) for key, values in AWAKENING_TEMPLATES.items()]
    names = sorted(key for key in AWAKENING_DECIDED if key in terms and key not in literal)
    return literal + filled + names


def _pick_skill_page(paths) -> dict:
    """D-src as amended on 2026-12-01: the skill level-hint labels and value templates nanoka lacks take the Global
    2.3.7 wording (data/game_ko/provenance.json: rule global-desc(-renamed) with 'skill_label').  The playable skill
    whose level hints carry the most of them (its static-catalog record shows every hint), and the first character
    whose skill tab (the multiplier rows) shows one, with that hint."""
    from src.features.static_catalog.domain_pages.characters import skills as skill_page
    from src.services.static_catalog.characters.service import StaticCatalogCharacterService
    from src.storage.sqlite.catalog.static_catalog_character_queries import StaticCatalogCharacterQueries

    provenance = json.loads(PROVENANCE.read_text(encoding="utf-8"))["desc"]
    global_texts = {key for key, row in provenance.items()
                    if "skill_label" in row and str(row.get("rule", "")).startswith("global")}

    def is_global(text) -> bool:
        return isinstance(text, str) and _norm(text) in global_texts

    connection = sqlite3.connect(f"{Path(paths.static_database_path).as_uri()}?mode=ro", uri=True)
    try:
        hints = {(ability, int(ordinal)): (label, value) for ability, ordinal, label, value in connection.execute(
            "SELECT DISTINCT h.ability_id, h.ordinal, h.description_zh, h.value_description_zh "
            "FROM gameplay_ability_level_hint AS h JOIN character_skill AS s ON s.skill_id = h.ability_id")}
        owners = collections.defaultdict(set)
        for character_id, skill_id in connection.execute("SELECT character_id, skill_id FROM character_skill"):
            owners[skill_id].add(int(character_id))
    finally:
        connection.close()
    per_ability = collections.Counter()
    for (ability, _ordinal), texts in hints.items():
        per_ability[ability] += sum(map(is_global, texts))
    ability = min(per_ability, key=lambda name: (-per_ability[name], name))
    tab = None
    queries = StaticCatalogCharacterQueries(paths.static_database_path)
    try:
        service = StaticCatalogCharacterService(queries)
        for character_id in sorted({owner for name, count in per_ability.items() if count for owner in owners[name]}):
            detail = service.get_character_detail(character_id)
            for skill in detail.skills if detail is not None else ():
                level = skill_page._skill_max_level(skill)
                items = {item.damage_id: item for item in skill.damage_items}
                for hint in skill.level_hints:
                    label, value = hints.get((skill.skill_id, hint.ordinal), (None, None))
                    effect_ids = (*hint.damage_effect_ids, *hint.defense_effect_ids, *hint.health_effect_ids)
                    shown = any((item := items.get(effect_id)) is not None
                                and skill_page._rate_at(item, level) is not None for effect_id in effect_ids)
                    if shown and (is_global(label) or is_global(value)):  # a multiplier row of the drawer
                        tab = {"character_id": character_id, "ability": skill.skill_id, "ordinal": hint.ordinal}
                        break
                if tab:
                    break
            if tab:
                break
    finally:
        queries.close()
    return {"ability": ability, "global_texts": per_ability[ability], "tab": tab}


def _k03_abilities(paths) -> list[str]:
    """K03: every gameplay ability whose level hints carry a label of data/game_ko/decisions.json desc_composed or
    desc_withdrawn (the compositions, the Global wording that won over one, the labels kept Chinese)."""
    decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
    texts = sorted(set(decisions["desc_composed"]["texts"]) | set(decisions["desc_withdrawn"]["texts"]))
    connection = sqlite3.connect(f"{Path(paths.static_database_path).as_uri()}?mode=ro", uri=True)
    try:
        marks = ", ".join("?" * len(texts))
        return sorted({row[0] for row in connection.execute(
            f"SELECT ability_id FROM gameplay_ability_level_hint WHERE description_zh IN ({marks}) "
            f"OR value_description_zh IN ({marks})", (*texts, *texts))})
    finally:
        connection.close()


def _j02b_inputs(paths) -> dict:
    """J02b (fix round 5): the level-hint labels whose DESC keeps the Global/KO wording apart from their TERMS name
    (data/game_ko/provenance.json desc entries with 'terms_name_apart'), and the gameplay abilities whose level hints
    carry one, with J02B_RECORD's ability always among them."""
    provenance = json.loads(PROVENANCE.read_text(encoding="utf-8"))["desc"]
    labels = sorted(key for key, row in provenance.items() if "terms_name_apart" in row)
    abilities = {J02B_RECORD[0]}
    if labels:
        connection = sqlite3.connect(f"{Path(paths.static_database_path).as_uri()}?mode=ro", uri=True)
        try:
            marks = ", ".join("?" * len(labels))
            abilities |= {row[0] for row in connection.execute(
                f"SELECT ability_id FROM gameplay_ability_level_hint WHERE description_zh IN ({marks})", labels)}
        finally:
            connection.close()
    return {"j02b_labels": labels, "j02b_abilities": sorted(abilities)}


def _label_word_inputs(paths) -> dict:
    """K06 (fix round 6): the level-hint labels whose Global/KO wording refresh() changed by a recorded nanoka label
    word (data/game_ko/provenance.json desc entries with 'label_words'), and the gameplay abilities whose level hints
    carry one, with K06_RECORD's ability always among them."""
    provenance = json.loads(PROVENANCE.read_text(encoding="utf-8"))["desc"]
    labels = sorted(key for key, row in provenance.items() if "label_words" in row)
    abilities = {K06_RECORD[0]}
    if labels:
        connection = sqlite3.connect(f"{Path(paths.static_database_path).as_uri()}?mode=ro", uri=True)
        try:
            marks = ", ".join("?" * len(labels))
            abilities |= {row[0] for row in connection.execute(
                f"SELECT ability_id FROM gameplay_ability_level_hint WHERE description_zh IN ({marks}) "
                f"OR value_description_zh IN ({marks})", (*labels, *labels))}
        finally:
            connection.close()
    return {"label_word_labels": labels, "label_word_abilities": sorted(abilities)}


def _zankou_buff_names() -> list[str]:
    """K02: the buff names the real BattleZankouFormBuffService.infer builds for Zankou (1036): with awakening Effect1
    on (awakening level 1: '狩（觉醒一）', '惑（觉醒一）') and off (level 0, a fantasy-form action: '狩（零觉）',
    '惑（零觉）')."""
    from src.domain.battle_report.timeline.events import BattleInferredAction
    from src.services.battle_report.characters.zankou import BattleZankouFormBuffService, BattleZankouFormConfig

    config = BattleZankouFormConfig(shou_damage_up=0.2, huo_dot_crit_damage_up=0.3, fantasy_duration_seconds=10.0,
                                    reality_to_fantasy_retention_seconds=1.0, fantasy_to_reality_retention_seconds=1.0)
    fantasy = BattleInferredAction(
        action_id="a1", character_id=ZANKOU_ID, character_name="残虹", action_name="A", input_kind="A",
        input_sequence="A", start_us=2_000_000, end_us=2_500_000, hits=1, damage=1.0, identity_confidence="高",
        timing_confidence="高", inference_basis="", evidence_event_ids=(),
        gameplay_effect_ids=("GE_Player_Zankou_MagicMelee_01",))
    names: list[str] = []
    for level, actions in ((1, ()), (0, (fantasy,))):
        rows = BattleZankouFormBuffService.infer(
            build={"characters": [{"character_id": ZANKOU_ID, "awakening_level": level}]}, actions=actions,
            battle_end_us=20_000_000, config=config)
        names += [row.buff_name for row in rows]
    return list(dict.fromkeys(names))


def _observe_change_summary(catalog) -> list[dict]:
    """K02, battle editor: the change summary the real BattleMarginalPage._refresh_change_summary builds (its
    character_level_summary 'Lv.80（突破前/后）' and fork_level_summary '弧盘 Lv.60（突破未知/前/后）/精1' joined with
    the other parts by ' · ') and sets on a real QLabel with its tooltip, for each profile of CHANGE_SUMMARY_PROFILES
    (fix round 6, K01: arcs at level 1 and 9, which have no breakthrough suffix, and a profile without an arc level);
    the page's editor and details are stand-ins holding a profile."""
    from PySide6.QtWidgets import QLabel

    from src.features.battle_report.marginal.page import BattleMarginalPage

    detail = {"growth_rows": [{"level": 80, "breakthrough_stage": 5, "state": "breakthrough_before"},
                              {"level": 80, "breakthrough_stage": 6, "state": "breakthrough_after"}],
              "forks": [{"fork_id": "fork_k02", "breakthroughs": [{"stage": 3, "max_fork_level": 60},
                                                                  {"stage": 4, "max_fork_level": 70}]}]}
    observed = []
    for stage, fork_stage, liked, _character_suffix, _fork_suffix, fork_level in CHANGE_SUMMARY_PROFILES:
        profile = {"character_level": 80, "breakthrough_stage": stage, "awakening_level": 3,
                   "likeability_level_10_enabled": liked, "skill_levels": {"a": 10, "e": 10, "q": 10},
                   "fork_id": "fork_k02", "fork_refinement_level": 1, "fork_breakthrough_stage": fork_stage}
        if fork_level is not None:
            profile["fork_level"] = fork_level
        editor = types.SimpleNamespace(profile=lambda profile=profile: profile, selected_equipment_context=lambda: (
            "", {"items": [{"kind": "core"}, {"kind": "drive"}, {"kind": "drive"}]}))
        label = QLabel()
        page = types.SimpleNamespace(character_combo=types.SimpleNamespace(currentIndex=lambda: 0), _editors=[editor],
                                     _ensure_editor=lambda _index, editor=editor: editor, _details=[detail],
                                     _draft_dirty=False, text_catalog=catalog, change_summary=label)
        BattleMarginalPage._refresh_change_summary(page)
        observed.append({"text": label.text(), "shown": _shown(label, "text"), "tooltip": label.toolTip(),
                         "tooltip_shown": _shown(label, "toolTip")})
        label.deleteLater()
    return observed


def _share_panel(inputs: dict, slot_name: str = "备用槽位"):
    from src.domain.sharing.loadout_share import LoadoutSharePanel, ShareEquipment, ShareStat

    characters = [entry["zh"] for entry in inputs["characters"]]
    stats, suits = inputs["stats"], inputs["suits"]

    def stat(index: int) -> str:
        return stats[index % len(stats)]

    return LoadoutSharePanel(
        role_name=characters[0], slot_name=slot_name, score=246.8, grade="SS", score_source="方案冻结评分",
        cultivation=(ShareStat("角色等级", "80 · 配置"), ShareStat("觉醒", AWAKENING_VALUE)),
        attributes=tuple(ShareStat(stat(i), value, i == 1) for i, value in enumerate(("2,160", "68.2%", "150.4%", "1,024"))),
        skills=(ShareStat("普攻", "Lv.10"), ShareStat("技能", "Lv.9")), fork_name=inputs["fork"],
        fork_description="Lv.80 · 精炼 1", fork_icon=None, portrait=None, avatar=None,
        equipment=tuple(ShareEquipment(
            name=suits[i % len(suits)], kind="空幕" if i == 0 else "驱动", score=30.5, grade="S", icon=None,
            main_stats=(ShareStat(stat(i), "10%"),),
            sub_stats=(ShareStat(stat(i + 1), "3.2%", True), ShareStat(stat(i + 2), "6.4%")),
        ) for i in range(3)),
        notes=("布局验证用示例数据",), fork_stats=(ShareStat(stat(0), "570"), ShareStat(stat(1), "24%")),
        fork_level=80, fork_refinement=3, likeability_level=10, loadout_kind="游戏配装",
    )


def _render_share(inputs: dict, png_out: Path | None, *, slot_name: str = "备用槽位", panel=None,
                  lines: bool = False) -> dict:
    from PIL import Image, ImageDraw

    from src.integrations.sharing import loadout_share_image as share_module
    from src.integrations.sharing.loadout_share_image import render_loadout_share_png, share_text_translation
    from src.ui.common.display_projection import project

    calls: list[tuple[str, str, tuple]] = []
    runs: list[tuple] = []  # with ``lines``: text, anchor, x, end x and y of each call
    original = ImageDraw.ImageDraw.text
    badge_xy = (620 + 405, share_module.BODY_TOP + 75 + 41)  # upstream's _hero: the centre of the 'jue' badge

    def recording(self, xy, text, *args, **kwargs):
        font = kwargs.get("font", args[1] if len(args) > 1 else None)
        calls.append((text, str(getattr(font, "path", "") or ""), tuple(xy)))
        if lines:
            runs.append((text, kwargs.get("anchor"), xy[0], xy[0] + self.textlength(text, font=font), xy[1]))
        return original(self, xy, text, *args, **kwargs)

    ImageDraw.ImageDraw.text = recording
    try:
        with share_text_translation(project):  # what the share dialog's worker thread does
            png = render_loadout_share_png(panel if panel is not None else _share_panel(inputs, slot_name))
    finally:
        ImageDraw.ImageDraw.text = original
    if png_out is not None:
        png_out.parent.mkdir(parents=True, exist_ok=True)
        png_out.write_bytes(png)
    with Image.open(io.BytesIO(png)) as image:
        size = list(image.size)
    missing, hangul_fonts, cjk_texts = [], collections.Counter(), []
    for text, font_path, _xy in calls:
        cmap = _cmap(font_path) if font_path and Path(font_path).is_file() else frozenset()
        for ch in text:
            if ch.isspace():
                continue
            if ord(ch) not in cmap:
                missing.append([ch, Path(font_path).name if font_path else "?", text])
            if HANGUL.match(ch):
                hangul_fonts[Path(font_path).name] += 1
        if CJK.search(text):
            cjk_texts.append([text, Path(font_path).name])
    result = {"png_sha256": hashlib.sha256(png).hexdigest(), "size": size, "draw_calls": len(calls),
              "texts": [text for text, _font, _xy in calls], "missing_glyphs": missing[:40],
              "missing_count": len(missing), "hangul_by_font": dict(hangul_fonts), "cjk_texts": cjk_texts[:40],
              "credit_drawn": any(CREDIT in text for text, _font, _xy in calls),
              "badge": [[text, Path(font_path).name] for text, font_path, xy in calls if xy == badge_xy]}
    if lines:
        result["lines"] = _drawn_lines(runs)
    return result


def _drawn_lines(runs) -> list[str]:
    """K04 (fix round 6): the texts a render drew, line by line.  Upstream draws a line in one call; the KO overlay
    draws a line holding glyphs MiSans lacks as runs, one call per font, all on the line's baseline with anchor 'ls',
    each run exactly where the previous one ended (loadout_share_image._draw_text), so such calls join into the line
    they draw."""
    drawn: list[list] = []
    for text, anchor, x, end, y in runs:
        if drawn and anchor == "ls" == drawn[-1][1] and y == drawn[-1][3] and x == drawn[-1][2]:
            drawn[-1][0] += text
            drawn[-1][2] = end
        else:
            drawn.append([text, anchor, end, y])
    return [text for text, _anchor, _end, _y in drawn]


def _event_type_combinations() -> list[tuple[str, str, str]]:
    """K02 (fix round 6): one (classification, attack type, attribute) for each distinct line render_battle_event_type
    writes over the classifications, attack types and attributes of its tables (the attributes in lower case too) and
    the empty, unknown and custom values of EVENT_TYPE_EXTRAS, in the order of the lines."""
    from src.services.official_role import skill_names as names

    classes = sorted(names._BATTLE_CLASSIFICATION_NAMES) + list(EVENT_TYPE_EXTRAS["classification"])
    attacks = sorted(names._ATTACK_TYPE_NAMES) + list(EVENT_TYPE_EXTRAS["attack"])
    attributes = sorted(names._DAMAGE_TYPE_NAMES)
    attributes += [name.lower() for name in attributes] + list(EVENT_TYPE_EXTRAS["attribute"])
    first: dict[str, tuple[str, str, str]] = {}
    for combination in itertools.product(classes, attacks, attributes):
        first.setdefault(names.render_battle_event_type(*combination), combination)
    return [first[line] for line in sorted(first)]


def _observe_event_types(catalog) -> dict:
    """K02 (fix round 6): each render_battle_event_type line (``_event_type_combinations``) on a QLabel, a
    QTableWidgetItem and upstream's ElidedTextLabel and TextActionButton, which project the caption again, and on each
    of them again from its own text() [read back x4, shown x8, project, project of the projection]; and the hit log's
    type column as the real BattleAnalysisLogMixin._render_log fills it, one hit per line, page by page [read back,
    shown, shown after setting the cell again from its own text()]."""
    from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem

    from src.domain.battle_report.timeline.events import BattleAnalysisHit
    from src.features.battle_report.hits.log import BattleAnalysisLogMixin
    from src.services.official_role.skill_names import render_battle_event_type
    from src.ui.common.display_projection import project
    from src.ui.common.text_catalog import ElidedTextLabel, TextActionButton

    combinations = _event_type_combinations()
    lines = [render_battle_event_type(*combination) for combination in combinations]
    label, again, elided, button, item = QLabel(), QLabel(), ElidedTextLabel(), TextActionButton(""), QTableWidgetItem()
    button.resize(100000, 30)  # wide enough: elidedText hands the whole caption back
    widgets = {}
    for line in lines:
        label.setText(line)
        item.setText(line)
        elided.setText(line)
        button.setText(line)
        read_back = [label.text(), item.text(), elided.text(), button.text()]
        shown = [_shown(label, "text"), _shown(item, "text"), _shown(elided, "text"), _shown(button, "text")]
        again.setText(label.text())
        item.setText(item.text())
        elided.setText(elided.text())
        button.setText(button.text())
        shown += [_shown(again, "text"), _shown(item, "text"), _shown(elided, "text"), _shown(button, "text")]
        once = project(line)
        widgets[line] = {"read_back": read_back, "shown": shown, "project": [once, project(once)]}

    class LogView(BattleAnalysisLogMixin):  # the controls BattleLongAnalysisView (analysis/view.py) gives the mixin
        def _display_time_us(self, value: int) -> int:
            return value

    view = LogView()
    view._analysis = types.SimpleNamespace(hit_replays=(), hits=tuple(BattleAnalysisHit(
        event_id=f"k02-{index}", sequence=index, relative_time_us=1000 * index, character_id=1, character_name="",
        skill_name="", damage_name="", damage_component="", attack_type=attack, damage_attribute=attribute,
        target_id="", target_name="", damage=1.0, direction="outgoing", is_follow_up=False,
        classification=classification) for index, (classification, attack, attribute) in enumerate(combinations)))
    view._log_page, view._log_page_size, view.text_catalog = 0, HIT_LOG_PAGE_SIZE, catalog
    view.log_filter, view.log_table, view.log_page_label = QLineEdit(), QTableWidget(0, 10), QLabel()
    view.prev_button, view.next_button = QPushButton(), QPushButton()
    pages, log = math.ceil(len(lines) / HIT_LOG_PAGE_SIZE), {}
    for number in range(pages):
        view._log_page = number
        view._render_log()
        for row in range(view.log_table.rowCount()):
            cell = view.log_table.item(row, HIT_LOG_TYPE_COLUMN)
            seen = [cell.text(), _shown(cell, "text")]
            cell.setText(cell.text())
            log[lines[number * HIT_LOG_PAGE_SIZE + row]] = seen + [_shown(cell, "text")]
    for widget in (label, again, elided, button, view.log_filter, view.log_table, view.log_page_label,
                   view.prev_button, view.next_button):
        widget.deleteLater()
    return {"lines": widgets, "hit_log": log, "pages": pages}


def _observe_marks(catalog, dao) -> dict:
    """K03 (fix round 6): the lines the runtime code builds with full-width parentheses, through their real code, on a
    real label or table item [read back, shown]: the analysis progress bar's message (BattleAnalysisProgressBar.
    update_progress, the service's messages of PROGRESS_MESSAGES, 3 of 10, with and without an overall percent), the
    marginal results' gain text (_team_gain_text), the duration metric (DURATION_FORMAT), the battle-analysis
    environment names of the encounter catalog's outer-realm candidates (BattleEncounterCatalogService.load on the temp
    DB copy) and the identification result page's counter (render_identify_result_page, page 1 of 3; its window is a
    stand-in that stops it after the summary line); a path inside a catalog line and after a Korean label; text in
    editable fields, set and typed key by key [text(), shown]."""
    from PySide6.QtWidgets import QLabel, QLineEdit, QPlainTextEdit, QTableWidgetItem

    from src.features.battle_report.analysis.progress import BattleAnalysisProgressBar
    from src.features.battle_report.marginal.results import _team_gain_text
    from src.features.identification.page import render_identify_result_page
    from src.services.battle_report.analysis.progress import BattleAnalysisProgress
    from src.services.battle_report.environment.outer_realm_period import period_label_for_config
    from src.services.battle_report.targets.encounter.catalog import BattleEncounterCatalogService

    observed: dict = {}
    bar = BattleAnalysisProgressBar(text_catalog=catalog)
    observed["progress"] = []
    for message in PROGRESS_MESSAGES:
        for percent in (None, 40):
            bar.update_progress(BattleAnalysisProgress(phase="k03", message=message, completed=3, total=10,
                                                       overall_percent=percent))
            observed["progress"].append([message, percent, bar.message_label.text(),
                                         _shown(bar.message_label, "text")])
    bar.deleteLater()
    observed["gains"] = []
    for status, gain, percent in (("complete", 12345.0, 5.0), ("complete", -321.0, -0.5), ("partial", 4321.0, 12.34)):
        result = types.SimpleNamespace(quantification=types.SimpleNamespace(status=status), damage_gain=gain,
                                       gain_percent=percent, quantified_damage_gain=gain,
                                       quantified_gain_percent=percent)
        cell = QTableWidgetItem(_team_gain_text(result))  # marginal/results.py: the results table's gain column
        observed["gains"].append([gain, percent, cell.text(), _shown(cell, "text")])
    label = QLabel()
    label.setText(DURATION_FORMAT.format(12.3, 15.0))
    observed["duration"] = [label.text(), _shown(label, "text")]
    observed["environment"] = {}
    for candidate in BattleEncounterCatalogService.load(dao):
        if candidate.environment_kind == "outer_realm":
            label.setText(candidate.environment_name)
            observed["environment"][candidate.environment_name] = [label.text(), _shown(label, "text")]
    observed["periods"] = [[str(config.get("level_config_id") or ""), period_label_for_config(config)]
                           for config in dao.list_outer_realm_configs()[:2]]

    class Stop(Exception):
        pass

    def stop(*_args, **_kwargs):
        raise Stop

    window = types.SimpleNamespace(text_catalog=catalog, _identify_result_page_index=0, ident_summary=QLabel(),
                                   _set_identify_busy=lambda _busy: None, _clear_identify_results=lambda: None,
                                   role_suit_matching=None, _equip_card=stop)
    item = types.SimpleNamespace(shape_id="", sub_stats=(), uid="", quality="")
    try:
        render_identify_result_page(window, [{"item": item, "rows": [{"weights": {}}] * 3}] * 3)
    except Stop:
        pass
    observed["ident_counter"] = [window.ident_summary.text(), _shown(window.ident_summary, "text")]
    window.ident_summary.deleteLater()
    observed["paths"] = []
    for line in (catalog.render(CODE_LOCATION, location=MARKED_PATH), f"저장 위치：{MARKED_PATH}"):
        label.setText(line)
        observed["paths"].append([line, label.text(), _shown(label, "text")])
    label.deleteLater()
    set_edit, typed_edit, set_plain, typed_plain = QLineEdit(), QLineEdit(), QPlainTextEdit(), QPlainTextEdit()
    set_edit.setText(TYPED_TEXT)
    set_plain.setPlainText(TYPED_TEXT)
    for editor in (set_edit, set_plain):
        _type_at_end(editor, " 2")
    for editor in (typed_edit, typed_plain):
        _type_at_end(editor, TYPED_TEXT)
    observed["typed"] = {"QLineEdit.setText": [set_edit.text(), _shown(set_edit, "displayText")],
                         "QLineEdit typed": [typed_edit.text(), _shown(typed_edit, "displayText")],
                         "QPlainTextEdit.setPlainText": [set_plain.toPlainText(), _shown(set_plain, "toPlainText")],
                         "QPlainTextEdit typed": [typed_plain.toPlainText(), _shown(typed_plain, "toPlainText")]}
    for editor in (set_edit, typed_edit, set_plain, typed_plain):
        editor.deleteLater()
    return observed


def _share_fork_line(sources) -> str:
    """K04 (fix round 6): the fork line the real loadout share service builds without a catalog (as the share dialog's
    worker calls it) for an arc at Lv.80 with refinement 1 whose level and refinement come from ``sources``; the game
    DB, the account record and the image assets are stand-ins."""
    from unittest import mock

    from src.optimizer.contracts import EQUIP_GRADE, EQUIP_SCORE, EQUIP_SET_NAME, ROLE_EQUIPPED_TAPE
    from src.services.equipment.sharing import loadout_share_service as service

    detail = {"profile": {"fork_id": "fork_k04", "fork_level": 80, "fork_refinement_level": 1,
                          "field_sources": dict(zip(("fork_level", "fork_refinement_level"), sources))},
              "forks": [{"fork_id": "fork_k04"}]}
    dao = mock.MagicMock()
    dao.__enter__.return_value = dao
    dao.get_character.return_value = {"character_id": 1}
    unused = Path("unused")
    request = service.LoadoutShareRequest(
        user_database_path=unused, static_database_path=unused, asset_root=unused, config_dir=unused, character_id=1,
        role_name="", slot_name="", score=100.0, weights={}, main_weights=None, shape_areas={},
        state={ROLE_EQUIPPED_TAPE: {EQUIP_SCORE: 10.0, EQUIP_SET_NAME: "", EQUIP_GRADE: "S"}})
    with mock.patch.object(service, "StaticGameDataDao", return_value=dao), \
            mock.patch.object(service, "load_official_role_detail", return_value=detail), \
            mock.patch.object(service, "project_equipment_items_to_max_level", return_value=[]), \
            mock.patch.object(service, "GameUiAssetCatalog") as assets:
        assets.return_value.character_image_note.return_value = None
        return service.build_loadout_share_panel(request).fork_description


def _observe_share_fork(inputs: dict) -> dict:
    """K04 (fix round 6): the share image with the fork line of ``_share_fork_line`` (SHARE_FORK_SOURCES), drawn as the
    share dialog draws it (upstream draws the line when the arc has no stat rows): the line, the line drawn for it
    (its runs joined, ``_drawn_lines``), the PNG's SHA-256 and the glyph check."""
    line = _share_fork_line(SHARE_FORK_SOURCES)
    panel = dataclasses.replace(_share_panel(inputs), fork_description=line, fork_stats=())
    rendered = _render_share(inputs, None, panel=panel, lines=True)
    return {"line": line, "drawn": [text for text in rendered["lines"] if text.startswith("Lv.80 · ")],
            "png_sha256": rendered["png_sha256"], "missing_count": rendered["missing_count"],
            "missing_glyphs": rendered["missing_glyphs"]}


def _observe_cut_lines(lines: list[str]) -> dict:
    """R01: each line on six real surfaces (five upstream wraps, QListWidget.addItem only KO hooks)."""
    from PySide6.QtWidgets import QComboBox, QLabel, QListWidget, QPushButton, QTableWidgetItem, QWidget

    observed = {}
    for line in lines:
        label = QLabel()
        label.setText(line)
        button = QPushButton(line)
        combo = QComboBox()
        combo.addItem(line)
        item = QTableWidgetItem(line)
        tip = QWidget()
        tip.setToolTip(line)
        listing = QListWidget()
        listing.addItem(line)
        observed[line] = {
            "shown": {"QLabel.setText": _shown(label, "text"), "QPushButton()": _shown(button, "text"),
                      "QComboBox.addItem": _shown(combo, "itemText", 0), "QTableWidgetItem()": _shown(item, "text"),
                      "QWidget.setToolTip": _shown(tip, "toolTip"),
                      "QListWidget.addItem": _shown(listing.item(0), "text")},
            "read_back": [label.text(), combo.itemText(0)],
        }
        for widget in (label, button, combo, tip, listing):
            widget.deleteLater()
    return observed


def _observe_edits(name: str, catalog) -> dict:
    """R03: a pre-filled name the user edits (typed keys), in a line edit, a text editor and the target panel."""
    from PySide6.QtWidgets import QLineEdit, QPlainTextEdit

    edit = QLineEdit()
    edit.setText(name)
    before = edit.text()
    _type_at_end(edit, " 2")
    line = {"read_back_before_edit": before, "shown": edit.displayText(), "read_back": edit.text()}
    box = QPlainTextEdit()
    box.setPlainText(f"{name}\n{name}")
    _type_at_end(box, "!")
    plain = {"shown": box.document().toPlainText(), "read_back": box.toPlainText()}
    from src.features.battle_report.analysis.target_vitals import BattleTargetVitalPanel

    panel = BattleTargetVitalPanel(text_catalog=catalog)
    payloads: list = []
    panel.condition_save_requested.connect(payloads.append)
    panel._apply_preset({"target_name": name, "enemy_level": 90, "scene": "outer_realm", "resistances": {}})
    shown = panel.target_name_edit.displayText()
    panel._request_condition_save()
    unedited = payloads[-1].get("target_name") if payloads else None
    _type_at_end(panel.target_name_edit, " 2")
    edited_shown = panel.target_name_edit.displayText()
    panel._request_condition_save()
    edited = payloads[-1].get("target_name") if payloads else None
    for widget in (edit, box, panel):
        widget.deleteLater()
    return {"QLineEdit": line, "QPlainTextEdit": plain,
            "target_vitals": {"shown": shown, "saved": unedited, "shown_after_edit": edited_shown,
                              "saved_after_edit": edited, "saves": len(payloads)}}


def _observe_feast_lines(lines: list[str]) -> dict:
    """'A通': every feast candidate line on a QLabel: [shown, read back, upstream projection]."""
    from PySide6.QtWidgets import QLabel

    from src.ui.common import display_projection as projection

    label = QLabel()
    observed = {}
    for line in lines:
        label.setText(line)
        observed[line] = [_shown(label, "text"), label.text(), projection.project(line)]
    label.deleteLater()
    return observed


def _buff_lines(catalog, groups: list[list[str]]) -> list[str]:
    """V2-N02: buff labels and source names exactly as the 2.4.0 battle report builds them for projected modifiers
    carrying ``groups``: ``topple._buff_terms`` (catalog line 'Buff：{names}', names joined with '、'),
    ``replay.support.replay_source_terms`` (f"Buff：{names}") and the hit explanation's sources line ('来源：…')."""
    from types import SimpleNamespace

    from src.integrations.preferences.locale_files import bundled_text_catalog
    from src.services.battle_report.buffs import hit_explanation
    from src.services.battle_report.replay import support as replay_support, topple

    modifiers = SimpleNamespace(modifiers=tuple(
        SimpleNamespace(property_id="DamageUp", buff_names=tuple(group), interval_ids=(str(index),),
                        additive_value=0.1, confidence=0.8, target_scope="self")
        for index, group in enumerate(groups)))
    baseline = SimpleNamespace(source="snapshot", source_stats=(), stats=())
    lines: list[str] = []
    for term in topple._buff_terms(modifiers, ("DamageUp",), text_catalog=catalog):
        lines += [term.label, term.source_name]
    for term in replay_support.replay_source_terms(baseline, modifiers, ("DamageUp",)):
        lines += [term.label, term.source_name]
    fallback = bundled_text_catalog().messages[HIT_SOURCES]
    for group in groups:
        lines.append(hit_explanation._text(catalog, "projection.line", fallback, label="Buff", value="+10%",
                                           property="DamageUp", scope="self", confidence="0.8",
                                           sources="、".join(group)))
    return list(dict.fromkeys(lines))


def _line_names(line: str, groups: list[list[str]]) -> list[str]:
    """The buff names of ``groups`` that ``line`` holds, longest first; a name found only inside a longer one the line
    holds is part of that name, not a name of its own (fix round 5: 伤害提升 inside 森林萤火之心：暴击伤害提升)."""
    rest, names = line, []
    for name in sorted({name for group in groups for name in group}, key=lambda name: (-len(name), name)):
        if name in rest:
            names.append(name)
            rest = rest.replace(name, "\0")
    return names


def _observe_buff_lines(lines: list[str]) -> dict:
    """V2-N02: each battle-report line on a label, a combo box, a list and a hit-inspection table cell (+ tooltip)."""
    from PySide6.QtWidgets import QComboBox, QLabel, QListWidget, QTableWidgetItem

    label, combo, listing = QLabel(), QComboBox(), QListWidget()
    observed = {}
    for line in lines:
        label.setText(line)
        combo.addItem(line)
        listing.addItem(line)
        cell = QTableWidgetItem(line)  # inspection_widget.table: QTableWidgetItem(text) and the same tooltip
        cell.setToolTip(line)
        observed[line] = {
            "shown": {"QLabel.setText": _shown(label, "text"),
                      "QComboBox.addItem": _shown(combo, "itemText", combo.count() - 1),
                      "QListWidget.addItem": _shown(listing.item(listing.count() - 1), "text"),
                      "QTableWidgetItem()": _shown(cell, "text"),
                      "QTableWidgetItem.setToolTip": _shown(cell, "toolTip")},
            "read_back": [label.text(), cell.text()]}
    for widget in (label, combo, listing):
        widget.deleteLater()
    return observed


def _rule_lines(catalog, groups: list[list[str]]) -> list[list]:
    """V3-M02: [line, kind, names] for the battle-report lines of each group on its own (``_buff_lines``): the joined
    names ('label'), 'Buff：…' ('buff') and the hit explanation's two-line text ('sources')."""
    rows = []
    for group in groups:
        lines = _buff_lines(catalog, [group])
        rows += [[line, kind, list(group)] for line, kind in zip(lines, ("label", "buff", "sources"))]
        if len(lines) != 3:
            raise AssertionError(f"fixture: the battle report builds 3 lines for {group}, not {lines}")
    return rows


def _name_by_name(display, projection, rows: list[list]) -> dict:
    """V3-M02 (and K02): each ``_rule_lines`` row's line as it must show, computed from its names alone (not by the
    guard): the prefix of its kind ('Buff: ', the hit explanation's '출처: ' label through the chain) and every name as
    the chain shows it on its own, joined with ', '; with the line through the chain and its parts."""
    expected = {}
    for line, kind, names in rows:
        prefix = {"label": "", "buff": "Buff: "}.get(kind, "")
        if kind == "sources":  # '  출처: ' (the ko-KR pack's line): its label is shown through the chain too
            last = line.split("\n")[-1]
            head = last[:len(last) - len(NAME_SEPARATOR.join(names))]
            label = head.strip().rstrip(":：").strip()
            prefix = f"{head[:len(head) - len(head.lstrip())]}{display.tr(projection.project(label))}: "
        names_shown = [display.tr(projection.project(name)) for name in names]
        expected[line] = {
            "kind": kind, "names": names, "names_shown": names_shown,
            "name_by_name": prefix + NAME_JOIN.join(names_shown), "single": display.tr(projection.project(line)),
            "projected": projection.project(line), "term_pass": display.tr(line)}
    return expected


def _observe_skill_page(controller, paths, catalog, picks: dict) -> dict:
    """Round 3 (D-src amended): the real skill pages.  The static catalog's skill record (domain 'skills', a gameplay
    ability: every level hint's label '说明' and value template, each field drawn by StaticCatalogPage._field_widget)
    and the character page's skill tab (CharacterSkillView: every skill expanded at its default level, the multiplier
    rows of its drawer); each text as read back and as Qt shows it."""
    from PySide6.QtWidgets import QLabel, QWidget

    from src.features.static_catalog.domain_pages.characters.skills import CharacterSkillView, build_action_cards
    from src.features.static_catalog.page import StaticCatalogPage
    from src.features.static_catalog.providers._adapter_common import encode_typed_record_id
    from src.services.static_catalog.characters.service import StaticCatalogCharacterService
    from src.storage.sqlite.catalog.static_catalog_character_queries import StaticCatalogCharacterQueries

    parent = QWidget()
    page = StaticCatalogPage(controller=controller, dialog_parent=parent, text_catalog=catalog)
    record = _observe_skill_record(controller, page, picks["ability"], encode_typed_record_id)
    tab = None
    if picks.get("tab"):
        queries = StaticCatalogCharacterQueries(paths.static_database_path)
        try:
            character = StaticCatalogCharacterService(queries).get_character_detail(picks["tab"]["character_id"])
            view = CharacterSkillView(text_catalog=catalog)
            view.set_actions(build_action_cards(character, ()))
            tab = {}
            for card in view._cards:
                if card.action.skill is None:
                    continue
                card.set_expanded(True)
                rows = []
                for index in range(card.drawer_layout.count()):
                    widget = card.drawer_layout.itemAt(index).widget()
                    label = widget.findChild(QLabel, "characterSkillMultiplierLabel") if widget else None
                    value = widget.findChild(QLabel, "characterSkillMultiplierValue") if widget else None
                    if label is not None and value is not None:
                        rows.append({"label": [label.text(), _shown(label, "text")],
                                     "value": [value.text(), _shown(value, "text")]})
                tab[card.action.ability_id] = rows
            view.deleteLater()
        finally:
            queries.close()
    parent.deleteLater()
    return {"record": record, "tab": tab}


def _observe_skill_record(controller, page, ability: str, encode_typed_record_id) -> dict:
    """The static catalog's record of a gameplay ability (domain 'skills'): each level hint's fields ('说明' and the
    value template) as StaticCatalogPage._field_widget draws them, [value, read back, shown]."""
    detail = controller.detail(domain_key="skills", record_id=encode_typed_record_id("gameplay_ability", ability))
    record = {"title": None if detail is None else detail.item.title, "hints": []}
    for section in detail.sections if detail is not None else ():
        if not section.title.startswith("等级提示"):  # the service's own (Chinese) section titles: 等级提示 #n
            continue
        fields = {}
        for field in section.fields:
            row = page._field_widget(field)
            value = row.layout().itemAt(1).widget()  # name, value, source label (and a copy button)
            fields[field.label] = {"value": field.value, "read_back": value.text(), "shown": _shown(value, "text")}
            row.deleteLater()
        record["hints"].append(fields)
    return record


def _observe_skill_records(controller, catalog, abilities: list[str]) -> dict:
    """K03: the static catalog's skill record of each ability (``_observe_skill_record``)."""
    from PySide6.QtWidgets import QWidget

    from src.features.static_catalog.page import StaticCatalogPage
    from src.features.static_catalog.providers._adapter_common import encode_typed_record_id

    parent = QWidget()
    page = StaticCatalogPage(controller=controller, dialog_parent=parent, text_catalog=catalog)
    records = {ability: _observe_skill_record(controller, page, ability, encode_typed_record_id)
               for ability in abilities}
    parent.deleteLater()
    return records


def _painted(text: str, draw=None) -> str:
    """SHA-256 of the pixels of ``text`` painted by QPainter.drawText (the hooked one unless ``draw`` is given)."""
    from PySide6 import QtCore, QtGui

    image = QtGui.QImage(480, 40, QtGui.QImage.Format.Format_ARGB32)
    image.fill(QtCore.Qt.GlobalColor.white)
    painter = QtGui.QPainter(image)
    try:
        (draw or QtGui.QPainter.drawText)(painter, QtCore.QRect(0, 0, 480, 40),
                                          int(QtCore.Qt.AlignmentFlag.AlignLeft), text)
    finally:
        painter.end()
    return hashlib.sha256(bytes(image.constBits())).hexdigest()


def _observe_user_value_lines(lines: list[str]) -> dict:
    """V2-N03: lines on the surfaces only the KO layer hooks (QListWidget.addItem(str), a string-list model, the
    warehouse item model's display role, painted text), next to an upstream-wrapped QLabel."""
    from PySide6.QtCore import QStringListModel, Qt
    from PySide6.QtWidgets import QLabel, QListWidget

    from src.features.inventory.warehouse.display.cards import WarehouseInventoryModel

    model = WarehouseInventoryModel()
    observed = {}
    for line in lines:
        label = QLabel()
        label.setText(line)
        listing = QListWidget()
        listing.addItem(line)
        strings = QStringListModel([line])
        model.set_items([{"title": "Type", "item_name": line, "suit_name": "x"}])
        observed[line] = {
            "shown": {"QLabel.setText": _shown(label, "text"), "QListWidget.addItem": _shown(listing.item(0), "text"),
                      "QStringListModel": strings.data(strings.index(0, 0)),
                      "WarehouseInventoryModel.data": model.data(model.index(0), Qt.DisplayRole)},
            "painted": _painted(line),
            "list_item_read_back": listing.item(0).text()}
        label.deleteLater()
        listing.deleteLater()
    return observed


def _observe_kept_in_line(name: str, kept: str) -> dict:
    """V2-N06: a kept-Chinese text (an Exe (1074) text) inside a longer line, on a label and in an edited field."""
    from PySide6.QtWidgets import QLabel, QLineEdit

    line = f"{name}：{kept}，{name}。"
    label = QLabel()
    label.setText(line)
    edit = QLineEdit()
    edit.setText(f"{name}：{kept}")
    before = [edit.displayText(), edit.text()]
    _type_at_end(edit, " 2")
    observed = {"line": line, "label": [label.text(), _shown(label, "text")], "edit_before": before,
                "edit_after": [edit.displayText(), edit.text()]}
    label.deleteLater()
    edit.deleteLater()
    return observed


def _observe_user_text_search(inputs: dict) -> dict:
    """V2-N04: names a user typed, in a SearchableComboBox (typed query + Enter) and through match_pinyin; and a game
    text joining two stat names against a query that bridges their Korean names (R05 kept)."""
    from src.domain.names.name_search import match_pinyin
    from src.ui.common.widgets import SearchableComboBox

    combo = SearchableComboBox()
    items = [*USER_NAMES, inputs["characters"][0]["zh"]]
    for index, text in enumerate(items):
        combo.addItem(text, f"item{index}")
    combo.refresh_search_items()
    typed = {}
    for query in USER_QUERIES:
        combo.setCurrentIndex(len(items) - 1)
        combo.lineEdit().setText(query)
        combo._commit_typed_text()
        typed[query] = [combo.currentIndex(), combo.currentText(), combo.currentData()]
    combo.deleteLater()
    game = inputs["game_fields"]
    pairs = {f"{text}|{query}": match_pinyin(text, query) for text in USER_NAMES for query in USER_QUERIES}
    pairs.update({f"{game['text']}|{query}": match_pinyin(game["text"], query)
                  for query in (game["bridge"], game["spaced"])})
    return {"typed_enter": typed, "match_pinyin": pairs}


def _observe_round2_names(keys: list[str]) -> dict:
    """Texts on a label, [read back, shown]: the names whose skill title outranks a voice line or a profile section
    (game data, fix round 2) and the awakening and breakthrough lines (round 3, D-rules as amended)."""
    from PySide6.QtWidgets import QLabel

    label = QLabel()
    observed = {}
    for key in keys:
        label.setText(key)
        observed[key] = [label.text(), _shown(label, "text")]
    label.deleteLater()
    return observed


def _observe_catalog_queries(controller) -> tuple[dict, dict]:
    """R02: global static-catalog search, first and second page; (results, timings in seconds)."""
    controller.search(domain_key="", query=CATALOG_BASELINE, offset=0)  # warm-up: DB pages, release check
    results, timings = {}, {}
    for query in (CATALOG_BASELINE, *CATALOG_QUERIES):
        started = time.perf_counter()
        first = controller.search(domain_key="", query=query, offset=0)
        middle = time.perf_counter()
        second = controller.search(domain_key="", query=query, offset=50)
        ended = time.perf_counter()
        results[query] = {"total": first.total, "page_1": [[item.domain_key, item.record_id] for item in first.items],
                          "page_2": [[item.domain_key, item.record_id] for item in second.items]}
        timings[query] = {"page_1": round(middle - started, 3), "page_2": round(ended - middle, 3)}
    return results, timings


def _protection_probe(root: Path) -> dict:
    """D-zh, exe level: a Native deploy and a manual cleanup on a temp game folder holding a foreign d3d12.dll.

    The official install is only read (component bundle); plain bytes are copied, no DLL is ever loaded."""
    from src.integrations.components import native_files
    from src.integrations.components.native_plugin_bundle import inspect_native_plugin_bundle

    bundle = inspect_native_plugin_bundle(OFFICIAL_INTERNAL)
    known = set(bundle.files.values())
    game = root / "Win64"
    foreign = b"MZ third-party d3d12 proxy (e2e fixture) " + bytes(range(256)) * 8
    own_role = next(role for role, relative in bundle.deployment_paths.items()
                    if relative == "plugins/NTE_PluginUser.dll")

    def reset(with_own_plugin: bool) -> None:
        shutil.rmtree(game, ignore_errors=True)
        game.mkdir(parents=True)
        (game / "HTGame.exe").write_bytes(b"MZ e2e fake game executable")
        (game / "d3d12.dll").write_bytes(foreign)
        if with_own_plugin:
            _copy(OFFICIAL_INTERNAL / bundle.roles[own_role], game / "plugins" / "NTE_PluginUser.dll")

    def state() -> dict[str, str]:
        files = {}
        for path in sorted(game.rglob("*")):
            if path.is_file():
                data = path.read_bytes()
                digest = hashlib.sha256(data).hexdigest()
                files[path.relative_to(game).as_posix()] = (
                    "foreign" if data == foreign else "game" if path.name == "HTGame.exe"
                    else "bundle" if digest in known else digest[:12])
        return files

    reset(with_own_plugin=False)
    before = state()
    try:
        native_files.deploy_native_plugin(
            application_root=OFFICIAL_INTERNAL, game_executable_path=game / "HTGame.exe",
            operation_guard=lambda _capability: None, game_running=lambda: False)
        deploy = {"outcome": "deployed", "files": [], "message": ""}
    except Exception as exc:  # the KO guard's refusal (or any upstream refusal) is the observation
        deploy = {"outcome": type(exc).__name__, "files": list(getattr(exc, "files", ()) or ()), "message": str(exc)}
    deploy.update(before=before, after=state())
    reset(with_own_plugin=True)
    before = state()
    result = native_files.cleanup_manual_native_plugin(
        application_root=OFFICIAL_INTERNAL, game_executable_path=game / "HTGame.exe", managed_files={},
        game_running=lambda: False)
    cleanup = {"status": result.status, "detail": result.detail, "before": before, "after": state()}
    shutil.rmtree(root, ignore_errors=True)
    return {"deploy": deploy, "cleanup": cleanup}


def _updater_probe(catalog) -> dict:
    """D-zh, exe level: start-up, manual check and Mirror download of the real update controller.

    The network layer, the installer launch and the dialogs are faked; the KO confirmation runs for real with a
    scripted QMessageBox that records its texts and clicks cancel."""
    from types import SimpleNamespace
    from unittest import mock

    from PySide6.QtWidgets import QLabel, QLineEdit, QMessageBox, QPushButton, QWidget

    from src.features.settings.updates import controller as update_controller, dialogs as update_dialogs
    from src.integrations.updates import mirror

    events: list = []
    settings = {"mirror_cdk": "e2e-cdk", "never_remind": False, "ignored_version": ""}

    def fetch(_api_url, _app_version, *, cdk="", cancel_check=None, **_kwargs):
        events.append(["fetch", cdk])
        info = {"has_release": True, "latest": "9.9.9", "newer": True, "url": "", "release_url": "",
                "message": "e2e notes", "name": "9.9.9", "artifact_sha256": ""}
        if cdk:
            info["url"] = UPDATE_URL
        return info

    def download(url, **_kwargs):
        events.append(["download", url])
        return SimpleNamespace(path=Path("never-used.exe"))

    def launch(_receipt, *, cancel_check=None):
        events.append(["launch"])
        return True

    def no_network(*_args, **_kwargs):
        raise AssertionError("a real update request or process was attempted")

    def update_dialog(_parent, _style, _info, _version, *, show_group, show_netdisk, start_download,
                      text_catalog=None, **kwargs):
        events.append(["update_dialog", kwargs.get("reminders", NOT_PASSED)])
        return {"changed": False}

    class Scripted(QMessageBox):
        def exec(box):
            roles = {box.buttonRole(button): button for button in box.buttons()}
            default = box.defaultButton()
            events.append(["confirmation", {
                "title": box.windowTitle(), "text": box.text(), "detail": box.informativeText(),
                "proceed": roles[QMessageBox.ButtonRole.AcceptRole].text()
                if QMessageBox.ButtonRole.AcceptRole in roles else None,
                "cancel": roles[QMessageBox.ButtonRole.RejectRole].text()
                if QMessageBox.ButtonRole.RejectRole in roles else None,
                "default": default.text() if default is not None else None}])
            if QMessageBox.ButtonRole.RejectRole in roles:
                roles[QMessageBox.ButtonRole.RejectRole].click()
            return 0

    parent = QWidget()
    patches = [
        mock.patch.object(update_controller, "fetch_update_info", fetch),
        mock.patch.object(update_controller, "download_update_installer", download),
        mock.patch.object(update_controller, "launch_installer", launch),
        mock.patch.object(update_controller, "discard_installer", lambda _receipt: events.append(["discard"])),
        mock.patch.object(mirror, "_open", no_network),
        mock.patch.object(mirror.subprocess, "Popen", no_network),
        mock.patch.object(update_dialogs, "show_update_dialog", update_dialog),
        mock.patch.object(update_dialogs, "_show_mirror_cdk_required_dialog", lambda *_a: events.append(["cdk"])),
        mock.patch.object(update_dialogs, "_show_mirror_project_download_dialog",
                          lambda *_a: events.append(["download_failed"])),
        mock.patch.object(update_dialogs, "QMessageBox", Scripted),
        mock.patch.object(update_controller.QMessageBox, "warning", lambda *_a, **_k: events.append(["warning"])),
        mock.patch.object(update_controller.QMessageBox, "information",
                          lambda *_a, **_k: events.append(["information"])),
    ]

    def controller():
        control = update_controller.CalcUpdateController(
            identity_provider=lambda: ("e2e", 0), load_settings=lambda: dict(settings),
            save_settings=settings.update, style_sheet=lambda: "", show_group=lambda: None,
            show_netdisk=lambda links: events.append(["netdisk", list(links)]),
            request_close=lambda: events.append(["close"]), parent=parent, update_channel="installer",
            text_catalog=catalog)
        view = QLabel(), QPushButton(), QPushButton(), QLineEdit()
        control.bind_view(status=view[0], check_button=view[1], download_button=view[2], cdk_editor=view[3])
        return control, view

    def settled(control) -> bool:
        return control._check is None and control._download is None and not control.is_running()

    def dispose(control, view) -> None:
        control.begin_close()
        _wait_until(lambda: not control.is_running(), 10)
        for widget in view:
            widget.deleteLater()

    observed = {}
    with contextlib.ExitStack() as stack:
        for patch in patches:
            stack.enter_context(patch)
        # 1. Start-up: upstream checks automatically 1.2 s after start.
        events.clear()
        control, view = controller()
        control.startup()
        timer = control._startup_timer.isActive()
        _pump(1.6)  # longer than upstream's 1.2 s start-up delay; then let a started check finish
        _wait_until(lambda: not control._startup_timer.isActive() and settled(control), 10)
        observed["startup"] = {"timer_started": timer, "events": list(events)}
        dispose(control, view)
        # 2. The user's own check: the update dialog (its reminder options).
        events.clear()
        control, view = controller()
        control.check(manual=True)
        _wait_until(lambda: settled(control) and events, 10)
        observed["manual_check"] = {"events": list(events)}
        dispose(control, view)
        # 3. Mirror download of the official installer.
        events.clear()
        control, view = controller()
        control.start_download()
        _wait_until(lambda: ["close"] in events or (settled(control) and events), 15)
        _pump(0.2)
        observed["mirror_download"] = {"events": list(events)}
        dispose(control, view)
    parent.deleteLater()
    return observed


def _exe_level(inputs: dict, catalog, temp: Path) -> dict:
    """Decision D-zh: exe-level behaviour of the KO exe, observed the same way in every scenario."""
    return {"protection": _protection_probe(temp / "game"),
            "updater": _updater_probe(catalog),
            "share_fallback": _render_share(inputs, None, slot_name=HANGUL_SLOT_NAME)}


def _pack_consistency(display) -> dict:
    """D-pack: every TERMS name the term pass finds in a catalog message shows the same Korean in the ko-KR pack
    message, or the difference is explained (l10n-240 data files, OTHER_SENSE) or a reported known difference."""
    from src import i18n_data_ko as data
    from src.integrations.preferences.locale_files import bundled_text_catalog

    base = bundled_text_catalog().messages
    pack = json.loads(PACK.read_text(encoding="utf-8"))["messages"]
    glossary = json.loads(GLOSSARY.read_text(encoding="utf-8"))["terms"]
    keep = {row["key"]: row for row in json.loads(KEEP_CHINESE.read_text(encoding="utf-8"))["messages"]}
    reviewed = json.loads(ALIGNMENT_FIXES.read_text(encoding="utf-8")).get("kept", {})
    terms = data.TERMS
    identity = sorted(key for key, value in terms.items() if key == value and len(key) >= 2)
    by_length = sorted(glossary, key=len, reverse=True)

    def accepted(term: str) -> list[str]:
        row = glossary.get(term) or {}
        return [word for word in (row.get("ko"), *(row.get("variants") or ()), *(row.get("alternatives") or ()))
                if word]

    def explain(key: str, zh: str, ko: str | None, term: str) -> tuple[str, str] | None:
        if ko is None:
            row = keep.get(key)
            if row and row.get("mode") == "fallback":
                return "pack-keeps-line", f"ko_keep_chinese.json fallback: {row.get('kept')}"
            return None
        if key in keep and term in ko:
            return "pack-keeps-chinese", f"ko_keep_chinese.json {keep[key].get('mode')}: {keep[key].get('kept')}"
        if key in reviewed:
            return "reviewed-kept", "ko_alignment_fixes.json kept: " + str(reviewed[key].get("reason", ""))
        if any(word in ko for word in accepted(term)):
            return "glossary-accepted", f"glossary_240 {term}: {accepted(term)}"
        for longer in by_length:
            if longer != term and term in longer and longer in zh and any(word in ko for word in accepted(longer)):
                return "glossary-compound", f"glossary_240 {longer} = {glossary[longer].get('ko')}"
        for (word, context), reason in OTHER_SENSE.items():
            if word == term and context in zh:
                return "other-sense", reason
        return None

    pairs = same = 0
    explained: collections.Counter = collections.Counter()
    rows, known, unexplained = [], [], []
    used_known = set()
    round1: dict[str, str] = {}  # outcome of each difference reported after review round 1
    for key, zh in sorted(base.items()):
        if not CJK.search(zh):
            continue
        ko = pack.get(key)
        found = [received for received, shown in display._tr_pieces(zh) if received != shown and received in terms]
        found += [term for term in identity if term in zh]  # kept-Chinese names: the pack keeps them too
        for term in found:
            pairs += 1
            value = terms[term]
            if ko is not None and value in ko:
                same += 1
                if (key, term) in ROUND1_PACK_DIFFERENCES:
                    round1[f"{key} | {term}"] = "same"
                continue
            row = {"key": key, "term": term, "game_data": value, "zh": zh, "pack": ko}
            why = explain(key, zh, ko, term)
            if (key, term) in ROUND1_PACK_DIFFERENCES:
                round1[f"{key} | {term}"] = why[0] if why is not None else "different"
            if why is not None:
                explained[why[0]] += 1
                rows.append(dict(row, category=why[0], reason=why[1]))
            elif (key, term) in KNOWN_PACK_DIFFERENCES:
                used_known.add((key, term))
                known.append(dict(row, reason=KNOWN_PACK_DIFFERENCES[(key, term)]))
            else:
                unexplained.append(row)
    return {"catalog_messages": len(base), "pack_messages": len(pack), "pairs": pairs, "same": same,
            "explained": dict(explained), "explained_rows": rows, "known": known, "unexplained": unexplained,
            "stale_known": sorted(f"{key} | {term}" for key, term in set(KNOWN_PACK_DIFFERENCES) - used_known),
            "round1": round1}


def pack_notation(base: dict[str, str], pack: dict[str, str]) -> dict:
    """D-rules as amended on 2026-12-01, over every ko-KR pack message against its zh-CN base message: no withdrawn
    rendering (``withdrawn_notation``); a message whose Chinese names an awakening (觉醒, 一觉, {n}觉 ...) shows 각성 at
    least as often, one with 突破 shows 돌파 at least as often (unless the pack keeps that Chinese)."""
    withdrawn, awakening_short, breakthrough_short = [], [], []
    awakening = breakthrough = 0
    for key, zh in sorted(base.items()):
        ko = pack.get(key)
        if ko is None:
            continue
        forms = withdrawn_notation(zh, ko)
        if forms:
            withdrawn.append({"key": key, "zh": zh, "ko": ko, "forms": forms})
        slots = len(AWAKENING_SLOT_ZH.findall(zh))
        if slots and "觉" not in ko:
            awakening += 1
            if ko.count("각성") < slots:
                awakening_short.append({"key": key, "zh": zh, "ko": ko})
        if "突破" in zh and "突破" not in ko:
            breakthrough += 1
            if ko.count("돌파") < zh.count("突破"):
                breakthrough_short.append({"key": key, "zh": zh, "ko": ko})
    return {"messages": len(pack), "awakening_messages": awakening, "breakthrough_messages": breakthrough,
            "withdrawn": withdrawn, "awakening_short": awakening_short, "breakthrough_short": breakthrough_short}


def _sweep(display, projection) -> dict:
    """tr()/desc() over every display string of the game-DB sweep, per path, against data/game_ko/todo.json."""
    from src import i18n_data_ko as data

    sweep = json.loads((OVERLAY / "data" / "game_ko" / "sweep_240.json").read_text(encoding="utf-8"))
    todo = json.loads((OVERLAY / "data" / "game_ko" / "todo.json").read_text(encoding="utf-8"))
    todo_texts: dict[str, str] = {}
    for reason, rows in todo.get("strings_by_reason", {}).items():
        for row in rows:
            todo_texts.setdefault(row["text"], reason)
    names = set(todo.get("names_not_in_nanoka", {})) | set(todo.get("unresolved_names", {}))
    for section in ("exe_1074", "resistance_penetration"):
        names |= set(todo.get(section, {}).get("names", ()))
    names |= {key for key, value in data.TERMS.items() if key == value}  # kept Chinese on purpose
    # D-desc: Exe (1074) texts and names, and description texts with no Korean source, stay Chinese as a whole.
    kept: dict[str, str] = {}
    for section in ("exe", "no_source"):
        for row in todo.get("desc_kept_chinese", {}).get(section, ()):
            kept[_norm(row["text"])] = section
    for name in todo.get("exe_1074", {}).get("names", ()):
        kept.setdefault(_norm(name), "exe-name")
    skip_tables = ("combat_effect_definition", "combat_effect_constant", "battle_analysis_catalog")

    def dao_translates(column: str) -> bool:
        table, _, name = column.partition(".")
        return table not in skip_tables and display._DESC_COLUMN.search(name) is not None

    def explain(text: str, shown: str) -> str | None:
        if text in todo_texts:
            return todo_texts[text]
        runs = CJK_RUN.findall(shown)
        present = [name for name in names if name in text]
        if runs and all(any(run in name for name in present) for run in runs):
            return "todo-name"
        return None

    counts = {"dao": collections.Counter(), "raw": collections.Counter()}
    reasons: collections.Counter = collections.Counter()
    unexplained, kept_violations, outranked_rows, withdrawn = [], [], [], []
    kept_seen: collections.Counter = collections.Counter()
    notation: collections.Counter = collections.Counter()  # round 3: awakening/breakthrough strings as shown
    displayed = 0
    for row in sweep["strings"]:
        if set(row["kinds"]) == {"internal"}:
            continue
        displayed += 1
        text = row["text"]
        paths = {"dao" if dao_translates(occurrence[1]) else "raw" for occurrence in row["occurrences"]}
        section = kept.get(_norm(text))
        if section is not None:
            kept_seen[section] += 1
        for path in sorted(paths):
            value = display.desc(text) if path == "dao" else text
            shown = display.tr(projection.project(value))
            if any(name in text for name in OUTRANKED):  # fix round 2: names a skill title now gives
                outranked_rows.append({"path": path, "text": text, "shown": shown})
            if section is not None and (shown != text or HANGUL.search(shown)):
                kept_violations.append({"path": path, "section": section, "text": text, "shown": shown})
            # D-rules as amended on 2026-12-01: no withdrawn awakening/breakthrough rendering anywhere; a string shown
            # without Chinese writes every 觉醒 of its source as 각성.
            notation_found = withdrawn_notation(text, shown)
            if CJK.search(shown) is None and shown.count("각성") < text.count("觉醒"):
                notation_found.append("觉醒 not 각성")
            if AWAKENING_SLOT_ZH.search(text) or "突破" in text:
                notation["awakening"] += bool(AWAKENING_SLOT_ZH.search(text))
                notation["breakthrough"] += "突破" in text
                notation["shown in Korean" if HANGUL.search(shown) else "kept Chinese"] += 1
            if notation_found:
                withdrawn.append({"path": path, "text": text, "shown": shown, "forms": notation_found})
            if CJK.search(shown) is None:
                counts[path]["clean"] += 1
                continue
            counts[path]["left"] += 1
            why = explain(text, shown)
            reasons[why or "UNEXPLAINED"] += 1
            if why is None:
                unexplained.append({"path": path, "text": text, "shown": shown, "categories": row["categories"]})
    # Every kept-Chinese form (identity TERMS key: DB text, CRLF form, the page forms after markup removal).
    forms = sorted(key for key, value in data.TERMS.items() if key == value)
    form_violations = [key for key in forms if display.tr(projection.project(key)) != key]
    return {"display_strings": displayed, "paths": {key: dict(value) for key, value in counts.items()},
            "leftover_reasons": dict(reasons), "unexplained": unexplained,
            "kept_expected": dict(collections.Counter(kept.values())), "kept_seen": dict(kept_seen),
            "kept_violations": kept_violations, "kept_forms": len(forms), "kept_form_violations": form_violations,
            "outranked_rows": outranked_rows, "withdrawn": withdrawn, "notation": dict(notation),
            "sweep_meta_counts": sweep.get("meta", {}).get("counts")}


def _scenario(locale: str, src_root: Path, inputs: dict | None, png_out: Path | None) -> dict:
    sys.dont_write_bytecode = True
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("NTE_TESTING", "1")
    sys.path.insert(0, str(src_root))
    stubbed = _stub_missing_modules()
    temp = Path(tempfile.mkdtemp(prefix="ko_e2e_"))
    cleanup: list = []
    try:
        result = _scenario_in(temp, locale, src_root, inputs, png_out, cleanup)
        result["meta"]["stubbed_modules"] = stubbed
        return result
    finally:
        for close in reversed(cleanup):
            try:
                close()
            except Exception:
                pass
        shutil.rmtree(temp, ignore_errors=True)


def _scenario_in(temp: Path, locale: str, src_root: Path, inputs, png_out, cleanup) -> dict:
    started = time.perf_counter()
    app_dir = temp / "NTE Drive Calc"
    package = app_dir / "_internal"
    _copy(OFFICIAL_INTERNAL / "assets" / "locales" / "zh-CN.json", package / "assets" / "locales" / "zh-CN.json")
    for name in ("game_static.sqlite3", "manifest.json", "app_shared.sqlite3"):
        if (OFFICIAL_INTERNAL / "data" / name).is_file():
            _copy(OFFICIAL_INTERNAL / "data" / name, package / "data" / name)
    _copy(OFFICIAL_INTERNAL / "assets" / "app_icon.png", package / "assets" / "app_icon.png")
    shutil.copytree(OFFICIAL_INTERNAL / "assets" / "loadout_share", package / "assets" / "loadout_share")
    (package / "config").mkdir(parents=True, exist_ok=True)
    _copy(PACK, app_dir / "config" / "locales" / "ko-KR.json")
    marker = app_dir / "ko_patch" / "select_locale"
    if locale == KO:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_bytes(b"")
    else:
        (app_dir / "config" / "global_ui_preferences.json").write_text(json.dumps({"locale": ZH}), encoding="utf-8")

    # The frozen exe resolves its bundled assets beside the src package (= {app}\_internal).
    import src.integrations.runtime.bundled_resources as bundled_resources

    bundled_resources.bundled_root = lambda: package
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton

    qt = QApplication.instance() or QApplication([])
    from src.ui.startup.application_runtime import prepare_application_runtime
    from src.utils.logger import logger

    runtime = prepare_application_runtime(package_root=package, app_dir=app_dir, data_root=app_dir)
    cleanup.append(runtime.close)
    paths = runtime.context.paths
    code, free, block_lines = _app_block(src_root)
    namespace = {"__name__": "ko_e2e_app_block", "QApplication": QApplication, "logger": logger}
    missing_globals = [name for name in free if name not in namespace]
    if missing_globals:
        raise RuntimeError(f"app.py block needs globals the scenario does not provide: {missing_globals}")
    window = types.SimpleNamespace(_language_settings=runtime.language_settings, app_context=runtime.context)
    namespace["self"] = window
    before = _qt_snapshot()
    exec(code, namespace)
    after = _qt_snapshot()
    catalog = window.text_catalog
    from src.ui.common import display_projection as projection

    display = sys.modules.get("src.i18n_display")
    active = bool(display is not None and display.is_active())
    if inputs is None:
        inputs = _pick_inputs(paths, display, projection)
    characters = inputs["characters"]
    preferences = paths.global_ui_preferences_file
    timings: dict = {}
    observed: dict = {
        "startup": {"catalog_locale": catalog.locale,
                    "preferences": json.loads(preferences.read_text(encoding="utf-8")) if preferences.is_file() else None,
                    "marker_left": marker.exists()},
        "qt_attributes_changed_by_app_block": sorted(
            key for key in before.keys() | after.keys() if before.get(key) != after.get(key)),
        "project_cached_is_upstream_lru": type(projection._project_cached).__name__ == "_lru_cache_wrapper",
    }

    # Labels and buttons: catalog lines, official names, whole game texts, a raw DESC text.
    texts = ([entry["zh"] for entry in characters] + inputs["catalog_lines"] + inputs["guard_samples"]
             + [inputs["desc_text"]] + inputs["protection_messages"])
    widgets = {}
    for text in texts:
        label = QLabel(text)
        button = QPushButton()
        button.setText(text)
        widgets[text] = {"label": [label.text(), _shown(label, "text")],
                         "button": [button.text(), _shown(button, "text")],
                         "project": projection.project(text)}
    observed["widgets"] = widgets
    # Review round 1 on real widgets: R01 (one projection per text), R03 (edits), 'A通' (feast lines).
    observed["cut_lines"] = _observe_cut_lines(inputs["cut_lines"])
    observed["edits"] = _observe_edits(inputs["edit_name"], catalog)
    observed["feast_lines"] = _observe_feast_lines(inputs["feast_lines"])
    # Fix round 2 on real widgets: battle-report buff lines (V2-N02), a user's Hangul value and already projected
    # lines on KO-only surfaces (V2-N03), an Exe text inside a line (V2-N06), names a user typed in search (V2-N04)
    # and the names a skill title now gives (game data).
    from src.integrations.preferences.locale_files import bundled_text_catalog

    base = bundled_text_catalog()
    buff_lines = _buff_lines(catalog, inputs["buff_groups"])
    observed["buff_lines"] = _observe_buff_lines(buff_lines)
    user_lines = [base.messages[key].format(**{field: USER_HANGUL for field in base.parameters[key]})
                  for key in USER_TEMPLATES]
    again_lines = [catalog.render(SKILL_CAPTION, value=name) for name in R01_NAMES[:3]]
    observed["user_value_lines"] = _observe_user_value_lines(user_lines + again_lines)
    observed["kept_in_line"] = _observe_kept_in_line(characters[0]["zh"], inputs["exe_text"])
    observed["user_text_search"] = _observe_user_text_search(inputs)
    observed["round2_names"] = _observe_round2_names([*ROUND2_NAMES, "普通攻击：归巢", ROUND2_TITLE])
    # Fix round 3 on real widgets: analysis-rule names the battle report joins (V3-M02) and the awakening and
    # breakthrough lines (D-rules as amended on 2026-12-01).
    rule_rows = _rule_lines(catalog, inputs["rule_groups"])
    observed["rule_lines"] = _observe_buff_lines([row[0] for row in rule_rows])
    observed["awakening_lines"] = _observe_round2_names(inputs["awakening_lines"])
    # Fix round 4 (K02) on real widgets: Zankou's form-buff names from the real service, in the battle-report lines
    # built from them (each name on its own, and one joined with 伤害提升), and the battle editor's change summary.
    zankou_names = _zankou_buff_names()
    zankou_rows = _rule_lines(catalog, [[name] for name in zankou_names] + [[zankou_names[0], "伤害提升"]])
    observed["runtime_labels"] = {"zankou_names": zankou_names,
                                  "lines": _observe_buff_lines([row[0] for row in zankou_rows]),
                                  "change_summary": _observe_change_summary(catalog)}
    # Fix round 6 (K02) on real widgets: the battle-event type lines, also on the widgets that project the caption
    # again, and the hit log's type column.
    observed["round6_event_types"] = _observe_event_types(catalog)

    # SearchableComboBox (src/ui/common/widgets.py): shown items, completion pick, typed choseong/Chinese + Enter.
    from src.ui.common.widgets import SearchableComboBox

    combo = SearchableComboBox()
    for index, entry in enumerate(characters):
        combo.addItem(entry["zh"], f"id{index}")
    combo.refresh_search_items()
    items = [[combo.itemText(i), _shown(combo, "itemText", i)] for i in range(combo.count())]

    def state():
        return [combo.currentIndex(), combo.currentText(), combo.currentData()]

    combo._filter_items(characters[1]["queries"]["ko_full"])
    completions = list(combo._completion_model.stringList())
    combo._on_completion_activated(items[1][1])
    picked = state()
    typed = {}
    for kind in ("ko_initials", "ko_full", "zh_part", "pinyin"):
        combo.setCurrentIndex(0)
        combo.lineEdit().setText(characters[2]["queries"][kind])
        combo._commit_typed_text()
        typed[kind] = state()
    observed["combo"] = {"items": items, "completions_after_korean_query": completions,
                         "completion_pick": picked, "typed_enter": typed}
    combo.deleteLater()

    # Warehouse: the list model's display role and both filters.
    from src.domain.inventory.warehouse_filter import WarehouseFilterSpec, filter_projected_warehouse_items
    from src.features.inventory.warehouse.display.cards import WarehouseInventoryModel, filter_warehouse_items

    model = WarehouseInventoryModel()
    model.set_items([{"title": characters[0]["zh"], "item_name": inputs["suits"][0], "suit_name": inputs["suits"][0]}])
    index = model.index(0)
    items = [{"kind": "core", "item_type_id": f"core:{i}", "quality": "gold",
              "search_text": f"{entry['zh']} 卡带 +3.2% 已装备".casefold()} for i, entry in enumerate(characters)]
    filters = {}
    for kind, query in characters[1]["queries"].items():
        filters[kind] = {
            "projected": [row["item_type_id"] for row in filter_projected_warehouse_items(items, WarehouseFilterSpec(search=query))],
            "cards": [row["item_type_id"] for row in filter_warehouse_items(items, search=query)],
        }
    observed["warehouse"] = {"display_role": model.data(index, Qt.DisplayRole),
                             "user_role_title": model.data(index, Qt.UserRole)["title"], "filters": filters}

    # match_pinyin (18 callers): every name against every query.
    from src.domain.names.name_search import match_pinyin

    observed["match_pinyin"] = {f"{entry['zh']}|{query}": match_pinyin(entry["zh"], query)
                                for entry in characters for other in characters for query in other["queries"].values()}

    # DESC through the real reader on the temp DB copy (never the official file).
    from src.storage.sqlite.static_game_data_dao import StaticGameDataDao

    dao = StaticGameDataDao(paths.static_database_path)
    cleanup.append(lambda: dao.close(force=True))
    connection = sqlite3.connect(f"{Path(paths.static_database_path).as_uri()}?mode=ro", uri=True)
    cleanup.append(connection.close)
    raw_rows = {row[0]: [row[1], row[2]] for row in connection.execute(
        "SELECT effect_id, title_zh, description_zh FROM character_awaken_effect WHERE character_id = ?",
        (inputs["desc_character_id"],))}
    observed["desc_rows"] = [[row["effect_id"], row["title_zh"], row["description_zh"]]
                             for row in dao.list_character_awaken_effects(inputs["desc_character_id"])]
    observed["desc_raw_rows"] = {str(key): value for key, value in sorted(raw_rows.items())}
    observed["static_db_is_temp_copy"] = Path(paths.static_database_path).resolve() != (
        OFFICIAL_INTERNAL / "data" / "game_static.sqlite3").resolve()
    # Fix round 6 (K03): the runtime lines with full-width parentheses (the environment names through the real reader
    # on the temp DB copy), a path and text in editable fields.
    observed["round6_marks"] = _observe_marks(catalog, dao)

    # Static catalog: the controller over the real providers (SQL LIKE search), as src/ui/app.py composes it.
    from src.features.static_catalog.controller import StaticCatalogController
    from src.features.static_catalog.dependencies import build_static_catalog_providers
    from src.services.static_catalog.service import StaticCatalogService

    providers = build_static_catalog_providers(paths.static_database_path, role_catalog=paths.role_catalog,
                                               text_catalog=catalog)
    for provider in providers:
        if callable(getattr(provider, "close", None)):
            cleanup.append(provider.close)
    controller = StaticCatalogController(StaticCatalogService(
        static_database_path=paths.static_database_path, providers=providers,
        domain_database_paths=({key: paths.role_catalog.database_path for key in paths.role_catalog.catalog_domains}
                               if paths.role_catalog else None)))
    searches = {}
    first = characters[0]
    for kind in ("ko_full", "ko_initials", "zh_part"):
        page = controller.search(domain_key="", query=first["queries"][kind], offset=0)
        searches[kind] = {"total": page.total,
                          "items": [[item.domain_key, item.record_id, item.title] for item in page.items]}
    observed["catalog_search"] = searches
    observed["catalog_korean_search"], timings["catalog_search"] = _observe_catalog_queries(controller)
    timings["catalog_providers"] = len(providers)
    # Round 3 (D-src amended): skill level-hint labels on the static catalog's skill record and the skill tab.
    observed["skill_page"] = _observe_skill_page(controller, paths, catalog, inputs["skill_page"])
    # Round 4 (K03): the skill records whose level hints carry a composed, Global-won or kept label.
    observed["k03_records"] = _observe_skill_records(controller, catalog, inputs["k03_abilities"])
    # Round 5 (J02b): the skill records whose level hints carry a label worded apart from its TERMS name.
    observed["round5_records"] = _observe_skill_records(controller, catalog, inputs["j02b_abilities"])
    # Round 6 (K06): the skill records whose level hints carry a label refreshed with a recorded nanoka label word.
    observed["round6_records"] = _observe_skill_records(controller, catalog, inputs["label_word_abilities"])

    # Loadout share image, rendered the way the share dialog does it; round 6 (K04): its fork line.
    observed["share"] = _render_share(inputs, png_out)
    observed["round6_share"] = _observe_share_fork(inputs)
    # D-zh: exe-level behaviour (protection, no automatic update prompt, the KO confirmation, the disabled reminder
    # options, share-image glyph fallback), the same in every UI language.
    observed["exe_level"] = _exe_level(inputs, catalog, temp)
    observed["data_modules_loaded"] = sorted(m for m in ("src.i18n_data_ko", "src.i18n_desc") if m in sys.modules)

    ko: dict = {}
    if active:
        from src import i18n_data_ko as data, i18n_desc, i18n_ko_texts
        from src import i18n_search
        from PySide6.QtWidgets import QLabel as _QLabel

        ko["install_report"] = display.install_report()
        ko["data_versions"] = display.data_versions()
        ko_wrapper = display._wrappers.get((_QLabel, "setText"))
        ko["upstream_wraps_ko_setText"] = ko_wrapper is not None and getattr(_QLabel.setText, "__wrapped__", None) is ko_wrapper
        edit_name = inputs["edit_name"]
        ko["expected"] = {
            "terms": {text: data.TERMS.get(text) for text in texts},
            "tr": {text: display.tr(text) for text in texts},
            "catalog_render": {line: projection.project(line) for line in inputs["catalog_lines"]},
            "catalog_shown": {line: display.tr(projection.project(line)) for line in inputs["catalog_lines"]},
            "desc_rows": [[effect, display.desc(title), display.desc(description)]
                          for effect, (title, description) in sorted(raw_rows.items())],
            "desc_in_table": sum(isinstance(description, str) and _norm(description) in i18n_desc.DESC
                                 for _title, description in raw_rows.values()),
            # R01: each name's form inside a line is its TERMS name (tr() of the exact text may differ: J02b).
            "cut_lines": {line: {"single": display.tr(projection.project(line)), "projected": projection.project(line),
                                 "name": name, "name_ko": data.TERMS.get(name), "tr": display.tr(name)}
                          for name in inputs["cut_names"] + inputs["kept_cut_names"]
                          for line in (p + name for p in R01_PREFIXES)},
            "edit_name_ko": display.tr(edit_name),
            "feast_lines": {line: display.tr(projection.project(line)) for line in inputs["feast_lines"]},
            "feast_members": {line: display.tr(line.split(" · ")[2]) for line in inputs["feast_lines"]},
            "feast_cuts": [projection.project("普") + "通", projection.project("无") + "首"],
            "confirmation": {
                "title": catalog.render("settings.page.build_settings_page.update_card"),
                "text": i18n_ko_texts.ko_text("ko.updates.official_installer.text", catalog),
                "detail": i18n_ko_texts.ko_text("ko.updates.official_installer.detail", catalog),
                "proceed": i18n_ko_texts.ko_text("ko.updates.official_installer.proceed", catalog),
                "cancel": catalog.render("common.cancel"), "default": catalog.render("common.cancel")},
        }
        # Fix round 2.
        from PySide6.QtGui import QPainter

        expected = ko["expected"]
        # A name's display forms: its term-pass form and, when the name is a catalog line of its own (恶魔之血：伤害提升
        # is a registered rule-target line), the catalog's Korean.
        # Fix round 5 (J01): the names of the line that are kept-Chinese texts (identity TERMS keys); a name only
        # inside a longer one of the line is not counted on its own (_line_names).
        expected["buff_lines"] = {
            line: {"single": display.tr(projection.project(line)), "projected": projection.project(line),
                   "tr": display.tr(line),
                   "names": {name: sorted({display.tr(name), display.tr(projection.project(name))})
                             for name in _line_names(line, inputs["buff_groups"])},
                   "kept": sorted(name for name in _line_names(line, inputs["buff_groups"])
                                  if data.TERMS.get(name) == name)}
            for line in buff_lines}
        user_values = {}
        for key, line in zip(USER_TEMPLATES, user_lines):
            user_values[line] = {"kind": "user-value", "tr": display.tr(line),
                                 "catalog": catalog.render(key, **{field: USER_HANGUL for field in base.parameters[key]})}
        for name, line in zip(R01_NAMES, again_lines):
            user_values[line] = {"kind": "projected-again", "tr": display.tr(line), "name_ko": display.tr(name)}
        draw_text = display._original(QPainter, "drawText")
        for line, want in user_values.items():
            want.update(display=display._display(line), single=display.tr(projection.project(line)))
            want["painted"] = _painted(want["display"], draw_text)
        expected["user_value_lines"] = user_values
        expected["kept_in_line"] = {"name_ko": display.tr(characters[0]["zh"]),
                                    "single": display.tr(projection.project(observed["kept_in_line"]["line"]))}
        glossary = json.loads(GLOSSARY.read_text(encoding="utf-8"))["terms"] if GLOSSARY.is_file() else {}
        expected["round2_names"] = {
            "terms": {key: data.TERMS.get(key) for key in ROUND2_NAMES},
            "single": {key: display.tr(projection.project(key)) for key in observed["round2_names"]},
            "desc_title": display.desc(ROUND2_TITLE),
            "glossary": {key: (glossary.get(key) or {}).get("ko") for key in ROUND2_NAMES}}
        # Fix round 3.  V3-M02: each line name by name, computed here from the names alone (not by the guard).
        expected["rule_lines"] = _name_by_name(display, projection, rule_rows)
        expected["rule_names"] = {"feast": catalog.render(FEAST_RULE), "demon": catalog.render(DEMON_RULE),
                                  "rishi": catalog.render(RISHI_RULE, **RISHI_VALUES), "terms": {
                                      key: data.TERMS.get(key) for key in ("恶魔之血", base.messages[FEAST_RULE])}}
        # D-rules as amended: the awakening and breakthrough lines and the catalog templates as the pack renders them.
        expected["awakening_lines"] = {line: {"single": display.tr(projection.project(line)),
                                              "terms": data.TERMS.get(line)} for line in inputs["awakening_lines"]}
        expected["awakening_templates"] = {base.messages[key].format(**values): catalog.render(key, **values)
                                           for key, values in AWAKENING_TEMPLATES.items()}
        # D-src as amended: the raw level hints of the picked skill and of the skill-tab row, their DESC Korean and
        # provenance (rule global-desc(-renamed) with 'skill_label' = a label or template nanoka lacks).
        provenance = json.loads(PROVENANCE.read_text(encoding="utf-8"))["desc"]

        def hint_text(text):
            key = _norm(text) if isinstance(text, str) and text.strip() else None
            row = (provenance.get(key) or {}) if key else {}
            korean = i18n_desc.DESC.get(key) if key else None
            plain = " ".join(re.sub(r"<[^>]+>", "", korean or text or "").replace("</>", "").split())
            return {"zh": text, "desc": korean, "rule": row.get("rule"), "skill_label": "skill_label" in row,
                    "terms": data.TERMS.get(key) if key else None,
                    "plain_shown": display.tr(projection.project(plain)) if plain else plain}

        pick = inputs["skill_page"]
        expected["skill_page"] = {"record": [
            {"ordinal": ordinal, "label": hint_text(label), "value": hint_text(value)}
            for ordinal, label, value in connection.execute(
                "SELECT ordinal, description_zh, value_description_zh FROM gameplay_ability_level_hint "
                "WHERE ability_id = ? ORDER BY ordinal", (pick["ability"],))]}
        if pick.get("tab"):
            label, value = connection.execute(
                "SELECT description_zh, value_description_zh FROM gameplay_ability_level_hint "
                "WHERE ability_id = ? AND ordinal = ?", (pick["tab"]["ability"], pick["tab"]["ordinal"])).fetchone()
            expected["skill_page"]["tab"] = {"label": hint_text(label), "value": hint_text(value)}
        # Fix round 4.  K02: the Zankou lines name by name (as V3-M02), each name as the chain shows it, TERMS of the
        # base names; the change summaries as the chain shows them.
        expected["runtime_labels"] = {
            "lines": _name_by_name(display, projection, zankou_rows),
            "names": {name: {"shown": display.tr(projection.project(name)),
                             "base": data.TERMS.get(name.split("（", 1)[0]),
                             "terms": {word: data.TERMS.get(word) for word in ZANKOU_FORMS}} for name in zankou_names},
            "change_summary": [display.tr(projection.project(row["text"]))
                               for row in observed["runtime_labels"]["change_summary"]],
            "suffix_terms": {suffix: data.TERMS.get(suffix[1:-1]) for suffix in BREAKTHROUGH_SUFFIXES}}
        # Fix round 5.  J04: the pack's own lines with those parentheses (the suffix lines, the battle-report awakening
        # labels); CS: each change summary as the pack's lines of its parts joined with ' · ' (CHANGE_SUMMARY_PROFILES).
        runtime = expected["runtime_labels"]
        runtime["suffix_lines"] = {text: catalog.render(key) for key, text in sorted(base.messages.items())
                                   if text in BREAKTHROUGH_SUFFIXES}
        runtime["pack_awakening_labels"] = {
            text: catalog.render(key) for key, text in sorted(base.messages.items())
            if key.startswith("auto.services.battle_report.") and PACK_AWAKENING_LABEL.fullmatch(text)}
        runtime["summary_base"] = {name: base.messages.get(key) for name, (key, _values, _text) in
                                   CHANGE_SUMMARY_PARTS.items()}
        parts = {name: catalog.render(key, **values) for name, (key, values, _text) in CHANGE_SUMMARY_PARTS.items()
                 if name != "fork"}
        fork_key, fork_values, _fork_text = CHANGE_SUMMARY_PARTS["fork"]
        # Fix round 6 (K01): an arc level without a suffix renders the pack's arc line with an empty suffix.
        runtime["change_summary_pack"] = [" · ".join((
            f"Lv.80{runtime['suffix_lines'].get(character_suffix, '')}", parts["awakening"],
            parts["like_on" if liked else "like_off"],
            catalog.render(fork_key, **{**fork_values, "level": str(fork_level or 1),
                                        "suffix": runtime["suffix_lines"].get(fork_suffix, "")}),
            parts["skills"], parts["equipment"]))
            for _stage, _fork_stage, liked, character_suffix, fork_suffix, fork_level in CHANGE_SUMMARY_PROFILES]
        runtime["change_summary_tooltip"] = catalog.render(CHANGE_SUMMARY_TOOLTIP)
        runtime["change_summary_again"] = [projection.project(row["text"])
                                           for row in observed["runtime_labels"]["change_summary"]]
        # K03: the raw level hints of every K03 ability, their DESC Korean, provenance and TERMS; the decisions.
        decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))
        expected["k03_records"] = {ability: [
            {"ordinal": ordinal, "label": hint_text(label), "value": hint_text(value)}
            for ordinal, label, value in connection.execute(
                "SELECT ordinal, description_zh, value_description_zh FROM gameplay_ability_level_hint "
                "WHERE ability_id = ? ORDER BY ordinal", (ability,))] for ability in inputs["k03_abilities"]}
        expected["k03_decisions"] = {
            "composed": {text: entry["ko"] for text, entry in decisions["desc_composed"]["texts"].items()},
            "withdrawn": {text: entry["ko"] for text, entry in decisions["desc_withdrawn"]["texts"].items()}}
        # Fix round 5, J02b: the raw level hints of the J02b abilities (as K03's), the label's TERMS, DESC and
        # provenance, and the suit buff's catalog line.
        expected["round5_records"] = {ability: [
            {"ordinal": ordinal, "label": hint_text(label), "value": hint_text(value)}
            for ordinal, label, value in connection.execute(
                "SELECT ordinal, description_zh, value_description_zh FROM gameplay_ability_level_hint "
                "WHERE ability_id = ? ORDER BY ordinal", (ability,))] for ability in inputs["j02b_abilities"]}
        expected["j02b"] = {"terms": data.TERMS.get(J02B_LABEL), "desc": i18n_desc.DESC.get(J02B_LABEL),
                            "tr": display.tr(J02B_LABEL), "terms_name_apart": (provenance.get(J02B_LABEL) or {}).get(
                                "terms_name_apart"), "suit_line": projection.project(J02B_SUIT)}
        # Fix round 6.  K02: each battle-event type line as the chain shows it (upstream's projection with the guard,
        # then the term pass) and its projection; 未知分类 neither a registered line nor a TERMS name.
        from src.ui.common.enum_text import ui_enum_text

        event_lines = observed["round6_event_types"]["lines"]
        marks = observed["round6_marks"]
        expected["round6"] = {
            "event_types": {line: {"single": display.tr(projection.project(line)),
                                   "projected": projection.project(line)} for line in event_lines},
            "unknown_classification": {"terms": data.TERMS.get(UNKNOWN_CLASSIFICATION),
                                       "registered": UNKNOWN_CLASSIFICATION in projection._keys},
            # K03: the pack's progress messages; each environment name as the chain shows it and the period label of
            # each outer-realm config shown in Korean, '(' and ')' half-width after a word (J04: ' (').
            "progress": {message: ui_enum_text(catalog, message) for message in PROGRESS_MESSAGES},
            "environment": {name: display.tr(projection.project(name)) for name in marks["environment"]},
            "environment_read_back": {name: projection.project(name) for name in marks["environment"]},
            "periods": {label: "{} ({})".format(display.tr(label.split("（", 1)[0]), label.split("（", 1)[1][:-1])
                        for _config, label in marks["periods"] if "（" in label},
            "ident_counter": display.tr(projection.project(marks["ident_counter"][0])),
            "code_location": catalog.render(CODE_LOCATION, location=MARKED_PATH),
            # K04: the fork line composed from the pack's lines of the share service's parts.
            "share_fork_pack": "Lv.80{} · {}1{}".format(*(catalog.render(key) for key in SHARE_FORK_KEYS)),
            # K06: the label's DESC, provenance, the 'label word' decision and TERMS of the word; the raw level hints
            # of the abilities carrying a label-word label (as K03's).
            "k06": {"desc": i18n_desc.DESC.get(K06_LABEL), "terms": data.TERMS.get(K06_LABEL),
                    "provenance": provenance.get(K06_LABEL),
                    "decision": decisions["old_renderings"]["names"].get(K06_WORD[0]),
                    "word_terms": data.TERMS.get(K06_WORD[0]), "tr": display.tr(K06_LABEL)},
            "records": {ability: [
                {"ordinal": ordinal, "label": hint_text(label), "value": hint_text(value)}
                for ordinal, label, value in connection.execute(
                    "SELECT ordinal, description_zh, value_description_zh FROM gameplay_ability_level_hint "
                    "WHERE ability_id = ? ORDER BY ordinal", (ability,))]
                for ability in inputs["label_word_abilities"]},
        }
        ko["expand_query"] = {kind: i18n_search.expand_query(query)
                              for kind, query in characters[0]["queries"].items()}
        ko["sweep"] = _sweep(display, projection)
        ko["pack_consistency"] = (_pack_consistency(display)
                                  if all(path.is_file() for path in (GLOSSARY, KEEP_CHINESE, ALIGNMENT_FIXES))
                                  else {"skipped": "l10n-240 data files missing"})
        ko["pack_notation"] = pack_notation(base.messages, json.loads(PACK.read_text(encoding="utf-8"))["messages"])
    return {"meta": {"locale": locale, "tree": "overlay" if src_root == OVERLAY else "pristine",
                     "active": active, "seconds": round(time.perf_counter() - started, 1),
                     "app_block": block_lines},
            "inputs": inputs, "observed": observed, "timings": timings, "ko": ko}


def _child_main(argv: list[str]) -> int:
    args = dict(zip(argv[::2], argv[1::2]))
    sys.stdout.reconfigure(encoding="utf-8")
    inputs = json.loads(Path(args["--inputs"]).read_text(encoding="utf-8")) if "--inputs" in args else None
    result = _scenario(args["--scenario"], Path(args["--src-root"]), inputs,
                       Path(args["--png"]) if "--png" in args else None)
    Path(args["--out"]).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("SCENARIO DONE")
    return 0


# ════════════════════════════════════════════════════════════════════════════ parent: runs the children ═══


def _pristine_tree(target: Path) -> Path:
    """The base src tree (commit a681cd9 = the modules the official 2.4.0 exe freezes), via read-only git archive."""
    blob = subprocess.run(["git", "-C", str(OVERLAY), "archive", "--format=zip", BASE_COMMIT, "src"],
                          capture_output=True, check=True, timeout=300).stdout
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        archive.extractall(target)
    return target


def run_child(locale: str, src_root: Path, work: Path, tag: str, inputs: dict | None = None,
              png: Path | None = None) -> dict:
    out = work / f"{tag}.json"
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--scenario", locale, "--src-root", str(src_root),
               "--out", str(out)]
    if inputs is not None:
        source = work / f"{tag}.inputs.json"
        source.write_text(json.dumps(inputs, ensure_ascii=False), encoding="utf-8")
        command += ["--inputs", str(source)]
    if png is not None:
        command += ["--png", str(png)]
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", NTE_TESTING="1", PYTHONIOENCODING="utf-8")
    completed = subprocess.run(command, cwd=str(work), env=env, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=1800)
    if completed.returncode != 0 or not out.is_file():
        raise AssertionError(f"scenario {tag} failed (exit {completed.returncode}):\n"
                             f"{completed.stdout[-4000:]}\n{completed.stderr[-6000:]}")
    return json.loads(out.read_text(encoding="utf-8"))


_RESULTS: dict[str, dict] = {}
_WORK: dict[str, Path] = {}


def _work_dir() -> Path:
    if "dir" not in _WORK:
        _WORK["dir"] = Path(tempfile.mkdtemp(prefix="ko_e2e_runs_"))
    return _WORK["dir"]


def scenario(tag: str) -> dict:
    """Runs (once per process) ko (overlay), zh (overlay) and zh-pristine (base tree) scenarios."""
    if tag in _RESULTS:
        return _RESULTS[tag]
    work = _work_dir()
    if tag == "ko":
        _RESULTS[tag] = run_child(KO, OVERLAY, work, "ko", png=work / "share_ko.png")
    elif tag == "zh":
        _RESULTS[tag] = run_child(ZH, OVERLAY, work, "zh", inputs=scenario("ko")["inputs"])
    elif tag == "zh-pristine":
        root = _pristine_tree(work / "pristine")
        _RESULTS[tag] = run_child(ZH, root, work, "zh-pristine", inputs=scenario("ko")["inputs"])
    return _RESULTS[tag]


def tearDownModule():
    if "dir" in _WORK:
        shutil.rmtree(_WORK.pop("dir"), ignore_errors=True)
    _RESULTS.clear()


def _missing_inputs() -> list[str]:
    return [str(path.relative_to(WORK)) for path in REQUIRED_INPUTS if not path.is_file()]


def _zh_catalog_messages() -> dict[str, str]:
    path = OFFICIAL_INTERNAL / "assets" / "locales" / "zh-CN.json"
    return json.loads(path.read_text(encoding="utf-8"))["messages"]


# ═══════════════════════════════════════════════════════════════════════════════════════════════ tests ═══


class DataContractTests(unittest.TestCase):
    """The generated data modules against the contract every consumer (display, search, share) relies on."""

    @classmethod
    def setUpClass(cls):
        if str(OVERLAY) not in sys.path:
            sys.path.insert(0, str(OVERLAY))
        from src import i18n_data_ko, i18n_desc

        cls.data, cls.desc = i18n_data_ko, i18n_desc

    def test_versions_are_one_generator_run(self):
        self.assertIsInstance(self.data.VERSION, str)
        self.assertTrue(self.data.VERSION)
        self.assertEqual(self.data.VERSION, self.desc.VERSION, "TERMS and DESC come from different generator runs")

    def test_terms_contract(self):
        terms, categories = self.data.TERMS, self.data.CATEGORIES
        self.assertIsInstance(terms, dict)
        self.assertGreater(len(terms), 1000)
        for key, value in terms.items():
            self.assertIsInstance(key, str)
            self.assertIsInstance(value, str)
            self.assertTrue(key and value, key)
            self.assertTrue(CJK.search(key), f"TERMS key without Chinese: {key!r}")
        self.assertEqual(set(categories), set(terms), "CATEGORIES must categorise exactly the TERMS keys")
        self.assertTrue(all(isinstance(value, str) and value for value in categories.values()))

    def test_exact_only_and_strict_keys(self):
        terms = self.data.TERMS
        exact, strict = self.data.EXACT_ONLY, self.data.STRICT_KEYS
        self.assertIsInstance(exact, frozenset)
        self.assertIsInstance(strict, frozenset)
        self.assertLessEqual(exact, terms.keys())
        self.assertLessEqual(strict, exact)
        self.assertEqual({key for key in terms if len(key) == 1} - exact, set(), "every single-character key is EXACT_ONLY")

    def test_desc_contract(self):
        table = self.desc.DESC
        self.assertGreater(len(table), 1000)
        for key, value in table.items():
            self.assertIsInstance(key, str)
            self.assertIsInstance(value, str)
            self.assertEqual(key, _norm(key), "DESC keys are LF-normalised and stripped")
            self.assertNotIn("\r", value)
            self.assertTrue(value.strip(), key)

    def test_ko_texts_carry_the_guard_templates(self):
        from src import i18n_ko_texts
        from src.integrations.components import game_folder_guard as guard

        report = OVERLAY / "reports" / "protection_new_texts.json"
        korean = ({item["key"]: item["ko"] for item in json.loads(report.read_text(encoding="utf-8"))["new_texts"]}
                  if report.is_file() else {})
        for key, chinese in (guard.TEXT_DEPLOY_REFUSED, guard.TEXT_KEPT, guard.TEXT_UPGRADE_FOREIGN):
            with self.subTest(key=key):
                self.assertEqual(i18n_ko_texts.TEXTS[key][0], chinese, "guard and i18n_ko_texts disagree")
                self.assertIn("{files}", i18n_ko_texts.TEXTS[key][1])
                if key in korean:
                    self.assertEqual(i18n_ko_texts.TEXTS[key][1], korean[key])

    def test_new_modules_are_import_light(self):
        """stdlib (+ PySide6 for the display layer) at import time; src modules only lazily."""
        allowed_pyside = {"src.i18n_display"}
        code = (
            "import sys, json, importlib; sys.path.insert(0, sys.argv[1]); name = sys.argv[2]; "
            "before = set(sys.modules); importlib.import_module(name); "
            "new = sorted(m for m in set(sys.modules) - before); "
            "print(json.dumps({'src': [m for m in new if m == 'src' or m.startswith('src.')], "
            "'pyside': any(m.startswith('PySide6') for m in new), "
            "'third_party': sorted({m.split('.')[0] for m in new} & {'loguru', 'PIL', 'pypinyin', 'numpy', 'pydantic', 'psutil', 'cv2'})}))"
        )
        modules = ("src.i18n_display", "src.i18n_search", "src.i18n_ko_texts", "src.i18n_data_ko", "src.i18n_desc",
                   "src.integrations.components.game_folder_guard",
                   "src.integrations.components.known_component_hashes")
        for name in modules:
            with self.subTest(module=name):
                completed = subprocess.run([sys.executable, "-B", "-c", code, str(OVERLAY), name], capture_output=True,
                                           text=True, encoding="utf-8", timeout=120, cwd=tempfile.gettempdir())
                self.assertEqual(completed.returncode, 0, completed.stderr)
                loaded = json.loads(completed.stdout.strip().splitlines()[-1])
                parents = {".".join(name.split(".")[:i]) for i in range(1, name.count(".") + 2)}
                self.assertEqual(set(loaded["src"]) - parents, set(), f"{name} imports src modules eagerly")
                self.assertEqual(loaded["third_party"], [])
                if name not in allowed_pyside:
                    self.assertFalse(loaded["pyside"], f"{name} imports PySide6")


@unittest.skipIf(_missing_inputs(), f"inputs missing: {_missing_inputs()}")
class KoreanEndToEndTests(unittest.TestCase):
    """ko-KR, overlay tree: one child process from the installer's marker to the share image."""

    @classmethod
    def setUpClass(cls):
        cls.result = scenario("ko")
        cls.observed, cls.ko, cls.inputs = cls.result["observed"], cls.result["ko"], cls.result["inputs"]

    def test_marker_selects_korean_and_the_app_block_installs_ko_before_upstream(self):
        startup = self.observed["startup"]
        self.assertEqual(startup, {"catalog_locale": KO, "preferences": {"locale": KO}, "marker_left": False})
        self.assertTrue(self.result["meta"]["active"])
        block = "\n".join(self.result["meta"]["app_block"])
        self.assertLess(block.index("_ko_install_display(self.text_catalog.locale)"), block.index("set_display_catalog("))
        report = self.ko["install_report"]
        self.assertEqual({k: v for k, v in report.items() if v.startswith("failed")}, {}, report)
        self.assertEqual(report.get("target.projection_guard"), "ok")
        self.assertTrue(self.ko["upstream_wraps_ko_setText"], "upstream projection must wrap the KO setText hook")
        self.assertIn("PySide6.QtWidgets.QLabel.setText", self.observed["qt_attributes_changed_by_app_block"])
        self.assertEqual(self.ko["data_versions"]["terms_version"], self.ko["data_versions"]["desc_version"])

    def test_catalog_lines_are_projected_by_the_pack(self):
        self.assertEqual(len(self.inputs["catalog_lines"]), 2, "fixture: common.cancel and a line with a game term")
        for line in self.inputs["catalog_lines"]:
            with self.subTest(line=line):
                projected = self.ko["expected"]["catalog_render"][line]
                self.assertNotEqual(projected, line)
                widget = self.observed["widgets"][line]
                self.assertEqual(widget["label"][1], self.ko["expected"]["catalog_shown"][line])
                self.assertFalse(CJK.search(widget["label"][1]), widget)
                # The KO hook received upstream's projected line: getters read back that line (as in KO 2.3.1).
                self.assertEqual(widget["label"][0], projected)
                self.assertEqual(widget["button"], widget["label"])

    def test_game_names_are_korean_on_screen_and_chinese_in_getters(self):
        for entry in self.inputs["characters"]:
            name = entry["zh"]
            with self.subTest(name=name):
                widget = self.observed["widgets"][name]
                korean = self.ko["expected"]["terms"][name]
                self.assertEqual(widget["label"], [name, korean])
                self.assertEqual(widget["button"], [name, korean])
        items = self.observed["combo"]["items"]
        self.assertEqual(items, [[entry["zh"], self.ko["expected"]["terms"][entry["zh"]]] for entry in self.inputs["characters"]])

    def test_whole_game_texts_are_not_cut_by_catalog_templates(self):
        samples = self.inputs["guard_samples"]
        self.assertTrue(samples, "no TERMS key matches a catalog template (fixture)")
        for key in samples:
            with self.subTest(key=key):
                widget = self.observed["widgets"][key]
                korean = self.ko["expected"]["terms"][key]
                self.assertEqual(widget["project"], key, "projection must leave a whole game text alone")
                self.assertEqual(widget["label"], [key, korean])
                self.assertFalse(CJK.search(widget["label"][1]))

    def test_r01_names_after_a_projected_prefix_render_whole_on_real_widgets(self):
        """R01: upstream projects the line once; the KO hook adds only the term pass, so no name is re-cut: each name
        is shown whole, as the term pass writes it inside a line (its TERMS name).  Fix round 5 (J01): 全队攻击提升
        keeps the Chinese as a whole and is shown exactly as stored after the translated prefix."""
        kept = self.inputs["kept_cut_names"]
        self.assertEqual(kept, list(R01_KEPT), "J01: the review's names kept Chinese as a whole")
        self.assertLessEqual(set(R01_NAMES) - set(kept), set(self.inputs["cut_names"]),
                             "the review's other 12 names are checked")
        observed, expected = self.observed["cut_lines"], self.ko["expected"]["cut_lines"]
        self.assertEqual(set(observed), set(expected))
        self.assertEqual(len(observed), (len(self.inputs["cut_names"]) + len(kept)) * len(R01_PREFIXES))
        for line, seen in observed.items():
            want = expected[line]
            with self.subTest(line=line):
                if want["name"] in kept:
                    self.assertEqual(want["name_ko"], want["name"], "an identity TERMS key")
                    self.assertTrue(want["single"].endswith(want["name"]), "shown exactly as stored")
                    self.assertEqual(CJK_RUN.findall(want["single"]), [want["name"]], "only the kept text is Chinese")
                    self.assertIsNone(HANGUL.search(want["name"]))
                else:
                    self.assertIn(want["name_ko"], want["single"], "the name is shown whole")
                    self.assertIsNone(CJK.search(want["single"]), want["single"])
                self.assertEqual(seen["shown"], {surface: want["single"] for surface in seen["shown"]})
                self.assertEqual(seen["read_back"], [want["projected"], want["projected"]])

    def test_r03_edited_prefilled_names_read_back_chinese(self):
        """R03: after the user types, the name KO substituted goes back to Chinese; what the user typed stays."""
        name, korean = self.inputs["edit_name"], self.ko["expected"]["edit_name_ko"]
        self.assertNotEqual(name, korean)
        edits = self.observed["edits"]
        self.assertEqual(edits["QLineEdit"], {"read_back_before_edit": name, "shown": f"{korean} 2",
                                              "read_back": f"{name} 2"})
        self.assertEqual(edits["QPlainTextEdit"], {"shown": f"{korean}\n{korean}!", "read_back": f"{name}\n{name}!"})
        self.assertEqual(edits["target_vitals"], {"shown": korean, "saved": name, "shown_after_edit": f"{korean} 2",
                                                  "saved_after_edit": f"{name} 2", "saves": 2})

    def test_feast_candidate_lines_keep_their_difficulty_word(self):
        """Integration TODO 'A通': two adjacent placeholders no longer split 普通 (or the boss name 无首铁驭)."""
        lines = self.observed["feast_lines"]
        self.assertGreaterEqual(len(lines), 100)
        self.assertTrue(any(" · 普通 " in line for line in lines), "fixture: normal-difficulty lines")
        cuts = self.ko["expected"]["feast_cuts"]
        self.assertIn("通", cuts[0])
        for line, (shown, read_back, projected) in lines.items():
            with self.subTest(line=line):
                self.assertEqual(shown, self.ko["expected"]["feast_lines"][line])
                for cut in cuts:
                    self.assertNotIn(cut, shown)
                self.assertIn(self.ko["expected"]["feast_members"][line], shown)
                self.assertEqual(read_back, projected)

    def test_round2_battle_report_buff_lines_keep_every_name_whole(self):
        """V2-N02: no template takes the end of a buff name ('{damage_type}提升' on 'Buff：伤害提升'); every surface
        shows tr(project(line)), each name whole, and only the kept-Chinese texts stay Chinese (round 3: 恶魔之血 =
        악마의 피 is a TERMS name, so 'Buff：恶魔之血：伤害提升' shows the catalog's 악마의 피: 피해 증가).  Fix round 5:
        全队攻击提升 is such a kept text (J01), shown exactly as stored; the 森林萤火之心 suit buff shows its catalog
        line whole in each of its lines (J02b: 치명 피해 상승, never cut for the label wording)."""
        observed, expected = self.observed["buff_lines"], self.ko["expected"]["buff_lines"]
        self.assertLessEqual(set(N02_LINES), set(observed), "fixture: the battle-report code builds the verifier's lines")
        self.assertEqual(set(observed), set(expected))
        # Per group: the 'Buff：…' label, the names line and the hit explanation's sources line.
        self.assertEqual(len(observed), 3 * len(self.inputs["buff_groups"]))
        kept = self.inputs["buff_groups"][-1][0]
        self.assertTrue(any(kept in line for line in observed), "fixture: a kept-Chinese text joined into buff lines")
        kept_names = set()
        for line, seen in observed.items():
            want = expected[line]
            with self.subTest(line=line):
                self.assertEqual(seen["shown"], {surface: want["single"] for surface in seen["shown"]})
                self.assertEqual(seen["read_back"], [want["projected"], want["projected"]])
                for name, forms in want["names"].items():
                    self.assertTrue([form for form in forms if form in want["single"]],
                                    f"{name} is shown whole as one of {forms}")
                allowed = set(CJK_RUN.findall(kept)) if kept in line else set()  # the kept text, shown as stored
                for name in want["kept"]:  # fix round 5 (J01): a kept-Chinese name inside the line, as stored
                    self.assertIn(name, want["single"])
                    allowed |= set(CJK_RUN.findall(name))
                kept_names.update(want["kept"])
                self.assertLessEqual(set(CJK_RUN.findall(want["single"])), allowed, want["single"])
        self.assertLessEqual(set(R01_KEPT), kept_names, "J01: 全队攻击提升 is a kept-Chinese name of the buff lines")
        demon = self.ko["expected"]["rule_names"]
        self.assertEqual(demon["terms"]["恶魔之血"], "악마의 피")
        for line in N02_LINES:
            with self.subTest(verifier_line=line):
                self.assertEqual(expected[line]["projected"], line, "no catalog template cuts the line")
                self.assertEqual(expected[line]["single"], expected[line]["tr"])
                self.assertNotIn("伤害", expected[line]["single"])
        self.assertEqual(expected[N02_LINES[1]]["single"], "Buff: " + demon["demon"])

    def test_round2_user_values_and_projected_lines_on_ko_only_surfaces(self):
        """V2-N03: the surfaces only the KO layer hooks show tr(project(text)) for every text, as an upstream-wrapped
        label does: a Chinese template line with a user's Hangul value shows the catalog's Korean, and a line upstream
        already projected keeps its game name whole when it is handed over again."""
        observed, expected = self.observed["user_value_lines"], self.ko["expected"]["user_value_lines"]
        self.assertEqual(set(observed), set(expected))
        self.assertEqual(collections.Counter(want["kind"] for want in expected.values()),
                         {"user-value": len(USER_TEMPLATES), "projected-again": 3})
        for line, want in expected.items():
            seen = observed[line]
            shown = want["single"]
            with self.subTest(line=line):
                self.assertEqual(want["display"], shown, "_display is tr(project(text))")
                self.assertEqual(seen["shown"], {"QLabel.setText": shown, "QListWidget.addItem": shown,
                                                 "QStringListModel": shown,
                                                 "WarehouseInventoryModel.data": f"Type\n{shown}\nx"})
                self.assertEqual(seen["painted"], want["painted"], "QPainter.drawText paints the same text")
                self.assertEqual(seen["list_item_read_back"], line, "the list item reads back the caller's line")
                if want["kind"] == "user-value":
                    self.assertEqual(shown, want["catalog"], "the catalog's Korean around the user's value")
                    self.assertNotEqual(want["tr"], shown, "fixture: the term pass alone shows something else")
                    self.assertIn(USER_HANGUL, shown)
                    self.assertIsNone(CJK.search(shown), shown)
                else:
                    self.assertIn(want["name_ko"], shown, "the game name of a projected line stays whole")
                    self.assertEqual(shown, want["tr"])

    def test_round2_exe_text_inside_a_line_keeps_its_punctuation(self):
        """V2-N06: an Exe (1074) text inside a longer line is shown exactly as stored, its own '，'/'。' included; the
        names and the line's own punctuation are translated; an edited field reads back the received line."""
        seen, want = self.observed["kept_in_line"], self.ko["expected"]["kept_in_line"]
        name, exe, korean = self.inputs["characters"][0]["zh"], self.inputs["exe_text"], want["name_ko"]
        self.assertRegex(exe, "[，。、；：]", "fixture: the Exe text has Chinese punctuation")
        self.assertNotEqual(korean, name)
        self.assertEqual(seen["line"], f"{name}：{exe}，{name}。")
        self.assertEqual(seen["label"][1], f"{korean}: {exe}, {korean}.")
        self.assertEqual(seen["label"][1], want["single"])
        self.assertEqual(seen["edit_before"], [f"{korean}: {exe}", f"{name}：{exe}"])
        self.assertEqual(seen["edit_after"], [f"{korean}: {exe} 2", f"{name}：{exe} 2"])

    def test_round2_names_a_user_typed_match_across_their_spaces(self):
        """V2-N04: a text without CJK (a name the user typed) is one field, so squashed and initial-consonant queries
        cross its spaces, in a SearchableComboBox and through match_pinyin; a game text keeps R05's fields: a query
        bridging two stat names matches only with the space typed."""
        seen = self.observed["user_text_search"]
        for query, index in USER_QUERIES.items():
            with self.subTest(query=query):
                self.assertEqual(seen["typed_enter"][query], [index, USER_NAMES[index], f"item{index}"])
                for position, name in enumerate(USER_NAMES):
                    self.assertEqual(seen["match_pinyin"][f"{name}|{query}"], position == index, name)
        game = self.inputs["game_fields"]
        self.assertFalse(seen["match_pinyin"][f"{game['text']}|{game['bridge']}"], game)
        self.assertTrue(seen["match_pinyin"][f"{game['text']}|{game['spaced']}"], game)

    def test_round2_skill_titles_give_the_names(self):
        """Game data, fix round 2: 归巢 = 귀소 and 重拳出击！ = 강펀치! (skill titles), not the profile-section and
        voice-line wordings (둥지, 파워풀 펀치!); glossary_240 and the DB title agree."""
        want, seen = self.ko["expected"]["round2_names"], self.observed["round2_names"]
        self.assertEqual(want["terms"], ROUND2_NAMES)
        for key, korean in ROUND2_NAMES.items():
            with self.subTest(name=key):
                self.assertEqual(seen[key], [key, korean])
        for key in ("普通攻击：归巢", ROUND2_TITLE):
            with self.subTest(text=key):
                self.assertEqual(seen[key][1], want["single"][key])
        self.assertIn(ROUND2_NAMES["归巢"], seen["普通攻击：归巢"][1])
        self.assertEqual(want["desc_title"], "<Title>일반 공격: 강펀치!</>")
        self.assertIn(ROUND2_NAMES["重拳出击！"], seen[ROUND2_TITLE][1])
        self.assertEqual(want["glossary"]["重拳出击！"], ROUND2_NAMES["重拳出击！"])
        for old in OUTRANKED.values():
            self.assertNotIn(old, json.dumps(seen, ensure_ascii=False))

    def test_round3_joined_rule_names_show_name_by_name(self):
        """V3-M02 (display guard rule 5): a battle-report line joining analysis-rule names with '、' ('Buff：…', the hit
        explanation's '출처: …', the joined label) shows every name as the catalog does, joined with ', ', on a label,
        a combo box, a list, an inspection-table cell and its tooltip; only a kept-Chinese text stays Chinese.  The
        review's names read 폭식의 연회: 팀원 공격력 and 악마의 피: 피해 증가 (TERMS names too since the game data's round 3);
        休息日 (a name holding '、' itself) and the rule lines the term pass alone leaves half Chinese need rule 5."""
        observed, expected = self.observed["rule_lines"], self.ko["expected"]["rule_lines"]
        names = self.ko["expected"]["rule_names"]
        groups = self.inputs["rule_groups"]
        self.assertEqual(set(observed), set(expected))
        self.assertEqual(len(expected), 3 * len(groups))
        kept = self.inputs["buff_groups"][-1][0]
        needs_rule5 = 0
        for line, want in expected.items():
            seen = observed[line]
            with self.subTest(line=line):
                self.assertEqual(seen["shown"], {surface: want["single"] for surface in seen["shown"]})
                self.assertEqual(seen["read_back"], [want["projected"], want["projected"]])
                self.assertEqual(want["single"].split("\n")[-1], want["name_by_name"], "name by name, joined with ', '")
                allowed = set(CJK_RUN.findall(kept)) if kept in want["names"] else set()
                self.assertLessEqual(set(CJK_RUN.findall(want["single"])), allowed, want["single"])
                if kept in want["names"]:
                    self.assertIn(kept, want["single"], "the kept text is shown exactly as stored")
                needs_rule5 += bool(set(CJK_RUN.findall(want["term_pass"])) - allowed)
        self.assertGreaterEqual(needs_rule5, 6, "fixture: lines the term pass alone leaves half Chinese")
        feast, rishi, demon = groups[0][0], groups[1][0], groups[3][1]
        self.assertEqual(names["terms"], {"恶魔之血": "악마의 피", feast: names["feast"]})
        self.assertEqual(expected["Buff：" + feast]["single"], "Buff: " + names["feast"])
        self.assertEqual(expected["Buff：" + rishi]["single"], "Buff: " + names["rishi"])
        self.assertIn(NAME_SEPARATOR, rishi, "fixture: the 休息日 rule name holds '、' itself")
        self.assertEqual(expected[f"Buff：{feast}{NAME_SEPARATOR}{demon}"]["single"],
                         f"Buff: {names['feast']}{NAME_JOIN}{names['demon']}")

    def test_round3_share_badge_reads_lv_n(self):
        """Share decision: under ko-KR the loadout image's awakening badge reads 'Lv.3' for the share service's '3觉',
        drawn whole (MiSans, no fallback run) at the badge's centre; no 觉 is drawn anywhere, the credit still is."""
        for render in (self.observed["share"], self.observed["exe_level"]["share_fallback"]):
            with self.subTest(slot=len(render["texts"])):
                self.assertEqual(render["badge"], [[AWAKENING_BADGE_KO, "MiSans-Bold.ttf"]])
                self.assertFalse([text for text in render["texts"] if "觉" in text])
                self.assertTrue(render["credit_drawn"])
                self.assertEqual(render["missing_count"], 0)

    def test_round3_skill_level_labels_take_the_global_wording_on_the_skill_pages(self):
        """D-src as amended on 2026-12-01 ("Global 번역 사용"): the skill level-hint labels and value templates nanoka
        lacks show their Global 2.3.7 wording.  The static catalog's record of the playable skill with the most of them
        (every level hint: '说明' and value template, as the page's field widgets draw them) shows DESC's Korean for
        every hint, read through the real DAO; the character page's skill tab shows a multiplier row whose Global
        template is filled with the level's values; nothing on either page stays Chinese."""
        page, want, pick = self.observed["skill_page"], self.ko["expected"]["skill_page"], self.inputs["skill_page"]
        record = page["record"]["hints"]
        self.assertEqual(len(record), len(want["record"]))
        from_global = 0
        for seen, hint in zip(record, want["record"]):
            for field, part in (("说明", "label"), ("value_description_zh", "value")):
                text = hint[part]
                if not text["zh"]:
                    continue
                with self.subTest(ordinal=hint["ordinal"], field=field):
                    if text["desc"] is not None:
                        self.assertEqual(seen[field]["value"], text["desc"], "the DAO hands the page DESC's Korean")
                        self.assertEqual(seen[field]["shown"], text["desc"])
                    self.assertIsNone(CJK.search(seen[field]["shown"]), seen[field]["shown"])
                    if text["skill_label"] and str(text["rule"]).startswith("global"):
                        from_global += 1
                        self.assertIsNotNone(text["desc"])
        self.assertEqual(from_global, pick["global_texts"])
        self.assertGreaterEqual(from_global, 10, "fixture: a skill with many Global labels")
        # The skill tab: the picked row, its Global template filled with numbers; no row shows Chinese.
        self.assertIsNotNone(pick["tab"], "fixture: a skill-tab row with a Global label or template")
        tab, row_want = page["tab"], want["tab"]
        self.assertTrue(any(row_want[part]["skill_label"] and str(row_want[part]["rule"]).startswith("global")
                            for part in ("label", "value")), row_want)
        label = row_want["label"]["plain_shown"]
        template = row_want["value"]["plain_shown"] or "{0}%"  # upstream's fallback template
        pattern = "".join(r"(?:[\d.,]+|—)" if re.fullmatch(r"\{\d+\}", part) else re.escape(part)
                          for part in re.split(r"(\{\d+\})", template) if part)
        rows = tab[pick["tab"]["ability"]]
        matches = [row for row in rows if row["label"][1].startswith(label) and re.fullmatch(pattern, row["value"][1])]
        self.assertTrue(matches, (label, template, rows))
        for ability, card_rows in tab.items():
            for row in card_rows:
                with self.subTest(ability=ability, row=row["label"][0]):
                    self.assertIsNone(CJK.search(row["label"][1] + row["value"][1]), row)

    def test_round3_awakening_and_breakthrough_lines_follow_nanokas_notation(self):
        """D-rules as amended on 2026-12-01 ("각성으로 바꿔 줘"): every catalog line that is one of the awakening or
        breakthrough terms, two catalog templates naming a breakthrough stage and an awakening count, and the TERMS
        names of that family show nanoka's notation on a label (觉醒 = 각성, 一觉/觉醒一 = Lv.1 각성, 零觉 = Lv.0 각성,
        三觉共鸣 = Lv.3 각성 공명, 突破 = 돌파, 等级突破 = 레벨 돌파); none shows a withdrawn rendering."""
        seen, want = self.observed["awakening_lines"], self.ko["expected"]["awakening_lines"]
        templates = self.ko["expected"]["awakening_templates"]
        self.assertEqual(set(seen), set(self.inputs["awakening_lines"]))
        self.assertGreaterEqual(len([line for line in seen if line in AWAKENING_DECIDED]), 15)
        self.assertEqual(set(templates) - set(seen), set())
        for line, (_read_back, shown) in seen.items():
            with self.subTest(line=line):
                self.assertEqual(shown, want[line]["single"])
                self.assertEqual(withdrawn_notation(line, shown), [])
                self.assertIsNone(CJK.search(shown), shown)
                if line in AWAKENING_DECIDED:
                    self.assertEqual(shown, AWAKENING_DECIDED[line])
                if want[line]["terms"] is not None:
                    self.assertEqual(want[line]["terms"], AWAKENING_DECIDED[line], "TERMS follow the notation")
                if line in templates:
                    self.assertEqual(shown, templates[line], "the pack's line with the values")
        self.assertEqual(sorted(templates.values()), ["Lv.80 · 돌파 6 · 각성 3", "돌파 3 해금"])

    def test_round4_zankou_form_buff_lines_show_nanokas_awakening_levels(self):
        """K02: Zankou's form-buff names as the real BattleZankouFormBuffService builds them ('狩（觉醒一）',
        '惑（零觉）' ...; no catalog line matches them whole) and the battle-report lines built from them (the names
        line, 'Buff：…', the hit explanation's '출처: …'; once joined with 伤害提升) show, on a label, a combo box, a list,
        an inspection-table cell and its tooltip, the official names with nanoka's level words (觉醒一 = Lv.1 각성,
        零觉 = Lv.0 각성; TERMS since fix round 4), name by name: no Chinese is left, no withdrawn rendering shows.
        Fix round 5 (J04): the parentheses show half-width with the space the ko-KR pack writes before an explanation
        ('사냥 (Lv.1 각성)', as its battle-report awakening labels: 华彩乐章（觉醒五） = '카덴차 악장 (Lv.5 각성)')."""
        runtime, want = self.observed["runtime_labels"], self.ko["expected"]["runtime_labels"]
        names = runtime["zankou_names"]
        self.assertEqual(sorted(names), sorted(f"{base}（{form}）" for base in ("狩", "惑") for form in ZANKOU_FORMS))
        pack_labels = want["pack_awakening_labels"]
        self.assertGreaterEqual(len(pack_labels), 10, "fixture: the pack's battle-report awakening labels")
        for text, korean in pack_labels.items():
            with self.subTest(pack_line=text):
                level = PACK_AWAKENING_LABEL.fullmatch(text).group(1)
                self.assertTrue(korean.endswith(f" ({AWAKENING_DECIDED[level]})"), korean)
        for name in names:
            form = name[name.index("（") + 1:-1]
            with self.subTest(name=name):
                self.assertEqual(ZANKOU_FORMS[form], AWAKENING_DECIDED[form])
                self.assertEqual(want["names"][name]["terms"], ZANKOU_FORMS, "TERMS 觉醒一 / 零觉 as decided")
                self.assertTrue(want["names"][name]["base"] and not CJK.search(want["names"][name]["base"]))
                self.assertEqual(want["names"][name]["shown"], f"{want['names'][name]['base']} ({ZANKOU_FORMS[form]})")
        observed, expected = runtime["lines"], want["lines"]
        self.assertEqual(set(observed), set(expected))
        self.assertEqual(len(expected), 3 * (len(names) + 1))
        for line, row in expected.items():
            seen = observed[line]
            with self.subTest(line=line):
                self.assertEqual(seen["shown"], {surface: row["single"] for surface in seen["shown"]})
                self.assertEqual(seen["read_back"], [row["projected"], row["projected"]])
                self.assertEqual(row["single"].split("\n")[-1], row["name_by_name"], "name by name, joined with ', '")
                self.assertIsNone(CJK.search(row["single"]), row["single"])
                self.assertEqual(withdrawn_notation(line, row["single"]), [])
                for name in row["names"]:
                    if name in want["names"]:
                        self.assertIn(want["names"][name]["shown"], row["single"])

    def test_round4_change_summary_shows_the_breakthrough_states(self):
        """K02, battle editor: the change summary the real marginal-page method sets on a label shows the character's
        and the arc's breakthrough state as 돌파 전 / 돌파 후 / 돌파 미상 (TERMS 突破前 / 突破后 / 突破未知, one for each
        突破 suffix of the received line), the awakening count as the pack's Lv.N 각성; no 突破 or 觉 is left and no
        withdrawn rendering shows.  Fix round 5: the parentheses show half-width as the pack writes its suffix lines,
        without a space after the level ('Lv.80(돌파 전)', J04), and every other part reads in Korean as the pack writes
        it alone (CS, display guard rule 6: 호감도 10 / 호감도 10 미적용, 아크 Lv.60(돌파 미상)/재련1, 스킬 10/10/10): no
        Chinese is left (CHANGE_SUMMARY_LEFT is empty) and the line is the pack's lines joined with ' · '.  Fix round 6
        (K01): the same for the profiles whose arc level has no suffix (아크 Lv.1/재련1, 아크 Lv.9/재련1)."""
        rows = self.observed["runtime_labels"]["change_summary"]
        want = self.ko["expected"]["runtime_labels"]
        self.assertEqual(want["suffix_terms"], {suffix: korean[1:-1] for suffix, korean in BREAKTHROUGH_SUFFIXES.items()})
        self.assertEqual(want["suffix_lines"], BREAKTHROUGH_SUFFIXES, "J04: the pack's suffix lines, half-width")
        self.assertEqual(want["summary_base"], {name: text for name, (_key, _values, text) in CHANGE_SUMMARY_PARTS.items()},
                         "fixture: the catalog lines of the parts the page writes")
        self.assertEqual(len(rows), len(CHANGE_SUMMARY_PROFILES))
        suffixes = set()
        for row, shown, composed in zip(rows, want["change_summary"], want["change_summary_pack"]):
            with self.subTest(summary=row["text"]):
                self.assertEqual(row["shown"], shown)
                for suffix, korean in BREAKTHROUGH_SUFFIXES.items():
                    self.assertEqual(row["text"].count(suffix), shown.count(korean), suffix)
                    if suffix in row["text"]:
                        suffixes.add(suffix)
                self.assertNotIn("突破", shown)
                self.assertNotIn("觉", shown)
                self.assertIn("Lv.3 각성", shown)
                self.assertEqual(withdrawn_notation(row["text"], shown), [])
                self.assertLessEqual(set(CJK_RUN.findall(shown)), CHANGE_SUMMARY_LEFT, shown)
                self.assertEqual(shown, composed, "CS: the pack's lines of the parts joined with ' · '")
        self.assertEqual(suffixes, set(BREAKTHROUGH_SUFFIXES), "fixture: every breakthrough state")

    def test_round4_k03_labels_show_as_decided_on_the_skill_records(self):
        """K03 (coordinator decision of 2026-12-01) on the static catalog's skill records (every level hint's label and
        value template as the page's field widgets draw them, read through the real DAO): the four labels nanoka,
        Global 2.3.7 and KO 2.3.1 all lack show their composition of official nanoka words exactly as decided;
        「泛音列」传导倍率提升 shows the Global wording with the official name refreshed, not the withdrawn
        composition; 「音域」传导伤害提升 and 攻击提升持续时间 keep the Chinese as a whole, and since fix round 5 so does
        全队攻击提升 (coordinator ruling J01: the round-4 terms decision that showed it as 팀 전체 공격력 증가 is
        withdrawn); no other hint of these records shows Chinese."""
        decisions = self.ko["expected"]["k03_decisions"]
        self.assertEqual(decisions["composed"], K03_COMPOSED, "data/game_ko/decisions.json desc_composed")
        self.assertLessEqual(set(K03_GLOBAL) | set(K03_KEPT), set(decisions["withdrawn"]))
        records, want = self.observed["k03_records"], self.ko["expected"]["k03_records"]
        self.assertEqual(sorted(records), sorted(self.inputs["k03_abilities"]))
        self.assertGreaterEqual(len(records), 3, "fixture: the Akane skill and ultimate and the Raven ultimate")
        found = collections.defaultdict(set)
        for ability, record in records.items():
            with self.subTest(ability=ability):
                self.assertEqual(len(record["hints"]), len(want[ability]), "every level hint is on the record")
            for seen, hint in zip(record["hints"], want[ability]):
                for field, part in (("说明", "label"), ("value_description_zh", "value")):
                    text = hint[part]
                    if not text["zh"]:
                        continue
                    zh, value, shown = _norm(text["zh"]), seen[field]["value"], seen[field]["shown"]
                    with self.subTest(ability=ability, ordinal=hint["ordinal"], field=field):
                        if zh in K03_COMPOSED:
                            found["composed"].add(zh)
                            self.assertEqual((text["desc"], text["rule"]), (K03_COMPOSED[zh], "nanoka-composed"))
                            self.assertEqual(value, K03_COMPOSED[zh], "the DAO hands the page DESC's Korean")
                            self.assertEqual(shown, K03_COMPOSED[zh])
                        elif zh in K03_GLOBAL:
                            found["global"].add(zh)
                            self.assertEqual((text["desc"], text["rule"]), (K03_GLOBAL[zh], "global-desc-renamed"))
                            self.assertTrue(text["skill_label"])
                            self.assertEqual(shown, K03_GLOBAL[zh])
                            self.assertNotEqual(shown, decisions["withdrawn"][zh], "not the withdrawn composition")
                        elif zh in K03_KEPT:
                            found["kept"].add(zh)
                            self.assertEqual((text["desc"], text["terms"]), (None, zh), "an identity TERMS key")
                            self.assertEqual(shown, text["zh"], "kept Chinese as a whole, exactly as stored")
                            self.assertIsNone(HANGUL.search(shown))
                        else:
                            self.assertIsNone(CJK.search(shown), shown)
        self.assertEqual(found["composed"], set(K03_COMPOSED))
        self.assertEqual(found["global"], set(K03_GLOBAL))
        self.assertEqual(found["kept"], set(K03_KEPT))

    def test_round5_crit_damage_label_keeps_the_global_wording(self):
        """J02b (coordinator ruling, fix round 5) on the static catalog's skill record of GA_Nanally_Skill (every level
        hint read through the real DAO and drawn by the page's field widgets): the level-hint label 暴击伤害提升 shows
        the Global 2.3.7 / KO 2.3.1 wording 치명 피해 증가 (DESC, rule global-desc; the label is exempt from the
        terms-consistent replacement) and no hint shows Chinese.  The TERMS stat name 치명 피해 상승 stays for every
        other path: each battle-report line of the 森林萤火之心 suit buff (its names line, 'Buff：…' and the hit
        explanation's '출처:' line) and each R01 line shows it, never the label wording, and no template cuts the
        suit's name for it."""
        want = self.ko["expected"]
        j02b = want["j02b"]
        self.assertEqual(self.inputs["j02b_labels"], [J02B_LABEL], "provenance: the one label worded apart from TERMS")
        self.assertEqual((j02b["terms"], j02b["desc"], j02b["tr"]), (J02B_TERMS, J02B_WORDING, J02B_WORDING))
        self.assertEqual(j02b["terms_name_apart"]["value"], J02B_TERMS)
        records, expected = self.observed["round5_records"], want["round5_records"]
        self.assertEqual(sorted(records), sorted(self.inputs["j02b_abilities"]))
        found = []
        for ability, record in records.items():
            with self.subTest(ability=ability):
                self.assertEqual(len(record["hints"]), len(expected[ability]), "every level hint is on the record")
            for seen, hint in zip(record["hints"], expected[ability]):
                for field, part in (("说明", "label"), ("value_description_zh", "value")):
                    text = hint[part]
                    if not text["zh"]:
                        continue
                    shown = seen[field]["shown"]
                    with self.subTest(ability=ability, ordinal=hint["ordinal"], field=field):
                        self.assertIsNone(CJK.search(shown), shown)
                        if _norm(text["zh"]) == J02B_LABEL:
                            found.append((ability, hint["ordinal"], field))
                            self.assertEqual((text["desc"], text["rule"], text["terms"]),
                                             (J02B_WORDING, "global-desc", J02B_TERMS))
                            self.assertEqual(seen[field]["value"], J02B_WORDING, "the DAO hands the page DESC's Korean")
                            self.assertEqual(shown, J02B_WORDING)
        self.assertIn((*J02B_RECORD, "说明"), found)
        # Every other path: the TERMS stat name.
        suit_lines = {line: row for line, row in want["buff_lines"].items() if J02B_SUIT in line}
        self.assertEqual(len(suit_lines), 3, "fixture: the suit buff's names, 'Buff：' and '출처:' lines")
        self.assertTrue(HANGUL.search(j02b["suit_line"]) and J02B_TERMS in j02b["suit_line"], j02b["suit_line"])
        for line, row in suit_lines.items():
            with self.subTest(line=line):
                self.assertIn(j02b["suit_line"], row["single"], "the suit's catalog line, whole")
                self.assertNotIn(J02B_WORDING, row["single"])
                self.assertTrue(J02B_SUIT in row["projected"] or j02b["suit_line"] in row["projected"],
                                f"no template cut the name: {row['projected']}")
        r01 = [row for row in want["cut_lines"].values() if row["name"] == J02B_LABEL]
        self.assertEqual(len(r01), len(R01_PREFIXES))
        for row in r01:
            with self.subTest(r01=row["single"]):
                self.assertEqual(row["name_ko"], J02B_TERMS)
                self.assertIn(J02B_TERMS, row["single"])
                self.assertNotIn(J02B_WORDING, row["single"])

    def test_round6_change_summary_reads_korean_for_every_arc_level(self):
        """K01 (coordinator ruling, fix round 6): the battle editor's change summary reads entirely in Korean also for
        an arc at level 1-9, which has no breakthrough suffix ('弧盘 Lv.1/精1' went to another template and kept 精),
        and for a profile without an arc level (Lv.1): the arc part is the pack's arc line with an empty suffix ('아크
        Lv.1/재련1', '아크 Lv.9/재련1'); the tooltip shows the pack's '현재 후보:' and the summary, without Chinese;
        the summary read back projects to itself (K02)."""
        rows = self.observed["runtime_labels"]["change_summary"]
        want = self.ko["expected"]["runtime_labels"]
        tooltip = want["change_summary_tooltip"]
        self.assertTrue(tooltip and not CJK.search(tooltip), tooltip)
        self.assertEqual(len(rows), len(CHANGE_SUMMARY_PROFILES))
        self.assertEqual(sorted(profile[5] or 1 for profile in CHANGE_SUMMARY_PROFILES if not profile[4]), [1, 1, 9],
                         "fixture: arcs at level 1 and 9 and one without a level, none with a suffix")
        for row, composed, again, profile in zip(rows, want["change_summary_pack"], want["change_summary_again"],
                                                 CHANGE_SUMMARY_PROFILES):
            with self.subTest(profile=profile):
                self.assertEqual(row["shown"], composed)
                self.assertIsNone(CJK.search(row["shown"]), row["shown"])
                self.assertEqual(row["tooltip_shown"], f"<qt>{tooltip}{composed}</qt>")
                self.assertIsNone(CJK.search(row["tooltip_shown"]), row["tooltip_shown"])
                self.assertEqual(again, row["text"], "the read-back projects to itself")
                if not profile[4]:
                    self.assertEqual(row["shown"].split(" · ")[3], f"아크 Lv.{profile[5] or 1}/재련1")

    def test_round6_battle_event_type_lines_project_once_on_every_widget(self):
        """K02 (coordinator ruling, fix round 6): every line render_battle_event_type writes projects once,
        project(project(x)) == project(x), and shows the same on a QLabel, a QTableWidgetItem and upstream's
        ElidedTextLabel and TextActionButton (which project the caption again), also when each is set again from its own
        text(); the hit log's type column, filled page by page by the real BattleAnalysisLogMixin._render_log, shows the
        same and reads back the projection, also when a cell is set again from its text().  No line shows Chinese but
        the classification 未知分类, which neither the pack nor TERMS translates."""
        group, want = self.observed["round6_event_types"], self.ko["expected"]["round6"]
        lines, log = group["lines"], group["hit_log"]
        self.assertGreaterEqual(sum(" · " in line for line in lines), 1000, "fixture: the joined event-type lines")
        self.assertEqual(set(log), set(lines), "a hit for every line")
        self.assertEqual(group["pages"], math.ceil(len(lines) / HIT_LOG_PAGE_SIZE))
        self.assertGreater(group["pages"], 1, "fixture: the log pages through")
        self.assertEqual(want["unknown_classification"], {"terms": None, "registered": False})
        unknown = 0
        for line, seen in lines.items():
            row = want["event_types"][line]
            with self.subTest(line=line):
                once, twice = seen["project"]
                self.assertEqual(once, row["projected"])
                self.assertEqual(twice, once, "project(project(x)) == project(x)")
                self.assertEqual(seen["shown"], [row["single"]] * 8, "QLabel, item, ElidedTextLabel, TextActionButton")
                self.assertEqual(seen["read_back"][:2], [once, once])
                self.assertEqual(log[line], [once, row["single"], row["single"]], "the hit log's type column")
                self.assertIsNone(CJK.search(row["single"].replace(UNKNOWN_CLASSIFICATION, "")), row["single"])
                unknown += UNKNOWN_CLASSIFICATION in row["single"]
        self.assertTrue(unknown, "fixture: the empty and custom classifications")

    def test_round6_runtime_parentheses_show_half_width_while_paths_and_fields_keep_their_marks(self):
        """K03 (coordinator ruling, fix round 6): the Korean lines the runtime code builds with full-width marks show
        them half-width with the pack's spacing also where the term pass changes nothing, through their real code: the
        analysis progress ('… (3/10)' after the pack's message), the marginal gains ('+12,345 (+5.00%)'), the
        duration metric ('12.3s (15.0s)'), every battle-analysis environment name of the 2.4.0 outer-realm rotations
        (the period label '… (11-13—11-27)' between ' · ') and the identification counter (' (1/3)'); each getter
        reads back what it did before, the full-width marks included.  A path keeps its marks to the end of its line
        (in the catalog's '코드 위치: {location}' and after a Korean label with '：'), and an editable field keeps the
        marks of the text it was set with or a user typed."""
        marks, want = self.observed["round6_marks"], self.ko["expected"]["round6"]
        self.assertEqual(len(marks["progress"]), 2 * len(PROGRESS_MESSAGES))
        for message, _percent, text, shown in marks["progress"]:
            korean = want["progress"][message]
            with self.subTest(progress=message):
                self.assertTrue(HANGUL.search(korean) and not CJK.search(korean), "fixture: the pack's message")
                self.assertEqual(text, f"{korean}（3/10）")
                self.assertEqual(shown, f"{korean} (3/10)")
        for gain, percent, text, shown in marks["gains"]:
            with self.subTest(gain=gain):
                self.assertEqual(text, f"{gain:+,.0f}（{percent:+.2f}%）")
                self.assertEqual(shown, f"{gain:+,.0f} ({percent:+.2f}%)")
        self.assertEqual(marks["duration"], ["12.3s（15.0s）", "12.3s (15.0s)"])
        periods = want["periods"]
        self.assertEqual(len(periods), 2, "fixture: the two outer-realm rotations the catalog offers")
        self.assertGreaterEqual(len(marks["environment"]), 4)
        for name, (text, shown) in marks["environment"].items():
            with self.subTest(environment=name):
                self.assertEqual(shown, want["environment"][name])
                self.assertEqual(text, want["environment_read_back"][name])
                self.assertIn("（", text, "the getter keeps the full-width marks")
                self.assertTrue(HANGUL.search(shown), shown)
                self.assertIsNone(MARKS.search(shown), shown)
                self.assertTrue(any(f" · {period} · " in shown for period in periods.values()), shown)
        for period in periods.values():
            self.assertTrue(any(f" · {period} · " in shown for _text, shown in marks["environment"].values()), period)
        text, shown = marks["ident_counter"]
        self.assertEqual(shown, want["ident_counter"])
        self.assertIn("（1/3）", text)
        self.assertIn(" (1/3)", shown)
        self.assertIsNone(MARKS.search(shown), shown)
        (location, location_text, location_shown), (saved, saved_text, saved_shown) = marks["paths"]
        self.assertEqual(location, want["code_location"])
        self.assertTrue(location.endswith(MARKED_PATH) and HANGUL.search(location.replace(MARKED_PATH, "")))
        self.assertEqual([location_text, location_shown], [location, location])
        self.assertEqual(saved_text, saved)
        self.assertEqual(saved_shown, f"저장 위치: {MARKED_PATH}")
        self.assertEqual(marks["typed"], {"QLineEdit.setText": [f"{TYPED_TEXT} 2"] * 2,
                                          "QLineEdit typed": [TYPED_TEXT] * 2,
                                          "QPlainTextEdit.setPlainText": [f"{TYPED_TEXT} 2"] * 2,
                                          "QPlainTextEdit typed": [TYPED_TEXT] * 2})

    def test_round6_share_fork_line_shows_the_packs_refinement(self):
        """K04 (coordinator ruling, fix round 6): the share image's fork line, built by the real loadout share service
        without a catalog ('Lv.80 · 模板 · 精炼 1 · 配置') and drawn as the share dialog draws it, shows the pack's
        equipment.share.fork.refinement and the number: 'Lv.80 · 템플릿 · 재련 1 · 설정' (the line's runs joined),
        without Chinese, every glyph in its font."""
        share, want = self.observed["round6_share"], self.ko["expected"]["round6"]
        zh = _zh_catalog_messages()
        template, refinement, account = (zh[key] for key in SHARE_FORK_KEYS)
        self.assertEqual(share["line"], f"Lv.80{template} · {refinement}1{account}", "fixture: the service's line")
        self.assertEqual(want["share_fork_pack"], SHARE_FORK_KO)
        self.assertEqual(share["drawn"], [SHARE_FORK_KO])
        self.assertIsNone(CJK.search(share["drawn"][0]), share["drawn"])
        self.assertEqual(share["missing_count"], 0, share["missing_glyphs"])

    def test_round6_label_word_shows_on_the_skill_record(self):
        """K06 (coordinator ruling, fix round 6): 伤害提升 = 피해 증가 is a recorded nanoka label word
        (data/game_ko/decisions.json old_renderings, nanoka record 'label word': character/1039.json
        abilities[2].param_rows[12].label), so the level-hint label 「致约清算」伤害提升至 shows 「계약 청산」 피해 증가 후
        수치, not Global's 「계약 청산」 피해 상승 후 수치, on GA_Kuhara_UltraSkill's static-catalog record (read through
        the real DAO and drawn by the page's field widgets); each label refreshed with a label word shows its DESC."""
        want = self.ko["expected"]["round6"]
        k06 = want["k06"]
        word, korean, path = K06_WORD
        self.assertIn(K06_LABEL, self.inputs["label_word_labels"])
        self.assertEqual(k06["provenance"]["label_words"],
                         {word: {"kind": "label word", "ko": korean, "paths": [path]}})
        self.assertEqual(k06["provenance"]["rule"], "global-desc-renamed")
        self.assertEqual((k06["decision"]["nanoka"], k06["decision"]["ko"]), ({"kind": "label word", "paths": [path]},
                                                                              korean))
        self.assertIn("피해 상승", k06["decision"]["old"], "Global's wording of the word")
        self.assertEqual(k06["word_terms"], korean)
        self.assertEqual((k06["desc"], k06["tr"]), (K06_WORDING, K06_WORDING))
        records, expected = self.observed["round6_records"], want["records"]
        self.assertEqual(sorted(records), sorted(self.inputs["label_word_abilities"]))
        found = []
        for ability, record in records.items():
            with self.subTest(ability=ability):
                self.assertEqual(len(record["hints"]), len(expected[ability]), "every level hint is on the record")
            for seen, hint in zip(record["hints"], expected[ability]):
                for field, part in (("说明", "label"), ("value_description_zh", "value")):
                    text = hint[part]
                    if not text["zh"]:
                        continue
                    shown = seen[field]["shown"]
                    with self.subTest(ability=ability, ordinal=hint["ordinal"], field=field):
                        self.assertNotIn(K06_GLOBAL, shown)
                        if _norm(text["zh"]) in self.inputs["label_word_labels"]:
                            found.append((ability, hint["ordinal"], field, shown))
                            self.assertEqual(seen[field]["value"], text["desc"], "the DAO hands the page DESC's Korean")
                            self.assertEqual(shown, text["desc"])
                            self.assertIsNone(CJK.search(shown), shown)
        self.assertIn((*K06_RECORD, "说明", K06_WORDING), found)

    def test_r02_korean_catalog_search_is_about_as_fast_as_a_chinese_one(self):
        """R02: Korean queries of the global static-catalog search; timings are kept in the scenario result."""
        timings = self.result["timings"]["catalog_search"]
        baseline = timings[CATALOG_BASELINE]["page_1"]
        bound = max(1.0, 2.5 * baseline)  # before round 1: up to 4.2 s against 0.24-0.26 s
        results = self.observed["catalog_korean_search"]
        for query in CATALOG_QUERIES:
            with self.subTest(query=query):
                self.assertLess(timings[query]["page_1"], bound, timings)
                self.assertLess(timings[query]["page_2"], bound, timings)
                self.assertGreater(results[query]["total"], 0)
                self.assertTrue(results[query]["page_1"])

    def test_protection_messages_are_korean_line_by_line(self):
        messages = self.inputs["protection_messages"]
        self.assertEqual(len(messages), 4)
        for message in messages:
            with self.subTest(message=message.split("\n")[0][:24]):
                getter, shown = self.observed["widgets"][message]["label"]
                self.assertIsNone(CJK.search(shown), shown)
                self.assertTrue(HANGUL.search(shown))
                self.assertEqual(len(shown.split("\n")), len(message.split("\n")))
                for name in self.inputs["protection_files"]:
                    if name in message:
                        self.assertIn(name, shown, "file names are shown as given")

    def test_raw_desc_text_is_shown_in_korean(self):
        text = self.inputs["desc_text"]
        widget = self.observed["widgets"][text]
        self.assertEqual(widget["label"][0], text)
        self.assertEqual(widget["label"][1], self.ko["expected"]["tr"][text])
        self.assertTrue(HANGUL.search(widget["label"][1]))

    def test_desc_through_the_real_reader_on_a_temp_copy(self):
        self.assertTrue(self.observed["static_db_is_temp_copy"])
        rows = {str(effect): [title, description] for effect, title, description in self.observed["desc_rows"]}
        expected = {str(effect): [title, description] for effect, title, description in self.ko["expected"]["desc_rows"]}
        self.assertTrue(rows)
        self.assertEqual(rows, expected)
        raw = self.observed["desc_raw_rows"]
        translated = [effect for effect, (_title, description) in rows.items() if description != raw[effect][1]]
        self.assertEqual(len(translated), self.ko["expected"]["desc_in_table"])
        self.assertGreater(len(translated), 0)
        for effect in translated:
            self.assertTrue(HANGUL.search(rows[effect][1]), rows[effect][1])

    def test_hangul_and_choseong_search(self):
        observed = self.observed
        names = [entry["zh"] for entry in self.inputs["characters"]]
        for entry in self.inputs["characters"]:
            for kind in ("ko_full", "ko_initials", "zh_part", "pinyin"):
                query = entry["queries"][kind]
                with self.subTest(name=entry["zh"], kind=kind):
                    self.assertTrue(observed["match_pinyin"][f"{entry['zh']}|{query}"])
        # Combo: a picked Korean completion selects its item; typed choseong / Korean / Chinese / pinyin + Enter too.
        self.assertEqual(observed["combo"]["completion_pick"], [1, names[1], "id1"])
        for kind, state in observed["combo"]["typed_enter"].items():
            with self.subTest(typed=kind):
                self.assertEqual(state, [2, names[2], "id2"])
        self.assertIn(self.ko["expected"]["terms"][names[1]], observed["combo"]["completions_after_korean_query"])
        # Warehouse filters (projected and legacy card filter).
        for kind in ("ko_full", "ko_initials", "zh_part"):
            with self.subTest(warehouse=kind):
                self.assertIn("core:1", observed["warehouse"]["filters"][kind]["projected"])
                self.assertIn("core:1", observed["warehouse"]["filters"][kind]["cards"])
        self.assertEqual(observed["warehouse"]["user_role_title"], names[0])
        self.assertIn(self.ko["expected"]["terms"][names[0]], observed["warehouse"]["display_role"])
        # Static catalog: the real SQL LIKE search finds the Chinese record for a Korean or choseong query.
        for kind in ("ko_full", "ko_initials", "zh_part"):
            with self.subTest(catalog=kind):
                titles = [item[2] for item in observed["catalog_search"][kind]["items"]]
                self.assertTrue(any(names[0] in title for title in titles), observed["catalog_search"][kind])
        self.assertIn(names[0], self.ko["expand_query"]["ko_full"])

    def test_korean_share_image_has_every_glyph(self):
        misans = OFFICIAL_INTERNAL / "assets" / "loadout_share" / "fonts" / "MiSans-Bold.ttf"
        malgun = Path(os.environ.get("WINDIR") or "C:/Windows") / "Fonts" / "malgunbd.ttf"
        if misans.is_file() and malgun.is_file():  # sanity of the cmap reader used below
            self.assertFalse(any(0xAC00 <= point <= 0xD7A3 for point in _cmap(str(misans))))
            self.assertIn(0x7684, _cmap(str(misans)))
            self.assertLessEqual(set(range(0xAC00, 0xD7A4)), _cmap(str(malgun)))
        share = self.observed["share"]
        self.assertEqual(share["missing_count"], 0, share["missing_glyphs"])
        self.assertTrue(share["credit_drawn"])
        self.assertGreater(sum(share["hangul_by_font"].values()), 20)
        self.assertTrue(all(font.lower().startswith("malgun") for font in share["hangul_by_font"]), share["hangul_by_font"])
        korean_role = self.ko["expected"]["terms"][self.inputs["characters"][0]["zh"]]
        self.assertTrue(any(korean_role in text for text in share["texts"]), "role name drawn in Korean")
        self.assertGreater(share["size"][0], 0)

    def test_the_ko_confirmation_is_korean(self):
        """Exe level under ko-KR: the official-update confirmation speaks Korean; cancel is the default."""
        events = self.observed["exe_level"]["updater"]["mirror_download"]["events"]
        self.assertEqual(events, [["confirmation", self.ko["expected"]["confirmation"]]])
        self.assertIsNone(CJK.search(json.dumps(events[0][1], ensure_ascii=False)))


@unittest.skipIf(_missing_inputs(), f"inputs missing: {_missing_inputs()}")
class GameDbSweepTests(unittest.TestCase):
    """Every display string of the 2.4.0 game DBs through the real chain (DAO DESC, projection, tr)."""

    @classmethod
    def setUpClass(cls):
        cls.sweep = scenario("ko")["ko"]["sweep"]

    def test_every_display_string_was_swept(self):
        self.assertGreater(self.sweep["display_strings"], 3000)

    def test_leftover_chinese_is_explained_by_the_todo_list(self):
        self.assertEqual(self.sweep["unexplained"], [], "leftover Chinese not explained by data/game_ko/todo.json")

    def test_exe_and_no_source_texts_are_shown_entirely_in_chinese(self):
        """D-desc: no Exe (1074) text or name, and no description without a Korean source, is half-translated."""
        expected, seen = self.sweep["kept_expected"], self.sweep["kept_seen"]
        self.assertGreater(expected.get("exe", 0), 0)
        self.assertGreater(expected.get("no_source", 0), 0)
        # Every kept description text is a DB string the sweep displays; Exe names may only occur inside titles.
        self.assertEqual(seen.get("exe"), expected["exe"])
        self.assertEqual(seen.get("no_source"), expected["no_source"])
        self.assertEqual(self.sweep["kept_violations"], [])
        self.assertGreater(self.sweep["kept_forms"], sum(expected.values()))
        self.assertEqual(self.sweep["kept_form_violations"], [])

    def test_skill_titles_replace_the_voice_line_and_profile_wordings(self):
        """Game data, fix round 2: no displayed game-DB string shows 둥지 for 归巢 or 파워풀 펀치! for 重拳出击！; where
        the name is translated it reads 귀소 / 강펀치! (a kept-Chinese skill text keeps the Chinese name, D-src)."""
        translated = collections.Counter()
        for row in self.sweep["outranked_rows"]:
            for key, old in OUTRANKED.items():
                if key not in row["text"]:
                    continue
                with self.subTest(text=row["text"][:40], path=row["path"], name=key):
                    self.assertNotIn(old, row["shown"])
                    if key not in row["shown"]:
                        self.assertIn(ROUND2_NAMES[key], row["shown"])
                        translated[key] += 1
        self.assertEqual(set(translated), set(OUTRANKED), "fixture: both names occur translated in the game DB")

    def test_no_withdrawn_awakening_notation_is_shown(self):
        """D-rules as amended on 2026-12-01 (nanoka's notation): no displayed game-DB string, on either path, shows a
        withdrawn rendering (돌파 for 觉醒, 돌파 효과 ①, 0돌파 / N돌파 / N각성, 레벨 돌파 for 突破), and every string shown
        without Chinese writes each 觉醒 of its source as 각성."""
        notation = self.sweep["notation"]  # string-paths whose source names an awakening or a breakthrough
        self.assertGreaterEqual(notation.get("awakening", 0), 15, notation)
        self.assertGreaterEqual(notation.get("breakthrough", 0), 30, notation)
        self.assertGreaterEqual(notation.get("shown in Korean", 0), 50, notation)
        self.assertEqual(self.sweep["withdrawn"], [])


@unittest.skipIf(_missing_inputs() or not all(path.is_file() for path in (GLOSSARY, KEEP_CHINESE, ALIGNMENT_FIXES)),
                 "inputs or l10n-240 data files missing")
class PackConsistencyTests(unittest.TestCase):
    """D-pack: the ko-KR pack shows the game data's Korean name wherever the term pass finds one in a catalog
    message; every other case is explained or listed in KNOWN_PACK_DIFFERENCES (reported to the pack owner)."""

    @classmethod
    def setUpClass(cls):
        cls.result = scenario("ko")["ko"]["pack_consistency"]

    def test_the_pack_uses_the_game_data_names(self):
        result = self.result
        self.assertGreater(result["pairs"], 5000)
        self.assertGreater(result["same"] / result["pairs"], 0.95, result["explained"])
        self.assertEqual(result["unexplained"], [], "catalog lines whose pack wording differs from TERMS")

    def test_the_known_differences_are_current(self):
        self.assertEqual(self.result["stale_known"], [], "KNOWN_PACK_DIFFERENCES entries that no longer occur")
        self.assertEqual({(row["key"], row["term"]) for row in self.result["known"]}, set(KNOWN_PACK_DIFFERENCES))

    def test_the_round1_differences_are_settled(self):
        """Fix round 2: five of the six lines reported after round 1 read the game data's wording; 总评分 is a line
        the pack reviewed and keeps (ko_alignment_fixes.json 'kept')."""
        self.assertEqual(self.result["round1"],
                         {f"{key} | {term}": outcome for (key, term), outcome in ROUND1_PACK_DIFFERENCES.items()})

    def test_the_pack_follows_nanokas_awakening_notation(self):
        """D-rules as amended on 2026-12-01: no ko-KR pack message shows a withdrawn rendering; every message whose
        Chinese names an awakening shows 각성 for each (一觉 = Lv.1 각성, 觉醒效果 = 각성 효과), every one with 突破
        shows 돌파 for each.  The awakening and breakthrough pairs of the D-pack check read the same (glossary_240 no
        longer accepts a withdrawn wording)."""
        notation = scenario("ko")["ko"]["pack_notation"]
        self.assertEqual(notation["withdrawn"], [])
        self.assertEqual(notation["awakening_short"], [])
        self.assertEqual(notation["breakthrough_short"], [])
        self.assertGreaterEqual(notation["awakening_messages"], 200)
        self.assertGreaterEqual(notation["breakthrough_messages"], 80)
        for row in self.result["explained_rows"]:
            with self.subTest(key=row["key"], term=row["term"]):
                self.assertEqual(withdrawn_notation(row["zh"], row["pack"] or ""), [])
                self.assertFalse(AWAKENING_SLOT_ZH.search(row["term"]) or "突破" in row["term"], row)


class NotationCheckTests(unittest.TestCase):
    """The withdrawn-notation check of this module sees the withdrawn rule and accepts nanoka's notation."""

    def test_withdrawn_renderings_are_found(self):
        for zh, ko in (("觉醒", "돌파"), ("突破", "레벨 돌파"), ("一觉", "돌파 효과 ①"), ("觉醒三", "돌파 효과 ③"),
                       ("零觉", "0돌파"), ("三觉共鸣", "3돌파 공명"), ("{0}觉", "{0}돌파"), ("觉醒效果", "돌파 효과"),
                       ("弧盘突破材料", "아크 레벨 돌파 재료"), ("觉醒 {awake}", "돌파 {awake}"), ("一觉", "1각성")):
            with self.subTest(zh=zh, ko=ko):
                self.assertTrue(withdrawn_notation(zh, ko))

    def test_nanokas_notation_passes(self):
        for zh, ko in [(zh, ko) for zh, ko in AWAKENING_DECIDED.items()] + [
                ("{0}觉", "Lv.{0} 각성"), ("破袭战术", "돌파 전술"), ("突破 {stage} 解锁", "돌파 {stage} 해금"),
                ("1–80 级面板（含临界等级突破前后）", "1–80레벨 패널 (임계 레벨 돌파 전후 포함)"),
                ("觉醒 {awake}", "각성 {awake}")]:
            with self.subTest(zh=zh, ko=ko):
                self.assertEqual(withdrawn_notation(zh, ko), [])


@unittest.skipIf(_missing_inputs(), f"inputs missing: {_missing_inputs()}")
class ChineseEndToEndTests(unittest.TestCase):
    """zh-CN (decision D-zh): the display and search layer is identical to the pristine base tree (round 3: the
    joined rule names, the awakening lines, the skill pages and the share badge '3觉' included); the exe-level KO
    behaviour (game-folder protection, no automatic update prompt plus the KO confirmation and the disabled reminder
    options of the update dialog, share-image glyph fallback) is the intended difference."""

    EXE_LEVEL = "exe_level"

    @classmethod
    def setUpClass(cls):
        try:
            subprocess.run(["git", "-C", str(OVERLAY), "cat-file", "-e", f"{BASE_COMMIT}^{{commit}}"], check=True,
                           capture_output=True, timeout=60)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise unittest.SkipTest(f"base commit {BASE_COMMIT} not readable with git: {exc}")
        cls.overlay = scenario("zh")
        cls.pristine = scenario("zh-pristine")
        cls.ours = cls.overlay["observed"][cls.EXE_LEVEL]
        cls.theirs = cls.pristine["observed"][cls.EXE_LEVEL]

    def test_nothing_is_installed(self):
        meta, observed = self.overlay["meta"], self.overlay["observed"]
        self.assertFalse(meta["active"])
        self.assertEqual(observed["startup"], {"catalog_locale": ZH, "preferences": {"locale": ZH}, "marker_left": False})
        self.assertEqual(observed["qt_attributes_changed_by_app_block"], [])
        self.assertTrue(observed["project_cached_is_upstream_lru"])
        self.assertEqual(observed["data_modules_loaded"], [])
        self.assertEqual(self.overlay["ko"], {})
        self.assertIn("_ko_install_display(self.text_catalog.locale)", "\n".join(meta["app_block"]))
        self.assertNotIn("_ko_install_display(self.text_catalog.locale)", "\n".join(self.pristine["meta"]["app_block"]))

    def test_every_display_and_search_observation_matches_the_pristine_tree(self):
        ours, theirs = self.overlay["observed"], self.pristine["observed"]
        self.assertEqual(sorted(ours), sorted(theirs))
        self.assertGreaterEqual(len(theirs), 33)  # 17 groups of round 1, 5 of fix round 2, 3 of round 3, 2 of round 4,
        # 1 of round 5, 4 of round 6, exe_level
        for key in sorted(set(theirs) - {self.EXE_LEVEL}):
            with self.subTest(observation=key):
                self.assertEqual(ours[key], theirs[key])

    def test_chinese_ui_shows_chinese_and_ignores_hangul_queries(self):
        observed = self.overlay["observed"]
        for text, widget in observed["widgets"].items():
            with self.subTest(text=text):
                self.assertEqual(widget["label"], [text, text])
                self.assertEqual(widget["project"], text)
        for entry in self.overlay["inputs"]["characters"]:
            with self.subTest(name=entry["zh"]):
                self.assertFalse(observed["match_pinyin"][f"{entry['zh']}|{entry['queries']['ko_full']}"])
                self.assertTrue(observed["match_pinyin"][f"{entry['zh']}|{entry['queries']['zh_part']}"])
        for line, seen in observed["cut_lines"].items():
            self.assertEqual(seen["shown"], {surface: line for surface in seen["shown"]})
        name = self.overlay["inputs"]["edit_name"]
        self.assertEqual(observed["edits"]["QLineEdit"]["read_back"], f"{name} 2")
        self.assertEqual(observed["edits"]["target_vitals"]["saved_after_edit"], f"{name} 2")
        # Fix round 2 groups: Chinese stays Chinese, a user's Hangul value is shown as given, nothing is cut.
        for line, seen in observed["buff_lines"].items():
            self.assertEqual(seen["shown"], {surface: line for surface in seen["shown"]})
        for line, seen in observed["user_value_lines"].items():
            self.assertEqual(seen["shown"], {"QLabel.setText": line, "QListWidget.addItem": line,
                                             "QStringListModel": line, "WarehouseInventoryModel.data": f"Type\n{line}\nx"})
        kept = observed["kept_in_line"]
        self.assertEqual(kept["label"], [kept["line"], kept["line"]])
        self.assertEqual(kept["edit_after"][0], kept["edit_after"][1])
        for key, label in observed["round2_names"].items():
            self.assertEqual(label, [key, key])
        self.assertFalse(observed["user_text_search"]["match_pinyin"][USER_NAMES[0] + "|고양이탐정"],
                         "no Korean matching under zh-CN (upstream's match_pinyin)")
        self.assertEqual(observed["share"]["missing_count"], self.pristine["observed"]["share"]["missing_count"])
        self.assertEqual(observed["share"]["png_sha256"], self.pristine["observed"]["share"]["png_sha256"])
        # Round 3 groups: joined rule names and awakening lines as given, upstream's badge, the skill pages Chinese.
        for line, seen in observed["rule_lines"].items():
            self.assertEqual(seen["shown"], {surface: line for surface in seen["shown"]})
        for line, label in observed["awakening_lines"].items():
            self.assertEqual(label, [line, line])
        self.assertEqual(observed["share"]["badge"], [[AWAKENING_VALUE, "MiSans-Bold.ttf"]])
        record = observed["skill_page"]["record"]["hints"]
        self.assertTrue(record, "fixture: the skill record lists its level hints")
        for fields in record:
            for field in ("说明", "value_description_zh"):
                if fields.get(field, {}).get("value"):
                    self.assertEqual(fields[field]["shown"], fields[field]["value"], "shown as stored")
        self.assertTrue(any(CJK.search(fields["说明"]["shown"]) for fields in record if fields.get("说明")))
        for rows in observed["skill_page"]["tab"].values():
            for row in rows:
                self.assertEqual(row["label"][0], row["label"][1])
                self.assertEqual(row["value"][0], row["value"][1])
        # Round 4 groups: Zankou's lines and the change summaries as given (觉醒一, 零觉, 突破前 ..., full-width
        # parentheses and 好感10 included: J04 and rule 6 are ko-KR only), the K03 labels as stored.
        runtime = observed["runtime_labels"]
        self.assertTrue(any("零觉" in line for line in runtime["lines"]) and any("觉醒一" in line for line in runtime["lines"]))
        for line, seen in runtime["lines"].items():
            self.assertEqual(seen["shown"], {surface: line for surface in seen["shown"]})
        zh = _zh_catalog_messages()
        for row in runtime["change_summary"]:
            self.assertEqual(row["shown"], row["text"])
            self.assertIn("（突破", row["text"])
            self.assertIn("好感10", row["text"])  # CS: under zh-CN the parts stay as the page builds them
            self.assertIn("精1", row["text"])
            self.assertEqual(row["tooltip_shown"], f"<qt>{zh[CHANGE_SUMMARY_TOOLTIP]}{row['text']}</qt>")
        self.assertEqual(sorted(row["text"].split(" · ")[3] for row in runtime["change_summary"]
                                if "Lv.60" not in row["text"]), ["弧盘 Lv.1/精1", "弧盘 Lv.1/精1", "弧盘 Lv.9/精1"])
        hints = [fields for record in observed["k03_records"].values() for fields in record["hints"]]
        for fields in hints:
            for field in ("说明", "value_description_zh"):
                if fields.get(field, {}).get("value"):
                    self.assertEqual(fields[field]["shown"], fields[field]["value"], "shown as stored")
        self.assertLessEqual({*K03_COMPOSED, *K03_GLOBAL, *K03_KEPT},
                             {_norm(fields["说明"]["shown"]) for fields in hints if fields.get("说明")})
        # Round 5 group: the J02b record (暴击伤害提升 among its labels) as stored.
        hints = [fields for record in observed["round5_records"].values() for fields in record["hints"]]
        for fields in hints:
            for field in ("说明", "value_description_zh"):
                if fields.get(field, {}).get("value"):
                    self.assertEqual(fields[field]["shown"], fields[field]["value"], "shown as stored")
        self.assertIn(J02B_LABEL, {_norm(fields["说明"]["shown"]) for fields in hints if fields.get("说明")})
        # Round 6 groups (K01-K04 and K06 are ko-KR only): the event-type lines on every widget and in the hit log,
        # the runtime lines with their full-width marks, the path lines, the typed text, the share image's fork line
        # ('精炼 1') and the label-word records as built and stored.
        events = observed["round6_event_types"]
        self.assertGreaterEqual(len(events["lines"]), 1000)
        for line, seen in events["lines"].items():
            self.assertEqual(seen, {"read_back": [line] * 4, "shown": [line] * 8, "project": [line, line]})
            self.assertEqual(events["hit_log"][line], [line] * 3)
        marks = observed["round6_marks"]
        for message, _percent, text, shown in marks["progress"]:
            self.assertEqual([text, shown], [f"{message}（3/10）"] * 2)
        for gain, percent, text, shown in marks["gains"]:
            self.assertEqual([text, shown], [f"{gain:+,.0f}（{percent:+.2f}%）"] * 2)
        self.assertEqual(marks["duration"], ["12.3s（15.0s）"] * 2)
        self.assertGreaterEqual(len(marks["environment"]), 4)
        for name, seen in marks["environment"].items():
            self.assertEqual(seen, [name, name])
            self.assertTrue(any(f" · {label} · " in name for _config, label in marks["periods"]), name)
        self.assertEqual(marks["ident_counter"][0], marks["ident_counter"][1])
        self.assertIn("（1/3）", marks["ident_counter"][1])
        for line, text, shown in marks["paths"]:
            self.assertEqual([text, shown], [line, line])
        self.assertEqual(marks["paths"][0][0], zh[CODE_LOCATION].format(location=MARKED_PATH))
        self.assertEqual(marks["typed"], {"QLineEdit.setText": [f"{TYPED_TEXT} 2"] * 2,
                                          "QLineEdit typed": [TYPED_TEXT] * 2,
                                          "QPlainTextEdit.setPlainText": [f"{TYPED_TEXT} 2"] * 2,
                                          "QPlainTextEdit typed": [TYPED_TEXT] * 2})
        share = observed["round6_share"]
        template, refinement, account = (zh[key] for key in SHARE_FORK_KEYS)
        self.assertEqual(share["drawn"], [f"Lv.80{template} · {refinement}1{account}"])
        self.assertEqual(share["drawn"], [share["line"]])
        hints = [fields for record in observed["round6_records"].values() for fields in record["hints"]]
        for fields in hints:
            for field in ("说明", "value_description_zh"):
                if fields.get(field, {}).get("value"):
                    self.assertEqual(fields[field]["shown"], fields[field]["value"], "shown as stored")
        self.assertIn(K06_LABEL, {_norm(fields["说明"]["shown"]) for fields in hints if fields.get("说明")})

    def test_intended_difference_game_folder_protection(self):
        """Upstream overwrites a foreign d3d12.dll and deletes it in a cleanup; the KO exe refuses and keeps it."""
        theirs, ours = self.theirs["protection"], self.ours["protection"]
        self.assertEqual(theirs["deploy"]["outcome"], "deployed")
        self.assertEqual(theirs["deploy"]["before"]["d3d12.dll"], "foreign")
        self.assertEqual(theirs["deploy"]["after"]["d3d12.dll"], "bundle")
        self.assertEqual(ours["deploy"]["outcome"], "ForeignGameFileError")
        self.assertEqual(ours["deploy"]["files"], ["d3d12.dll"])
        self.assertEqual(ours["deploy"]["after"], ours["deploy"]["before"], "refused before any write")
        self.assertIn("d3d12.dll", ours["deploy"]["message"])
        self.assertIsNone(HANGUL.search(ours["deploy"]["message"]), "Chinese under zh-CN")
        for side in (theirs, ours):
            self.assertEqual(side["cleanup"]["status"], "cleaned")
            self.assertEqual(side["cleanup"]["before"]["plugins/NTE_PluginUser.dll"], "bundle")
            self.assertNotIn("plugins/NTE_PluginUser.dll", side["cleanup"]["after"], "the app's own plugin goes")
        self.assertNotIn("d3d12.dll", theirs["cleanup"]["after"])
        self.assertEqual(ours["cleanup"]["after"]["d3d12.dll"], "foreign")
        self.assertIn("d3d12.dll", ours["cleanup"]["detail"].split("\n")[-1])
        self.assertIsNone(HANGUL.search(ours["cleanup"]["detail"]))

    def test_intended_difference_no_automatic_update_check(self):
        theirs, ours = self.theirs["updater"]["startup"], self.ours["updater"]["startup"]
        self.assertEqual(theirs, {"timer_started": True, "events": [["fetch", ""], ["update_dialog", NOT_PASSED]]})
        self.assertEqual(ours, {"timer_started": False, "events": []})

    def test_intended_difference_update_confirmation_and_reminder_options(self):
        zh = _zh_catalog_messages()
        from src.i18n_ko_texts import TEXTS

        # The user's own check reaches the update dialog in both; the KO exe disables its reminder options.
        self.assertEqual(self.theirs["updater"]["manual_check"]["events"],
                         [["fetch", ""], ["update_dialog", NOT_PASSED]])
        self.assertEqual(self.ours["updater"]["manual_check"]["events"], [["fetch", ""], ["update_dialog", False]])
        # Mirror download: upstream requests, downloads and launches the official installer at once; the KO exe
        # asks first (in Chinese under zh-CN, cancel is the default) and, cancelled, requests nothing.
        self.assertEqual(self.theirs["updater"]["mirror_download"]["events"],
                         [["fetch", "e2e-cdk"], ["download", UPDATE_URL], ["launch"], ["close"]])
        cancel = zh["common.cancel"]
        self.assertEqual(self.ours["updater"]["mirror_download"]["events"], [["confirmation", {
            "title": zh["settings.page.build_settings_page.update_card"],
            "text": TEXTS["ko.updates.official_installer.text"][0],
            "detail": TEXTS["ko.updates.official_installer.detail"][0],
            "proceed": TEXTS["ko.updates.official_installer.proceed"][0],
            "cancel": cancel, "default": cancel}]])

    def test_intended_difference_share_image_glyph_fallback(self):
        """A Hangul slot name in a zh-CN UI: upstream draws MiSans boxes, the KO exe draws those glyphs with Malgun."""
        theirs, ours = self.theirs["share_fallback"], self.ours["share_fallback"]
        hangul = [ch for ch in HANGUL_SLOT_NAME if HANGUL.match(ch)]
        self.assertGreaterEqual(theirs["missing_count"], len(hangul))
        self.assertEqual({entry[0] for entry in theirs["missing_glyphs"]}, set(hangul))
        self.assertTrue(all(font.startswith("MiSans") for font in theirs["hangul_by_font"]), theirs["hangul_by_font"])
        self.assertEqual(ours["missing_count"], 0, ours["missing_glyphs"])
        self.assertTrue(ours["hangul_by_font"])
        self.assertTrue(all(font.lower().startswith("malgun") for font in ours["hangul_by_font"]))
        self.assertNotEqual(ours["png_sha256"], theirs["png_sha256"])
        # Text MiSans covers (the regular panel) stays byte-identical: see the display/search identity test.

    def test_exe_level_behaviour_is_the_same_under_ko_kr(self):
        """D-zh: one binary, one behaviour - only the language of the KO texts differs."""
        ko = scenario("ko")["observed"][self.EXE_LEVEL]
        for step in ("deploy", "cleanup"):
            for field in ("before", "after"):
                self.assertEqual(ko["protection"][step][field], self.ours["protection"][step][field])
        self.assertEqual(ko["protection"]["deploy"]["outcome"], self.ours["protection"]["deploy"]["outcome"])
        self.assertEqual(ko["protection"]["deploy"]["files"], self.ours["protection"]["deploy"]["files"])
        self.assertEqual(ko["updater"]["startup"], self.ours["updater"]["startup"])
        self.assertEqual(ko["updater"]["manual_check"], self.ours["updater"]["manual_check"])
        self.assertEqual([event[0] for event in ko["updater"]["mirror_download"]["events"]], ["confirmation"])
        self.assertEqual(ko["share_fallback"]["missing_count"], 0)
        self.assertEqual(set(ko["share_fallback"]["hangul_by_font"]), set(self.ours["share_fallback"]["hangul_by_font"]))


BASE_PYTHON = WORK / "python" / "cpython-3.11.15-windows-x86_64-none" / "python.exe"
REBUILD_TOOL = WORK / "NTE-Drive-Calc-Global" / "build_tools" / "rebuild_exe_l10n.py"
OFFICIAL_EXE = WORK / "official240" / "app" / "NTE_Drive_Calc.exe"
_PYI_COOKIE = b"MEI" + bytes([0x0C, 0x0B, 0x0A, 0x0B, 0x0E])


def pyz_records(path: Path) -> dict[str, tuple[int, bytes]]:
    """Read-only parse of a PyInstaller exe's PYZ (the file is never executed): name -> (typecode, stored record)."""
    import marshal
    import zlib

    exe = path.read_bytes()
    cookie = exe.rfind(_PYI_COOKIE)
    if cookie < 0 or cookie + 88 != len(exe):
        raise AssertionError(f"no PyInstaller cookie at the end of {path.name}")
    _magic, package_length, toc_position, toc_length, _pyver, _pylib = struct.unpack("!8sIIii64s", exe[cookie:cookie + 88])
    start = cookie + 88 - package_length
    toc = exe[start + toc_position:start + toc_position + toc_length]
    position, pyz = 0, None
    while position < len(toc):
        entry_length, offset, stored, _size, compressed, kind = struct.unpack("!iIIIBc", toc[position:position + 18])
        if kind == b"z":
            blob = exe[start + offset:start + offset + stored]
            pyz = zlib.decompress(blob) if compressed else blob
        position += entry_length
    if pyz is None or pyz[:4] != b"PYZ\0":
        raise AssertionError(f"no PYZ archive in {path.name}")
    items = marshal.loads(pyz[struct.unpack("!i", pyz[8:12])[0]:])
    items = list(items.items()) if isinstance(items, dict) else items
    return {name: (kind, pyz[offset:offset + size]) for name, (kind, offset, size) in items}


def intended_src_files() -> tuple[list[str], list[str]]:
    """(modified upstream .py files, added .py files) under src/ against the base commit, as git sees the tree."""
    def git(*args: str) -> list[str]:
        return subprocess.run(["git", "-C", str(OVERLAY), *args], capture_output=True, text=True, check=True,
                              encoding="utf-8", timeout=120).stdout.splitlines()

    changed, added = [], []
    for line in git("diff", "--name-status", BASE_COMMIT, "--", "src"):
        status, relative = line.split("\t", 1)
        if relative.endswith(".py"):
            (added if status.startswith("A") else changed).append(relative)
    added += [relative for relative in git("ls-files", "--others", "--exclude-standard", "--", "src")
              if relative.endswith(".py")]
    return sorted(changed), sorted(set(added))


def _module_name(relative: str) -> str:
    parts = Path(relative).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def intended_module_set() -> tuple[list[str], list[str]]:
    """(changed upstream modules, added modules) of overlay src against the base commit, as git sees the tree."""
    changed, added = intended_src_files()
    return sorted(map(_module_name, changed)), sorted(map(_module_name, added))


@unittest.skipUnless(all(path.is_file() for path in (BASE_PYTHON, REBUILD_TOOL, OFFICIAL_EXE)),
                     "base interpreter, Global rebuild tool or official exe not available")
class RebuildDryRunTests(unittest.TestCase):
    """Global's rebuild_exe_l10n.py on the official exe + overlay src: exactly the intended modules change.

    The output goes to a temp folder, is parsed read-only and deleted; it is never executed."""

    def test_rebuild_recompiles_and_adds_exactly_the_overlay_modules(self):
        changed, added = intended_module_set()
        with tempfile.TemporaryDirectory(prefix="ko_rebuild_dryrun_") as temp:
            output = Path(temp) / "NTE_Drive_Calc_ko_dryrun.exe"
            completed = subprocess.run(
                [str(BASE_PYTHON), "-I", "-B", str(REBUILD_TOOL), str(OFFICIAL_EXE), str(OVERLAY / "src"), str(output),
                 "--list-added"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
                cwd=temp)
            self.assertEqual(completed.returncode, 0, completed.stdout[-2000:] + completed.stderr[-3000:])
            original, rebuilt = pyz_records(OFFICIAL_EXE), pyz_records(output)
        listed = [line.split()[1] for line in completed.stdout.splitlines() if line.strip().startswith("+ ")]
        self.assertEqual(sorted(listed), added)
        self.assertEqual(sorted(set(rebuilt) - set(original)), added)
        self.assertEqual(sorted(set(original) - set(rebuilt)), [], "a module of the official build went missing")
        recompiled = sorted(name for name in set(original) & set(rebuilt) if original[name] != rebuilt[name])
        self.assertEqual([name for name in recompiled if not name.startswith("src.")], [])
        self.assertEqual(recompiled, changed)
        self.assertIn(f"recompiled {len(changed)} ", completed.stdout)


@unittest.skipUnless(SOURCE_OFFER.is_file(), "reports/SOURCE_OFFER_240.draft.md not present")
class SourceOfferTests(unittest.TestCase):
    """AGPL source offer (R14): its module lists are exactly the files the rebuild swaps into the PYZ."""

    def test_offer_lists_exactly_the_added_and_recompiled_modules(self):
        text = SOURCE_OFFER.read_text(encoding="utf-8")
        changed, added = intended_src_files()
        self.assertEqual(sorted(set(re.findall(r"src/[\w/]+\.py", text))), sorted(changed + added))
        self.assertEqual([int(n) for n in re.findall(r"추가된 모듈 (\d+)개", text)], [len(added)])
        self.assertEqual([int(n) for n in re.findall(r"다시 컴파일한 상류 모듈 (\d+)개", text)], [len(changed)])
        self.assertEqual(re.findall(r"新增 (\d+) 个、重新编译 (\d+) 个", text), [(str(len(added)), str(len(changed)))])


@unittest.skipUnless(INTEGRATION_REPORT.is_file(), "reports/integration.md not present")
class IntegrationReportTests(unittest.TestCase):
    """Fix round 6, coordinator ruling K06: the integration report quotes the J02a rule word for word as the generator
    states it (``J02A_RULE`` of tools/gen_game_ko.py; tests/test_gamedata.py holds data/game_ko/decisions.json
    meta.policy, the generator's docstring and reports/gamedata_coverage.{md,json} to the same text)."""

    def test_the_report_quotes_the_j02a_rule(self):
        rules = [ast.literal_eval(node.value) for node in ast.parse(GENERATOR.read_text(encoding="utf-8")).body
                 if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None
                 and "J02A_RULE" in {getattr(target, "id", None)
                                     for target in getattr(node, "targets", [getattr(node, "target", None)])}]
        self.assertEqual(len(rules), 1, "fixture: one J02A_RULE in tools/gen_game_ko.py")
        report = " ".join(INTEGRATION_REPORT.read_text(encoding="utf-8").split())
        self.assertIn(" ".join(rules[0].split()), report)


# K04: the TERMS categories of the glossary_240 Global rows and the sweep categories of the non-skill Global texts,
# as the credits name them.
BASELINE_CATEGORIES = ("stat", "term", "abyss", "feast-label", "quality")
NON_SKILL_GROUPS = {"clone": "clone", "season-buff": "season", "mechanic-constant": "mechanic",
                    "divination": "divination", "fork-type": "fork-type"}
GLOBAL_TM_SOURCES, KO_TM_SOURCES = ("global-S", "global-T", "global-DISPLAY"), ("ko231-literal", "ko231-terms", "kit")


def credit_numbers() -> dict:
    """K04: the counts the credits state.  Game data: data/game_ko/provenance.json (the TERMS categories from
    src/i18n_data_ko.py, the categories of the non-skill texts from data/game_ko/sweep_240.json).  UI pack: every
    message of packs/ko-KR.json is either filled from the translation memory (packs/ko-KR.candidate.provenance.json
    'filled', with the TM sources of the chosen Korean: Global 2.3.7 global-S/-T/-DISPLAY, KO 2.3.1 ko231-literal,
    ko231-terms and its translation kit) or a translator output for 2.4.0 (work/ko_chunk_{1..6}.done.json)."""
    if str(OVERLAY) not in sys.path:
        sys.path.insert(0, str(OVERLAY))
    from src import i18n_data_ko as data

    provenance = json.loads(PROVENANCE.read_text(encoding="utf-8"))
    terms, desc = provenance["terms"], provenance["desc"]
    rules = collections.Counter(row.get("rule") for row in terms.values())
    baseline = [key for key, row in terms.items()
                if row.get("rule") == "glossary-baseline" and row.get("evidence") == "glossary_240 (global)"]
    global_desc = {key: row for key, row in desc.items() if str(row.get("rule", "")).startswith("global-desc")}
    labels = [key for key, row in global_desc.items() if "skill_label" in row]
    categories = {_norm(row["text"]): set(row["categories"])
                  for row in json.loads(SWEEP.read_text(encoding="utf-8"))["strings"]}
    groups: collections.Counter = collections.Counter()
    for key, row in global_desc.items():
        if "skill_label" not in row:
            groups[next((name for category, name in NON_SKILL_GROUPS.items()
                         if category in categories.get(key, ())), "other")] += 1
    numbers = {
        "names": rules["global-fallback"], "ko_names": rules["ko-fallback"], "baseline": len(baseline),
        "baseline_by_category": dict(collections.Counter(data.CATEGORIES[key] for key in baseline)),
        "desc_baseline": sorted(key for key, row in desc.items() if row.get("rule") == "glossary-baseline"),
        "labels": len(labels), "labels_renamed": sum(global_desc[key]["rule"] == "global-desc-renamed" for key in labels),
        "non_skill": sum(groups.values()), "non_skill_by_group": dict(groups),
        "composed": sorted(key for key, row in desc.items() if row.get("rule") == "nanoka-composed"),
    }
    if all(path.is_file() for path in (CANDIDATE_PROVENANCE, *TRANSLATOR_CHUNKS, PACK)):
        pack = json.loads(PACK.read_text(encoding="utf-8"))["messages"]
        filled = json.loads(CANDIDATE_PROVENANCE.read_text(encoding="utf-8"))["keys"]
        chunks: dict = {}
        for path in TRANSLATOR_CHUNKS:
            chunks.update(json.loads(path.read_text(encoding="utf-8")))
        origin: collections.Counter = collections.Counter()
        for key in pack:
            row = filled.get(key) or {}
            if row.get("filled"):
                sources = set(row.get("src") or ())
                side = (bool(sources & set(GLOBAL_TM_SOURCES)), bool(sources & set(KO_TM_SOURCES)))
                origin[{(True, True): "tm_both", (True, False): "tm_global", (False, True): "tm_ko"}.get(side, "tm_?")] += 1
            else:
                origin["new" if key in chunks else "other"] += 1
        numbers["pack"] = {"messages": len(pack), "tm": origin["tm_both"] + origin["tm_global"] + origin["tm_ko"],
                           **{key: origin[key] for key in ("tm_both", "tm_global", "tm_ko", "tm_?", "new", "other")}}
    return numbers


def _between(text: str, start: str, end: str | None) -> str:
    begin = text.index(start)
    return text[begin:text.index(end, begin) if end else len(text)]


@unittest.skipUnless(all(path.is_file() for path in (PROVENANCE, SWEEP, SOURCE_OFFER, SOURCE_TODO)),
                     "provenance, sweep or release documents missing")
class CreditTests(unittest.TestCase):
    """K04: the credits are complete and every count in them is the current one: reports/source_release_todo.md
    item 9 and the text-source paragraph of reports/SOURCE_OFFER_240.draft.md and its Chinese summary name nanoka,
    the K03 compositions, every Global 2.3.7 use in the game data (names, glossary_240 terms, skill labels and
    templates, non-skill texts) and the UI pack's translation memory (Global 2.3.7 and KO 2.3.1) and new
    translations, with the counts credit_numbers() recomputes from the provenance and the pack's build records."""

    @classmethod
    def setUpClass(cls):
        cls.n = credit_numbers()
        todo = SOURCE_TODO.read_text(encoding="utf-8")
        offer = SOURCE_OFFER.read_text(encoding="utf-8")
        cls.item9 = _between(todo, "9. **Credits", "10. **NTEUID")
        cls.offer_ko = _between(offer, "- 텍스트 출처", "- 수정 날짜")
        cls.offer_zh = _between(offer, "## 中文摘要", None)

    def test_the_counts_cover_every_source(self):
        n = self.n
        self.assertEqual(sorted(n["baseline_by_category"]), sorted(BASELINE_CATEGORIES))
        self.assertEqual(sorted(n["non_skill_by_group"]), sorted(NON_SKILL_GROUPS.values()), "no other group")
        self.assertEqual(n["ko_names"], 0, "the credits say the game data takes no KO 2.3.1 wording")
        self.assertEqual(n["composed"], sorted(K03_COMPOSED))
        if "pack" not in n:
            self.skipTest("the pack's build records are missing")
        pack = n["pack"]
        self.assertEqual((pack["other"], pack["tm_?"]), (0, 0), "every message is TM-filled or a new translation")
        self.assertEqual(pack["tm"] + pack["new"], pack["messages"])

    def phrases(self) -> dict[str, list[str]]:
        n = self.n
        c, g = n["baseline_by_category"], n["non_skill_by_group"]
        phrases = {
            "item9": [
                f"{n['names']} names nanoka lacks (rule `global-fallback`)",
                f"{n['baseline']} terms of glossary_240's Global rows",
                f"stat names {c['stat']}, other terms {c['term']}", f"abyss stations and halves {c['abyss']}",
                f"feast labels {c['feast-label']} and quality colours {c['quality']}",
                f"plus {len(n['desc_baseline'])} description labels",
                f"{n['labels']} skill level-hint labels and value templates nanoka lacks",
                f"{n['labels_renamed']} of them with the official names refreshed",
                f"{n['non_skill']} non-skill descriptions nanoka lacks: dungeon (clone) texts {g['clone']}, season "
                f"buffs {g['season']}, mechanic constants {g['mechanic']}, witch blessings (divination) "
                f"{g['divination']} and arc-type suitability lines {g['fork-type']}",
                f"{len(n['composed'])} skill level-hint labels that nanoka, Global 2.3.7 and KO 2.3.1 all lack",
                f"rule `ko-fallback`: {n['ko_names']}", *n["composed"], *n["desc_baseline"]],
            "offer_ko": [
                f"이름 {n['names']}개", f"Global 용어 {n['baseline']}개(능력치 {c['stat']}, 일반 용어 {c['term']}, "
                f"심연 역·전후반 {c['abyss']}, 연회 라벨 {c['feast-label']}, 품질 색 {c['quality']})",
                f"설명 라벨 {len(n['desc_baseline'])}개", f"스킬 레벨 힌트 라벨과 수치 템플릿 {n['labels']}개",
                f"스킬 외 설명 {n['non_skill']}개(던전 {g['clone']}, 시즌 버프 {g['season']}, 메커니즘 상수 "
                f"{g['mechanic']}, 마녀의 축복 {g['divination']}, 아크 유형 적합 문구 {g['fork-type']})",
                f"스킬 레벨 힌트 라벨 {len(n['composed'])}개는 nanoka의 공식 단어로만"],
            "offer_zh": [
                f"名称 {n['names']} 个", f"Global 术语 {n['baseline']} 个（属性 {c['stat']}、一般术语 {c['term']}、"
                f"深渊站点与上下半场 {c['abyss']}、饕餮宴标签 {c['feast-label']}、品质颜色 {c['quality']}）",
                f"说明标签 {len(n['desc_baseline'])} 个", f"技能等级提示标签与数值模板 {n['labels']} 个",
                f"非技能说明 {n['non_skill']} 个（副本 {g['clone']}、赛季 Buff {g['season']}、机制常量 {g['mechanic']}、"
                f"魔女赐福 {g['divination']}、弧盘类型适配说明 {g['fork-type']}）",
                f"{len(n['composed'])} 个技能等级提示标签只用 nanoka 的官方词语组合"],
        }
        pack = n.get("pack")
        if pack:
            phrases["item9"] += [
                f"`ko-KR.json` ({pack['messages']:,} messages)",
                f"{pack['tm']:,} messages were filled from it (the same Korean in both {pack['tm_both']:,}, Global "
                f"2.3.7 only {pack['tm_global']:,}, KO 2.3.1 only {pack['tm_ko']:,})",
                f"{pack['new']:,} are new translations made for 2.4.0"]
            phrases["offer_ko"] += [
                f"ko-KR.json(메시지 {pack['messages']:,}개)",
                f"{pack['tm']:,}개는 그 번역으로 채웠고(두 버전의 번역이 같은 것 {pack['tm_both']:,}개, Global 2.3.7만 "
                f"{pack['tm_global']:,}개, KO 2.3.1만 {pack['tm_ko']:,}개)",
                f"{pack['new']:,}개는 2.4.0을 위해 새로 번역했습니다"]
            phrases["offer_zh"] += [
                f"ko-KR.json（{pack['messages']:,} 条）",
                f"{pack['tm']:,} 条取自这些译文（两版相同 {pack['tm_both']:,} 条、仅 Global 2.3.7 {pack['tm_global']:,} 条、"
                f"仅 KO 2.3.1 {pack['tm_ko']:,} 条）", f"{pack['new']:,} 条为 2.4.0 新译"]
        return phrases

    def test_the_documents_state_the_current_counts(self):
        texts = {"item9": self.item9, "offer_ko": self.offer_ko, "offer_zh": self.offer_zh}
        for where, phrases in self.phrases().items():
            flat = " ".join(texts[where].split())  # the documents wrap their lines
            for phrase in phrases:
                with self.subTest(where=where, phrase=phrase[:40]):
                    self.assertIn(phrase, flat)

    def test_no_claim_of_the_old_narrower_credit(self):
        """Before fix round 4 the credits said Global 2.3.7 was used only for names, labels and some texts, and that
        the 2.4.0 data used no KO 2.3.1 wording at all; the glossary terms and the UI pack were missing."""
        self.assertNotIn("none is used by the 2.4.0 data", " ".join(self.item9.split()))
        self.assertNotIn("에만 씁니다", self.offer_ko)
        self.assertNotIn("才使用 Global 2.3.7", self.offer_zh)


def _dump(target: Path) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    target.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ko_e2e_dump_"))
    try:
        ko = run_child(KO, OVERLAY, work, "ko", png=target / "share_ko.png")
        zh = run_child(ZH, OVERLAY, work, "zh", inputs=ko["inputs"], png=target / "share_zh_overlay.png")
        pristine = run_child(ZH, _pristine_tree(work / "pristine"), work, "zh-pristine", inputs=ko["inputs"],
                             png=target / "share_zh_pristine.png")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for tag, result in (("ko", ko), ("zh", zh), ("zh-pristine", pristine)):
        (target / f"scenario_{tag}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    sweep, consistency = ko["ko"]["sweep"], ko["ko"]["pack_consistency"]
    print(f"ko-KR: {ko['meta']['seconds']} s, install {ko['ko']['install_report']}")
    print(f"sweep: {sweep['display_strings']} display strings, paths {sweep['paths']}, reasons {sweep['leftover_reasons']}")
    print(f"kept Chinese: expected {sweep['kept_expected']}, seen {sweep['kept_seen']}, violations "
          f"{len(sweep['kept_violations'])}, identity forms {sweep['kept_forms']} "
          f"(violations {len(sweep['kept_form_violations'])})")
    print(f"pack consistency: {consistency.get('pairs')} pairs, same {consistency.get('same')}, explained "
          f"{consistency.get('explained')}, known {len(consistency.get('known', []))}, unexplained "
          f"{len(consistency.get('unexplained', []))}; round-1 lines {consistency.get('round1')}")
    observed = ko["observed"]
    print(f"fix round 2: {len(observed['buff_lines'])} buff lines, {len(observed['user_value_lines'])} KO-only surface "
          f"lines, Exe line {observed['kept_in_line']['label'][1]!r}, user search {observed['user_text_search']}, "
          f"names {observed['round2_names']}")
    notation = ko["ko"]["pack_notation"]
    print(f"round 3: {len(observed['rule_lines'])} joined rule-name lines, {len(observed['awakening_lines'])} awakening "
          f"lines, badge ko {observed['share']['badge']} / zh {zh['observed']['share']['badge']}, skill record "
          f"{ko['inputs']['skill_page']} ({len(observed['skill_page']['record']['hints'])} hints); sweep notation "
          f"{sweep['notation']} withdrawn {len(sweep['withdrawn'])}; pack notation: {notation['awakening_messages']} "
          f"awakening / {notation['breakthrough_messages']} breakthrough messages, withdrawn "
          f"{len(notation['withdrawn'])}, short {len(notation['awakening_short'])}/{len(notation['breakthrough_short'])}")
    runtime, k03 = observed["runtime_labels"], observed["k03_records"]
    print(f"round 4: Zankou names {runtime['zankou_names']} -> "
          f"{[ko['ko']['expected']['runtime_labels']['names'][name]['shown'] for name in runtime['zankou_names']]}, "
          f"{len(runtime['lines'])} battle-report lines; change summaries "
          f"{[row['shown'] for row in runtime['change_summary']]}; K03 records "
          f"{ {ability: len(record['hints']) for ability, record in k03.items()} }")
    expected = ko["ko"]["expected"]
    print(f"round 5: R01 kept {ko['inputs']['kept_cut_names']} -> "
          f"{[row['single'] for row in expected['cut_lines'].values() if row['name'] in R01_KEPT]}; J02b "
          f"{expected['j02b']}, records {ko['inputs']['j02b_abilities']}, suit lines "
          f"{[row['single'] for line, row in expected['buff_lines'].items() if J02B_SUIT in line]}; kept buff "
          f"{ko['inputs']['buff_groups'][-1]}")
    round6, marks, events = expected["round6"], observed["round6_marks"], observed["round6_event_types"]
    left = sorted({run for row in round6["event_types"].values() for run in CJK_RUN.findall(row["single"])})
    print(f"round 6: K01 {[row['shown'] for row in runtime['change_summary'][3:]]}; K02 {len(events['lines'])} "
          f"event-type lines ({sum(' · ' in line for line in events['lines'])} joined), hit log "
          f"{len(events['hit_log'])} rows on {events['pages']} pages, Chinese left {left}; K03 progress "
          f"{[row[3] for row in marks['progress']]}, gains {[row[3] for row in marks['gains']]}, duration "
          f"{marks['duration'][1]!r}, {len(marks['environment'])} environment names, e.g. "
          f"{next(iter(marks['environment'].values()))[1]!r}, counter {marks['ident_counter'][1]!r}, paths "
          f"{[row[2] for row in marks['paths']]}, typed {marks['typed']}; K04 {observed['round6_share']['drawn']}; "
          f"K06 {round6['k06']['desc']!r}, records {ko['inputs']['label_word_abilities']}")
    print(f"credits: {credit_numbers()}")
    print(f"catalog search timings (s, {ko['timings']['catalog_providers']} providers): {ko['timings']['catalog_search']}")
    print(f"share ko: missing glyphs {ko['observed']['share']['missing_count']}, hangul by font "
          f"{ko['observed']['share']['hangul_by_font']}")
    same = {key: zh["observed"][key] == pristine["observed"][key] for key in pristine["observed"]}
    print(f"zh-CN overlay vs pristine identical (exe_level differs by design): {same}")
    print(f"written to {target}")
    return 0


if __name__ == "__main__":
    if "--scenario" in sys.argv:
        sys.exit(_child_main(sys.argv[1:]))
    if "--dump" in sys.argv:
        sys.exit(_dump(Path(sys.argv[sys.argv.index("--dump") + 1]).resolve()))
    unittest.main()
