# Extract official zh -> ko game names from the saved nanoka 1.5.4 JSON (data/nanoka/1.5.4).
"""Official Korean game names from https://nte.nanoka.cc/ data (static.nanoka.cc/nte/1.5.4).

The zh and ko files share one structure, so names are paired by identical JSON path:
  field    name-like fields (name, title, type_name, label, ability_name, faction, element_name,
           special_desc, tags) of characters, forks (weapon index), cartridges/drives (console.json)
           and items (item.json); markup such as <Title>..</> is stripped
  bracket  the i-th 「..」 of a zh description paired with the i-th 「..」 of the ko description when
           both have the same number of brackets (official text, used only as secondary evidence)
A pair whose ko side still contains Han characters records that the KR data has no Korean name.

The downloaded JSON is data only: it is parsed with json.loads, nothing in it is executed.
usage: python -I -B tools/nanoka_names.py   -> data/nanoka/names_zh_ko.json
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from l10n_common import CJK, HANGUL, NANOKA, DATA, write_json  # noqa: E402

NAME_FIELDS = {"name", "title", "type_name", "label", "ability_name", "faction", "element_name",
               "special_desc", "tags"}
DESC_FIELDS = {"desc", "simple_desc", "description", "context"}
TAG = re.compile(r"<[^<>]*>")
BRACKET = re.compile(r"「([^「」]{1,40})」")


def strip_markup(text: str) -> str:
    return TAG.sub("", text).strip()


class Pairs:
    def __init__(self):
        self.field = collections.defaultdict(collections.Counter)
        self.bracket = collections.defaultdict(collections.Counter)
        self.kinds = collections.defaultdict(set)

    def add_field(self, zh: str, ko: str, kind: str):
        for z, k in ((zh, ko), (strip_markup(zh), strip_markup(ko))):
            if z and k and CJK.search(z):
                self.field[z][k] += 1
                self.kinds[z].add(kind)
                # cartridge set names are quoted: also record the bare name
                if z.startswith("「") and z.endswith("」") and k.startswith("「") and k.endswith("」"):
                    self.field[z[1:-1]][k[1:-1]] += 1
                    self.kinds[z[1:-1]].add(kind)

    def add_desc(self, zh: str, ko: str, kind: str):
        if not HANGUL.search(ko):
            return          # description not localized in the KR data: no evidence either way
        zb = BRACKET.findall(strip_markup(zh))
        kb = BRACKET.findall(strip_markup(ko))
        if zb and len(zb) == len(kb):
            for z, k in zip(zb, kb):
                if CJK.search(z):
                    self.bracket[z][k] += 1
                    self.kinds[z].add(kind + ":bracket")


def walk(zh, ko, pairs: Pairs, kind: str, key: str = "", section: str = ""):
    """Pair string leaves at identical paths; `section` is the first-level key inside a character or
    weapon file (abilities, awaken, resonance, stats, nouns, voices, fashion, ...)."""
    if isinstance(zh, dict) and isinstance(ko, dict):
        for k in zh:
            if k in ko:
                walk(zh[k], ko[k], pairs, kind, k, section or (k if kind in ("character", "fork") else ""))
    elif isinstance(zh, list) and isinstance(ko, list):
        if len(zh) == len(ko):
            for a, b in zip(zh, ko):
                walk(a, b, pairs, kind, key, section)
    elif isinstance(zh, str) and isinstance(ko, str):
        label = f"{kind}.{section}" if section and section != key else kind
        if key in NAME_FIELDS:
            pairs.add_field(zh, ko, label)
        elif key in DESC_FIELDS:
            pairs.add_desc(zh, ko, label)


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    pairs = Pairs()
    files = []
    for index, kind in (("character.json", "character"), ("weapon.json", "fork")):
        data = load(NANOKA / index)
        files.append(index)
        for row in data.values():
            if isinstance(row, dict) and row.get("zh") and row.get("ko"):
                pairs.add_field(row["zh"], row["ko"], kind)
    for rel, kind in (("console.json", "console"), ("item.json", "item")):
        zh_path, ko_path = NANOKA / "zh" / rel, NANOKA / "ko" / rel
        if zh_path.is_file() and ko_path.is_file():
            files.append(rel)
            walk(load(zh_path), load(ko_path), pairs, kind)
    for folder, kind in (("character", "character"), ("weapon", "fork")):
        for zh_path in sorted((NANOKA / "zh" / folder).glob("*.json")):
            ko_path = NANOKA / "ko" / folder / zh_path.name
            if ko_path.is_file():
                files.append(f"{folder}/{zh_path.name}")
                walk(load(zh_path), load(ko_path), pairs, kind)
    names = {}
    for zh in sorted(set(pairs.field) | set(pairs.bracket)):
        field = pairs.field.get(zh, collections.Counter())
        bracket = pairs.bracket.get(zh, collections.Counter())
        if field:
            best, evidence, variants = field.most_common(1)[0][0], "field", field
        else:
            best, evidence, variants = bracket.most_common(1)[0][0], "bracket", bracket
        row = {
            "ko": best,
            "evidence": evidence,
            # the KR data still shows Han characters: no official Korean name (keep the Chinese term)
            "untranslated": bool(CJK.search(best)),
            "has_korean": bool(HANGUL.search(best)),
            "kinds": sorted(pairs.kinds[zh]),
        }
        if len(variants) > 1:
            row["variants"] = dict(variants.most_common())
        if evidence == "bracket":
            row["bracket_count"] = sum(bracket.values())
        names[zh] = row
    payload = {
        "meta": {
            "source": "https://static.nanoka.cc/nte/1.5.4/{zh,ko}/ (site https://nte.nanoka.cc/)",
            "files": files,
            "generated_by": "tools/nanoka_names.py",
            "counts": {
                "names": len(names),
                "field": sum(1 for r in names.values() if r["evidence"] == "field"),
                "bracket_only": sum(1 for r in names.values() if r["evidence"] == "bracket"),
                "untranslated": sum(1 for r in names.values() if r["untranslated"]),
            },
        },
        "names": names,
    }
    write_json(DATA / "nanoka" / "names_zh_ko.json", payload, indent=1)
    print(json.dumps(payload["meta"]["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
