# Build candidate language packs (packs/{ko-KR,en-US,ja-JP}.candidate.json) in the upstream 2.4.0 format.
"""Fill catalog messages from the translation memory only when a reviewed match exists.

Match rules (no fuzzy matching):
  exact      parameterless message: the rendered Chinese (format_map, '{{' -> '{') equals a TM text key;
             the translation is re-escaped ('{' -> '{{') for the pack
  exact-ws   same text after strip(); the catalog's own leading/trailing whitespace is kept
  template   message with parameters: the TM entry keyed by the exact catalog template (aligned from
             Global T / KO f-strings by identical fixed text) or an S key equal to the template; the
             candidate's parameter set must equal the catalog's
Candidate choice: glossary-consistent first (ko: a candidate that uses a 'rejected' glossary variant of a
term present in the Chinese without the chosen term is drift and never filled), then source priority
(global-S = global-T > global-DISPLAY > ko231-literal > ko231-terms > kit), then support count.
Korean/English candidates that still contain Han characters are not filled, except Korean candidates whose
remaining Han text is a glossary kept-chinese name.  Messages without Han characters are filled only from
an aligned reviewed template (e.g. '{suit}：{state}' -> '{suit}: {state}'); otherwise they fall back to
the base catalog like every missing key (catalog.make_catalog: patches may hold any subset of keys).

Pack format = catalog.make_catalog(payload, base=zh-CN) + LocaleFiles.install: exactly the fields
format_version/catalog_id/locale/display_name/messages, keys from the base catalog, identical {name}
parameter sets, <= 4096 chars per message, <= 16384 messages, <= 4 MiB as indent-2 UTF-8 JSON.
Provenance per key goes to packs/<locale>.candidate.provenance.json (data for review and the worklist).

usage: python -I -B tools/build_packs.py
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from l10n_common import (  # noqa: E402
    CJK, DATA, PACKS, CATALOG_ID, FORMAT_VERSION, ContractError, escape_braces, load_catalog,
    parameter_names, render_plain, validate_pack, write_json,
)

LOCALES = {"ko": ("ko-KR", "한국어"), "en": ("en-US", "English"), "ja": ("ja-JP", "日本語")}
SOURCE_RANK = {"global-S": 0, "global-T": 0, "global-DISPLAY": 1, "ko231-literal": 2, "ko231-terms": 3, "kit": 4}
# Korean typography (data/style_ko.txt): '.', ';', ':' and ',' between two Hangul syllables always take a
# following space.  121 KO 2.3.1 literals were released as '가져옵니다.해당'; the space is added and the key
# is marked normalized=join-space in the provenance (disable with --keep-spacing).
JOIN_GAP = re.compile(r"(?<=[가-힣])([.;:,])(?=[가-힣])")
# Chinese full-width marks never survive in Korean (style section 3): such candidates are not filled.
FULLWIDTH = re.compile("[：；，。！？（）]")


def load_glossary():
    data = json.loads((DATA / "glossary_240.json").read_text(encoding="utf-8"))
    terms = data["terms"]
    checked = {zh: t for zh, t in terms.items() if t.get("check")}
    kept = {zh for zh, t in terms.items() if t["status"] == "kept-chinese"}
    pattern = re.compile("|".join(re.escape(z) for z in sorted(checked, key=len, reverse=True))) if checked else None
    return terms, checked, kept, pattern


def drift(zh: str, text: str, checked: dict, pattern) -> list[str]:
    """Glossary terms of zh whose rejected variant the candidate uses without the chosen term."""
    if pattern is None:
        return []
    hits = []
    for term in {m.group(0) for m in pattern.finditer(zh)} | {t for t in checked if t in zh}:
        row = checked[term]
        chosen = row["ko"]
        if chosen in text:
            continue
        if any(r in text for r in row.get("rejected", [])):
            hits.append(term)
    return sorted(hits)


def han_ok(lang: str, zh: str, text: str, kept: set[str]) -> bool:
    if lang == "ja" or not CJK.search(text):
        return True
    if lang != "ko":
        return False
    rest = text
    for name in sorted(kept, key=len, reverse=True):
        rest = rest.replace(name, "")
    return not CJK.search(rest)


def rank(cand: dict, positive: int, is_term: bool) -> tuple:
    """is_term: the message itself is a glossary term and this candidate is the glossary's choice."""
    return (0 if is_term else 1, min(SOURCE_RANK.get(s, 9) for s in cand["src"]), -positive, -cand["n"], cand["text"])


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keep-spacing", action="store_true", help="do not add the Korean join space")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    catalog = load_catalog()
    base = catalog["messages"]
    tm = json.loads((DATA / "tm.json").read_text(encoding="utf-8"))["entries"]
    terms, checked, kept, pattern = load_glossary()
    stripped_index = collections.defaultdict(list)
    for zh in tm:
        s = zh.strip()
        if s != zh:
            stripped_index[s].append(zh)

    summary = {}
    for lang, (locale, display_name) in LOCALES.items():
        messages: dict[str, str] = {}
        prov: dict[str, dict] = {}
        stats = collections.Counter()
        for key, zh in base.items():
            params = parameter_names(zh)
            has_han = bool(CJK.search(zh))
            if not zh.strip():
                continue
            runtime = zh if params else render_plain(zh)
            lookups = [(runtime, "template" if params else "exact", None)]
            if not params:
                s = runtime.strip()
                if s != runtime or stripped_index.get(s):
                    lead = runtime[: len(runtime) - len(runtime.lstrip())]
                    trail = runtime[len(runtime.rstrip()):]
                    for other in ([s] if s != runtime else []) + stripped_index.get(s, []):
                        if other != runtime:
                            lookups.append((other, "exact-ws", (lead, trail)))
            pool, reasons = [], collections.Counter()
            for zh_key, how, wrap in lookups:
                for cand in (tm.get(zh_key) or {}).get(lang) or []:
                    text = cand["text"]
                    if wrap is not None:
                        text = wrap[0] + text.strip() + wrap[1]
                    if not text.strip():
                        continue
                    if params:
                        try:
                            if parameter_names(text) != params:
                                reasons["parameter_mismatch"] += 1
                                continue
                        except ContractError:
                            reasons["invalid_placeholder"] += 1
                            continue
                        out = text
                    else:
                        out = escape_braces(text)
                    if out == zh:
                        reasons["identical_to_zh"] += 1
                        continue
                    if not han_ok(lang, runtime, text, kept):
                        reasons["han_left"] += 1
                        continue
                    normalized = None
                    if lang == "ko":
                        if FULLWIDTH.search(text):
                            reasons["fullwidth_punctuation"] += 1
                            continue
                        if not args.keep_spacing:
                            fixed = JOIN_GAP.sub(r"\1 ", out)
                            if fixed != out:
                                out, normalized = fixed, "join-space"
                    d = drift(runtime, text, checked, pattern) if lang == "ko" else []
                    pool.append({"out": out, "cand": cand, "how": how, "drift": d, "via_key": zh_key,
                                 "normalized": normalized})
            clean = [p for p in pool if not p["drift"]]
            if not clean:
                if pool:
                    reasons["glossary_drift"] += len(pool)
                if has_han:
                    prov[key] = {"filled": False, "reasons": dict(reasons),
                                 "blocked": [{"text": p["out"], "src": p["cand"]["src"], "drift": p["drift"]}
                                             for p in pool[:3]]}
                stats["unfilled_han" if has_han else "unfilled_no_han"] += 1
                continue

            def positive(p):
                if lang != "ko" or pattern is None:
                    return 0
                return sum(1 for m in {m.group(0) for m in pattern.finditer(runtime)} if checked[m]["ko"] in p["out"])

            term_row = terms.get(runtime.strip()) if lang == "ko" else None

            def is_term(p):
                return bool(term_row) and term_row["status"] != "kept-chinese" and p["out"].strip() == term_row["ko"].strip()

            clean.sort(key=lambda p: rank(p["cand"], positive(p), is_term(p)))
            best = clean[0]
            messages[key] = best["out"]
            distinct = sorted({p["out"] for p in clean})
            rule = "single" if len(distinct) == 1 else "priority"
            if len(distinct) == 1 and len({p["out"] for p in pool}) > 1:
                rule = "glossary"
            prov[key] = {"filled": True, "match": best["how"], "src": best["cand"]["src"], "n": best["cand"]["n"],
                         "rule": rule, "alternatives": len(distinct) - 1}
            if best["how"] == "exact-ws":
                prov[key]["tm_key"] = best["via_key"]
            if best["normalized"]:
                prov[key]["normalized"] = best["normalized"]
                stats["normalized_join_space"] += 1
            if rule != "single":
                prov[key]["others"] = [p["out"] for p in clean[1:4] if p["out"] != best["out"]][:3]
            stats[f"filled_{best['how']}"] += 1
            stats["filled_han" if has_han else "filled_no_han"] += 1
            stats[f"rule_{rule}"] += 1
        payload = {"format_version": FORMAT_VERSION, "catalog_id": CATALOG_ID, "locale": locale,
                   "display_name": display_name, "messages": messages}
        problems = validate_pack(payload, base)
        if problems:
            raise SystemExit(f"{locale}: {len(problems)} contract problems, e.g. {problems[:5]}")
        out = PACKS / f"{locale}.candidate.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        write_json(PACKS / f"{locale}.candidate.provenance.json",
                   {"meta": {"locale": locale, "stats": dict(sorted(stats.items()))}, "keys": prov}, indent=1)
        han_total = sum(1 for t in base.values() if CJK.search(t))
        summary[locale] = {"filled": len(messages), "filled_han": stats["filled_han"],
                           "han_total": han_total, "unfilled_han": han_total - stats["filled_han"],
                           "filled_no_han": stats["filled_no_han"], "bytes": out.stat().st_size,
                           **{k: v for k, v in stats.items() if k.startswith(("filled_exact", "filled_template", "rule_", "normalized"))}}
        print(locale, json.dumps(summary[locale], ensure_ascii=False))
    write_json(PACKS / "coverage.json", summary, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
