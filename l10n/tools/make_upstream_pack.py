# -*- coding: utf-8 -*-
"""Make the upstream contribution copy of the ko-KR pack (packs/upstream/ko-KR.json).

usage: python -I -B tools/make_upstream_pack.py [--pack PACK] [--overrides FILE] [--out OUT] [--l10n L10N]
                                               [--base ZH_CN] [--check]

  --pack       release pack (default <L10N>/packs/ko-KR.json)
  --overrides  overrides file (default <L10N>/data/ko_upstream_overrides.json)
  --out        output file (default <L10N>/packs/upstream/ko-KR.json)
  --l10n       the l10n-240 checkout (default: the folder above this script's tools/ folder)
  --base       2.4.0 base catalog (default <WORK>/official240/app/_internal/assets/locales/zh-CN.json)
  --check      write nothing; exit 1 when --out is missing or differs from what this tool would write

The release pack ships with the KO overlay, which adds Korean game data, Hangul search and Korean input in the
manual identification box.  Upstream 2.4.0 without the overlay keeps game data in Chinese and searches Chinese names
and pinyin only, so the copy offered to upstream (NTE-tools/NTE-Drive-Calculator) replaces exactly the release-pack
lines that promise Hangul search or Korean input (data/ko_upstream_overrides.json); every other message, the header
and the message order stay the release pack's.

Each override carries the zh-CN text it was made for ('zh'), the release-pack text it replaces ('was') and the
upstream text ('ko').  Refused (nothing is written): an unknown key, a 'zh' that differs from the base, a release-pack
text that differs from 'was' (stale override: re-check the line), a 'ko' that changes the named parameters, a pack
upstream could not read (not UTF-8, BOM, duplicate key, NaN), an output that breaks the upstream catalog contract, and
an output with a message that still contains 한글 (upstream has no Korean input anywhere).
Output serialisation is upstream's (json.dumps(payload, ensure_ascii=False, indent=2) + "\\n", UTF-8, LF), the form
LocaleFiles.install writes.  Every path comes from this script's location or the options.
Exit 0 = written or up to date, 1 = refused or (--check) out of date, 2 = missing input.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

L10N = Path(__file__).resolve().parents[1]
BASE = L10N.parent / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json"
HANGUL_WORD = "한글"


def load_common(l10n: Path):
    """l10n-240 tools/l10n_common.py, loaded by explicit path (works under python -I, no sys.path change)."""
    path = l10n / "tools" / "l10n_common.py"
    if not path.is_file():
        raise SystemExit(f"missing {path.name} under {l10n.name}/tools (pass --l10n)")
    spec = importlib.util.spec_from_file_location("l10n_common", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def serialise(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build(common, base: dict, payload: dict, overrides: dict) -> tuple[dict, list[str]]:
    """The upstream payload and the problems (empty = accepted).  payload is not changed."""
    problems = []
    out = json.loads(json.dumps(payload, ensure_ascii=False))       # deep copy, order kept
    messages = out["messages"]
    for key, row in overrides.items():
        if key not in base or key not in messages:
            problems.append(f"{key}: not in base/pack")
            continue
        if row.get("zh") != base[key]:
            problems.append(f"{key}: the zh-CN text differs from the one the override was made for")
            continue
        try:
            if common.parameter_names(row["ko"]) != common.parameter_names(base[key]):
                problems.append(f"{key}: parameter mismatch")
                continue
        except common.ContractError:
            problems.append(f"{key}: invalid placeholder")
            continue
        if messages[key] != row["was"]:
            problems.append(f"{key}: release-pack text differs from recorded 'was' (stale override)")
            continue
        messages[key] = row["ko"]
    problems += [f"{key}: still contains {HANGUL_WORD}" for key, text in messages.items() if HANGUL_WORD in text]
    problems += [f"pack contract: {p}" for p in common.validate_pack(out, base)]
    return out, problems


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", help="release pack (default <L10N>/packs/ko-KR.json)")
    ap.add_argument("--overrides", help="overrides file (default <L10N>/data/ko_upstream_overrides.json)")
    ap.add_argument("--out", help="output file (default <L10N>/packs/upstream/ko-KR.json)")
    ap.add_argument("--l10n", default=str(L10N), help="the l10n-240 checkout (holds tools/l10n_common.py)")
    ap.add_argument("--base", help="2.4.0 zh-CN.json (default <WORK>/official240/.../locales/zh-CN.json)")
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 when --out is not up to date")
    args = ap.parse_args(argv)
    l10n = Path(args.l10n)
    pack_path = Path(args.pack) if args.pack else l10n / "packs" / "ko-KR.json"
    overrides_path = Path(args.overrides) if args.overrides else l10n / "data" / "ko_upstream_overrides.json"
    out_path = Path(args.out) if args.out else l10n / "packs" / "upstream" / "ko-KR.json"
    base_path = Path(args.base) if args.base else l10n.parent / BASE.relative_to(L10N.parent)
    for label, path in (("pack", pack_path), ("base catalog", base_path), ("overrides", overrides_path)):
        if not path.is_file():
            print(f"REFUSED: {label} {path.name} not found")
            return 2
    common = load_common(l10n)

    raw_base = base_path.read_bytes()
    digest = hashlib.sha256(raw_base).hexdigest()
    if digest != common.CATALOG_SHA256:
        print(f"REFUSED: base catalog {base_path.name} is not the 2.4.0 zh-CN.json (sha256 {digest})")
        return 1
    base = common.decode_json_bytes(raw_base)["messages"]
    raw_pack = pack_path.read_bytes()
    try:
        # read the pack as upstream does (json_store.decode_json): UTF-8 without BOM, no duplicate key, no NaN
        payload = common.decode_json_bytes(raw_pack)
        overrides = json.loads(overrides_path.read_text(encoding="utf-8"))["overrides"]
        if not isinstance(payload["messages"], dict) or not isinstance(overrides, dict):
            raise TypeError("'messages' and 'overrides' must be JSON objects")
    except (ValueError, KeyError, TypeError) as exc:   # ContractError, JSONDecodeError, UnicodeDecodeError, ...
        print(f"REFUSED: pack or overrides file is not readable as upstream JSON ({type(exc).__name__}: {exc})")
        return 1

    out, problems = build(common, base, payload, overrides)
    for p in problems:
        print("REFUSED:", p)
    changed = sum(1 for k in out["messages"] if out["messages"][k] != payload["messages"][k])
    print(f"overrides: {len(overrides)}; lines changed {changed}; refused {len(problems)}")
    print(f"release pack sha256: {hashlib.sha256(raw_pack).hexdigest()}")
    if problems:
        return 1
    data = serialise(out)
    digest = hashlib.sha256(data).hexdigest()
    if args.check:
        current = out_path.read_bytes() if out_path.is_file() else None
        if current != data:
            print(f"--check: {out_path.name} is {'missing' if current is None else 'out of date'} "
                  f"(would write {len(data)} bytes, sha256 {digest})")
            return 1
        print(f"--check: {out_path.name} is up to date ({len(data)} bytes, sha256 {digest})")
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    print(f"wrote {out_path.name} ({len(data)} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
