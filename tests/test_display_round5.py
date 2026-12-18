# KO overlay: fix round 5 - parentheses of translated text (J04) and lines of parts joined with ' · ' (CS).
"""Real widgets with the real ko-KR catalog and data (tests/test_display_support).

J04 (l10n-240 data/style_ko.txt section 3, '（）' -> '()'): the full-width parentheses the KO term pass leaves in a
text it translated are shown half-width, spaced as the ko-KR pack writes its （…） groups: one space before '(' after a
word (an explanation: Zankou's form buffs '狩（觉醒一）' -> '사냥 (Lv.1 각성)', like the pack's '카덴차 악장 (Lv.5 각성)'),
none at the start of a text, after a space, a bracket or ')', before a unit and, after a digit, before a short
qualifier of a number ('Lv.80（突破前）' -> 'Lv.80(돌파 전)', as the pack's '아크 Lv.{level}{suffix}' renders its suffix
line '(돌파 전)'; fix round 6, K03b: any other group after a digit is an explanation, with the space).  A fully Chinese
text the term pass leaves as it is and a kept-Chinese text keep their parentheses (fix round 6, K03a: a line holding
Hangul or no CJK ideograph shows them converted, tests/test_display_round6.py); the getters and an edited field give
the received text back.

CS: the battle editor's change summary (the real BattleMarginalPage._refresh_change_summary on a QLabel; the page's
editor and details are stand-ins holding a profile) joins parts with ' · ' that no catalog line matches whole.  Guard
rule 6 shows every part that a registered catalog line, or a template starting with literal text, matches as the
projection shows it alone (好感10 -> 호감도 10, 弧盘 Lv.60（突破未知）/精1 -> 아크 Lv.60(돌파 미상)/재련1, 技能 10/10/10 ->
스킬 10/10/10, the dirty suffix ' · 配置已变化，待重算'), every other part as received for the term pass.  Lines a
catalog line or a template matches whole, the game-DB strings and lines of other parts are left alone; under zh-CN
everything shows as built (fresh process).  Fix round 6 (tests/test_display_round6.py): an arc level 1-9 without a
suffix shows the pack's line too (K01), and a line whose template swallows a separator is shown part by part (K02).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from string import Formatter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_display_support as support  # noqa: E402

from PySide6 import QtWidgets  # noqa: E402

CJK = re.compile("[一-鿿]")
HANGUL = re.compile("[가-힣]")
JOIN = " · "
# The change summary's lines in the 2.4.0 zh-CN base catalog (key, base text); the page writes the Chinese literals
# 好感10 / 未启用好感10 / ' · 配置已变化，待重算' and calls fork_level_summary and '技能 ' + ... without the catalog.
_SUMMARY = "auto.features.battle_report.marginal.page.refresh_change_summary."
_CHANGE = "auto.features.battle_report.editing.change_summary."
LINES = {
    "like_on": (_SUMMARY + "t4eae82ab", "好感10"),  # ui-text: internal
    "like_off": (_SUMMARY + "e5c9c848", "未启用好感10"),  # ui-text: internal
    "dirty": (_SUMMARY + "t1e78d5d0", " · 配置已变化，待重算"),  # ui-text: internal
    "awakening": (_SUMMARY + "f08c19bf8", "{awakening_count}觉"),  # ui-text: internal
    "equipment": (_SUMMARY + "f022c219a", "空幕{core_count}/驱动{drive_count}"),  # ui-text: internal
    "fork": (_CHANGE + "fork_level_summary.f97c1ce7c", "弧盘 Lv.{level}{suffix}/精{refinement}"),  # ui-text: internal
    "before": (_CHANGE + "character_level_summary.t17fbf88d", "（突破前）"),  # ui-text: internal
    "after": (_CHANGE + "character_level_summary.fa0bfbd1", "（突破后）"),  # ui-text: internal
    "unknown": (_CHANGE + "fork_level_summary.t3358f0d6", "（突破未知）"),  # ui-text: internal
    "skills": ("official_role.native_profiles.label.skill_with_id", "技能 {skill_id}"),  # ui-text: internal
    "unset": ("ui.battle_report.set_environment_state.label_text_3", "未配置"),  # ui-text: internal
    "no_fork": ("teams.target_view.no_fork", "未装备弧盘"),  # ui-text: internal
}
TOOLTIP = "ui.battle_report.refresh_change_summary.change_summary_4"
DETAIL = {"growth_rows": [{"level": 80, "breakthrough_stage": 5, "state": "breakthrough_before"},
                          {"level": 80, "breakthrough_stage": 6, "state": "breakthrough_after"}],
          "forks": [{"fork_id": "fork_k02", "breakthroughs": [{"stage": 3, "max_fork_level": 60},
                                                              {"stage": 4, "max_fork_level": 70}]}]}
ZANKOU_ID = 1036
ZANKOU_FORMS = ("觉醒一", "零觉")  # ui-text: internal
# Chinese phrases that are no name; the first ones the data and the catalog do not know are used.
PHRASES = ("数值仍待核对", "暂未观测到对应事件", "此处尚无记录")  # ui-text: internal
# The pack's awakening line written with an explanation (style guide section 3): 华彩乐章（觉醒五） -> 카덴차 악장 (Lv.5 각성).
PACK_EXPLANATION = "auto.services.battle_report.characters.awakening.module.tf71c9071"


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def profile(*, stage=5, fork_stage=None, liked=True, skills=(10, 10, 10), fork_id="fork_k02", fork_level=60):
    """A battle editor profile: character Lv.80 with awakening 3, the arc fork_k02 at refinement 1."""
    return {"character_level": 80, "breakthrough_stage": stage, "awakening_level": 3,
            "likeability_level_10_enabled": liked, "skill_levels": dict(zip("aeq", skills)), "fork_id": fork_id,
            "fork_level": fork_level, "fork_refinement_level": 1, "fork_breakthrough_stage": fork_stage}


# name -> (profile, dirty, the parts of the KO display: character suffix, like, arc suffix (None: no arc), skills).
CASES = {
    "before, arc unknown": (profile(), False, ("before", "like_on", "unknown", "10/10/10")),
    "after, arc before, dirty": (profile(stage=6, fork_stage=3, liked=False), True,
                                 ("after", "like_off", "before", "10/10/10")),
    "before, arc after, no skills": (profile(fork_stage=4, skills=()), False, ("before", "like_on", "after", "")),
    "no arc": (profile(fork_id=""), False, ("before", "like_on", None, "10/10/10")),
}


class RecordingLabel(QtWidgets.QLabel):
    """A QLabel remembering the text the page set (before upstream's projection and the KO setter)."""

    received = received_tooltip = None

    def setText(self, text):
        self.received = text
        super().setText(text)

    def setToolTip(self, text):
        self.received_tooltip = text
        super().setToolTip(text)


def change_summary(catalog, profile_value, dirty=False) -> RecordingLabel:
    """The change summary the real BattleMarginalPage._refresh_change_summary sets on a label for ``profile_value``."""
    from src.features.battle_report.marginal.page import BattleMarginalPage

    label = RecordingLabel()
    editor = types.SimpleNamespace(profile=lambda: profile_value, selected_equipment_context=lambda: (
        "", {"items": [{"kind": "core"}, {"kind": "drive"}, {"kind": "drive"}]}))
    page = types.SimpleNamespace(character_combo=types.SimpleNamespace(currentIndex=lambda: 0), _editors=[editor],
                                 _ensure_editor=lambda _index: editor, _details=[DETAIL], _draft_dirty=dirty,
                                 text_catalog=catalog, change_summary=label)
    BattleMarginalPage._refresh_change_summary(page)
    return label


def zankou_buff_names() -> list[str]:
    """Zankou's (1036) form-buff names as the real BattleZankouFormBuffService.infer builds them: f"{name}（{form}）"
    with awakening Effect1 on (level 1: 觉醒一) and off (level 0, a fantasy-form action: 零觉)."""
    from src.domain.battle_report.timeline.events import BattleInferredAction
    from src.services.battle_report.characters.zankou import BattleZankouFormBuffService, BattleZankouFormConfig

    config = BattleZankouFormConfig(shou_damage_up=0.2, huo_dot_crit_damage_up=0.3, fantasy_duration_seconds=10.0,
                                    reality_to_fantasy_retention_seconds=1.0, fantasy_to_reality_retention_seconds=1.0)
    fantasy = BattleInferredAction(
        action_id="a1", character_id=ZANKOU_ID, character_name="残虹", action_name="A", input_kind="A",  # ui-text: internal
        input_sequence="A", start_us=2_000_000, end_us=2_500_000, hits=1, damage=1.0, identity_confidence="高",  # ui-text: internal
        timing_confidence="高", inference_basis="", evidence_event_ids=(),  # ui-text: internal
        gameplay_effect_ids=("GE_Player_Zankou_MagicMelee_01",))
    names: list[str] = []
    for level, actions in ((1, ()), (0, (fantasy,))):
        rows = BattleZankouFormBuffService.infer(
            build={"characters": [{"character_id": ZANKOU_ID, "awakening_level": level}]}, actions=actions,
            battle_end_us=20_000_000, config=config)
        names += [row.buff_name for row in rows]
    return list(dict.fromkeys(names))


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = support.ko_display()
        cls.display = state["display"]
        cls.projection = state["projection"]
        cls.catalog = state["catalog"]
        from src.integrations.preferences.locale_files import bundled_text_catalog

        cls.base = bundled_text_catalog()
        cls.terms = cls.display._tables.terms
        guarded = cls.projection._project_cached
        cls.joined = staticmethod(guarded._ko_joined_parts)
        cls.choose = staticmethod(guarded._ko_upstream_template)
        keys = cls.projection._keys
        cls.phrases = [p for p in PHRASES if cls.display.tr(p) == p and p not in keys and cls.choose(p) is None]
        assert len(cls.phrases) >= 2, "fixture: two phrases nothing knows"

    def line(self, name: str) -> str:
        return self.catalog.messages[LINES[name][0]]

    def tr_shown(self, text: str) -> str:
        """What a label shows for ``text`` (upstream's projection with the guard, then the KO term pass)."""
        return self.display.tr(self.projection.project(text))


class ParenthesesTest(_Base):
    """J04: full-width parentheses in the text the term pass translated."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.names = zankou_buff_names()

    def zankou_shown(self, name: str) -> str:
        base, form = name[:-1].split("（")
        return f"{self.terms[base]} ({self.terms[form]})"

    def test_zankou_names_show_the_explanation_after_a_space(self):
        self.assertEqual(sorted(self.names), sorted(f"{b}（{f}）" for b in ("狩", "惑") for f in ZANKOU_FORMS))  # ui-text: internal
        for name in self.names:
            with self.subTest(name=name):
                want = self.zankou_shown(name)
                self.assertIsNone(CJK.search(want))
                self.assertEqual(self.display.tr(name), want)
                label = QtWidgets.QLabel()
                label.setText(name)
                self.assertEqual(support.shown(label, "text"), want)
                self.assertEqual(label.text(), name, "read back exactly as received")
                combo = QtWidgets.QComboBox()
                combo.addItem(name)
                self.assertEqual(support.shown(combo, "itemText", 0), want)
                self.assertEqual(combo.itemText(0), name)
                buff = QtWidgets.QLabel()
                buff.setText(f"Buff：{name}")
                self.assertEqual(support.shown(buff, "text"), f"Buff: {want}")

    def test_the_term_pass_writes_an_explanation_as_the_pack_does(self):
        """The pack's line 华彩乐章（觉醒五） = 카덴차 악장 (Lv.5 각성): the term pass alone (which has no name for 华彩乐章)
        writes the same ' (Lv.5 각성)'."""
        text = self.base.messages[PACK_EXPLANATION]
        pack = self.catalog.messages[PACK_EXPLANATION]
        self.assertEqual(text, "华彩乐章（觉醒五）")  # ui-text: internal
        self.assertTrue(pack.endswith(f" ({self.terms['觉醒五']})"), pack)  # ui-text: internal
        self.assertEqual(self.display.tr(text), f"华彩乐章 ({self.terms['觉醒五']})")  # ui-text: internal
        self.assertEqual(self.tr_shown(text), pack, "the registered line shows the pack's own text")

    def test_no_space_at_the_start_after_a_number_a_space_a_bracket_or_before_a_unit(self):
        from src.features.battle_report.editing.change_summary import character_level_summary

        before, after, form = self.terms["突破前"], self.terms["突破后"], self.terms["觉醒一"]  # ui-text: internal
        level = character_level_summary(DETAIL, profile())
        self.assertEqual(level, "Lv.80（突破前）", "fixture: the battle editor's level part")  # ui-text: internal
        cases = {
            level: f"Lv.80({before})",  # a short qualifier of a number, as the pack's 'Lv.{level}{suffix}'
            character_level_summary(DETAIL, profile(stage=6)): f"Lv.80({after})",
            "（突破前）": f"({before})",  # the start of a text, as the pack's suffix lines  # ui-text: internal
            "狩 （觉醒一）": f"{self.terms['狩']} ({form})",  # after a space: no second one  # ui-text: internal
            "狩（觉醒一）（零觉）": f"{self.terms['狩']} ({form})({self.terms['零觉']})",  # after ')'  # ui-text: internal
            "突破前：（觉醒一）": f"{before}: ({form})",  # after a converted mark  # ui-text: internal
            "突破前（秒）": f"{before}(秒)",  # before a unit  # ui-text: internal
            "突破前（%）": f"{before}(%)",  # ui-text: internal
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.display.tr(text), want)
        self.assertEqual(self.line("before"), f"({before})", "the pack's suffix line")
        self.assertIn(f"Lv.60({before})/",
                      self.catalog.render(LINES["fork"][0], level="60", suffix=self.line("before"), refinement="1"),
                      "the pack's arc line writes the qualifier attached to the number")

    def test_untranslated_text_and_kept_chinese_text_keep_their_parentheses(self):
        phrase = self.phrases[0]
        for text in (f"（{phrase}）", f"Lv.80（{phrase}）", f"{phrase}（{phrase}）"):
            with self.subTest(text=text):
                self.assertEqual(self.display.tr(text), text, "the term pass changed nothing: shown as it is")
        self.assertEqual(self.display.tr(f"狩（{phrase}）"), f"{self.terms['狩']} ({phrase})")  # ui-text: internal
        tables = self.display._tables
        kept = [key for key in sorted(self.terms) if self.terms[key] == key and "（" in key and key in tables.scan
                and "\n" not in key]
        self.assertTrue(kept, "fixture: kept-Chinese texts with full-width parentheses")
        name, shown = self.names[0], self.zankou_shown(self.names[0])
        form = self.terms["觉醒一"]  # ui-text: internal
        for text in kept:
            with self.subTest(kept=text):
                self.assertEqual(self.display.tr(text), text)
                self.assertEqual(self.display.tr(f"{name} {text}"), f"{shown} {text}")
                glue = "(" if text.endswith("）") else " ("  # after the kept text's own '）' no space
                self.assertEqual(self.display.tr(f"{text}（觉醒一）"), f"{text}{glue}{form})")  # ui-text: internal

    def test_an_edited_field_gives_the_full_width_marks_back(self):
        name = self.names[0]
        shown = self.zankou_shown(name)
        pieces = self.display._tr_pieces(name)
        self.assertEqual("".join(received for received, _shown in pieces), name)
        self.assertEqual("".join(shown_piece for _received, shown_piece in pieces), shown)
        self.assertIn(("（", " ("), pieces)
        self.assertIn(("）", ")"), pieces)
        edit = QtWidgets.QLineEdit()
        edit.setText(name)
        self.assertEqual(edit.displayText(), shown)
        self.assertEqual(edit.text(), name)
        edit.setFocus()
        edit.end(False)
        edit.insert(" 2")
        self.assertEqual(edit.displayText(), f"{shown} 2")
        self.assertEqual(edit.text(), f"{name} 2", "the marks KO substituted go back as received")


class ChangeSummaryTest(_Base):
    """CS: the battle editor's change summary, guard rule 6."""

    def expected(self, character, like, fork, skills, dirty) -> str:
        """The change summary as it must show, composed from the ko-KR pack's lines (not by the display layer)."""
        render, line = self.catalog.render, self.line
        fork_part = (render(LINES["fork"][0], level="60", suffix=line(fork), refinement="1") if fork
                     else line("no_fork"))
        parts = [f"Lv.80{line(character)}", render(LINES["awakening"][0], awakening_count="3"), line(like), fork_part,
                 render(LINES["skills"][0], skill_id=skills or line("unset")),
                 render(LINES["equipment"][0], core_count="1", drive_count="2")]
        return JOIN.join(parts) + (line("dirty") if dirty else "")

    def test_fixture_the_page_writes_the_base_lines(self):
        for name, (key, text) in LINES.items():
            with self.subTest(line=name):
                self.assertEqual(self.base.messages[key], text)
                self.assertNotIn(self.catalog.messages[key], ("", text), "the pack translates it")
        label = change_summary(self.catalog, profile(), True)
        render = self.catalog.render
        self.assertEqual(label.received, JOIN.join((
            "Lv.80（突破前）", render(LINES["awakening"][0], awakening_count="3"), "好感10",  # ui-text: internal
            "弧盘 Lv.60（突破未知）/精1", "技能 10/10/10",  # ui-text: internal
            render(LINES["equipment"][0], core_count="1", drive_count="2"))) + LINES["dirty"][1])
        self.assertIsNone(self.choose(label.received.strip()), "no template matches the joined line")
        self.assertNotIn(label.received, self.projection._keys)

    def test_change_summary_reads_korean(self):
        for case, (profile_value, dirty, parts) in CASES.items():
            with self.subTest(case=case):
                label = change_summary(self.catalog, profile_value, dirty)
                received = label.received
                want = self.expected(*parts, dirty)
                shown = support.shown(label, "text")
                self.assertEqual(shown, want)
                self.assertIsNone(CJK.search(shown), shown)
                self.assertTrue(CJK.search(self.display.tr(received)), "fixture: the term pass alone leaves Chinese")
                for name in ("before", "after", "unknown"):
                    self.assertEqual(shown.count(self.line(name)), received.count(LINES[name][1]), name)
                tooltip = support.shown(label, "toolTip")
                self.assertEqual(tooltip, f"<qt>{self.catalog.messages[TOOLTIP]}{want}</qt>")

    def test_read_back_is_the_projection_projected_once(self):
        """The getter gives upstream's projection of the received line (as for every projected line): the rule 6 parts
        in Korean, the term-pass parts as received; it projects to itself again, and the term pass of it is what the
        label shows (the e2e expectation tr(project(text)))."""
        for case, (profile_value, dirty, _parts) in CASES.items():
            with self.subTest(case=case):
                label = change_summary(self.catalog, profile_value, dirty)
                received, text = label.received, label.text()
                self.assertEqual(text, self.projection.project(received))
                self.assertNotEqual(text, received)
                self.assertEqual(self.projection.project(text), text, "no second projection")
                self.assertEqual(self.display.tr(text), support.shown(label, "text"))
                received_parts, text_parts = received.split(JOIN), text.split(JOIN)
                self.assertEqual(len(text_parts), len(received_parts))
                self.assertEqual(text_parts[0], received_parts[0], "the term-pass part stays as received")
                self.assertEqual(text_parts[1], received_parts[1], "a part the catalog rendered stays")
                self.assertIn(text_parts[2], (self.line("like_on"), self.line("like_off")))

    def test_only_exact_whole_part_matches_are_projected(self):
        joined, line = self.joined, self.line
        phrase, other = self.phrases[:2]
        like_on, dirty = LINES["like_on"][1], LINES["dirty"][1]
        self.assertEqual(joined(f"{phrase}{JOIN}{like_on}"), f"{phrase}{JOIN}{line('like_on')}")
        self.assertEqual(joined(f"{like_on}{JOIN}{phrase}"), f"{line('like_on')}{JOIN}{phrase}")
        self.assertEqual(joined(f"  {phrase}{JOIN}{like_on} "), f"  {phrase}{JOIN}{line('like_on')} ")
        self.assertEqual(joined(f"{phrase}{dirty}"), f"{phrase}{line('dirty')}", "the registered suffix line")
        self.assertIsNone(joined(f"{dirty.strip(' ·')}{JOIN}{phrase}"), "its text without the separator is no line")
        self.assertIsNone(joined(f"{phrase}{JOIN}{other}"), "nothing to project")
        tail = f"{other}提升"  # ui-text: internal
        hit = self.choose(tail)
        self.assertTrue(hit and self.base.messages[hit[0]].startswith("{"),
                        "fixture: a template starting with a placeholder matches it")
        # Fix round 6 (K02): that template would swallow the separator of the whole line, so the line is shown part
        # by part, and a placeholder-led template is never used for a part: nothing changes, the line is returned as
        # received (never None, which would leave it to the template).
        swallowed = f"{phrase}{JOIN}{tail}"
        self.assertTrue(self.display._spans_separator(self.choose(swallowed)[1]), "fixture: it swallows ' · '")
        self.assertEqual(joined(swallowed), swallowed, "a placeholder-led template is never used for a part")
        self.assertEqual(self.projection._project_cached._ko_joined_part(tail, True), tail)
        self.assertIsNone(joined(like_on), "a single part is upstream's whole-line match")
        self.assertIsNone(joined(f"{phrase}{JOIN}{like_on}\n{phrase}"), "lines are projected one by one upstream")
        self.assertEqual(self.tr_shown(f"{phrase}{JOIN}{like_on}\n{like_on}{JOIN}{phrase}"),
                         f"{phrase}{JOIN}{line('like_on')}\n{line('like_on')}{JOIN}{phrase}")
        self.assertIsNone(joined(f"{phrase}{JOIN}好"), "a part of one CJK character is no catalog line here")  # ui-text: internal

    def test_a_game_term_holding_a_separator_leaves_the_line_whole(self):
        """As rule 5: when a game term the term pass finds holds a separator, the line is not split.  The 2.4.0 data
        has no such term; one span over the separator is added for this line only."""
        phrase = self.phrases[0]
        text = f"{phrase}{JOIN}{LINES['like_on'][1]}"
        self.assertEqual(self.joined(text), f"{phrase}{JOIN}{self.line('like_on')}")
        original = self.display._term_spans

        def spans(value, original=original):
            found = list(original(value))
            return found + [(len(phrase) - 1, len(phrase) + len(JOIN) + 1)] if value == text else found

        self.display._term_spans = spans
        try:
            self.assertIsNone(self.joined(text))
        finally:
            self.display._term_spans = original
        self.assertEqual(self.joined(text), f"{phrase}{JOIN}{self.line('like_on')}")

    def test_arc_levels_one_to_nine_without_a_suffix_show_the_pack_line(self):
        """Upstream's lazy matcher cannot give '{level}{suffix}' a one-digit level and an empty suffix, so it chose
        '弧盘 {name}' for '弧盘 Lv.5/精1', which the term pass showed as '아크 Lv.5/精1'.  Fix round 6 (K01): as a part,
        the arc template matches it with the empty suffix and the pack's line is shown (the full grid of levels is in
        tests/test_display_round6.py); the other parts are shown in Korean."""
        label = change_summary(self.catalog, profile(fork_level=5))
        received, shown = label.received.split(JOIN), support.shown(label, "text").split(JOIN)
        self.assertEqual(received[3], "弧盘 Lv.5/精1")  # ui-text: internal
        self.assertNotEqual(self.display.tr(received[3]), shown[3], "fixture: the term pass alone leaves 精1")
        self.assertEqual(shown[3], self.catalog.render(LINES["fork"][0], level="5", suffix="", refinement="1"))
        self.assertIsNone(CJK.search(JOIN.join(shown)))
        self.assertEqual(shown[2], self.line("like_on"))
        self.assertEqual(shown[4], self.catalog.render(LINES["skills"][0], skill_id="10/10/10"))


class JoinedLinesLeftAloneTest(_Base):
    """Rule 6 only where upstream leaves a line as it is (or, fix round 6 K02, would swallow a separator)."""

    def test_registered_and_template_lines_are_left_to_upstream(self):
        keys = [key for key in self.projection._keys if JOIN in key]
        self.assertGreaterEqual(len(keys), 50, "fixture: registered lines holding ' · '")
        self.assertEqual([key for key in keys if self.joined(key) is not None], [])
        rendered, swallowed = [], []
        for key, text in self.base.messages.items():
            if JOIN not in text or not self.base.parameters[key] or "\n" in text:
                continue
            fields = {field for _literal, field, _spec, _conversion in Formatter().parse(text) if field}
            line = text.format(**{field: "12" for field in fields})
            hit = self.choose(line.strip())
            if hit is not None:
                (swallowed if self.display._spans_separator(hit[1]) else rendered).append(line)
        self.assertGreaterEqual(len(rendered), 150, "fixture: template lines holding ' · ' upstream matches whole")
        self.assertEqual([line for line in rendered if self.joined(line) is not None], [])
        # K02: a value of the template takes a separator ('  角色 {…} · {…} / {…} · 强化 {…}：{…}' filled with 12):
        # shown part by part, never through that template, and the result projects to itself.
        self.assertEqual(len(swallowed), 1, swallowed)
        for line in swallowed:
            self.assertIsNotNone(self.joined(line))
            self.assertEqual(self.projection.project(self.projection.project(line)), self.projection.project(line))

    def test_game_db_strings_and_lines_of_other_parts_are_left_alone(self):
        sweep = json.loads((support.OVERLAY / "data" / "game_ko" / "sweep_240.json").read_text(encoding="utf-8"))
        texts = [row["text"] for row in sweep["strings"] if JOIN in row["text"]]
        self.assertGreaterEqual(len(texts), 400, "fixture: game-DB strings holding ' · '")
        # Fix round 6 (K02): the feast candidates with a health suffix (' · 生命 +50%' in '{value_2}{option_suffix}')
        # are never left to their template, which would swallow that separator; each part shows as received.
        kept = [text for text in texts if self.joined(text) is not None]
        self.assertEqual([text for text in kept if self.joined(text) != text], [])
        self.assertTrue(all(self.display._spans_separator(self.choose(text)[1]) for text in kept))
        self.assertGreaterEqual(len(kept), 100, "fixture: feast candidates with a health suffix")
        phrase, other = self.phrases[:2]
        name = support.official_name("character")
        for text in (f"{phrase}{JOIN}{other}", f"{name}{JOIN}{phrase}", f"Lv.80（突破前）{JOIN}{phrase}"):  # ui-text: internal
            with self.subTest(text=text):
                self.assertIsNone(self.joined(text))
                self.assertEqual(self.tr_shown(text), self.display.tr(text))

    def test_other_lines_of_registered_parts_show_the_catalogs_korean(self):
        """Lines other code joins from registered lines: the identification service's match description and the
        performance card's service names (src/features/settings/performance/card.py SERVICE_NAMES)."""
        from src.features.settings.performance.card import SERVICE_NAMES

        keys = self.projection._keys
        lines = [f"{first}{JOIN}{second}" for first in ("默认匹配", "自选匹配")  # ui-text: internal
                 for second in ("套装位 / 散件位", "套装位", "散件位")]  # ui-text: internal
        lines += sorted({value for value in SERVICE_NAMES.values() if JOIN in value})
        whole = [line for line in lines if all(part in keys for part in line.split(JOIN))
                 and self.choose(line) is None and line not in keys]
        self.assertGreaterEqual(len(whole), 40, "fixture: lines whose every part is a registered line")
        for line in whole:
            with self.subTest(line=line):
                shown = self.tr_shown(line)
                self.assertEqual(shown, JOIN.join(self.tr_shown(part) for part in line.split(JOIN)))
                self.assertIsNone(CJK.search(shown), shown)


def _child_zh() -> dict:
    """zh-CN: nothing is installed; the change summary and the parentheses show exactly as built."""
    support.qt_app()
    support.stub_missing_modules()
    catalog = support.build_catalog("zh-CN", Path(tempfile.mkdtemp(prefix="ko_display_zh5_", dir=support._temp_root())))
    from src import i18n_display
    from src.ui.common import display_projection

    active = i18n_display.install(catalog.locale)
    display_projection.set_display_catalog(catalog, excluded=frozenset())
    rows = []
    for _case, (profile_value, dirty, _parts) in CASES.items():
        label = change_summary(catalog, profile_value, dirty)
        rows.append({"received": label.received, "text": label.text(), "shown": support.shown(label, "text"),
                     "tooltip_received": label.received_tooltip, "tooltip": label.toolTip(),
                     "tooltip_shown": support.shown(label, "toolTip")})
    labels = []
    for text in zankou_buff_names() + ["Lv.80（突破前）", f"{PHRASES[0]}{JOIN}{LINES['like_on'][1]}"]:  # ui-text: internal
        label = QtWidgets.QLabel()
        label.setText(text)
        labels.append([text, label.text(), support.shown(label, "text"), display_projection.project(text),
                       i18n_display.tr(text)])
    return {"locale": catalog.locale, "active": active, "rows": rows, "labels": labels,
            "guard_installed": hasattr(display_projection._project_cached, "_ko_joined_parts")}


class ZhCatalogTest(unittest.TestCase):
    def test_zh_cn_shows_the_change_summary_and_parentheses_as_built(self):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", NTE_TESTING="1", PYTHONIOENCODING="utf-8")
        completed = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--child-zh"],
                                   cwd=str(HERE.parent), env=env, capture_output=True, text=True, encoding="utf-8",
                                   timeout=600)
        if completed.returncode != 0:
            raise AssertionError(f"child failed:\n{completed.stdout}\n{completed.stderr}")
        line = next(l for l in reversed(completed.stdout.splitlines()) if l.startswith("RESULT "))
        result = json.loads(line[len("RESULT "):])
        self.assertEqual(result["locale"], "zh-CN")
        self.assertFalse(result["active"])
        self.assertFalse(result["guard_installed"])
        self.assertEqual(len(result["rows"]), len(CASES))
        for row in result["rows"]:
            with self.subTest(summary=row["received"]):
                self.assertIn("（突破", row["received"])  # ui-text: internal
                self.assertIn("好感10", row["received"])  # ui-text: internal
                self.assertEqual(row["text"], row["received"])
                self.assertEqual(row["shown"], row["received"])
                self.assertEqual(row["tooltip"], row["tooltip_received"])
                self.assertEqual(row["tooltip_shown"], row["tooltip_received"])
                self.assertIn(row["received"], row["tooltip_received"])
        self.assertEqual(len(result["labels"]), len(ZANKOU_FORMS) * 2 + 2)
        for text, *seen in result["labels"]:
            with self.subTest(text=text):
                self.assertEqual(seen, [text] * 4)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child-zh":
        sys.stdout.reconfigure(encoding="utf-8")
        print("RESULT " + json.dumps(_child_zh(), ensure_ascii=False))
    else:
        unittest.main()
