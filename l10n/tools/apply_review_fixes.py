# -*- coding: utf-8 -*-
"""Apply the reviewer's per-key fixes (data/ko_review_fixes.json) to packs/ko-KR.json.

usage: python -I -B tools/apply_review_fixes.py [--pack packs/ko-KR.json] [--check]

Each fix carries the text it replaces ('was'); a key whose current pack text differs is refused (stale fix),
nothing is written when any key is refused, unknown or would break the named parameters of the 2.4.0 base.
Output keeps the exact upstream payload format (json.dumps(payload, ensure_ascii=False, indent=2) + "\\n",
UTF-8, fields and message order unchanged), i.e. what LocaleFiles.install writes.
Re-running tools/assemble_ko.py rebuilds the pack WITHOUT these fixes; run this tool again afterwards, then
tools/apply_alignment_fixes.py and tools/apply_awakening_fixes.py (rebuild order 1-4).  On the final pack this tool
reports the keys step 4 also changes as stale; work/align/rebuild_check.py replays the four steps.
Exit 0 = applied (or nothing to do), 1 = refused.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from string import Formatter

L10N = Path(__file__).resolve().parents[1]                  # <WORK>/l10n-240
BASE = L10N.parent / "official240" / "app" / "_internal" / "assets" / "locales" / "zh-CN.json"
FIXES = L10N / "data" / "ko_review_fixes.json"


def names(text: str) -> frozenset[str]:
    return frozenset(f for _l, f, _s, _c in Formatter().parse(text) if f is not None)


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", default=str(L10N / "packs" / "ko-KR.json"))
    ap.add_argument("--check", action="store_true", help="report only, do not write")
    args = ap.parse_args(argv)
    pack_path = Path(args.pack)
    payload = json.loads(pack_path.read_text(encoding="utf-8"))
    base = json.loads(BASE.read_text(encoding="utf-8"))["messages"]
    fixes = json.loads(FIXES.read_text(encoding="utf-8"))["fixes"]
    messages = payload["messages"]
    problems, applied, already = [], 0, 0
    for key, row in fixes.items():
        if key not in base or key not in messages:
            problems.append(f"{key}: not in base/pack")
            continue
        if names(row["ko"]) != names(base[key]):
            problems.append(f"{key}: parameter mismatch")
            continue
        if messages[key] == row["ko"]:
            already += 1
            continue
        if messages[key] != row["was"]:
            problems.append(f"{key}: current text differs from recorded 'was' (stale fix)")
            continue
        messages[key] = row["ko"]
        applied += 1
    for p in problems:
        print("REFUSED:", p)
    print(f"fixes: {len(fixes)}; applied {applied}; already applied {already}; refused {len(problems)}")
    if problems:
        return 1
    if applied and not args.check:
        pack_path.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        print(f"wrote {pack_path} ({pack_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
