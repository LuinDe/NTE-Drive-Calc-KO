# -*- coding: utf-8 -*-
"""lint_pack: every check fires on a crafted entry and stays quiet on a clean one; projection replica
reproduces upstream tests/localization/test_display_projection.py expectations; glossary/allowlist loaders."""
from __future__ import annotations

import json
import sqlite3
import unittest
from collections import defaultdict
from pathlib import Path

import _support as S

R = S.R
L = S.load_tool("lint_pack")


def find(pred):
    base = S.base()
    return next(k for k in sorted(base.messages) if pred(k, base.messages[k], base.parameters[k]))


BASE = S.base()
K0 = find(lambda k, t, p: k.startswith("common.") and not p and "\n" not in t and len(t) <= 4)
KP = "settings.language.saved"
K_LEAD = "teams.report.manual.seconds"                         # ' 秒'
K_TRAIL = "ui.battle_report.set_hit.expression_3"              # '伤害 = '
K_SLASH = "ui.battle_report.set_analysis.subtitles_dps_3"      # '...伤害 / '
K_DOT = "selector.slot_accessible"                             # '{role} · {slot}'
K_COLON = "matching.combination_status"                        # '{suit}：{state}'
K_LABEL = "ui.settings.show_stage.reason"                      # '原因：'
K_GLUED = "auto.features.battle_report.analysis.target_vitals.render.fac5d68f3"
K_EDGE_TPL = "ui.official_role.show_skill_detail.summary_2"    # ' + 觉醒 {delta} = 生效等级 {effective_level}'
K_GAME = "teams.report.scope.first"                            # '上半场'
K_NL = find(lambda k, t, p: not p and t.count("\n") == 1 and not t.startswith("\n") and not t.endswith("\n"))
K_ELLIPSIS = find(lambda k, t, p: not p and chr(0x2026) in t and "\n" not in t)
K_STOP = find(lambda k, t, p: not p and t.endswith(chr(0x3002)) and "\n" not in t and len(t) < 40)
K_CRIT = find(lambda k, t, p: not p and "暴击" in t and "\n" not in t and len(t) < 30)
K_TOPPLE = find(lambda k, t, p: not p and "倾陷" in t and "\n" not in t and len(t) < 30)
K_MULTI_TPL = find(lambda k, t, p: p and "\n" in t)


def duplicate_group():
    groups = defaultdict(list)
    for key, text in BASE.messages.items():
        if not BASE.parameters[key] and text.strip():
            groups[text].append(key)
    index = R.literal_keys(BASE)
    text, keys = next((t, ks) for t, ks in sorted(groups.items()) if len(ks) == 2 and "\n" not in t)
    winner = index[text]
    loser = next(k for k in keys if k != winner)
    return text, winner, loser


def lint(messages, **kw):
    linter = L.Linter(BASE, messages, **kw)
    for key, value in messages.items():
        linter.lint_entry(key, BASE.messages[key], value)
    linter.lint_projection(list(messages))
    return linter.findings


def checks(findings, key=None):
    return {(f.severity, f.check) for f in findings if key is None or f.key == key}


class EntryCheckTests(unittest.TestCase):
    def assertFires(self, key, value, check, severity="W", **kw):
        found = checks(lint({key: value}, **kw), key)
        self.assertIn((severity, check), found, f"{key}={value!r} -> {found}")

    def assertQuiet(self, key, value, check, **kw):
        found = {c for _s, c in checks(lint({key: value}, **kw), key)}
        self.assertNotIn(check, found, f"{key}={value!r} -> {found}")

    def test_han_leftover_and_allowlist(self):
        zh = BASE.messages[K0]
        self.assertFires(K0, "취소 " + zh, "han.leftover")
        self.assertQuiet(K0, "취소 " + zh, "han.leftover", allow=[L.Allow(zh)])
        self.assertQuiet(K0, "취소 " + zh, "han.leftover", allow=[L.Allow(zh, K0)])
        self.assertFires(K0, "취소 " + zh, "han.leftover", allow=[L.Allow(zh, "other.*")])
        self.assertQuiet(K0, "취소", "han.leftover")

    def test_untranslated_and_empty(self):
        self.assertFires(K0, BASE.messages[K0], "translation.untranslated", "I")
        self.assertQuiet(K0, BASE.messages[K0], "han.leftover")
        self.assertFires(K0, "", "translation.empty")
        self.assertFires(K0, "   ", "translation.empty")

    def test_scripts(self):
        self.assertFires(K0, "キャンセル", "script.kana")
        self.assertFires(K0, "취소ㅋ", "script.jamo", "I")
        self.assertQuiet(K0, "취소", "script.kana")

    def test_glossary_drift_and_avoid(self):
        crit = [L.Term("暴击", ("치명타",))]
        self.assertFires(K_CRIT, "크리티컬", "glossary.drift", terms=crit)
        self.assertQuiet(K_CRIT, "치명타를 계산", "glossary.drift", terms=crit)
        longest = [L.Term("暴击", ("치명타",)), L.Term(BASE.messages[K_CRIT], ("전체 문장",))]
        found = lint({K_CRIT: "전체 문장"}, terms=longest)
        self.assertEqual([f.check for f in found if f.check == "glossary.drift"], [])   # leftmost-longest wins
        topple = [L.Term("倾陷", ("붕괴",), avoid=("경도",))]
        self.assertFires(K_TOPPLE, "경도 붕괴", "glossary.avoid", terms=topple)
        self.assertFires(K_TOPPLE, "경도", "glossary.drift", terms=topple)
        keep = [L.Term("倾陷", ("倾陷",), keep_zh=True)]
        self.assertQuiet(K_TOPPLE, "倾陷 상태", "han.leftover", terms=keep)
        self.assertQuiet(K_TOPPLE, "倾陷 상태", "glossary.drift", terms=keep)

    def test_edge_whitespace_and_line_breaks(self):
        self.assertFires(K_LEAD, "초", "whitespace.leading")
        self.assertQuiet(K_LEAD, " 초", "whitespace.leading")
        self.assertFires(K_TRAIL, "피해 =", "whitespace.trailing")
        self.assertQuiet(K_TRAIL, "피해 = ", "whitespace.trailing")
        self.assertFires(K_LABEL, "원인: ", "whitespace.trailing", "I")        # '：' -> ': ' compensation
        self.assertQuiet(K_LABEL, "원인:", "whitespace.trailing")
        self.assertFires(K_NL, "한 줄", "linebreaks.count")
        self.assertQuiet(K_NL, "첫 줄\n둘째 줄", "linebreaks.count")

    def test_joins(self):
        self.assertFires(K_DOT, "{role}·{slot}", "join.separator")
        self.assertFires(K_DOT, "{role}{slot}", "join.separator")
        self.assertQuiet(K_DOT, "{role} · {slot}", "join.separator")
        self.assertQuiet(K_DOT, "{slot}의 {role}", "join.separator")           # reworded: not a pure separator
        self.assertQuiet(K_COLON, "{suit}: {state}", "join.separator")
        self.assertFires(K_COLON, "{suit}:{state}", "join.separator")
        self.assertFires(K_COLON, "{suit}:{state}", "space.after_punct")
        self.assertFires(K_SLASH, "기록된 피해", "join.edge")
        self.assertQuiet(K_SLASH, "기록된 피해 / ", "join.edge")
        self.assertFires(K_GLUED, "귀속{attribution_confidence} / 정산{calculation_confidence}", "join.hangul_glued", "I")
        self.assertQuiet(K_GLUED, "귀속 {attribution_confidence} / 정산 {calculation_confidence}", "join.hangul_glued")

    def test_spacing(self):
        self.assertFires(K0, "취  소", "space.double")
        self.assertFires(K_LABEL, "원인 :", "space.before_punct")
        self.assertFires(K0, "( 취소)", "space.before_punct")
        self.assertQuiet(K0, "취소 (확인)", "space.before_punct")
        self.assertFires(K0, "취소,확인", "space.after_punct")
        self.assertQuiet(K0, "1,000", "space.after_punct")
        self.assertQuiet(K0, "https://example.invalid/a,b", "space.after_punct")

    def test_punctuation(self):
        self.assertFires(K0, "취소" + chr(0xFF01), "punct.fullwidth")
        self.assertQuiet(K0, "취소!", "punct.fullwidth")
        self.assertQuiet(K0, chr(0x300C) + "취소" + chr(0x300D), "punct.fullwidth")      # 「」 kept by style
        self.assertQuiet(K0, "취소 " + BASE.messages[K_CRIT] + chr(0xFF0C), "punct.fullwidth")  # kept Chinese run
        self.assertFires(K0, "취소" + chr(0xFF08) + "확인)", "punct.pairs")
        self.assertFires(K0, "취소(확인", "punct.pairs")
        self.assertQuiet(K0, "취소(확인)", "punct.pairs")
        self.assertFires(K_ELLIPSIS, "계속...", "punct.ellipsis", "I")
        self.assertFires(K_STOP, "완료되었습니다", "punct.sentence_end", "I")
        self.assertQuiet(K_STOP, "완료되었습니다.", "punct.sentence_end")

    def test_misc(self):
        self.assertFires(K0, "<b>취소</b>", "markup.html")
        self.assertFires(K0, "취소&nbsp;", "markup.html")
        self.assertFires(K0, "취소\\n확인", "escape.literal")
        self.assertFires(K0, "취" + chr(0x200B) + "소", "chars.invisible")
        self.assertFires(K0, "취소\t확인", "chars.invisible")
        self.assertFires(KP, "{language:} 저장됨", "placeholder.empty_spec", "I")
        self.assertFires(K0, "이 작업을 지금 바로 취소하고 이전 화면으로 돌아가기", "length.ratio", "I")
        self.assertQuiet(K0, "취소", "length.ratio")

    def test_only_and_skip_filters(self):
        found = lint({K0: "<b>취소</b>" + chr(0xFF01)}, only=["markup"])
        self.assertEqual({f.check for f in found}, {"markup.html"})
        found = lint({K0: "<b>취소</b>" + chr(0xFF01)}, skip=["markup", "projection"])
        self.assertNotIn("markup.html", {f.check for f in found})


class ProjectionLintTests(unittest.TestCase):
    def test_template_limitations_are_reported(self):
        self.assertIn("projection.template_short_literal", {c for _s, c in checks(lint({K_COLON: "{suit}: {state}"}))})
        self.assertIn("projection.template_edge_whitespace",
                      {c for _s, c in checks(lint({K_EDGE_TPL: " + 각성 {delta} = 적용 레벨 {effective_level}"}))})
        tpl = BASE.messages[K_MULTI_TPL]
        value = tpl.replace("\n", "\n")
        self.assertIn("projection.template_multiline", {c for _s, c in checks(lint({K_MULTI_TPL: value}))})

    def test_game_name_exclusion(self):
        excluded = frozenset({BASE.messages[K_GAME]})
        self.assertIn("projection.game_name_excluded", {c for _s, c in checks(lint({K_GAME: "전반"}, excluded=excluded))})
        self.assertNotIn("projection.game_name_excluded", {c for _s, c in checks(lint({K_GAME: "전반"}))})

    def test_shadowed_duplicates(self):
        text, winner, loser = duplicate_group()
        found = [f for f in lint({loser: "번역"}) if f.check == "projection.shadowed"]
        self.assertEqual(len(found), 1)
        self.assertIn("stays Chinese", found[0].message)
        found = [f for f in lint({loser: "번역", winner: "다른 번역"}) if f.check == "projection.shadowed"]
        self.assertEqual(len(found), 1)
        self.assertIn("다른 번역", found[0].message)
        self.assertEqual([f for f in lint({loser: "같은", winner: "같은"}) if f.check == "projection.shadowed"], [])

    def test_reprojection(self):
        other = find(lambda k, t, p: not p and k != K0 and "\n" not in t and t.strip() == t and len(t) > 3
                     and k.startswith("common."))
        found = lint({K0: BASE.messages[other], other: "다른 키"})      # K0 shown -> re-projected to other's text
        self.assertIn("projection.reprojects", {f.check for f in found if f.key == K0})
        self.assertNotIn("projection.reprojects", {f.check for f in lint({K0: BASE.messages[other]})})  # same text
        self.assertNotIn("projection.reprojects", {f.check for f in lint({K0: "취소"})})

    def test_usage_raises_severity(self):
        usage = R.SourceUsage(literals={}, none_catalog={K_COLON: {"src/x.py"}})
        found = lint({K_COLON: "{suit}: {state}"}, usage=usage)
        self.assertIn(("W", "projection.template_short_literal"), checks(found))
        found = lint({K_COLON: "{suit}: {state}"}, usage=R.SourceUsage(literals={K_COLON: {"src/x.py"}}, none_catalog={}))
        self.assertIn(("I", "projection.template_short_literal"), checks(found))


class ProjectionReplicaTests(unittest.TestCase):
    """Mirrors upstream tests/localization/test_display_projection.py + test_analysis_core_texts.py (5a9e554)."""

    @classmethod
    def setUpClass(cls):
        example = json.loads(S.example_pack().read_text(encoding="utf-8"))
        cls.qps = example["messages"]
        cls.projector = R.Projector(BASE, cls.qps)
        cls.registered = next(t for k, t in sorted(BASE.messages.items())
                              if k.startswith("common.") and not BASE.parameters[k] and "\n" not in t)

    def test_registered_whole_text_is_projected(self):
        key = R.literal_keys(BASE)[self.registered]
        self.assertNotEqual(self.projector.project(self.registered), self.registered)
        self.assertEqual(self.projector.project(self.registered), self.qps[key])

    def test_unregistered_and_partial_text_is_untouched(self):
        for value in ("未登记的诊断原文 #42", f"前缀{self.registered}", "HTGame.exe"):
            self.assertEqual(self.projector.project(value), value)

    def test_multiline_projects_registered_lines_only(self):
        value = f"{self.registered}\n未登记行"
        self.assertEqual(self.projector.project(value), f"{self.projector.project(self.registered)}\n未登记行")

    def test_chinese_catalog_disables_projection(self):
        self.assertEqual(R.Projector(BASE, None).project(self.registered), self.registered)

    def test_official_game_names_are_never_projected(self):
        projector = R.Projector(BASE, self.qps, frozenset({self.registered}))
        self.assertEqual(projector.project(self.registered), self.registered)

    def _template_key(self):
        return next(k for k, t in sorted(BASE.messages.items())
                    if len(BASE.parameters[k]) == 1 and "\n" not in t
                    and sum("一" <= ch <= "鿿" for ch in t.replace("{", "").replace("}", "")) >= 4)

    def test_parameterized_template_line_is_projected_with_captured_value(self):
        key = self._template_key()
        (name,) = tuple(BASE.parameters[key])
        rendered = BASE.render(key, {name: "42"})
        self.assertEqual(self.projector.project(rendered), self.qps[key].format_map({name: "42"}))

    def test_template_requires_whole_line_match(self):
        key = self._template_key()
        (name,) = tuple(BASE.parameters[key])
        rendered = BASE.render(key, {name: "42"})
        self.assertEqual(self.projector.project(f"前缀{rendered}"), f"前缀{rendered}")

    def test_short_literal_templates_do_not_match(self):
        self.assertEqual(self.projector.project("甲：乙"), "甲：乙")

    def test_analysis_core_template_is_projected(self):
        key = next(k for k in sorted(BASE.messages) if k.startswith("analysis_core.template.")
                   and len(BASE.parameters[k]) == 1)
        (name,) = tuple(BASE.parameters[key])
        self.assertEqual(self.projector.project(BASE.render(key, {name: "12.5"})), self.qps[key].format_map({name: "12.5"}))

    def test_literal_index_order(self):
        index = R.literal_keys(BASE)
        groups = defaultdict(list)
        for key, text in BASE.messages.items():
            if not BASE.parameters[key] and text.strip():
                groups[text.format_map({})].append(key)      # the index holds rendered text ({{ -> {)
        for text, keys in groups.items():
            expected = sorted(keys, key=lambda k: (not k.startswith("common."), len(k), k))[0]
            self.assertEqual(index[text], expected)

    def test_template_compile_rules(self):
        templates = {t.key for t in R.compile_templates(BASE)}
        self.assertNotIn(K_COLON, templates)            # < 2 CJK literal
        self.assertNotIn(K_MULTI_TPL, templates)        # line break
        self.assertIn(K_EDGE_TPL, templates)            # compiled, but can never match (stripped value)
        rendered = BASE.render(K_EDGE_TPL, {"delta": "1", "effective_level": "2"})
        self.assertEqual(self.projector.project(rendered), rendered.replace(rendered.strip(), rendered.strip()))
        lengths = [t.length for t in R.compile_templates(BASE)]
        self.assertEqual(lengths, sorted(lengths, reverse=True))


class LoaderTests(unittest.TestCase):
    def test_glossary_shapes(self):
        shapes = [
            {"暴击": "치명타"},
            {"暴击": ["치명타", "크리"]},
            {"暴击": {"ko": "치명타", "variants": ["크리"], "avoid": ["크리티컬"]}},
            [{"zh": "暴击", "ko": "치명타"}],
            {"version": 1, "terms": [{"source": "暴击", "target": "치명타"}]},
            {"stats": {"暴击": "치명타"}, "_meta": {"note": "x"}},
            {"characters": [{"id": 1003, "zh_CN": "暴击", "ko_KR": "치명타"}]},
        ]
        with S.TempDir("glossary_") as tmp:
            for i, data in enumerate(shapes):
                path = tmp / f"g{i}.json"
                S.write_json(path, data)
                terms = L.load_glossary(path)
                self.assertEqual([t.zh for t in terms], ["暴击"], data)
                self.assertEqual(terms[0].ko[0], "치명타", data)
            path = tmp / "keep.json"
            S.write_json(path, [{"zh": "蚀心", "ko": None, "policy": "keep_zh"}, {"zh": "鸩火", "ko": "鸩火"}])
            self.assertTrue(all(t.keep_zh for t in L.load_glossary(path)))
            path = tmp / "bad.json"
            S.write_json(path, {"version": 1})
            with self.assertRaises(L.GlossaryError):
                L.load_glossary(path)

    def test_nte_glossary_format_semantics(self):
        """Shape written by the sibling build_glossary.py (format nte-l10n-glossary/1): terms{zh: {ko, status,
        check, rejected}}; check=false -> informational drift; rejected -> avoid; kept-chinese -> Han allowed."""
        data = {"meta": {"format": "nte-l10n-glossary/1", "fields": {"ko": "term to use"}},
                "terms": {"倾陷": {"ko": "붕괴", "status": "baseline", "check": True, "rejected": ["브레이크"]},
                          "等级突破": {"ko": "레벨 돌파", "status": "official", "check": True, "rejected": ["돌파"]},
                          "暴击": {"ko": "치명타", "status": "official", "check": False},
                          "蚀心": {"ko": "蚀心", "status": "kept-chinese", "check": False}},
                "resolutions": [{"zh": "倾陷", "chosen": "붕괴"}]}
        with S.TempDir("nteglossary_") as tmp:
            terms = {t.zh: t for t in L.load_glossary(S.write_json(tmp / "glossary_240.json", data))}
        self.assertEqual(set(terms), {"倾陷", "等级突破", "暴击", "蚀心"})
        self.assertEqual(terms["倾陷"].avoid, ("브레이크",))
        self.assertTrue(terms["蚀心"].keep_zh)
        self.assertIs(terms["暴击"].enforce, False)
        found = checks(lint({K_TOPPLE: "브레이크"}, terms=list(terms.values())), K_TOPPLE)
        self.assertTrue({("W", "glossary.drift"), ("W", "glossary.avoid")} <= found, found)
        self.assertIn(("I", "glossary.drift"), checks(lint({K_CRIT: "크리"}, terms=list(terms.values())), K_CRIT))
        # a rejected variant inside the chosen wording: 等级突破 (level breakthrough) = 레벨 돌파 (nanoka), never bare 돌파
        k_break = find(lambda k, t, p: not p and "等级突破" in t and "\n" not in t)
        ok = checks(lint({k_break: "레벨 돌파 완료"}, terms=list(terms.values())), k_break)
        self.assertNotIn(("W", "glossary.avoid"), ok)            # rejected '돌파' is part of the chosen '레벨 돌파'
        bad = checks(lint({k_break: "돌파 완료"}, terms=list(terms.values())), k_break)
        self.assertIn(("W", "glossary.avoid"), bad)

    def test_allowlist_formats(self):
        with S.TempDir("allow_") as tmp:
            txt = tmp / "allow.txt"
            txt.write_text("# comment\n蚀心\n鸩火\tstatic_catalog.*\n\n", encoding="utf-8")
            items = L.load_allowlist(txt)
            self.assertEqual([(a.term, a.key_glob) for a in items], [("蚀心", "*"), ("鸩火", "static_catalog.*")])
            js = tmp / "allow.json"
            S.write_json(js, ["蚀心", {"term": "鸩火", "keys": "battle_report.*"}])
            self.assertEqual([(a.term, a.key_glob) for a in L.load_allowlist(js)],
                             [("蚀心", "*"), ("鸩火", "battle_report.*")])

    def test_official_game_names_replica(self):
        with S.TempDir("gamedb_") as tmp:
            db = tmp / "g.sqlite3"
            con = sqlite3.connect(db)
            con.execute('create table "chars" (id integer, name_zh text, skill_name text, title text, note text)')
            con.execute("insert into chars values (1, ' 上半场 ', '技能', '称号', '备注')")
            con.execute("insert into chars values (2, '', NULL, x'e7a7b0', '其他')")   # blob: not a str
            con.commit()
            con.close()
            self.assertEqual(R.official_game_names(db), frozenset({"上半场", "技能", "称号"}))
            self.assertEqual(R.official_game_names(tmp / "missing.sqlite3"), frozenset())


class CliTests(unittest.TestCase):
    def test_cli_report_and_fail_on(self):
        with S.TempDir("lintcli_") as tmp:
            pack = S.write_json(tmp / "ko-KR.json", S.pack({K0: "취소 " + BASE.messages[K0], K_DOT: "{role}·{slot}"}))
            glossary = S.write_json(tmp / "glossary_240.json", {"暴击": "치명타"})
            report = tmp / "lint.json"
            proc = S.run_tool("lint_pack", pack, S.OFFICIAL_BASE, glossary, "--json", report, "--no-defaults")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("han.leftover", proc.stdout)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["linted"], 2)
            self.assertIn("join.separator", {f["check"] for f in data["findings"]})
            proc = S.run_tool("lint_pack", pack, S.OFFICIAL_BASE, "--no-defaults", "--fail-on", "warning")
            self.assertEqual(proc.returncode, 1, proc.stdout)
            clean = S.write_json(tmp / "clean.json", S.pack({K_DOT: "{role} · {slot}"}))
            proc = S.run_tool("lint_pack", clean, S.OFFICIAL_BASE, "--no-defaults", "--fail-on", "warning")
            self.assertEqual(proc.returncode, 0, proc.stdout)
            proc = S.run_tool("lint_pack", clean, S.OFFICIAL_BASE, tmp / "missing.json", "--no-defaults")
            self.assertEqual(proc.returncode, 2, proc.stdout)

    def test_upstream_example_pack_runs_with_defaults(self):
        proc = S.run_tool("lint_pack", S.example_pack(), S.OFFICIAL_BASE, "--max-per-check", "1")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("validation : ACCEPTED", proc.stdout)
        self.assertIn("summary:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
