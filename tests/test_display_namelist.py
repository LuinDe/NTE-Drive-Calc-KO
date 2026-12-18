# KO overlay: guard rule 5, lists of names joined with '、' are shown name by name (review round 3, V3-M02).
"""Real widgets with the real ko-KR catalog and data (tests/test_display_support).

The battle report joins the buff names of a projected modifier with ``、``: ``topple._buff_terms`` (the label and the
catalog line ``Buff：{names}``, which the ko-KR pack leaves to the Chinese base), ``replay.support.replay_source_terms``
(the label and ``f"Buff：{names}"``), the hit explanation's sources line (``来源：{sources}``, ``출처: {sources}`` with
the ko-KR pack) and the inspection table's buff column.  The names are analysis-rule names, each a registered catalog
line (or a line a registered template renders) only on its own: upstream cannot project the joined line, so the term
pass alone left them half Chinese (``Buff: 폭식의 연회: 队友공격력``).  Rule 5 shows every name through the normal chain
(upstream's projection with the guard, then the KO term pass) and joins them with ``, ``.  Left as before: a sentence
whose parts are not all names, a registered catalog line, a list of TERMS names alone (the term pass shows those) and
every game-DB string.  Names are picked at run time from the official 2.4.0 catalog and the data module; the review's
lines are fixed by their catalog keys and their Korean is read from the active catalog.  Since the game data's round 3
(TERMS 千钧隆重的饕餮宴：队友攻击力 = 폭식의 연회: 팀원 공격력, 恶魔之血 = 악마의 피) the term pass alone shows the review's
feast name and 恶魔之血：伤害提升 as the catalog does, so rule 5 leaves lines made only of such names as received (same
display); its own work is checked on the rule names the term pass still leaves half Chinese (休息日 and more).
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_display_support as support  # noqa: E402

from PySide6 import QtWidgets  # noqa: E402

CJK = re.compile("[一-鿿]")
HANGUL = re.compile("[가-힣]")
# The review's lines (V3-M02): 'Buff: 폭식의 연회: 队友공격력' and 'Buff: 휴일: 日蚀持续 40 秒, …'.
FEAST_RULE = "auto.services.battle_report.characters.skill_buffs.load_rules.t4e68ce97"  # a literal rule name
RISHI_RULE = "auto.services.battle_report.forks.damage_completion.rules_rishi.f5926af63"  # a rule template with '、'
RISHI_VALUES = {"duration": "40", "energy": "10", "stack_limit": "5", "cooldown": "300"}
DEMON_RULE = "auto.services.battle_report.buffs.equipment_suits.module.t263dcad1"  # round 2's 'Buff：恶魔之血：伤害提升'
TOPPLE_BUFF = "battle_report.topple.source.buff"  # 'Buff：{names}'
HIT_SOURCES = "battle_report.hit_explanation.projection.line"  # '…\n  来源：{sources}'
SEASON_BUFFS = "battle_report.environment.season_buffs"  # '赛季 Buff：{names}': a compiled template around a list
SEPARATOR = "、"
HIT_VALUES = {"label": "Buff", "value": "+10%", "property": "DamageUp", "scope": "self", "confidence": "0.8"}
# Chinese phrases that are no name; the first one the data and the catalog do not know is used.
PHRASES = ("数值仍待核对", "暂未观测到对应事件", "此处尚无记录")  # ui-text: internal


def setUpModule():
    support.activate()


def tearDownModule():
    support.deactivate()


def battle_report_lines(catalog, groups) -> dict[str, tuple[str, tuple[str, ...]]]:
    """line -> (kind, names): the labels and source names exactly as the 2.4.0 battle report builds them for
    projected modifiers carrying ``groups`` (``topple._buff_terms`` with ``catalog`` and
    ``replay.support.replay_source_terms``: kinds "label" and "buff"), and the hit explanation's text
    (``hit_explanation._text``: kind "sources")."""
    from src.integrations.preferences.locale_files import bundled_text_catalog
    from src.services.battle_report.buffs import hit_explanation
    from src.services.battle_report.replay import support as replay_support
    from src.services.battle_report.replay import topple

    projection = SimpleNamespace(modifiers=tuple(
        SimpleNamespace(property_id="DamageUp", buff_names=tuple(group), interval_ids=(str(index),),
                        additive_value=0.1, confidence=0.8, target_scope="self")
        for index, group in enumerate(groups)))
    baseline = SimpleNamespace(source="snapshot", source_stats=(), stats=())
    lines: dict[str, tuple[str, tuple[str, ...]]] = {}
    for term, group in zip(topple._buff_terms(projection, ("DamageUp",), text_catalog=catalog), groups):
        lines.setdefault(term.label, ("label", tuple(group)))
        lines.setdefault(term.source_name, ("buff", tuple(group)))
    for term, group in zip(replay_support.replay_source_terms(baseline, projection, ("DamageUp",)), groups):
        lines.setdefault(term.label, ("label", tuple(group)))
        lines.setdefault(term.source_name, ("buff", tuple(group)))
    fallback = bundled_text_catalog().messages[HIT_SOURCES]
    for group in groups:
        text = hit_explanation._text(catalog, "projection.line", fallback, sources=SEPARATOR.join(group),
                                     **HIT_VALUES)
        lines.setdefault(text, ("sources", tuple(group)))
    return lines


def inspection_cell(text):
    """A cell of the hit inspection table (``inspection_widget.table``): ``QTableWidgetItem(text)`` + its tooltip."""
    item = QtWidgets.QTableWidgetItem(text)
    item.setToolTip(text)
    return item


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = support.ko_display()
        cls.display = state["display"]
        cls.projection = state["projection"]
        cls.catalog = state["catalog"]
        from src.integrations.preferences.locale_files import bundled_text_catalog

        cls.base = bundled_text_catalog()
        guarded = cls.projection._project_cached
        cls.name_list = staticmethod(guarded._ko_name_list)
        cls.list_name = staticmethod(guarded._ko_list_name)
        cls.rules = staticmethod(guarded._ko_template_rules)
        cls.choose = staticmethod(guarded._ko_upstream_template)
        cls.upstream = staticmethod(guarded.__wrapped__)  # upstream's own projection, unguarded
        cls.feast = cls.base.messages[FEAST_RULE]
        cls.demon = cls.base.messages[DEMON_RULE]
        cls.rishi = cls.base.messages[RISHI_RULE].format(**RISHI_VALUES)
        terms = cls.display._tables.terms
        keys = cls.projection._keys
        # A translated TERMS name the projection leaves to the term pass (no registered line), e.g. 伤害提升.
        cls.term = next(key for key in sorted(terms) if key.endswith("提升") and HANGUL.search(terms[key])  # ui-text: internal
                        and key not in keys and CJK.match(key))
        # A kept-Chinese text (identity TERMS key) the battle report lists like a buff name: one ending in 提升 when
        # the data has one, else the first holding 提升 (since the game data's round 3 none ends in 提升).
        kept_texts = [key for key in sorted(terms) if terms[key] == key and "提升" in key  # ui-text: internal
                      and "\n" not in key and not key.startswith("<")]
        cls.kept = next((key for key in kept_texts if key.endswith("提升")), kept_texts[0])  # ui-text: internal
        # More analysis-rule names: registered battle-report lines '<name>：<effect>' that the term pass alone leaves
        # half Chinese and the catalog shows entirely in Korean.
        cls.more_rules = [text for text in sorted(keys) if keys[text].startswith("auto.services.battle_report.")
                          and "：" in text and SEPARATOR not in text and "\n" not in text
                          and not cls.base.parameters.get(keys[text]) and text not in terms
                          and CJK.search(cls.display.tr(text)) and not CJK.search(cls.single(text))]

    @classmethod
    def single(cls, text):
        """What a widget shows for ``text`` on its own: upstream's projection (with the guard), then the term pass."""
        return cls.display.tr(cls.projection.project(text))

    def names_shown(self, names):
        """Rule 5's display of a list: every name through the normal chain on its own, joined with ', '."""
        return ", ".join(self.single(name) for name in names)

    def expected(self, line, kind, names):
        """The display a battle-report line must have under rule 5, computed name by name (not by the guard); for
        the hit explanation's two-line text, its sources line (the last line)."""
        if kind == "label":
            return self.single(line) if len(names) == 1 else self.names_shown(names)
        if kind == "buff":
            return "Buff: " + self.names_shown(names)
        last = line.split("\n")[-1]
        prefix = last[:len(last) - len(SEPARATOR.join(names))]  # '  출처: ' (ko-KR pack) or '  来源：' (no catalog)
        indent = prefix[:len(prefix) - len(prefix.lstrip())]
        label = prefix.strip().rstrip(":：").strip()
        return f"{indent}{self.single(label)}: {self.names_shown(names)}"

    def term_pass_alone(self, line, kind, names):
        """The term pass alone shows every name of ``line`` (and the sources line's label) as the projection does, so
        rule 5 has nothing to add (since the game data's round 3: the feast name and 恶魔之血：伤害提升)."""
        parts = list(names)
        if kind == "sources":
            last = line.split("\n")[-1]
            parts.append(last[:len(last) - len(SEPARATOR.join(names))].strip().rstrip(":：").strip())
        return all(self.display.tr(part) == self.single(part) for part in parts)

    def before(self, line):
        """What the guard shows for ``line`` without rule 5 on the line itself (rules 3 and 4, else upstream's
        projection; line by line, as upstream projects a multi-line text): the e4e04d0 guard for the lines used here,
        which are no game text and no KO text (rules 1 and 2 do not apply) and whose template variables hold no list."""
        if "\n" in line:
            return "\n".join(self.before(part) if part else part for part in line.split("\n"))
        rendered = self.rules(line, True)
        return rendered if rendered is not None else self.upstream(line)

    def shown_on_widgets(self, line):
        """``line`` on a QLabel, a QComboBox, a QListWidget (KO-only surface), an inspection-table cell and its
        tooltip, and ``_display`` (KO-only surfaces): what Qt really shows on each, and what each reads back."""
        label = QtWidgets.QLabel()
        label.setText(line)
        combo = QtWidgets.QComboBox()
        combo.addItem(line)
        listed = QtWidgets.QListWidget()
        listed.addItem(line)
        cell = inspection_cell(line)
        shown = {"QLabel.setText": support.shown(label, "text"),
                 "QComboBox.addItem": support.shown(combo, "itemText", 0),
                 "QListWidget.addItem": support.shown(listed.item(0), "text"),
                 "QTableWidgetItem()": support.shown(cell, "text"),
                 "QTableWidgetItem.setToolTip": support.shown(cell, "toolTip"),
                 "_display": self.display._display(line)}
        read_back = {"QLabel.text": label.text(), "QTableWidgetItem.text": cell.text(),
                     "QListWidgetItem.text": listed.item(0).text()}
        return shown, read_back


class ReviewLinesTest(_Base):
    """V3-M02: the review's two lines and the class they stand for, built by the real battle-report code."""

    def test_fixture_review_names_are_catalog_lines_only_on_their_own(self):
        self.assertIn(self.feast, self.projection._keys, "fixture: a registered rule name")
        self.assertEqual(self.single(self.feast), self.catalog.render(FEAST_RULE))
        self.assertEqual(self.single(self.rishi), self.catalog.render(RISHI_RULE, **RISHI_VALUES))
        self.assertIn(SEPARATOR, self.rishi, "fixture: the rendered rule name contains '、' itself")
        for name in (self.feast, self.rishi, self.demon):
            line = "Buff：" + name
            with self.subTest(line=line):
                self.assertIsNone(CJK.search(self.single(name)), "the name alone is shown entirely in Korean")
                if name in (self.feast, self.demon):
                    # Game data round 3: TERMS 千钧隆重的饕餮宴：队友攻击力 (Global 2.3.7 wording) and 恶魔之血 (nanoka),
                    # so the term pass alone already shows these two lines as the catalog does.
                    self.assertEqual(self.display.tr(self.before(line)), "Buff: " + self.single(name))
                else:
                    self.assertIsNotNone(CJK.search(self.display.tr(self.before(line))),
                                         "fixture: without rule 5 the line keeps Chinese")
        for name in (self.feast, self.rishi):
            line = "Buff：" + name
            self.assertEqual(self.upstream(line), line, "fixture: upstream cannot project the review's line")
            self.assertEqual(self.display.tr(self.before(line)), self.display.tr(line))
        self.assertGreaterEqual(len(self.more_rules), 5, "fixture: more rule names of the same kind")

    def test_review_lines_show_the_catalog_korean_on_real_widgets(self):
        catalog = self.catalog
        for name, korean in ((self.feast, catalog.render(FEAST_RULE)),
                             (self.rishi, catalog.render(RISHI_RULE, **RISHI_VALUES))):
            line = self.base.messages[TOPPLE_BUFF].format(names=name)
            with self.subTest(line=line):
                shown, read_back = self.shown_on_widgets(line)
                self.assertEqual(shown, {surface: "Buff: " + korean for surface in shown})
                self.assertEqual(read_back, {"QLabel.text": self.projection.project(line),
                                             "QTableWidgetItem.text": self.projection.project(line),
                                             "QListWidgetItem.text": line})

    def test_battle_report_lines_show_every_name_whole(self):
        more = self.more_rules
        groups = [(self.feast,), (self.rishi,), (self.feast, self.demon), (self.term, self.feast),
                  (self.rishi, self.demon, more[0]), (more[1], more[2], more[3], more[4]), (self.kept, self.feast),
                  (self.term, more[0]), (self.kept, more[1])]
        checked = {"label": 0, "buff": 0, "sources": 0}
        for catalog in (self.catalog, None):
            for line, (kind, names) in battle_report_lines(catalog, groups).items():
                expected = self.expected(line, kind, names)
                with self.subTest(line=line, catalog=catalog is not None):
                    shown, read_back = self.shown_on_widgets(line)
                    if kind == "sources":  # the first line ('- Buff +10%（…，置信度 0.8）') is no list
                        self.assertEqual(len({text.split("\n")[0] for text in shown.values()}), 1, shown)
                        self.assertEqual(shown["QLabel.setText"].split("\n")[0], self.single(line).split("\n")[0])
                        shown = {surface: text.split("\n")[-1] for surface, text in shown.items()}
                    self.assertEqual(shown, {surface: expected for surface in shown})
                    self.assertEqual(read_back["QLabel.text"], self.projection.project(line))
                    self.assertEqual(read_back["QListWidgetItem.text"], line)
                    for name in names:
                        self.assertIn(self.single(name), expected, "each name is shown whole")
                    allowed = set(CJK.findall(self.kept)) if self.kept in names else set()
                    self.assertLessEqual(set(CJK.findall(expected)), allowed, "only a kept text stays Chinese")
                    if self.kept in names:
                        self.assertIn(self.kept, expected, "the kept text is shown exactly as stored")
                    if kind != "label" or len(names) > 1:  # one name alone is upstream's whole-line match
                        before = self.display.tr(self.before(line)).split("\n")[-1]
                        if self.term_pass_alone(line, kind, names):  # e.g. only names TERMS has since round 3
                            self.assertEqual(expected, before, "rule 5 leaves the line to the term pass")
                        else:
                            self.assertNotEqual(expected, before, "rule 5 changes the line")
                checked[kind] += 1
        self.assertGreaterEqual(min(checked.values()), 2 * len(groups), checked)

    def test_hit_explanation_sources_line(self):
        """The ko-KR pack renders the sources line '  출처: {sources}'; without a catalog it is '  来源：{sources}',
        whose label is a registered line as well (来源 = the catalog's 출처)."""
        names = (self.feast, self.rishi)
        labels = set()
        for catalog in (self.catalog, None):
            text = next(line for line, (kind, _names) in battle_report_lines(catalog, [names]).items()
                        if kind == "sources")
            last = text.split("\n")[-1]
            label = last.strip()[:-len(SEPARATOR.join(names))].rstrip(":： ")
            labels.add(label)
            with self.subTest(line=last):
                shown = support.shown(QtWidgets.QLabel(text), "text").split("\n")[-1]
                self.assertEqual(shown, f"  {self.single(label)}: {self.names_shown(names)}")
                self.assertIsNone(CJK.search(shown), shown)
        self.assertEqual(len(labels), 2, "fixture: the Korean and the Chinese label")

    def test_a_list_inside_a_template_value(self):
        """A compiled template around a list (``赛季 Buff：{names}``): upstream projects the value, and the value goes
        through rule 5 like any line."""
        names = (self.feast, self.demon)
        line = self.base.messages[SEASON_BUFFS].format(names=SEPARATOR.join(names))
        self.assertEqual(self.choose(line)[0], SEASON_BUFFS, "fixture: upstream picks the season template")
        expected = self.catalog.render(SEASON_BUFFS, names=self.names_shown(names))
        shown, _read_back = self.shown_on_widgets(line)
        self.assertEqual(shown, {surface: expected for surface in shown})
        self.assertIsNone(CJK.search(expected), expected)


class LeftAloneTest(_Base):
    """Rule 5 never splits an ordinary sentence, a registered line or a list the term pass already shows."""

    def phrase(self):
        """A Chinese phrase that is no name (no TERMS key, no registered line, no template renders it whole) and
        that the term pass leaves as it is."""
        for candidate in PHRASES:
            if not self.list_name(candidate) and self.display.tr(candidate) == candidate:
                return candidate
        self.fail("fixture: every candidate phrase is a name or contains a game term")

    def test_sentence_with_a_part_that_is_no_name(self):
        phrase = self.phrase()
        for line in (f"{self.feast}{SEPARATOR}{phrase}", f"Buff：{self.feast}{SEPARATOR}{phrase}",
                     f"{phrase}{SEPARATOR}{self.feast}{SEPARATOR}{self.demon}",
                     f"Buff：{phrase}{SEPARATOR}{self.rishi}"):
            with self.subTest(line=line):
                self.assertIsNone(self.name_list(line))
                self.assertEqual(self.projection.project(line), self.before(line), "as before")
                shown, _read_back = self.shown_on_widgets(line)
                self.assertEqual(shown, {surface: self.display.tr(self.before(line)) for surface in shown})
                self.assertIn(phrase, shown["QLabel.setText"])

    def test_registered_lines_with_the_separator_keep_upstreams_projection(self):
        lines = sorted(text for text in self.projection._keys if SEPARATOR in text and "\n" not in text)
        self.assertGreater(len(lines), 100, "fixture: registered catalog lines contain '、'")
        for line in lines:
            with self.subTest(line=line):
                self.assertIsNone(self.name_list(line))
                self.assertEqual(self.projection.project(line), self.upstream(line))
                # After 'Buff：' the registered line is one name: shown whole, never split at its own '、'.
                listed = self.name_list("Buff：" + line)
                if listed is not None:
                    self.assertEqual(listed, "Buff: " + self.projection.project(line))

    def test_lists_of_terms_names_alone_are_left_to_the_term_pass(self):
        """TERMS names only (round 2's kind of line): no name projects, the term pass shows the line as before."""
        for line in (f"{self.term}{SEPARATOR}{self.term}", f"Buff：{self.term}",
                     f"Buff：{self.kept}{SEPARATOR}{self.term}", f"{self.kept}{SEPARATOR}{self.term}"):
            with self.subTest(line=line):
                self.assertIsNone(self.name_list(line))
                self.assertEqual(self.projection.project(line), self.before(line))
                self.assertEqual(support.shown(QtWidgets.QLabel(line), "text"),
                                 self.display.tr(self.before(line)))

    def test_game_db_strings_are_never_split(self):
        """No line of a 2.4.0 game-DB string (descriptions with '、' among them), as stored or as the DAO's DESC gives
        it, is a list rule 5 shows."""
        sweep = json.loads((support.OVERLAY / "data" / "game_ko" / "sweep_240.json").read_text(encoding="utf-8"))
        texts = [row["text"] for row in sweep["strings"] if SEPARATOR in row["text"]]
        self.assertGreater(len(texts), 50, "fixture: game texts with '、'")
        forms = texts + [self.display.desc(text) for text in texts]
        listed = [line for text in forms for line in text.replace("\r\n", "\n").split("\n")
                  if self.name_list(line) is not None]
        self.assertEqual(listed, [])

    def test_a_game_term_holding_a_separator_is_never_cut(self):
        """A TERMS name that contains '、' is one name of a list (or the line is left alone), never cut."""
        names = [key for key in sorted(self.display._tables.terms)
                 if SEPARATOR in key and "\n" not in key and len(key) < 200]
        self.assertTrue(names, "fixture: TERMS names that contain '、'")
        for name in names[:60]:
            line = f"{name}{SEPARATOR}{self.feast}"
            with self.subTest(line=line):
                listed = self.name_list(line)
                if listed is not None:
                    self.assertEqual(listed, f"{self.projection.project(name)}, {self.projection.project(self.feast)}")


class NameGroupsTest(unittest.TestCase):
    """``_name_groups``: the longest group first, backtracking when the rest cannot be split."""

    def test_longest_first_and_backtracking(self):
        from src.i18n_display import _name_groups

        names = {"a", "b", "c", f"a{SEPARATOR}b", f"b{SEPARATOR}c{SEPARATOR}d"}
        self.assertEqual(_name_groups(["a", "b"], names.__contains__), [(0, 2)])
        self.assertEqual(_name_groups(["a", "b", "c"], names.__contains__), [(0, 2), (2, 3)])
        self.assertEqual(_name_groups(["a", "b", "c", "d"], names.__contains__), [(0, 1), (1, 4)])
        self.assertIsNone(_name_groups(["a", "x"], names.__contains__))
        self.assertIsNone(_name_groups(["a", "x", "b"], names.__contains__))


if __name__ == "__main__":
    unittest.main()
