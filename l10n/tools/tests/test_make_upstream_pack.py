# -*- coding: utf-8 -*-
"""tools/make_upstream_pack.py: the upstream contribution copy packs/upstream/ko-KR.json.

* packs/upstream/ko-KR.json is up to date (--check), differs from packs/ko-KR.json only in the override lines (each
  holds its 'ko'), keeps the header and the message order, holds no 한글, and upstream's own LocaleFiles installs and
  loads it (oracle);
* a stale override, a 'ko' that drops a named parameter and an output that would still promise 한글 are refused, and
  nothing is written.
"""
from __future__ import annotations

import json
import unittest

import _support as S

PACK = S.L10N_ROOT / "packs" / "ko-KR.json"
OUT = S.L10N_ROOT / "packs" / "upstream" / "ko-KR.json"
OVERRIDES = S.L10N_ROOT / "data" / "ko_upstream_overrides.json"
PARAM_KEY = "settings.language.saved"          # 已确认语言：{language}。下次启动生效。


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class UpstreamCopyTest(unittest.TestCase):
    def test_up_to_date(self):
        result = S.run_tool("make_upstream_pack", "--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_only_override_lines_differ(self):
        release, upstream, overrides = load(PACK), load(OUT), load(OVERRIDES)["overrides"]
        self.assertEqual({k: v for k, v in release.items() if k != "messages"},
                         {k: v for k, v in upstream.items() if k != "messages"})
        self.assertEqual(list(release["messages"]), list(upstream["messages"]))
        changed = {k for k, v in upstream["messages"].items() if v != release["messages"][k]}
        self.assertEqual(changed, set(overrides))
        for key, row in overrides.items():
            self.assertEqual(upstream["messages"][key], row["ko"], key)
            self.assertEqual(release["messages"][key], row["was"], key)

    def test_no_hangul_promise(self):
        self.assertEqual([k for k, v in load(OUT)["messages"].items() if "한글" in v], [])

    def test_upstream_locale_files_accept_it(self):
        if S.oracle() is None:
            self.skipTest("upstream 5a9e554 checkout not available")
        self.assertEqual(S.oracle_outcome(OUT), {"install": None, "load": None})


class RefusalTest(unittest.TestCase):
    def run_case(self, tmp, payload=None, overrides=None):
        pack_path = S.write_json(tmp / "ko-KR.json", payload if payload is not None else load(PACK))
        over_path = S.write_json(tmp / "overrides.json", overrides if overrides is not None else load(OVERRIDES))
        out_path = tmp / "out" / "ko-KR.json"
        result = S.run_tool("make_upstream_pack", "--pack", pack_path, "--overrides", over_path, "--out", out_path)
        return result, out_path

    def test_stale_override(self):
        with S.TempDir("upstream_stale_") as tmp:
            payload = load(PACK)
            payload["messages"]["matching.search"] = "캐릭터 검색"
            result, out_path = self.run_case(tmp, payload=payload)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("stale override", result.stdout)
            self.assertFalse(out_path.exists())

    def test_parameter_mismatch(self):
        with S.TempDir("upstream_param_") as tmp:
            payload, record = load(PACK), load(OVERRIDES)
            record["overrides"][PARAM_KEY] = {"zh": S.base().messages[PARAM_KEY], "was": payload["messages"][PARAM_KEY],
                                              "ko": "언어 선택을 확인했습니다.", "reason": "test"}
            result, out_path = self.run_case(tmp, payload=payload, overrides=record)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("parameter mismatch", result.stdout)
            self.assertFalse(out_path.exists())

    def test_hangul_promise_left(self):
        with S.TempDir("upstream_hangul_") as tmp:
            record = load(OVERRIDES)
            del record["overrides"]["ui.toolbox.build.search"]
            result, out_path = self.run_case(tmp, overrides=record)
            self.assertEqual(result.returncode, 1, result.stdout)
            self.assertIn("ui.toolbox.build.search: still contains 한글", result.stdout)
            self.assertFalse(out_path.exists())


if __name__ == "__main__":
    unittest.main()
