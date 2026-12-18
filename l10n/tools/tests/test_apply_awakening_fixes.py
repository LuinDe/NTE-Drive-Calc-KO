# -*- coding: utf-8 -*-
"""tools/apply_awakening_fixes.py: rebuild step 4 (data/ko_awakening_fixes.json), run on temporary copies of the pack.

* from the step-3 text of every fixed key ('was') it writes exactly packs/ko-KR.json, in upstream's serialisation;
  on packs/ko-KR.json itself it applies nothing (idempotent), and --check writes nothing;
* a stale fix ('was' differs from the pack), a pack upstream could not read (BOM, duplicate key) and a missing pack
  are refused, and the file is left as it was.
"""
from __future__ import annotations

import json
import unittest

import _support as S

PACK = S.L10N_ROOT / "packs" / "ko-KR.json"
FIXES = S.L10N_ROOT / "data" / "ko_awakening_fixes.json"
KEY = "teams.graduation.kind.awakening"         # 觉醒 = 각성, one of the fixes


def step3_payload() -> dict:
    """packs/ko-KR.json with every step-4 key back at the text rebuild step 3 leaves ('was')."""
    payload = json.loads(PACK.read_text(encoding="utf-8"))
    for key, row in json.loads(FIXES.read_text(encoding="utf-8"))["fixes"].items():
        payload["messages"][key] = row["was"]
    return payload


def dump(payload: dict) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


class ApplyAwakeningFixesTests(unittest.TestCase):
    def run_on(self, data: bytes, *args: str):
        with S.TempDir("awakening_") as tmp:
            target = tmp / "ko-KR.json"
            target.write_bytes(data)
            result = S.run_tool("apply_awakening_fixes", "--pack", target, *args)
            return result, target.read_bytes()

    def test_step4_turns_the_step3_texts_into_the_pack(self):
        fixes = json.loads(FIXES.read_text(encoding="utf-8"))["fixes"]
        self.assertEqual(len(fixes), 289)
        self.assertEqual(fixes[KEY]["ko"], "각성")
        result, written = self.run_on(dump(step3_payload()))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("applied 289; already applied 0; refused 0", result.stdout)
        self.assertEqual(written, PACK.read_bytes())

    def test_idempotent_and_check_writes_nothing(self):
        result, written = self.run_on(PACK.read_bytes())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("applied 0; already applied 289; refused 0", result.stdout)
        self.assertEqual(written, PACK.read_bytes())
        before = dump(step3_payload())
        result, written = self.run_on(before, "--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("applied 289", result.stdout)
        self.assertEqual(written, before)

    def test_refusals_leave_the_pack_as_it_was(self):
        stale = step3_payload()
        stale["messages"][KEY] = "다른 텍스트"
        good = dump(step3_payload())
        duplicate = good.replace(b'"messages": {', b'"messages": {\n    "' + KEY.encode() + b'": "x",', 1)
        self.assertNotEqual(duplicate, good)
        for label, data in {"stale was": dump(stale), "BOM": b"\xef\xbb\xbf" + good, "duplicate key": duplicate}.items():
            with self.subTest(case=label):
                result, written = self.run_on(data)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("REFUSED", result.stdout)
                self.assertEqual(written, data)
        with S.TempDir("awakening_") as tmp:
            result = S.run_tool("apply_awakening_fixes", "--pack", tmp / "missing.json")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
