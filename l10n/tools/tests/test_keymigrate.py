# -*- coding: utf-8 -*-
"""keymigrate: synthetic renames (module move, param rename, swap, duplicates, stale, removed) and real
upstream history (ed805b1 -> 5a9e554 with upstream's own example pack as the old pack)."""
from __future__ import annotations

import json
import unittest

import _support as S

R = S.R
K = S.load_tool("keymigrate")

OLD = {
    "auto.old.mod.save.t1a2b3c4d": "保存成功",
    "common.cancel": "取消",
    "keep.changed": "旧文本",
    "removed.key": "被删除的句子",
    "tpl.old": "已选择 {count} 项，共 {total} 项",
    "dup.one": "确定",
    "dup.two": "确定",
    "auto.panel.alpha.retry.t5e6f7a8b": "重试",
    "auto.panel.beta.retry.t5e6f7a8b": "重试",
    "swap.one": "甲文本",
    "swap.two": "乙文本",
    "untranslated.key": "未翻译",
}
NEW = {
    "auto.new.mod.save.t1a2b3c4d": "保存成功",
    "common.cancel": "取消",
    "keep.changed": "新文本",
    "tpl.new": "已选择 {n} 项，共 {all} 项",
    "dup.one": "确定",
    "dup.two": "确定",
    "dup.three": "确定",
    "auto.panel.alpha.retry2.t5e6f7a8b": "重试",
    "swap.one": "乙文本",
    "swap.two": "甲文本",
    "untranslated.key": "未翻译",
    "brand.new": "全新句子",
    "brand.copy": "取消",
}
PACK = {
    "auto.old.mod.save.t1a2b3c4d": "저장 성공",
    "common.cancel": "취소",
    "keep.changed": "옛 텍스트",
    "removed.key": "삭제된 문장",
    "tpl.old": "{total}개 중 {count}개 선택됨",
    "dup.one": "확인",
    "dup.two": "확정",
    "auto.panel.alpha.retry.t5e6f7a8b": "다시 시도",
    "auto.panel.beta.retry.t5e6f7a8b": "재시도",
    "swap.one": "갑 텍스트",
    "swap.two": "을 텍스트",
    "bogus.key": "없는 키",
}


def catalog(messages):
    return dict(format_version=1, catalog_id="nte-ui", locale="zh-CN", display_name="简体中文", messages=messages)


class SyntheticMigrationTests(unittest.TestCase):
    def setUp(self):
        self.ctx = S.TempDir("keymig_")
        self.tmp = self.ctx.__enter__()
        self.addCleanup(self.ctx.__exit__, None, None, None)
        self.old = S.write_json(self.tmp / "old_zh.json", catalog(OLD))
        self.new = S.write_json(self.tmp / "new_zh.json", catalog(NEW))
        self.pack = S.write_json(self.tmp / "old_pack.json", S.pack(PACK))

    def migrate(self, *extra):
        out = self.tmp / "ko-KR.json"
        report = self.tmp / "report.json"
        proc = S.run_tool("keymigrate", self.old, self.new, self.pack, out, "--report", report, *extra)
        data = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
        rep = json.loads(report.read_text(encoding="utf-8")) if report.exists() else None
        return proc, data, rep

    def test_default_migration(self):
        proc, data, rep = self.migrate()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(data["messages"], {
            "auto.new.mod.save.t1a2b3c4d": "저장 성공",
            "common.cancel": "취소",
            "tpl.new": "{all}개 중 {n}개 선택됨",
            "dup.one": "확인",
            "dup.two": "확정",
            "auto.panel.alpha.retry2.t5e6f7a8b": "다시 시도",
            "swap.one": "을 텍스트",
            "swap.two": "갑 텍스트",
            "brand.copy": "취소",
        })
        self.assertEqual(list(data["messages"]), [k for k in NEW if k in data["messages"]])   # new catalog order
        self.assertEqual({k: data[k] for k in ("format_version", "catalog_id", "locale", "display_name")},
                         {"format_version": 1, "catalog_id": "nte-ui", "locale": "ko-KR", "display_name": "한국어"})
        self.assertEqual([e["new_key"] for e in rep["rekeyed"]], ["auto.new.mod.save.t1a2b3c4d"])
        self.assertEqual([e["new_key"] for e in rep["params_renamed"]], ["tpl.new"])
        self.assertEqual({e["new_key"] for e in rep["copied"]}, {"swap.one", "swap.two", "brand.copy"})
        ambiguous = {e["new_key"]: e["resolution"] for e in rep["ambiguous"]}
        self.assertTrue(ambiguous["dup.three"].startswith("skipped (tie"))
        self.assertIn("auto.panel.alpha.retry.t5e6f7a8b", ambiguous["auto.panel.alpha.retry2.t5e6f7a8b"])
        stale = {e["key"]: e for e in rep["stale"]}
        self.assertEqual(set(stale), {"keep.changed", "swap.one", "swap.two"})
        self.assertFalse(stale["keep.changed"]["kept"])
        self.assertIn("replaced_by", stale["swap.one"])
        dropped = {e["old_key"]: e["reason"] for e in rep["dropped"]}
        self.assertEqual(set(dropped), {"removed.key", "bogus.key"})
        self.assertIn("no longer exists", dropped["removed.key"])
        self.assertTrue(rep["output_validation"]["accepted"])
        self.assertEqual(data, json.loads(R.serialize_pack(data)))
        self.assertEqual((self.tmp / "ko-KR.json").read_bytes(), R.serialize_pack(data))   # upstream's serialisation

    def test_options(self):
        _p, data, rep = self.migrate("--keep-stale")
        self.assertEqual(data["messages"]["keep.changed"], "옛 텍스트")
        _p, data, rep = self.migrate("--ambiguous", "skip")
        self.assertNotIn("auto.panel.alpha.retry2.t5e6f7a8b", data["messages"])
        _p, data, rep = self.migrate("--no-copy")
        for key in ("brand.copy", "swap.one", "swap.two", "dup.three"):
            self.assertNotIn(key, data["messages"])
        self.assertIn("auto.new.mod.save.t1a2b3c4d", data["messages"])
        _p, data, rep = self.migrate("--no-param-rename")
        self.assertNotIn("tpl.new", data["messages"])
        proc, _d, _r = self.migrate("--fail-on-loss")
        self.assertEqual(proc.returncode, 3)

    def test_refuses_to_overwrite_inputs_and_bad_inputs(self):
        proc = S.run_tool("keymigrate", self.old, self.new, self.pack, self.pack)
        self.assertEqual(proc.returncode, 2)
        broken = self.tmp / "broken.json"
        broken.write_text("{", encoding="utf-8")
        proc = S.run_tool("keymigrate", self.old, self.new, broken, self.tmp / "x.json")
        self.assertEqual(proc.returncode, 2)

    def test_helpers(self):
        self.assertEqual(K.shape("第 {a} 层与第 {b} 层，{a}"), ("第 {#0} 层与第 {#1} 层，{#0}", ["a", "b"]))
        self.assertEqual(K.rename_fields("{{x}} {a}/{b}", {"a": "n", "b": "m"}), "{{x}} {n}/{m}")
        self.assertGreater(K.key_similarity("auto.x.f.t1", "auto.y.f.t1"), K.key_similarity("auto.x.f.t1", "auto.y.g.t1"))


class RealHistoryTests(unittest.TestCase):
    def test_ed805b1_to_2_4_0_with_upstream_example_pack(self):
        old_zh = S.history_file("ed805b1", "assets/locales/zh-CN.json")
        new_zh = S.history_file(S.UPSTREAM_COMMIT, "assets/locales/zh-CN.json")
        old_qps = S.history_file("ed805b1", "docs/examples/locales/qps-ploc.json")
        new_qps = json.loads(S.example_pack().read_text(encoding="utf-8"))["messages"]
        self.assertEqual(S.sha256(new_zh), S.BASE_SHA256)
        with S.TempDir("history_") as tmp:
            out = tmp / "qps-ploc.json"
            report = tmp / "report.json"
            proc = S.run_tool("keymigrate", old_zh, new_zh, old_qps, out, "--report", report)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            migrated = json.loads(out.read_text(encoding="utf-8"))["messages"]
            rep = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(rep["counts"]["kept_count"], 10932)
        self.assertEqual([e["old_key"] for e in rep["dropped"]],
                         ["auto.features.inventory.warehouse.controller.on_warehouse_state_applied.fed9c6854"])
        self.assertEqual({k: new_qps[k] for k in migrated}, migrated)          # upstream kept the same values
        self.assertEqual(sorted(set(new_qps) - set(migrated)), sorted([
            "allocation.damage.detail.coverage_terms", "distribution.upgrade.disk_space",
            "inventory.recommendation_profiles.issue.constraints_unavailable",
            "warehouse.management.confirm_save_without_counts", "warehouse.management.discard_protected",
            "warehouse.management.result.confirmed_counts", "warehouse.management.result.submitted_counts"]))
        self.assertTrue(rep["output_validation"]["accepted"])

    def test_b6c776e_to_ed805b1_reports_changed_texts(self):
        old_zh = S.history_file("b6c776e", "assets/locales/zh-CN.json")
        new_zh = S.history_file("ed805b1", "assets/locales/zh-CN.json")
        old_qps = S.history_file("b6c776e", "docs/examples/locales/qps-ploc.json")
        with S.TempDir("history_") as tmp:
            report = tmp / "report.json"
            proc = S.run_tool("keymigrate", old_zh, new_zh, old_qps, tmp / "qps-ploc.json", "--report", report)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            rep = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(sorted(e["key"] for e in rep["stale"]), [
                "rewind.dual.no_shared", "rewind.storage.rewind_source_changed", "startup.privilege.still_low",
                "ui.toolbox.init.prerequisite"])
            proc = S.run_tool("keymigrate", old_zh, new_zh, old_qps, tmp / "qps-ploc.json", "--keep-stale",
                              "--report", report)
            migrated = json.loads((tmp / "qps-ploc.json").read_text(encoding="utf-8"))["messages"]
            self.assertIn("startup.privilege.still_low", migrated)


if __name__ == "__main__":
    unittest.main()
