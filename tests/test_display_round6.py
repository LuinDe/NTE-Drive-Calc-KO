# KO overlay: fix round 6 - joined lines project once (K02), arc levels without a suffix (K01), the share image's
# fork line (K04) and the punctuation of the lines the term pass leaves as they are (K03).
"""Real widgets and services with the real ko-KR catalog and data (tests/test_display_support).

The property tests were written before the fix and run on the round 5 tree (HEAD a1d7f17), where they fail; they are
kept as regression tests.

K02: every line of parts joined with ' · ' projects to itself again, project(project(x)) == project(x): every line
render_battle_event_type writes (each classification x attack type x attribute of its tables, the attributes in lower
case too, empty, unknown and custom values), every registered catalog line and every template line holding ' · '
(filled with '12' and 'Lv.80'), and 6000 synthetic lines (seeded: registered lines, rendered templates, translated
and kept terms, numbers and Korean values joined with ' · ', some with a suffix line, a trailing word or '正在…'
around them).  No such line is left to a template a value of which takes a character of a separator (guard rule 6,
_spans_separator: a template starting with a placeholder whose value spans parts, one starting with literal text whose
value holds or cuts into ' · '): the guard decides it (rule 6, part by part under its part rules) and rules 3/4
(project_plain) return it as received.  A QLabel, a QTableWidgetItem and upstream's ElidedTextLabel and
TextActionButton (which project the text and set it again) show the same caption, also when it is set again from the
widget's own text().

K01: the battle editor's change summary (the real BattleMarginalPage._refresh_change_summary) over the full grid of
arc levels 1-80 with every breakthrough suffix the 2.4.0 forks give (their fork_breakthrough rows in the game DB),
refinements 1-5, a missing level or refinement and no arc: every part as the ko-KR pack writes it ('아크 Lv.5/재련1'
for a level 1-9, which has no suffix), no CJK in the summary or its tooltip, and the read-back projects to itself.

K04: the share image's fork line, built by the real loadout share service without a catalog (as the share dialog's
worker builds it) and drawn through the image's own _display: '精炼 {n}' shows the pack's
equipment.share.fork.refinement and the number ('Lv.80 · 템플릿 · 재련 1 · 설정').

K03: (a) the punctuation step on the lines the term pass leaves as they are: their marks are shown converted when the
line holds Hangul or no CJK ideograph; a fully Chinese line, a kept-Chinese text, a path or URL (to the end of its
line) and the text of an editable field keep them; the getters read back exactly.  (b) After a digit '(' is attached
only for a unit or a short qualifier the pack attaches to a number, else ' (' (the agreement with the pack's groups is
re-derived).  The named runtime call sites through their real code.  zh-CN: everything shows as built (fresh process).
"""
from __future__ import annotations

import itertools
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import types
import unittest
from collections import Counter
from pathlib import Path
from string import Formatter
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_display_support as support  # noqa: E402
from test_display_round5 import LINES, PHRASES, TOOLTIP, RecordingLabel  # noqa: E402

from PySide6 import QtWidgets  # noqa: E402

CJK = re.compile("[一-鿿]")
MARKS = re.compile("[；。，、：（）]")
JOIN = " · "
SYNTHETIC_COUNT = 6000
SYNTHETIC_SEED = 20261208
# The change summary's arc part (fork_level_summary) and the pack's suffix lines for its breakthrough suffixes.
ARC = re.compile(r"弧盘 Lv\.([0-9]+)(（[^）]*）)?/精([0-9]+)")  # ui-text: internal
SUFFIXES = {"": None, "（突破前）": "before", "（突破后）": "after", "（突破未知）": "unknown"}  # ui-text: internal
# The fork_breakthrough rows of every 2.4.0 fork (asserted against the game DB; the zh-CN child does not open it).
BREAKTHROUGHS = tuple({"stage": stage, "max_fork_level": 20 + 10 * stage} for stage in range(7))
GROWTH = ({"level": 80, "breakthrough_stage": 5, "state": "breakthrough_before"},
          {"level": 80, "breakthrough_stage": 6, "state": "breakthrough_after"})
# The character part: (level, breakthrough stage) per pack suffix line, None for a level without a suffix.
CHARACTER = {"before": (80, 5), "after": (80, 6), None: (50, None)}
SHARE_SOURCES = {"template": "equipment.share.source.template", "account": "equipment.share.source.account",
                 "native_observed": None, None: None}
SHARE_SOURCES_ZH = {"template": " · 模板", "account": " · 配置"}  # ui-text: internal


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


# ── corpora of the K02 property (built from the live tables; deterministic) ─────────────────────────────


def event_type_lines() -> list[str]:
    """Every line render_battle_event_type writes for the classifications, attack types and attributes of its tables
    (the attributes in lower case too), and for empty, unknown and custom values."""
    from src.services.official_role import skill_names as names

    classes = sorted(names._BATTLE_CLASSIFICATION_NAMES) + ["", "custom_class"]
    attacks = sorted(names._ATTACK_TYPE_NAMES) + ["", "custom_attack"]
    attributes = sorted(names._DAMAGE_TYPE_NAMES)
    attributes += [name.lower() for name in attributes] + ["", "unknown", "none", "custom_attribute"]
    return sorted({names.render_battle_event_type(*combination)
                   for combination in itertools.product(classes, attacks, attributes)})


def registered_lines(projection) -> list[str]:
    return sorted(text for text in projection._keys if JOIN in text and "\n" not in text)


def template_lines(base, values=("12", "Lv.80")) -> list[str]:
    """Every one-line template of the base catalog holding ' · ', each placeholder filled with each of ``values``."""
    lines = set()
    for key, text in base.messages.items():
        if JOIN not in text or not base.parameters.get(key) or "\n" in text:
            continue
        try:
            fields = {field for _literal, field, _spec, _conversion in Formatter().parse(text) if field}
        except ValueError:
            continue
        for value in values:
            try:
                lines.add(text.format(**{field: value for field in fields}))
            except (KeyError, IndexError, ValueError):
                pass
    return sorted(lines)


def synthetic_lines(base, projection, terms, count=SYNTHETIC_COUNT, seed=SYNTHETIC_SEED) -> list[str]:
    """``count`` distinct lines of 2-5 parts joined with ' · ': registered lines, short templates rendered with
    numbers, terms, registered lines and Korean values, translated and kept terms, numbers and Korean values; some
    end in the registered suffix line ' · 配置已变化，待重算' or a word, some are wrapped in '正在…'."""
    rng = random.Random(seed)
    registered = sorted(text for text in projection._keys if CJK.search(text) and "\n" not in text
                        and JOIN not in text and len(text) <= 24 and text.strip() == text)
    translated = sorted(key for key, value in terms.items()
                        if value != key and "\n" not in key and JOIN not in key and len(key) <= 16)
    kept = sorted(key for key, value in terms.items()
                  if value == key and "\n" not in key and JOIN not in key and len(key) <= 24)
    templates = []
    for key, text in sorted(base.messages.items()):
        if not base.parameters.get(key) or "\n" in text or JOIN in text or len(text) > 30:
            continue
        try:
            fields = sorted({field for _literal, field, _spec, _conversion in Formatter().parse(text) if field})
        except ValueError:
            continue
        if CJK.search(text):
            templates.append((text, fields))
    numbers = ["12", "3", "Lv.80", "Lv.5", "3/5", "+1,234", "12.5%", "10/10/10", "1/2"]
    hangul = ["김철수", "내 슬롯 2", "팀 A"]

    def value() -> str:
        pool = rng.random()
        if pool < 0.35:
            return rng.choice(numbers)
        if pool < 0.6:
            return rng.choice(translated)
        if pool < 0.75:
            return rng.choice(registered)
        if pool < 0.85:
            return rng.choice(kept)
        return rng.choice(hangul)

    def part() -> str:
        pick = rng.random()
        if pick < 0.3:
            return rng.choice(registered)
        if pick < 0.5:
            text, fields = rng.choice(templates)
            try:
                return text.format(**{field: value() for field in fields})
            except (KeyError, IndexError, ValueError):
                return text
        if pick < 0.7:
            return rng.choice(translated)
        if pick < 0.8:
            return rng.choice(kept)
        if pick < 0.93:
            return rng.choice(numbers)
        return rng.choice(hangul)

    lines: set[str] = set()
    while len(lines) < count:
        line = JOIN.join(part() for _ in range(rng.choice((2, 2, 3, 3, 4, 5))))
        tail = rng.random()
        if tail < 0.08:
            line += " · 配置已变化，待重算"  # ui-text: internal
        elif tail < 0.16:
            line += rng.choice(("属性伤害", "提升", "伤害", "…"))  # ui-text: internal
        elif tail < 0.2:
            line = "正在" + line + "…"  # ui-text: internal
        lines.add(line)
    return sorted(lines)


# ── the change summary (K01) and the share image's fork line (K04) through the real code ─────────────────


def profile(fork_level, fork_stage=None, refinement=1, *, character="before", liked=True, skills=(10, 10, 10),
            fork_id="fork_k01"):
    """A battle editor profile: the character with awakening 3 (Lv.80 before or after its breakthrough, or Lv.50),
    the arc ``fork_id`` at ``fork_level`` / ``refinement`` (None: missing) with breakthrough stage ``fork_stage``."""
    level, stage = CHARACTER[character]
    return {"character_level": level, "breakthrough_stage": stage, "awakening_level": 3,
            "likeability_level_10_enabled": liked, "skill_levels": dict(zip("aeq", skills)), "fork_id": fork_id,
            "fork_level": fork_level, "fork_refinement_level": refinement, "fork_breakthrough_stage": fork_stage}


def change_summary(catalog, profile_value, detail, dirty=False) -> RecordingLabel:
    """The change summary the real BattleMarginalPage._refresh_change_summary sets on a label (the page's editor and
    details are stand-ins holding ``profile_value`` and ``detail``)."""
    from src.features.battle_report.marginal.page import BattleMarginalPage

    label = RecordingLabel()
    editor = types.SimpleNamespace(profile=lambda: profile_value, selected_equipment_context=lambda: (
        "", {"items": [{"kind": "core"}, {"kind": "drive"}, {"kind": "drive"}]}))
    page = types.SimpleNamespace(character_combo=types.SimpleNamespace(currentIndex=lambda: 0), _editors=[editor],
                                 _ensure_editor=lambda _index: editor, _details=[detail], _draft_dirty=dirty,
                                 text_catalog=catalog, change_summary=label)
    BattleMarginalPage._refresh_change_summary(page)
    return label


def summary_detail(fork_id: str, breakthroughs) -> dict:
    return {"growth_rows": list(GROWTH), "forks": [{"fork_id": fork_id, "breakthroughs": list(breakthroughs)}]}


def share_fork_line(fork_level, refinement, sources=(None, None)) -> str:
    """The fork line the real loadout share service builds (no catalog, as the share dialog's worker calls it) for an
    arc at ``fork_level`` / ``refinement`` whose field sources are ``sources``; its game DB, account record and image
    assets are stand-ins."""
    from src.optimizer.contracts import EQUIP_GRADE, EQUIP_SCORE, EQUIP_SET_NAME, ROLE_EQUIPPED_TAPE
    from src.services.equipment.sharing import loadout_share_service as service

    field_sources = {key: source for key, source in zip(("fork_level", "fork_refinement_level"), sources) if source}
    detail = {"profile": {"fork_id": "fork_k04", "fork_level": fork_level, "fork_refinement_level": refinement,
                          "field_sources": field_sources},
              "forks": [{"fork_id": "fork_k04"}]}
    dao = mock.MagicMock()
    dao.__enter__.return_value = dao
    dao.get_character.return_value = {"character_id": 1}
    unused = Path("unused")
    request = service.LoadoutShareRequest(
        user_database_path=unused, static_database_path=unused, asset_root=unused, config_dir=unused, character_id=1,
        role_name="", slot_name="", score=100.0, weights={}, main_weights=None, shape_areas={},
        state={ROLE_EQUIPPED_TAPE: {EQUIP_SCORE: 10.0, EQUIP_SET_NAME: "", EQUIP_GRADE: "S"}})
    with mock.patch.object(service, "StaticGameDataDao", return_value=dao), \
            mock.patch.object(service, "load_official_role_detail", return_value=detail), \
            mock.patch.object(service, "project_equipment_items_to_max_level", return_value=[]), \
            mock.patch.object(service, "GameUiAssetCatalog") as assets:
        assets.return_value.character_image_note.return_value = None
        panel = service.build_loadout_share_panel(request)
    return panel.fork_description


def swallows(match: re.Match[str]) -> bool:
    """A captured value of ``match`` (upstream's whole-line template match of a stripped line) takes a character of one
    of the line's ' · ' separators (the test's own statement of the display layer's _spans_separator)."""
    separators = [found.start() for found in re.finditer(re.escape(JOIN), match.string)]
    spans = [span for span in map(match.span, match.groupdict()) if span[0] < span[1]]
    return any(start < at + len(JOIN) and at < end for start, end in spans for at in separators)


def drawn(projection, text: str) -> str:
    """``text`` as the share image draws it: the worker hands upstream's projection to the renderer, whose _display
    adds the KO term pass (identity in zh-CN)."""
    from src.integrations.sharing import loadout_share_image as image

    with image.share_text_translation(projection.project):
        return image._display(text)


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = support.ko_display()
        cls.display = state["display"]
        cls.projection = state["projection"]
        cls.catalog = state["catalog"]
        cls.game_db = state["game_db"]
        from src.integrations.preferences.locale_files import bundled_text_catalog

        cls.base = bundled_text_catalog()
        cls.terms = cls.display._tables.terms
        cls.guard = cls.projection._project_cached
        cls.choose = staticmethod(cls.guard._ko_upstream_template)
        cls.joined = staticmethod(cls.guard._ko_joined_parts)
        keys = cls.projection._keys
        cls.phrases = [p for p in PHRASES if cls.display.tr(p) == p and p not in keys and cls.choose(p) is None]
        assert cls.phrases, "fixture: a phrase nothing knows"

    def line(self, name: str) -> str:
        return self.catalog.messages[LINES[name][0]]

    def part(self, text: str, after_join: bool = True) -> str:
        """Rule 6 alone on one part of a joined line (after a separator unless ``after_join`` is False)."""
        return self.guard._ko_joined_part(text, after_join)

    def tr_shown(self, text: str) -> str:
        """What a label shows for ``text`` (upstream's projection with the guard, then the KO term pass)."""
        return self.display.tr(self.projection.project(text))


class JoinedLinesProjectOnceTest(_Base):
    """K02: lines of parts joined with ' · ' project once; none is left to a template swallowing a separator."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.corpora = {"event types": event_type_lines(), "registered": registered_lines(cls.projection),
                       "templates": template_lines(cls.base),
                       "synthetic": synthetic_lines(cls.base, cls.projection, cls.terms)}

    def swallowing(self, line: str) -> str | None:
        """How upstream's whole-line template for ``line`` swallows a separator, or None when it does not."""
        hit = self.choose(line.strip())
        if hit is None or not swallows(hit[1]):
            return None
        key, match = hit
        first_literal = next(iter(Formatter().parse(self.base.messages[key])))[0]
        if not first_literal:
            return "placeholder-led"
        if any(JOIN in value for value in match.groupdict().values()):
            return "literal-led, a value holds ' · '"
        return "literal-led, a value cuts into ' · '"

    def test_fixture_the_corpora(self):
        sizes = {name: sum(JOIN in line for line in lines) for name, lines in self.corpora.items()}
        self.assertGreaterEqual(sizes["event types"], 1000, sizes)
        self.assertGreaterEqual(sizes["registered"], 50, sizes)
        self.assertGreaterEqual(sizes["templates"], 300, sizes)
        self.assertEqual(sizes["synthetic"], SYNTHETIC_COUNT)
        kinds = Counter(self.swallowing(line) for lines in self.corpora.values() for line in lines)
        matches = [hit[1] for lines in self.corpora.values() for line in lines
                   if (hit := self.choose(line.strip())) is not None]
        self.assertEqual([match.string for match in matches if self.display._spans_separator(match) != swallows(match)],
                         [], "the display layer's test is the statement")
        self.assertGreaterEqual(kinds["placeholder-led"], 500, kinds)
        self.assertGreaterEqual(kinds["literal-led, a value holds ' · '"], 100, kinds)
        self.assertGreaterEqual(kinds["literal-led, a value cuts into ' · '"], 1, kinds)

    def test_every_line_projects_to_itself_again(self):
        project = self.projection.project
        for name, lines in self.corpora.items():
            with self.subTest(corpus=name):
                again = []
                for line in lines:
                    once = project(line)
                    if project(once) != once:
                        again.append((line, once, project(once)))
                self.assertEqual(len(again), 0, again[:3])

    def test_no_line_is_left_to_a_template_swallowing_a_separator(self):
        replacement, template_rules = self.guard._ko_replacement, self.guard._ko_template_rules
        keys = self.projection._keys
        decided = Counter()
        for name, lines in self.corpora.items():
            for line in lines:
                kind = self.swallowing(line)
                if kind is None or line in keys or line.strip() in keys:
                    continue  # a registered line is upstream's literal line, never a template
                with self.subTest(corpus=name, line=line):
                    self.assertIsNotNone(replacement(line), "the guard decides it, never upstream's template")
                    self.assertEqual(template_rules(line, True), line, "rules 3/4 (project_plain) leave it as is")
                    shown = self.joined(line)
                    if shown is None:
                        self.assertTrue(self.display._whole_game_text(line, keys), "rule 1 keeps it whole")
                    else:
                        self.assertEqual(shown.count(JOIN), line.count(JOIN), "shown part by part")
                    decided[kind] += 1
        self.assertGreaterEqual(sum(decided.values()), 1000, decided)

    def test_one_line_of_each_kind(self):
        """'{value}属性伤害' on a render_battle_event_type line takes two parts into its value; '角色 {id}' on a filled
        template line a value holding ' · '; '弧盘 {name}' on '弧盘 · 12' the separator's space (its value starts with
        '·').  Each is shown part by part and projects to itself again."""
        cases = {"custom_class · custom_attack · 光属性伤害": "placeholder-led",  # ui-text: internal
                 "  角色 12 · 12 / 12 · 强化 12：12": "literal-led, a value holds ' · '",  # ui-text: internal
                 "弧盘 · 12": "literal-led, a value cuts into ' · '"}  # ui-text: internal
        project = self.projection.project
        for line, kind in cases.items():
            with self.subTest(line=line):
                self.assertEqual(self.swallowing(line), kind)
                self.assertIsNotNone(self.joined(line))
                self.assertEqual(project(line), self.joined(line))
                self.assertEqual(project(project(line)), project(line))
        self.assertIn("custom_class · custom_attack · 光属性伤害", self.corpora["event types"])  # ui-text: internal

    def test_event_type_lines_show_korean(self):
        """No render_battle_event_type line shows Chinese but the classification 未知分类, which neither the pack nor
        TERMS translates (round 5: 445 of these lines kept Chinese, now 187, all of them 未知分类)."""
        unknown = "未知分类"  # ui-text: internal
        self.assertNotIn(unknown, self.terms)
        for line in self.corpora["event types"]:
            with self.subTest(line=line):
                self.assertIsNone(CJK.search(self.tr_shown(line).replace(unknown, "")))

    def test_widgets_show_the_same_caption_also_when_set_again_from_their_text(self):
        from src.ui.common.text_catalog import ElidedTextLabel, TextActionButton

        lines = (self.corpora["event types"] + self.corpora["registered"] + self.corpora["templates"]
                 + self.corpora["synthetic"][::6])
        label, again, elided = QtWidgets.QLabel(), QtWidgets.QLabel(), ElidedTextLabel()
        button = TextActionButton("")
        button.resize(100000, 30)  # wide enough: elidedText hands the whole caption back
        item = QtWidgets.QTableWidgetItem()
        shown = support.shown
        mismatches = []
        for line in lines:
            label.setText(line)
            item.setText(line)
            elided.setText(line)
            button.setText(line)
            want = self.tr_shown(line)
            seen = [shown(label, "text"), shown(item, "text"), shown(elided, "text"), shown(button, "text")]
            again.setText(label.text())
            item.setText(item.text())
            elided.setText(elided.text())
            button.setText(button.text())
            seen += [shown(again, "text"), shown(item, "text"), shown(elided, "text"), shown(button, "text")]
            if seen != [want] * len(seen):
                mismatches.append((line, want, seen))
        self.assertGreaterEqual(len(lines), 3000)
        self.assertEqual(len(mismatches), 0, mismatches[:3])


class ArcLevelGridTest(_Base):
    """K01: the change summary over the full grid of arc levels, breakthrough suffixes and refinements."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        from src.storage.sqlite.static_game_data_dao import StaticGameDataDao

        with StaticGameDataDao(cls.game_db) as dao:
            forks = dao.list_fork_templates()
        cls.forks = {}  # one fork per distinct set of fork_breakthrough rows
        for fork in forks:
            rows = tuple(sorted((int(row["stage"]), int(row["max_fork_level"])) for row in fork["breakthroughs"]))
            cls.forks.setdefault(rows, fork)

    def expected(self, received_arc: str, *, character, liked, skills, dirty) -> str:
        """The change summary as it must show, composed from the ko-KR pack's lines (not by the display layer); the arc
        part as the pack renders the level, suffix and refinement the page wrote."""
        render, line = self.catalog.render, self.line
        if received_arc == LINES["no_fork"][1]:
            arc = line("no_fork")
        else:
            level, suffix, refinement = ARC.fullmatch(received_arc).groups()
            name = SUFFIXES[suffix or ""]
            arc = render(LINES["fork"][0], level=level, suffix=line(name) if name else "", refinement=refinement)
        level = CHARACTER[character][0]
        parts = [f"Lv.{level}{line(character) if character else ''}",
                 render(LINES["awakening"][0], awakening_count="3"), line("like_on" if liked else "like_off"), arc,
                 render(LINES["skills"][0], skill_id="/".join(map(str, skills)) or line("unset")),
                 render(LINES["equipment"][0], core_count="1", drive_count="2")]
        return JOIN.join(parts) + (line("dirty") if dirty else "")

    def check(self, profile_value, detail, *, dirty=False, character="before", liked=True, skills=(10, 10, 10)):
        """The real page's change summary for ``profile_value`` shows the pack's composition; returns the arc part the
        page wrote."""
        label = change_summary(self.catalog, profile_value, detail, dirty)
        received_arc = label.received.split(JOIN)[3]
        want = self.expected(received_arc, character=character, liked=liked, skills=skills, dirty=dirty)
        shown, tooltip = support.shown(label, "text"), support.shown(label, "toolTip")
        self.assertEqual(shown, want)
        self.assertIsNone(CJK.search(shown), shown)
        self.assertEqual(tooltip, f"<qt>{self.catalog.messages[TOOLTIP]}{want}</qt>")
        self.assertIsNone(CJK.search(tooltip), tooltip)
        text = label.text()
        self.assertEqual(text, self.projection.project(label.received), "read back: the projection projected once")
        self.assertEqual(self.projection.project(text), text)
        self.assertEqual(self.display.tr(text), shown)
        return received_arc

    def test_fixture_the_forks_breakthrough_rows(self):
        self.assertGreaterEqual(sum(1 for _ in self.forks), 1)
        expected = tuple(sorted((row["stage"], row["max_fork_level"]) for row in BREAKTHROUGHS))
        self.assertEqual(list(self.forks), [expected], "the zh-CN child's rows are the 2.4.0 forks' rows")

    def test_every_arc_level_suffix_and_refinement_reads_korean(self):
        from src.domain.official_role.advancement import fork_breakthrough_choices

        suffixes, count = Counter(), 0
        variants = [dict(character=c, liked=l, skills=s, dirty=d) for c, l, s, d in
                    itertools.product(("before", "after", None), (True, False), ((10, 10, 10), (9, 8, 1), ()),
                                      (False, True))]
        for fork in self.forks.values():
            detail = summary_detail(fork["fork_id"], fork["breakthroughs"])
            for level in range(1, 81):
                stages = [None] + [int(row["stage"]) for row in fork_breakthrough_choices(fork["breakthroughs"], level)]
                for stage, refinement in [(None, refinement) for refinement in range(1, 6)] + [
                        (stage, 1) for stage in stages[1:]]:
                    variant = variants[count % len(variants)]
                    count += 1
                    with self.subTest(level=level, stage=stage, refinement=refinement, **variant):
                        value = profile(level, stage, refinement, fork_id=fork["fork_id"],
                                        character=variant["character"], liked=variant["liked"],
                                        skills=variant["skills"])
                        arc = self.check(value, detail, **variant)
                        found = ARC.fullmatch(arc)
                        self.assertEqual(found.group(1, 3), (str(level), str(refinement)))
                        suffixes[found.group(2) or ""] += 1
                        if level < 10:
                            self.assertIsNone(found.group(2), "no breakthrough below the first cap")
        self.assertEqual(set(suffixes), set(SUFFIXES), suffixes)
        self.assertGreaterEqual(count, 80 * 6)

    def test_levels_one_to_nine_show_the_pack_line(self):
        """The K01 case itself: '弧盘 Lv.5/精1' (a one-digit level, no suffix), which upstream's lazy matcher gives to
        '弧盘 {name}' (the term pass then showed '아크 Lv.5/精1'), shows the pack's arc line."""
        fork = next(iter(self.forks.values()))
        detail = summary_detail(fork["fork_id"], fork["breakthroughs"])
        for level in range(1, 10):
            with self.subTest(level=level):
                label = change_summary(self.catalog, profile(level, fork_id=fork["fork_id"]), detail)
                arc = label.received.split(JOIN)[3]
                self.assertEqual(arc, f"弧盘 Lv.{level}/精1")  # ui-text: internal
                self.assertNotEqual(self.choose(arc)[0], LINES["fork"][0], "fixture: upstream picks another template")
                self.assertTrue(CJK.search(self.tr_shown(arc)), "fixture: the whole-line projection keeps 精")
                want = self.catalog.render(LINES["fork"][0], level=str(level), suffix="", refinement="1")
                self.assertEqual(support.shown(label, "text").split(JOIN)[3], want)

    def test_missing_level_or_refinement_and_no_arc(self):
        fork = next(iter(self.forks.values()))
        detail = summary_detail(fork["fork_id"], fork["breakthroughs"])
        for fork_level, refinement in ((None, 1), (0, 3), (5, None), (None, None), (80, 0)):
            with self.subTest(fork_level=fork_level, refinement=refinement):
                arc = self.check(profile(fork_level, None, refinement, fork_id=fork["fork_id"]), detail)
                self.assertEqual(arc, f"弧盘 Lv.{fork_level or 1}/精{refinement or 1}")  # ui-text: internal
        for fork_id in ("", None):
            with self.subTest(fork_id=fork_id):
                self.assertEqual(self.check(profile(60, fork_id=fork_id), detail), LINES["no_fork"][1])
        arc = self.check(profile(60, fork_id="fork_without_rows"), detail)
        self.assertEqual(arc, "弧盘 Lv.60/精1", "a fork without rows: no suffix")  # ui-text: internal

    def test_relaxed_match_only_for_an_empty_follower_in_a_whole_part(self):
        """Rule 6 (K01): a part may match a literal-led template ahead of upstream's choice with an empty value only
        for a placeholder directly following another placeholder ({suffix} after {level}), and only as a whole."""
        relaxed, fork = self.guard._ko_relaxed_part, LINES["fork"][0]
        everywhere = 1 << 30
        text = "弧盘 Lv.5/精1"  # ui-text: internal
        want = self.catalog.render(fork, level="5", suffix="", refinement="1")
        self.assertEqual(relaxed(text, everywhere), want)
        self.assertEqual(self.part(text, True), want)
        self.assertIsNone(relaxed(text, 0), "only templates ahead of upstream's choice")
        # A placeholder after literal text is never empty ({level}, {refinement}); the template matches the whole part.
        for other in ("弧盘 Lv./精1", "弧盘 Lv.5/精", "前缀弧盘 Lv.5/精1", "弧盘 Lv.5"):  # ui-text: internal
            with self.subTest(part=other):
                self.assertIsNone(relaxed(other, everywhere))
                self.assertEqual(self.part(other, True), other)
        two_digits = "弧盘 Lv.10/精1"  # ui-text: internal
        self.assertEqual(self.choose(two_digits)[0], fork, "fixture: upstream's own choice")
        self.assertEqual(self.part(two_digits, True),
                         self.catalog.render(fork, level="10", suffix="", refinement="1"))


class ShareForkLineTest(_Base):
    """K04: the share image's fork line built by the real loadout share service."""

    def source(self, source) -> str:
        key = SHARE_SOURCES[source]
        return self.catalog.messages[key] if key else ""

    def test_fixture_the_service_writes_the_base_lines(self):
        for source, key in SHARE_SOURCES.items():
            if key:
                self.assertEqual(self.base.messages[key], SHARE_SOURCES_ZH[source])
                self.assertIn(self.base.messages[key], self.projection._keys)
        line = self.base.messages["equipment.share.fork.refinement"]
        self.assertEqual(line, "精炼 ")  # ui-text: internal
        self.assertIn(line, self.projection._keys)
        received = share_fork_line(80, 1, ("template", "account"))
        self.assertEqual(received, f"Lv.80{SHARE_SOURCES_ZH['template']}{JOIN}{line}1{SHARE_SOURCES_ZH['account']}")
        self.assertTrue(CJK.search(self.display.tr(received)), "fixture: the term pass alone leaves 精炼")

    def test_fork_line_reads_korean(self):
        refinement_line = self.catalog.messages["equipment.share.fork.refinement"]
        for level_source, refinement_source in itertools.product(SHARE_SOURCES, repeat=2):
            for level, refinement in itertools.product((1, 59, 80), range(1, 6)):
                with self.subTest(sources=(level_source, refinement_source), level=level, refinement=refinement):
                    received = share_fork_line(level, refinement, (level_source, refinement_source))
                    want = (f"Lv.{level}{self.source(level_source)}{JOIN}{refinement_line}{refinement}"
                            f"{self.source(refinement_source)}")
                    self.assertEqual(drawn(self.projection, received), want)
                    self.assertIsNone(CJK.search(want), want)
        self.assertEqual(drawn(self.projection, share_fork_line(80, 1, ("template", "account"))),
                         "Lv.80 · 템플릿 · 재련 1 · 설정")

    def test_only_a_registered_line_ending_in_whitespace_followed_by_a_number(self):
        line = self.base.messages["equipment.share.fork.refinement"]
        korean = self.catalog.messages["equipment.share.fork.refinement"]
        for number in ("1", "12", "1.5", "1,234"):
            with self.subTest(number=number):
                self.assertEqual(self.part(f"{line}{number}", True), f"{korean}{number}")
                self.assertEqual(self.joined(f"Lv.80{JOIN}{line}{number}"), f"Lv.80{JOIN}{korean}{number}")
        for other in (f"{line}1a", f"{line.strip()}1", f"{line}-1", f"{line}—"):
            with self.subTest(part=other):
                self.assertEqual(self.part(other, True), other)


class PunctuationOfLinesLeftTest(_Base):
    """K03a: the marks of the lines the term pass leaves as they are."""

    def test_lines_with_hangul_or_without_cjk_show_the_marks_converted(self):
        cases = {"진행 중（3/10）": "진행 중 (3/10)", "+1,234（+5.00%）": "+1,234 (+5.00%)",
                 "김철수：준비 완료；다음。": "김철수: 준비 완료; 다음.", "메모、기록，끝": "메모, 기록, 끝",
                 "Season_01（03-01—03-31）": "Season_01 (03-01—03-31)", "A：B": "A: B", "1，2": "1, 2"}
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.display.tr(text), want)
                label = QtWidgets.QLabel()
                label.setText(text)
                self.assertEqual(support.shown(label, "text"), want)
                self.assertEqual(label.text(), text, "read back exactly as received")
                item = QtWidgets.QTableWidgetItem(text)
                self.assertEqual(support.shown(item, "text"), want)
                self.assertEqual(item.text(), text)
                combo = QtWidgets.QComboBox()
                combo.addItem(text)
                self.assertEqual(support.shown(combo, "itemText", 0), want)
                self.assertEqual(combo.itemText(0), text)

    def test_fully_chinese_lines_and_kept_chinese_text_keep_their_marks(self):
        phrase = self.phrases[0]
        for text in (f"{phrase}（{phrase}）", f"{phrase}：{phrase}；{phrase}。", f"3（{phrase}）"):
            with self.subTest(text=text):
                self.assertEqual(self.display.tr(text), text)
        self.assertEqual(self.display.tr(f"{phrase}（{phrase}）\n진행 중（3/10）"),
                         f"{phrase}（{phrase}）\n진행 중 (3/10)", "decided line by line")
        tables = self.display._tables
        kept = [key for key in sorted(self.terms) if self.terms[key] == key and "（" in key and key in tables.scan
                and "\n" not in key]
        self.assertTrue(kept, "fixture: kept-Chinese texts with full-width parentheses")
        for text in kept[:20]:
            with self.subTest(kept=text):
                glue = "(" if text.endswith("）") else " ("
                self.assertEqual(self.display.tr(f"김철수 {text}（1）"), f"김철수 {text}{glue}1)")

    def test_paths_and_urls_keep_their_marks_to_the_end_of_the_line(self):
        cases = {"D:\\게임\\（백업）：파일": None, "저장 위치：D:\\게임\\（백업）": "저장 위치: D:\\게임\\（백업）",
                 "\\\\server\\공유（1）": None, "C:/게임/（백업）": None, "file:///D:/（1）": None,
                 "https://example.invalid/（1）：끝": None,
                 "주소：https://example.invalid/a（1）": "주소: https://example.invalid/a（1）",
                 "경로：D:\\a（1）\n진행 중（3/10）": "경로: D:\\a（1）\n진행 중 (3/10)"}
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.display.tr(text), want or text)
                label = QtWidgets.QLabel()
                label.setText(text)
                self.assertEqual(support.shown(label, "text"), want or text)
                self.assertEqual(label.text(), text)

    def test_editable_fields_keep_the_marks_the_user_may_have_typed(self):
        typed = "메모（1）：끝"
        self.assertEqual(self.display.tr(typed), "메모 (1): 끝", "fixture: a display surface converts them")
        edit = QtWidgets.QLineEdit()
        edit.setText(typed)
        self.assertEqual(edit.displayText(), typed)
        self.assertEqual(edit.text(), typed)
        for cls in (QtWidgets.QPlainTextEdit, QtWidgets.QTextEdit):
            with self.subTest(editor=cls.__name__):
                editor = cls()
                editor.setPlainText(f"{typed}\n{typed}")
                self.assertEqual(support.shown(editor, "toPlainText"), f"{typed}\n{typed}")
                self.assertEqual(editor.toPlainText(), f"{typed}\n{typed}")
        rich = QtWidgets.QTextEdit()
        rich.setText(typed)
        self.assertEqual(support.shown(rich, "toPlainText"), typed)
        combo = QtWidgets.QComboBox()
        combo.setEditable(True)
        combo.setEditText(typed)
        self.assertEqual(support.shown(combo.lineEdit(), "text"), typed)
        self.assertEqual(combo.currentText(), typed)
        # A line the term pass changes shows its marks converted in a field too, and reads back as received.
        term = "狩（觉醒一）"  # ui-text: internal
        edit.setText(term)
        self.assertEqual(edit.displayText(), self.display.tr(term))
        self.assertNotIn("（", edit.displayText())
        self.assertEqual(edit.text(), term)
        editor = QtWidgets.QPlainTextEdit()
        editor.setPlainText(f"{typed}\n{term}")
        self.assertEqual(support.shown(editor, "toPlainText"), f"{typed}\n{self.display.tr(term)}")
        self.assertEqual(editor.toPlainText(), f"{typed}\n{term}")


class ParenthesesAfterANumberTest(_Base):
    """K03b: after a digit '(' only for a unit or a short qualifier the pack attaches to a number."""

    def test_units_and_qualifiers_attach_explanations_take_a_space(self):
        before, after, unknown = (self.terms[key] for key in ("突破前", "突破后", "突破未知"))  # ui-text: internal
        cases = {"Lv.80（突破前）": f"Lv.80({before})", "Lv.80（突破后）": f"Lv.80({after})",  # ui-text: internal
                 "Lv.60（突破未知）": f"Lv.60({unknown})", "Lv.80（돌파 전）": "Lv.80(돌파 전)",  # ui-text: internal
                 "대기 3（초）": "대기 3(초)", "12（중첩）": "12(중첩)", "최대 대기 시간（초）": "최대 대기 시간(초)",
                 "x（ms）": "x(ms)", "피해 12,345（12.34%）": "피해 12,345 (12.34%)",
                 "+1,234（+5.00%）": "+1,234 (+5.00%)", "12.3s（15.0s）": "12.3s (15.0s)"}
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.display.tr(text), want)
        self.assertEqual({before, after, unknown}, set(self.display._PAREN_NUMBER_QUALIFIERS))
        self.assertEqual({self.line(name)[1:-1] for name in ("before", "after", "unknown")},
                         set(self.display._PAREN_NUMBER_QUALIFIERS), "the pack's suffix lines")

    def test_agreement_with_the_packs_groups(self):
        """Every （…） group of a base message the pack translates with as many '(': the rule decides ' (' or '(' from
        the pack's own words (the character before the group, the space removed; a placeholder counts as a word) and
        the group's text, a space in the base text being kept.  Round 6: 292 of 349 (83.7%); every group after a digit
        agrees (round 5 attached both of them)."""
        pack = json.loads(support.PACK.read_text(encoding="utf-8"))["messages"]
        total = agree = digits = digits_agree = 0
        for key, zh in self.base.messages.items():
            ko = pack.get(key)
            if "（" not in zh or not isinstance(ko, str) or ko == zh:
                continue
            zh_at = [found.start() for found in re.finditer("（", zh)]
            ko_at = [found.start() for found in re.finditer(r"\(", ko)]
            if len(zh_at) != len(ko_at):
                continue
            for z, k in zip(zh_at, ko_at):
                end = ko.find(")", k)
                inner = ko[k + 1:end] if end != -1 else ko[k + 1:]
                spaced = k > 0 and ko[k - 1] == " "
                before = ko[:k].rstrip(" ")[-1:] if spaced else ko[k - 1:k]
                rule = self.display._paren_open(f"{before}（{inner}）", len(before), before) == " ("
                rule = rule or zh[z - 1:z] == " "
                total += 1
                agree += rule == spaced
                if before.isdigit():
                    digits += 1
                    digits_agree += rule == spaced
        self.assertGreaterEqual(total, 300)
        self.assertGreaterEqual(agree / total, 0.8, f"{agree}/{total}")
        self.assertGreaterEqual(digits, 2)
        self.assertEqual(digits_agree, digits)

    def test_named_runtime_call_sites(self):
        from src.domain.battle_report.analysis.composition import BattleRangeRoleSummary
        from src.features.battle_report.analysis.progress import BattleAnalysisProgressBar
        from src.features.battle_report.analysis.role_contribution import BattleRoleDamagePieWidget
        from src.features.battle_report.marginal.results import _team_gain_text
        from src.services.battle_report.analysis.progress import BattleAnalysisProgress
        from src.services.battle_report.environment.outer_realm_period import period_label_for_config
        from src.ui.common.enum_text import ui_enum_text

        bar = BattleAnalysisProgressBar(text_catalog=self.catalog)
        for message in ("正在读取战报并计算页面…", "正在整理页面结果…"):  # ui-text: internal
            for percent in (None, 40):
                with self.subTest(message=message, percent=percent):
                    bar.update_progress(BattleAnalysisProgress(phase="x", message=message, completed=3, total=10,
                                                               overall_percent=percent))
                    korean = ui_enum_text(self.catalog, message)
                    self.assertIsNone(CJK.search(korean), "fixture: the pack's progress line")
                    self.assertEqual(support.shown(bar.message_label, "text"), f"{korean} (3/10)")
                    self.assertEqual(bar.message_label.text(), f"{korean}（3/10）")
        for status, gain, percent, want in (("complete", 12345.0, 5.0, "+12,345 (+5.00%)"),
                                            ("complete", -321.0, -0.5, "-321 (-0.50%)"),
                                            ("partial", 4321.0, 12.34, "+4,321 (+12.34%)")):
            result = types.SimpleNamespace(quantification=types.SimpleNamespace(status=status), damage_gain=gain,
                                           gain_percent=percent, quantified_damage_gain=gain,
                                           quantified_gain_percent=percent)
            text = _team_gain_text(result)
            item = QtWidgets.QTableWidgetItem(text)
            self.assertEqual(support.shown(item, "text"), want)
            self.assertEqual(item.text(), text)
        label = QtWidgets.QLabel()
        label.setText(f"{12.3:.1f}s（{15.0:.1f}s）")  # src/features/battle_report/page.py set_analysis
        self.assertEqual(support.shown(label, "text"), "12.3s (15.0s)")
        period = period_label_for_config({"level_config_id": "Season_01", "starts_at_mainland": "2026-03-01T04:00:00",
                                          "ends_at_mainland": "2026-03-31T04:00:00"})
        label.setText(period)
        self.assertEqual(support.shown(label, "text"), "Season_01 (03-01—03-31)")
        line = self.base.messages["auto.services.battle_report.targets.encounter.catalog.outer_candidates.feb6c1325"]
        shown = self.tr_shown(line.format(value=period, floor=3, value_2="上半"))  # ui-text: internal
        self.assertIn(f"{JOIN}Season_01 (03-01—03-31){JOIN}", shown)
        self.assertIsNone(MARKS.search(shown), shown)
        summary = self.catalog.render("identification.page.render_identify_result_page.ident_summary.state",
                                      item_name="卡带", page_text="（1/3）", value="3")  # ui-text: internal
        label.setText(summary)
        self.assertIn(" (1/3)", support.shown(label, "text"))
        self.assertIsNone(MARKS.search(support.shown(label, "text")))
        widget = BattleRoleDamagePieWidget(text_catalog=self.catalog)
        widget.set_roles((BattleRangeRoleSummary(character_id=1, character_name=support.official_name("character"),
                                                 hits=3, damage=12345.0, dps=1.0, share_percent=12.34),
                          BattleRangeRoleSummary(character_id=2, character_name="Player 2", hits=1, damage=345.0,
                                                 dps=1.0, share_percent=0.5)))
        lines = support.shown(widget, "toolTip").split("\n")
        self.assertTrue(lines[0].endswith(": 12,345 (12.34%)"), lines)
        self.assertEqual(lines[1], "Player 2: 345 (0.50%)")


def _child_zh() -> dict:
    """zh-CN: nothing is installed; the change summary, the share image's fork line, ' · ' lines and the K03 lines
    show exactly as built."""
    support.qt_app()
    support.stub_missing_modules()
    catalog = support.build_catalog("zh-CN", Path(tempfile.mkdtemp(prefix="ko_display_zh6_", dir=support._temp_root())))
    from src import i18n_display
    from src.ui.common import display_projection

    active = i18n_display.install(catalog.locale)
    display_projection.set_display_catalog(catalog, excluded=frozenset())
    detail = summary_detail("fork_k01", BREAKTHROUGHS)
    summaries = []
    grid = ((1, None, 1), (5, None, 3), (9, None, 5), (10, None, 1), (20, None, 1), (20, 0, 2), (20, 1, 4),
            (59, None, 1), (60, 5, 1), (80, None, 5), (None, None, None))
    for level, stage, refinement in grid:
        label = change_summary(catalog, profile(level, stage, refinement), detail, dirty=level == 20)
        summaries.append({"received": label.received, "text": label.text(), "shown": support.shown(label, "text"),
                          "tooltip_received": label.received_tooltip, "tooltip": label.toolTip(),
                          "tooltip_shown": support.shown(label, "toolTip")})
    forks = []
    for sources in (("template", "account"), (None, None), ("account", "native_observed")):
        line = share_fork_line(80, 1, sources)
        forks.append([line, drawn(display_projection, line)])
    texts = ["진행 중（3/10）", "+1,234（+5.00%）", "김철수：준비 완료；다음。", "Lv.80（突破前）",  # ui-text: internal
             "D:\\게임\\（백업）", "狩（觉醒一）", "메모（1）：끝"] + event_type_lines()[:40]  # ui-text: internal
    shown = []
    for text in texts:
        label, edit, item = QtWidgets.QLabel(), QtWidgets.QLineEdit(), QtWidgets.QTableWidgetItem(text)
        label.setText(text)
        edit.setText(text)
        shown.append([text, label.text(), support.shown(label, "text"), edit.text(), edit.displayText(), item.text(),
                      support.shown(item, "text"), display_projection.project(text), i18n_display.tr(text)])
    return {"locale": catalog.locale, "active": active, "summaries": summaries, "forks": forks, "texts": shown,
            "guard_installed": hasattr(display_projection._project_cached, "_ko_joined_parts")}


class ZhCatalogTest(unittest.TestCase):
    def test_zh_cn_shows_everything_as_built(self):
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
        self.assertEqual(len(result["summaries"]), 11)
        for row in result["summaries"]:
            with self.subTest(summary=row["received"]):
                self.assertIn("弧盘 Lv.", row["received"])  # ui-text: internal
                self.assertEqual(row["text"], row["received"])
                self.assertEqual(row["shown"], row["received"])
                self.assertEqual(row["tooltip"], row["tooltip_received"])
                self.assertEqual(row["tooltip_shown"], row["tooltip_received"])
                self.assertIn(row["received"], row["tooltip_received"])
        self.assertIn("弧盘 Lv.5/精3", result["summaries"][1]["received"])  # ui-text: internal
        self.assertEqual(result["forks"][0][0], "Lv.80 · 模板 · 精炼 1 · 配置")  # ui-text: internal
        for line, shown in result["forks"]:
            self.assertEqual(shown, line)
        self.assertEqual(len(result["texts"]), 47)
        for text, *seen in result["texts"]:
            with self.subTest(text=text):
                self.assertEqual(seen, [text] * 8)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child-zh":
        sys.stdout.reconfigure(encoding="utf-8")
        print("RESULT " + json.dumps(_child_zh(), ensure_ascii=False))
    else:
        unittest.main()
