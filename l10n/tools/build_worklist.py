# Split the unfilled Korean messages into 6 glossary-annotated work chunks (work/ko_chunk_{1..6}.json).
"""Korean worklist for the 2.4.0 catalog.

Entries: every catalog message containing Han characters that packs/ko-KR.candidate.json does not fill.
Messages without Han characters stay out (they fall back to the base catalog unless an aligned template
filled them).  Each entry carries:
  key, zh, params, cjk_chars
  where   usage = key (the key literal is referenced) | projection (the exact Chinese literal is shown and
          projected at the Qt boundary) | dynamic-key (an f-string/concatenated key prefix matches) |
          analysis_core (text returned by the native analysis component) | unlocated; refs = file:line in
          the 2.4.0 source (official240/verify/tree_5a9e554/src == tag 2.4.0)
  hints   the 3 nearest translation-memory matches (zh + ko); a same-text candidate that build_packs.py
          rejected (glossary drift, Han left over, parameter mismatch) comes first with the reason
  flags   game_terms / ui_terms (glossary terms found in zh, with the Korean to use), kept_chinese,
          game_name (the message equals an official game name: upstream never projects it), blocked,
          multiline, literal_braces
Chunks keep key families together: areas are ordered (teams, analysis_core, battle_report, rewind,
allocation, warehouse, share/practice, accounts, settings/language, distribution/updates, catalog/progression,
storage) and the ordered family groups are cut into exactly 6 contiguous chunks balanced by Han characters
(linear partition minimizing the largest chunk).

usage: python -I -B tools/build_worklist.py
"""
from __future__ import annotations

import ast
import collections
import difflib
import json
import math
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from l10n_common import (  # noqa: E402
    CJK, CATALOG_SHA256, DATA, GAME_DB, PACKS, SRC_240, WORKDIR, cjk_count, load_catalog, parameter_names,
    render_plain, write_json,
)

CHUNKS = 6
SOURCE_RANK = {"global-S": 0, "global-T": 0, "global-DISPLAY": 1, "ko231-literal": 2, "ko231-terms": 3, "kit": 4}
AREA_ORDER = ["teams", "analysis_core", "battle_report", "rewind", "allocation", "warehouse", "share_practice",
              "accounts", "settings_language", "distribution_updates", "catalog_progression", "storage"]
FAMILY_AREA = {
    "teams": "teams",
    "analysis_core": "analysis_core", "battle_analysis": "analysis_core",
    "battle_report": "battle_report", "damage": "battle_report", "native_session": "battle_report",
    "rewind": "rewind",
    "allocation": "allocation", "weighted_allocation": "allocation", "assembly": "allocation",
    "drive_assembly": "allocation", "matching": "allocation", "selector": "allocation", "loadouts": "allocation",
    "equipment": "allocation", "optimizer": "allocation", "solver": "allocation", "blueprints": "allocation",
    "scoring": "allocation", "role_suit_matching": "allocation",
    "warehouse": "warehouse", "inventory": "warehouse", "scanning": "warehouse", "scan": "warehouse",
    "identification": "warehouse", "post_actions": "warehouse", "management": "warehouse",
    "equipment_management": "warehouse", "batch": "warehouse", "rules": "warehouse", "scanner": "warehouse",
    "sharing": "share_practice", "toolbox": "share_practice", "practice": "share_practice",
    "accounts": "accounts",
    "settings": "settings_language", "app": "settings_language", "common": "settings_language",
    "navigation": "settings_language", "home": "settings_language", "main_window": "settings_language",
    "preferences": "settings_language", "configuration": "settings_language", "composition": "settings_language",
    "controllers": "settings_language", "input_operation_entry": "settings_language",
    "distribution": "distribution_updates", "updates": "distribution_updates", "plugins": "distribution_updates",
    "components": "distribution_updates", "native_core": "distribution_updates", "work_modes": "distribution_updates",
    "runtime": "distribution_updates", "startup": "distribution_updates", "frontend": "distribution_updates",
    "integration": "distribution_updates", "game_runtime": "distribution_updates",
    "performance": "distribution_updates", "capture": "distribution_updates",
    "static_catalog": "catalog_progression", "catalog": "catalog_progression", "official_role": "catalog_progression",
    "roles": "catalog_progression", "role": "catalog_progression", "characters": "catalog_progression",
    "progression": "catalog_progression", "cultivation": "catalog_progression", "game_assets": "catalog_progression",
    "names": "catalog_progression",
    "storage": "storage", "sql_labels": "storage",
}


# ---------------------------------------------------------------- areas
def family_of(key: str) -> tuple[str, str]:
    """(family, subfamily) of a key: auto.<layer>.<module>, ui.<page>, or the first segment."""
    parts = key.split(".")
    if parts[0] == "auto":
        if parts[1] == "storage":
            return "storage", ".".join(parts[:3])
        return parts[2], ".".join(parts[:3])
    if parts[0] == "ui":
        return parts[1], ".".join(parts[:3])
    return parts[0], ".".join(parts[:2])


def area_of(key: str) -> str:
    family, _sub = family_of(key)
    if "account" in key.split(".")[1 if key.startswith(("ui.", "auto.")) else 0] or ".account" in key:
        if family not in ("teams", "battle_report", "analysis_core"):
            return "accounts"
    return FAMILY_AREA.get(family, "settings_language")


def linear_partition(weights: list[int], k: int) -> list[int]:
    """Cut points (start indices of chunks 2..k) minimizing the largest contiguous chunk sum."""
    n = len(weights)
    prefix = [0]
    for w in weights:
        prefix.append(prefix[-1] + w)
    inf = math.inf
    best = [[inf] * (n + 1) for _ in range(k + 1)]
    cut = [[0] * (n + 1) for _ in range(k + 1)]
    best[0][0] = 0
    for parts in range(1, k + 1):
        for end in range(parts, n + 1):
            for start in range(parts - 1, end):
                cost = max(best[parts - 1][start], prefix[end] - prefix[start])
                if cost < best[parts][end]:
                    best[parts][end] = cost
                    cut[parts][end] = start
    cuts, end = [], n
    for parts in range(k, 0, -1):
        start = cut[parts][end]
        cuts.append(start)
        end = start
    return sorted(cuts)[1:]


def snap_to_areas(cuts: list[int], weights: list[int], areas: list[str], slack: float = 1.04, reach: int = 8):
    """Move each cut to the nearest area boundary when the largest chunk grows by at most `slack`."""
    def worst(cs):
        b = [0] + cs + [len(weights)]
        return max(sum(weights[b[i]:b[i + 1]]) for i in range(len(b) - 1))

    limit = worst(cuts) * slack
    cuts = list(cuts)
    for n, c in enumerate(cuts):
        if areas[c - 1] != areas[c]:
            continue
        lo = cuts[n - 1] + 1 if n else 1
        hi = cuts[n + 1] - 1 if n + 1 < len(cuts) else len(weights) - 1
        options = [p for p in range(max(lo, c - reach), min(hi, c + reach) + 1) if areas[p - 1] != areas[p]]
        for p in sorted(options, key=lambda p: (abs(p - c), p)):
            trial = cuts[:n] + [p] + cuts[n + 1:]
            if worst(trial) <= limit:
                cuts = trial
                break
    return cuts


# ---------------------------------------------------------------- usage in the 2.4.0 source
def index_sources(root: Path):
    literals = collections.defaultdict(list)   # stripped literal -> [(rel, line)]
    dynamic = []                                # (compiled regex, rel, line)
    key_like = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_]*)*\.?$")
    for path in sorted(root.rglob("*.py")):
        rel = "src/" + path.relative_to(root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                literals[node.value.strip()].append((rel, node.lineno))
            elif isinstance(node, ast.JoinedStr):
                parts = []
                for v in node.values:
                    if isinstance(v, ast.Constant) and isinstance(v.value, str):
                        parts.append(("lit", v.value))
                    else:
                        parts.append(("var", None))
                literal = "".join(p[1] for p in parts if p[0] == "lit")
                if "." in literal and parts[0][0] == "lit" and \
                        all(key_like.match(p[1] or "") or p[1] == "" for p in parts if p[0] == "lit"):
                    strict = "".join(re.escape(p[1]) if p[0] == "lit" else r"[a-z0-9_]+" for p in parts)
                    loose = "".join(re.escape(p[1]) if p[0] == "lit" else r"[a-z0-9_.]+" for p in parts)
                    dynamic.append((re.compile(strict + r"\Z"), re.compile(loose + r"\Z"), len(literal), rel, node.lineno))
            elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and isinstance(node.left, ast.Constant) \
                    and isinstance(node.left.value, str) and node.left.value.endswith(".") \
                    and key_like.match(node.left.value) and node.left.value.count(".") >= 2:
                prefix = re.escape(node.left.value)
                dynamic.append((re.compile(prefix + r"[a-z0-9_]+\Z"), re.compile(prefix + r"[a-z0-9_.]+\Z"),
                                len(node.left.value), rel, node.lineno))
    return literals, dynamic


def where_used(key: str, zh: str, params, literals, dynamic) -> dict:
    refs = literals.get(key)
    usage = "key"
    if not refs and not params:
        refs = literals.get(render_plain(zh).strip())
        usage = "projection"
    if not refs:
        # most specific dynamic key builder: single-segment variables first, then the longest literal
        for pick in (1, 0):
            hits = [(size, rel, line) for strict, loose, size, rel, line in dynamic if (strict, loose)[1 - pick].match(key)]
            if hits:
                best = max(size for size, _r, _l in hits)
                refs, usage = [(rel, line) for size, rel, line in hits if size == best], "dynamic-key"
                break
    if not refs:
        if key.startswith("analysis_core."):
            return {"usage": "analysis_core", "refs": [], "note": "returned by nte-analysis-core; projected at display"}
        return {"usage": "unlocated", "refs": []}
    uniq = sorted(set(refs))
    return {"usage": usage, "refs": [f"{rel}:{line}" for rel, line in uniq[:3]], "total": len(uniq)}


# ---------------------------------------------------------------- nearest TM matches
_ASCII = re.compile(r"[A-Za-z][A-Za-z0-9_]+")


def features(text: str) -> set[str]:
    han = CJK.findall(text)
    feats = {a + b for a, b in zip(han, han[1:])}
    if len(han) < 4:
        feats |= set(han)
    feats |= {w.lower() for w in _ASCII.findall(text)}
    return feats


class Nearest:
    def __init__(self, tm: dict):
        self.rows = []
        for zh, row in tm.items():
            ko = [c for c in row.get("ko") or [] if not c.get("has_cjk")]
            if not ko:
                continue
            best = min(ko, key=lambda c: (min(SOURCE_RANK.get(s, 9) for s in c["src"]), -c["n"]))
            self.rows.append((zh, best))
        self.postings = collections.defaultdict(list)
        for i, (zh, _c) in enumerate(self.rows):
            for f in sorted(features(zh)):
                self.postings[f].append(i)
        n = len(self.rows)
        self.idf = {f: math.log(n / len(p)) for f, p in self.postings.items()}

    def query(self, text: str, k: int = 3, exclude: str | None = None):
        scores = collections.Counter()
        for f in sorted(features(text)):          # fixed order: hash randomization must not change ties
            posting = self.postings.get(f)
            if not posting or len(posting) > 3000:
                continue
            w = self.idf[f]
            for i in posting:
                scores[i] += w
        if not scores:
            return []
        top = [i for i, _s in sorted(scores.items(), key=lambda kv: (-round(kv[1], 9), kv[0]))[:60]]
        ranked = []
        for i in top:
            zh, cand = self.rows[i]
            if zh == exclude:
                continue
            sm = difflib.SequenceMatcher(None, text, zh, autojunk=False)
            ranked.append((sm.ratio(), i))
        ranked.sort(key=lambda r: (-r[0], self.rows[r[1]][0]))
        out, seen = [], set()
        for ratio, i in ranked:
            zh, cand = self.rows[i]
            if cand["text"] in seen:
                continue
            seen.add(cand["text"])
            out.append({"zh": zh, "ko": cand["text"], "sim": round(ratio, 3), "src": cand["src"]})
            if len(out) == k:
                break
        return out


# ---------------------------------------------------------------- game names (projection exclusion)
def official_game_names(path: Path) -> frozenset[str]:
    """Same columns as src/integrations/static_catalog/game_names.py (read-only, immutable)."""
    names: set[str] = set()
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True)
    try:
        tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
        for table in tables:
            cols = [r[1] for r in con.execute(f'pragma table_info("{table}")')]
            for col in cols:
                if col.endswith(("name", "name_zh", "name_cn", "title", "title_zh")):
                    for (value,) in con.execute(f'select distinct "{col}" from "{table}"'):
                        if isinstance(value, str) and value.strip():
                            names.add(value.strip())
    finally:
        con.close()
    return frozenset(names)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    base = load_catalog()["messages"]
    ko_pack = json.loads((PACKS / "ko-KR.candidate.json").read_text(encoding="utf-8"))["messages"]
    prov = json.loads((PACKS / "ko-KR.candidate.provenance.json").read_text(encoding="utf-8"))["keys"]
    tm = json.loads((DATA / "tm.json").read_text(encoding="utf-8"))["entries"]
    glossary = json.loads((DATA / "glossary_240.json").read_text(encoding="utf-8"))["terms"]
    usable_terms = {z: t for z, t in glossary.items() if len(z) >= 2 and t.get("catalog_hits", 0) > 0}
    term_rx = re.compile("|".join(re.escape(z) for z in sorted(usable_terms, key=len, reverse=True)))
    literals, dynamic = index_sources(SRC_240)
    nearest = Nearest(tm)
    game_names = official_game_names(GAME_DB)

    entries = []
    for key, zh in base.items():
        if not CJK.search(zh) or key in ko_pack:
            continue
        params = sorted(parameter_names(zh))
        runtime = zh if params else render_plain(zh)
        found = []
        for m in term_rx.finditer(runtime):
            if m.group(0) not in found:
                found.append(m.group(0))
        game_terms, ui_terms, kept = [], [], []
        for z in found:
            t = usable_terms[z]
            row = {"zh": z, "ko": t["ko"], "status": t["status"]}
            if t.get("alternatives"):
                row["alternatives"] = t["alternatives"]
            if t.get("rejected") and t.get("check"):
                row["avoid"] = t["rejected"]
            if t["status"] == "kept-chinese":
                kept.append(z)
            (game_terms if t["category"].startswith("game") else ui_terms).append(row)
        hints = []
        p = prov.get(key) or {}
        for blocked in p.get("blocked", [])[:1]:
            why = "glossary drift: " + ", ".join(blocked["drift"]) if blocked["drift"] else "rejected"
            hints.append({"zh": runtime, "ko": blocked["text"], "sim": 1.0, "src": blocked["src"], "note": why})
        if not hints:
            for c in ((tm.get(runtime) or {}).get("ko") or [])[:1]:
                note = "same text; Han characters left" if c.get("has_cjk") else "same text; not usable as-is"
                hints.append({"zh": runtime, "ko": c["text"], "sim": 1.0, "src": c["src"], "note": note})
        hints += nearest.query(runtime, k=3 - len(hints), exclude=runtime)
        # consistency-relevant terms first (avoid/alternatives), then longer (more specific) ones
        ui_terms.sort(key=lambda r: (not ("avoid" in r or "alternatives" in r), -len(r["zh"])))
        flags = {
            "contains_game_term": bool(game_terms),
            "game_terms": game_terms[:10],
            "ui_terms": ui_terms[:8],
        }
        if kept:
            flags["kept_chinese"] = kept
        if runtime.strip() in game_names:
            flags["game_name"] = True     # excluded from display projection in non-zh locales
        if p.get("reasons"):
            flags["blocked"] = p["reasons"]
        if "\n" in zh:
            flags["multiline"] = True
        if "{{" in zh:
            flags["literal_braces"] = True
        family, sub = family_of(key)
        entries.append({
            "key": key, "zh": zh, "params": params, "cjk_chars": cjk_count(zh),
            "area": area_of(key), "family": sub,
            "where": where_used(key, zh, params, literals, dynamic),
            "hints": hints[:3],
            "flags": flags,
        })

    # ordered groups -> 6 balanced contiguous chunks
    groups = collections.OrderedDict()
    for e in sorted(entries, key=lambda e: (AREA_ORDER.index(e["area"]), e["family"], e["key"])):
        groups.setdefault((e["area"], e["family"]), []).append(e)
    total = sum(e["cjk_chars"] for e in entries)
    target = total / CHUNKS
    # cut units: a whole area when it is small, else its families, else key-ordered pieces of a family
    by_area = collections.OrderedDict()
    for (area, fam), rows in groups.items():
        by_area.setdefault(area, []).append(rows)
    units = []
    for area, fams in by_area.items():
        if sum(r["cjk_chars"] for rows in fams for r in rows) <= target * 0.6:
            units.append([r for rows in fams for r in rows])
            continue
        for rows in fams:
            weight = sum(r["cjk_chars"] for r in rows)
            if weight <= target / 2:
                units.append(rows)
                continue
            piece, acc = [], 0
            for r in rows:                      # oversized family: split at key boundaries
                if piece and acc + r["cjk_chars"] > target / 4:
                    units.append(piece)
                    piece, acc = [], 0
                piece.append(r)
                acc += r["cjk_chars"]
            if piece:
                units.append(piece)
    weights = [sum(r["cjk_chars"] for r in u) for u in units]
    cuts = snap_to_areas(linear_partition(weights, CHUNKS), weights, [u[0]["area"] for u in units])
    bounds = [0] + cuts + [len(units)]
    report = []
    for i in range(CHUNKS):
        rows = [r for u in units[bounds[i]:bounds[i + 1]] for r in u]
        areas = collections.OrderedDict()
        for r in rows:
            a = areas.setdefault(r["area"], {"entries": 0, "cjk_chars": 0, "families": set()})
            a["entries"] += 1
            a["cjk_chars"] += r["cjk_chars"]
            a["families"].add(r["family"])
        area_rows = [{"area": a, "entries": v["entries"], "cjk_chars": v["cjk_chars"],
                      "families": sorted(v["families"])[:12] + ([f"+{len(v['families']) - 12}"] if len(v["families"]) > 12 else [])}
                     for a, v in areas.items()]
        meta = {
            "chunk": i + 1, "of": CHUNKS, "locale": "ko-KR",
            "entries": len(rows), "cjk_chars": sum(r["cjk_chars"] for r in rows),
            "areas": area_rows,
            "catalog": {"sha256": CATALOG_SHA256, "messages": len(base)},
            "glossary": "data/glossary_240.json",
            "style": "data/style_ko.txt",
            "rules": [
                "Write Korean for 'zh'; keep every {name} parameter exactly (same names, none added or removed); "
                "literal braces stay doubled ({{ }}); keep \\n line breaks and leading/trailing spaces.",
                "Use flags.game_terms/ui_terms 'ko' for the listed Chinese terms; never use an 'avoid' variant; "
                "keep kept-chinese names in Chinese; never invent a Korean game name (nanoka is the only source).",
                "Hints are memory matches for wording only; a hint marked 'glossary drift' must be fixed, not copied.",
                "Plain text only (no HTML); logs, diagnostics and OCR vocabulary are not in this list.",
            ],
        }
        write_json(WORKDIR / f"ko_chunk_{i + 1}.json", {"meta": meta, "entries": rows}, indent=1)
        report.append({"file": str(WORKDIR / f"ko_chunk_{i + 1}.json"), "entries": len(rows),
                       "cjk_chars": meta["cjk_chars"],
                       "areas": ", ".join(f"{a['area']} ({a['entries']}/{a['cjk_chars']})" for a in area_rows)})
    usage = collections.Counter(e["where"]["usage"] for e in entries)
    print(json.dumps({"entries": len(entries), "cjk_chars": total, "usage": usage,
                      "with_game_terms": sum(1 for e in entries if e["flags"]["contains_game_term"]),
                      "game_name_messages": sum(1 for e in entries if e["flags"].get("game_name")),
                      "chunks": report}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
