# Build the shared Korean glossary (data/glossary_240.json) for KO and Global.
"""One Korean glossary for UI and game terms, resolved by the maintainer's baseline order:

  1. official Korean game names from nanoka 1.5.4 ko data (data/nanoka/names_zh_ko.json)
     - a name the KR data still shows in Chinese has no official Korean name: keep the Chinese term
  2. Global 2.3.7 wording (its predominant rendering across Global's own translations)
  3. KO 2.3.1 wording where Global has none

Candidate terms: Global and KO display tables (CHARACTERS, SUITS, FORKS, ATTRIBUTES, REACTIONS, MISC,
OFFICIAL_TERMS, EXACT_TERMS, short EXTRA_TERMS), kit glossary_231.json, short UI labels that occur in
the 2.4.0 catalog (from Global S / KO literals), and nanoka names that occur in the catalog.

Variants of a term are its standalone translations on both sides plus SEED_VARIANTS (alternatives found
by diffing KO and Global translations of the same sentence).  Each variant is counted in the Global and
KO sentence translations whose Chinese contains the term ("exclusive" count: a variant contained in a
longer present variant is not counted).  `rejected` variants are what build_packs.py treats as glossary
drift: a candidate that uses a rejected variant without the chosen one is not filled.

usage: python -I -B tools/build_glossary.py [--kit DIR] [--out data/glossary_240.json]
  (needs data/tm.json and data/nanoka/names_zh_ko.json)
  --kit  the kit folder translation_kit_231 (default: the NTE_KO_KIT environment variable; no built-in path)
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from l10n_common import (  # noqa: E402
    CJK, DATA, GLOBAL_SRC, HANGUL, KIT_ENV, KO_REPO, KO_TAG, git_show, kit_dir, literal_tables, load_catalog,
    render_plain, parameter_names, write_json,
)

GLOBAL_TAGS = {"global-S", "global-T", "global-DISPLAY"}
KO_TAGS = {"ko231-literal", "ko231-terms", "kit"}
NAME_GROUPS = ("CHARACTERS", "SUITS", "FORKS", "ATTRIBUTES", "REACTIONS", "MISC", "OFFICIAL_TERMS",
               "EXACT_TERMS")
TABLE_CATEGORY = {"CHARACTERS": "game:character", "SUITS": "game:set", "FORKS": "game:arc",
                  "ATTRIBUTES": "game:stat", "REACTIONS": "game:reaction", "MISC": "misc",
                  "OFFICIAL_TERMS": "game:skill-or-mechanic", "EXACT_TERMS": "misc",
                  "EXTRA_TERMS": "ui-or-mechanic"}
NANOKA_CATEGORY = {"character": "game:character", "fork": "game:arc", "console": "game:drive-or-set",
                   "item": "game:item", "character.abilities": "game:skill", "character.awaken": "game:awakening",
                   "character.resonance": "game:resonance", "character.nouns": "game:mechanic",
                   "character.stats": "game:stat", "character.char_tags": "game:tag",
                   "character.equip_slots": "game:stat", "fork.stats": "game:stat", "fork.effect": "game:arc-effect"}
# nanoka sections whose name fields are not game names in the UI sense (voice-line titles, profile
# headings, outfits, character role tags such as 치료형/방어형); bracket evidence from their texts still counts
NANOKA_IGNORED = {"character.voices", "character.profile_detail", "character.fashion", "character.char_tags"}
NAME_ORIGINS = ("CHARACTERS", "SUITS", "FORKS", "OFFICIAL_TERMS", "nanoka")
SENTENCE = re.compile(r"[。，；！？!?\n\r]|[：:]\s*$")
PURE_HAN = re.compile(r"^[一-鿿]{2,8}$")
CIRCLED = "①②③④⑤⑥"
NUMS = "一二三四五六"

# Alternatives seen when diffing KO 2.3.1 and Global 2.3.7 translations of the same Chinese (tools output of the
# tm-builder run: the two sides differed 59x on 觉醒, 50x+ on N觉, 11x on 援护技, ...).  The first variant is the decided
# form: meta.seed_variants keeps this order, and the KO overlay's generator (overlay-240 tools/gen_game_ko.py) rewrites
# every other variant of a rule term to the glossary's ko.  觉醒 and 突破 follow nanoka 1.5.4's notation (maintainer
# decision 2026-12-01): 觉醒 = 각성, N觉 / 觉醒N = Lv.N 각성, 突破 = 돌파 (等级突破 = 레벨 돌파 is a term of its own).
SEED_VARIANTS: dict[str, list[str]] = {
    "觉醒": ["각성", "돌파"],
    "突破": ["돌파", "레벨 돌파"],
    "援护技": ["서포트 스킬", "지원 스킬"],
    "倾陷": ["붕괴", "브레이크"],
    "配装": ["장비 세팅", "장비 구성"],
    "队伍": ["팀", "파티"],
    "编队": ["편성", "파티"],
    "逐击": ["히트별", "타격별"],
    "组件": ["컴포넌트", "구성 요소"],
    "评分": ["점수", "평가"],
    "词条": ["스탯", "옵션"],
    "副词条": ["서브 스탯", "부옵션"],
    "主词条": ["메인 스탯", "주옵션"],
}
for _i, (_n, _c) in enumerate(zip(NUMS, CIRCLED), start=1):
    SEED_VARIANTS[f"{_n}觉"] = [f"Lv.{_i} 각성", f"돌파 효과 {_c}", f"{_i}각성"]
    SEED_VARIANTS[f"觉醒{_n}"] = [f"Lv.{_i} 각성", f"돌파 효과 {_c}", f"각성 {_i}"]
# Maintainer decisions: 觉醒 각성, 一觉..六觉 / 觉醒一..六 Lv.1 각성..Lv.6 각성, 突破 돌파 (nanoka 1.5.4 notation,
# 2026-12-01), 倾陷 붕괴, 援护技 서포트 스킬 and 配装 = 장비 세팅 (KO 2.3.1 canonical term and Global's predominant
# usage): every other variant is drift.  This build resolves the terms like any other (nanoka, then Global 2.3.7, then
# KO 2.3.1), and Global 2.3.7 worded 觉醒 / N觉 / 突破 otherwise: the decided awakening forms come from
# work/assemble/update_glossary.py (AWAKENING_* rows, which also lift their rejection), so run it after every rebuild.
STRICT_TERMS = {"觉醒", "突破", "援护技", "倾陷", "配装"} | {f"{n}觉" for n in NUMS} | {f"觉醒{n}" for n in NUMS}
# A non-strict variant that Global itself uses at least this often stays an accepted context alternative
# (e.g. 层数 = 중첩 수 for stacks but 층수 for dungeon floors).
ALT_MIN_USES, ALT_MIN_SHARE = 3, 0.05
_NORM = re.compile(r"[\s:：()（）·]")


def norm(text: str) -> str:
    return _NORM.sub("", text)


def effective_tables(source: str, desc_source: str | None = None) -> dict[str, tuple[str, str]]:
    groups = set(NAME_GROUPS) | {"EXTRA_TERMS"}
    tables = literal_tables(source, groups)
    out: dict[str, tuple[str, str]] = {}
    for group in ("CHARACTERS", "SUITS", "FORKS", "ATTRIBUTES", "REACTIONS", "MISC", "EXTRA_TERMS",
                  "OFFICIAL_TERMS", "EXACT_TERMS"):
        for k, v in (tables.get(group) or {}).items():
            out[k] = (v, group)
    return out


class Index:
    """Han-character inverted index over TM entries for fast 'zh contains term' lookups."""

    def __init__(self, entries: dict[str, dict]):
        self.rows = [(zh, row) for zh, row in entries.items() if row.get("ko")]
        self.by_char = collections.defaultdict(set)
        for i, (zh, _row) in enumerate(self.rows):
            for ch in set(CJK.findall(zh)):
                self.by_char[ch].add(i)

    def containing(self, term: str):
        chars = sorted(set(CJK.findall(term)), key=lambda c: len(self.by_char.get(c, ())))
        if not chars:
            return []
        ids = set(self.by_char.get(chars[0], ()))
        for ch in chars[1:]:
            ids &= self.by_char.get(ch, set())
            if not ids:
                return []
        return [self.rows[i] for i in sorted(ids) if term in self.rows[i][0]]


def nanoka_usable(row: dict | None) -> bool:
    """Name-field evidence from a game-name section, or bracket evidence seen at least twice.
    A 'no Korean name' decision (ko still Chinese) is accepted from name fields only."""
    if not row:
        return False
    field_kinds = {k for k in row["kinds"] if not k.endswith(":bracket")}
    if row["evidence"] == "field":
        return bool(field_kinds - NANOKA_IGNORED)
    # bracket pairs only come from translated KR descriptions (nanoka_names.py), so a name kept in
    # Chinese inside Korean text twice or more is also evidence of 'no Korean name'
    return row.get("bracket_count", 0) >= 2


def exclusive_counts(texts: list[str], variants: list[str]) -> collections.Counter:
    counts = collections.Counter()
    for text in texts:
        present = [v for v in variants if v and v in text]
        present = [v for v in present if not any(v != w and v in w for w in present)]
        for v in present:
            counts[v] += 1
    return counts


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kit", type=Path,
                        help=f"KO kit folder translation_kit_231 (default: the {KIT_ENV} environment variable)")
    parser.add_argument("--out", type=Path, default=DATA / "glossary_240.json")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    kit = kit_dir(args.kit, need=("glossary_231.json",))
    catalog = load_catalog()["messages"]
    cat_texts = []
    for key, text in catalog.items():
        if CJK.search(text):
            cat_texts.append(text if parameter_names(text) else render_plain(text))
    joined = "\u0000".join(cat_texts)

    tm = json.loads((DATA / "tm.json").read_text(encoding="utf-8"))["entries"]
    nanoka = json.loads((DATA / "nanoka" / "names_zh_ko.json").read_text(encoding="utf-8"))["names"]
    g_tab = effective_tables((GLOBAL_SRC / "i18n_display.py").read_text(encoding="utf-8"))
    k_tab = effective_tables(git_show(KO_REPO, KO_TAG, "src/i18n_display.py"))
    g_S = literal_tables((GLOBAL_SRC / "i18n_data_ko.py").read_text(encoding="utf-8"), {"S"}).get("S", {})
    kit_gloss = json.loads((kit / "glossary_231.json").read_text(encoding="utf-8"))["terms"]
    index = Index(tm)

    # ---------------------------------------------------------------- candidate terms
    origins: dict[str, set[str]] = collections.defaultdict(set)
    for side, tab in (("global", g_tab), ("ko231", k_tab)):
        for zh, (_v, group) in tab.items():
            if "<" in zh or not CJK.search(zh):
                continue
            if group == "EXTRA_TERMS" and (SENTENCE.search(zh) or len(zh) > 12):
                continue
            origins[zh].add(f"{side}:{group}")
    for zh, row in kit_gloss.items():
        src = str(row.get("source"))
        if "<" in zh or not CJK.search(zh):
            continue
        if (src.endswith("EXTRA_TERMS") or src in ("memory", "glossary230")) and (SENTENCE.search(zh) or len(zh) > 12):
            continue
        origins[zh].add("kit:" + src)
    for zh, row in tm.items():
        if row.get("kind") != "text" or not PURE_HAN.match(zh):
            continue
        srcs = {s for c in row.get("ko") or [] for s in c["src"]}
        if srcs & {"global-S", "ko231-literal"} and joined.count(zh) >= 3:
            origins[zh].add("ui")
    for zh, row in nanoka.items():
        if not nanoka_usable(row) or "<" in zh or len(zh) < 2:
            continue
        if row["untranslated"] and row["evidence"] == "field" and len(zh) <= 24 and "\n" not in zh and any(
                k.startswith(("character.abilities", "character.awaken", "character.resonance", "character.nouns"))
                for k in row["kinds"]):
            origins[zh].add("nanoka")       # e.g. Exe (1074): no Korean skill names yet -> keep Chinese
        elif not SENTENCE.search(zh) and len(zh) <= 16 and joined.count(zh) >= 1:
            origins[zh].add("nanoka")
    for zh in SEED_VARIANTS:
        origins[zh].add("seed")

    # ---------------------------------------------------------------- resolve
    terms: dict[str, dict] = {}
    resolutions = []
    for zh in sorted(origins, key=lambda z: (-len(z), z)):
        org = origins[zh]
        nrow = nanoka.get(zh)
        n_kinds = {k.split(":")[0] for k in (nrow or {}).get("kinds", [])}
        n_ok = nanoka_usable(nrow)
        is_name = n_ok or any(o.endswith(NAME_ORIGINS) for o in org)
        # standalone variants
        g_std, k_std = [], []
        if zh in g_tab:
            g_std.append(g_tab[zh][0])
        if zh in g_S:
            g_std.append(g_S[zh])
        if zh in k_tab:
            k_std.append(k_tab[zh][0])
        cands = (tm.get(zh) or {}).get("ko") or []
        lit = [c for c in cands if "ko231-literal" in c["src"]]
        if lit:
            k_std.append(max(lit, key=lambda c: c["n"])["text"])
        if zh in kit_gloss and kit_gloss[zh].get("ko"):
            k_std.append(kit_gloss[zh]["ko"])
        kit_c = [c for c in cands if "kit" in c["src"]]
        if kit_c and not k_std:
            k_std.append(max(kit_c, key=lambda c: c["n"])["text"])
        seeds = SEED_VARIANTS.get(zh, [])
        variants = []
        for v in g_std + k_std + seeds + ([nrow["ko"]] if n_ok else []):
            v = v.strip()
            if v and v not in variants:
                variants.append(v)
        if not variants:
            continue
        # sentence usage (the term inside longer Chinese)
        g_texts, k_texts = [], []
        for szh, row in index.containing(zh):
            if szh == zh:
                continue
            for c in row["ko"]:
                if set(c["src"]) & GLOBAL_TAGS:
                    g_texts.append(c["text"])
                if set(c["src"]) & KO_TAGS and not set(c["src"]) & GLOBAL_TAGS:
                    k_texts.append(c["text"])
        # zh itself = "kept Chinese": a wording decision only for game names; in UI strings a Chinese
        # leftover is an untranslated remainder, not a choice
        counted = [v for v in variants if not CJK.search(v)] + ([zh] if is_name else [])
        g_counts = exclusive_counts(g_texts, counted)
        k_counts = exclusive_counts(k_texts, counted)

        def pick(counts, std):
            if sum(counts.values()) > 0:
                best = max(counts.items(), key=lambda kv: (kv[1], kv[0] in std, -len(kv[0])))
                return best[0], "majority"
            for v in std:
                if v != zh:
                    return v, "standalone"
            return None, None

        g_pick, g_how = pick(g_counts, g_std)
        k_pick, k_how = pick(k_counts, k_std)
        if not g_std and g_how == "majority" and g_counts[g_pick] < 2:
            g_pick, g_how = None, None          # a single Global sentence is no wording decision
        # baseline order
        if n_ok and not nrow["untranslated"]:
            chosen, status, rule = nrow["ko"], "official", "nanoka"
        elif n_ok and nrow["untranslated"]:
            chosen, status, rule = zh, "kept-chinese", "nanoka-no-korean"
        elif g_pick is not None:
            chosen, status, rule = g_pick, ("kept-chinese" if g_pick == zh else "baseline"), "global"
        elif k_pick is not None:
            chosen, status, rule = k_pick, ("kept-chinese" if k_pick == zh else "baseline"), "ko231"
        else:
            continue
        category = None
        for side_group in sorted(org):
            group = side_group.split(":", 1)[-1]
            if group in TABLE_CATEGORY:
                category = TABLE_CATEGORY[group]
                break
        if category is None and n_ok:
            for k in sorted(n_kinds - NANOKA_IGNORED):
                if k in NANOKA_CATEGORY:
                    category = NANOKA_CATEGORY[k]
                    break
        if category is None:
            category = "ui"
        strict = zh in STRICT_TERMS or status == "official"
        g_total = sum(g_counts.values())

        def blocked(v: str) -> bool:
            if strict:
                return True
            uses = g_counts.get(v, 0)
            return not (uses >= ALT_MIN_USES and g_total and uses / g_total >= ALT_MIN_SHARE)

        others = [v for v in variants if norm(v) != norm(chosen) and not CJK.search(v)]
        if status == "kept-chinese":
            others = [v for v in variants if v != zh and HANGUL.search(v)]
        rejected = [v for v in others if status == "kept-chinese" or blocked(v)]
        alternatives = [v for v in others if v not in rejected]
        entry = {
            "ko": chosen,
            "status": status,
            "rule": rule,
            "category": category,
            "origins": sorted(org),
            "catalog_hits": joined.count(zh),
        }
        if nrow:
            entry["nanoka"] = {"ko": nrow["ko"], "evidence": nrow["evidence"],
                               "kinds": sorted(n_kinds), "used": n_ok}
        elif any(o.endswith(("CHARACTERS", "SUITS", "FORKS", "OFFICIAL_TERMS")) for o in org):
            entry["nanoka"] = "not-found"
        side = {}
        if g_std or g_counts:
            side["global"] = {"standalone": sorted(set(g_std)), "usage": dict(g_counts.most_common()),
                              "pick": g_pick}
        if k_std or k_counts:
            side["ko231"] = {"standalone": sorted(set(k_std)), "usage": dict(k_counts.most_common()),
                             "pick": k_pick}
        entry.update(side)
        if rejected:
            entry["rejected"] = rejected
        if alternatives:
            entry["alternatives"] = alternatives
        if strict and zh in STRICT_TERMS:
            entry["strict"] = True
        # drift checks only for multi-character terms with distinctive rejected variants
        entry["check"] = bool(rejected) and len(zh) >= 2 and all(len(re.sub(r"\s", "", r)) >= 2 for r in rejected)
        terms[zh] = entry
        distinct_sides = {norm(p) for p in (g_pick, k_pick) if p}
        if len(distinct_sides) > 1 or (n_ok and any(p and norm(p) != norm(chosen) for p in (g_pick, k_pick))):
            resolutions.append({
                "zh": zh, "chosen": chosen, "status": status, "rule": rule,
                "nanoka": nrow["ko"] if n_ok else None,
                "global": g_pick, "global_how": g_how, "ko231": k_pick, "ko231_how": k_how,
                "global_usage": dict(g_counts.most_common(4)), "ko231_usage": dict(k_counts.most_common(4)),
            })

    ordered = dict(sorted(terms.items(), key=lambda kv: kv[0]))
    stats = collections.Counter(t["status"] for t in ordered.values())
    by_rule = collections.Counter(r["rule"] for r in resolutions)
    payload = {
        "meta": {
            "format": "nte-l10n-glossary/1",
            "language": "ko",
            "generated_by": "tools/build_glossary.py",
            "baseline_order": ["nanoka 1.5.4 official Korean name", "Global 2.3.7 wording", "KO 2.3.1 wording"],
            "status": {
                "official": "Korean name confirmed in nanoka 1.5.4 ko data",
                "baseline": "no official game name applies or none found; Global 2.3.7 wording (KO 2.3.1 where Global has none)",
                "kept-chinese": "the KR data (or Global) keeps this name in Chinese; never invent a Korean name",
            },
            "fields": {
                "ko": "term to use", "rule": "nanoka | nanoka-no-korean | global | ko231",
                "global/ko231.usage": "exclusive counts of each variant in that side's translations of Chinese containing the term",
                "rejected": "variants treated as drift by build_packs.py when 'check' is true",
                "catalog_hits": "occurrences in Chinese messages of the 2.4.0 catalog",
            },
            "seed_variants": SEED_VARIANTS,
            "counts": {"terms": len(ordered), **dict(stats), "resolutions": len(resolutions),
                       "resolutions_by_rule": dict(by_rule),
                       "checked_terms": sum(1 for t in ordered.values() if t["check"])},
            "logs_ocr_policy": "Logs, internal diagnostics and OCR vocabulary stay Chinese (not in the catalog).",
        },
        "terms": ordered,
        "resolutions": sorted(resolutions, key=lambda r: r["zh"]),
    }
    write_json(args.out, payload, indent=1)
    print(json.dumps(payload["meta"]["counts"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
