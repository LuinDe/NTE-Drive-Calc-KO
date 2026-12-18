"""Generate the Korean game-data tables of the KO overlay for upstream 2.4.0.

Writes (data contract of the phase D overlay):
  src/i18n_data_ko.py   VERSION, TERMS, CATEGORIES, EXACT_ONLY, STRICT_KEYS   (display-boundary game terms)
  src/i18n_desc.py      VERSION, DESC                                         (DAO-boundary exact descriptions)
and, for review:
  data/game_ko/provenance.json   source and rule of every TERMS and DESC entry
  data/game_ko/todo.json         every display string that keeps Chinese, with its reason
  reports/gamedata_coverage.json, reports/gamedata_coverage.md

Sources, read by path; Python tables are parsed with ast.literal_eval and never imported:
  data/game_ko/sweep_240.json      tools/sweep_game_db.py output (every display string of the 2.4.0 DBs)
  data/game_ko/decisions.json      hand-made decisions, each with its evidence
  <work>/l10n-240/data/nanoka/1.5.4 and data/nanoka-cache/1.5.4    nanoka 1.5.4 zh/ko JSON (static.nanoka.cc)
  <work>/l10n-240/data/glossary_240.json                           decided Korean terms and maintainer rules
  <work>/l10n-240/packs/ko-KR.json, official240 .../zh-CN.json     UI pack (consistency check, UI labels)
  <work>/NTE-Drive-Calc-Global/src/i18n_display.py, i18n_desc.py   Global 2.3.7
  <work>/ko-source-2.3.1/extracted/NTE_Drive_Calc_2.3.1_KO_source/src/i18n_display.py, i18n_desc.py   KO 2.3.1
  <work>/official/app/_internal/data (2.3.1 DBs, optional)         only to attribute orphaned 2.3.1 DESC keys

Policy (maintainer and coordinator decisions D-src, D-desc, D-rules; D-src and D-rules as amended by the maintainer on
2026-12-01):
* Names: nanoka first (official).  A name nanoka lacks takes the Global 2.3.7 wording, then the KO 2.3.1 wording
  (non-official; provenance global-fallback / ko-fallback; glossary_240's baseline entry first, i.e. the wording the
  ko-KR pack uses) - except skill names (and skill titles), awakenings/breakthroughs, resonances and materials, which
  come from nanoka only, and Exe (1074), which stays Chinese until nanoka ko has it.  With no source a name keeps its
  Chinese (as a whole) and is listed in todo.json.  The resistance-penetration stats follow the same rule.
* Descriptions: nanoka text is official and stays verbatim.  Then the Global 2.3.7 / KO 2.3.1 text - except the skill
  sentences (gameplay_ability_description title, description, short, unlock and flavour texts) and the awakening and
  resonance descriptions (D-src: "skills, skill descriptions, awakenings/breakthroughs, resonances and materials";
  review round 2, N01), which take only nanoka text (also without its rich-text tags, line by line, or with other
  numbers in the number slots), the official TERMS name of a whole tagged title, or a decisions.json entry resting on
  nanoka evidence - never a Global/KO text, a composed label or a pack/glossary wording.  Skill level-hint labels and
  value templates (gameplay_ability_level_hint; D-src amended 2026-12-01, "Global 번역 사용") take nanoka text first (a
  value template's {n} counting as one number slot), then the Global 2.3.7 wording, then the KO 2.3.1 wording (DESC,
  then the OFFICIAL_TERMS table), refreshed like every non-official text below (official names, maintainer rules and
  label words with recorded nanoka evidence only, no other term substitution: see refresh() below).  A label keeps
  that wording also where its whole text is a TERMS name of another kind (coordinator ruling J02b of fix round 5: the
  level-hint label 暴击伤害提升 of GA_Nanally_Skill reads 치명 피해 증가 as Global and KO label it; the TERMS stat name
  치명 피해 상승 stays for the other paths); any other Global/KO DESC text whose whole text is a translated TERMS key
  takes that TERMS value ('terms-consistent', one rendering).  Where nanoka, Global and KO all lack a label, it may
  take a composition of official nanoka words that decisions.json desc_composed records with its evidence
  (coordinator decision K03 of 2026-12-01): an official skill or effect name, as nanoka writes it, with nanoka
  evidence in the file of a character that owns the label, plus label words nanoka itself uses in level-hint labels
  of the same skill type, joined with normal Korean spacing; compose_label() checks every word against the saved
  nanoka files and the generator refuses an entry that nanoka, Global or KO make unnecessary.  With none of these a
  label keeps the Chinese as a whole - never a pack/glossary wording, never a term-pass composition and never a
  decisions.json 'terms' entry: the generator refuses a terms entry that would make a level-hint label Korean
  (check_label_decisions; coordinator ruling J01 of fix round 5: 全队攻击提升 keeps the Chinese as a whole, like
  攻击提升持续时间).  A DB description/title text with no Korean source, a skill sentence nanoka lacks, a level-hint
  label with no nanoka, Global or KO wording and no such composition, and every Exe (1074) text are shown in Chinese
  as a whole: identity TERMS keys (value == key, the contract's way to keep Chinese) for the DB text, its CRLF form
  and the forms the pages make of it, so the term pass never half-translates it.  A skill text that is itself a whole
  translated TERMS key reads like every other mention of that term - for a level-hint label only a game term that
  occurs outside the level-hint labels too and no terms decision (check_label_decisions stops the run otherwise).
* The maintainer's term rules (glossary_240 meta.seed_variants, decided form first; D-rules amended 2026-12-01: follow
  nanoka's notation - 觉醒 = 각성, 一觉..六觉 / 觉醒一..六 = Lv.1 각성..Lv.6 각성, 突破 = 돌파; and 倾陷 = 붕괴,
  援护技 = 서포트 스킬, 配装 = 장비 세팅 ...) decide TERMS, and they apply to every non-official Korean text:
  Global/KO descriptions and labels and the Global/KO wordings of names.  The awakening and breakthrough renderings
  the Global 2.3.7 and KO 2.3.1 texts still carry are rewritten by an explicit pass (awakening_notation): 돌파 효과
  ①..⑥, N돌파, N각성 / N각 and 각성 N -> Lv.N 각성; 돌파 standing for 觉醒 -> 각성 (with the particle after it:
  를 -> 을, 가 -> 이, 는 -> 은, 와 -> 과, 로 -> 으로 ...); 레벨 돌파 standing for 突破 -> 돌파, except for 等级突破,
  which nanoka writes 레벨 돌파.  A text whose old rendering cannot be told apart is not used.  Those texts also
  take the current official name of every official name in them, inside 「」 or not (old renderings: the Global/KO
  tables, glossary_240, decisions.json old_renderings; for a label made only of TERMS keys, the one phrase left).
  refresh() and the coverage check also hold them to nanoka's own 「」 names (R09): a name nanoka writes in 「」 reads
  as nanoka writes it, also when it is no TERMS key or a longer name around one (「金谷市场」 = 「황금 곡식 시장」),
  and when it has three or more characters also without 「」 (粉爪银行 = 핑크퍼스 은행); a name with neither a TERMS key
  nor a 「」 reference takes the official ko of its decisions.json old_renderings entry (德沃夏克 = 드보르자크).  A
  particle right after a replaced name follows the name's last syllable (드보르작이 -> 드보르자크가).
  Official nanoka DESC text is never rewritten.
* Coordinator ruling J02a (fix round 5; K05 and K06, fix round 6), in the words of decisions.json meta.policy and
  reports/gamedata_coverage.md (J02A_RULE below): In a non-official Korean text (a Global 2.3.7 / KO 2.3.1 description,
  level-hint label or value template, or the Global/KO wording of a name) refresh() substitutes only (1) official names:
  TERMS names resting on nanoka (the nanoka rules, glossary-official with its recorded nanoka evidence, a composed title
  of official parts, 「」 or a tag around one), the names nanoka writes in 「」 and the old_renderings names whose ko has
  checked nanoka evidence; (2) the maintainer notation rules (glossary_240 seed variants, the awakening and breakthrough
  notation); (3) label words, the words nanoka itself uses in its level-hint labels for the same Chinese word, and only
  in level-hint labels and value templates (a sentence rewords them). A decisions.json terms or old_renderings entry
  counts only through its 'nanoka' record: kind 'official name' or 'label word' and nanoka field paths whose zh and ko
  hold the word and its Korean, checked against the saved nanoka files; an official name's path is a name-like field (a
  name or title field, a 「」 span equal to the word, or a field whose whole Chinese text is the word), never a sentence,
  and a label word's path is a nanoka level-hint label. A hand decision without such a record is never substituted, and
  a TERMS name whose only evidence is a nanoka level-hint label is substituted only through such a recorded 'label word'
  decision. Examples: 冷却时间 = 쿨타임 is the word of nanoka's own cooldown labels (a terms decision with its 'nanoka' record,
  character/1004.json abilities[1].param_rows[6] and abilities[2].param_rows[3]), so 「恳请众魂安息」冷却时间 reads 「모든 영혼에 안식을」 쿨타임
  instead of Global's 재사용 대기시간; 伤害提升 = 피해 증가 is the word of nanoka's damage-increase labels (an old_renderings 'label
  word' decision, character/1039.json abilities[2].param_rows[12]), so 「致约清算」伤害提升至 reads 「계약 청산」 피해 증가 후 수치 instead of
  Global's 피해 상승 (K06); 伤害倍率, 环合值 and 「破灭阈值」 have no such decision and are not substituted.  An 'official name' record
  that cites a sentence (character/1003.json awaken[4].desc for 冷却时间) stops the run, in a terms or old_renderings entry
  (nanoka_word_evidence) and in a desc_composed word (compose_label) alike (K05).
* Battle-report rule names (review round 3, V3-M02): the analysis-rule target names of the battle-analysis payload and
  the battle-report rule lines of the zh-CN catalog are scanned for parts the term pass leaves Chinese; a part nanoka
  writes as a 「」 name (also the name before the colon of 「恶魔之血：诅咒」 = 「악마의 피: 저주」) or that Global 2.3.7 /
  KO 2.3.1 list as a game term of its own (a name table: OFFICIAL_TERMS, CHARACTERS, SUITS, FORKS, EXTRA_TERMS; also a
  whole rule name there) becomes a TERMS key - official when nanoka has it, else the refreshed Global/KO wording; a
  term found inside a longer Chinese run needs an official source - when the ko-KR pack shows the same Korean (D-pack)
  and no catalog line or DB string is left with more Chinese.
* Runtime labels (K02): the awakening and breakthrough words that the battle-report code builds into labels no catalog
  line matches whole are TERMS keys (RUNTIME_LABELS): Zankou's buff names f"{name}（{form_label}）" (觉醒一, a rule
  term, and 零觉), the battle editor's level and arc summaries with （突破前）, （突破后） or （突破未知）, and 零觉醒, the
  full form of 零觉, which the longest-first scan would otherwise cut into 'Lv.0 각성醒'.  零觉 and 零觉醒 take the
  maintainer rule (D-rules as amended: Lv.0 각성, glossary_240 零觉), the others their glossary_240 row, else the
  ko-KR pack's line of the suffix itself; each is kept only when the pack shows the same Korean wherever the term pass
  would put it and no catalog line or DB string is left with more Chinese.

Resolution order of a TERMS key: decision > Exe TODO > runtime label (K02) > maintainer rule > glossary kept-chinese
unless nanoka has the name > rich-text tag around a name > nanoka (same JSON path, also without rich-text tags; unless
the name after the skill prefix of a nanoka title of a stronger evidence class has another Korean) > nanoka monster of
an abyss pool name's blueprint > composed skill title / 「」 around an official name > glossary official > nanoka
rich-text span > [terms: glossary > Global/KO tables > pack]
[names: nanoka segment/template evidence > nanoka title (name after the skill prefix) > nanoka line > nanoka-only
categories keep the Chinese > Global 2.3.7 / KO 2.3.1 wording].  Evidence classes of a nanoka field (review V2-N04/
V3-N03), strongest first: an ability's own name or phase title > any other field > a voice line or a profile section;
a nanoka lookup takes the strongest class, so a voice line (重拳出击！ = 파워풀 펀치!, 1072) or a profile chapter title
(归巢 = 둥지, 1042) never outranks a skill title (강펀치!, 귀소).  A DESC text: decision > nanoka > whole rich-text name
(the TERMS name inside; an official one for a nanoka-only text) > nanoka lines > nanoka with other numbers > Exe and
the nanoka-only skill sentences, awakening and resonance texts keep the Chinese > Global 2.3.7 / KO 2.3.1 DESC,
refreshed (current official names, maintainer rules, awakening notation) > Global/KO OFFICIAL_TERMS text > a K03
composition of official nanoka words (decisions.json desc_composed) > skill level-hint labels and value templates keep
the Chinese > pack/glossary for UI-like DB labels.  No DESC key equals a DB name or internal value.

usage: python -I -B tools/gen_game_ko.py [--work WORK] [--out OUTPUT_ROOT]
Stdlib only; deterministic (sorted keys, LF, UTF-8): two runs give byte-identical files.
"""
from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import re
import sqlite3
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK = ROOT.parent
HEADER = "# generated by tools/gen_game_ko.py - do not edit"

CJK_CLASS = "\u3400-\u9fff\uf900-\ufaff"
CJK = re.compile(f"[{CJK_CLASS}]")
HANGUL = re.compile("[\uac00-\ud7a3\u3131-\u318e]")
TAG = re.compile(r"</?[A-Za-z][^<>]*>|</>")  # rich-text markup only (not <책 제목> brackets of Korean text)
TAG_NAME = re.compile(r"<([A-Za-z]+)")
SPAN = re.compile(r"<([A-Za-z]+)(?:\s[^<>]*)?>([^<>]*)</>")
SEGMENT_SPLIT = re.compile("[「」·・]")
BRACKETED = re.compile(r"^「([^「」]+)」$")
BRACKET_REF = re.compile("「([^「」]+)」")
SENTENCE = re.compile(r"[。，；！？…\n]")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
PLACEHOLDER = re.compile(r"\{\d+\}")
SLOT = re.compile(r"\{\d+\}|\d+(?:\.\d+)?")  # a value template's number slots: placeholders and literal numbers
TITLE_ANGLE = re.compile(r"<(?![A-Za-z/])([^<>]*[가-힣][^<>]*)>")  # <핑크퍼스 은행 직원 수칙>, not markup
BOUNDARY = set(" \t\n·・:：,，、()（）[]【】「」『』\"'“”‘’/|.。!！?？;；")
KO_PARTICLE_AFTER_DE = ("의",)
# Korean particles whose form follows the last syllable of the word before them: (after a final consonant, after none)
KO_PARTICLES = (("으로", "로"), ("이", "가"), ("은", "는"), ("을", "를"), ("과", "와"))

SKILL_PREFIXES = ("普通攻击", "强化普通攻击", "变轨技能", "强化变轨技能", "极轨终结", "强化极轨终结", "极限反击",
                  "极限闪避", "援护技", "瞄准攻击", "下落攻击", "特殊攻击", "副手变轨技能")
TITLE_SPLIT = re.compile("^(" + "|".join(map(re.escape, SKILL_PREFIXES)) + r")\s*[:：]\s*(.+)$")
KO_TITLE_SPLIT = re.compile(r"^([^:：]+)[:：](.+)$")
# How the pages strip rich text before a description reaches a widget (D-desc keeps both forms whole):
# skills.py/builds.py _plain and forks/components.py plain_text drop <...> and collapse whitespace;
# official_role/role_awakening.py _plain_effect_text drops <...> (also '<>') and strips the ends only.
PAGE_MARKUP = re.compile(r"<[^>]+>")
EFFECT_MARKUP = re.compile(r"<[^>]*>")

# sweep category -> CATEGORIES value
CATEGORY_OF_SWEEP = {
    "character": "character", "fork": "fork", "fork-effect": "fork-effect", "fork-type": "fork-type",
    "suit": "suit", "drive": "drive", "stat": "stat", "monster": "monster", "place": "place", "item": "item",
    "skill": "skill", "skill-title": "skill", "awakening": "awakening", "resonance": "resonance",
    "feast": "feast", "feast-label": "feast-label", "clone": "clone", "clone-category": "clone",
    "season": "season", "season-buff": "season", "banner": "banner", "quality": "quality",
    "abyss-station": "abyss", "abyss-half": "abyss", "high-risk": "high-risk", "divination": "divination",
    "acquisition": "term", "enemy-type": "term", "confidence": "term",
}
PAYLOAD_NAME_CATEGORIES = {"monster", "place", "season", "season-buff", "feast", "clone", "clone-category",
                           "abyss-station", "abyss-half", "enemy-type", "divination", "confidence", "feast-label"}
# Categories whose keys are terms/labels rather than proper names: the glossary decides before derived names.
TERM_CATEGORIES = {"stat", "term", "quality", "element", "abyss", "fork-type", "drive", "feast-label"}
# Maintainer rule (coordinator decision D-src): skill names (and skill titles), awakenings/breakthroughs, resonances
# and materials come from nanoka only.  Every other name nanoka lacks takes the Global 2.3.7 wording, then the
# KO 2.3.1 wording (non-official, provenance global-fallback / ko-fallback); with no source it keeps the Chinese.
NANOKA_ONLY = {"skill", "awakening", "resonance", "item"}
# ... and so do the sentences of those categories (D-src: "skills, skill descriptions, awakenings/breakthroughs,
# resonances and materials come only from nanoka"; review round 2, N01).  Sweep categories of the skill title,
# description, short and unlock columns (flavour texts included) and the awakening and resonance descriptions: nanoka
# text or a decision only; with neither the text keeps its Chinese as a whole.
NANOKA_ONLY_TEXTS = {"skill", "skill-title", "awakening-desc", "resonance-desc"}
# Skill level-hint labels and value templates (D-src as amended by the maintainer on 2026-12-01, "Global 번역 사용"):
# nanoka first, then the Global 2.3.7 wording, then the KO 2.3.1 wording (refreshed: current official names, maintainer
# rules, awakening notation); with neither the text keeps its Chinese as a whole (no pack/glossary wording, no term-pass
# composition).
SKILL_LABEL_TEXTS = {"skill-hint", "skill-hint-template"}
# proper names: when they keep the Chinese, they keep all of it (no half-translated name)
PROPER_NAME_CATEGORIES = NANOKA_ONLY | {"feast", "clone", "season", "banner", "high-risk", "monster", "place",
                                        "character", "fork", "suit", "fork-effect", "divination", "stat"}
# TERMS rules of names that use a non-official wording (Global 2.3.7 / KO 2.3.1)
FALLBACK_RULES = ("global-fallback", "ko-fallback")
# DESC rules whose value is not official nanoka text: the maintainer term rules and the current official names
# are applied to them (coordinator decision D-rules); nanoka DESC text stays verbatim.
NONOFFICIAL_DESC_PREFIXES = ("global", "ko231", "composed-label", "pack", "glossary")
DESC_KINDS = {"desc", "label"}
SHORT_NAME_CATEGORIES = {"skill", "awakening", "resonance", "fork-effect"}
# when a DB name occurs in several columns, the most specific category names it
CATEGORY_PRIORITY = ["character", "monster", "fork", "suit", "drive", "item", "high-risk", "place", "stat", "skill",
                     "awakening", "resonance", "fork-effect", "fork-type", "quality", "banner", "abyss", "feast", "clone",
                     "season", "divination", "feast-label", "term", "skill-title"]
UI_LABEL_CATEGORIES = {"ui-db", "mechanic-constant", "abyss-half", "enemy-type", "acquisition", "confidence"}
OFFICIAL_GROUPS = ("OFFICIAL_TERMS", "CHARACTERS", "SUITS", "FORKS", "ATTRIBUTES", "REACTIONS")
# TERMS rules that stand for an official (nanoka-backed) or maintainer-decided name ('bracketed' and 'tagged' wrap an
# official name; see Generator.is_official for wrapped fallback names)
OFFICIAL_RULES = {"nanoka", "nanoka-span", "nanoka-derived", "nanoka-title", "nanoka-line", "nanoka-monster",
                  "nanoka-bracket", "glossary-official", "decision", "maintainer-rule", "composed-title", "bracketed",
                  "tagged"}
# Battle-report rule names (review round 3, V3-M02): the catalog modules that define buff and rule-target names, and the
# Global 2.3.7 / KO 2.3.1 tables whose keys are game terms of their own (NATIVE_TERMS and MISC hold analysis prose and
# ordinary words: 伤害, 层数, 冷却 ...).
RULE_NAME_CATALOG = re.compile(r"^auto\.services\.battle_report\.(?:buffs|characters|forks|mechanics|treatment)\.")
RULE_NAME_TABLES = ("OFFICIAL_TERMS", "CHARACTERS", "SUITS", "FORKS", "EXTRA_TERMS")

# Awakening and breakthrough notation (D-rules as amended by the maintainer on 2026-12-01: follow nanoka's notation).
# Awakening levels in Chinese: 零觉, 一觉..六觉 (not 一觉醒来, 'wake up'), 觉醒一..六, N级觉醒, N觉 and {n}觉.
AWAKENING_LEVEL_ZH = re.compile(r"零觉(?!醒)|([一二三四五六])觉(?!醒)|觉醒([一二三四五六])|(\d)级觉醒|(\d)觉(?!醒)|"
                                r"\{(\w*)\}觉(?!醒)")
# The withdrawn renderings of an awakening level in non-official Korean text, each with the level it names (group 1):
# Global 2.3.7 (the withdrawn rule) 一觉 = 돌파 효과 ①, 零觉 = 0돌파, 三觉共鸣 = 3돌파 공명; KO 2.3.1 一觉 = 1각성,
# 三觉共鸣 = 3각 공명, 觉醒一 = 각성 1; and the template forms {n}돌파 / {n}각성.
OLD_AWAKENING_LEVELS = (re.compile(r"돌파\s?효과\s?([①②③④⑤⑥])"),
                        re.compile(r"(?<![\w.%{])([0-6])\s?돌파"),
                        re.compile(r"(?<![\w.{])([0-6])\s?(?:각성|각(?![가-힣]))"),
                        re.compile(r"(?<![.\w])각성\s([1-6])(?![\d.%가-힣])"),
                        re.compile(r"(?<!Lv\.)\{(\w*)\}\s?(?:돌파|각성)"))
CIRCLED = "①②③④⑤⑥"
# A particle after a word that ended in a vowel (돌파, ①, ②, ...) and now ends in the consonant of 각성: its form after a
# final consonant (not ㄹ).  Longest first; only a particle that no other syllable follows is changed.
PARTICLE_AFTER_CONSONANT = {
    "를": "을", "가": "이", "는": "은", "와": "과", "로": "으로", "나": "이나", "랑": "이랑", "란": "이란", "며": "이며",
    "야": "이야", "다": "이다", "라": "이라", "였다": "이었다", "라는": "이라는", "라고": "이라고", "라면": "이라면",
    "라서": "이라서", "라도": "이라도", "로서": "으로서", "로써": "으로써", "로는": "으로는", "로도": "으로도",
    "로만": "으로만", "로의": "으로의", "와의": "과의", "와는": "과는", "와도": "과도", "야말로": "이야말로",
    "든지": "이든지", "든가": "이든가", "나마": "이나마"}
PARTICLE_AFTER = re.compile("(」?)(" + "|".join(sorted(set(PARTICLE_AFTER_CONSONANT) | set(PARTICLE_AFTER_CONSONANT.values()),
                                                     key=lambda p: (-len(p), p))) + ")(?![가-힣])")
# Runtime labels of the battle-report code (K02): awakening and breakthrough words that upstream 2.4.0 builds into longer
# labels no catalog line matches whole, so the term pass has to translate them (the projection leaves 狩（零觉） and
# Lv.80（突破前） to it).  Key -> (the glossary_240 row that gives its Korean, or None for the ko-KR pack's line of the
# suffix '（key）' itself; where the code builds it, src paths of upstream 2.4.0).
RUNTIME_LABELS = {
    "零觉": ("零觉", "services/battle_report/characters/zankou.py:463/:513 buff names f\"{name}（{form_label}）\", "
                    "form_label 零觉 (狩（零觉）, 惑（零觉）) or 觉醒一"),
    "零觉醒": ("零觉", "services/teams/axis_graduation/requests.py:23 '零觉醒与实际效果选择冲突' (a catalog line when it "
                     "stands alone); inside a longer text the longest-first scan would cut 零觉醒 into 'Lv.0 각성醒' with "
                     "零觉 alone, and the term pass showed 제로각성 without either (觉醒 = 각성, then 零 = 제로 standing "
                     "alone)"),
    "突破前": ("突破前", "features/battle_report/editing/change_summary.py:30/:33 and :63/:66 suffix （突破前） of "
                     "f\"Lv.{level}{suffix}\" and of the arc level template; features/static_catalog/domain_pages/forks/"
                     "profile.py:347 stage buttons"),
    "突破后": ("突破后", "features/battle_report/editing/change_summary.py:31/:33 and :65/:66 suffix （突破后） (as 突破前); "
                     "features/static_catalog/domain_pages/forks/profile.py:347"),
    "突破未知": (None, "features/battle_report/editing/change_summary.py:61/:66 suffix （突破未知） of the arc level template "
                      "'弧盘 Lv.{level}{suffix}/精{refinement}'"),
}
# The two kinds of official nanoka word: a K03 composition of a skill level-hint label is made of them (decisions.json
# desc_composed), and a decisions.json 'terms' entry (or an old_renderings entry with a ko) names one in its 'nanoka'
# record, the evidence refresh() needs to substitute it (coordinator ruling J02a); and how the coverage report counts
# the composed labels (apart from 'nanoka', which is nanoka's own text)
COMPOSED_KINDS = ("official name", "label word")
COMPOSED_SOURCE = "nanoka-composed (decision)"
# A nanoka level-hint label field and an ability's id field (the skill type is the id's last part: Skill, UltraSkill ...)
LABEL_FIELD = re.compile(r"^(character/\d+\.json):\.abilities\[(\d+)\]\.param_rows\[\d+\]\.label$")
ABILITY_ID_FIELD = re.compile(r"^(character/\d+\.json):\.abilities\[(\d+)\]\.id$")
# The last key of a nanoka name or title field (name, title, MonsterName, ability_name, element_name ...): the evidence
# an 'official name' record may point at besides a 「」 span or a whole field (coordinator ruling K05, fix round 6)
NAME_FIELD_KEY = re.compile(r"(?i)(?:name|title)$")
# Coordinator ruling J02a (fix round 5; K05 and K06, fix round 6): what refresh() may substitute in a non-official text.
# The same text stands in the module docstring, in decisions.json meta.policy and in reports/gamedata_coverage.md
# (tests/test_gamedata.py compares them); reports/integration.md quotes it.
J02A_RULE = (
    "In a non-official Korean text (a Global 2.3.7 / KO 2.3.1 description, level-hint label or value template, or the "
    "Global/KO wording of a name) refresh() substitutes only (1) official names: TERMS names resting on nanoka (the "
    "nanoka rules, glossary-official with its recorded nanoka evidence, a composed title of official parts, 「」 or a "
    "tag around one), the names nanoka writes in 「」 and the old_renderings names whose ko has checked nanoka "
    "evidence; (2) the maintainer notation rules (glossary_240 seed variants, the awakening and breakthrough "
    "notation); (3) label words, the words nanoka itself uses in its level-hint labels for the same Chinese word, and "
    "only in level-hint labels and value templates (a sentence rewords them). A decisions.json terms or old_renderings "
    "entry counts only through its 'nanoka' record: kind 'official name' or 'label word' and nanoka field paths whose "
    "zh and ko hold the word and its Korean, checked against the saved nanoka files; an official name's path is a "
    "name-like field (a name or title field, a 「」 span equal to the word, or a field whose whole Chinese text is the "
    "word), never a sentence, and a label word's path is a nanoka level-hint label. A hand decision without such a "
    "record is never substituted, and a TERMS name whose only evidence is a nanoka level-hint label is substituted "
    "only through such a recorded 'label word' decision.")
# K07 (fix round 6): what the term-pass forms of the reports are (coverage leftovers[].term_pass, rule_names
# names_with_chinese_left, todo.json term_pass, the runtime-label samples of the markdown)
TERM_PASS_NOTE = ("term-pass forms of this generator (its model of tr(): DESC or TERMS whole-text hit, longest-first "
                  "substitution, EXACT_ONLY and STRICT_KEYS), before the display's punctuation step: "
                  "src/i18n_display.py shows the Chinese marks ；。，、： and the full-width parentheses （） of a line "
                  "the term pass translated in Korean/ASCII form (fix round 5, J04; fix round 6, K03), so they are not "
                  "the forms the display shows")
GLOSSARY_CATEGORY = {"game:character": "character", "game:set": "suit", "game:fork": "fork", "game:arc": "fork",
                     "game:stat": "stat", "game:reaction": "term", "game:skill": "skill", "game:awakening": "awakening",
                     "game:resonance": "resonance", "game:mechanic": "term", "game:skill-or-mechanic": "term"}
NANOKA_ENTITY_CATEGORY = {"character": "character", "weapon": "fork", "monster": "monster", "char-abilities": "skill",
                          "char-awaken": "awakening", "char-resonance": "resonance", "noun": "term"}
GAME_CATEGORIES = {"character", "fork", "fork-effect", "suit", "drive", "stat", "skill", "awakening", "resonance",
                   "monster", "place", "item", "term", "element", "quality", "fork-type", "high-risk", "abyss"}
# Evidence classes of a nanoka JSON field, strongest first (review rounds 2/3, V2-N04/V3-N03).  An ability's own name
# or phase-title field (skill names and titles; awakening and resonance names) is the strongest evidence for a name;
# a voice line or a profile section (a chapter of the character story) is the weakest: 归巢 is the 1042 profile chapter
# 둥지, but the skill 「普通攻击：归巢」 = 「일반 공격: 귀소」; 重拳出击！ is the 1072 battle voice line 파워풀 펀치!, but
# 1010's skill title 「普通攻击：重拳出击！」 = 「일반 공격: 강펀치!」.
EVIDENCE_CLASSES = ("ability name or skill title", "other game text", "voice line or profile section")
ABILITY_FIELD = re.compile(r"^character/[^:]+\.json:\.(?:abilities|awaken|resonance)\[\d+\]\.(?:phases\[\d+\]\.)?name$")
VOICE_OR_PROFILE_FIELD = re.compile(r"^character/[^:]+\.json:\.(?:voices|profile_detail)[.\[]")


# ----------------------------------------------------------------------------------------------------------- utils
def normalise(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def plain(text: str) -> str:
    return TAG.sub("", text).strip()


def has_cjk(text: str) -> bool:
    return bool(CJK.search(text or ""))


def has_hangul(text: str) -> bool:
    return bool(HANGUL.search(text or ""))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def literal_tables(path: Path) -> dict[str, dict]:
    """Every top-level ``NAME = {...}`` dict literal of a Python file (later assignments win); never imported."""
    with warnings.catch_warnings():  # Global 2.3.7's source has invalid escapes in unrelated regex literals
        warnings.simplefilter("ignore", (DeprecationWarning, SyntaxWarning))
        tree = ast.parse(path.read_text(encoding="utf-8"))
    found: dict[str, dict] = {}
    for node in tree.body:
        target = node.targets[0] if isinstance(node, ast.Assign) and len(node.targets) == 1 else (
            node.target if isinstance(node, ast.AnnAssign) else None)
        if isinstance(target, ast.Name) and isinstance(node.value, ast.Dict):
            try:
                found[target.id] = ast.literal_eval(node.value)
            except ValueError:
                continue
    return found


def best(counter: collections.Counter) -> str:
    """Most frequent rendering; ties prefer Hangul, then the longer, then the smallest string (deterministic)."""
    return sorted(counter.items(), key=lambda kv: (-kv[1], 0 if has_hangul(kv[0]) else 1, -len(kv[0]), kv[0]))[0][0]


def common_prefix(items: list[str]) -> str:
    first, last = min(items), max(items)
    i = 0
    while i < len(first) and i < len(last) and first[i] == last[i]:
        i += 1
    return first[:i]


def common_suffix(items: list[str]) -> str:
    return common_prefix([s[::-1] for s in items])[::-1]


def evidence_rank(where: str | None) -> int:
    """Index into EVIDENCE_CLASSES of a nanoka evidence path ('character/1042.json:.profile_detail[3].name', also with
    a ' (rich-text tags removed)' / ' (name after the skill prefix)' note or a ' line 2' suffix)."""
    path = re.split(r" \(| line \d", where if isinstance(where, str) else "", maxsplit=1)[0]
    if ABILITY_FIELD.match(path):
        return 0
    if VOICE_OR_PROFILE_FIELD.match(path):
        return 2
    return 1


def evidence_paths(source) -> list[str]:
    """Every nanoka evidence path (a 'file.json:.field' string) a provenance entry rests on, nested ones included; the
    weaker match a stronger one outranked ('outranks') is not part of it."""
    if isinstance(source, dict):
        return [p for key, value in source.items() if key != "outranks" for p in evidence_paths(value)]
    if isinstance(source, list):
        return [p for value in source for p in evidence_paths(value)]
    return [source] if isinstance(source, str) and re.match(r"^[\w./-]+\.json:\.", source) else []


def name_like_field(path: str, zh: str, ko: str, pair: tuple[str, str]) -> bool:
    """Coordinator ruling K05 (fix round 6; V5-A N3): True when the nanoka field ``path`` (zh/ko ``pair``) can be the
    evidence of the official name ``zh`` = ``ko``: a name or title field (the last key of the path, without an index,
    ends in name or title: name, title, MonsterName, ability_name ...), a field that holds the word as a 「」 span on
    both sides (「zh」 in its zh and 「ko」 in its ko), or a field whose whole Chinese text is the word (rich-text tags
    removed).  A sentence is none: character/1003.json awaken[4].desc holds 冷却时间 = 쿨타임 only inside a sentence."""
    key = re.sub(r"(?:\[\d+\])+$", "", path.rsplit(":", 1)[-1].rsplit(".", 1)[-1])
    text_zh, text_ko = plain(normalise(pair[0])), plain(normalise(pair[1]))
    return bool(NAME_FIELD_KEY.search(key)) or (f"「{zh}」" in text_zh and f"「{ko}」" in text_ko) or text_zh == zh


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def dump_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def withdrawn_awakening_forms(zh: str, ko: str) -> list[str]:
    """The withdrawn awakening and breakthrough renderings (D-rules as amended on 2026-12-01) left in the Korean ``ko``
    of ``zh``: 돌파 효과 (觉醒效果 = 각성 효과, 一觉 = Lv.1 각성), an awakening level written N돌파, N각성, N각 or
    각성 N, more 레벨 돌파 than zh has 等级突破 (突破 = 돌파), more 돌파 than zh has 破 (突破, or another word:
    破袭战术 = 돌파 전술) and fewer 각성 than zh has 觉醒 (觉醒 = 각성)."""
    found = []
    if re.search(r"돌파\s?효과", ko) and "突破效果" not in zh:
        found.append("돌파 효과")
    if OLD_AWAKENING_LEVELS[1].search(ko) or OLD_AWAKENING_LEVELS[4].search(ko):
        found.append("N돌파")
    if AWAKENING_LEVEL_ZH.search(zh) and (OLD_AWAKENING_LEVELS[2].search(ko) or OLD_AWAKENING_LEVELS[3].search(ko)):
        found.append("N각성")
    if ko.count("레벨 돌파") > zh.count("等级突破"):
        found.append("레벨 돌파")
    if ko.count("돌파") > zh.count("破"):
        found.append("돌파")
    if ko.count("각성") < zh.count("觉醒"):
        found.append("각성")
    return found


# ---------------------------------------------------------------------------------------------------------- nanoka
class Nanoka:
    """zh/ko pairs from nanoka 1.5.4 JSON: the same JSON path in the zh and the ko file holds the same game text.

    Every rendering keeps the path of its strongest evidence (EVIDENCE_CLASSES, then the first path in file order), so
    a lookup names the field its Korean really comes from and a stronger field outranks a voice line or a profile
    section (V2-N04/V3-N03)."""

    INDEX_FILES = ("character.json", "weapon.json", "monster.json")

    def __init__(self, roots: list[Path]):
        self.exact: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        # zh -> ko -> (evidence rank, path) of the strongest field with that rendering
        self.where: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        self.untranslated: dict[str, str] = {}
        self.lines: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.line_evidence: dict[str, str] = {}
        self.spans: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.span_where: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        self.plain_exact: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.plain_where: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        # '<skill prefix>：<name>' titles: the sub-skill name and the Korean after the official prefix
        self.title_parts: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.title_heads: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.title_where: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        # 「name」 references of zh/ko pairs with as many 「」 on each side, aligned by position (R09 check)
        self.brackets: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.bracket_where: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        self.bracket_alone: set[tuple[str, str]] = set()
        # the name before the colon of such a 「head：tail」 reference (「恶魔之血：诅咒」 = 「악마의 피: 저주」 names
        # 恶魔之血 = 악마의 피); read only for the battle-report rule-name parts (V3-M02), not by the R09 checks
        self.bracket_heads: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        self.bracket_head_where: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        self.pairs: list[tuple[str, str]] = []
        self.pair_where: list[str] = []  # the evidence path of each pair (derived names report their source texts)
        # every string field of the zh/ko files by its evidence path ('character/1057.json:.abilities[1].id'), as read;
        # a decisions.json evidence path is checked against it (compose_label)
        self.by_path: dict[str, tuple[str, str]] = {}
        self.files: list[str] = []
        self.entities: dict[str, dict[str, tuple[str, str]]] = collections.defaultdict(dict)
        # name -> (segment evidence, template evidence, strongest source text of each rendering)
        self._derived: dict[str, tuple[collections.Counter, collections.Counter, dict[str, tuple[int, str]]]] = {}
        self._number_index: dict[str, list[str]] | None = None
        seen: set[str] = set()
        for root in [r for r in roots if r.is_dir()]:
            zh_root = root / "zh"
            for zf in sorted(zh_root.rglob("*.json"), key=lambda p: p.relative_to(zh_root).as_posix()):
                rel = zf.relative_to(zh_root).as_posix()
                kf = root / "ko" / rel
                if rel in seen or not kf.is_file():
                    continue
                seen.add(rel)
                self.files.append(f"{{zh,ko}}/{rel}")
                zd, kd = read_json(zf), read_json(kf)
                self._walk(zd, kd, rel, "")
                self._entities(rel, zd, kd)
            for name in self.INDEX_FILES:
                index = root / name
                if name in seen or not index.is_file():
                    continue
                seen.add(name)
                self.files.append(name)
                for ident, entry in read_json(index).items():
                    if isinstance(entry.get("zh"), str) and isinstance(entry.get("ko"), str):
                        self._add(entry["zh"], entry["ko"], f"{name}:{ident}")
                        self.entities[name.split(".")[0]][ident] = (normalise(entry["zh"]), normalise(entry["ko"]))
        self.files.sort()

    @staticmethod
    def _note(table: dict[str, dict[str, tuple[int, str]]], zh: str, ko: str, where: str) -> None:
        """Keep the strongest evidence path of the rendering zh -> ko (the first one of its class)."""
        rank = evidence_rank(where)
        known = table[zh].get(ko)
        if known is None or rank < known[0]:
            table[zh][ko] = (rank, where)

    @staticmethod
    def strongest(counter: collections.Counter, where: dict[str, tuple[int, str]]) -> tuple[str, str, int]:
        """(rendering, its evidence path, its evidence rank): the strongest evidence class first, then the most frequent
        rendering of that class (best())."""
        rank = min(where[ko][0] for ko in counter)
        choice = best(collections.Counter({ko: n for ko, n in counter.items() if where[ko][0] == rank}))
        return choice, where[choice][1], rank

    def _add(self, zh: str, ko: str, where: str) -> None:
        zh_n, ko_n = normalise(zh), normalise(ko)
        if not has_cjk(zh_n):
            return
        if ko_n == zh_n or not (has_hangul(ko_n) or not has_cjk(ko_n)):
            self.untranslated.setdefault(zh_n, where)
            return
        self.exact[zh_n][ko_n] += 1
        self._note(self.where, zh_n, ko_n, where)
        zh_p, ko_p = plain(zh_n), plain(ko_n)
        self.pairs.append((zh_p, ko_p))
        self.pair_where.append(where)
        if zh_p != zh_n and has_cjk(zh_p):
            self.plain_exact[zh_p][ko_p] += 1
            self._note(self.plain_where, zh_p, ko_p, f"{where} (rich-text tags removed)")
        title, title_ko = TITLE_SPLIT.match(zh_p), KO_TITLE_SPLIT.match(ko_p)
        if title and title_ko and has_cjk(title.group(2)):
            head_ko, tail_ko = title_ko.group(1).strip(), title_ko.group(2).strip()
            if head_ko and tail_ko and has_hangul(tail_ko) and not has_cjk(tail_ko):
                self.title_parts[title.group(2).strip()][tail_ko] += 1
                self.title_heads[title.group(1)][head_ko] += 1
                self._note(self.title_where, title.group(2).strip(), tail_ko, f"{where} (name after the skill prefix)")
        zr, kr = BRACKET_REF.findall(zh_p), BRACKET_REF.findall(ko_p)
        if zr and len(zr) == len(kr):
            for a, b in zip(zr, kr):
                a, b = a.strip(), b.strip()
                if has_cjk(a) and has_hangul(b) and not has_cjk(b):
                    named = [(a, b)]
                    # 「承轨反击：裁灭」 = 「반격기: 종말」 also names 裁灭 = 종말
                    za, ka = re.split("[:：]", a), re.split("[:：]", b)
                    if len(za) == len(ka) == 2 and has_cjk(za[1]) and ka[1].strip():
                        named.append((za[1].strip(), ka[1].strip()))
                    if len(za) == len(ka) == 2 and has_cjk(za[0]) and has_hangul(ka[0]) and not has_cjk(ka[0]):
                        self.bracket_heads[za[0].strip()][ka[0].strip()] += 1
                        self._note(self.bracket_head_where, za[0].strip(), ka[0].strip(), where)
                    for name, korean in named:
                        self.brackets[name][korean] += 1
                        self._note(self.bracket_where, name, korean, where)
                        if len(zr) == 1:
                            self.bracket_alone.add((name, korean))  # no other 「」 the Korean could have reordered
        zl, kl = zh_n.split("\n"), ko_n.split("\n")
        if len(zl) > 1 and len(zl) == len(kl):
            for index, (a, b) in enumerate(zip(zl, kl)):
                a, b = a.strip(), b.strip()
                if has_cjk(a) and b and b != a and (has_hangul(b) or not has_cjk(b)):
                    self.lines[a][b] += 1
                    self.line_evidence.setdefault(a, f"{where} line {index + 1}")
        # rich-text spans: same tag sequence in zh and ko -> the inner texts are the same term
        zs, ks = SPAN.findall(zh_n), SPAN.findall(ko_n)
        if zs and len(zs) == len(ks) and [t for t, _ in zs] == [t for t, _ in ks]:
            for (_t, a), (_u, b) in zip(zs, ks):
                a, b = a.strip(), b.strip()
                if has_cjk(a) and b and has_hangul(b) and not has_cjk(b):
                    self.spans[a][b] += 1
                    self._note(self.span_where, a, b, where)

    SKIP_FIELDS = ("char_tags",)  # role tags ('追加攻击' = '추가 공격형') are labels, not the game term

    def _walk(self, a, b, where: str, path: str) -> None:
        if isinstance(a, dict) and isinstance(b, dict):
            for key in a:
                if key in b and key not in self.SKIP_FIELDS:
                    self._walk(a[key], b[key], where, f"{path}.{key}")
        elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
            for index, (x, y) in enumerate(zip(a, b)):
                self._walk(x, y, where, f"{path}[{index}]")
        elif isinstance(a, str) and isinstance(b, str):
            self.by_path[f"{where}:{path}"] = (a, b)
            self._add(a, b, f"{where}:{path}")

    def _entities(self, rel: str, zd, kd) -> None:
        if not (rel.startswith("character/") and isinstance(zd, dict)):
            return
        cid = rel.split("/")[1].split(".")[0]
        for kind in ("abilities", "awaken", "resonance"):
            for index, (a, b) in enumerate(zip(zd.get(kind) or [], kd.get(kind) or [])):
                if isinstance(a.get("name"), str) and isinstance(b.get("name"), str):
                    key = a.get("id") or f"{cid}:{kind}:{index}"
                    self.entities[f"char-{kind}"][f"{cid}:{key}"] = (normalise(a["name"]), normalise(b["name"]))
                for p_index, (pa, pb) in enumerate(zip(a.get("phases") or [], b.get("phases") or [])):
                    if isinstance(pa.get("name"), str) and isinstance(pb.get("name"), str):
                        self.entities["char-abilities"][f"{cid}:{a.get('id')}:phase{p_index}"] = (
                            normalise(pa["name"]), normalise(pb["name"]))
        for key, noun in (zd.get("nouns") or {}).items():
            other = (kd.get("nouns") or {}).get(key) or {}
            if isinstance(noun.get("title"), str) and isinstance(other.get("title"), str):
                self.entities["noun"][f"{cid}:{key}"] = (normalise(noun["title"]), normalise(other["title"]))

    def lookup(self, zh: str, tags_removed: bool = False) -> tuple[str | None, str | None, int]:
        """(Korean, evidence path, number of renderings) of a nanoka text; with ``tags_removed`` also the text
        of a rich-text nanoka field without its tags (the evidence then names that field).  The strongest evidence
        class wins (EVIDENCE_CLASSES: an ability name or skill title, then any other field, then a voice line or a
        profile section), within a class the same field before the field without tags, then the most frequent
        rendering (best()); the evidence is the path of the chosen rendering."""
        tables = [(self.exact.get(zh), self.where.get(zh))]
        if tags_removed:
            tables.append((self.plain_exact.get(zh), self.plain_where.get(zh)))
        found = None
        for counter, where in tables:
            if counter:
                choice, path, rank = self.strongest(counter, where)
                if found is None or rank < found[2]:
                    found = (choice, path, rank, len(counter))
        if found is None:
            return None, None, 0
        return found[0], found[1], found[3]

    def voice_or_profile(self, zh: str) -> dict[str, str]:
        """Renderings of zh whose same-field evidence (the whole field, or the field without rich-text tags) is only
        voice lines or profile sections, with the path (the weakest evidence class; the coverage report lists the TERMS
        names that have one)."""
        out = {}
        for table in (self.where, self.plain_where):
            for ko, (rank, path) in sorted((table.get(zh) or {}).items()):
                if rank == len(EVIDENCE_CLASSES) - 1:
                    out.setdefault(ko, path)
        return out

    def title_part(self, name: str) -> tuple[str, dict] | None:
        """Korean of a sub-skill name that nanoka only has inside a '<skill prefix>：<name>' title, when the
        Korean prefix of that title is the usual one for the Chinese prefix.  Renderings of the strongest evidence
        class decide (an ability's phase title before any other title-shaped field)."""
        counter = self.title_parts.get(name)
        if not counter:
            return None
        where = self.title_where[name]
        rank = min(where[ko][0] for ko in counter)
        strongest = collections.Counter({ko: n for ko, n in counter.items() if where[ko][0] == rank})
        choice = best(strongest)
        if len(strongest) > 1 and strongest[choice] < 2:
            return None
        return choice, {"rule": "nanoka-title", "evidence": where[choice][1], "variants": len(counter)}

    def line(self, text: str) -> tuple[str, dict] | None:
        """Korean of a text that nanoka has as a whole line of an equally long multi-line zh/ko pair."""
        counter = self.lines.get(text)
        if not counter:
            return None
        choice = best(counter)
        if len(counter) > 1 and counter[choice] < 2:
            return None
        return choice, {"rule": "nanoka-line", "evidence": self.line_evidence.get(text), "variants": len(counter)}

    def bracket(self, name: str) -> str | None:
        """How nanoka writes 「name」: the Korean of its aligned 「」 references - the most frequent rendering when it
        occurs at least twice, or a single one from a text with no other 「」 reference - else None."""
        counter = self.brackets.get(name)
        if not counter:
            return None
        choice = best(counter)
        if counter[choice] < 2 and (len(counter) > 1 or (name, choice) not in self.bracket_alone):
            return None
        return choice

    def bracket_evidence(self, name: str) -> tuple[str, str] | None:
        """(Korean, evidence path) of a name nanoka writes in 「」 (bracket()), or of the name before the colon of a
        「head：tail」 reference nanoka writes the same way at least twice, or in one text only (bracket_heads:
        「恶魔之血：诅咒」 = 「악마의 피: 저주」, console.json psyche.name and five item texts, names 恶魔之血 = 악마의 피)."""
        korean = self.bracket(name)
        if korean is not None:
            return korean, self.bracket_where[name][korean][1]
        counter = self.bracket_heads.get(name)
        if not counter:
            return None
        choice = best(counter)
        if counter[choice] < 2 and len(counter) > 1:
            return None
        return choice, f"{self.bracket_head_where[name][choice][1]} (the name before the colon of a 「」 name)"

    def compose_lines(self, zh: str) -> str | None:
        """A multi-line DB text whose every CJK line is a line of an equally long nanoka zh/ko pair."""
        lines = zh.split("\n")
        if len(lines) < 2:
            return None
        out = []
        for line in lines:
            line = line.strip()
            if not has_cjk(line):
                out.append(line)
                continue
            if self.exact.get(line):
                out.append(self.strongest(self.exact[line], self.where[line])[0])
            elif self.lines.get(line):
                out.append(best(self.lines[line]))
            else:
                return None
        return "\n".join(out)

    def number_index(self) -> dict[str, list[str]]:
        """nanoka zh texts by shape (every number written '#')."""
        if self._number_index is None:
            self._number_index = collections.defaultdict(list)
            for key in sorted(self.exact):
                if NUMBER.search(key):
                    self._number_index[NUMBER.sub("#", key)].append(key)
        return self._number_index

    def with_numbers(self, zh: str) -> tuple[str, str] | None:
        """A DB text that differs from a nanoka text only in its numbers (refinement levels 2-5 of an arc whose
        nanoka entry shows level 1): the nanoka Korean with the numbers mapped one to one.  Returns (ko, evidence)."""
        numbers = NUMBER.findall(zh)
        if not numbers:
            return None
        for source in self.number_index().get(NUMBER.sub("#", zh), []):
            mapping: dict[str, str] = {}
            for old, new in zip(NUMBER.findall(source), numbers):
                if mapping.setdefault(old, new) != new:
                    break
            else:
                ko, path, _rank = self.strongest(self.exact[source], self.where[source])
                if not set(NUMBER.findall(source)) <= set(NUMBER.findall(ko)):
                    continue  # the Korean writes a number differently (1,000 ...): no safe one-to-one mapping
                return NUMBER.sub(lambda m: mapping.get(m.group(0), m.group(0)), ko), path
        return None

    def with_placeholders(self, zh: str) -> tuple[str, str, int] | None:
        """A value template ('{0}%生命上限', '每段{0}%') that nanoka has with numbers in its {n} slots ('8%生命上限' =
        'HP 상한의 8%'): the nanoka Korean with those numbers written back as the placeholders.  A literal number of the
        template must be the same in nanoka, a nanoka number must fill one slot only and occur in the Korean as often as
        in the Chinese; the most frequent result wins (at least twice when nanoka writes the shape in several ways).
        Returns (ko, evidence, number of renderings)."""
        if not PLACEHOLDER.search(zh):
            return None
        slots = SLOT.findall(zh)
        found: collections.Counter = collections.Counter()
        evidence: dict[str, str] = {}
        for source in self.number_index().get(SLOT.sub("#", zh), []):
            numbers = NUMBER.findall(source)
            pairs = list(zip(numbers, slots))
            literal = {old for old, new in pairs if not PLACEHOLDER.fullmatch(new)}
            filled = [old for old, new in pairs if PLACEHOLDER.fullmatch(new)]
            mapping = dict((old, new) for old, new in pairs if PLACEHOLDER.fullmatch(new))
            if len(numbers) != len(slots) or any(old != new for old, new in pairs if not PLACEHOLDER.fullmatch(new)) \
                    or literal & set(filled) or len(set(filled)) != len(filled) or \
                    len(set(mapping.values())) != len(mapping):
                continue  # not one nanoka number per placeholder, or a literal number differs
            ko, path, _rank = self.strongest(self.exact[source], self.where[source])
            if collections.Counter(n for n in NUMBER.findall(ko) if n in mapping) != collections.Counter(filled):
                continue  # the Korean writes a number differently, or one of them twice: no safe mapping
            result = NUMBER.sub(lambda m: mapping.get(m.group(0), m.group(0)), ko)
            found[result] += 1
            evidence.setdefault(result, path)
        if not found:
            return None
        choice = best(found)
        if len(found) > 1 and found[choice] < 2:
            return None
        return choice, f"{evidence[choice]} with this template's placeholders in its number slots", len(found)

    def derived(self, name: str) -> tuple[collections.Counter, collections.Counter, dict[str, tuple[int, str]]]:
        """(segment evidence, template evidence, strongest source text of each rendering) for a name inside longer
        nanoka texts."""
        if name in self._derived:
            return self._derived[name]
        segments: collections.Counter = collections.Counter()
        sources: dict[str, dict[str, tuple[int, str]]] = collections.defaultdict(dict)
        contexts: set[tuple[str, str]] = set()
        for (zh, ko), where in zip(self.pairs, self.pair_where):
            if name not in zh or zh == name:
                continue
            # pieces between 「」 and · separators, paired by position when both texts have the same structure
            zp, kp = SEGMENT_SPLIT.split(zh), SEGMENT_SPLIT.split(ko)
            if len(zp) > 1 and len(zp) == len(kp) and SEGMENT_SPLIT.findall(zh) == SEGMENT_SPLIT.findall(ko):
                for a, b in zip(zp, kp):
                    a, b = a.strip(), b.strip(" \t")
                    if a == name and b and not has_cjk(b):
                        segments[b] += 1
                        self._note(sources, name, b, where)
            if zh.count(name) == 1:
                head, tail = zh.split(name)
                contexts.add((head, tail))
        template: collections.Counter = collections.Counter()
        for head, tail in sorted(contexts):
            if not (head or tail):
                continue
            family: dict[str, str] = {}
            family_where: dict[str, str] = {}
            for (zh, ko), where in zip(self.pairs, self.pair_where):
                if len(zh) > len(head) + len(tail) and zh.startswith(head) and zh.endswith(tail):
                    filler = zh[len(head):len(zh) - len(tail)]
                    if has_cjk(filler) and filler not in family:
                        family[filler] = ko
                        family_where[filler] = where
            if name not in family or len(family) < 2:
                continue
            fillers = list(family)
            if common_prefix(fillers) or common_suffix(fillers):
                continue  # the shared zh affix would be absorbed into the ko context
            kos = list(family.values())
            prefix, suffix = "", ""
            if head:
                prefix = common_prefix(kos)
                cut = max((i for i, ch in enumerate(prefix) if ch in BOUNDARY), default=-1)
                if cut < 0:
                    continue
                prefix = prefix[:cut + 1]
            if tail:
                suffix = common_suffix(kos)
                cut = min((i for i, ch in enumerate(suffix) if ch in BOUNDARY), default=-1)
                if cut < 0:
                    continue
                suffix = suffix[cut:]
            ko = family[name]
            middle = ko[len(prefix):len(ko) - len(suffix)].strip(" ·")
            if "<" in middle or ">" in middle:
                continue
            if tail.startswith("的") and middle.endswith(KO_PARTICLE_AFTER_DE):
                middle = middle[:-1]
            if middle and not has_cjk(middle) and len(middle) <= 4 * len(name) + 8:
                template[middle] += 1
                self._note(sources, name, middle, family_where[name])
        self._derived[name] = (segments, template, dict(sources.get(name) or {}))
        return self._derived[name]


# ------------------------------------------------------------------------------------------------------ simulation
class Translator:
    """Model of the consumer's tr() (KO 2.3.1 semantics on the 2.4.0 contract): whole-text hit, longest-first
    multi-character substitution, then EXACT_ONLY keys only where they stand alone (STRICT_KEYS: non-word boundary)."""

    def __init__(self, terms: dict[str, str], exact_only: set[str], strict: set[str], desc: dict[str, str]):
        self.terms, self.desc = terms, desc
        multi = sorted((k for k in terms if k not in exact_only), key=lambda k: (-len(k), k))
        self.pattern = re.compile("|".join(re.escape(k) for k in multi)) if multi else None
        loose = sorted((k for k in exact_only if k not in strict), key=lambda k: (-len(k), k))
        strict_keys = sorted((k for k in exact_only if k in strict), key=lambda k: (-len(k), k))
        self.loose = re.compile(f"(?<![{CJK_CLASS}])(?:" + "|".join(map(re.escape, loose)) +
                                f")(?![{CJK_CLASS}])") if loose else None
        bound = f"\\w{CJK_CLASS}\uac00-\ud7a3"
        self.strict = re.compile(f"(?<![{bound}])(?:" + "|".join(map(re.escape, strict_keys)) +
                                 f")(?![{bound}])") if strict_keys else None

    def tr(self, text: str) -> str:
        if not has_cjk(text):
            return text
        hit = self.terms.get(text)
        if hit is None:
            hit = self.desc.get(normalise(text))
        if hit is not None:
            return hit
        out = self.pattern.sub(lambda m: self.terms[m.group(0)], text) if self.pattern else text
        if has_cjk(out) and self.loose is not None:
            out = self.loose.sub(lambda m: self.terms[m.group(0)], out)
        if has_cjk(out) and self.strict is not None:
            out = self.strict.sub(lambda m: self.terms[m.group(0)], out)
        return out


# ----------------------------------------------------------------------------------------------------- generator
class Generator:
    def __init__(self, work: Path):
        self.work = work
        self.sweep = read_json(ROOT / "data" / "game_ko" / "sweep_240.json")
        self.decisions = read_json(ROOT / "data" / "game_ko" / "decisions.json")
        self.nanoka = Nanoka([work / "l10n-240" / "data" / "nanoka" / "1.5.4", ROOT / "data" / "nanoka-cache" / "1.5.4"])
        glossary = read_json(work / "l10n-240" / "data" / "glossary_240.json")
        self.glossary: dict[str, dict] = glossary["terms"]
        seed_variants: dict[str, list] = glossary["meta"].get("seed_variants", {})
        self.rules = set(seed_variants)
        # Maintainer term rules for non-official text (TERMS fallback names, Global/KO DESC): the glossary's ko and
        # every other seed variant or rejected rendering of the term.  Variants the glossary accepts as alternatives
        # (队伍 = 파티, 组件 = 구성 요소) are not rejected.
        self.rule_variants: dict[str, tuple[str, tuple[str, ...]]] = {}
        for zh, variants in sorted(seed_variants.items()):
            entry = self.glossary.get(zh) or {}
            preferred = entry.get("ko") or variants[0]
            accepted = set(entry.get("alternatives") or []) | set(entry.get("variants") or [])
            wrong = {v for v in list(variants[1:]) + list(entry.get("rejected") or [])
                     if isinstance(v, str) and v and v != preferred and v not in accepted}
            if wrong:
                self.rule_variants[zh] = (preferred, tuple(sorted(wrong, key=lambda s: (-len(s), s))))
        # the awakening and breakthrough rule terms (觉醒, 突破, 一觉..六觉, 觉醒一..六; and the runtime labels 零觉 and
        # 零觉醒, K02): their decided forms are part of the withdrawn ones (돌파 in 레벨 돌파), so refresh() rewrites them
        # by awakening_notation(), not by masking, and the outdated-name check leaves them to that pass
        self.awakening_family = {zh for zh in seed_variants if "觉" in zh or "突破" in zh} | \
            {key for key in RUNTIME_LABELS if "觉" in key}
        # TERMS names that are 觉醒 or 突破 itself with a word after it (the runtime labels 突破前, 突破后, 突破未知):
        # awakening_notation() counts them as the term and never masks their Korean (돌파 전 is inside the withdrawn
        # 레벨 돌파 전 of Global 2.3.7)
        self.notation_self = {"觉醒", "突破"} | {key for key in RUNTIME_LABELS if key.startswith(("觉醒", "突破"))}
        global_src = work / "NTE-Drive-Calc-Global" / "src"
        ko_src = work / "ko-source-2.3.1" / "extracted" / "NTE_Drive_Calc_2.3.1_KO_source" / "src"
        self.tables = {"global": literal_tables(global_src / "i18n_display.py"),
                       "ko231": literal_tables(ko_src / "i18n_display.py")}
        self.desc_tables = {
            "global": {normalise(k): normalise(v) for k, v in literal_tables(global_src / "i18n_desc.py")["DESC"].items()},
            "ko231": {normalise(k): normalise(v) for k, v in literal_tables(ko_src / "i18n_desc.py")["DESC"].items()},
        }
        zh_cat = read_json(work / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json")["messages"]
        ko_cat = read_json(work / "l10n-240" / "packs" / "ko-KR.json")["messages"]
        self.catalog = [(k, zh_cat[k], ko_cat.get(k)) for k in sorted(zh_cat)]
        self.pack_exact: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        for _key, zh, ko in self.catalog:
            if isinstance(ko, str) and has_cjk(zh) and "{" not in zh and ko != zh:
                self.pack_exact[normalise(zh)][normalise(ko)] += 1
        self.strings: list[dict] = self.sweep["strings"]
        self.by_text = {s["text"]: s for s in self.strings}
        # monster blueprint of the abyss pool names (abyss_monster_pool_entry.monster_class_path): the pool spells some
        # names differently from monster_catalog and nanoka (售货附电灵 = mon_016_BP = nanoka 贩售机附电灵)
        self.monster_blueprints: dict[str, set[str]] = collections.defaultdict(set)
        for record in self.strings:
            for occurrence in record["occurrences"]:
                found = re.search(r"monster_class_path=[^,]*/([A-Za-z0-9_]+?)(?:_Red|_Blue)?_Abyss\.", occurrence[2])
                if found:
                    self.monster_blueprints[record["text"]].add(found.group(1))
        self.exe_names = set(self.decisions["exe_todo"]["names"])
        self.prov_terms: dict[str, dict] = {}
        self.prov_desc: dict[str, dict] = {}
        self.rejected: dict[str, dict] = {}
        self.overlap: list[str] = []
        self.stale: list[dict] = []
        self.terms: dict[str, str] = {}
        self.categories: dict[str, str] = {}
        self.kept_desc: dict[str, dict] = {}  # D-desc: description text kept Chinese -> {forms, reason}
        self.rule_name_report: dict = {}  # V3-M02: battle-report rule names and the parts added (add_rule_name_parts)
        self.runtime_label_report: dict = {}  # K02: the runtime labels and their guards (check_runtime_labels)
        self._abilities: dict[str, tuple[str, int]] | None = None  # nanoka ability id -> (character file, index)
        self.exact_only: set[str] = set()
        self._owner_pattern: re.Pattern[str] | None = None
        self._owner_first: dict[str, tuple[int, ...]] = {}
        self._bracket_first: dict[str, tuple[int, ...]] | None = None
        self._outside_labels: str | None = None  # the display strings that are no level-hint label (J01)
        self._label_texts: set[str] | None = None  # the level-hint labels and value templates (J02a label words)

    # --- helpers ------------------------------------------------------------------------------------------
    @staticmethod
    def name_variants(text: str) -> list[str]:
        """The DB name itself (tags removed), its 「」-less form and the bare sub-skill name of a skill title."""
        out = []
        base = plain(text)
        if " · " in base:
            return out  # a composite label of several names ('海特洛市 · Normal'): its parts are the keys
        if has_cjk(base):
            out.append(base)
        match = BRACKETED.match(base)
        if match and has_cjk(match.group(1)):
            out.append(match.group(1))
        for sep in ("：", ":"):
            head, found, tail = base.partition(sep)
            if found and head in SKILL_PREFIXES and has_cjk(tail):
                out.append(tail.strip())
        return out

    @staticmethod
    def row_owner(record: dict) -> set[str]:
        owners = set()
        for _db, column, row, *_ in record["occurrences"]:
            m = re.search(r"character_id=(\d+)", row)
            if m:
                owners.add(m.group(1))
            m = re.search(r"ability_id=GA_([A-Za-z]+)", row)
            if m:
                owners.add("GA_" + m.group(1))
            m = re.search(r"(fork_[A-Za-z0-9]+)", row)
            if m:
                owners.add(m.group(1))
        return owners

    def is_exe_only(self, record: dict) -> bool:
        if record["text"] in self.exe_names:
            return True
        owners = self.row_owner(record)
        return bool(owners) and owners <= {"1074", "GA_Exe"}

    @staticmethod
    def is_nanoka_only_text(record: dict) -> bool:
        """A skill sentence (title, description, short, unlock or flavour text) or an awakening or resonance
        description: nanoka text or a decision only (D-src, review round 2 N01)."""
        return bool(set(record["categories"]) & NANOKA_ONLY_TEXTS)

    @staticmethod
    def is_skill_label(record: dict) -> bool:
        """A skill level-hint label or value template that is no skill sentence as well: nanoka, then the Global 2.3.7
        wording, then the KO 2.3.1 wording, else Chinese as a whole (D-src as amended on 2026-12-01)."""
        categories = set(record["categories"])
        return bool(categories & SKILL_LABEL_TEXTS) and not categories & NANOKA_ONLY_TEXTS

    # --- candidates ---------------------------------------------------------------------------------------
    def candidates(self) -> dict[str, str]:
        dec = self.decisions
        cands: dict[str, str] = {}
        for record in self.strings:
            kinds, cats = set(record["kinds"]), record["categories"]
            category = None
            if "name" in kinds:
                category = next((c for c in cats if c in CATEGORY_OF_SWEEP), None)
            elif "payload" in kinds and not kinds & {"desc", "label"} and set(cats) & PAYLOAD_NAME_CATEGORIES:
                category = sorted(set(cats) & PAYLOAD_NAME_CATEGORIES)[0]
            elif "desc" in kinds and "skill-title" in cats:
                category = "skill-title"
            if category is None:
                continue
            category = CATEGORY_OF_SWEEP.get(category, category)
            for key in self.name_variants(record["text"]):
                if key not in cands or CATEGORY_PRIORITY.index(category) < CATEGORY_PRIORITY.index(cands[key]):
                    cands[key] = category
        corpus = "\n".join(r["text"] for r in self.strings if set(r["kinds"]) - {"internal"})
        for kind, entries in sorted(self.nanoka.entities.items()):
            category = NANOKA_ENTITY_CATEGORY.get(kind, "term")
            for _ident, (zh, _ko) in sorted(entries.items()):
                for key in self.name_variants(zh):
                    if category in ("character", "fork") or key in corpus:
                        cands.setdefault(key, category)
        # highlighted terms of the game text (<An>暗属性异能伤害</>, <hot ...>「信号强度」</> ...) found in 2.4.0 text;
        # italic flavour sentences are spans too but not terms
        for key in sorted(self.nanoka.spans):
            for variant in self.name_variants(key):
                if 1 < len(variant) <= 16 and not SENTENCE.search(variant) and variant in corpus:
                    cands.setdefault(variant, "term")
        for key, entry in sorted(self.glossary.items()):
            cat = entry.get("category") or ""
            if cat in GLOSSARY_CATEGORY:
                cands.setdefault(key, GLOSSARY_CATEGORY[cat])
        for key in sorted(self.rules):
            cands.setdefault(key, "term")
        for tables in self.tables.values():
            for group, category in (("CHARACTERS", "character"), ("SUITS", "suit"), ("FORKS", "fork"),
                                    ("ATTRIBUTES", "stat"), ("REACTIONS", "term"), ("OFFICIAL_TERMS", "skill")):
                for key in sorted(tables.get(group, {})):
                    cands.setdefault(key, category)
        for key, category in dec["terms_allow"]["keys"].items():
            cands.setdefault(key, category)
        for key in RUNTIME_LABELS:
            cands.setdefault(key, "term")
        for key, entry in dec["terms"].items():
            cands[key] = entry["category"]
        for key in self.exe_names:
            cands[key] = "exe-todo"
        return cands

    # --- TERMS --------------------------------------------------------------------------------------------
    def build_terms(self) -> tuple[dict[str, str], dict[str, str]]:
        deny = set(self.decisions["terms_deny"]["keys"])
        terms: dict[str, str] = {}
        categories: dict[str, str] = {}
        for key, category in sorted(self.candidates().items()):
            if not has_cjk(key) or key in deny:
                continue
            value, source = self.resolve_term(key, category)
            if value is None:
                if source:
                    self.rejected[key] = {"category": category, **source}
                continue
            terms[key] = value
            categories[key] = category
            self.prov_terms[key] = source
        return terms, categories

    def resolve_term(self, key: str, category: str) -> tuple[str | None, dict]:
        dec = self.decisions
        single = len(key) == 1
        if key in dec["terms"]:
            source = {"rule": "decision", "evidence": dec["terms"][key]["evidence"]}
            checked = self.decision_evidence(key)  # J02a: what refresh() may substitute it as (refresh_kind)
            return dec["terms"][key]["ko"], {**source, "nanoka": checked} if checked else source
        if key in self.exe_names:
            return key, {"rule": "exe-todo", "evidence": dec["exe_todo"]["reason"]}
        if key in RUNTIME_LABELS:
            return self.runtime_label(key)
        gl = self.glossary.get(key)
        if key in self.rules and gl:
            return gl["ko"], {"rule": "maintainer-rule", "evidence": "glossary_240 meta.seed_variants"}
        if gl and gl.get("status") == "kept-chinese":
            # nanoka outranks the glossary's kept-chinese status (潜影 = 잠영: nanoka ko/character/1008.json
            # abilities[1].phases[0].desc '与「潜影」模式类似' = '「잠영」 모드와 유사하게')
            official = None if single else self.nanoka_name(key)
            if official is not None:
                return official
            return key, {"rule": "kept-chinese", "evidence": f"glossary_240 ({gl.get('rule')}); no nanoka evidence"}
        wrapped = re.fullmatch(r"(<[A-Za-z]+>)(.+?)(</>)", key)
        if wrapped:
            inner, source = self.resolve_term(wrapped.group(2), category)
            if inner is None or inner == wrapped.group(2):
                return None, {}
            return wrapped.group(1) + inner + wrapped.group(3), {"rule": "tagged", "evidence": source}
        if not single or category not in TERM_CATEGORIES:
            ko, where, variants = self.nanoka.lookup(key, tags_removed=True)
            if ko is not None:
                return self.strongest_name(key, (ko, {"rule": "nanoka", "evidence": where, "variants": variants}))
            if key in self.nanoka.untranslated and category not in TERM_CATEGORIES:
                return key, {"rule": "nanoka-untranslated", "evidence": self.nanoka.untranslated[key]}
        if category == "monster":
            found = self.monster_by_blueprint(key)
            if found is not None:
                return found
        composite = self.compose_title(key)
        if composite is not None:
            return composite
        bracket = BRACKETED.match(key)
        if bracket:
            inner, source = self.resolve_term(bracket.group(1), category)
            if inner is not None and inner != bracket.group(1) and self.is_official("", source):
                return f"「{inner}」", {"rule": "bracketed", "evidence": source}
        if gl and gl.get("status") == "official":
            return gl["ko"], {"rule": "glossary-official", "evidence": "glossary_240 status official (nanoka)"}
        span, bracketed = self.nanoka.spans.get(key), False
        if not span and not single:
            span, bracketed = self.nanoka.spans.get(f"「{key}」"), True  # <hot ...>「追忆」</> = <hot ...>「추억」</>
        if span and not single:
            choice = best(span)
            if bracketed:
                inner = BRACKETED.match(choice)
                choice = inner.group(1) if inner else None
            if choice and (span.get(f"「{choice}」" if bracketed else choice, 0) >= 2 or len(span) == 1):
                return choice, {"rule": "nanoka-span", "evidence": {"rich-text spans": dict(sorted(span.items()))}}
        if category in TERM_CATEGORIES or single:
            if gl:
                return gl["ko"], {"rule": f"glossary-{gl.get('status')}", "evidence": f"glossary_240 ({gl.get('rule')})"}
            fallback = self.fallback_wording(key, with_glossary=False)
            if fallback is not None:
                return fallback
            pack = self.pack_exact.get(key)
            if pack:
                return best(pack), {"rule": "pack", "evidence": "ko-KR.json whole message"}
            return None, {"rule": "unresolved", "evidence": "no glossary, table or pack entry"}
        derived = self.nanoka_derived(key)
        if derived is not None:
            return derived
        for found in (self.nanoka.title_part(key), self.nanoka.line(key)):
            if found is not None:
                return found
        if category in NANOKA_ONLY:
            other = self.fallback_wording(key)
            return None, {"rule": "not-in-nanoka", "evidence": f"maintainer rule: {category} names come from nanoka "
                          "only", "other_wording": other[0] if other else None}
        fallback = self.fallback_wording(key)
        if fallback is not None:
            return fallback
        return None, {"rule": "unresolved", "evidence": "no nanoka, Global 2.3.7 or KO 2.3.1 wording"}

    def runtime_label(self, key: str) -> tuple[str | None, dict]:
        """K02: the Korean of a runtime label of the battle-report code (RUNTIME_LABELS).  An awakening level takes the
        maintainer rule (D-rules as amended on 2026-12-01: 零觉 = Lv.0 각성, the glossary_240 row; 零觉醒 is 零觉 written
        in full); another label its glossary_240 row, else the ko-KR pack's line of the suffix '（key）' itself."""
        row, where = RUNTIME_LABELS[key]
        gl = self.glossary.get(row) if row else None
        value = gl.get("ko") if gl else None
        if isinstance(value, str) and has_hangul(value) and not has_cjk(value):
            full = "" if row == key else f"; {key} is {row} written in full"
            if "觉" in key:
                return value, {"rule": "maintainer-rule", "evidence": f"D-rules as amended by the maintainer on "
                               f"2026-12-01 ({row} = {value}): glossary_240 {row}{full}; runtime label: {where}"}
            return value, {"rule": f"glossary-{gl.get('status')}", "evidence": f"glossary_240 {row} ({gl.get('rule')})"
                           f"{full}; runtime label: {where}"}
        if row is None:
            for message_key, zh, ko in self.catalog:
                inner = re.fullmatch(r"\s*[(（]\s*(.+?)\s*[)）]\s*", ko) if zh == f"（{key}）" and isinstance(ko, str) \
                    else None
                if inner and has_hangul(inner.group(1)) and not has_cjk(inner.group(1)):
                    return inner.group(1), {"rule": "pack", "evidence": f"ko-KR.json {message_key} '{zh}' = '{ko}' "
                                            f"(the suffix itself, D-pack); runtime label: {where}"}
        return None, {"rule": "unresolved", "evidence": f"runtime label with no glossary_240 row or ko-KR pack line: "
                      f"{where}"}

    def check_runtime_labels(self) -> None:
        """K02 guards, as for the battle-report rule-name parts: a runtime label (RUNTIME_LABELS) stays a TERMS key only
        when the ko-KR pack shows the same Korean in every catalog line the term pass would put it in (D-pack) and no
        catalog line or DB string is left with more Chinese characters with it; self.runtime_label_report records every
        label, the catalog lines checked and the reason a label was dropped."""
        strict = set(self.decisions["strict_keys"]["keys"]) & self.exact_only
        texts = sorted({zh for _key, zh, _ko in self.catalog if has_cjk(zh)} |
                       {r["text"] for r in self.strings if set(r["kinds"]) - {"internal"}})
        report: dict[str, dict] = {}
        trial: Translator | None = None  # the term pass with every label kept so far
        for key, (_row, where) in RUNTIME_LABELS.items():
            entry: dict = {"where": where}
            report[key] = entry
            if key not in self.terms:
                entry["dropped"] = (self.rejected.get(key) or {}).get("evidence") or "not resolved"
                continue
            value = self.terms[key]
            entry.update({"ko": value, "rule": self.prov_terms[key]["rule"]})
            lines = [(message_key, ko) for message_key, zh, ko in self.catalog
                     if key in zh and isinstance(ko, str) and key in self.owned_terms(zh)]
            differs = sorted(message_key for message_key, ko in lines if value not in ko)
            base = Translator({k: v for k, v in self.terms.items() if k != key}, self.exact_only, strict, {})
            trial = trial or Translator(self.terms, self.exact_only, strict, {})
            holding = [text for text in texts if key in text]
            worse = [text for text in holding if len(CJK.findall(trial.tr(text))) > len(CJK.findall(base.tr(text)))]
            entry.update({"catalog_lines": len(lines), "texts_holding_it": len(holding)})
            if differs or worse:
                entry["dropped"] = (f"the ko-KR pack shows other Korean in {len(differs)} catalog lines ({differs[0]})"
                                    if differs else f"{len(worse)} catalog lines or DB strings would keep more Chinese "
                                    f"({worse[0][:40]})")
                self.rejected[key] = {"category": self.categories.pop(key), "rule": "unresolved",
                                      "other_wording": self.terms.pop(key), "evidence": "K02 runtime label: "
                                      + entry["dropped"]}
                del self.prov_terms[key]
                self._owner_pattern = None
                trial = None
        self.runtime_label_report = report

    def monster_by_blueprint(self, key: str) -> tuple[str, dict] | None:
        """The nanoka monster (monster.json, same blueprint id) of an abyss pool name, when all its blueprints are one
        nanoka monster with a Korean name."""
        index = {ident.casefold(): (ident, zh, ko) for ident, (zh, ko) in self.nanoka.entities.get("monster", {}).items()}
        blueprints = self.monster_blueprints.get(key, set())
        found = {index[b.casefold()] for b in blueprints if b.casefold() in index}
        if len(found) != 1 or len(blueprints) != 1:
            return None
        ident, zh, ko = next(iter(found))
        if not ko or not has_hangul(ko) or has_cjk(ko):
            return None
        return ko, {"rule": "nanoka-monster", "evidence": f"abyss_monster_pool_entry.monster_class_path {ident} = "
                    f"monster.json:{ident} (zh '{zh}')"}

    def strongest_name(self, key: str, found: tuple[str, dict]) -> tuple[str, dict]:
        """A same-field nanoka match (``found``, rule nanoka) yields to the name after the skill prefix of a nanoka
        title of a stronger evidence class with another Korean (EVIDENCE_CLASSES; V2-N04/V3-N03): 归巢 = 귀소 from the
        1042 skill title 「普通攻击：归巢」 = 「일반 공격: 귀소」, not the profile chapter title 둥지; 重拳出击！ = 강펀치!
        from the 1010 skill title, not the 1072 battle voice line 파워풀 펀치!.  The weaker match stays in the
        provenance ('outranks')."""
        title = self.nanoka.title_part(key)
        if title is not None and title[0] != found[0] and \
                evidence_rank(title[1]["evidence"]) < evidence_rank(found[1]["evidence"]):
            return title[0], {**title[1], "outranks": {"value": found[0], **found[1]}}
        return found

    def nanoka_derived(self, key: str) -> tuple[str, dict] | None:
        segments, template, _sources = self.nanoka.derived(key)
        if segments or template:
            pool = segments or template
            choice = best(pool)
            if len(pool) == 1 or pool[choice] >= 2:
                return choice, {"rule": "nanoka-derived", "evidence": {"segments": dict(sorted(segments.items())),
                                                                       "template": dict(sorted(template.items()))}}
        return None

    def nanoka_name(self, key: str) -> tuple[str, dict] | None:
        """Any nanoka evidence for a name: the same field (unless a stronger skill title outranks it), a title, a line,
        a rich-text span or aligned 「」 text."""
        ko, where, variants = self.nanoka.lookup(key, tags_removed=True)
        if ko is not None:
            return self.strongest_name(key, (ko, {"rule": "nanoka", "evidence": where, "variants": variants}))
        for found in (self.nanoka.title_part(key), self.nanoka.line(key)):
            if found is not None:
                return found
        span = self.nanoka.spans.get(key)
        if span and (len(span) == 1 or span[best(span)] >= 2):
            return best(span), {"rule": "nanoka-span", "evidence": {"rich-text spans": dict(sorted(span.items()))}}
        return self.nanoka_derived(key)

    def fallback_wording(self, key: str, with_glossary: bool = True) -> tuple[str, dict] | None:
        """The Global 2.3.7 wording of a name nanoka lacks, then the KO 2.3.1 wording (coordinator decision D-src).

        glossary_240 records the wording the ko-KR pack uses for it (status baseline, rule global or ko231: picked
        from the Global/KO usage), so it comes first and both layers show the same words; then the Global and KO
        i18n_display tables.  Glossary entries chosen by the l10n translators (rule l10n-240) are not a source."""
        gl = self.glossary.get(key) if with_glossary else None
        if gl and gl.get("status") == "baseline" and gl.get("rule") in ("global", "ko231") and \
                isinstance(gl.get("ko"), str) and gl["ko"] and not has_cjk(gl["ko"]):
            label = "global" if gl["rule"] == "global" else "ko"
            return gl["ko"], {"rule": f"{label}-fallback", "evidence": f"glossary_240 baseline ({gl['rule']}: "
                              f"{'Global 2.3.7' if label == 'global' else 'KO 2.3.1'} wording; not official)"}
        value = self.table_value(key, OFFICIAL_GROUPS + ("MISC", "EXTRA_TERMS", "NATIVE_TERMS"))
        if value:
            label = "global" if value[1] == "global" else "ko"
            return value[0], {"rule": f"{label}-fallback", "evidence": f"{'Global 2.3.7' if label == 'global' else 'KO 2.3.1'}"
                              f" i18n_display.{value[2]} (not official)"}
        if with_glossary and not BRACKETED.match(key):
            # the Global/KO tables list some names only in 「」 (「无名医院」 = 「이름 없는 병원」)
            found = self.fallback_wording(f"「{key}」")
            inner = BRACKETED.match(found[0]) if found else None
            if inner:
                return inner.group(1).strip(), {**found[1], "evidence": f"{found[1]['evidence']}, written in 「」"}
        return None

    def is_official(self, key: str, source: dict | None = None) -> bool:
        """True when the TERMS value of ``key`` is official (nanoka-backed) or maintainer-decided."""
        source = self.prov_terms.get(key) if source is None else source
        rule = (source or {}).get("rule")
        if rule in ("tagged", "bracketed"):
            inner = source.get("evidence")
            return isinstance(inner, dict) and self.is_official("", inner)
        return rule in OFFICIAL_RULES

    # --- J02a: what refresh() may substitute (coordinator ruling of fix round 5) --------------------------------------
    def nanoka_word_evidence(self, zh: str, ko: str, record, what: str) -> dict | None:
        """The checked 'nanoka' record of a hand-given Korean in decisions.json (a 'terms' entry, or an old_renderings
        entry with a ko): {'kind': 'official name' | 'label word', 'paths': [nanoka field paths]}, every path a field
        of the saved nanoka files whose zh holds ``zh`` and whose ko holds ``ko`` (rich-text tags removed); an
        official name's path a name-like field (name_like_field: a name or title field, a 「」 span equal to the word,
        or a field whose whole Chinese text is the word - never a sentence, coordinator ruling K05), a label word's
        path a nanoka level-hint label (abilities[].param_rows[].label).  None when the entry records no nanoka
        evidence (a hand decision: refresh() never substitutes it); ValueError for a record that does not hold."""
        if record is None:
            return None

        def refuse(why: str) -> None:
            raise ValueError(f"decisions.json {what} {zh!r}: nanoka evidence {why}")

        kind = record.get("kind") if isinstance(record, dict) else None
        paths = record.get("paths") if isinstance(record, dict) else None
        if kind not in COMPOSED_KINDS:
            refuse(f"kind {kind!r} is none of {COMPOSED_KINDS}")
        if not isinstance(paths, list) or not paths or not all(isinstance(path, str) for path in paths):
            refuse("names no nanoka field path")
        for path in paths:
            pair = self.nanoka.by_path.get(path)
            if pair is None:
                refuse(f"{path!r} is no field of the saved nanoka files")
            if zh not in plain(normalise(pair[0])) or ko not in plain(normalise(pair[1])):
                refuse(f"{path!r} does not hold {zh} = {ko}")
            if kind == "official name" and not name_like_field(path, zh, ko, pair):
                refuse(f"{path!r} is no name-like nanoka field (a name or title field, a 「」 span equal to the word "
                       "or a field whose whole Chinese text is the word): it holds the word only inside a sentence "
                       "(ruling K05)")
            if kind == "label word" and not LABEL_FIELD.match(path):
                refuse(f"{path!r} is no nanoka level-hint label (abilities[].param_rows[].label)")
        return {"kind": kind, "paths": list(paths)}

    def decision_evidence(self, key: str) -> dict | None:
        """The checked nanoka evidence of the decisions.json 'terms' entry of ``key`` (nanoka_word_evidence): 冷却时间 =
        쿨타임 is the label word of nanoka's own cooldown labels (character/1004.json abilities[1].param_rows[6] and
        abilities[2].param_rows[3]); None for an entry without a 'nanoka' record."""
        entry = self.decisions["terms"].get(key) or {}
        return self.nanoka_word_evidence(key, str(entry.get("ko") or ""), entry.get("nanoka"), "terms")

    def old_rendering_evidence(self, name: str) -> dict | None:
        """The checked nanoka evidence of the official ko of a decisions.json old_renderings entry (德沃夏克 = 드보르자크),
        or None when the entry gives no ko or no evidence (then refresh() does not put that ko in)."""
        entry = (self.decisions.get("old_renderings", {}).get("names") or {}).get(name) or {}
        if not entry.get("ko"):
            return None
        return self.nanoka_word_evidence(name, entry["ko"], entry.get("nanoka"), "old_renderings")

    def label_word_decision(self, name: str) -> dict | None:
        """Coordinator ruling K06 (fix round 6): the recorded 'label word' decision through which refresh() may
        substitute a TERMS name whose only evidence is a nanoka level-hint label (is_label) - the decisions.json
        old_renderings entry of the name with its ko and a checked 'nanoka' record of kind 'label word' (伤害提升 =
        피해 증가: character/1039.json abilities[2].param_rows[12].label, so the Global label 「致约清算」伤害提升至 =
        「계약 청산」 피해 상승 후 수치 reads 「계약 청산」 피해 증가 후 수치).  None without one; ValueError for an
        entry whose ko is not the TERMS value or whose name is no such TERMS name."""
        checked = self.old_rendering_evidence(name)
        if not checked or checked["kind"] != "label word":
            return None
        ko = self.decisions["old_renderings"]["names"][name]["ko"]
        if not self.is_label(name) or self.terms.get(name) != ko:
            raise ValueError(f"decisions.json old_renderings {name!r}: a 'label word' entry is for a TERMS name whose "
                             f"only evidence is a nanoka level-hint label, with its TERMS value as ko (TERMS "
                             f"{self.terms.get(name)!r}, {(self.prov_terms.get(name) or {}).get('rule')}; ko {ko!r})")
        return checked

    def label_word_evidence(self, name: str) -> dict:
        """The checked nanoka record that makes ``name`` a label word refresh() may substitute: its terms decision's
        (冷却时间 = 쿨타임) or its old_renderings 'label word' decision (伤害提升 = 피해 증가); {} for none."""
        source = self.prov_terms.get(name) or {}
        if source.get("rule") == "decision":
            return self.checked_nanoka(source)
        return dict(self.label_word_decision(name) or {})

    @staticmethod
    def label_source(source: dict | None) -> bool:
        """True when a TERMS provenance entry rests only on a nanoka level-hint label (abilities[].param_rows[].label):
        伤害提升, 伤害倍率, 环合值, 「破灭阈值」 - a phrase, not a name."""
        evidence = (source or {}).get("evidence")
        return isinstance(evidence, str) and ".param_rows[" in evidence and evidence.endswith(".label")

    def check_label_word_decisions(self) -> None:
        """K06: every decisions.json old_renderings entry with a 'label word' record is a valid label word decision
        (label_word_decision raises ValueError otherwise)."""
        for name, entry in sorted((self.decisions.get("old_renderings", {}).get("names") or {}).items()):
            if (entry.get("nanoka") or {}).get("kind") == "label word" and self.label_word_decision(name) is None:
                raise ValueError(f"decisions.json old_renderings {name!r}: the 'label word' record needs a ko")

    def refresh_kind(self, key: str, source: dict | None = None) -> str | None:
        """Coordinator ruling J02a (fix round 5; K06, fix round 6): how refresh() may substitute the TERMS value of
        ``key`` (or the provenance ``source``) in a non-official text - 'official name' (a name resting on nanoka: the
        nanoka rules, glossary-official with its recorded nanoka evidence, a composed title of such parts, 「」 or a tag
        around one), 'maintainer rule' (refresh() applies those by their own passes), 'label word' / 'official name'
        for a decisions.json 'terms' entry with checked nanoka evidence (decision_evidence), 'label word' for a TERMS
        name whose only evidence is a nanoka level-hint label only through a recorded 'label word' decision
        (label_word_decision) - or None: a Global/KO, glossary or pack wording, a hand decision without nanoka
        evidence, or a level-hint label word without such a decision, which refresh() never substitutes."""
        source = self.prov_terms.get(key) if source is None else source
        rule = (source or {}).get("rule")
        evidence = (source or {}).get("evidence")
        if rule in ("tagged", "bracketed"):
            return self.refresh_kind("", evidence) if isinstance(evidence, dict) else None
        if rule == "composed-title":
            parts = [self.refresh_kind("", evidence.get(part) or {}) for part in ("prefix", "name")] \
                if isinstance(evidence, dict) else [None]
            return "official name" if all(parts) else None
        if rule == "decision":
            return (source.get("nanoka") or {}).get("kind")
        if rule == "maintainer-rule":
            return "maintainer rule"
        if self.label_source(source):
            return "label word" if key and self.label_word_decision(key) else None
        return "official name" if rule in OFFICIAL_RULES else None

    @staticmethod
    def checked_nanoka(source: dict | None) -> dict:
        """The checked 'nanoka' record of a terms decision inside a TERMS provenance entry (also in 「」 or a tag)."""
        while isinstance(source, dict) and source.get("rule") in ("tagged", "bracketed") and \
                isinstance(source.get("evidence"), dict):
            source = source["evidence"]
        return dict((source or {}).get("nanoka") or {})

    def compose_title(self, key: str) -> tuple[str, dict] | None:
        """'<skill prefix>：<name>' (or ':') from the official prefix and the official sub-skill name."""
        for sep in ("：", ":"):
            head, found, tail = key.partition(sep)
            tail = tail.strip()
            if not found or head not in SKILL_PREFIXES or not has_cjk(tail):
                continue
            head_ko, head_src = self.resolve_term(head, "term")
            tail_ko, tail_src = self.resolve_term(tail, "skill")
            if head_ko and tail_ko and tail_ko != tail and self.is_official("", head_src) and \
                    self.is_official("", tail_src):
                return f"{head_ko}: {tail_ko}", {"rule": "composed-title",
                                                 "evidence": {"prefix": head_src, "name": tail_src}}
        return None

    def table_value(self, key: str, groups: tuple[str, ...]) -> tuple[str, str, str] | None:
        for label in ("global", "ko231"):
            for group in groups:
                value = self.tables[label].get(group, {}).get(key)
                if isinstance(value, str) and value and not has_cjk(value):
                    return value, label, group
        return None

    # --- DESC ---------------------------------------------------------------------------------------------
    def build_desc(self) -> dict[str, str]:
        protected = {r["text"] for r in self.strings if set(r["kinds"]) & {"name", "internal"}}
        desc: dict[str, str] = {}
        for record in self.strings:
            kinds = set(record["kinds"])
            text = record["text"]
            payload_desc = "payload" in kinds and any(c.endswith("-desc") for c in record["categories"])
            if not (kinds & DESC_KINDS or payload_desc):
                continue
            value, source = self.resolve_desc(text, record)
            if value is None:
                continue
            if text in protected:
                self.overlap.append(text)
                continue
            term = self.terms.get(text)
            if term and term != text and term != value and source["rule"].startswith(("global", "ko231")):
                if self.is_skill_label(record):
                    # a skill level-hint label keeps its own Global/KO wording (coordinator ruling J02b of fix round 5:
                    # 暴击伤害提升 = 치명 피해 증가 as Global and KO label it); the TERMS name of the same text stays for
                    # the other paths (the stat name 치명 피해 상승 inside longer texts)
                    source = {**source, "terms_name_apart": {
                        "value": term, "rule": (self.prov_terms.get(text) or {}).get("rule"),
                        "note": "coordinator ruling J02b (fix round 5): a skill level-hint label is exempt from the "
                                "terms-consistent replacement"}}
                else:
                    # the same whole text is also a TERMS key: one rendering, the decided term (consumers check DESC
                    # first)
                    value, source = term, {"rule": "terms-consistent", "evidence": {
                        "terms": self.prov_terms.get(text), "replaced": {"value": value, **source}}}
            if source["rule"].startswith(NONOFFICIAL_DESC_PREFIXES):
                # non-official text follows the maintainer term rules (the awakening notation included) and the current
                # official names (D-rules); official nanoka text stays verbatim
                value, changes = self.refresh(text, value)
                if changes["notation"]:
                    self.stale.append({"text": text, "source": source["rule"], "notation_unresolved": changes["notation"]})
                    continue
                if changes["renamed"] or changes["rules"]:
                    source = {**source, "refreshed": {k: v for k, v in changes.items()
                                                      if v and k not in ("missing", "notation")}}
            if TITLE_ANGLE.search(value):
                # the KR text writes book titles as <제목>; the UI strips every <...> as markup (_plain,
                # plain_text), so they are written 《제목》 like the Chinese source
                value = TITLE_ANGLE.sub(lambda m: f"《{m.group(1)}》", value)
                source = {**source, "note": "<title> brackets of the Korean text written as 《》"}
            desc[text] = value
            self.prov_desc[text] = source
        unused = self.unused_compositions()
        if unused:
            # K03: a composition only where nanoka, Global 2.3.7 and KO 2.3.1 all lack the label (else their wording
            # wins); a stale entry is moved to desc_withdrawn with its reason
            raise ValueError(f"decisions.json desc_composed entries no label takes (a nanoka, Global or KO wording "
                             f"wins, or no such 2.4.0 level-hint label): {unused}")
        return desc

    def old_renderings(self, name: str) -> list[str]:
        """Global/KO and rejected glossary renderings of a name (to find stale names in old descriptions)."""
        out = []
        for label in ("global", "ko231"):
            for group in ("OFFICIAL_TERMS", "CHARACTERS", "SUITS", "FORKS", "EXTRA_TERMS", "NATIVE_TERMS", "MISC"):
                value = self.tables[label].get(group, {}).get(name)
                if isinstance(value, str) and value and not has_cjk(value):
                    out.append(value)
        gl = self.glossary.get(name) or {}
        out += [v for v in (gl.get("rejected") or []) if isinstance(v, str)]
        if gl.get("ko"):
            out.append(gl["ko"])
        # renderings the Global/KO description texts use but their tables do not record (decisions.json, with evidence)
        out += list((self.decisions.get("old_renderings", {}).get("names", {}).get(name) or {}).get("old") or [])
        # the renderings glossary_240 found in the Global/KO translations of Chinese text containing the name
        for side in ("global", "ko231"):
            usage = gl.get(side) if isinstance(gl.get(side), dict) else {}
            out += [v for v in list(usage.get("usage") or {}) + list(usage.get("standalone") or [])
                    if isinstance(v, str) and not has_cjk(v)]
        return sorted(set(o for o in out if o), key=lambda s: (-len(s), s))

    def official_inner(self, inner: str, zh: str | None = None) -> str | None:
        """Current official Korean of a 「...」 reference: as nanoka writes it in 「」 (R09: 「归巢」 = 「귀소」, also
        while TERMS still took 둥지 from a profile chapter title), else a name refresh() may substitute in the text
        ``zh`` (substitutable: refresh_kind, J02a), or '<skill prefix>：<name>'."""
        inner = inner.strip()
        bracket = self.nanoka.bracket(inner)
        if bracket is not None:
            return bracket
        if self.substitutable(inner, zh) and self.terms.get(inner, inner) != inner:
            return self.terms[inner]
        head, found, tail = inner.partition("：")
        tail = tail.strip()
        if found and head in SKILL_PREFIXES and tail:
            parts = [self.terms.get(head), self.terms.get(tail)]
            if all(parts) and self.refresh_kind(head) and self.refresh_kind(tail) and parts[1] != tail:
                return f"{parts[0]}: {parts[1]}"
        return None

    def owned_terms(self, zh: str, exclude: str | None = None) -> list[str]:
        """The multi-character TERMS keys the consumer's longest-first scan matches in ``zh`` (left to right); a rule
        term inside a longer name (突破 in 高速突破) belongs to the name."""
        return [key for _start, _end, key in self.owned_spans(zh, exclude)]

    def owned_spans(self, zh: str, exclude: str | None = None) -> list[tuple[int, int, str]]:
        if self._owner_pattern is None:
            first: dict[str, set[int]] = {}
            for key in self.terms:
                if len(key) >= 2:
                    first.setdefault(key[0], set()).add(len(key))
            self._owner_first = {c: tuple(sorted(s, reverse=True)) for c, s in first.items()}
            self._owner_pattern = re.compile("")  # marks the index as built
        owned, index, size = [], 0, len(zh)
        while index < size:
            for length in self._owner_first.get(zh[index], ()):
                piece = zh[index:index + length]
                if len(piece) == length and piece != exclude and piece in self.terms:
                    owned.append((index, index + length, piece))
                    index += length
                    break
            else:
                index += 1
        return owned

    @staticmethod
    def inside_brackets(zh: str, start: int, end: int, key: str) -> bool:
        """True when zh[start:end] lies inside a 「...」 reference that names something longer than ``key``."""
        for match in re.finditer("「([^「」]+)」", zh):
            if match.start(1) <= start and end <= match.end(1) and match.group(1).strip() != key:
                return True
        return False

    # why an owned TERMS name of a non-official text is not held to its official Korean (Generator.name_scope)
    NOT_CHECKED = {
        "exact-only": "EXACT_ONLY key: replaced only standing alone (a two-character skill or arc name, or another "
                      "name that is an ordinary word too)",
        "maintainer-rule": "maintainer rule term: checked as rule renderings instead",
        "kept-chinese": "the key keeps the Chinese (identity TERMS key)",
        "not-official": "not an official name or a label word with recorded nanoka evidence (a Global/KO, glossary or "
                        "pack wording, or a hand decision without nanoka evidence: refresh_kind, ruling J02a)",
        "inside-longer-name": "inside a longer 「name」 that is checked as a whole",
        "level-hint-label": "label word (nanoka level-hint label wording): held to its Korean only in a level-hint "
                            "label or value template, and a TERMS name whose only evidence is a nanoka level-hint "
                            "label only with a recorded 'label word' decision (rulings J02a, K06); sentences reword "
                            "it ('피해가 30% 증가', not '피해 증가')",
    }

    def name_scope(self, zh: str, start: int, end: int, name: str) -> str | None:
        """None when the official name or label word zh[start:end] must appear in a non-official text in its current
        Korean, else the NOT_CHECKED reason.  A label word only in a level-hint label or value template (J02a), a TERMS
        name whose only evidence is a nanoka level-hint label only with a recorded 'label word' decision (K06)."""
        if name in self.exact_only:
            return "exact-only"
        if name in self.rules or name in self.awakening_family:
            return "maintainer-rule"
        if self.terms.get(name, name) == name:
            return "kept-chinese"
        label = self.is_label(name)
        kind = self.refresh_kind(name)
        if not kind and not label:
            return "not-official"
        if self.inside_brackets(zh, start, end, name):
            return "inside-longer-name"
        if (label or kind == "label word") and (kind != "label word" or normalise(zh) not in self.label_texts()):
            return "level-hint-label"
        return None

    def checked_names(self, zh: str, exclude: str | None = None) -> list[str]:
        """Official names of zh whose current Korean a non-official text must use: owned by the scan, not inside a
        longer 「name」, not a standalone-only key, not a maintainer rule term, with a Korean form."""
        return list(dict.fromkeys(name for start, end, name in self.owned_spans(zh, exclude)
                                  if self.name_scope(zh, start, end, name) is None))

    def bracket_names(self, zh: str, exclude: str | None = None, kinds: bool = False) -> list[tuple]:
        """(name, Korean) a non-official text must also use (R09), beyond checked_names():
        1. every 「name」 of zh that nanoka writes in 「」, as nanoka writes it (Nanoka.bracket) - also a longer name
           around a TERMS name (「金谷市场」 = 「황금 곡식 시장」), a name that is no TERMS key (承轨反击「裁灭」 =
           「종말」) and a name whose TERMS form could come from another context (「归巢」 = 「귀소」; TERMS took 둥지
           from a profile chapter title before the evidence classes);
        2. such a name of three or more characters without 「」 (月光当铺 = 달빛 전당포, 粉爪银行 = 핑크퍼스 은행);
           shorter ones are ordinary words too (现在 = 현재 is a 「」 reference somewhere in nanoka);
        3. a name decisions.json old_renderings gives the official Korean of, with nanoka evidence, where no TERMS key
           or 「」 reference has it (德沃夏克 = 드보르자크).
        A longer 「name」 nanoka never writes is not checked through the names inside it: its Korean need not contain
        theirs (「负债者」 = 「채무자」, 负债 = 적자).  With ``kinds`` each item also says which of the three it is
        ('nanoka-bracket', 'nanoka-name', 'old-rendering'; the first one found counts)."""
        found = self._bracket_names(zh, exclude)
        if kinds:
            first: dict[tuple[str, str], str] = {}
            for name, korean, kind in found:
                first.setdefault((name, korean), kind)
            return [(name, korean, kind) for (name, korean), kind in first.items()]
        return list(dict.fromkeys((name, korean) for name, korean, _kind in found))

    def _bracket_names(self, zh: str, exclude: str | None = None) -> list[tuple[str, str, str]]:
        out: list[tuple[str, str, str]] = []
        for match in BRACKET_REF.finditer(zh):
            inner = match.group(1).strip()
            nanoka_ko = self.nanoka.bracket(inner) if inner and inner != exclude else None
            if nanoka_ko is not None:
                out.append((inner, nanoka_ko, "nanoka-bracket"))
        if self._bracket_first is None:
            first: dict[str, set[int]] = collections.defaultdict(set)
            for name in self.nanoka.brackets:
                if len(name) >= 3 and not SENTENCE.search(name) and self.nanoka.bracket(name) is not None:
                    first[name[0]].add(len(name))
            self._bracket_first = {c: tuple(sorted(s, reverse=True)) for c, s in first.items()}
        index = 0
        while index < len(zh):
            for length in self._bracket_first.get(zh[index], ()):
                piece = zh[index:index + length]
                if len(piece) == length and piece != exclude and self.nanoka.bracket(piece) is not None and \
                        len(piece) >= 3 and not SENTENCE.search(piece):
                    out.append((piece, self.nanoka.bracket(piece), "nanoka-name"))
                    index += length
                    break
            else:
                index += 1
        for name, entry in sorted((self.decisions.get("old_renderings", {}).get("names") or {}).items()):
            # J02a: a hand-given official ko counts only with its checked nanoka evidence; a 'label word' entry (K06)
            # is a TERMS name, held by checked_names() in the level-hint labels only
            if entry.get("ko") and name in zh and name != exclude and \
                    (self.old_rendering_evidence(name) or {}).get("kind") == "official name":
                out.append((name, entry["ko"], "old-rendering"))
        return out

    def is_label(self, name: str) -> bool:
        """A level-hint label of nanoka (伤害提升 = 피해 증가 from param_rows[].label) is a phrase, not a name: sentences
        say '피해가 30% 증가' and Global labels '피해 상승', so its Korean is not checked verbatim in other texts, and
        refresh() substitutes it only in a level-hint label or value template and only through a recorded 'label
        word' decision (refresh_kind, label_word_decision; rulings J02a and K06)."""
        return self.label_source(self.prov_terms.get(name))

    def label_texts(self) -> set[str]:
        """The skill level-hint labels and value templates of the DB (label_records, normalised): the only texts in
        which refresh() substitutes a label word and the audit holds one (J02a)."""
        if self._label_texts is None:
            self._label_texts = {normalise(r["text"]) for r in self.label_records()}
        return self._label_texts

    def is_label_word(self, name: str) -> bool:
        """True for a label word: a TERMS name whose only evidence is a nanoka level-hint label, or one refresh() may
        substitute as a 'label word' (a terms decision with such a nanoka record: 冷却时间, 持续时间)."""
        return self.is_label(name) or self.refresh_kind(name) == "label word"

    def substitutable(self, name: str, zh: str | None = None) -> bool:
        """True when refresh() may put the TERMS value of ``name`` into the non-official text ``zh`` (J02a): an
        official name or a maintainer rule term anywhere, a label word only in a level-hint label or value template
        (``zh`` None: no text to restrict it to)."""
        kind = self.refresh_kind(name)
        return bool(kind) and (kind != "label word" or zh is None or normalise(zh) in self.label_texts())

    def refresh(self, zh: str, ko: str, exclude: str | None = None) -> tuple[str, dict[str, list[str]]]:
        """Bring a non-official Korean text (Global/KO description, Global/KO wording of a name) up to date.

        1. every 「name」 of zh: by position when zh and ko have as many 「」 references, else a known old rendering
           of the name is replaced (a 「name」 whose current Korean is not found is reported as missing); the current
           Korean of a 「name」 is how nanoka writes it in 「」 when nanoka does (R09), else its official TERMS name;
        2. every other official name the longest-first scan finds in zh: a known old rendering (Global/KO tables,
           glossary_240) is replaced by the current official Korean (月光当铺是异象墨菲克斯… 모피크스 -> 모픽스); so are the
           nanoka 「」 names of three or more characters written without 「」 and the decisions.json old_renderings
           names that carry an official Korean (bracket_names: 월광 전당포 -> 달빛 전당포, 드보르작 -> 드보르자크);
        3. the maintainer term rules (glossary_240 seed variants): a rejected rendering of a rule term the scan finds
           in zh is replaced by the decided one; the other names' Korean and the decided form are masked first, so
           another name's Korean is never touched;
        4. the awakening and breakthrough terms (觉醒, 突破 and the awakening levels; D-rules as amended 2026-12-01) by
           the explicit pass awakening_notation(), since their decided forms are part of the withdrawn ones (돌파 is
           inside 레벨 돌파 and 돌파 효과 ①): an old rendering that cannot be told apart is reported in "notation".
        Nothing else is substituted (coordinator ruling J02a; J02A_RULE): a TERMS name of steps 1 and 2 counts only
        when refresh_kind() names it an official name or a label word with recorded nanoka evidence - a decisions.json
        'terms' entry through its checked 'nanoka' record (冷却时间 = 쿨타임, the word of nanoka's cooldown labels), never
        a hand decision without one - and an old_renderings ko only with its checked nanoka evidence; a label word only
        in a level-hint label or value template (substitutable), and a TERMS name whose only evidence is a nanoka
        level-hint label only through its old_renderings 'label word' decision (K06: 伤害提升 = 피해 증가).
        Returns (text, {"renamed": [...], "rules": [...], "missing": [...], "notation": [...]})."""
        changes: dict[str, list[str]] = {"renamed": [], "rules": [], "missing": [], "notation": []}
        inserted: set[str] = set()  # Korean put in: the particle after it follows its last syllable (see the end)
        zb = re.findall("「([^「」]+)」", zh)
        kb = list(re.finditer("「([^「」]+)」", ko))
        if zb and len(zb) == len(kb):
            pieces, last = [], 0
            for inner, match in zip(zb, kb):
                current = self.official_inner(inner, zh)
                pieces.append(ko[last:match.start(1)])
                if current and current != match.group(1):
                    pieces.append(current)
                    inserted.add(current)
                    changes["renamed"].append(inner.strip())
                else:
                    pieces.append(match.group(1))
                last = match.end(1)
            pieces.append(ko[last:])
            ko = "".join(pieces)
        bracketed: list[str] = []
        for inner in sorted(set(zb), key=lambda s: (-len(s), s)):
            names = [inner.strip()]
            head, found, tail = inner.partition("：")
            if found and head in SKILL_PREFIXES:
                names.append(tail.strip())
            bracketed += names
            for name in names:
                current = self.nanoka.bracket(name)  # as nanoka writes it in 「」, else the official TERMS name
                if current is None and self.substitutable(name, zh) and self.terms.get(name, name) != name:
                    current = self.terms[name]
                if not current or current in ko:
                    continue
                fixed = self.replace_old(name, current, ko)
                if fixed is not None:
                    ko = fixed
                    inserted.add(current)
                    changes["renamed"].append(name)
                elif not any(n != name and (self.nanoka.bracket(n) or self.terms.get(n, "")) in ko for n in names):
                    changes["missing"].append(name)
        owned = self.owned_terms(zh, exclude)
        # maintainer rule terms are handled below: only their rejected renderings change (队伍 = 파티 is an accepted
        # alternative of 팀, so it stays)
        checked = [n for n in self.checked_names(zh, exclude) if n not in bracketed]
        for name in sorted(checked, key=lambda s: (-len(s), s)):
            current = self.terms[name]
            if current in ko:
                continue
            fixed = self.replace_old(name, current, ko)
            if fixed is not None:
                ko = fixed
                inserted.add(current)
                changes["renamed"].append(name)
        unmatched = [n for n in checked if self.terms[n] not in ko]
        if len(unmatched) == 1:
            fixed = self.replace_residue(zh, ko, unmatched[0], exclude)
            if fixed is not None:
                ko = fixed
                inserted.add(self.terms[unmatched[0]])
                changes["renamed"].append(unmatched[0])
        # nanoka's 「」 names written without 「」 and the old_renderings names with an official Korean (R09); a name
        # whose old rendering is unknown is left for the coverage check (audit) to report
        for name, current in self.bracket_names(zh, exclude):
            if name in bracketed or current in ko:
                continue
            fixed = self.replace_old(name, current, ko)
            if fixed is not None:
                ko = fixed
                inserted.add(current)
                changes["renamed"].append(name)
        for name in [n for n in dict.fromkeys(owned) if n in self.rule_variants and n not in self.awakening_family]:
            preferred, wrong = self.rule_variants[name]
            # every other name or rule term of zh keeps its Korean, and so does the decided form itself
            protected = sorted({self.terms[n] for n in owned if n != name and self.terms.get(n, n) != n} | {preferred},
                               key=lambda s: (-len(s), s))
            masked, slots = ko, []
            for value in protected:
                if value and value in masked:
                    slots.append(value)
                    masked = masked.replace(value, f"\x00{len(slots) - 1}\x00")
            replaced = masked
            for variant in wrong:
                replaced = replaced.replace(variant, preferred)
            if replaced != masked:
                for index in range(len(slots) - 1, -1, -1):
                    replaced = replaced.replace(f"\x00{index}\x00", slots[index])
                ko = replaced
                inserted.add(preferred)
                changes["rules"].append(f"{name} -> {preferred}")
        ko, rules, unresolved = self.awakening_notation(zh, ko, exclude)
        changes["rules"] += rules
        changes["notation"] += unresolved
        return self.agree_particles(ko, inserted), changes

    @staticmethod
    def awakening_levels(zh: str) -> set[str]:
        """The awakening levels zh names: '0'..'6' (零觉, 一觉..六觉, 觉醒一..六, N级觉醒, N觉) or a placeholder '{n}'."""
        levels = set()
        for match in AWAKENING_LEVEL_ZH.finditer(zh):
            digit = match.group(1) or match.group(2)
            if match.group(0).startswith("零"):
                levels.add("0")
            elif digit:
                levels.add(str("零一二三四五六".index(digit)))
            elif match.group(3) or match.group(4):
                levels.add(match.group(3) or match.group(4))
            else:
                levels.add("{" + match.group(5) + "}")
        return levels

    def awakening_notation(self, zh: str, ko: str, exclude: str | None = None) -> tuple[str, list[str], list[str]]:
        """Rewrite the withdrawn awakening and breakthrough renderings of a non-official Korean text ``ko`` of ``zh``
        into nanoka's notation (D-rules as amended by the maintainer on 2026-12-01):
        1. an awakening level zh names: 돌파 효과 ①..⑥ and N돌파 (Global 2.3.7: 一觉 = 돌파 효과 ①, 零觉 = 0돌파,
           三觉共鸣 = 3돌파 공명), N각성, N각 and 각성 N (KO 2.3.1), {n}돌파 / {n}각성 -> Lv.N 각성;
        2. 돌파 standing for 觉醒 (Global 2.3.7) -> 각성, when every 돌파 left (outside the other names' Korean and 레벨
           돌파) stands for a 觉醒 of zh: zh has no other 突破, or ko writes each of them 레벨 돌파 (Global's notation);
           a text with 각성 for 觉醒 and 돌파 for 突破 (KO 2.3.1's notation) is left as it is;
        3. 레벨 돌파 standing for 突破 (Global 2.3.7) -> 돌파, when zh has no 等级突破 (nanoka: 레벨 돌파).
        The particle right after a 각성 written here takes its form after a final consonant (를 -> 을, 가 -> 이, 는 -> 은,
        와 -> 과, 로 -> 으로, 나 -> 이나 ...).  The Korean of every other name of zh that ko shows is masked first (고속
        돌파 = 高速突破, 돌파 전술 = 破袭战术, 캐릭터 돌파 = 角色突破, Lv.3 각성 공명 = 三觉共鸣 ...), and that name's
        characters are not counted - except 觉醒, 突破 and the runtime labels that are 突破 with a word after it
        (notation_self: 突破前 = 돌파 전 is inside Global's withdrawn 레벨 돌파 전), which count as the term.  Returns
        (text, rewrites made, old renderings that cannot be told apart)."""
        rules: list[str] = []
        unresolved: list[str] = []
        levels = self.awakening_levels(zh)
        protected, blank = set(), set()
        for start, end, name in self.owned_spans(zh, exclude):
            value = self.terms.get(name, name)
            if name in self.notation_self or not value or value == name or value not in ko:
                continue
            protected.add(value)
            blank.update(range(start, end))
        rest = "".join(" " if index in blank else char for index, char in enumerate(zh))
        rest = AWAKENING_LEVEL_ZH.sub(lambda m: " " * len(m.group(0)), rest)
        n_awaken, n_level = rest.count("觉醒"), rest.count("等级突破")
        n_break = rest.count("突破") - n_level
        masked, slots = ko, []
        for value in sorted(protected, key=lambda s: (-len(s), s)):
            if value in masked:
                slots.append(value)
                masked = masked.replace(value, f"\x00{len(slots) - 1}\x00")

        def level(match: re.Match[str], form: int) -> str:
            raw = match.group(1)
            number = (str(CIRCLED.index(raw) + 1) if form == 0 else "{" + raw + "}" if form == len(OLD_AWAKENING_LEVELS) - 1
                      else raw)
            if number not in levels:
                unresolved.append(f"{match.group(0)} (zh names no awakening level {number})")
                return match.group(0)
            rules.append(f"{match.group(0)} -> Lv.{number} 각성")
            return f"Lv.{number} 각성\x01"

        for form, pattern in enumerate(OLD_AWAKENING_LEVELS):
            masked = pattern.sub(lambda m, f=form: level(m, f), masked)
        bare = len(re.findall("(?<!레벨 )돌파", masked))
        # every 觉醒 that no 각성 of ko stands for yet (KO 2.3.1 writes 觉醒 as 각성 and 突破 as 돌파: nothing to do)
        missing = n_awaken - re.sub(r"Lv\.\S+ 각성", "", masked).count("각성")
        if missing > 0 and bare:
            if (n_break == 0 and bare <= missing) or (bare == missing and masked.count("레벨 돌파") >= n_break):
                masked = re.sub("(?<!레벨 )돌파", "각성\x01", masked)
                rules.append("돌파 (觉醒) -> 각성")
            else:
                unresolved.append(f"돌파 x{bare} for {n_awaken} 觉醒 and {n_break} 突破")
        level_bp = masked.count("레벨 돌파")
        if n_break and level_bp:
            if n_level == 0:
                masked = masked.replace("레벨 돌파", "돌파")
                rules.append("레벨 돌파 (突破) -> 돌파")
            elif level_bp != n_level:
                unresolved.append(f"레벨 돌파 x{level_bp} for {n_break} 突破 and {n_level} 等级突破")
        for index in range(len(slots) - 1, -1, -1):
            masked = masked.replace(f"\x00{index}\x00", slots[index])
        return self.consonant_particles(masked), rules, unresolved

    @staticmethod
    def consonant_particles(text: str) -> str:
        """Drop the \\x01 marks awakening_notation() put after each 각성 it wrote, giving the particle right after it
        its form after a final consonant (돌파를 -> 각성을, 돌파 효과 ②는 -> Lv.2 각성은, 돌파로는 -> 각성으로는)."""
        text = re.sub("\x01" + PARTICLE_AFTER.pattern,
                      lambda m: m.group(1) + PARTICLE_AFTER_CONSONANT.get(m.group(2), m.group(2)), text)
        return text.replace("\x01", "")

    @staticmethod
    def agree_particles(ko: str, inserted: set[str]) -> str:
        """A particle written right after a name refresh() put in follows that name's last syllable, as the old
        rendering's particle followed the old one (드보르작이 -> 드보르자크가, 「핑크퍼스를 털어라」을 -> 를):
        이/가, 은/는, 을/를, 과/와 and 으로/로 (로 after ㄹ), when no other Hangul follows the particle."""
        def agree(match: re.Match[str], value: str, final: int) -> str:
            for after_consonant, after_vowel in KO_PARTICLES:
                if match.group(2) in (after_consonant, after_vowel):
                    vowel = final == 0 or (after_consonant == "으로" and final == 8)
                    return value + match.group(1) + (after_vowel if vowel else after_consonant)
            return match.group(0)

        for value in sorted(inserted, key=lambda s: (-len(s), s)):
            last = value[-1:]
            if not "가" <= last <= "힣":
                continue
            final = (ord(last) - 0xAC00) % 28  # 0: no final consonant, 8: ㄹ
            ko = re.sub(re.escape(value) + r"(」?)(으로|이|은|을|과|가|는|를|와|로)(?![가-힣])",
                        lambda m, v=value, f=final: agree(m, v, f), ko)
        return ko

    def audit(self, zh: str, ko: str, exclude: str | None = None) -> tuple[list[str], list[str]]:
        """(official names of zh whose current Korean is missing from ko, rule terms of zh whose rejected rendering
        is still in ko) for a non-official text; both empty after refresh() unless a text drops or rewords a name.
        The names include every name as nanoka writes it in 「」 and the old_renderings names with an official ko
        (bracket_names, R09)."""
        owned = list(dict.fromkeys(self.owned_terms(zh, exclude)))
        outdated = [n for n in self.checked_names(zh, exclude) if self.terms[n] not in ko]
        outdated += [name for name, current in self.bracket_names(zh, exclude)
                     if current not in ko and name not in outdated]
        variants = []
        for name in owned:
            if name not in self.rule_variants or name in self.awakening_family:
                continue  # the awakening notation is checked by withdrawn_awakening_forms()
            preferred, wrong = self.rule_variants[name]
            masked = ko
            for value in sorted({self.terms[n] for n in owned if n != name and self.terms.get(n, n) != n} | {preferred},
                                key=lambda s: (-len(s), s)):
                masked = masked.replace(value, "\x00")
            if any(variant in masked for variant in wrong):
                variants.append(name)
        return outdated, variants

    def replace_old(self, name: str, current: str, ko: str) -> str | None:
        """``ko`` with the first known old rendering of ``name`` replaced by ``current``, or None."""
        for old in self.old_renderings(name):
            if old != current and len(old) >= 2 and old not in current and old in ko:
                return ko.replace(old, current)
        return None

    def replace_residue(self, zh: str, ko: str, name: str, exclude: str | None = None) -> str | None:
        """For a text made only of TERMS keys (a label such as 幻境形态变轨技能环合值): when every other key's Korean
        is in ko, the one Korean phrase left is the old rendering of ``name`` (환상경 형태 바이레일 스킬 사이클 수치
        -> 환상 상태 ...).  None when the text has other Chinese words or the phrase left is not exactly one."""
        spans = self.owned_spans(zh, exclude)
        covered = set()
        for start, end, _key in spans:
            covered.update(range(start, end))
        if any(CJK.match(ch) and index not in covered for index, ch in enumerate(zh)):
            return None
        others = {self.terms[k] for _s, _e, k in spans if k != name and self.terms.get(k, k) != k}
        if any(value not in ko for value in others):
            return None
        rest = TAG.sub("\x00", ko)
        for value in sorted(others, key=lambda s: (-len(s), s)):
            rest = rest.replace(value, "\x00")
        chunks = re.findall("[가-힣]+(?: [가-힣]+)*", rest)
        if len(chunks) != 1 or ko.count(chunks[0]) != 1:
            return None
        return ko.replace(chunks[0], self.terms[name])

    @staticmethod
    def unusable_wording(zh: str, ko: str, changes: dict[str, list[str]]) -> dict:
        """Why a refreshed Global/KO text ``ko`` of ``zh`` is not used (empty when it is): an official name whose current
        Korean refresh() could not put in, an old awakening/breakthrough rendering it could not tell apart, or a lost
        {n} placeholder (the skills page fills the value templates) or rich-text tag."""
        found: dict = {}
        if changes.get("missing"):
            found["names_missing"] = changes["missing"]
        if changes.get("notation"):
            found["notation_unresolved"] = changes["notation"]
        if sorted(PLACEHOLDER.findall(zh)) != sorted(PLACEHOLDER.findall(ko)):
            found["placeholders"] = [sorted(PLACEHOLDER.findall(zh)), sorted(PLACEHOLDER.findall(ko))]
        if set(TAG_NAME.findall(zh)) - set(TAG_NAME.findall(ko)):
            found["tags_lost"] = sorted(set(TAG_NAME.findall(zh)) - set(TAG_NAME.findall(ko)))
        return found

    def resolve_desc(self, text: str, record: dict) -> tuple[str | None, dict]:
        if text in self.decisions["desc"]:
            if self.is_skill_label(record):
                raise ValueError(f"decisions.json desc holds the skill level-hint label {text!r}: a label takes nanoka "
                                 "text, then the Global 2.3.7 / KO 2.3.1 wording, then a composition of official nanoka "
                                 "words in desc_composed (K03), never another hand decision")
            entry = self.decisions["desc"][text]
            return normalise(entry["ko"]), {"rule": "decision", "evidence": entry["evidence"]}
        ko, where, variants = self.nanoka.lookup(text)
        if ko is not None:
            return ko, {"rule": "nanoka", "evidence": where, "variants": variants}
        nanoka_only = self.is_nanoka_only_text(record)
        wrapped = re.fullmatch(r"(<[A-Za-z]+>)([^<>]+)(</>)", text)
        if wrapped and not self.is_exe_only(record):
            # a whole rich-text name ('<Title>未来自我连续性假设</>'): the TERMS name inside, so the skill page title
            # reads like every other mention of the name (nanoka field of the tag-free name, R09); an official one
            # for a nanoka-only text (D-src)
            inner = wrapped.group(2).strip()
            value = self.terms.get(inner)
            if value and value != inner and has_hangul(value) and not has_cjk(value) and \
                    (self.is_official(inner) or not nanoka_only):
                return wrapped.group(1) + value + wrapped.group(3), {
                    "rule": "tagged", "evidence": {"terms": inner, **(self.prov_terms.get(inner) or {})}}
            ko, where, variants = self.nanoka.lookup(inner, tags_removed=True)
            if ko is not None and has_hangul(ko):
                return wrapped.group(1) + ko + wrapped.group(3), {"rule": "tagged", "evidence": {
                    "rule": "nanoka", "evidence": where, "variants": variants}}
        composed = self.nanoka.compose_lines(text)
        if composed is not None and has_hangul(composed):
            return composed, {"rule": "nanoka-lines", "evidence": "every line is a line of a nanoka zh/ko pair"}
        numbered = self.nanoka.with_numbers(text)
        if numbered is not None and has_hangul(numbered[0]):
            return numbered[0], {"rule": "nanoka-numbers", "evidence": f"{numbered[1]} with this text's numbers"}
        templated = self.nanoka.with_placeholders(text)
        if templated is not None and has_hangul(templated[0]):
            return templated[0], {"rule": "nanoka-numbers", "evidence": templated[1], "variants": templated[2]}
        if self.is_exe_only(record) or nanoka_only:
            # Exe (1074) stays Chinese until nanoka ko has it; the skill sentences, awakening and resonance texts come
            # from nanoka only (D-src), never from a Global/KO text, a composed label or a pack/glossary wording
            return None, {}
        skill_label = self.is_skill_label(record)
        for label in ("global", "ko231"):
            value = self.desc_tables[label].get(text)
            if value and value != text and has_hangul(value):
                fixed, changes = self.refresh(text, value)
                unusable = self.unusable_wording(text, fixed, changes)
                if unusable:
                    self.stale.append({"text": text, "source": f"{label}-desc", **unusable})
                    continue
                source = {"rule": f"{label}-desc", "evidence": "i18n_desc.DESC (newline-normalised key)"}
                words = list(dict.fromkeys(n for n in changes["renamed"] if self.refresh_kind(n) == "label word"))
                if changes["renamed"] and not words:
                    source = {"rule": f"{label}-desc-renamed", "evidence": f"i18n_desc.DESC with current official "
                              f"names: {', '.join(changes['renamed'])}"}
                elif words:
                    # J02a: a label word refresh() put in, with the checked nanoka evidence of its terms decision or
                    # of its old_renderings 'label word' decision (K06)
                    names = [n for n in dict.fromkeys(changes["renamed"]) if n not in words]
                    source = {"rule": f"{label}-desc-renamed", "evidence": "i18n_desc.DESC with " + "; ".join(
                        ([f"current official names: {', '.join(names)}"] if names else [])
                        + [f"nanoka label words: {', '.join(words)}"]),
                        "label_words": {n: {"ko": self.terms[n], **self.label_word_evidence(n)} for n in words}}
                if changes["rules"]:
                    source["maintainer_rules"] = changes["rules"]
                if skill_label:
                    source["skill_label"] = ("D-src (amended 2026-12-01): a skill level-hint label or value template "
                                             f"nanoka lacks takes the {'Global 2.3.7' if label == 'global' else 'KO 2.3.1'}"
                                             " wording")
                return fixed, source
        for label in ("global", "ko231"):
            for group in ("OFFICIAL_TERMS",):
                value = self.tables[label].get(group, {}).get(text)
                if isinstance(value, str) and has_hangul(value) and not has_cjk(value):
                    fixed, changes = self.refresh(text, normalise(value))
                    if self.unusable_wording(text, fixed, changes):
                        continue
                    return normalise(value), {"rule": label, "evidence": group}
        if skill_label:
            # D-src (amended 2026-12-01): a skill level-hint label or value template takes a nanoka, Global 2.3.7 or KO
            # 2.3.1 wording; where all three lack it, a composition of official nanoka words recorded in decisions.json
            # desc_composed (K03, checked word by word); else it keeps the Chinese as a whole (keep_chinese_texts),
            # never a pack or glossary wording and never a term-pass composition
            entry = (self.decisions.get("desc_composed") or {}).get("texts", {}).get(text)
            if entry is not None:
                return self.compose_label(text, record, entry)
            return None, {}
        cats = set(record["categories"])
        if cats & (UI_LABEL_CATEGORIES | {"stat-template"}):
            pack = self.pack_exact.get(text)
            if pack:
                return best(pack), {"rule": "pack", "evidence": "ko-KR.json whole message"}
            if cats & {"ui-db", "stat-template"}:
                value = self.table_value(text, ("EXTRA_TERMS", "NATIVE_TERMS", "MISC"))
                gl = self.glossary.get(text)
                if gl and not has_cjk(gl["ko"]):
                    return gl["ko"], {"rule": f"glossary-{gl.get('status')}", "evidence": "glossary_240 (label)"}
                if value:
                    return value[0], {"rule": value[1], "evidence": f"{value[2]} (label)"}
        return None, {}

    # --- K03: skill level-hint labels composed of official nanoka words -----------------------------------------------
    @staticmethod
    def label_owners(record: dict) -> list[str]:
        """The ability ids of a level-hint label's DB rows (GA_Akane_Skill, GA_Nitsa_UltraSkill ...)."""
        return sorted({ability for occurrence in record["occurrences"]
                       for ability in re.findall(r"ability_id=([A-Za-z0-9_]+)", occurrence[2])})

    def nanoka_abilities(self) -> dict[str, tuple[str, int]]:
        """nanoka ability id -> (character file, index in abilities[]): GA_Akane_Skill -> (character/1057.json, 1)."""
        if self._abilities is None:
            self._abilities = {}
            for path, (zh, _ko) in sorted(self.nanoka.by_path.items()):
                found = ABILITY_ID_FIELD.match(path)
                if found and zh.strip():
                    self._abilities.setdefault(zh.strip(), (found.group(1), int(found.group(2))))
        return self._abilities

    @staticmethod
    def skill_type(ability: str) -> str:
        """The skill type of an ability id, its last part: GA_Akane_Skill -> Skill, GA_BlackBird_Evolve_UltraSkill ->
        UltraSkill (nanoka orders every character's abilities Melee, Skill, UltraSkill, QTE, passives ...)."""
        return ability.rsplit("_", 1)[-1]

    def compose_label(self, text: str, record: dict, entry: dict) -> tuple[str, dict]:
        """Coordinator decision K03 (2026-12-01): a skill level-hint label or value template that nanoka, Global 2.3.7
        and KO 2.3.1 all lack (resolve_desc gets here only then) is shown as the composition decisions.json
        desc_composed records when it is made entirely of official nanoka words with evidence for the same character or
        skill, each checked here against the saved nanoka files:
        * an 'official name' (a skill or effect name, in 「」 when the label writes it so): its Korean is the current
          official one (official_inner(): as nanoka writes it in 「」, else the official TERMS name), and its evidence is
          a name-like nanoka field (name_like_field, coordinator ruling K05: a name or title field, a 「」 span equal to
          the name or a field whose whole Chinese text is the name, never a sentence) of a character that owns the
          label whose zh and ko hold the name and its Korean;
        * a 'label word': its evidence is a nanoka level-hint label (abilities[].param_rows[].label) of the same skill
          type as an ability that owns the label (Skill, UltraSkill ...) whose zh and ko hold the word and its Korean,
          and a word that is a TERMS key reads as TERMS has it.
        The words spell the Chinese exactly, in order; the Korean is theirs joined with one space (normal Korean
        spacing), wholly Korean, in nanoka's awakening notation, and passes the outdated-name audit.  Returns (ko,
        provenance); raises ValueError for an entry that breaks a rule (decisions.json must be fixed)."""
        def refuse(why: str) -> None:
            raise ValueError(f"decisions.json desc_composed {text!r}: {why}")

        words = entry.get("words") or []
        if not words or "".join(str(word.get("zh", "")) for word in words) != text:
            refuse("the words do not spell the label")
        korean = " ".join(str(word.get("ko", "")) for word in words)
        if korean != entry.get("ko"):
            refuse(f"ko is not the words' Korean joined with one space ({korean!r})")
        if has_cjk(korean) or not has_hangul(korean) or withdrawn_awakening_forms(text, korean):
            refuse("the Korean is not wholly Korean in nanoka's notation")
        owners = self.label_owners(record)
        abilities = self.nanoka_abilities()
        files = sorted({abilities[owner][0] for owner in owners if owner in abilities})
        types = sorted({self.skill_type(owner) for owner in owners})
        for word in words:
            zh, ko, kind, where = (str(word.get(field) or "") for field in ("zh", "ko", "kind", "evidence"))
            if kind not in COMPOSED_KINDS:
                refuse(f"{zh}: kind {kind!r} is none of {COMPOSED_KINDS}")
            pair = self.nanoka.by_path.get(where)
            if pair is None:
                refuse(f"{zh}: no nanoka field {where!r}")
            bracketed = [side.startswith("「") and side.endswith("」") and len(side) > 2 for side in (zh, ko)]
            if bracketed[0] != bracketed[1]:
                refuse(f"{zh} = {ko}: 「」 on one side only")
            name_zh, name_ko = (zh[1:-1], ko[1:-1]) if bracketed[0] else (zh, ko)
            if not has_cjk(name_zh) or not has_hangul(name_ko) or has_cjk(name_ko):
                refuse(f"{zh} = {ko}: not a Chinese word and its Korean")
            if name_zh not in plain(normalise(pair[0])) or name_ko not in plain(normalise(pair[1])):
                refuse(f"{zh} = {ko} is not in nanoka {where}")
            if kind == "official name":
                official = self.official_inner(name_zh)
                if official != name_ko:
                    refuse(f"{zh}: the current official Korean is {official!r}, not {name_ko!r}")
                if not name_like_field(where, name_zh, name_ko, pair):
                    refuse(f"{zh}: {where} is no name-like nanoka field (a name or title field, a 「」 span equal to "
                           "the name or a field whose whole Chinese text is the name): it holds the name only inside a "
                           "sentence (ruling K05)")
                if where.split(":", 1)[0] not in files:
                    refuse(f"{zh}: {where} is not the nanoka file of a character that owns the label ({files})")
            else:
                field = LABEL_FIELD.match(where)
                ability = self.nanoka.by_path.get(f"{field.group(1)}:.abilities[{field.group(2)}].id", ("", ""))[0] \
                    if field else ""
                if not field or self.skill_type(ability.strip()) not in types:
                    refuse(f"{zh}: {where} is no level-hint label of the same skill type ({types})")
                term = self.terms.get(name_zh)
                if term is not None and term not in (name_zh, name_ko):
                    refuse(f"{zh}: TERMS reads {term!r}")
        outdated, variants = self.audit(text, korean)
        if outdated or variants:
            refuse(f"outdated official names {outdated} or rejected rule renderings {variants}")
        return korean, {"rule": "nanoka-composed", "evidence": "data/game_ko/decisions.json desc_composed: coordinator "
                        "decision K03 (2026-12-01), a label nanoka, Global 2.3.7 and KO 2.3.1 lack, composed entirely "
                        "of official nanoka words with evidence for the same character or skill (checked word by word)",
                        "owners": owners, "words": [dict(word) for word in words]}

    def unused_compositions(self) -> list[str]:
        """decisions.json desc_composed entries that no DESC text took (K03): the label has a nanoka, Global or KO
        wording, which wins over a composition, or it is no 2.4.0 skill level-hint label."""
        texts = (self.decisions.get("desc_composed") or {}).get("texts", {})
        return sorted(text for text in texts if (self.prov_desc.get(text) or {}).get("rule") != "nanoka-composed")

    def protect_kept_names(self, terms: dict[str, str], categories: dict[str, str]) -> None:
        """A name kept Chinese (no source) maps to itself when shorter keys would translate part of it."""
        single = {k for k in terms if len(k) == 1}
        model = Translator(terms, single | set(self.decisions["exact_only_multi"]["keys"]),
                           set(self.decisions["strict_keys"]["keys"]), {})
        for key, info in sorted(self.rejected.items()):
            if info.get("rule") not in ("not-in-nanoka", "unresolved") or len(key) < 2 \
                    or info.get("category") not in PROPER_NAME_CATEGORIES:
                continue
            if model.tr(key) != key:
                terms[key] = key
                categories[key] = info["category"]
                self.prov_terms[key] = {"rule": "kept-no-source", "evidence": f"{info['rule']}: {info['evidence']}; "
                                        "maps to itself so shorter keys do not translate part of the name"}

    def refresh_fallback_names(self) -> None:
        """A Global/KO wording of a name uses the current official names and the maintainer term rules inside it
        (经验及甲硬币: 경험치 및 갑 코인 -> 경험치 및 비틀 코인), like a Global/KO description (D-rules)."""
        for key in sorted(self.terms):
            source = self.prov_terms.get(key) or {}
            if source.get("rule") not in FALLBACK_RULES:
                continue
            value, changes = self.refresh(key, self.terms[key], exclude=key)
            if changes["notation"]:
                # an old awakening/breakthrough rendering that cannot be told apart: the wording is not used, and the
                # name keeps its Chinese (listed in todo.json with the unresolved names)
                self.rejected[key] = {"category": self.categories.pop(key), "rule": "unresolved", "other_wording":
                                      self.terms.pop(key), "evidence": "Global/KO wording with an old awakening or "
                                      "breakthrough rendering that cannot be told apart: " + "; ".join(changes["notation"])}
                del self.prov_terms[key]
                self._owner_pattern = None
                continue
            if value != self.terms[key]:
                self.prov_terms[key] = {**source, "global_ko_wording": self.terms[key],
                                        "refreshed": {k: v for k, v in changes.items()
                                                      if v and k not in ("missing", "notation")}}
                self.terms[key] = value

    # --- battle-report rule names (review round 3, V3-M02) -------------------------------------------------------
    def rule_names(self) -> dict[str, str]:
        """The battle-report rule names -> where they come from: the analysis-rule target names of the battle-analysis
        payload (sweep) and the zh-CN catalog's '<name>：<effect>' lines of the battle-report buff and rule modules
        (RULE_NAME_CATALOG; one line, no placeholder).  Buff lines join them with '、'."""
        names = {r["text"]: "battle_analysis_catalog payload" for r in self.strings if "analysis-rule" in r["categories"]}
        for key, zh, _ko in self.catalog:
            if RULE_NAME_CATALOG.match(key) and "：" in zh and "{" not in zh and "\n" not in zh:
                names.setdefault(zh, f"zh-CN.json {key}")
        return dict(sorted(names.items()))

    def listed_term(self, piece: str) -> bool:
        """True when Global 2.3.7 or KO 2.3.1 list ``piece`` as a game term of its own (a key of RULE_NAME_TABLES)."""
        return any(piece in tables.get(group, {}) for tables in self.tables.values() for group in RULE_NAME_TABLES)

    def rule_name_source(self, piece: str, official_only: bool = False) -> tuple[str, dict] | None:
        """The official or fallback Korean of a rule-name part (V3-M02): as nanoka writes it as a 「」 name (also the
        name before the colon of a 「head：tail」 name: 「恶魔之血：诅咒」 = 「악마의 피: 저주」), else - for a part
        Global 2.3.7 / KO 2.3.1 list as a game term of its own (listed_term) - the glossary_240 official (nanoka)
        Korean, else (not with ``official_only``) the Global/KO wording (fallback_wording: glossary_240 baseline
        first)."""
        found = self.nanoka.bracket_evidence(piece)
        if found is not None and has_hangul(found[0]) and not has_cjk(found[0]):
            return found[0], {"rule": "nanoka-bracket", "evidence": found[1]}
        if not self.listed_term(piece):
            return None
        gl = self.glossary.get(piece) or {}
        if gl.get("status") == "official" and isinstance(gl.get("ko"), str) and gl["ko"] and not has_cjk(gl["ko"]):
            return gl["ko"], {"rule": "glossary-official", "evidence": "glossary_240 status official (nanoka)"}
        return None if official_only else self.fallback_wording(piece)

    def add_rule_name_parts(self) -> None:
        """V3-M02: parts of the battle-report rule names that the term pass leaves Chinese (the whole name, the parts
        around its '：', the part before a '（…）' note, and each Chinese run left) become TERMS keys when they have an
        official or fallback source (rule_name_source) - official parts first, then the Global/KO wordings, longest
        first, each refreshed like every fallback name - and the addition keeps two guards: the ko-KR pack shows the
        same Korean in every catalog line the term pass would put it in (D-pack), and no catalog line or DB string is
        left with more Chinese characters.  self.rule_name_report records the names, the parts added and the parts
        left Chinese."""
        deny = set(self.decisions["terms_deny"]["keys"])
        strict = set(self.decisions["strict_keys"]["keys"])
        before = Translator(self.terms, self.exact_only, strict & self.exact_only, {})
        names = self.rule_names()
        left = {name: before.tr(name) for name in names if has_cjk(before.tr(name))}
        # the game terms Global 2.3.7 / KO 2.3.1 list of their own are also looked for inside a longer Chinese run
        # (三层荒时无视 holds 荒时, 消耗蜘识全队 holds 蜘识); such an inner part needs an official source
        listed = {key for tables in self.tables.values() for group in RULE_NAME_TABLES
                  for key in tables.get(group, {}) if isinstance(key, str) and has_cjk(key)}
        pieces: dict[str, list[str]] = collections.defaultdict(list)
        whole: set[str] = set()
        for name, shown in left.items():
            parts = [name]
            head, sep, tail = name.partition("：")
            if sep:
                parts += [head.strip(), tail.strip(), re.split("[（(]", tail)[0].strip()]
            inner = []
            for run in re.findall(f"[{CJK_CLASS}]+", shown):
                parts.append(run)
                inner += [run[i:j] for i in range(len(run)) for j in range(i + 2, len(run) + 1)
                          if (i, j) != (0, len(run)) and run[i:j] in listed]
            whole.update(parts)
            for piece in dict.fromkeys(parts + inner):
                if len(piece) >= 2 and has_cjk(piece) and piece not in self.terms and piece not in deny and \
                        piece not in self.exe_names:
                    pieces[piece].append(name)
        found = {piece: self.rule_name_source(piece, official_only=piece not in whole) for piece in sorted(pieces)}
        order = sorted((p for p in found if found[p]), key=lambda p: (found[p][1]["rule"] in FALLBACK_RULES, -len(p), p))
        texts = sorted({zh for _key, zh, _ko in self.catalog if has_cjk(zh)} |
                       {r["text"] for r in self.strings if set(r["kinds"]) - {"internal"}})
        added: dict[str, dict] = {}
        dropped: dict[str, str] = {}
        for piece in order:
            value, source = found[piece]
            if source["rule"] in FALLBACK_RULES:
                wording = value
                value, changes = self.refresh(piece, value, exclude=piece)
                if changes["notation"]:
                    dropped[piece] = "old awakening/breakthrough rendering: " + "; ".join(changes["notation"])
                    continue
                if value != wording:  # as refresh_fallback_names() records it for the other fallback names
                    source = {**source, "global_ko_wording": wording, "refreshed": {
                        k: v for k, v in changes.items() if v and k not in ("missing", "notation")}}
            base = Translator(self.terms, self.exact_only, strict & self.exact_only, {})
            self.terms[piece] = value
            self._owner_pattern = None
            trial = Translator(self.terms, self.exact_only, strict & self.exact_only, {})
            pack = [key for key, zh, ko in self.catalog if piece in zh and isinstance(ko, str) and value not in ko
                    and piece in self.owned_terms(zh)]
            worse = [text for text in texts if piece in text
                     and len(CJK.findall(trial.tr(text))) > len(CJK.findall(base.tr(text)))]
            if pack or worse:
                del self.terms[piece]
                self._owner_pattern = None
                dropped[piece] = (f"the ko-KR pack shows other Korean in {len(pack)} catalog lines ({pack[0]})" if pack
                                  else f"{len(worse)} catalog lines or DB strings would keep more Chinese ({worse[0][:40]})")
                continue
            self.categories[piece] = "term"
            self.prov_terms[piece] = {**source, "rule_name_part": {"names": len(pieces[piece]),
                                                                  "examples": pieces[piece][:3]}}
            added[piece] = {"ko": value, "rule": source["rule"], "names": len(pieces[piece])}
        self.rule_name_report = {
            "names": len(names), "from_payload": sum(1 for v in names.values() if v.startswith("battle_analysis")),
            "from_catalog": sum(1 for v in names.values() if v.startswith("zh-CN.json")),
            "with_chinese_left_before": len(left),
            "parts_checked": len(pieces), "parts_added": dict(sorted(added.items())),
            "parts_not_added": dict(sorted(dropped.items())),
            "parts_without_source": len([p for p in pieces if not found[p]])}

    def finish_rule_name_report(self) -> None:
        """The rule names the final tables (term pass, no DESC hit: rule names are no DB texts) still leave Chinese in,
        the Chinese runs left, and the two-character EXACT_ONLY names inside those runs."""
        strict = set(self.decisions["strict_keys"]["keys"]) & self.exact_only
        after = Translator(self.terms, self.exact_only, strict, {})
        still = {name: after.tr(name) for name in self.rule_names() if has_cjk(after.tr(name))}
        runs = collections.Counter(run for shown in still.values() for run in re.findall(f"[{CJK_CLASS}]+", shown))
        exact_inside = sorted({key for key in self.exact_only if len(key) >= 2 and self.terms.get(key, key) != key
                               and any(key in run and key != run for run in runs)})
        self.rule_name_report.update({
            "with_chinese_left_after": len(still), "exact_only_inside": exact_inside,
            "chinese_runs_left": dict(sorted(runs.items(), key=lambda kv: (-kv[1], kv[0]))),
            "names_with_chinese_left": dict(sorted(still.items())),
            "names_with_chinese_left_forms": TERM_PASS_NOTE})  # K07

    @staticmethod
    def page_forms(record: dict) -> list[str]:
        """The forms in which a DB text reaches tr(): the normalised text, the CRLF text when the DB stores CRLF, and
        what the pages make of each (PAGE_MARKUP: skills/builds/arc pages; EFFECT_MARKUP: official-role awakenings)."""
        text = record["text"]
        raws = [text] + ([text.replace("\n", "\r\n")] if "crlf" in record["raw_forms"] and "\n" in text else [])
        forms: list[str] = []
        for raw in raws:
            forms += [raw, EFFECT_MARKUP.sub("", raw).strip(), " ".join(PAGE_MARKUP.sub("", raw).split())]
        return [form for form in dict.fromkeys(forms) if len(CJK.findall(form)) >= 2]

    def keep_chinese_texts(self, desc: dict[str, str]) -> None:
        """D-desc: every Exe (1074) text and every DB description/title text with no Korean source keeps its Chinese
        as a whole.  Each form the text reaches tr() in becomes an identity TERMS key (value == key: keep Chinese,
        the contract's own mechanism), so the term pass never half-translates it; names keep the normal rules.
        A label or value template with no source keeps its Chinese only when the term pass would leave Chinese -
        except a skill sentence nanoka lacks (D-src: skill sentences come from nanoka only) and a skill level-hint label
        or value template with no nanoka, Global 2.3.7 or KO 2.3.1 wording and no K03 composition of official nanoka
        words (D-src as amended 2026-12-01: the term pass would compose a label no source has, 「音域」传导伤害提升 ->
        「음역」传导피해 증가), which keep it as a whole too, unless the whole text is a game term (a translated TERMS
        key; for a label one that occurs outside the level-hint labels too and is no terms decision, which
        check_label_decisions() holds it to: ruling J01) or has no form of two or more Chinese characters (nothing a
        term could cut)."""
        model = Translator(self.terms, self.exact_only, set(self.decisions["strict_keys"]["keys"]) & self.exact_only,
                           desc)
        added: dict[str, tuple[str, dict]] = {}
        for record in self.strings:
            kinds, text = set(record["kinds"]), record["text"]
            payload_desc = "payload" in kinds and any(c.endswith("-desc") for c in record["categories"])
            if "name" in kinds or not (kinds & DESC_KINDS or payload_desc) or text in desc:
                continue
            exe = self.is_exe_only(record)
            nanoka_only = not exe and self.is_nanoka_only_text(record)
            skill_label = not exe and self.is_skill_label(record)
            if (nanoka_only or skill_label) and (self.terms.get(text, text) != text or not self.page_forms(record)):
                continue  # a whole game term reads like every other mention of it; '{0}次' has nothing to cut
            if not exe and not nanoka_only and not skill_label and "desc" not in kinds and not payload_desc and \
                    not has_cjk(model.tr(text)):
                continue  # a label the term pass shows wholly in Korean ('攻击力提升{0}' = '공격력 증가{0}')
            reason = ("exe-todo: Exe (1074) text, nanoka 1.5.4 ko still Chinese" if exe else
                      "not in nanoka 1.5.4; skill sentences, awakening and resonance texts come from nanoka only (D-src), "
                      "so no Global 2.3.7 / KO 2.3.1 text is used" if nanoka_only else
                      "skill level-hint label or value template with no nanoka 1.5.4, Global 2.3.7 or KO 2.3.1 wording "
                      "and no composition of official nanoka words (D-src as amended 2026-12-01, coordinator decision "
                      "K03): kept whole, never composed by the term pass" if skill_label else
                      "no Korean source: not in nanoka 1.5.4, Global 2.3.7 or KO 2.3.1")
            forms, skipped = [], []
            for form in self.page_forms(record):
                if normalise(form) in desc or (form in self.terms and self.terms[form] != form):
                    # DESC or a translated name already covers this exact string (desc() normalises CRLF: the
                    # markup-free CRLF form of the tagged Oneiroi passive is the nanoka-lines text of another row)
                    skipped.append(form)
                    continue
                forms.append(form)
                if form not in self.terms and form not in added:
                    added[form] = ("exe-todo" if exe else "desc-kept", {
                        "rule": "exe-todo-text" if exe else "kept-desc", "evidence": reason,
                        **({"text": text} if form != text else {})})
            self.kept_desc[text] = {"reason": reason, "exe": exe, "forms": forms, "skipped_forms": skipped,
                                    "categories": record["categories"]}
        for form, (category, source) in sorted(added.items()):
            self.terms[form] = form
            self.categories[form] = category
            self.prov_terms[form] = source
        self._owner_pattern = None

    def label_records(self) -> list[dict]:
        """The skill level-hint labels and value templates of the DB (no name, a desc or label column)."""
        return [r for r in self.strings if self.is_skill_label(r) and "name" not in r["kinds"]
                and set(r["kinds"]) & DESC_KINDS]

    def occurs_outside_labels(self, key: str) -> bool:
        """True when ``key`` occurs in a zh-CN catalog line or in a display string the DB or the battle-analysis payload
        holds in another place than a level-hint label (an occurrence of another category, not internal): a game term
        of its own.  全队攻击提升 occurs only as the level-hint label of GA_BlackBird_UltraSkill and
        GA_BlackBird_Evolve_UltraSkill (and inside an internal suit review note), so it is none (ruling J01)."""
        if self._outside_labels is None:
            texts = [zh for _key, zh, _ko in self.catalog]
            texts += [r["text"] for r in self.strings
                      if any(o[3] != "internal" and o[4] not in SKILL_LABEL_TEXTS for o in r["occurrences"])]
            self._outside_labels = "\n".join(texts)
        return key in self._outside_labels

    def check_label_decisions(self, desc: dict[str, str]) -> None:
        """Coordinator ruling J01 (fix round 5), with K03: a skill level-hint label or value template reads Korean only
        through a DESC text - nanoka text, the Global 2.3.7 / KO 2.3.1 wording or a K03 composition (desc_composed).
        Raises ValueError for a decisions.json 'terms' entry that would make a label Korean otherwise (a label with no
        DESC text whose display the term pass changes through a terms decision: 全队攻击提升 = 팀 전체 공격력 증가 until
        fix round 4), and for a label with no DESC text that is itself a translated TERMS key of another source while
        that key occurs nowhere outside the level-hint labels (no game term of its own: occurs_outside_labels)."""
        decided = set(self.decisions["terms"]) & set(self.terms)
        strict = set(self.decisions["strict_keys"]["keys"]) & self.exact_only
        model = Translator(self.terms, self.exact_only, strict, desc)
        rest = {key: value for key, value in self.terms.items() if key not in decided}
        base = Translator(rest, self.exact_only & set(rest), strict & set(rest), desc)
        for record in self.label_records():
            text = record["text"]
            if normalise(text) in desc:
                continue
            for form in dict.fromkeys([text] + self.page_forms(record)):
                if model.tr(form) != base.tr(form):
                    keys = sorted(key for key in decided if key in form)
                    raise ValueError(
                        f"decisions.json terms {keys} would make the skill level-hint label {text!r} Korean "
                        f"({model.tr(form)!r}): a label takes nanoka text, the Global 2.3.7 / KO 2.3.1 wording or a "
                        "desc_composed composition of official nanoka words (K03), never a terms entry (ruling J01); "
                        "move the entry to desc_withdrawn")
            value = self.terms.get(text)
            if value is not None and value != text and not self.occurs_outside_labels(text):
                raise ValueError(
                    f"the skill level-hint label {text!r} is the TERMS key {text} = {value} "
                    f"({(self.prov_terms.get(text) or {}).get('rule')}), which occurs nowhere outside the level-hint "
                    "labels: no game term of its own, so it would only give the label a wording no source has "
                    "(ruling J01)")

    # --- assembly -----------------------------------------------------------------------------------------
    def exact_only_of(self) -> set[str]:
        terms, categories = self.terms, self.categories
        exact_only = {k for k in terms if len(k) == 1} | (set(self.decisions["exact_only_multi"]["keys"]) & set(terms))
        # two-character skill/awakening/arc-effect names are ordinary words too (破局, 追猎, 清唱 ...): only when
        # they stand alone; inside descriptions DESC already carries the official text
        exact_only |= {k for k in terms if len(k) == 2 and categories.get(k) in SHORT_NAME_CATEGORIES and terms[k] != k}
        return exact_only

    def run(self) -> dict:
        terms, categories = self.build_terms()
        self.protect_kept_names(terms, categories)
        self.terms, self.categories = terms, categories
        self.exact_only = self.exact_only_of()
        self.check_runtime_labels()
        self.add_rule_name_parts()
        self.exact_only = self.exact_only_of()
        self.check_label_word_decisions()
        self.refresh_fallback_names()
        self.exact_only = exact_only = self.exact_only_of()
        desc = self.build_desc()
        self.keep_chinese_texts(desc)
        self.check_label_decisions(desc)
        self.finish_rule_name_report()
        strict = set(self.decisions["strict_keys"]["keys"]) & exact_only
        dataset = self.sweep["meta"]["databases"]["game"]["dataset_id"]
        digest = hashlib.sha256(json.dumps([terms, categories, sorted(exact_only), sorted(strict), desc],
                                           ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]
        return {"terms": terms, "categories": categories, "exact_only": exact_only, "strict": strict,
                "desc": desc, "version": f"2.4.0-ko.{dataset}.{digest}"}


# -------------------------------------------------------------------------------------------------------- reports
class Reporter:
    def __init__(self, gen: Generator, out: dict):
        self.gen, self.out = gen, out
        self.tr = Translator(out["terms"], out["exact_only"], out["strict"], out["desc"])

    def classify(self, record: dict) -> tuple[str, str]:
        text, kinds = record["text"], set(record["kinds"])
        terms, desc = self.out["terms"], self.out["desc"]
        if kinds <= {"internal"}:
            return "internal", ""
        if text in desc:
            return "desc", ""
        if text in terms:
            return ("kept" if terms[text] == text else "terms-exact"), terms[text]
        result = self.tr.tr(text)
        if not has_cjk(result):
            return "terms-full", result
        if result != text:
            return "partial", result
        return "none", result

    def reason(self, record: dict, status: str, result: str) -> str:
        gen = self.gen
        text = record["text"]
        cats = set(record["categories"])
        kinds = set(record["kinds"])
        if status == "internal":
            return "internal-only: not shown as game text (review notes, JSON, asset paths, settings descriptions)"
        if text in gen.pack_exact:
            return f"pack: whole ko-KR catalog message ('{best(gen.pack_exact[text])}'), shown by the catalog projection"
        if gen.is_exe_only(record) or (status == "kept" and gen.prov_terms.get(text, {}).get("rule") == "exe-todo"):
            whole = "; shown in Chinese as a whole (D-desc)" if status == "kept" and "name" not in kinds else ""
            return f"exe-todo: Exe (1074) kit text, nanoka 1.5.4 ko still Chinese{whole}"
        prov = gen.prov_terms.get(text) or {}
        if status == "kept":
            category = next(iter(sorted(cats)))
            rule = prov.get("rule")
            if rule == "kept-desc":
                return self.no_source(record) + "; shown in Chinese as a whole (D-desc)"
            if rule == "kept-no-source":
                if str(prov.get("evidence", "")).startswith("not-in-nanoka"):
                    return f"not-in-nanoka: {category} names come from nanoka only (maintainer rule); kept whole so " \
                           "that no part of it is translated"
                return f"no-source: {category} name with no nanoka, Global 2.3.7 or KO 2.3.1 wording; kept whole so " \
                       "that no part of it is translated"
            return {"kept-chinese": "kept-chinese: glossary_240 keeps this name Chinese and nanoka has no Korean",
                    "nanoka-untranslated": "nanoka-untranslated: nanoka 1.5.4 ko has the Chinese text"}.get(
                rule, "kept: name kept Chinese on purpose")
        rej = gen.rejected.get(plain(text)) or gen.rejected.get((BRACKETED.match(plain(text)) or [None, ""])[1] or "")
        if rej and rej.get("rule") == "not-in-nanoka":
            return f"not-in-nanoka: {next(iter(sorted(cats)))} names come from nanoka only (maintainer rule)"
        if rej and rej.get("rule") == "unresolved":
            return f"no-source: {next(iter(sorted(cats)))} name with no nanoka, Global 2.3.7 or KO 2.3.1 wording"
        if "analysis-rule" in cats or "environment" in cats:
            return "pack-projection: analysis/environment line; the ko-KR catalog projection translates the line, " \
                   "TERMS only the game names inside"
        return self.no_source(record)

    def no_source(self, record: dict) -> str:
        """Why a DB text has no Korean (no nanoka, Global 2.3.7 or KO 2.3.1 text for it)."""
        cats, kinds = set(record["categories"]), set(record["kinds"])
        if cats & {"feast", "feast-label", "feast-desc"}:
            return "not-in-nanoka: feast text (争锋赏宴) not in nanoka 1.5.4; no Global/KO text either"
        if cats & {"season", "season-buff", "season-desc"}:
            return "not-in-nanoka: outer-realm season text not in nanoka 1.5.4; no Global/KO text either"
        if cats & {"clone", "clone-category", "clone-desc"}:
            return "not-in-nanoka: clone text not in nanoka 1.5.4; no Global/KO text either"
        if cats & {"divination", "divination-desc"}:
            return "not-in-nanoka: divination (witch) buff text not in nanoka 1.5.4; no Global/KO text either"
        if cats & NANOKA_ONLY_TEXTS:
            return ("not-in-nanoka: skill sentence (title, description, short, unlock or flavour text) or awakening or "
                    "resonance text nanoka 1.5.4 does not have; they come from nanoka only (D-src), so no Global 2.3.7 "
                    "/ KO 2.3.1 text is used")
        if cats & SKILL_LABEL_TEXTS:
            return ("no-source: skill level-hint label or value template with no nanoka 1.5.4, Global 2.3.7 or KO 2.3.1 "
                    "wording and no composition of official nanoka words (D-src as amended 2026-12-01, coordinator "
                    "decision K03: decisions.json desc_composed); never composed by the term pass")
        if cats & {"mechanic-constant", "ui-db"}:
            return "upstream-authored DB label with no Korean source; the TERMS cover the game words in it"
        if kinds & {"desc", "label"} and self.gen.nanoka.lookup(record["text"])[0] is None:
            if record.get("new_in_240"):
                return "db-text-not-in-nanoka: new or changed 2.4.0 text that nanoka 1.5.4 does not have verbatim"
            return "db-text-not-in-nanoka: no nanoka, Global or KO text for this exact string"
        if "monster" in cats or "place" in cats:
            return "not-in-nanoka: monster/place name not in nanoka 1.5.4"
        return "unresolved: no source"

    def run(self) -> tuple[dict, dict, str]:
        gen, out = self.gen, self.out
        per_string = []
        by_cat: dict[str, dict[str, collections.Counter]] = {
            "db": collections.defaultdict(collections.Counter), "payload": collections.defaultdict(collections.Counter)}
        by_kind: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        groups: dict[str, collections.Counter] = {"db": collections.Counter(), "payload": collections.Counter(),
                                                  "internal": collections.Counter()}
        leftovers = []
        for record in gen.strings:
            status, result = self.classify(record)
            group = self.group(record)
            groups[group][status] += 1
            if group in by_cat:
                for c in record["categories"]:
                    by_cat[group][c][status] += 1
            by_kind["+".join(record["kinds"])][status] += 1
            entry = {"text": record["text"], "status": status, "kinds": record["kinds"], "categories": record["categories"]}
            if status in ("partial", "none", "kept", "internal"):
                entry["reason"] = self.reason(record, status, result)
                if status == "partial":
                    entry["term_pass"] = result  # K07: before the display's punctuation step (TERM_PASS_NOTE)
                entry["where"] = [f"{o[0]}:{o[1]} [{o[2]}]" for o in record["occurrences"][:3]]
                entry["occurrences"] = len(record["occurrences"])
                leftovers.append(entry)
            per_string.append(entry)
        totals = collections.Counter(e["status"] for e in per_string)
        display_total = sum(n for s, n in totals.items() if s != "internal")
        db_total = sum(groups["db"].values())
        translated = ("desc", "terms-exact", "terms-full")
        db_translated = sum(groups["db"][s] for s in translated)
        all_translated = sum(totals[s] for s in translated)
        skill = self.skill_texts()
        # D-src as amended 2026-12-01: the labels that take a Global/KO wording would otherwise keep their Chinese (as
        # before the amendment; a label that is a whole TERMS name, 持续时间, was translated then too), so the shares
        # without them are the shares of the former rule on the same tables
        labels = {r["text"] for r in gen.strings if gen.is_skill_label(r) and r["text"] in out["desc"]
                  and gen.prov_desc[r["text"]]["rule"].startswith(("global", "ko231"))
                  and out["terms"].get(r["text"], r["text"]) == r["text"]}
        label_db = sum(1 for r in gen.strings if r["text"] in labels and self.group(r) == "db")
        label_all = sum(1 for r in gen.strings if r["text"] in labels and self.group(r) != "internal")
        skill["labels"]["shares"] = {
            "db": {"with_global_ko_labels": round(db_translated / max(db_total, 1), 4),
                   "labels_nanoka_only": round((db_translated - label_db) / max(db_total, 1), 4)},
            "all": {"with_global_ko_labels": round(all_translated / max(display_total, 1), 4),
                    "labels_nanoka_only": round((all_translated - label_all) / max(display_total, 1), 4)}}
        coverage = {
            "meta": {"generated_by": "tools/gen_game_ko.py", "version": out["version"],
                     "sweep": {k: v for k, v in gen.sweep["meta"].items() if k in ("counts", "databases")},
                     "statuses": {
                         "desc": "DESC exact hit (DAO boundary; also whole-text at display)",
                         "terms-exact": "the whole string is a TERMS key",
                         "terms-full": "TERMS substitution (tr() model) leaves no Chinese",
                         "partial": "TERMS translate part of it; Chinese remains",
                         "none": "nothing translates", "kept": "TERMS keeps the Chinese on purpose",
                         "internal": "not game text"},
                     "term_pass": "leftovers[].term_pass and rule_names.names_with_chinese_left: " + TERM_PASS_NOTE,
                     "model": "KO 2.3.1 tr(): whole-text hit, longest-first multi-character substitution, "
                              "EXACT_ONLY keys only with no CJK neighbour, STRICT_KEYS only at a non-word boundary"},
            "totals": dict(sorted(totals.items())),
            "groups": {k: dict(sorted(v.items())) for k, v in groups.items()},
            "groups_note": "db = strings of DB columns (name/desc/label; a string also present in the battle-analysis "
                           "payload counts here); payload = strings only in the xz-JSON battle-analysis catalog (no DAO "
                           "hook; analysis and environment lines are projected by the ko-KR catalog first); internal = "
                           "not game text",
            "display_strings": display_total,
            "db_strings": db_total,
            "db_translated_share": round(db_translated / max(db_total, 1), 4),
            "translated_share": round(all_translated / max(display_total, 1), 4),
            "by_category": {g: {k: dict(sorted(v.items())) for k, v in sorted(c.items())} for g, c in by_cat.items()},
            "by_kind": {k: dict(sorted(v.items())) for k, v in sorted(by_kind.items())},
            "rules": {"terms": dict(sorted(collections.Counter(v["rule"] for v in gen.prov_terms.values()).items())),
                      "desc": dict(sorted(collections.Counter(v["rule"] for v in gen.prov_desc.values()).items()))},
            "name_desc_overlap": sorted(gen.overlap),
            "stale_old_descriptions": sorted(gen.stale, key=lambda e: e["text"]),
            "checks": self.checks(),
            "refresh_evidence": self.refresh_evidence(),
            "identity_keys": self.identity_keys(),
            "kept_texts": self.kept_texts(),
            "skill_texts": skill,
            "rule_names": gen.rule_name_report,
            "runtime_labels": gen.runtime_label_report,
            "evidence_classes": self.evidence_classes(),
            "known_cases": self.known_cases(),
            "conflicts": self.conflicts(),
            "risky_keys": self.risky_keys(),
            "strict_keys": {"keys": sorted(out["strict"]), "reason": gen.decisions["strict_keys"]["reason"],
                            "dropped_from_ko231": sorted({"中", "级", "金", "紫", "蓝", "绿", "橙", "无", "高", "低", "乱"}
                                                         - out["strict"]),
                            "exact_only": sorted(out["exact_only"])},
            "leftovers": leftovers,
        }
        todo = self.todo(leftovers)
        md = self.markdown(coverage, todo)
        return coverage, todo, md

    @staticmethod
    def group(record: dict) -> str:
        kinds = set(record["kinds"])
        if kinds & {"name", "desc", "label"}:
            return "db"
        if "payload" in kinds:
            return "payload"
        return "internal"

    def checks(self) -> dict:
        """Table checks, and the D-rules audit (Generator.audit) of every non-official Korean text - the Global/KO
        DESC values and the Global/KO wordings of names: the official names each text is held to, the outdated ones
        left, the owned TERMS names it is not held to by design (Generator.NOT_CHECKED) and, of those, the official
        names whose Korean the text does not contain."""
        gen, out = self.gen, self.out
        terms = out["terms"]
        outdated, variants, absent = [], [], []
        held: collections.Counter = collections.Counter()  # how a (text, name) check is made -> count
        skipped: collections.Counter = collections.Counter()  # NOT_CHECKED reason -> (text, name) count
        nonofficial = sorted(k for k, s in gen.prov_desc.items() if s["rule"].startswith(NONOFFICIAL_DESC_PREFIXES))
        fallback = sorted(k for k, s in gen.prov_terms.items() if s.get("rule") in FALLBACK_RULES)
        texts = [(key, out["desc"][key], None, "desc") for key in nonofficial] + \
                [(key, terms[key], key, "fallback-name") for key in fallback]
        notation = []
        for key, ko, exclude, source in texts:
            label = key if exclude else key[:120]
            names, rules = gen.audit(key, ko, exclude)
            if names:
                outdated.append({"text": label, "names": names})
            if rules:
                variants.append({"text": label, "rule_terms": rules})
            if withdrawn_awakening_forms(key, ko):
                notation.append({"text": label, "forms": withdrawn_awakening_forms(key, ko)})
            seen = set(gen.checked_names(key, exclude))
            held["current TERMS name"] += len(seen)
            for name, _korean, how in gen.bracket_names(key, exclude, kinds=True):
                if name not in seen:
                    seen.add(name)
                    held[how] += 1
            reasons: dict[str, str] = {}
            for start, end, name in gen.owned_spans(key, exclude):
                reason = gen.name_scope(key, start, end, name)
                if name not in seen and reason is not None:
                    reasons.setdefault(name, reason)
            for name, reason in reasons.items():
                skipped[reason] += 1
                # an EXACT_ONLY name is reported only when it is official (其他 = 기타 is a glossary wording)
                if reason in ("exact-only", "inside-longer-name", "level-hint-label") and terms[name] not in ko \
                        and (gen.refresh_kind(name) or gen.is_label(name)):
                    absent.append({"text": label, "source": source, "name": name, "official": terms[name],
                                   "reason": reason})
        return {
            "empty_values": sorted(k for k, v in terms.items() if not v) + sorted(k for k, v in out["desc"].items() if not v),
            "terms_keys_without_cjk": sorted(k for k in terms if not has_cjk(k)),
            "desc_values_with_lost_tags": sorted(k for k, v in out["desc"].items()
                                                 if set(TAG_NAME.findall(k)) - set(TAG_NAME.findall(v))),
            "nonofficial_texts_checked": len(nonofficial),
            "nonofficial_fallback_names_checked": len(fallback),
            "official_name_checks": {
                "note": "distinct (text, name) checks of the outdated-name audit over the non-official DESC texts and "
                        "fallback names: current TERMS names (Generator.checked_names), names as nanoka writes them "
                        "in 「」 (nanoka-bracket), nanoka 「」 names of three or more characters written without 「」 "
                        "(nanoka-name) and decisions.json old_renderings names with an official ko (old-rendering)",
                "counts": dict(sorted(held.items())), "total": sum(held.values())},
            "nonofficial_outdated_official_names": outdated,
            "names_not_checked": {
                "note": "owned TERMS names of the same texts that the audit does not hold to their TERMS Korean, by "
                        "reason (distinct (text, name)); 'official_korean_absent' lists the official names among them "
                        "whose Korean the text does not contain",
                "reasons": {reason: gen.NOT_CHECKED[reason] for reason in sorted(skipped)},
                "counts": dict(sorted(skipped.items())), "official_korean_absent": absent},
            "nonofficial_rejected_rule_variants": variants,
            "nonofficial_withdrawn_awakening_forms": notation,
            "withdrawn_awakening_forms_in_tables": sorted(
                f"{table}: {key[:60]}" for table, entries in (("TERMS", terms), ("DESC", out["desc"]))
                for key, value in entries.items() if value != key and withdrawn_awakening_forms(key, value)),
        }

    def refresh_evidence(self) -> dict:
        """Coordinator ruling J02a (fix round 5): what refresh() may substitute in a non-official text, the checked
        nanoka evidence of every decisions.json 'terms' entry and old_renderings ko (Generator.nanoka_word_evidence),
        and the label words refresh() put into Global/KO texts with that evidence."""
        gen, terms = self.gen, self.out["terms"]
        decisions = {}
        for key, entry in sorted(gen.decisions["terms"].items()):
            checked = gen.checked_nanoka(gen.prov_terms.get(key)) if key in terms else {}
            decisions[key] = {"ko": entry.get("ko"), "kind": checked.get("kind"), "paths": checked.get("paths", []),
                              "refresh_may_substitute": bool(checked)}
        old = {}
        for name, entry in sorted((gen.decisions.get("old_renderings", {}).get("names") or {}).items()):
            if entry.get("ko"):
                checked = gen.old_rendering_evidence(name) or {}
                old[name] = {"ko": entry["ko"], "kind": checked.get("kind"), "paths": checked.get("paths", [])}
        words = {text: source["label_words"] for text, source in sorted(gen.prov_desc.items())
                 if source.get("label_words")}
        # K06: the TERMS names whose only evidence is a nanoka level-hint label, and whether a recorded 'label word'
        # decision lets refresh() substitute one (in the level-hint labels and value templates only)
        label_terms = {key: {"ko": terms[key], "evidence": gen.prov_terms[key]["evidence"],
                             "label_word_decision": dict(gen.label_word_decision(key) or {})}
                       for key in sorted(terms) if gen.is_label(key)}
        return {"rule": J02A_RULE,
                "terms_decisions": decisions,
                "terms_decisions_without_nanoka_evidence": sorted(k for k, v in decisions.items() if not v["kind"]),
                "old_renderings_with_ko": old, "level_hint_label_terms": label_terms,
                "label_words_substituted": words}

    def identity_keys(self) -> dict:
        """Every TERMS key that maps to itself (keeps the Chinese on purpose), by what it stands for: the forms in
        which the kept description texts reach tr() (D-desc), and names (Exe kit names, names with no source)."""
        gen, terms = self.gen, self.out["terms"]
        identity = {k for k, v in terms.items() if k == v}
        forms = {form for info in gen.kept_desc.values() for form in info["forms"]}

        def by_rule(keys: set[str]) -> dict[str, int]:
            return dict(sorted(collections.Counter(gen.prov_terms[k]["rule"] for k in keys).items()))

        return {"total": len(identity), "by_rule": by_rule(identity),
                "forms_of_kept_texts": len(forms & identity), "forms_of_kept_texts_by_rule": by_rule(forms & identity),
                "forms_of_kept_texts_not_identity": sorted(forms - identity),
                "names": len(identity - forms), "names_by_rule": by_rule(identity - forms)}

    def kept_texts(self) -> dict:
        """D-desc: the description, title and label texts kept Chinese as a whole, the distinct forms they reach tr()
        in (each an identity TERMS key), and their page forms that another entry translates instead (that form is
        itself a DESC text or a translated name, and shows that Korean)."""
        gen, out = self.gen, self.out
        covered = []
        for text, info in sorted(gen.kept_desc.items()):
            for form in info["skipped_forms"]:
                key = normalise(form)
                shown_by = (f"DESC {gen.prov_desc[key]['rule']}" if key in out["desc"]
                            else f"TERMS {gen.prov_terms[form]['rule']}")
                covered.append({"text": text, "form": form, "shown_by": shown_by})
        exe = sum(1 for info in gen.kept_desc.values() if info["exe"])
        return {"texts": len(gen.kept_desc), "exe": exe, "other": len(gen.kept_desc) - exe,
                "distinct_forms": len({form for info in gen.kept_desc.values() for form in info["forms"]}),
                "texts_without_forms": sorted(t for t, info in gen.kept_desc.items() if not info["forms"]),
                "texts_with_forms_shown_in_korean": len({c["text"] for c in covered}),
                "forms_shown_in_korean": covered}

    def skill_texts(self) -> dict:
        """D-src (review round 2, N01; amended by the maintainer on 2026-12-01): how the skill texts of the DB are
        covered.  'sentences' (skill title, description, short, unlock and flavour texts; awakening and resonance
        descriptions): nanoka text or a decision (DESC), kept Chinese (D-desc), a whole game term, or nothing to cut.
        'labels' (level-hint labels and value templates): the same, the Global 2.3.7 / KO 2.3.1 wordings among the DESC
        rules (global-desc, ko231-desc, ...: 'korean_by_source'), 'refreshed' = those whose wording took a current
        official name or a maintainer rule, 'nanoka_composed' = the K03 compositions of official nanoka words (counted
        as COMPOSED_SOURCE, apart from nanoka's own text), 'kept' = the labels with no nanoka, Global or KO wording and
        no composition ('kept_reasons': why), and 'withdrawn_decisions' = the hand decisions withdrawn for labels
        (decisions.json desc_withdrawn) with what each label shows now."""
        gen, out = self.gen, self.out

        def cover(records: list[dict]) -> dict:
            rules: collections.Counter = collections.Counter()
            kept, game_terms, nothing_to_cut, other = [], [], [], []
            for record in records:
                text = record["text"]
                if text in out["desc"]:
                    rules[gen.prov_desc[text]["rule"]] += 1
                elif text in gen.kept_desc:
                    kept.append(text)
                elif out["terms"].get(text, text) != text:
                    game_terms.append(text)
                elif not gen.page_forms(record):
                    nothing_to_cut.append(text)
                else:
                    other.append(text)
            return {"texts": len(records), "desc": sum(rules.values()), "desc_rules": dict(sorted(rules.items())),
                    "kept": len(kept), "kept_exe": sum(1 for t in kept if gen.kept_desc[t]["exe"]),
                    "kept_with_forms_shown_in_korean": sorted(t for t in kept if gen.kept_desc[t]["skipped_forms"]),
                    "game_terms": {t: out["terms"][t] for t in sorted(game_terms)},
                    "nothing_to_cut": sorted(nothing_to_cut), "other": sorted(other)}

        def records(test) -> list[dict]:
            return [r for r in gen.strings if test(r) and "name" not in r["kinds"] and set(r["kinds"]) & DESC_KINDS]

        sentences = cover(records(gen.is_nanoka_only_text))
        label_records = records(gen.is_skill_label)
        labels = cover(label_records)
        nonofficial = [r["text"] for r in label_records if r["text"] in out["desc"]
                       and gen.prov_desc[r["text"]]["rule"].startswith(("global", "ko231"))]
        by_source: collections.Counter = collections.Counter()
        for text in [r["text"] for r in label_records if r["text"] in out["desc"]]:
            rule = gen.prov_desc[text]["rule"]
            by_source["global" if rule.startswith("global") else "ko231" if rule.startswith("ko231") else
                      "terms" if rule == "terms-consistent" else COMPOSED_SOURCE if rule == "nanoka-composed" else
                      "nanoka"] += 1
        refreshed = sorted(t for t in nonofficial if gen.prov_desc[t]["rule"].endswith("-renamed")
                           or gen.prov_desc[t].get("maintainer_rules") or gen.prov_desc[t].get("refreshed"))
        label_texts = {r["text"] for r in label_records}
        kept_texts = sorted(t for t in gen.kept_desc if t in label_texts)
        # K03 (2026-12-01): the compositions, and the hand decisions withdrawn for labels with what they show now
        withdrawn = (gen.decisions.get("desc_withdrawn") or {}).get("texts", {})
        labels.update({"korean_by_source": dict(sorted(by_source.items())), "global_ko": len(nonofficial),
                       "refreshed": refreshed, "kept_texts": kept_texts,
                       "nanoka_composed": {t: out["desc"][t] for t in sorted(label_texts & set(out["desc"]))
                                           if gen.prov_desc[t]["rule"] == "nanoka-composed"},
                       # ruling J02b (fix round 5): labels whose own wording differs from the TERMS name of the same
                       # whole text, which stays for the other paths
                       "wording_apart_from_terms": {
                           t: {"desc": out["desc"][t], "desc_rule": gen.prov_desc[t]["rule"], "terms": out["terms"][t],
                               "terms_rule": gen.prov_terms[t]["rule"]}
                           for t in sorted(label_texts & set(out["desc"]))
                           if out["terms"].get(t, t) not in (t, out["desc"][t])},
                       "kept_reasons": {t: (withdrawn.get(t) or {}).get("withdrawn") or gen.kept_desc[t]["reason"]
                                        for t in kept_texts},
                       "withdrawn_decisions": {
                           t: {"withdrawn_ko": entry.get("ko"),
                               "shown": out["desc"].get(t) or out["terms"].get(t) or t,
                               "rule": (gen.prov_desc.get(t) or gen.prov_terms.get(t) or {}).get("rule"),
                               "reason": entry.get("withdrawn")}
                           for t, entry in sorted(withdrawn.items()) if t in label_texts}})
        return {"sentences": sentences, "labels": labels}

    @staticmethod
    def nested_sources(key: str, source: dict):
        """(name, provenance) of each resolution inside a TERMS provenance entry: the entry itself, the name inside a
        rich-text tag or 「」, the prefix and the name of a composed skill title."""
        rule, evidence = source.get("rule"), source.get("evidence")
        if rule in ("tagged", "bracketed") and isinstance(evidence, dict):
            inner = re.fullmatch(r"<[A-Za-z]+>(.+?)</>", key) or BRACKETED.match(key)
            yield from Reporter.nested_sources(inner.group(1) if inner else key, evidence)
        elif rule == "composed-title" and isinstance(evidence, dict):
            head, tail = re.split("[:：]", key, maxsplit=1)
            yield from Reporter.nested_sources(head, evidence.get("prefix") or {})
            yield from Reporter.nested_sources(tail.strip(), evidence.get("name") or {})
        else:
            yield key, source

    def source_rank(self, name: str, source: dict) -> int | None:
        """Evidence rank of the strongest nanoka text a nanoka-derived or nanoka-span value of ``name`` comes from."""
        nanoka = self.gen.nanoka
        if source.get("rule") == "nanoka-derived":
            segments, template, sources = nanoka.derived(name)
            pool = segments or template
            return sources[best(pool)][0] if pool and best(pool) in sources else None
        if source.get("rule") == "nanoka-span":
            spans = (source.get("evidence") or {}).get("rich-text spans") or {}
            for table_key in (name, f"「{name}」"):
                where = nanoka.span_where.get(table_key) or {}
                if spans and set(spans) <= set(where):
                    return where[best(collections.Counter(spans))][0]
        return None

    @staticmethod
    def outranked_in(key: str, source: dict) -> list[dict]:
        """The weaker nanoka matches a stronger one outranked inside a TERMS provenance entry, with the name each one
        is about (Generator.strongest_name)."""
        found = []
        for name, inner in Reporter.nested_sources(key, source):
            beaten = inner.get("outranks")
            if isinstance(beaten, dict):
                found.append({"name": name, "value": beaten.get("value"), "evidence": beaten.get("evidence"),
                              "by_rule": inner.get("rule"), "by": inner.get("evidence")})
        return found

    def evidence_classes(self) -> dict:
        """V2-N04/V3-N03: the TERMS values whose nanoka evidence is a voice line or a profile section (the weakest
        EVIDENCE_CLASSES entry), the derived/span values whose strongest source text is one, the values for which a
        stronger class outranked such a match, and the other names nanoka also has as one (with the same Korean, or
        not used)."""
        gen, terms = self.gen, self.out["terms"]
        weak = len(EVIDENCE_CLASSES) - 1
        resting, sourced, outranked, also = [], [], [], []
        for key in sorted(terms):
            if terms[key] == key:
                continue
            source = gen.prov_terms.get(key) or {}
            paths = sorted({p for p in evidence_paths(source) if evidence_rank(p) == weak})
            if paths:
                resting.append({"zh": key, "ko": terms[key], "rule": source.get("rule"), "evidence": paths})
            for name, inner in self.nested_sources(key, source):
                if self.source_rank(name, inner) == weak:
                    sourced.append({"zh": key, "ko": terms[key], "rule": inner.get("rule"), "name": name})
            beaten = self.outranked_in(key, source)
            if beaten:
                outranked.append({"zh": key, "ko": terms[key], "rule": source.get("rule"), "outranked": beaten})
                continue
            weak_renderings = gen.nanoka.voice_or_profile(key)
            if weak_renderings:
                also.append({"zh": key, "ko": terms[key], "rule": source.get("rule"),
                             "evidence": sorted(set(evidence_paths(source))) or source.get("evidence"),
                             "voice_or_profile": weak_renderings})
        return {"classes": list(EVIDENCE_CLASSES),
                "rule": "a nanoka lookup takes the strongest class (then the same field before the field without "
                        "rich-text tags, then the most frequent rendering); the name after the skill prefix of a "
                        "nanoka title outranks a same-field match of a weaker class with another Korean "
                        "(Generator.strongest_name)",
                "terms_resting_on_voice_or_profile": resting,
                "derived_or_span_values_from_voice_or_profile_only": sourced,
                "outranked_voice_or_profile_matches": outranked,
                "names_also_in_voice_or_profile": also}

    def known_cases(self) -> dict:
        gen, out = self.gen, self.out
        terms, desc = out["terms"], out["desc"]
        result = {}
        verify = {}
        for key, expected in gen.decisions["verify"]["terms"].items():
            verify[key] = {"expected": expected, "actual": terms.get(key), "ok": terms.get(key) == expected,
                           "rule": (gen.prov_terms.get(key) or {}).get("rule")}
        result["verified_additions"] = verify
        # Elyms 1090, Akane 1057 and other entities: 2.4.0 strings and how they are covered
        for label, owners in gen.decisions["verify"]["entities"].items():
            stats = collections.Counter()
            rules = collections.Counter()
            missing = []
            for record in gen.strings:
                if not (self.gen.row_owner(record) & set(owners)) or set(record["kinds"]) <= {"internal"}:
                    continue
                status, _ = self.classify(record)
                stats[status] += 1
                rules[(gen.prov_desc.get(record["text"]) or gen.prov_terms.get(plain(record["text"])) or {}).get("rule", "-")] += 1
                if status in ("partial", "none"):
                    missing.append(record["text"][:120])
            result[label] = {"statuses": dict(sorted(stats.items())), "rules": dict(sorted(rules.items())),
                             "not_fully_covered": sorted(missing)}
        changed = collections.Counter()
        for record in gen.strings:
            if record.get("new_in_240") and self.group(record) == "db":
                changed[self.classify(record)[0]] += 1
        result["new_or_changed_in_240 (DB strings absent from the 2.3.1 DBs)"] = {
            "statuses": dict(sorted(changed.items())), "rules": {}}
        result["orphaned_231_desc"] = self.orphans()
        return result

    def orphans(self) -> dict:
        """KO 2.3.1 DESC keys (identical in Global 2.3.7) that matched the 2.3.1 DBs but no 2.4.0 string."""
        gen = self.gen
        current = set(gen.by_text)
        ko, gl = gen.desc_tables["ko231"], gen.desc_tables["global"]
        shared = sorted(k for k in ko if k in gl and k not in current and has_cjk(k))
        old = old_db_rows(gen.work, set(shared))
        orphans = []
        by_owner = collections.Counter()
        labels = {token: (token if token.startswith("fork_") else label)
                  for label, tokens in gen.decisions["verify"]["entities"].items() for token in tokens}
        labels.update({token.replace("GA_", ""): label for token, label in list(labels.items())})
        for key in shared:
            rows = old.get(key)
            if not rows:
                continue
            owner = labels.get(rows[0][1], labels.get(f"fork_{rows[0][1]}", rows[0][1]))
            by_owner[owner] += 1
            successor = None
            for record in gen.strings:
                if any(o[1] == rows[0][0] and o[2] == rows[0][2] for o in record["occurrences"]):
                    successor = record["text"]
                    break
            orphans.append({"key": key[:160], "owner": owner, "old_row": f"{rows[0][0]} [{rows[0][2]}]",
                            "successor": (successor or "")[:160],
                            "successor_rule": (gen.prov_desc.get(successor or "") or {}).get("rule")})
        return {"count": len(orphans), "by_owner": dict(sorted(by_owner.items())), "items": orphans}

    def conflicts(self) -> dict:
        gen, out = self.gen, self.out
        terms, cats = out["terms"], out["categories"]
        glossary = []
        for key, value in sorted(terms.items()):
            gl = gen.glossary.get(key)
            if gl and gl["ko"] != value and value != key:
                # zh-CN catalog messages that contain the key: 0 means no pack line can show the glossary wording
                lines = [(k, ko) for k, zh, ko in gen.catalog if key in zh]
                glossary.append({"zh": key, "game_layer": value, "glossary": gl["ko"], "glossary_status": gl["status"],
                                 "rule": gen.prov_terms[key]["rule"], "category": cats[key],
                                 "catalog_messages": len(lines),
                                 "pack_lines_with_glossary_wording": sum(1 for _k, ko in lines
                                                                         if isinstance(ko, str) and gl["ko"] in ko)})
        pack = []
        for key, value in sorted(terms.items()):
            if value == key or len(key) < 2 or cats[key] not in GAME_CATEGORIES:
                continue
            hits = [(k, zh, ko) for k, zh, ko in gen.catalog if key in zh and isinstance(ko, str)]
            if not hits:
                continue
            missing = [(k, ko) for k, zh, ko in hits if value not in ko and has_hangul(ko)
                       and not any(len(o) > len(key) and key in o and o in zh for o in terms)]
            if missing and len(missing) * 2 >= len(hits):
                pack.append({"zh": key, "game_layer": value, "category": cats[key], "catalog_messages": len(hits),
                             "pack_differs": len(missing), "examples": [f"{k}: {ko[:80]}" for k, ko in missing[:3]]})
        return {"glossary": glossary, "pack": pack}

    def risky_keys(self) -> list[dict]:
        gen, out = self.gen, self.out
        terms = out["terms"]
        multi = [k for k in terms if len(k) >= 2 and k not in out["exact_only"] and terms[k] != k]
        risky = []
        texts = [zh for _k, zh, _ko in gen.catalog if has_cjk(zh)]
        for key in sorted(multi):
            embedded = 0
            example = None
            for zh in texts:
                start = zh.find(key)
                while start >= 0:
                    before = zh[start - 1] if start > 0 else ""
                    after = zh[start + len(key)] if start + len(key) < len(zh) else ""
                    if (before and CJK.match(before)) or (after and CJK.match(after)):
                        longer = any(len(o) > len(key) and key in o and o in zh for o in terms)
                        if not longer:
                            embedded += 1
                            example = example or zh[max(0, start - 8): start + len(key) + 8]
                    start = zh.find(key, start + 1)
            if embedded >= 3:
                risky.append({"key": key, "value": terms[key], "category": out["categories"][key],
                              "embedded_in_ui_text": embedded, "example": example})
        risky.sort(key=lambda r: (-r["embedded_in_ui_text"], r["key"]))
        return risky

    def todo(self, leftovers: list[dict]) -> dict:
        gen = self.gen
        groups: dict[str, list] = collections.defaultdict(list)
        for entry in leftovers:
            if entry["status"] == "internal":
                continue
            reason = entry["reason"].split(":")[0]
            groups[reason].append({k: entry[k] for k in ("text", "categories", "status", "reason", "where")})
        exe = gen.decisions["exe_todo"]

        def still_chinese(rule: str) -> dict:
            """Rejected names whose term pass (the tr() model) still leaves Chinese; '攻击力提升15%' reads fully
            Korean through its parts and is no TODO."""
            out = {}
            for key, info in sorted(gen.rejected.items()):
                form = self.tr.tr(key)
                if info.get("rule") == rule and has_cjk(form):
                    out[key] = {**info, "term_pass": form}  # K07: before the display's punctuation step
            return out

        terms = self.out["terms"]
        watch = gen.decisions["watch"]["resistance_penetration"]
        fallback = {}
        for key in sorted(terms):
            source = gen.prov_terms.get(key) or {}
            inner = source.get("evidence") if source.get("rule") in ("tagged", "bracketed") else None
            rule = (inner or source).get("rule") if isinstance(inner or source, dict) else None
            if rule in FALLBACK_RULES:
                fallback[key] = {"ko": terms[key], "rule": source.get("rule") if inner else rule,
                                 "category": self.out["categories"].get(key), "evidence": (inner or source).get("evidence"),
                                 **({"global_ko_wording": source["global_ko_wording"],
                                     "refreshed": source.get("refreshed")} if "global_ko_wording" in source else {})}
        kept = {"exe": [], "no_source": []}
        for text, info in sorted(gen.kept_desc.items()):
            kept["exe" if info["exe"] else "no_source"].append({
                "text": text, "categories": info["categories"], "forms": len(info["forms"]),
                **({"forms_covered_elsewhere": info["skipped_forms"]} if info["skipped_forms"] else {})})
        return {
            "meta": {"generated_by": "tools/gen_game_ko.py", "version": self.out["version"],
                     "how_to_close": "add the Korean to nanoka-sourced data (re-run tools/gen_game_ko.py after the "
                                     "nanoka cache has it) or record a decision with evidence in "
                                     "data/game_ko/decisions.json",
                     "exe_note": "Exe's awakening 'define X/Y' has no Chinese; its name is 'Exe' in the DB and in "
                                 "nanoka ko, so it needs no entry",
                     "term_pass": "names_not_in_nanoka / unresolved_names term_pass: " + TERM_PASS_NOTE},
            "exe_1074": {"reason": exe["reason"], "names": sorted(exe["names"])},
            "resistance_penetration": {"reason": watch["reason"], "names": sorted(watch["keys"]),
                                       "resolution": {k: {"ko": terms.get(k),
                                                          "rule": (gen.prov_terms.get(k) or gen.rejected.get(k) or
                                                                   {}).get("rule")} for k in sorted(watch["keys"])}},
            "names_not_in_nanoka": still_chinese("not-in-nanoka"),
            "unresolved_names": still_chinese("unresolved"),
            "fallback_names": {
                "reason": "coordinator decision D-src: names nanoka 1.5.4 lacks take the Global 2.3.7 wording, then the "
                          "KO 2.3.1 wording (non-official), with the current official names and the maintainer term "
                          "rules inside them; skill, awakening, resonance and material names come from nanoka only and "
                          "Exe (1074) stays Chinese.  Replace a name when nanoka publishes it.",
                "names": fallback},
            "desc_kept_chinese": {
                "reason": "coordinator decision D-desc: every Exe (1074) text and every DB description/title text with "
                          "no Korean source is shown in Chinese as a whole (identity TERMS keys for the DB text, its "
                          "CRLF form and the page forms after markup removal), never half-translated by the term pass; "
                          "so is every skill sentence nanoka lacks (D-src: skill descriptions come from nanoka only, "
                          "never from Global 2.3.7 / KO 2.3.1) and every skill level-hint label or value template with "
                          "no nanoka, Global 2.3.7 or KO 2.3.1 wording and no composition of official nanoka words "
                          "(D-src as amended 2026-12-01; coordinator decision K03)",
                "exe": kept["exe"], "no_source": kept["no_source"]},
            "strings_by_reason": {k: sorted(v, key=lambda e: e["text"]) for k, v in sorted(groups.items())},
        }

    def markdown(self, cov: dict, todo: dict) -> str:
        out, gen = self.out, self.gen
        statuses = ("desc", "terms-exact", "terms-full", "partial", "none", "kept")
        identity = cov["identity_keys"]
        kept_texts = cov["kept_texts"]

        def listing(table: dict[str, int]) -> str:
            return ", ".join(f"{k} {n}" for k, n in table.items())

        header = "| group | " + " | ".join(statuses) + " |"
        rule = "|---|" + "---|" * len(statuses)
        lines = ["# Game-data coverage (KO overlay, upstream 2.4.0)", "",
                 f"Generated by `tools/gen_game_ko.py` from `data/game_ko/sweep_240.json` (game DB "
                 f"`{gen.sweep['meta']['databases']['game']['dataset_id']}`, role catalog "
                 f"`{gen.sweep['meta']['databases']['role']['dataset_id']}`). VERSION `{out['version']}`.", "",
                 "## Tables", "",
                 f"- `src/i18n_data_ko.py`: TERMS {len(out['terms'])} keys, EXACT_ONLY {len(out['exact_only'])}, "
                 f"STRICT_KEYS {len(out['strict'])} ({' '.join(sorted(out['strict']))})",
                 f"- {identity['total']} TERMS keys map to themselves (keep the Chinese on purpose; "
                 f"{listing(identity['by_rule'])}): {identity['forms_of_kept_texts']} are the forms in which the "
                 f"{kept_texts['texts']} description texts kept Chinese reach tr() ({listing(identity['forms_of_kept_texts_by_rule'])}"
                 f"; an exe-todo key there is an Exe kit name that is also an Exe title text or its markup-free form), "
                 f"{identity['names']} are names "
                 f"({listing(identity['names_by_rule'])}). `identity_keys` in `reports/gamedata_coverage.json`.",
                 f"- `src/i18n_desc.py`: DESC {len(out['desc'])} texts", "",
                 "| TERMS rule | keys |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in cov["rules"]["terms"].items()]
        lines += ["", "| DESC rule | texts |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in cov["rules"]["desc"].items()]
        db_strings = [r for r in gen.strings if self.group(r) == "db"]
        crlf = sum(1 for r in db_strings if "crlf" in r["raw_forms"])
        lf_only = sum(1 for r in db_strings if "lf" in r["raw_forms"] and "crlf" not in r["raw_forms"])
        assets = gen.sweep["meta"].get("asset_manifests", {})
        lines += ["", "## How 2.4.0 hands game data to the UI", "",
                  "- `StaticGameDataDao._rows` (src/storage/sqlite/static_game_data_dao.py:250) returns "
                  "`[dict(row) ...]` with the raw column values; the role catalog DB is read by the same class. "
                  "`StaticGameDataBuildDao._rows` (static_game_data_build_dao.py:29) does the same on a borrowed "
                  "connection. `catalog/static_game_data_terminology_queries.py:25` is only the Protocol "
                  "declaration; its queries run through those `_rows`/`_one`, and `names_json` values are decoded "
                  "to the same names as `name_zh`. So DESC keys are the raw DB values, normalised.",
                  f"- Line breaks: {crlf} distinct DB texts use CRLF, {lf_only} use LF only (Global 2.3.7's Elyms "
                  "keys used LF, hence the normalised keys).",
                  "- Rich text stays in the values the DAO returns (`<Title>`, `<NumGreen>`, `<hot textstyle=...>`, "
                  "`<lv>{0}</>` ...); skill and arc pages strip it at display time (`_plain`, `plain_text`), so DESC "
                  "values keep the same tags and TERMS keys are tag-free (plus the tagged title forms).",
                  "- The battle-analysis catalog (`battle_analysis_catalog.payload`, xz-JSON) never passes the DAO "
                  "hook; its names reach the UI through tr() only.",
                  "- Asset manifests: " + "; ".join(f"`{Path(k).name}` {v['cjk_strings']} ({v['verdict']})"
                                                     for k, v in sorted(assets.items()) if v["cjk_strings"]) +
                  "; all other manifests have no CJK text.", ""]
        lines += ["Rules: `nanoka` = same JSON path in the nanoka zh/ko files (also the field without its rich-text "
                  "tags; the evidence names the field of the chosen Korean, from the strongest evidence class: "
                  + " > ".join(EVIDENCE_CLASSES) + "); `nanoka-span`, `nanoka-derived`, `nanoka-lines`, "
                  "`nanoka-line` = the same term or line inside aligned nanoka texts; `nanoka-title` = the name after "
                  "the official skill prefix of a nanoka title (it also outranks a same-field match of a weaker "
                  "class with another Korean: `outranks` in the provenance); `nanoka-bracket` = how nanoka writes "
                  "the name in 「」 (also the name before the colon of a 「name：…」 name); `composed-title` = official "
                  "skill prefix + official sub-skill name; `bracketed`/`tagged` = a name inside 「」 or a rich-text "
                  "tag; `glossary-*` = glossary_240 decision; `global-fallback`/`ko-fallback` = Global 2.3.7 / KO 2.3.1 "
                  "wording of a name nanoka lacks (non-official, D-src); `global-desc(-renamed)` = Global 2.3.7 text "
                  "(names refreshed to the current nanoka names, maintainer rules applied; never for a skill sentence, "
                  "awakening or resonance text, and for a skill level-hint label or value template only when nanoka "
                  "lacks it); `nanoka-numbers` = a nanoka text with other numbers in its number slots (a value "
                  "template's {n} counts as one); `decision` = data/game_ko/decisions.json with evidence (refresh() "
                  "substitutes a terms decision in a non-official text only with its checked `nanoka` record: ruling "
                  "J02a); `terms-consistent` = a Global/KO text whose whole text is a translated TERMS key takes that "
                  "value (never a skill level-hint label: ruling J02b); "
                  "`nanoka-composed` = a skill level-hint label nanoka, Global 2.3.7 and KO 2.3.1 lack, composed "
                  "entirely of official nanoka words (coordinator decision K03; decisions.json `desc_composed`, checked "
                  f"word by word against the nanoka files; counted as '{COMPOSED_SOURCE}', apart from nanoka's own "
                  "text); `kept-no-source`, `exe-todo`, "
                  "`exe-todo-text` and `kept-desc` = the key maps to itself (Chinese kept).", "",
                  "Maintainer term rules (glossary_240 `meta.seed_variants`, decided form first; D-rules as amended "
                  "by the maintainer on 2026-12-01, nanoka's notation: 觉醒 = 각성, 一觉..六觉 / 觉醒一..六 = Lv.1 "
                  "각성..Lv.6 각성, 突破 = 돌파; 倾陷 = 붕괴, 援护技 = 서포트 스킬, 配装 = 장비 세팅 ...) apply to TERMS "
                  "and to every non-official Korean text: Global/KO descriptions and labels and the Global/KO "
                  "wordings of names, which also take the current official names (also outside 「」). The "
                  "awakening and breakthrough renderings of those texts are rewritten by an explicit pass: 돌파 효과 "
                  "①..⑥, N돌파, N각성, N각 and 각성 N -> Lv.N 각성, 돌파 standing for 觉醒 -> 각성 (with its particle), "
                  "레벨 돌파 standing for 突破 -> 돌파 (nanoka writes 等级突破 as 레벨 돌파, which stays); a text whose "
                  "old rendering cannot be told apart is not used. Official nanoka description text stays verbatim.",
                  ""]
        fb = todo["fallback_names"]["names"]
        kept_desc = todo["desc_kept_chinese"]
        checks = cov["checks"]
        skill = cov["skill_texts"]["sentences"]
        labels = cov["skill_texts"]["labels"]
        shares = labels["shares"]
        rule_names = cov["rule_names"]
        shown = kept_texts["forms_shown_in_korean"]
        exe_shown = sum(1 for c in shown if gen.kept_desc[c["text"]]["exe"])
        shown_by_text: dict[str, list[dict]] = collections.defaultdict(list)
        for item in shown:
            shown_by_text[item["text"]].append(item)
        shown_note = ""
        if shown:
            shown_note = (f"; {len(shown)} more page forms of {len(shown_by_text)} of them are not kept, because each "
                          "is itself a DESC text or a translated name and shows that Korean (" + "; ".join(
                              f"{text[:24]}…: {len(items)} forms, "
                              + ", ".join(sorted({i['shown_by'] for i in items})) for text, items in shown_by_text.items())
                          + "; todo.json `forms_covered_elsewhere`)")
        name_checks = checks["official_name_checks"]
        check_labels = {"current TERMS name": "current TERMS name",
                        "nanoka-bracket": "name as nanoka writes it in 「」, with no TERMS check",
                        "nanoka-name": "nanoka 「」 name of three or more characters written without 「」",
                        "old-rendering": "old_renderings name with an official ko"}
        not_checked = checks["names_not_checked"]
        absent = not_checked["official_korean_absent"]
        composed, withdrawn = labels["nanoka_composed"], labels["withdrawn_decisions"]
        k03 = (f"- Coordinator decision K03 (2026-12-01), skill level-hint labels and value templates that nanoka, Global "
               "2.3.7 and KO 2.3.1 all lack: shown in Korean only when composed entirely of official nanoka words with "
               "evidence for the same character or skill (an official skill or effect name, its evidence a name-like "
               "nanoka field - ruling K05 - plus label words nanoka itself uses in level-hint labels of the same skill "
               "type), as an explicit `desc_composed` entry of "
               "`data/game_ko/decisions.json` that the generator checks word by word against the nanoka files; where "
               f"Global or KO has the label, its refreshed wording wins. {COMPOSED_SOURCE}: {len(composed)} ("
               + "; ".join(f"{text} = {korean}" for text, korean in composed.items()) + "). Hand decisions withdrawn "
               "for labels (`desc_withdrawn`), as shown now: " + "; ".join(
                   f"{text} = {entry['shown']} ({entry['rule']})" if entry["shown"] != text else
                   f"{text} in Chinese as a whole ({entry['rule']})" for text, entry in withdrawn.items())
               + f". Stay Chinese as a whole: {len(labels['kept_texts'])} (" + "; ".join(
                   f"{text}: {labels['kept_reasons'][text]}" for text in labels["kept_texts"]) + ").")
        runtime = cov["runtime_labels"]
        added = {key: entry for key, entry in runtime.items() if "dropped" not in entry}
        samples = ("狩（零觉）", "惑（零觉）", "狩（觉醒一）", "Lv.80（突破前）", "Lv.80（突破后）", "（突破未知）", "零觉醒")
        k02 = (f"- Runtime labels of the battle-report code (K02): {len(added)} of {len(runtime)} TERMS keys for "
               "awakening and breakthrough words the code builds into labels that no catalog line matches whole, so the "
               "term pass has to translate them: " + "; ".join(
                   f"{key} = {entry['ko']} ({entry['rule']}; the pack reads the same in "
                   + (f"all {entry['catalog_lines']} catalog lines" if entry["catalog_lines"] != 1 else "the 1 catalog line")
                   + " the term pass would put it in)" for key, entry in added.items())
               + ("; not added: " + "; ".join(f"{key}: {entry['dropped']}" for key, entry in runtime.items()
                                             if "dropped" in entry) if len(added) < len(runtime) else "")
               + ". The term pass gives " + ", ".join(f"{sample} -> {self.tr.tr(sample)}" for sample in samples)
               + " (" + TERM_PASS_NOTE + "); `runtime_labels` in `reports/gamedata_coverage.json` names where the code "
               "builds each one.")
        refresh_ev = cov["refresh_evidence"]
        decided = refresh_ev["terms_decisions"]

        def paths(entry: dict) -> str:
            return ", ".join(entry["paths"])

        apart = labels["wording_apart_from_terms"]
        kept_labels = [text for text in withdrawn if out["terms"].get(text) == text]
        label_terms = refresh_ev["level_hint_label_terms"]
        round5 = ("- Coordinator ruling J02a (fix round 5; K05 and K06, fix round 6), as `decisions.json` meta.policy "
                  "and `tools/gen_game_ko.py` state it: " + J02A_RULE + " Terms decisions with checked evidence: "
                  f"{sum(1 for v in decided.values() if v['kind'])} of {len(decided)} (" + ", ".join(
                      f"{kind} {sum(1 for v in decided.values() if v['kind'] == kind)}" for kind in COMPOSED_KINDS)
                  + "; label words: " + "; ".join(f"{k} = {v['ko']} ({paths(v)})" for k, v in decided.items()
                                                 if v["kind"] == "label word")
                  + (f"; without: {', '.join(refresh_ev['terms_decisions_without_nanoka_evidence'])}"
                     if refresh_ev["terms_decisions_without_nanoka_evidence"] else "")
                  + "); old_renderings ko: " + ("; ".join(
                      f"{k} = {v['ko']} ({v['kind']}: {paths(v)})"
                      for k, v in refresh_ev["old_renderings_with_ko"].items()) or "none")
                  + ". TERMS names whose only evidence is a nanoka level-hint label: " + ("; ".join(
                      f"{k} = {v['ko']} (" + ("'label word' decision, old_renderings: "
                                              + paths(v["label_word_decision"]) if v["label_word_decision"]
                                              else "no 'label word' decision: not substituted") + ")"
                      for k, v in label_terms.items()) or "none")
                  + ". Label words refresh() put into Global/KO texts: " + ("; ".join(
                      f"{text} = {out['desc'][text]} (" + ", ".join(f"{name} = {word['ko']}, {word['kind']}: "
                                                                    f"{', '.join(word['paths'])}"
                                                                    for name, word in found.items()) + ")"
                      for text, found in refresh_ev["label_words_substituted"].items()) or "none")
                  + ". Ruling J01: a terms entry never makes a skill level-hint label Korean (only `desc_composed` "
                  "may): the generator refuses one that would, and a label with no DESC text that is a whole "
                  "translated TERMS key must be a game term that occurs outside the level-hint labels too; "
                  + ", ".join(kept_labels) + f" keep{'s' if len(kept_labels) == 1 else ''} the Chinese as a whole "
                  "(`desc_withdrawn`). Ruling J02b: a skill level-hint label keeps its Global/KO wording where its "
                  "whole text is also a TERMS name, which stays for the other paths (no `terms-consistent` "
                  "replacement for a label): " + ("; ".join(
                      f"{text} = {v['desc']} ({v['desc_rule']}; TERMS {v['terms']}, {v['terms_rule']})"
                      for text, v in apart.items()) or "none") + ".")
        lines += ["## Decisions of this round", "",
                  f"- D-src: {len(fb)} TERMS names take the Global 2.3.7 / KO 2.3.1 wording "
                  f"({sum(1 for v in fb.values() if v['rule'] == 'global-fallback')} global-fallback, "
                  f"{sum(1 for v in fb.values() if v['rule'] == 'ko-fallback')} ko-fallback, "
                  f"{sum(1 for v in fb.values() if v['rule'] not in FALLBACK_RULES)} in 「」 or a tag); "
                  "the table under TODO lists every one. Skill, awakening, resonance and material names stay "
                  "nanoka-only; the resistance-penetration stats follow the same rule (no Global/KO wording exists "
                  "for these 2.4.0 stat names, so they keep the Chinese).",
                  f"- D-src, skill descriptions (review round 2, N01): the {skill['texts']} skill sentences, awakening "
                  "and resonance texts of the DB (skill titles, descriptions, short, unlock and flavour texts; "
                  "awakening and resonance descriptions) are nanoka-only as well: "
                  f"{skill['desc']} take nanoka text or a decision ({listing(skill['desc_rules'])}), {skill['kept']} are "
                  f"kept Chinese as a whole ({skill['kept_exe']} of them Exe; "
                  f"{len(skill['kept_with_forms_shown_in_korean'])} of them "
                  f"{'has' if len(skill['kept_with_forms_shown_in_korean']) == 1 else 'have'} page forms another entry "
                  f"shows in Korean, see D-desc), {len(skill['game_terms'])} "
                  f"{'is a whole game term' if len(skill['game_terms']) == 1 else 'are a whole game term'}"
                  + (" (" + ", ".join(f"{k} = {v}" for k, v in skill["game_terms"].items()) + ")"
                     if skill["game_terms"] else "") + f", "
                  f"{len(skill['nothing_to_cut'])} have fewer than two Chinese characters, nothing a term could cut"
                  + (" (" + ", ".join(f"'{t}'" for t in skill["nothing_to_cut"]) + ")" if skill["nothing_to_cut"] else "")
                  + (f", {len(skill['other'])} other" if skill["other"] else "") + ". None takes a Global 2.3.7 / "
                  "KO 2.3.1 text, a composed label or a pack/glossary wording.",
                  f"- D-src as amended by the maintainer on 2026-12-01 (\"Global 번역 사용\"), skill level-hint labels and "
                  f"value templates: of the {labels['texts']} in the DB, {labels['desc']} have a DESC text "
                  f"({listing(labels['desc_rules'])}; by source: {listing(labels['korean_by_source'])}): nanoka first, "
                  f"then the Global 2.3.7 wording, then the KO 2.3.1 wording ({labels['global_ko']} labels, "
                  f"{len(labels['refreshed'])} of them refreshed with current official names, nanoka 「」 names or "
                  f"maintainer rules), then a composition of official nanoka words ({len(labels['nanoka_composed'])} "
                  f"labels, {COMPOSED_SOURCE}, K03 below); {labels['kept']} with no nanoka, Global or KO wording and no "
                  "K03 composition keep the Chinese as a whole (" + ", ".join(labels["kept_texts"]) + "; never a "
                  f"pack/glossary wording or a term-pass composition), {len(labels['game_terms'])} "
                  f"{'is a whole game term' if len(labels['game_terms']) == 1 else 'are a whole game term'}"
                  + (" (" + ", ".join(f"{k} = {v}" for k, v in labels["game_terms"].items()) + ")"
                     if labels["game_terms"] else "")
                  + (f", {len(labels['nothing_to_cut'])} have nothing a term could cut" if labels["nothing_to_cut"]
                     else "") + (f", {len(labels['other'])} other" if labels["other"] else "") + ". Translated "
                  f"share with these labels: DB strings {shares['db']['with_global_ko_labels']:.1%} (labels nanoka-only: "
                  f"{shares['db']['labels_nanoka_only']:.1%}), all display strings "
                  f"{shares['all']['with_global_ko_labels']:.1%} ({shares['all']['labels_nanoka_only']:.1%}).",
                  k03, k02, round5,
                  f"- Battle-report rule names (review round 3, V3-M02): {rule_names['names']} names "
                  f"({rule_names['from_payload']} analysis-rule target names of the battle-analysis payload, "
                  f"{rule_names['from_catalog']} more battle-report rule lines of the zh-CN catalog); the term pass left "
                  f"Chinese in {rule_names['with_chinese_left_before']} of them, now in "
                  f"{rule_names['with_chinese_left_after']}. {len(rule_names['parts_added'])} parts with an official "
                  "or fallback source became TERMS keys (" + ", ".join(
                      f"{k} = {v['ko']} ({v['rule']})" for k, v in rule_names["parts_added"].items()) + ")"
                  + (("; not added: " + "; ".join(f"{k}: {v}" for k, v in rule_names["parts_not_added"].items()))
                     if rule_names["parts_not_added"] else "")
                  + ". The Chinese left is analysis wording with no official or Global/KO source of its own, which the "
                  "ko-KR catalog projection translates (the rule names are catalog lines or templates; a buff line "
                  "shows them name by name)"
                  + (", and the two-character names " + ", ".join(rule_names["exact_only_inside"]) + " inside longer "
                     "words (EXACT_ONLY: ordinary words too, replaced only standing alone)"
                     if rule_names["exact_only_inside"] else "")
                  + "; `rule_names` in `reports/gamedata_coverage.json` lists the names still mixed and the Chinese "
                  "runs left.",
                  f"- D-desc: {kept_texts['texts']} description and skill texts are kept Chinese as a whole: "
                  f"{kept_texts['exe']} Exe (1074) texts and {kept_texts['other']} others (no Korean source, a skill "
                  "sentence nanoka lacks, or a skill level-hint label with no nanoka, Global or KO wording and no K03 "
                  "composition: D-src). "
                  f"They reach tr() in {kept_texts['distinct_forms']} distinct forms (the DB "
                  "text, its CRLF form and the page forms after markup removal), each an identity TERMS key ("
                  + listing(identity["forms_of_kept_texts_by_rule"]) + ")" + shown_note + ".",
                  f"- D-rules: {checks['nonofficial_texts_checked']} non-official DESC texts and "
                  f"{checks['nonofficial_fallback_names_checked']} Global/KO fallback names checked: "
                  f"{name_checks['total']} official-name checks of distinct text and name (" + ", ".join(
                      f"{check_labels.get(k, k)}: {n}" for k, n in name_checks["counts"].items()) + "; a name nanoka "
                  "writes in 「」 is also held to that form); "
                  f"outdated official names left: {len(checks['nonofficial_outdated_official_names'])}. Not held to "
                  f"their TERMS Korean by design (distinct text and name: {listing(not_checked['counts'])}; "
                  "`checks.names_not_checked` in the JSON): EXACT_ONLY names, which are replaced only standing alone "
                  "(two-character skill or arc names that are ordinary words too), maintainer rule terms (checked as "
                  "rule renderings), identity keys, non-official names, names inside a longer 「name」 and label "
                  "words outside the level-hint labels and value templates (and a TERMS name resting on a nanoka "
                  "level-hint label without a 'label word' decision also inside them: J02a, K06); "
                  f"{len(absent)} of them are official names or label words whose Korean the text does not contain"
                  + (": " + "; ".join(f"{a['text'][:24]}{'…' if len(a['text']) > 24 else ''} ({a['source']}): "
                                      f"{a['name']} = {a['official']} ({a['reason']})" for a in absent) if absent else "")
                  + f". Rejected rule renderings left: {len(checks['nonofficial_rejected_rule_variants'])} (DESC texts "
                  "and fallback names); withdrawn awakening/breakthrough renderings left (돌파 효과, N돌파, N각성, 레벨 "
                  "돌파 for 突破, 돌파 for 觉醒): "
                  f"{len(checks['nonofficial_withdrawn_awakening_forms'])} in these texts, "
                  f"{len(checks['withdrawn_awakening_forms_in_tables'])} in all TERMS and DESC values. Renderings of "
                  "official names that Global texts use but no table records are listed with evidence in "
                  "`data/game_ko/decisions.json` (`old_renderings`).",
                  "- Names nanoka has under another form (nanoka first): " + (", ".join(
                      f"{k} = {out['terms'][k]} ({gen.prov_terms[k]['rule']})" for k in sorted(out["terms"])
                      if gen.prov_terms[k]["rule"] in ("nanoka-monster", "nanoka-title", "nanoka-line")) or "none") +
                  "; `nanoka-monster` = the abyss pool's monster blueprint is the nanoka monster, `nanoka-title` = "
                  "the name after the skill prefix of a nanoka skill title.", ""]
        evidence = cov["evidence_classes"]

        def evidence_items(items: list[dict], show) -> list[str]:
            return [f"  - {show(item)}" for item in items] or ["  - none"]

        lines += ["## nanoka evidence from voice lines and profile sections", "",
                  "Evidence classes of a nanoka field, strongest first: " + " > ".join(EVIDENCE_CLASSES) + ". A "
                  "lookup takes the strongest class, then the same field before the field without rich-text tags, "
                  "then the most frequent rendering; the name after the skill prefix of a nanoka skill title outranks "
                  "a same-field match of a weaker class with another Korean (review V2-N04/V3-N03). "
                  "`evidence_classes` in `reports/gamedata_coverage.json`.", "",
                  f"- TERMS values whose nanoka evidence is a voice line or a profile section: "
                  f"{len(evidence['terms_resting_on_voice_or_profile'])}"]
        lines += evidence_items(evidence["terms_resting_on_voice_or_profile"],
                                lambda e: f"{e['zh']} = {e['ko']} ({e['rule']}): {', '.join(e['evidence'])}")
        lines += [f"- nanoka-derived and nanoka-span values whose strongest source text is a voice line or a profile "
                  f"section: {len(evidence['derived_or_span_values_from_voice_or_profile_only'])}"]
        lines += evidence_items(evidence["derived_or_span_values_from_voice_or_profile_only"],
                                lambda e: f"{e['zh']} = {e['ko']} ({e['rule']} of {e['name']})")
        lines += [f"- voice line or profile section renderings a stronger class outranked: "
                  f"{len(evidence['outranked_voice_or_profile_matches'])}"]
        lines += evidence_items(evidence["outranked_voice_or_profile_matches"], lambda e: (
            f"{e['zh']} = {e['ko']} ({e['rule']}): " + "; ".join(
                (f"its name {o['name']} " if o["name"] != e["zh"] else "") + f"not {o['value']} ({o['evidence']}) "
                f"but {o['by_rule']} from {o['by']}" for o in e["outranked"])))
        lines += [f"- other TERMS names nanoka also has in a voice line or a profile section (not used: the value "
                  f"rests on the evidence named): {len(evidence['names_also_in_voice_or_profile'])}"]
        lines += evidence_items(evidence["names_also_in_voice_or_profile"], lambda e: (
            f"{e['zh']} = {e['ko']} ({e['rule']}: {', '.join(e['evidence']) if isinstance(e['evidence'], list) else e['evidence']}); "
            + "; ".join(f"{ko} in {path}" for ko, path in e["voice_or_profile"].items())))
        lines += ["## Coverage", "",
                  f"DB display strings (name, description and label columns of both DBs): {cov['db_strings']}, "
                  f"translated {cov['db_translated_share']:.1%}. All display strings including the battle-analysis "
                  f"payload: {cov['display_strings']}, translated {cov['translated_share']:.1%}.", "",
                  header, rule]
        for group in ("db", "payload"):
            counts = cov["groups"][group]
            lines.append(f"| {group} | " + " | ".join(str(counts.get(s, 0)) for s in statuses) + " |")
        lines += ["", f"Internal (not game text): {sum(cov['groups']['internal'].values())}. {cov['groups_note']}.",
                  "", "### DB strings by category", "", header.replace("group", "category"), rule]
        for cat, counts in cov["by_category"]["db"].items():
            lines.append(f"| {cat} | " + " | ".join(str(counts.get(s, 0)) for s in statuses) + " |")
        lines += ["", "### Payload strings by category", "", header.replace("group", "category"), rule]
        for cat, counts in cov["by_category"]["payload"].items():
            lines.append(f"| {cat} | " + " | ".join(str(counts.get(s, 0)) for s in statuses) + " |")
        lines += ["", "## Leftover Chinese by reason", "", "| reason | strings |", "|---|---|"]
        reasons = collections.Counter(e["reason"].split(":")[0] for e in cov["leftovers"])
        lines += [f"| {reason} | {n} |" for reason, n in sorted(reasons.items())]
        lines += ["", "Every leftover string with its reason: `reports/gamedata_coverage.json` (`leftovers`) and "
                  "`data/game_ko/todo.json`.", "", "## Known cases", ""]
        kc = cov["known_cases"]
        for key, v in kc["verified_additions"].items():
            lines.append(f"- {key} = {v['actual']} ({'ok' if v['ok'] else 'MISMATCH'}, {v['rule']})")
        for label, v in kc.items():
            if isinstance(v, dict) and "statuses" in v:
                sources = ", ".join(f"{k} {n}" for k, n in v["rules"].items())
                lines.append(f"- {label}: " + ", ".join(f"{k} {n}" for k, n in v["statuses"].items()) +
                             (f"; sources {sources}" if sources else ""))
        orph = kc["orphaned_231_desc"]
        successor_rules = collections.Counter(str(i["successor_rule"]) for i in orph["items"])
        lines.append(f"- orphaned KO 2.3.1 / Global 2.3.7 DESC keys (text changed in 2.4.0): {orph['count']} ("
                     + ", ".join(f"{k} {n}" for k, n in orph["by_owner"].items()) + "); the 2.4.0 successors are "
                     "covered by: " + ", ".join(f"{k} {n}" for k, n in sorted(successor_rules.items())))
        lines.append(f"- Global/KO texts not used because an official name or an old awakening/breakthrough rendering in "
                     f"them could not be refreshed, or a placeholder or tag would be lost: "
                     f"{len(cov['stale_old_descriptions'])}")
        lines.append(f"- texts excluded from DESC because the same text is a DB name (TERMS covers them): "
                     f"{len(cov['name_desc_overlap'])}")
        glossary_conflicts = cov["conflicts"]["glossary"]
        in_catalog = [c for c in glossary_conflicts if c["catalog_messages"]]
        lines += ["", "## Conflicts with the glossary and the ko-KR pack", "",
                  f"{len(glossary_conflicts)} TERMS values differ from glossary_240 (TERMS rules: "
                  + listing(dict(sorted(collections.Counter(c["rule"] for c in glossary_conflicts).items()))) + "). "
                  f"{len(in_catalog)} of them {'occurs' if len(in_catalog) == 1 else 'occur'} in zh-CN catalog "
                  "messages, where a ko-KR pack line could show the glossary wording (last two columns); the others "
                  "are glossary rows that no catalog message uses.", "",
                  "| zh | game layer | rule | glossary_240 | glossary status | catalog messages | pack lines with the "
                  "glossary wording |", "|---|---|---|---|---|---|---|"]
        for c in glossary_conflicts:
            lines.append(f"| {c['zh']} | {c['game_layer']} | {c['rule']} | {c['glossary']} | {c['glossary_status']} | "
                         f"{c['catalog_messages']} | {c['pack_lines_with_glossary_wording']} |")
        lines += ["", f"Terms rendered differently in most catalog messages that contain them: "
                  f"{len(cov['conflicts']['pack'])}", ""]
        for c in cov["conflicts"]["pack"]:
            example = c["examples"][0] if c["examples"] else ""
            lines.append(f"- {c['zh']} = {c['game_layer']} ({c['category']}): {c['pack_differs']} of "
                         f"{c['catalog_messages']} messages differ, e.g. `{example}`")
        lines += ["", "## Risky multi-character keys", "",
                  "Keys found inside longer Chinese words of the UI catalog: a substring hit there mixes languages "
                  "when the catalog projection misses a line. Short names that are ordinary words are in EXACT_ONLY.",
                  ""]
        for r in cov["risky_keys"][:60]:
            lines.append(f"- {r['key']} = {r['value']} ({r['category']}): {r['embedded_in_ui_text']} embedded hits, "
                         f"e.g. `{r['example']}`")
        lines += ["", "## STRICT_KEYS and EXACT_ONLY", "", cov["strict_keys"]["reason"], "",
                  f"2.4.0 STRICT_KEYS: {' '.join(sorted(out['strict']))}. Dropped from the KO 2.3.1 set: "
                  f"{' '.join(cov['strict_keys']['dropped_from_ko231'])}. {gen.decisions['terms_deny']['reason']}", "",
                  f"EXACT_ONLY multi-character keys: {gen.decisions['exact_only_multi']['reason']}", "",
                  "## TODO", "",
                  f"- Exe (1074): {len(todo['exe_1074']['names'])} kit names and {len(kept_desc['exe'])} Exe texts "
                  "(descriptions and titles, each also in its page forms"
                  + (f"; {exe_shown} page forms shown in Korean" if exe_shown else "") +
                  ") stay Chinese as a whole until nanoka ko has them; `tests/test_gamedata.py` checks them through "
                  "the real tr()/desc() and on the real 1074 skills and awakening pages."]

        def shown_whole(names: dict[str, dict]) -> str:
            partly = [k for k, v in names.items() if v.get("term_pass") != k]
            return (f"shown in Chinese as a whole: {len(names) - len(partly)}"
                    + (f", partly: {len(partly)} ({', '.join(partly)})" if partly else ""))

        lines.append(f"- names nanoka must provide (skill, awakening, resonance and material names are nanoka-only): "
                     f"{len(todo['names_not_in_nanoka'])} ({shown_whole(todo['names_not_in_nanoka'])})")
        for key, v in todo["names_not_in_nanoka"].items():
            other = f"; Global/KO wording {v['other_wording']} not used" if v.get("other_wording") else ""
            lines.append(f"  - {key} ({v['category']}{other})")
        lines.append(f"- names with no nanoka, Global 2.3.7 or KO 2.3.1 wording: {len(todo['unresolved_names'])} "
                     f"({shown_whole(todo['unresolved_names'])})")
        for key, v in todo["unresolved_names"].items():
            lines.append(f"  - {key} ({v['category']})")
        res = todo["resistance_penetration"]["resolution"]
        lines.append("- resistance-penetration stats (same rule as every name): " + ", ".join(
            f"{k} = {v['ko'] or k} ({v['rule']})" for k, v in res.items()))
        lines += ["", f"### Names shown with the Global 2.3.7 / KO 2.3.1 wording (D-src, non-official): {len(fb)}", "",
                  "In phase D these names kept the Chinese (suit names already took the Global wording). Replace them "
                  "when nanoka publishes the official names.", "",
                  "| zh | Korean | rule | category | Global/KO text before refresh |", "|---|---|---|---|---|"]
        for key, v in fb.items():
            lines.append(f"| {key} | {v['ko']} | {v['rule']} | {v['category']} | {v.get('global_ko_wording', '')} |")
        lines += ["", f"### Description texts kept Chinese as a whole (D-desc): {len(kept_desc['exe'])} Exe, "
                  f"{len(kept_desc['no_source'])} with no Korean source, skill sentences nanoka lacks or skill level-hint "
                  "labels with no nanoka, Global or KO wording and no K03 composition (D-src)", "",
                  f"Every form in which these texts reach tr() is an identity TERMS key ({kept_texts['distinct_forms']} "
                  "distinct forms)"
                  + (f", except {len(shown)} page forms of the {len(shown_by_text)} "
                     f"{'text' if len(shown_by_text) == 1 else 'texts'} marked below: each of those forms is itself a "
                     "DESC text or a translated name and shows that Korean" if shown else "") + ".", ""]
        for group in ("exe", "no_source"):
            for item in kept_desc[group]:
                text = item["text"].replace("\n", " / ")
                elsewhere = (f" (page forms shown in Korean: {len(item['forms_covered_elsewhere'])})"
                             if item.get("forms_covered_elsewhere") else "")
                lines.append(f"- {'Exe: ' if group == 'exe' else ''}{text[:90]}{'…' if len(text) > 90 else ''}"
                             f"{elsewhere}")
        lines.append("")
        return "\n".join(lines)


def old_db_rows(work: Path, texts: set[str]) -> dict[str, list[tuple[str, str, str]]]:
    """(table.column, owner, row) of each text in the 2.3.1 DBs (read-only, immutable); empty if they are absent."""
    found: dict[str, list[tuple[str, str, str]]] = collections.defaultdict(list)
    if not texts:
        return found
    for rel in ("official/app/_internal/data/game_static.sqlite3",):
        path = work / rel
        if not path.is_file():
            continue
        conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
        try:
            for table, column, keys in (("gameplay_ability_description", "description_zh", ("ability_id", "ordinal")),
                                        ("gameplay_ability_description", "short_description_zh", ("ability_id", "ordinal")),
                                        ("gameplay_ability_description", "title_zh", ("ability_id", "ordinal")),
                                        ("gameplay_ability_level_hint", "description_zh", ("ability_id", "ordinal")),
                                        ("character_awaken_effect", "description_zh", ("character_id", "effect_id")),
                                        ("character_awaken_effect", "title_zh", ("character_id", "effect_id")),
                                        ("fork_star_level", "description_zh", ("star_pack_id", "star_level")),
                                        ("fork_item", "description_zh", ("fork_id",)),
                                        ("combat_effect_definition", "description_zh", ("effect_definition_id",))):
                sql = f'SELECT {", ".join(keys)}, "{column}" FROM "{table}"'
                for row in conn.execute(sql):
                    value = row[-1]
                    if isinstance(value, str) and normalise(value) in texts:
                        row_id = ",".join(f"{k}={v}" for k, v in zip(keys, row[:-1]))
                        owner = str(row[0])
                        m = re.match(r"GA_([A-Za-z]+)", owner)
                        owner = m.group(1) if m else re.sub(r"^upgradestar_pack_", "", owner)
                        found[normalise(value)].append((f"{table}.{column}", owner, row_id))
        finally:
            conn.close()
    return found


# ------------------------------------------------------------------------------------------------------- writers
def py_dict(name: str, annotation: str, data: dict[str, str]) -> list[str]:
    lines = [f"{name}: {annotation} = {{"]
    for key in sorted(data):
        lines.append(f" {json.dumps(key, ensure_ascii=False)}: {json.dumps(data[key], ensure_ascii=False)},")
    lines.append("}")
    return lines


def py_set(name: str, values: set[str]) -> list[str]:
    return [f"{name}: frozenset[str] = frozenset([" + ", ".join(json.dumps(v, ensure_ascii=False) for v in sorted(values)) + "])"]


DATA_DOC = '''"""Korean display forms of Chinese game terms for the KO overlay (data only, no imports).

TERMS        Chinese game term -> Korean display form; keys are exact Chinese substrings and the consumer
             matches them longest first.  A value equal to its key keeps the Chinese on purpose (Exe kit names and
             texts, names with no Korean source, and whole description texts with no Korean source in every form
             they reach the display in): it stops shorter keys from translating part of the text.
CATEGORIES   key -> category (character, fork, fork-effect, suit, drive, stat, skill, awakening, resonance,
             monster, place, item, term, element, quality, abyss, high-risk, exe-todo, desc-kept, ...).
EXACT_ONLY   keys replaced only when they stand alone (no CJK neighbour): every single-character key, every
             two-character skill/awakening/resonance/arc-effect name (they are ordinary words too: 破局, 追猎 ...)
             and the multi-character keys listed in data/game_ko/decisions.json (exact_only_multi).  A consumer
             must not put multi-character EXACT_ONLY keys into its longest-first substring pattern.
STRICT_KEYS  EXACT_ONLY keys that also need a non-word boundary (no letter, digit, CJK or Hangul neighbour).
Sources and rules of every entry: data/game_ko/provenance.json.
"""'''

DESC_DOC = '''"""Exact-match Korean text for static-DB descriptions (data only, no imports).

DESC  normalised Chinese full text -> Korean.  Keys: CRLF/CR -> LF, outer whitespace stripped; the consumer
      normalises the same way and keeps the original outer whitespace.  Values keep the rich-text tags of the
      game text (<Title>..</>, <NumGreen>..</>, <hot ...>..</>, <lv>{0}</> ...) and use LF line breaks.
      No key equals a DB name or identifier value (those are translated at the display boundary by TERMS).
Sources and rules of every entry: data/game_ko/provenance.json.
"""'''


def write_outputs(gen: Generator, out: dict, coverage: dict, todo: dict, md: str, root: Path = ROOT) -> None:
    lines = [HEADER, DATA_DOC, "from __future__ import annotations", "", f"VERSION: str = {json.dumps(out['version'])}", ""]
    lines += py_dict("TERMS", "dict[str, str]", out["terms"]) + [""]
    lines += py_dict("CATEGORIES", "dict[str, str]", out["categories"]) + [""]
    lines += py_set("EXACT_ONLY", out["exact_only"]) + [""]
    lines += py_set("STRICT_KEYS", out["strict"]) + [""]
    write_text(root / "src" / "i18n_data_ko.py", "\n".join(lines))
    lines = [HEADER, DESC_DOC, "from __future__ import annotations", "", f"VERSION: str = {json.dumps(out['version'])}", ""]
    lines += py_dict("DESC", "dict[str, str]", out["desc"]) + [""]
    write_text(root / "src" / "i18n_desc.py", "\n".join(lines))
    provenance = {"meta": {"generated_by": "tools/gen_game_ko.py", "version": out["version"],
                           "nanoka_files": gen.nanoka.files},
                  "terms": {k: gen.prov_terms[k] for k in sorted(out["terms"])},
                  "desc": {k: gen.prov_desc[k] for k in sorted(out["desc"])},
                  "rejected_terms": dict(sorted(gen.rejected.items()))}
    write_text(root / "data" / "game_ko" / "provenance.json", dump_json(provenance))
    write_text(root / "data" / "game_ko" / "todo.json", dump_json(todo))
    write_text(root / "reports" / "gamedata_coverage.json", dump_json(coverage))
    write_text(root / "reports" / "gamedata_coverage.md", md)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK, help="folder holding l10n-240, official240, ...")
    parser.add_argument("--out", type=Path, default=ROOT, help="output root (default: this overlay tree)")
    args = parser.parse_args(argv)
    gen = Generator(args.work.resolve())
    out = gen.run()
    coverage, todo, md = Reporter(gen, out).run()
    write_outputs(gen, out, coverage, todo, md, args.out.resolve())
    print(f"TERMS {len(out['terms'])}  DESC {len(out['desc'])}  EXACT_ONLY {len(out['exact_only'])}  "
          f"STRICT_KEYS {len(out['strict'])}  translated {coverage['translated_share']:.1%}  VERSION {out['version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
